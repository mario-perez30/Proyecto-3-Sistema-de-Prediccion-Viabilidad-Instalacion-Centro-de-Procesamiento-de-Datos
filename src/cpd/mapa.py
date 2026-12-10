"""Lógica pura del mapa clicable y de la ficha del municipio (sin streamlit).

Recibe la tabla que devuelve :func:`cpd.viabilidad.puntuar` (una fila por municipio, con
``codigo_ine``, ``puntuacion`` 0-100, ``excluido``, ``ranking``, ``nota_<dimension>``…) y
prepara: los colores de cada polígono, el buscador por nombre, la lectura del clic y los datos
de la ficha. La parte de pantalla está en :mod:`cpd.dashboard_mapa`.
"""

from __future__ import annotations

import json
import unicodedata
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from cpd.formatos import SIN_DATO, fmt_num
from cpd.idioma import t, traducir_motivo

CLAVE = "codigo_ine"
#: Texto de cada dimensión de la puntuación (las de ``viabilidad.PESOS_DIMENSION``).
ETIQUETA_DIMENSION: dict[str, str] = {
    "clima": "Clima",
    "energia": "Energía",
    "conectividad": "Conectividad",
    "talento": "Talento",
    "transporte": "Transporte",
    "suelo": "Suelo",
    "agua": "Agua",
}
NOTA_MIN = 0.0
NOTA_MAX = 100.0
ALFA_POLIGONO = 215
COLOR_SIN_DATO = (200, 200, 200, 160)
#: La frontera de cada municipio es su propio color oscurecido: de lejos se funde con el
#: relleno (el mapa conserva la escala) y de cerca perfila cada término municipal.
FACTOR_OSCURECER_BORDE = 0.55
ALFA_BORDE = 255
Rampa = tuple[tuple[int, int, int], ...]
#: Rampa de un solo tono (claro -> oscuro): más oscuro = mejor nota.
RAMPA_NOTA: Rampa = ((235, 243, 251), (107, 174, 214), (8, 48, 107))
#: Escala de color de menos a más viable para el ranking (de rojo a verde, «semáforo»;
#: paleta RdYlGn de ColorBrewer, 5 clases).
RAMPA_SEMAFORO: Rampa = (
    (215, 48, 39),
    (252, 141, 89),
    (254, 224, 139),
    (145, 207, 96),
    (26, 152, 80),
)
#: Modo daltónico: viridis (de morado oscuro a amarillo). Es perceptualmente uniforme y se
#: distingue con protanopía, deuteranopía y tritanopía, y también en escala de grises.
RAMPA_DALTONICO: Rampa = (
    (68, 1, 84),
    (59, 82, 139),
    (33, 145, 140),
    (94, 201, 98),
    (253, 231, 37),
)
#: Vista única del mapa (decisión I24): (latitud, longitud, zoom). Las Canarias se dibujan
#: desplazadas en un recuadro abajo a la izquierda, como en los mapas del INE.
#: El zoom inicial es bajo a propósito: deck.gl lo sube hasta que ``LIMITES_MAPA`` llena el
#: mapa, así que el encuadre de partida (España con el recuadro) se adapta al ancho de pantalla.
VISTA_INICIAL: tuple[float, float, float] = (38.7, -3.2, 3.0)  # centro de España + recuadro
#: Zoom mínimo: con los límites, no deja alejarse más allá de España con el recuadro.
ZOOM_MINIMO = 3.0
ZOOM_MAXIMO = 12.0
#: El mapa no se puede arrastrar fuera de este recuadro ((oeste, sur), (este, norte)): España y
#: el recuadro de Canarias (de -10,8 a 4,4 de longitud y de 33,25 a 43,8 de latitud) con un
#: margen de 2,5° y 2°. deck.gl llena el mapa con los límites y recorta el lado que sobra según
#: la forma del mapa; con este margen, todo el contenido se ve si el mapa mide de ancho entre
#: 0,83 y 1,46 veces su alto (sin margen, el recuadro de Canarias quedaba cortado).
LIMITES_MAPA: tuple[tuple[float, float], tuple[float, float]] = ((-13.3, 31.25), (6.9, 45.8))
#: Provincias canarias (Las Palmas y Santa Cruz de Tenerife): primeros dígitos del código INE.
PROVINCIAS_CANARIAS = ("35", "38")
#: Grados que se suman a (longitud, latitud) de Canarias para llevarlas al recuadro, abajo a
#: la izquierda de la península (las islas van de -18,2 a -13,4 de longitud y de 27,6 a 29,4
#: de latitud). El recuadro tapa la costa de Marruecos, que no forma parte del análisis.
DESPLAZAMIENTO_CANARIAS: tuple[float, float] = (7.57, 5.81)
#: Recuadro de Canarias ya desplazadas: (oeste, sur, este, norte).
MARCO_CANARIAS: tuple[float, float, float, float] = (-10.8, 33.25, -5.65, 35.45)
#: Un punto con latitud y longitud por debajo de estas está en Canarias (CPD existentes).
LATITUD_MAXIMA_CANARIAS = 30.0
LONGITUD_MAXIMA_CANARIAS = -13.0
MAX_RESULTADOS_BUSQUEDA = 25
ESCALA_MINIMA = 1e-9
TEXTO_EXCLUIDO = "Excluido"
#: Lectura conjunta de la nota (idoneidad del sitio) y el parecido al mercado (modelo M4):
#: «alto» es una nota de 7 o más sobre 10 y un parecido de 90 o más: el 90 % de los municipios
#: que ya tienen un CPD supera ese percentil (``models/validacion/probabilidad_municipios.csv``).
NOTA_ALTA = 7.0
PARECIDO_ALTO = 90.0
LECTURAS_MERCADO: dict[tuple[bool, bool], str] = {
    (True, True): "Buen sitio y ya hay mercado: zona consolidada.",
    (True, False): (
        "Buen sitio donde aún no hay mercado: posible oportunidad; conviene comprobar el suelo "
        "y la capacidad de la red."
    ),
    (False, True): "Se parece a donde ya hay CPD, pero el sitio puntúa peor: mira el punto débil.",
    (False, False): "Ni buena nota ni parecido a donde ya hay CPD.",
}


