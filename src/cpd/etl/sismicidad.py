"""Peligrosidad sísmica de cada municipio (norma NCSR-02, anejo 1).

La norma de construcción sismorresistente española (Real Decreto 997/2002, BOE-A-2002-19687) lista
en su anejo 1, por provincia y municipio, la **aceleración sísmica básica** ``ab`` (en múltiplos
de g) de los términos municipales con ``ab`` ≥ 0,04 g. El resto de municipios queda por debajo de
ese umbral y recibe ``VALOR_NO_LISTADO`` (0), con ``sismicidad_listado = False``.

Flujo:

1. ``descargar``: baja el PDF del BOE a ``data/raw/sismicidad`` y extrae con ``pdfplumber`` la
   tabla (provincia, municipio, ``ab_g``, coeficiente K) a un Parquet. Idempotente.
2. ``emparejar_sismicidad``: une cada fila del anejo con su ``codigo_ine`` por provincia y
   nombre normalizado (sin acentos, en minúsculas, sin artículos: «Ejido, El», «El Ejido» y
   «(El) Ejido» dan la misma clave; cada variante de los nombres bilingües separados por «/» se
   prueba por separado).

Genera ``data/processed/sismicidad_municipios.parquet``.
"""

from __future__ import annotations

import logging
import re
import unicodedata
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any

import pandas as pd
import pdfplumber

from cpd import config
from cpd.etl.descargas import descargar_fichero, guardar_meta

log = logging.getLogger(__name__)

# --- Fuente --------------------------------------------------------------------------------
URL_PDF = "https://www.boe.es/boe/dias/2002/10/11/pdfs/A35898-35967.pdf"
NOMBRE_PDF = "NCSR-02_anejo1_BOE-A-2002-19687.pdf"
NOMBRE_TABLA = "anejo1_aceleracion_sismica.parquet"
LICENCIA = "BOE: reutilización de la información permitida citando la fuente (Ley 37/2007)"
DESCRIPCION = (
    "NCSR-02 Anejo 1: aceleración sísmica básica ab/g y coeficiente de contribución K de los "
    "términos municipales con ab >= 0,04 g. Tabla extraída con pdfplumber."
)
# Páginas del PDF (1-based, ambas incluidas) que contienen el anejo 1.
PAGINA_INICIAL = 52
PAGINA_FINAL = 70
# Ciudades autónomas: aparecen como municipio y sin provincia; su provincia es su propio nombre.
CIUDADES_AUTONOMAS = frozenset({"CIUDAD DE CEUTA", "CIUDAD DE MELILLA"})
# Nombres que el PDF corta en una línea sin valor ni continuación: se descartan y se anotan.
NOMBRES_INCOMPLETOS = frozenset({"CRUÏLLES, MONELLS I SANT"})
NUMERO_COLUMNAS_PDF = 2
PREFIJO_PROVINCIA = "PROVINCIA DE "
COLUMNAS_TABLA = ["provincia", "municipio", "ab_g", "coef_contribucion_k"]
# Fila: «<nombre> 0,14 (1,0)»; el nombre puede estar vacío si va en la línea anterior.
PATRON_FILA = re.compile(r"^(?P<nombre>.*?)\s*(?P<ab>\d,\d{2})\s+\((?P<k>\d,\d)\)$")
# Cabeceras y pies de página que pdfplumber mezcla con la tabla.
PATRON_RUIDO = re.compile(
    r"BOE\s*n[úu]m\.?\s*244|Viernes|octubre 2002|^b$|Municipio a/g k|ANEJO 1|"
    r"COEFICIENTE DE|CON a|LERACI|N, K, DE LOS|POR COMUNIDADES|VALORES DE LA|ORGANIZADO"
)
PATRON_DIGITO = re.compile(r"\d")

