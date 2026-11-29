"""Lógica del dashboard sin streamlit: controles, notas, costes, colores del mapa y ficha."""

from __future__ import annotations

import dataclasses
import unicodedata
from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

import numpy as np
import pandas as pd

from p3_planificacion_cpd.app import ajustes
from p3_planificacion_cpd.app.datos import DatosApp
from p3_planificacion_cpd.app.formatos import SIN_DATO, fmt_meur, fmt_num
from p3_planificacion_cpd.config import cargar_pesos
from p3_planificacion_cpd.costes import (
    ParametrosCPD,
    avisos_encaje,
    calcular_costes,
    serie_opex,
)
from p3_planificacion_cpd.costes.modelo import PARTIDAS_CAPEX, PARTIDAS_OPEX
from p3_planificacion_cpd.enums import Dimension, PresetTamano, Terreno
from p3_planificacion_cpd.scoring import aplicar_pesos

CAMPO_CRISIS = "escenario_crisis"
COLUMNA_AVISOS = "avisos"
ESCALA_MINIMA = 1e-12


def crisis_disponible() -> bool:
    """True si `ParametrosCPD` ya trae el campo `escenario_crisis` (lo añade `costes/`)."""
    return CAMPO_CRISIS in {campo.name for campo in dataclasses.fields(ParametrosCPD)}


# --------------------------------------------------------------------------- controles
@dataclass(frozen=True)
class ControlesPanel:
    """Valores de los controles del panel lateral (el uso en porcentaje 0-100)."""

    potencia_it_mw: float
    tier: str
    refrigeracion: str
    uso_pct: float
    vida_util_anios: int
    terreno: str
    pue_objetivo: float | None = None
    fv_mwp: float = 0.0
    ingreso_eur_kw_mes: float | None = None
    escenario_crisis: bool = False


def valores_de_preset(preset: PresetTamano | str) -> dict[str, Any]:
    """Valores de los controles que rellena un preset de `config/presets.yaml`."""
    p = ParametrosCPD.desde_preset(preset)
    return {
        "potencia_it_mw": p.potencia_it_mw,
        "tier": p.tier.value,
        "refrigeracion": p.refrigeracion.value,
        "uso_pct": round(p.uso * 100),
        "vida_util_anios": p.vida_util_anios,
    }


def controles_de_preset(preset: PresetTamano | str) -> ControlesPanel:
    """Controles con los valores del preset y el resto por defecto (terreno en compra)."""
    return ControlesPanel(**valores_de_preset(preset), terreno=Terreno.COMPRA.value)


def parametros_desde_controles(controles: ControlesPanel) -> ParametrosCPD:
    """Construye `ParametrosCPD` desde los controles (compra/alquiler, PUE, FV, ingreso, crisis).

    Usa `desde_preset` como constructor validado; todos los campos los fija el panel. La crisis
    solo se pasa si el campo existe en `ParametrosCPD`.
    """
    cambios: dict[str, Any] = {
        "potencia_it_mw": controles.potencia_it_mw,
        "tier": controles.tier,
        "refrigeracion": controles.refrigeracion,
        "uso": controles.uso_pct / 100,
        "vida_util_anios": int(controles.vida_util_anios),
        "terreno": controles.terreno,
        "pue_objetivo": controles.pue_objetivo,
        "fv_mwp": controles.fv_mwp,
        "ingreso_eur_kw_mes": controles.ingreso_eur_kw_mes,
    }
    if crisis_disponible():
        cambios[CAMPO_CRISIS] = bool(controles.escenario_crisis)
    return ParametrosCPD.desde_preset(PresetTamano.EMPRESA, **cambios)


def pesos_por_defecto() -> dict[str, float]:
    """Pesos de `config/pesos.yaml` (perfil «CPD grande») con la dimensión como cadena."""
    return {dim.value: peso for dim, peso in cargar_pesos().items()}


# --------------------------------------------------------------------------- cálculo
def calcular_notas(datos: DatosApp, pesos: Mapping[str, float]) -> pd.DataFrame:
    """Nota por dimensión, global y ranking con los pesos dados (indexada por `cod_ine`)."""
    return aplicar_pesos(datos.notas, datos.identidad, pesos).set_index("cod_ine")


