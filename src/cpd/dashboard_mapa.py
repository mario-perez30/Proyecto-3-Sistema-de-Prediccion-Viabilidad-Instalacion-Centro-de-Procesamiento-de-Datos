"""Pestaña «Mapa» del dashboard: mapa de municipios clicable y ficha con nota y costes.

Es la parte Streamlit; la lógica está en :mod:`cpd.mapa` (colores, búsqueda, ficha) y
:mod:`cpd.ficha_costes` (CAPEX y OPEX). El mapa se serializa una sola vez por combinación de
colores y se guarda en caché, de modo que un clic no vuelve a construir los 8.000 polígonos.
"""

from __future__ import annotations

import json
from typing import Any

import pandas as pd
import pydeck as pdk
import streamlit as st

from cpd import config, ficha_costes, graficos_ficha, mapa
from cpd.costes import cargar_prevision
from cpd.ficha_costes import AjustesCostes, Rango
from cpd.formatos import fmt_meur, fmt_num
from cpd.mapa import FichaMunicipio
from cpd.viabilidad import ParametrosCPD

NOMBRE_GEOJSON = "mapa_municipios.geojson"
ALTURA_MAPA_PX = 560
MAX_MAPAS_EN_CACHE = 6
SEPARADORES_COMPACTOS = (",", ":")
TEXTO_TOOLTIP = "{nombre}\n{texto}"
VIDA_UTIL_MIN_ANIOS = 5
VIDA_UTIL_MAX_ANIOS = 30
VIDA_UTIL_INICIAL_ANIOS = 15
TIER_INICIAL = "III"
REFRIGERACION_INICIAL = "aire"
TERRENO_INICIAL = "compra"
CLAVE_SELECCION = "mapa_codigo_ine"
CLAVE_ULTIMO_CLIC = "mapa_ultimo_clic"
CLAVE_BUSQUEDA = "mapa_resultado_busqueda"
#: Claves de los widgets de Mario que rellena el preset (ver ``dashboard.barra_lateral``).
CLAVE_POTENCIA = "potencia"
CLAVE_CARGA = "carga"


# ------------------------------------------------------------------ barra lateral
def _aplicar_preset() -> None:
    preset = st.session_state.get("costes_preset")
    if preset is None:
        return
    valores = ficha_costes.valores_de_preset(preset)
    st.session_state[CLAVE_POTENCIA] = valores["potencia_it_mw"]
    st.session_state[CLAVE_CARGA] = valores["factor_carga"]
    st.session_state["costes_tier"] = valores["tier"]
    st.session_state["costes_refrigeracion"] = valores["refrigeracion"]


def iniciar_estado_costes() -> None:
    """Valores iniciales de los widgets de costes (antes de dibujarlos)."""
    st.session_state.setdefault("costes_tier", TIER_INICIAL)
    st.session_state.setdefault("costes_refrigeracion", REFRIGERACION_INICIAL)
    st.session_state.setdefault("costes_terreno", TERRENO_INICIAL)
    st.session_state.setdefault("costes_vida_util", VIDA_UTIL_INICIAL_ANIOS)


def seccion_costes() -> AjustesCostes:
    """Sección «Costes» de la barra lateral: solo lo que no está ya en los controles de Mario."""
    iniciar_estado_costes()
    sb = st.sidebar
    sb.header("Costes (CAPEX y OPEX)")
    sb.selectbox(
        "Tamaño de referencia",
        ficha_costes.PRESETS_DISPONIBLES,
        index=None,
        placeholder="Rellena potencia, carga, tier y refrigeración",
        key="costes_preset",
        format_func=ficha_costes.ETIQUETA_PRESET.get,
        on_change=_aplicar_preset,
        help="Potencia, factor de carga, tier y refrigeración típicos de ese tamaño",
    )
    tier = sb.selectbox("Nivel Tier", ficha_costes.TIERS, key="costes_tier")
    refrigeracion = sb.selectbox(
        "Refrigeración",
        ficha_costes.REFRIGERACIONES,
        key="costes_refrigeracion",
        format_func=ficha_costes.ETIQUETA_REFRIGERACION.get,
    )
    terreno = sb.radio(
        "Suelo",
        ficha_costes.TERRENOS,
        horizontal=True,
        key="costes_terreno",
        format_func=ficha_costes.ETIQUETA_TERRENO.get,
    )
    vida = sb.slider(
        "Vida útil (años)", VIDA_UTIL_MIN_ANIOS, VIDA_UTIL_MAX_ANIOS, key="costes_vida_util"
    )
    crisis = sb.checkbox(
        "Escenario de crisis eléctrica (tipo 2022)",
        key="costes_crisis",
        help="Los primeros años se pagan al precio medio de 2022 en lugar del previsto",
    )
    return AjustesCostes(tier, refrigeracion, terreno, int(vida), bool(crisis))