# --- Emparejado ----------------------------------------------------------------------------
VALOR_NO_LISTADO = 0.0
SEPARADOR_VARIANTES = "/"
#: Artículos que se descartan al normalizar nombres de municipio y provincia.
ARTICULOS = frozenset(
    {
        "el",
        "la",
        "los",
        "las",
        "l",
        "els",
        "les",
        "lo",
        "o",
        "a",
        "os",
        "as",
        "es",
        "sa",
        "ses",
        "na",
    }
)
#: Provincias del anejo cuyo nombre no coincide con el del INE (clave normalizada -> ``cpro``).
PROVINCIAS_ALIAS = {
    "alava": "01",
    "guipuzcoa": "20",
    "illes balears": "07",  # el INE la escribe «Balears, Illes»
    "ceuta": "51",
    "ciudad de ceuta": "51",
    "ciudad de melilla": "52",
    "melilla": "52",
}
#: Similitud mínima (difflib) para emparejar por texto parecido.
SIMILITUD_MINIMA = 0.85
#: Longitud mínima de una clave para emparejar por contención de palabras.
LONGITUD_MINIMA_CONTENCION = 5
#: Municipios del anejo que ninguna regla de normalización empareja ("PROVINCIA|MUNICIPIO" ->
#: codigo_ine). Revisados a mano tras el emparejado automático: cambios de nombre oficial desde
#: 2002, nombres en castellano frente al catalán o gallego y erratas del PDF; los que la
#: contención de palabras o la similitud habrían emparejado mal también van aquí.
NOMBRES_ALIAS = {
    "CÓRDOBA|SAN SEBASTIÁN CHIPIONA": "11016",  # fila del PDF mezclada: Chipiona (Cádiz)
    "CÓRDOBA|DE LOS BALLESTEROS": "14059",  # San Sebastián de los Ballesteros partido en dos filas
    "GIRONA|BOADELLA D'EMPORDÀ": "17029",  # Boadella i les Escaules
    "GIRONA|SAUS": "17187",  # Saus, Camallera i Llampaies
    "BARCELONA|CABRERA D'IGUALADA": "08028",  # hoy Cabrera d'Anoia
    "BARCELONA|SANTA MARIA DE CORCÓ": "08254",  # hoy l'Esquirol
    "LAS PALMAS|SAN NICOLÁS DE TOLENTINO": "35020",  # La Aldea de San Nicolás
    "ALICANTE/ALACANT|ALCOCER DE PLANES": "03007",  # Alcosser
    "ALICANTE/ALACANT|ADSUBIA": "03001",  # l'Atzúbia
    "ALICANTE/ALACANT|FACHECA": "03067",  # Fageca
    "ALICANTE/ALACANT|HONDÓN DE LAS NIEVES": "03077",  # el Fondó de les Neus
    "VALENCIA/VALÈNCIA|LUGAR NUEVO DE LA CORONA": "46152",  # Llocnou de la Corona
    "VALENCIA/VALÈNCIA|MONTICHELVO": "46175",  # Montitxelvo
    "VALENCIA/VALÈNCIA|PUIG": "46204",  # el Puig de Santa Maria
    "VALENCIA/VALÈNCIA|REAL DE MONTROI": "46212",  # Real
    "VALENCIA/VALÈNCIA|SAN JUAN DE ÉNOVA": "46222",  # Sant Joanet
    "VALENCIA/VALÈNCIA|VILLANUEVA DE CASTELLÓN": "46257",  # Castelló
    "PONTEVEDRA|MONDARIZ BALNEARIO O TRONCOSO": "36031",  # Mondariz-Balneario
    "ILLES BALEARS|DEYÁ": "07018",  # Deià
    "ILLES BALEARS|SAN JOSÉ": "07048",  # Sant Josep de sa Talaia
    "NAVARRA|OLLO": "31194",  # Valle de Ollo
    "NAVARRA|OLZA": "31193",  # Cendea de Olza
    "NAVARRA|ORCOYEN": "31906",  # Orkoien
    "GUIPÚZCOA|DONOSITA SAN SEBASTIÁN": "20069",  # Donostia
    "GIRONA|CASTELL PLATJA D'ARO": "17048",  # Castell d'Aro, Platja d'Aro i s'Agaró
    "VALENCIA/VALÈNCIA|ALFARP": "46026",  # el INE de Mario rotula 46026 como «Alfarb»; la norma y IGN, Alfarp
    "ILLES BALEARS|MAHÓN": "07032",  # Maó
    "TARRAGONA|BISBAL DE FALSET, LA": "43027",  # hoy la Bisbal de Montsant
    "NAVARRA|GOÑI": "31118",  # Val de Goñi/Goñerri
}