def calcular_tabla_costes(datos: DatosApp, params: ParametrosCPD) -> pd.DataFrame:
    """Costes y avisos de todos los municipios para un CPD, indexados por `cod_ine`."""
    costes = calcular_costes(datos.indicadores, params, datos.supuestos, datos.prevision)
    costes[COLUMNA_AVISOS] = avisos_encaje(datos.indicadores, params, datos.supuestos).to_numpy()
    return costes.set_index("cod_ine")


def tabla_municipios(notas: pd.DataFrame, costes: pd.DataFrame) -> pd.DataFrame:
    """Une notas y costes por `cod_ine`."""
    return notas.join(costes, how="left")


def _sin_acentos(texto: str) -> str:
    normal = unicodedata.normalize("NFKD", texto.strip().lower())
    return "".join(c for c in normal if not unicodedata.combining(c))


def buscar_municipios(
    tabla: pd.DataFrame, texto: str, maximo: int = ajustes.MAX_RESULTADOS_BUSQUEDA
) -> pd.DataFrame:
    """Municipios cuyo nombre contiene `texto` (sin distinguir mayúsculas ni acentos).

    Primero los que empiezan por el texto y luego por ranking.
    """
    clave = _sin_acentos(texto)
    if not clave:
        return tabla.iloc[0:0]
    nombres = tabla["nombre"].map(_sin_acentos)
    coincide = nombres.str.contains(clave, regex=False)
    candidatos = tabla[coincide].assign(_empieza=nombres[coincide].str.startswith(clave))
    ordenados = candidatos.sort_values(["_empieza", "ranking"], ascending=[False, True])
    return ordenados.drop(columns="_empieza").head(maximo)


def seleccionar(tabla: pd.DataFrame, cod_ine: str | None) -> pd.Series | None:
    """Fila del municipio `cod_ine` o None si no existe."""
    if cod_ine is None or cod_ine not in tabla.index:
        return None
    return tabla.loc[cod_ine]


def top_n(tabla: pd.DataFrame, n: int = ajustes.TOP_N) -> pd.DataFrame:
    """Los `n` mejores municipios por ranking con los pesos actuales."""
    return tabla.sort_values("ranking").head(n)


def codigo_de_seleccion(seleccion: Any) -> str | None:
    """`cod_ine` del municipio elegido con clic (estado de selección de `st.pydeck_chart`)."""
    objetos = getattr(seleccion, "objects", None)
    if objetos is None and isinstance(seleccion, Mapping):
        objetos = seleccion.get("objects")
    if not objetos:
        return None
    for elegidos in objetos.values():
        for objeto in elegidos:
            propiedades = objeto.get("properties", objeto)
            if "cod_ine" in propiedades:
                return str(propiedades["cod_ine"])
    return None


# --------------------------------------------------------------------------- mapa
class ColorearPor(StrEnum):
    """Variable que colorea el mapa."""

    GLOBAL = "Nota global"
    DIMENSION = "Nota de una dimensión"
    CAPEX = "CAPEX central"
    OPEX = "OPEX año 1"


Rampa = tuple[tuple[int, int, int], ...]


@dataclass(frozen=True)
class CapaMapa:
    """Valores a pintar: serie por `cod_ine`, rampa, escala y si es una nota o un coste."""

    valores: pd.Series
    etiqueta: str
    rampa: Rampa
    minimo: float
    maximo: float
    es_nota: bool


def definir_capa(
    tabla: pd.DataFrame, colorear: ColorearPor, dimension: str = Dimension.ENERGIA.value
) -> CapaMapa:
    """Elige la columna, la rampa (azul para notas, ámbar para costes) y la escala de color."""
    nota = (ajustes.RAMPA_NOTA, ajustes.NOTA_MIN, ajustes.NOTA_MAX, True)
    if colorear == ColorearPor.GLOBAL:
        return CapaMapa(tabla["nota_global"], "Nota global", *nota)
    if colorear == ColorearPor.DIMENSION:
        etiqueta = f"Nota de {ajustes.ETIQUETA_DIMENSION[dimension].lower()}"
        return CapaMapa(tabla[f"nota_{dimension}"], etiqueta, *nota)
    columna, etiqueta = (
        ("capex_total", "CAPEX central")
        if colorear == ColorearPor.CAPEX
        else ("opex_anio1", "OPEX año 1")
    )
    valores = tabla[columna]
    bajo, alto = np.nanpercentile(
        valores, [ajustes.PERCENTIL_COLOR_BAJO, ajustes.PERCENTIL_COLOR_ALTO]
    )
    return CapaMapa(valores, etiqueta, ajustes.RAMPA_COSTE, float(bajo), float(alto), False)


