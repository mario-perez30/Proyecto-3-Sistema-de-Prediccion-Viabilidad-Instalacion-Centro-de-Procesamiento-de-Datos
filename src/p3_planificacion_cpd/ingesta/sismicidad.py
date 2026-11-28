"""Ingesta de la aceleración sísmica básica por municipio (Anejo 1 de la NCSR-02).

Descarga el PDF oficial del BOE, extrae con pdfplumber la tabla de municipios con ab ≥ 0,04 g
(provincia, municipio, ab_g, coeficiente K) y la guarda como Parquet en `data/bronze/sismicidad/`.
Los nombres se dejan tal como vienen en el PDF; el emparejamiento con códigos INE es de limpieza.
"""

import logging
import re
from pathlib import Path
from typing import Any

import pandas as pd
import pdfplumber

from p3_planificacion_cpd import rutas
from p3_planificacion_cpd.config import cargar_yaml
from p3_planificacion_cpd.ingesta.http import descargar_fichero, guardar_meta

logger = logging.getLogger(__name__)

FUENTE = "sismicidad"
CONFIG_FUENTE = "fuentes/sismicidad"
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


def descargar(forzar: bool = False) -> Path:
    """Descarga el PDF del Anejo 1 y escribe la tabla de aceleración sísmica en Parquet.

    Es idempotente: si la tabla ya existe y `forzar` es falso, no hace peticiones.
    Devuelve la carpeta `data/bronze/sismicidad/`.
    """
    config = cargar_yaml(CONFIG_FUENTE)
    carpeta = rutas.BRONZE / FUENTE
    ruta_tabla = carpeta / config["ficheros"]["tabla"]
    if not forzar and ruta_tabla.exists():
        return carpeta

    pdf = descargar_fichero(config["url_pdf"], carpeta / config["ficheros"]["pdf"], forzar=forzar)
    tabla = extraer_tabla(pdf, config)
    tabla.to_parquet(ruta_tabla, index=False)
    guardar_meta(
        carpeta,
        fuente=FUENTE,
        url=config["url_pdf"],
        licencia=config["licencia"],
        descripcion=config["descripcion"],
        filas=len(tabla),
    )
    logger.info("Sismicidad: %d municipios con ab >= 0,04 g", len(tabla))
    return carpeta


def extraer_tabla(pdf: Path, config: dict[str, Any]) -> pd.DataFrame:
    """Lee las páginas del Anejo 1 de `pdf` y devuelve la tabla de municipios.

    Las anomalías (líneas sin valor o sin provincia) se registran como avisos en el log.
    """
    lineas = _lineas_del_anejo(pdf, config["pagina_inicial"], config["pagina_final"])
    parser = _ParserAnejo(
        ciudades_autonomas=frozenset(config["ciudades_autonomas"]),
        nombres_incompletos=frozenset(config["nombres_incompletos"]),
    )
    for linea in lineas:
        parser.procesar(linea)
    parser.finalizar()
    for anomalia in parser.anomalias:
        logger.warning("Sismicidad (PDF): %s", anomalia)
    return pd.DataFrame(parser.filas, columns=COLUMNAS_TABLA)


def _lineas_del_anejo(pdf: Path, pagina_inicial: int, pagina_final: int) -> list[str]:
    """Devuelve las líneas de texto de las páginas indicadas (1-based, ambas incluidas)."""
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


def _es_ruido(linea: str) -> bool:
    """Indica si la línea es una cabecera, un pie o un título del anejo."""
    return PATRON_RUIDO.search(linea) is not None


def _decimal(texto: str) -> float:
    """Convierte un número con coma decimal («0,14») a float."""
    return float(texto.replace(",", "."))


class _ParserAnejo:
    """Va acumulando filas del Anejo 1 línea a línea.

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
        if _es_ruido(linea):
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


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    descargar()