# ------------------------------------------------------------------ mapa
class DeckSerializado:
    """Sustituto de ``pdk.Deck`` con el JSON ya calculado (lo mínimo que lee Streamlit).

    ``st.pydeck_chart`` llama a ``to_json()`` en cada recarga; con 8.000 polígonos tardaría
    casi un segundo. Aquí se serializa una vez, en compacto, y se reutiliza desde la caché.
    """

    layers: list[Any] = []  # noqa: RUF012 (Streamlit la recorre para preparar pandas; vacía)
    width: int | None = None
    mapbox_key: str | None = None

    def __init__(self, especificacion_json: str) -> None:
        self._json = especificacion_json
        self._tooltip = {"text": TEXTO_TOOLTIP}

    def to_json(self) -> str:
        """JSON de la especificación (ya serializado)."""
        return self._json


def especificacion_json(features: list[dict[str, Any]], vista: str) -> str:
    """JSON compacto del mapa de municipios para una vista de ``mapa.VISTAS_MAPA``."""
    latitud, longitud, zoom = mapa.VISTAS_MAPA[vista]
    capa = pdk.Layer(
        "GeoJsonLayer",
        features,
        id="municipios",
        pickable=True,
        stroked=False,
        filled=True,
        get_fill_color="properties.color",
        auto_highlight=True,
    )
    deck = pdk.Deck(
        layers=[capa],
        initial_view_state=pdk.ViewState(latitude=latitud, longitude=longitud, zoom=zoom),
        map_style=None,
    )
    return json.dumps(json.loads(deck.to_json()), separators=SEPARADORES_COMPACTOS)


@st.cache_resource(show_spinner="Cargando los contornos municipales…")
def cargar_geometrias() -> list[dict[str, Any]] | None:
    """Contornos del GeoJSON simplificado; ``None`` si aún no se ha generado."""
    try:
        return mapa.leer_geometrias(config.PROCESSED_DIR / NOMBRE_GEOJSON)
    except FileNotFoundError:
        return None


@st.cache_resource(max_entries=MAX_MAPAS_EN_CACHE, show_spinner="Pintando el mapa…")
def _mapa_cacheado(
    _geometrias: list[dict[str, Any]],
    _tabla: pd.DataFrame,
    dimension: str | None,
    vista: str,
    firma: int,
) -> DeckSerializado:
    """Mapa serializado; ``firma`` resume los valores pintados (la tabla no se hashea)."""
    capa = mapa.definir_capa(_tabla, dimension)
    features = mapa.construir_features(_geometrias, _tabla, capa)
    return DeckSerializado(especificacion_json(features, vista))


def dibujar_mapa(
    geometrias: list[dict[str, Any]], tabla: pd.DataFrame, dimension: str | None, vista: str
) -> Any:
    """Mapa por municipios (en caché); devuelve el estado de selección por clic."""
    valores = mapa.definir_capa(tabla, dimension).valores
    firma = int(pd.util.hash_pandas_object(valores).sum())
    deck = _mapa_cacheado(geometrias, tabla, dimension, vista, firma)
    return st.pydeck_chart(
        deck, on_select="rerun", selection_mode="single-object", key=f"mapa_{vista}",
        height=ALTURA_MAPA_PX,
    )  # fmt: skip