def colores_rgba(valores: np.ndarray, rampa: Rampa, minimo: float, maximo: float) -> np.ndarray:
    """Colores RGBA (n, 4, uint8) por interpolación lineal en la rampa; NaN -> gris."""
    escala = np.nan_to_num(
        np.clip((valores - minimo) / max(maximo - minimo, ESCALA_MINIMA), 0.0, 1.0)
    )
    posiciones = np.linspace(0.0, 1.0, len(rampa))
    canales = [np.interp(escala, posiciones, [color[c] for color in rampa]) for c in range(3)]
    rgba = np.empty((len(valores), 4), dtype=np.uint8)
    rgba[:, :3] = np.column_stack(canales).round().astype(np.uint8)
    rgba[:, 3] = ajustes.ALFA_POLIGONO
    rgba[np.isnan(valores)] = ajustes.COLOR_SIN_DATO
    return rgba


def texto_valor(capa: CapaMapa, valor: float) -> str:
    """Valor del tooltip: nota con un decimal o coste en M€."""
    if np.isnan(valor):
        return SIN_DATO
    return fmt_num(valor, 1) if capa.es_nota else fmt_meur(valor)


def construir_features(datos: DatosApp, capa: CapaMapa) -> list[dict[str, Any]]:
    """GeoJSON con color y texto por municipio (reutiliza las geometrías, sin copiarlas)."""
    valores = capa.valores.reindex(datos.codigos_mapa).to_numpy(dtype=float)
    colores = colores_rgba(valores, capa.rampa, capa.minimo, capa.maximo).tolist()
    return [
        {
            "type": "Feature",
            "geometry": feature["geometry"],
            "properties": {
                "cod_ine": feature["properties"]["cod_ine"],
                "nombre": feature["properties"]["nombre"],
                "texto": f"{capa.etiqueta}: {texto_valor(capa, valor)}",
                "color": color,
            },
        }
        for feature, valor, color in zip(datos.geometrias, valores, colores, strict=True)
    ]


# --------------------------------------------------------------------------- ficha
# (dimensión, columna silver, plantilla con {v}, decimales; -1 = fracción mostrada como %)
INDICADORES_CLAVE: tuple[tuple[str, str, str, int], ...] = (
    ("energia", "dist_subestacion_220kv_km", "Subestación 220 kV a {v} km", 1),
    ("energia", "dist_subestacion_400kv_km", "Subestación 400 kV a {v} km", 1),
    ("renovables", "pct_renovable", "{v} % de generación renovable en la zona", 0),
    ("agua", "estres_hidrico_label", "Estrés hídrico: {v}", 0),
    ("agua", "precio_agua_eur_m3", "Agua a {v} €/m³", 2),
    ("clima", "temp_media_anual", "Temperatura media anual de {v} °C", 1),
    ("clima", "dias_calor", "{v} días de calor al año", 0),
    ("conectividad", "cobertura_ftth", "Cobertura de fibra (FTTH) del {v}", -1),
    ("conectividad", "cobertura_1gbps", "Cobertura de 1 Gbps del {v}", -1),
    ("latencia", "dist_ixp_km", "Punto de intercambio (IXP) a {v} km", 0),
    ("sismicidad", "sismicidad_ab_g", "Aceleración sísmica básica de {v} g", 2),
    ("logistica", "dist_autopista_km", "Autopista a {v} km", 1),
    ("logistica", "dist_aeropuerto_km", "Aeropuerto a {v} km", 0),
    ("talento", "salario_medio_eur", "Salario medio de {v} €/año", 0),
    ("talento", "pct_estudios_superiores", "{v} % con estudios superiores", 0),
    ("terreno", "precio_suelo_urbano_eur_m2", "Suelo urbano a {v} €/m²", 0),
    ("terreno", "pendiente_media_pct", "Pendiente media del {v} %", 1),
)
DECIMALES_FRACCION = -1
TEXTO_SIN_DATO = "sin dato"