def etiqueta_dimension(dimension: str) -> str:
    """Nombre legible de una dimensión (la propia clave si no está en la lista)."""
    return t(ETIQUETA_DIMENSION.get(dimension, dimension.capitalize()))


def dimensiones_con_nota(tabla: pd.DataFrame) -> list[str]:
    """Dimensiones que tienen columna ``nota_<dimension>`` en la tabla."""
    return [d for d in ETIQUETA_DIMENSION if f"nota_{d}" in tabla.columns]


def leer_geometrias(ruta: Path) -> list[dict[str, Any]]:
    """Features del GeoJSON del mapa (``cpd.etl.geometrias``) con la propiedad ``codigo_ine``.

    Raises:
        FileNotFoundError: si el fichero no existe.
    """
    if not ruta.is_file():
        raise FileNotFoundError(f"Falta {ruta.name}: lo genera cpd.etl.geometrias")
    with ruta.open(encoding="utf-8") as fichero:
        return json.load(fichero)["features"]


def _desplazar(coordenadas: Any, dx: float, dy: float) -> Any:
    """Suma ``(dx, dy)`` a cada punto de una lista anidada de coordenadas GeoJSON."""
    if coordenadas and isinstance(coordenadas[0], (int, float)):
        return [coordenadas[0] + dx, coordenadas[1] + dy, *coordenadas[2:]]
    return [_desplazar(c, dx, dy) for c in coordenadas]


def es_canarias(codigo_ine: str) -> bool:
    """El municipio está en una de las dos provincias canarias."""
    return str(codigo_ine).startswith(PROVINCIAS_CANARIAS)