_RE_SEPARADORES = re.compile(r"[-'’`´.()]")
_RE_ESPACIOS = re.compile(r"\s+")
_RE_CONJUNCION_Y = re.compile(r"\s+y\s+")
_RE_COMA_FINAL = re.compile(r"^(?P<nombre>.*?),\s*(?P<resto>[^,]+)$")
_RE_ARTICULO_PARENTESIS = re.compile(r"\(\s*(?P<art>[a-z]+)\s*\)")


@dataclass(frozen=True)
class ParametrosEmparejado:
    """Reglas del emparejado anejo -> municipios (por defecto, las constantes del módulo)."""

    articulos: frozenset[str] = ARTICULOS
    provincias_alias: dict[str, str] = field(default_factory=lambda: dict(PROVINCIAS_ALIAS))
    nombres_alias: dict[str, str] = field(default_factory=lambda: dict(NOMBRES_ALIAS))
    similitud_minima: float = SIMILITUD_MINIMA
    longitud_minima_contencion: int = LONGITUD_MINIMA_CONTENCION


# --- Descarga y extracción del PDF ---------------------------------------------------------


def descargar(carpeta: Path | None = None) -> Path:
    """Descarga el PDF del anejo 1 y escribe la tabla de aceleración sísmica en Parquet.

    Idempotente: si la tabla ya existe no hace peticiones. Devuelve la ruta del Parquet.
    """
    carpeta = carpeta or config.RAW_DIR / "sismicidad"
    ruta_tabla = carpeta / NOMBRE_TABLA
    if ruta_tabla.exists():
        return ruta_tabla
    pdf = descargar_fichero(URL_PDF, carpeta / NOMBRE_PDF)
    tabla = extraer_tabla(pdf)
    tabla.to_parquet(ruta_tabla, index=False)
    guardar_meta(
        carpeta,
        fuente="sismicidad",
        url=URL_PDF,
        licencia=LICENCIA,
        descripcion=DESCRIPCION,
        filas=len(tabla),
    )
    log.info("Sismicidad: %d municipios con ab >= 0,04 g", len(tabla))
    return ruta_tabla


def extraer_tabla(pdf: Path) -> pd.DataFrame:
    """Lee las páginas del anejo 1 de ``pdf`` y devuelve la tabla de municipios.

    Las anomalías (líneas sin valor o sin provincia) se registran como avisos en el log.
    """
    parser = _ParserAnejo(CIUDADES_AUTONOMAS, NOMBRES_INCOMPLETOS)
    for linea in _lineas_del_anejo(pdf, PAGINA_INICIAL, PAGINA_FINAL):
        parser.procesar(linea)
    parser.finalizar()
    for anomalia in parser.anomalias:
        log.warning("Sismicidad (PDF): %s", anomalia)
    return pd.DataFrame(parser.filas, columns=COLUMNAS_TABLA)


def _lineas_del_anejo(pdf: Path, pagina_inicial: int, pagina_final: int) -> list[str]:
    """Líneas de texto de las páginas indicadas (1-based, ambas incluidas)."""
    lineas: list[str] = []
    with pdfplumber.open(pdf) as documento:
        for numero in range(pagina_inicial, pagina_final + 1):
            lineas.extend(_lineas_de_pagina(documento.pages[numero - 1]))
    return lineas


def _lineas_de_pagina(pagina: Any) -> list[str]:
    """Lee una página de dos columnas: primero la izquierda y después la derecha."""
    mitad = pagina.width / NUMERO_COLUMNAS_PDF
    cajas = [(0, 0, mitad, pagina.height), (mitad, 0, pagina.width, pagina.height)]
    lineas: list[str] = []
    for caja in cajas:
        texto = pagina.crop(caja).extract_text() or ""
        lineas.extend(linea.strip() for linea in texto.split("\n") if linea.strip())
    return lineas


def _decimal(texto: str) -> float:
    """Convierte un número con coma decimal («0,14») a float."""
    return float(texto.replace(",", "."))