def _frase_indicador(plantilla: str, valor: Any, decimales: int) -> str:
    if valor is None or pd.isna(valor):
        return f"{plantilla.split(' {v}')[0].split(' a {v}')[0].split(':')[0]}: {TEXTO_SIN_DATO}"
    if isinstance(valor, str):
        return plantilla.format(v=valor)
    if decimales == DECIMALES_FRACCION:
        return plantilla.format(v=f"{fmt_num(float(valor) * 100, 0)} %")
    return plantilla.format(v=fmt_num(float(valor), decimales))


def indicadores_legibles(fila_indicadores: pd.Series) -> dict[str, list[str]]:
    """Frases por dimensión con los indicadores clave del municipio."""
    salida: dict[str, list[str]] = {dim.value: [] for dim in Dimension}
    for dimension, columna, plantilla, decimales in INDICADORES_CLAVE:
        valor = fila_indicadores.get(columna)
        salida[dimension].append(_frase_indicador(plantilla, valor, decimales))
    return salida


@dataclass(frozen=True)
class Rango:
    """Valor bajo, central y alto de una magnitud."""

    bajo: float
    central: float
    alto: float


@dataclass(frozen=True)
class Ficha:
    """Datos de la ficha de un municipio, ya listos para pintar."""

    cod_ine: str
    nombre: str
    provincia: str
    nota_global: float
    ranking: int
    total_municipios: int
    notas_dimension: dict[str, float]
    indicadores: dict[str, list[str]]
    avisos: list[str]
    capex: Rango
    capex_partidas: dict[str, float]
    opex: Rango
    opex_partidas: dict[str, float]
    coste_vida_util: Rango
    co2_t_anio: float
    roi: float | None
    payback_anios: float | None


def construir_ficha(tabla: pd.DataFrame, indicadores: pd.DataFrame, cod_ine: str) -> Ficha:
    """Ficha de `cod_ine` a partir de la tabla de municipios y los indicadores silver."""
    fila = tabla.loc[cod_ine]
    fila_ind = indicadores.loc[indicadores["cod_ine"] == cod_ine].iloc[0]

    def rango(base: str) -> Rango:
        return Rango(float(fila[f"{base}_bajo"]), float(fila[base]), float(fila[f"{base}_alto"]))

    def opcional(columna: str) -> float | None:
        if columna not in fila.index or not np.isfinite(fila[columna]):
            return None
        return float(fila[columna])

    return Ficha(
        cod_ine=cod_ine,
        nombre=str(fila["nombre"]),
        provincia=str(fila["provincia"]),
        nota_global=float(fila["nota_global"]),
        ranking=int(fila["ranking"]),
        total_municipios=len(tabla),
        notas_dimension={d.value: float(fila[f"nota_{d.value}"]) for d in Dimension},
        indicadores=indicadores_legibles(fila_ind),
        avisos=list(fila[COLUMNA_AVISOS]),
        capex=rango("capex_total"),
        capex_partidas={p: float(fila[f"capex_{p}"]) for p in PARTIDAS_CAPEX},
        opex=rango("opex_anio1"),
        opex_partidas={p: float(fila[f"opex_{p}"]) for p in PARTIDAS_OPEX},
        coste_vida_util=rango("coste_total_vida_util"),
        co2_t_anio=float(fila["co2_t_anio"]),
        roi=opcional("roi"),
        payback_anios=opcional("payback_anios"),
    )


def serie_opex_con_bandas(datos: DatosApp, params: ParametrosCPD, cod_ine: str) -> pd.DataFrame:
    """OPEX anual del municipio (central, bajo y alto) cambiando el precio de la previsión.

    Las bandas recogen solo la incertidumbre del precio eléctrico (la que modela M3).
    Columnas: `anio`, una por partida, `opex_total` (central), `opex_bajo` y `opex_alto`.
    """
    indicador = datos.indicadores.loc[datos.indicadores["cod_ine"] == cod_ine]
    series = {}
    for nombre in ("central", "bajo", "alto"):
        columna = f"precio_{nombre}_eur_mwh"
        prevision = datos.prevision.assign(precio_central_eur_mwh=datos.prevision[columna])
        series[nombre] = serie_opex(indicador, params, datos.supuestos, prevision)
    salida = series["central"].drop(columns="cod_ine").reset_index(drop=True)
    salida["opex_bajo"] = series["bajo"]["opex_total"].to_numpy()
    salida["opex_alto"] = series["alto"]["opex_total"].to_numpy()
    return salida