# ------------------------------------------------------------------ selección y búsqueda
def _elegir(codigo: str) -> None:
    st.session_state[CLAVE_SELECCION] = codigo


def buscador(tabla: pd.DataFrame) -> None:
    """Búsqueda por nombre como alternativa al clic."""
    texto = st.text_input("Buscar municipio", placeholder="Nombre del municipio")
    encontrados = mapa.buscar_municipios(tabla, texto)
    if texto and encontrados.empty:
        st.caption("Sin resultados.")
        return
    if encontrados.empty:
        return
    codigos = encontrados[mapa.CLAVE].tolist()
    etiquetas = encontrados["nombre"] + " (" + encontrados["provincia"] + ")"
    nombres = dict(zip(codigos, etiquetas, strict=True))
    elegido = st.selectbox("Resultados", codigos, format_func=nombres.get, key=CLAVE_BUSQUEDA)
    if st.session_state.get("mapa_ultima_busqueda") != (texto, elegido):
        st.session_state["mapa_ultima_busqueda"] = (texto, elegido)
        _elegir(elegido)


# ------------------------------------------------------------------ costes
@st.cache_data(show_spinner=False)
def prevision_precio() -> pd.DataFrame | None:
    """Previsión mensual del precio eléctrico; ``None`` si el modelo aún no la ha generado."""
    try:
        return cargar_prevision()
    except FileNotFoundError:
        return None


@st.cache_data(show_spinner="Calculando los costes…")
def costes_del_municipio(
    codigo_ine: str,
    potencia: float,
    pue: float,
    carga: float,
    ajustes: AjustesCostes,
    _indicadores: pd.DataFrame,
) -> ficha_costes.CostesMunicipio | None:
    """Costes de un municipio; ``None`` si falta la previsión de precio."""
    prevision = prevision_precio()
    if prevision is None:
        return None
    fila = _indicadores.loc[_indicadores[mapa.CLAVE] == codigo_ine]
    cpd = ParametrosCPD(potencia, pue, carga)
    return ficha_costes.calcular_ficha_costes(fila, ajustes.configuracion(cpd), prevision)


def _texto_rango(rango: Rango) -> str:
    return f"{fmt_meur(rango.bajo)} – {fmt_meur(rango.alto)}"


def mostrar_costes(costes: ficha_costes.CostesMunicipio) -> None:
    """CAPEX, OPEX del primer año, OPEX a lo largo de la vida útil y totales."""
    for aviso in costes.avisos:
        st.warning(aviso.capitalize())
    if not costes.datos_completos:
        st.info("Faltan datos de este municipio: algunas cifras de costes no se pueden calcular.")
    c1, c2 = st.columns(2)
    c1.metric("CAPEX", fmt_meur(costes.capex.central), help="Inversión inicial")
    c1.caption(f"Rango bajo-alto: {_texto_rango(costes.capex)}")
    c2.metric("OPEX del año 1", fmt_meur(costes.opex_anio1.central))
    c2.caption(f"Rango bajo-alto: {_texto_rango(costes.opex_anio1)}")
    st.markdown("**CAPEX por partidas**")
    st.plotly_chart(graficos_ficha.grafico_partidas(costes.capex_partidas), width="stretch")
    st.markdown("**OPEX del año 1 por partidas**")
    st.plotly_chart(graficos_ficha.grafico_partidas(costes.opex_partidas), width="stretch")
    st.markdown("**OPEX a lo largo de la vida útil**")
    st.plotly_chart(graficos_ficha.grafico_opex(costes.serie_opex), width="stretch")
    m1, m2 = st.columns(2)
    m1.metric("Coste total de vida útil", fmt_meur(costes.coste_vida_util.central))
    m1.caption(f"Rango: {_texto_rango(costes.coste_vida_util)}")
    m2.metric("CO₂ al año", f"{fmt_num(costes.co2_t_anio)} t")


# ------------------------------------------------------------------ ficha
def _nombre_dimension(dimension: str | None) -> str:
    return "—" if dimension is None else mapa.etiqueta_dimension(dimension)