def recolocar_canarias(geometrias: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Copia de las geometrías con Canarias desplazadas al recuadro (el resto, tal cual)."""
    dx, dy = DESPLAZAMIENTO_CANARIAS
    return [
        {**f, "geometry": {**f["geometry"], "coordinates": _desplazar(f["geometry"]["coordinates"], dx, dy)}}
        if es_canarias(f["properties"][CLAVE])
        else dict(f)
        for f in geometrias
    ]  # fmt: skip


def recolocar_punto(latitud: float, longitud: float) -> tuple[float, float]:
    """(latitud, longitud) de un punto en el mapa: si cae en Canarias, dentro del recuadro."""
    if latitud < LATITUD_MAXIMA_CANARIAS and longitud < LONGITUD_MAXIMA_CANARIAS:
        dx, dy = DESPLAZAMIENTO_CANARIAS
        return latitud + dy, longitud + dx
    return latitud, longitud


def contorno_marco_canarias() -> list[list[float]]:
    """Rectángulo cerrado (lon, lat) del recuadro de Canarias, para dibujarlo como línea."""
    oeste, sur, este, norte = MARCO_CANARIAS
    return [[oeste, sur], [este, sur], [este, norte], [oeste, norte], [oeste, sur]]


# --------------------------------------------------------------------------- color
@dataclass(frozen=True)
class CapaMapa:
    """Valores a pintar (serie por ``codigo_ine``) y su etiqueta; NaN = sin color."""

    valores: pd.Series
    etiqueta: str


def definir_capa(tabla: pd.DataFrame, dimension: str | None = None) -> CapaMapa:
    """Puntuación global o nota de una dimensión; los municipios excluidos quedan sin valor."""
    if dimension is not None:
        columna = f"nota_{dimension}"
        etiqueta = t("Nota de {dimension}", dimension=etiqueta_dimension(dimension).lower())
    elif "calificacion" in tabla.columns:  # nota final de 1 a 10 (viabilidad.calificacion)
        columna, etiqueta = "calificacion", t("Nota (1-10)")
    else:
        columna, etiqueta = "puntuacion", t("Puntuación")
    if columna not in tabla.columns:
        raise KeyError(f"La tabla no tiene la columna {columna}")
    valores = tabla[columna].astype(float).where(~tabla["excluido"])
    return CapaMapa(pd.Series(valores.to_numpy(), index=tabla[CLAVE].to_numpy()), etiqueta)


def colores_rgba(
    valores: np.ndarray,
    rampa: Sequence[tuple[int, int, int]] = RAMPA_NOTA,
    minimo: float = NOTA_MIN,
    maximo: float = NOTA_MAX,
) -> np.ndarray:
    """Colores RGBA ``(n, 4)`` ``uint8`` por interpolación lineal en la rampa; NaN -> gris."""
    escala = np.nan_to_num(
        np.clip((valores - minimo) / max(maximo - minimo, ESCALA_MINIMA), 0.0, 1.0)
    )
    posiciones = np.linspace(0.0, 1.0, len(rampa))
    canales = [np.interp(escala, posiciones, [color[c] for color in rampa]) for c in range(3)]
    rgba = np.empty((len(valores), 4), dtype=np.uint8)
    rgba[:, :3] = np.column_stack(canales).round().astype(np.uint8)
    rgba[:, 3] = ALFA_POLIGONO
    rgba[np.isnan(valores)] = COLOR_SIN_DATO
    return rgba


def rango_de_valores(capa: CapaMapa) -> tuple[float, float]:
    """Mínimo y máximo de los valores pintados (sin excluidos), para estirar la escala.

    Si no hay valores o son todos iguales, devuelve la escala completa (0, 100).
    """
    valores = capa.valores.dropna()
    if valores.empty or valores.min() == valores.max():
        return NOTA_MIN, NOTA_MAX
    return float(valores.min()), float(valores.max())


def degradado_css(rampa: Rampa) -> str:
    """``linear-gradient`` CSS de izquierda (nota baja) a derecha (nota alta) para la leyenda."""
    paradas = ", ".join(f"rgb({r}, {g}, {b})" for r, g, b in rampa)
    return f"linear-gradient(to right, {paradas})"


def colores_borde(rellenos: np.ndarray) -> np.ndarray:
    """Color de frontera ``(n, 4)`` ``uint8``: el del relleno oscurecido y opaco."""
    bordes = rellenos.copy()
    bordes[:, :3] = (rellenos[:, :3] * FACTOR_OSCURECER_BORDE).round().astype(np.uint8)
    bordes[:, 3] = ALFA_BORDE
    return bordes


def texto_valor(valor: float, etiqueta: str, motivo: str = "") -> str:
    """Texto del tooltip: ``Puntuación: 63,2`` o el motivo de exclusión."""
    if np.isnan(valor):
        return (
            f"{t(TEXTO_EXCLUIDO)}: {traducir_motivo(motivo)}"
            if motivo
            else f"{etiqueta}: {SIN_DATO}"
        )
    return f"{etiqueta}: {fmt_num(valor, 1)}"


def construir_features(
    geometrias: Sequence[Mapping[str, Any]],
    tabla: pd.DataFrame,
    capa: CapaMapa,
    rampa: Rampa = RAMPA_NOTA,
    rango: tuple[float, float] | None = None,
) -> list[dict[str, Any]]:
    """Features con ``color`` y ``texto`` por municipio (reutiliza las geometrías sin copiarlas).

    Args:
        rampa: escala de color de la nota más baja a la más alta.
        rango: valores que corresponden al primer y al último color (por defecto, 0 y 100).
    """
    codigos = [f["properties"][CLAVE] for f in geometrias]
    indexada = tabla.set_index(CLAVE)
    valores = capa.valores.reindex(codigos).to_numpy(dtype=float)
    motivos = indexada["motivo_exclusion"].reindex(codigos).fillna("").tolist()
    nombres = indexada["nombre"].reindex(codigos).fillna("").tolist()
    minimo, maximo = rango if rango is not None else (NOTA_MIN, NOTA_MAX)
    rellenos = colores_rgba(valores, rampa, minimo, maximo)
    colores = rellenos.tolist()
    bordes = colores_borde(rellenos).tolist()
    return [
        {
            "type": "Feature",
            "geometry": f["geometry"],
            "properties": {
                CLAVE: codigo,
                "nombre": nombre or f["properties"].get("nombre", ""),
                "texto": texto_valor(valor, capa.etiqueta, motivo),
                "color": color,
                "borde": borde,
            },
        }
        for f, codigo, nombre, valor, motivo, color, borde in zip(
            geometrias, codigos, nombres, valores, motivos, colores, bordes, strict=True
        )
    ]


# --------------------------------------------------------------------------- clic y búsqueda
def codigo_de_seleccion(seleccion: Any) -> str | None:
    """``codigo_ine`` del municipio elegido con clic (estado de ``st.pydeck_chart``)."""
    objetos = getattr(seleccion, "objects", None)
    if objetos is None and isinstance(seleccion, Mapping):
        objetos = seleccion.get("objects")
    if not objetos:
        return None
    for elegidos in objetos.values():
        for objeto in elegidos:
            propiedades = objeto.get("properties", objeto)
            if CLAVE in propiedades:
                return str(propiedades[CLAVE])
    return None


def _sin_acentos(texto: str) -> str:
    normal = unicodedata.normalize("NFKD", texto.strip().lower())
    return "".join(c for c in normal if not unicodedata.combining(c))


def buscar_municipios(
    tabla: pd.DataFrame, texto: str, maximo: int = MAX_RESULTADOS_BUSQUEDA
) -> pd.DataFrame:
    """Municipios cuyo nombre contiene ``texto`` (sin mayúsculas ni acentos).

    Primero los que empiezan por el texto y luego por ranking (los excluidos, al final).
    """
    clave = _sin_acentos(texto)
    if not clave:
        return tabla.iloc[0:0]
    nombres = tabla["nombre"].map(_sin_acentos)
    coincide = nombres.str.contains(clave, regex=False)
    candidatos = tabla[coincide].assign(
        _empieza=nombres[coincide].str.startswith(clave),
        _puesto=tabla.loc[coincide, "ranking"].astype(float).fillna(np.inf),
    )
    ordenados = candidatos.sort_values(["_empieza", "_puesto"], ascending=[False, True])
    return ordenados.drop(columns=["_empieza", "_puesto"]).head(maximo)


# --------------------------------------------------------------------------- ficha
@dataclass(frozen=True)
class FichaMunicipio:
    """Lo que la ficha muestra de un municipio (los costes están en ``cpd.ficha_costes``)."""

    codigo_ine: str
    nombre: str
    provincia: str
    ccaa: str
    poblacion: float | None
    puntuacion: float | None
    ranking: int | None
    total_candidatos: int
    excluido: bool
    motivo_exclusion: str
    notas: dict[str, float]
    punto_fuerte: str | None
    punto_debil: str | None
    #: Variables sin dato que puntúan con la nota neutra (``None`` si no falta ninguna).
    variables_sin_dato: str | None = None
    #: Nota de 1 a 10 y puestos p05-p95 si cambian los pesos (``None`` si la tabla no los trae).
    calificacion: float | None = None
    puesto_p05: int | None = None
    puesto_p95: int | None = None
    #: Percentil 0-100 del parecido a los municipios con CPD (modelo M4, :mod:`cpd.mercado`).
    parecido_mercado: float | None = None
    #: Indicadores de contexto con dato (columna → valor), en el orden de INDICADORES_CONTEXTO.
    contexto: dict[str, float] = field(default_factory=dict)


@dataclass(frozen=True)
class IndicadorContexto:
    """Un indicador del municipio que se muestra en la ficha pero no entra en la nota."""

    columna: str
    etiqueta: str  # en castellano; se traduce al mostrarlo
    unidad: str
    decimales: int
    ayuda: str


#: Indicadores de contexto de la ficha (decisión I19), en el orden en que se muestran.
INDICADORES_CONTEXTO: tuple[IndicadorContexto, ...] = (
    IndicadorContexto(
        "pct_inundable_t100",
        "Zona inundable",
        "%",
        1,
        "Superficie del municipio dentro de la lámina de inundación de 100 años del SNCZI "
        "(MITECO). 0 = sin zona inundable cartografiada, lo que no descarta el riesgo",
    ),
    IndicadorContexto(
        "humedad_media_pct",
        "Humedad media",
        "%",
        0,
        "Estación de AEMET más cercana que la mide (2023-2025). Con humedad alta rinde menos la "
        "refrigeración evaporativa",
    ),
    IndicadorContexto(
        "racha_max_ms",
        "Racha máxima",
        "m/s",
        0,
        "Mayor racha de 2023-2025 en la estación de AEMET más cercana que mide viento; sirve "
        "para dimensionar cubiertas y equipos exteriores",
    ),
    IndicadorContexto(
        "paro_registrado_pct",
        "Paro registrado",
        "%",
        1,
        "Media de 2025 del paro registrado (SEPE) sobre la población de 18 a 64 años (INE). "
        "No es la tasa de paro de la EPA: sirve para comparar municipios",
    ),
    IndicadorContexto(
        "pct_65_mas",
        "Mayores de 65",
        "%",
        1,
        "Envejecimiento de la población (INE, Atlas de Distribución de Renta)",
    ),
    IndicadorContexto(
        "renta_neta_persona_eur",
        "Renta por persona",
        "€",
        0,
        "Renta neta media anual por persona (INE, Atlas de Distribución de Renta)",
    ),
)
#: Por encima de este % de superficie inundable, la ficha muestra un aviso.
INUNDABLE_AVISO_PCT = 5.0


def lectura_mercado(calificacion: float | None, parecido: float | None) -> str | None:
    """Texto (en castellano, se traduce al mostrarlo) que cruza la nota con el parecido."""
    if calificacion is None or parecido is None:
        return None
    return LECTURAS_MERCADO[(calificacion >= NOTA_ALTA, parecido >= PARECIDO_ALTO)]


def _numero(valor: Any) -> float | None:
    return None if valor is None or pd.isna(valor) else float(valor)


def _entero_o_none(valor: Any) -> int | None:
    numero = _numero(valor)
    return None if numero is None else round(numero)


def _texto_o_none(valor: Any) -> str | None:
    return None if valor is None or pd.isna(valor) else str(valor)


def construir_ficha(tabla: pd.DataFrame, codigo_ine: str) -> FichaMunicipio | None:
    """Ficha de ``codigo_ine`` o ``None`` si no está en la tabla."""
    filas = tabla.loc[tabla[CLAVE] == codigo_ine]
    if filas.empty:
        return None
    fila = filas.iloc[0]
    ranking = _numero(fila.get("ranking"))
    notas = {
        d: float(fila[f"nota_{d}"])
        for d in dimensiones_con_nota(tabla)
        if pd.notna(fila[f"nota_{d}"])
    }
    return FichaMunicipio(
        codigo_ine=codigo_ine,
        nombre=str(fila["nombre"]),
        provincia=str(fila.get("provincia", "")),
        ccaa=str(fila.get("ccaa", "")),
        poblacion=_numero(fila.get("poblacion")),
        puntuacion=_numero(fila.get("puntuacion")),
        ranking=None if ranking is None else int(ranking),
        total_candidatos=int((~tabla["excluido"]).sum()),
        excluido=bool(fila["excluido"]),
        motivo_exclusion=str(fila.get("motivo_exclusion", "")),
        notas=notas,
        punto_fuerte=_texto_o_none(fila.get("punto_fuerte")),
        punto_debil=_texto_o_none(fila.get("punto_debil")),
        variables_sin_dato=_texto_o_none(fila.get("variables_sin_dato")),
        calificacion=_numero(fila.get("calificacion")),
        puesto_p05=_entero_o_none(fila.get("puesto_p05")),
        puesto_p95=_entero_o_none(fila.get("puesto_p95")),
        parecido_mercado=_numero(fila.get("parecido_mercado")),
        contexto={
            i.columna: valor
            for i in INDICADORES_CONTEXTO
            if (valor := _numero(fila.get(i.columna))) is not None
        },
    )