class _ParserAnejo:
    """Va acumulando filas del anejo 1 línea a línea.

    Un nombre de municipio puede partirse en dos líneas del PDF: la primera no lleva valor
    y se une con la línea siguiente. Las líneas de provincia fijan la provincia de las filas.
    """

    def __init__(
        self, ciudades_autonomas: frozenset[str], nombres_incompletos: frozenset[str]
    ) -> None:
        self._ciudades = ciudades_autonomas
        self._incompletos = nombres_incompletos
        self._provincia: str | None = None
        self._fragmento: str | None = None
        self.filas: list[dict[str, Any]] = []
        self.anomalias: list[str] = []

    def procesar(self, linea: str) -> None:
        """Incorpora una línea del PDF al resultado."""
        if PATRON_RUIDO.search(linea):
            return
        if linea.startswith(PREFIJO_PROVINCIA):
            self._provincia = linea.removeprefix(PREFIJO_PROVINCIA)
            self._fragmento = None
            return
        coincidencia = PATRON_FILA.match(linea)
        if coincidencia is None:
            self._guardar_fragmento(linea)
            return
        self._emitir_fila(
            coincidencia.group("nombre"), coincidencia.group("ab"), coincidencia.group("k")
        )

    def finalizar(self) -> None:
        """Cierra el parser y registra el fragmento que quedara sin valor al final."""
        if self._fragmento is not None:
            self.anomalias.append(f"nombre sin valor al final del anejo: «{self._fragmento}»")
            self._fragmento = None

    def _guardar_fragmento(self, linea: str) -> None:
        """Guarda una línea sin valor como posible primera parte de un nombre partido."""
        if PATRON_DIGITO.search(linea):
            self.anomalias.append(f"línea no reconocida: «{linea}»")
            return
        if self._fragmento is not None:
            self.anomalias.append(f"nombre sin valor: «{self._fragmento}»")
        self._fragmento = linea

    def _emitir_fila(self, nombre_parcial: str, ab: str, k: str) -> None:
        """Añade la fila uniendo el nombre con el fragmento anterior, si lo hay."""
        nombre = self._unir_con_fragmento(nombre_parcial)
        if not nombre:
            self.anomalias.append(f"fila sin nombre (ab {ab})")
            return
        provincia = nombre if nombre in self._ciudades else self._provincia
        if provincia is None:
            self.anomalias.append(f"municipio sin provincia: «{nombre}»")
            return
        self.filas.append(
            {
                "provincia": provincia,
                "municipio": nombre,
                "ab_g": _decimal(ab),
                "coef_contribucion_k": _decimal(k),
            }
        )

    def _unir_con_fragmento(self, nombre_parcial: str) -> str:
        """Une el fragmento pendiente con el nombre de la línea actual y lo consume."""
        fragmento, self._fragmento = self._fragmento, None
        if fragmento is None:
            return nombre_parcial
        if fragmento in self._incompletos:
            self.anomalias.append(f"nombre incompleto descartado: «{fragmento}»")
            return nombre_parcial
        if not nombre_parcial:
            return fragmento
        separador = "" if fragmento.endswith("/") else " "
        return f"{fragmento}{separador}{nombre_parcial}"


# --- Normalización de nombres --------------------------------------------------------------


def quitar_acentos(texto: str) -> str:
    """Quita diacríticos conservando las letras base (``ñ`` pasa a ``n``)."""
    descompuesto = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in descompuesto if not unicodedata.combining(c))


def _sin_articulo_final(texto: str, articulos: frozenset[str]) -> str:
    """Quita un artículo colocado tras la coma («ejido, el» -> «ejido»)."""
    coincide = _RE_COMA_FINAL.match(texto)
    if coincide and _RE_SEPARADORES.sub("", coincide["resto"]).strip() in articulos:
        return coincide["nombre"].strip()
    return texto


def _sin_articulo_inicial(texto: str, articulos: frozenset[str]) -> str:
    """Quita el primer token si es un artículo y queda algo más tras él."""
    partes = texto.split(" ", 1)
    if len(partes) == 2 and partes[0] in articulos:
        return partes[1]
    return texto


def _clave_variante(variante: str, articulos: frozenset[str]) -> str:
    """Clave normalizada de una sola variante del nombre (sin «/»)."""
    texto = quitar_acentos(variante).lower().strip()
    texto = _RE_ARTICULO_PARENTESIS.sub(
        lambda m: "" if m["art"] in articulos else m[0],
        texto,
    )
    texto = _sin_articulo_final(texto, articulos)
    texto = _RE_SEPARADORES.sub(" ", texto).replace(",", " ")
    texto = _RE_ESPACIOS.sub(" ", texto).strip()
    texto = _RE_CONJUNCION_Y.sub(" i ", f" {texto} ").strip()
    return _sin_articulo_inicial(texto, articulos)