def mostrar_ficha(
    ficha: FichaMunicipio,
    tabla: pd.DataFrame,
    cpd: ParametrosCPD,
    ajustes: AjustesCostes,
) -> None:
    """Ficha completa del municipio: puntuación, ranking, notas y costes."""
    st.subheader(f"{ficha.nombre} ({ficha.provincia})")
    if ficha.excluido:
        st.warning(f"Municipio excluido del ranking: {ficha.motivo_exclusion}")
    c1, c2 = st.columns(2)
    c1.metric("Puntuación (0-100)", fmt_num(ficha.puntuacion, 1))
    puesto = "—" if ficha.ranking is None else f"{fmt_num(ficha.ranking)}º"
    c2.metric(
        f"Puesto (de {fmt_num(ficha.total_candidatos)})",
        puesto,
        help="Ranking entre los municipios que pasan los filtros",
    )
    st.markdown(
        f"**Punto fuerte:** {_nombre_dimension(ficha.punto_fuerte)} · "
        f"**punto débil:** {_nombre_dimension(ficha.punto_debil)}"
    )
    if len(ficha.notas) >= 3:  # un radar necesita al menos tres ejes
        st.plotly_chart(graficos_ficha.grafico_radar(ficha.notas), width="stretch")
    st.caption(
        " · ".join(f"{mapa.etiqueta_dimension(d)}: {fmt_num(n, 0)}" for d, n in ficha.notas.items())
    )
    try:
        costes = costes_del_municipio(
            ficha.codigo_ine, cpd.potencia_it_mw, cpd.pue, cpd.factor_carga, ajustes, tabla
        )
    except (ValueError, KeyError) as error:
        st.info(f"Costes no disponibles: faltan indicadores ({error}).")
        return
    if costes is None:
        st.info("Costes no disponibles: falta la previsión de precio (`python -m cpd entrenar`).")
        return
    mostrar_costes(costes)


# ------------------------------------------------------------------ pestaña
def _controles_mapa(dimensiones: list[str]) -> tuple[str | None, str]:
    f1, f2, f3 = st.columns(3)
    colorear = f1.selectbox("Colorear por", ["Puntuación global", "Nota de una dimensión"])
    dimension = None
    if colorear != "Puntuación global":
        dimension = f2.selectbox("Dimensión", dimensiones, format_func=mapa.etiqueta_dimension)
    vista = f3.selectbox("Vista", list(mapa.VISTAS_MAPA))
    return dimension, vista


def pestana_mapa(tabla: pd.DataFrame, cpd: ParametrosCPD, ajustes: AjustesCostes) -> None:
    """Mapa clicable (izquierda) y ficha del municipio elegido (derecha)."""
    geometrias = cargar_geometrias()
    izquierda, derecha = st.columns([3, 2])
    with izquierda:
        dimension, vista = _controles_mapa(mapa.dimensiones_con_nota(tabla))
        buscador(tabla)
        if geometrias is None:
            st.warning(
                f"No se encuentra `{NOMBRE_GEOJSON}` en `data/processed`: ejecuta "
                "`python -m cpd descargar` para generarlo. Mientras tanto puedes buscar "
                "municipios por nombre."
            )
        else:
            evento = dibujar_mapa(geometrias, tabla, dimension, vista)
            clic = mapa.codigo_de_seleccion(evento.selection)
            if clic is not None and clic != st.session_state.get(CLAVE_ULTIMO_CLIC):
                _elegir(clic)
            st.session_state[CLAVE_ULTIMO_CLIC] = clic
            st.caption("Más oscuro = mejor nota; gris = excluido por los filtros.")
    with derecha:
        ficha = None
        codigo = st.session_state.get(CLAVE_SELECCION)
        if codigo is not None:
            ficha = mapa.construir_ficha(tabla, codigo)
        if ficha is None:
            st.info("Haz clic en un municipio del mapa o búscalo por nombre para ver su ficha.")
        else:
            mostrar_ficha(ficha, tabla, cpd, ajustes)