def claves_nombre(nombre: str, articulos: frozenset[str] = ARTICULOS) -> frozenset[str]:
    """Claves de emparejado de un nombre: una por cada variante separada por «/».

    >>> sorted(claves_nombre("ALCOY/ALCOI", frozenset({"el"})))
    ['alcoi', 'alcoy']
    """
    variantes = (v for v in nombre.split(SEPARADOR_VARIANTES) if v.strip())
    claves = {_clave_variante(v, articulos) for v in variantes}
    return frozenset(c for c in claves if c)


# --- Emparejado ----------------------------------------------------------------------------


def mapa_provincias(
    municipios: pd.DataFrame, provincias_sismo: list[str], parametros: ParametrosEmparejado
) -> dict[str, str]:
    """Traduce cada nombre de provincia del anejo a su ``cpro`` (código INE de 2 cifras).

    Primero por nombre normalizado (con variantes «/») y, si no coincide, por la tabla
    ``provincias_alias``. Lanza ``ValueError`` si alguna queda sin código.
    """
    por_clave: dict[str, str] = {}
    pares = municipios[["cpro", "provincia"]].drop_duplicates()
    for cpro, nombre in zip(pares["cpro"], pares["provincia"], strict=True):
        for clave in claves_nombre(nombre, parametros.articulos):
            por_clave[clave] = cpro
    resultado: dict[str, str] = {}
    for nombre in provincias_sismo:
        claves = claves_nombre(nombre, parametros.articulos)
        cpro = next((por_clave[c] for c in claves if c in por_clave), None)
        cpro = cpro or next(
            (parametros.provincias_alias[c] for c in claves if c in parametros.provincias_alias),
            None,
        )
        if cpro is None:
            raise ValueError(f"Provincia del anejo sin código INE: {nombre!r}")
        resultado[nombre] = cpro
    return resultado


def _indice_claves(
    municipios: pd.DataFrame, articulos: frozenset[str]
) -> dict[str, dict[str, str]]:
    """Índice ``cpro -> {clave de nombre -> codigo_ine}`` de la tabla de municipios."""
    indice: dict[str, dict[str, str]] = {}
    for fila in municipios.itertuples(index=False):
        provincia = indice.setdefault(fila.cpro, {})
        for clave in claves_nombre(fila.nombre, articulos):
            provincia.setdefault(clave, fila.codigo_ine)
    return indice


def _palabras_contenidas(corta: str, larga: str) -> bool:
    """``True`` si ``corta`` aparece en ``larga`` como secuencia de palabras completas."""
    return f" {corta} " in f" {larga} "


def _buscar(
    municipio: str, cpro: str, indice: dict[str, dict[str, str]], parametros: ParametrosEmparejado
) -> tuple[str | None, str]:
    """Busca el ``codigo_ine`` de un nombre del anejo; devuelve ``(None, '')`` si no hay."""
    claves_prov = indice[cpro]
    claves = claves_nombre(municipio, parametros.articulos)
    for clave in sorted(claves):
        if clave in claves_prov:
            return claves_prov[clave], "exacto"
    minimo = parametros.longitud_minima_contencion
    candidatos = {
        codigo
        for clave in claves
        if len(clave) >= minimo
        for otra, codigo in claves_prov.items()
        if _palabras_contenidas(clave, otra)
        or (len(otra) >= minimo and _palabras_contenidas(otra, clave))
    }
    if len(candidatos) == 1:
        return next(iter(candidatos)), "contencion"
    parecidos = {
        codigo
        for clave in claves
        for otra, codigo in claves_prov.items()
        if SequenceMatcher(None, clave, otra).ratio() >= parametros.similitud_minima
    }
    if len(parecidos) == 1:
        return next(iter(parecidos)), "similitud"
    return None, ""


def emparejar_sismicidad(
    municipios: pd.DataFrame,
    anejo: pd.DataFrame,
    parametros: ParametrosEmparejado | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Asigna ``sismicidad_ab_g`` y ``sismicidad_listado`` a cada municipio.

    ``municipios`` necesita ``codigo_ine``, ``nombre``, ``cpro`` y ``provincia``; ``anejo``,
    ``provincia``, ``municipio`` y ``ab_g``. Cada fila del anejo se empareja por orden: alias
    manual, clave exacta, contención de palabras y similitud de texto (las dos últimas solo si
    dan un único candidato en la provincia). Si un municipio tiene varias filas se queda con
    el mayor ``ab``.

    Devuelve ``(resultado, detalle, sin_emparejar)``: ``resultado`` con una fila por
    ``codigo_ine``; ``detalle`` con ``provincia``, ``municipio``, ``codigo_ine`` y ``metodo`` de
    cada fila emparejada, y ``sin_emparejar`` con las filas del anejo sin municipio.
    """
    parametros = parametros or ParametrosEmparejado()
    provincias = mapa_provincias(municipios, anejo["provincia"].unique().tolist(), parametros)
    indice = _indice_claves(municipios, parametros.articulos)
    detalle: list[dict[str, str]] = []
    sin_emparejar: list[int] = []
    valores: dict[str, float] = {}
    for pos, fila in enumerate(anejo.itertuples(index=False)):
        cpro = provincias[fila.provincia]
        alias = parametros.nombres_alias.get(f"{fila.provincia}|{fila.municipio}")
        codigo, metodo = (
            (alias, "alias") if alias else _buscar(fila.municipio, cpro, indice, parametros)
        )
        if codigo is None:
            sin_emparejar.append(pos)
            continue
        valores[codigo] = max(valores.get(codigo, 0.0), float(fila.ab_g))
        detalle.append(
            {
                "provincia": fila.provincia,
                "municipio": fila.municipio,
                "codigo_ine": codigo,
                "metodo": metodo,
            }
        )
    resultado = municipios[["codigo_ine"]].copy()
    resultado["sismicidad_ab_g"] = resultado["codigo_ine"].map(valores).fillna(VALOR_NO_LISTADO)
    resultado["sismicidad_listado"] = resultado["codigo_ine"].isin(valores)
    return resultado, pd.DataFrame(detalle), anejo.iloc[sin_emparejar].reset_index(drop=True)


@dataclass
class ResumenSismicidad:
    """Cifras de la sismicidad para imprimir en la CLI."""

    municipios: int
    municipios_listados: int
    ab_maxima_g: float
    filas_anejo: int
    filas_emparejadas: int
    sin_emparejar: list[str]

    @property
    def correcto(self) -> bool:
        """Todas las filas del anejo han encontrado su municipio."""
        return not self.sin_emparejar


def ejecutar() -> ResumenSismicidad:
    """Descarga el anejo (si falta), lo empareja con los municipios y escribe el parquet.

    Escribe ``data/processed/sismicidad_municipios.parquet`` con una fila por municipio de
    ``municipios.parquet`` (``codigo_ine, sismicidad_ab_g, sismicidad_listado``).
    """
    config.asegurar_directorios()
    anejo = pd.read_parquet(descargar())
    municipios = pd.read_parquet(
        config.PROCESSED_DIR / "municipios.parquet",
        columns=["codigo_ine", "nombre", "cpro", "provincia"],
    )
    resultado, detalle, sin_emparejar = emparejar_sismicidad(municipios, anejo)
    log.info(
        "Sismicidad: %d de %d filas del anejo emparejadas (%s)",
        len(detalle),
        len(anejo),
        detalle["metodo"].value_counts().to_dict(),
    )
    for fila in sin_emparejar.itertuples(index=False):
        log.warning("Sin emparejar en el anejo: %s | %s", fila.provincia, fila.municipio)
    resultado.to_parquet(config.PROCESSED_DIR / "sismicidad_municipios.parquet", index=False)
    return ResumenSismicidad(
        municipios=len(resultado),
        municipios_listados=int(resultado["sismicidad_listado"].sum()),
        ab_maxima_g=float(resultado["sismicidad_ab_g"].max()),
        filas_anejo=len(anejo),
        filas_emparejadas=len(detalle),
        sin_emparejar=[f"{f.provincia}|{f.municipio}" for f in sin_emparejar.itertuples()],
    )
