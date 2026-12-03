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
from cpd.viabilidad import CRITERIOS, ParametrosCPD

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
CLAVE_DALTONICO = "modo_daltonico"
#: Claves de los widgets de Mario que rellena el preset (ver ``dashboard.barra_lateral``).
CLAVE_POTENCIA = "potencia"
CLAVE_CARGA = "carga"
#: Frontera entre municipios: el color de cada polígono oscurecido (``properties.borde``, de
#: :func:`cpd.mapa.colores_borde`). El ancho va en metros para que crezca con el zoom: a
#: escala de España (8.132 municipios) un ancho fijo en píxeles tapa el color; al acercarse a
#: una provincia la frontera se ve nítida, hasta un máximo de 1,5 px.
COLOR_FRONTERA = "properties.borde"
ANCHO_FRONTERA_M = 150
ANCHO_FRONTERA_MAX_PX = 1.5
#: CPD existentes (PeeringDB) en el mapa del ranking: negro con borde blanco, que se distingue
#: sobre las dos escalas (el naranja se confundía con los tonos medios del semáforo).
COLOR_CPD_EXISTENTE = [20, 20, 20, 240]
COLOR_BORDE_PUNTO = [255, 255, 255, 240]
#: Radio en metros con límites en píxeles (pydeck convierte un texto como ``"pixels"`` en
#: una expresión, así que no se puede fijar la unidad con ``radius_units``).
RADIO_PUNTO_M = 2_000
RADIO_PUNTO_MIN_PX = 4
RADIO_PUNTO_MAX_PX = 8
TEXTO_CPD_EXISTENTE = "CPD existente (PeeringDB)"
ALTURA_MAPA_RANKING_PX = 520
#: Zoom cuando el ranking se limita a una zona (comunidades o provincias), como hacía Mario.
ZOOM_ZONA = 6.5
#: El rango de costes son los percentiles 5 y 95 de la simulación (cpd.costes.incertidumbre).
TEXTO_INTERVALO = "Intervalo del 90 % (P5-P95)"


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


def especificacion_json(
    features: list[dict[str, Any]],
    vista: str | tuple[float, float, float],
    puntos: list[dict[str, Any]] | None = None,
) -> str:
    """JSON compacto del mapa de municipios, con su frontera dibujada.

    Args:
        vista: nombre de ``mapa.VISTAS_MAPA`` o ``(latitud, longitud, zoom)``.
        puntos: marcadores opcionales (``lat``, ``lon``, ``nombre``, ``texto``) que se pintan
            encima de los municipios, p. ej. los CPD existentes.
    """
    latitud, longitud, zoom = mapa.VISTAS_MAPA[vista] if isinstance(vista, str) else vista
    capas = [
        pdk.Layer(
            "GeoJsonLayer",
            features,
            id="municipios",
            pickable=True,
            stroked=True,
            filled=True,
            get_fill_color="properties.color",
            get_line_color=COLOR_FRONTERA,
            get_line_width=ANCHO_FRONTERA_M,  # metros: unidad por defecto de deck.gl
            line_width_max_pixels=ANCHO_FRONTERA_MAX_PX,
            auto_highlight=True,
        )
    ]
    if puntos:
        capas.append(
            pdk.Layer(
                "ScatterplotLayer",
                puntos,
                id="cpd_existentes",
                pickable=True,
                get_position=["lon", "lat"],
                get_fill_color=COLOR_CPD_EXISTENTE,
                get_line_color=COLOR_BORDE_PUNTO,
                stroked=True,
                get_radius=RADIO_PUNTO_M,
                radius_min_pixels=RADIO_PUNTO_MIN_PX,
                radius_max_pixels=RADIO_PUNTO_MAX_PX,
                line_width_min_pixels=1,
            )
        )
    deck = pdk.Deck(
        layers=capas,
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


def selector_daltonico() -> None:
    """Interruptor de la barra lateral que cambia la escala de los dos mapas."""
    st.sidebar.toggle(
        "Modo daltónico",
        key=CLAVE_DALTONICO,
        help="Cambia la escala rojo → verde de los mapas por viridis (morado → amarillo), que "
        "se distingue con cualquier tipo de daltonismo y también en escala de grises.",
    )


def rampa_actual() -> mapa.Rampa:
    """Escala elegida en la barra lateral (semáforo por defecto)."""
    return rampa_escala(bool(st.session_state.get(CLAVE_DALTONICO, False)))


@st.cache_resource(max_entries=MAX_MAPAS_EN_CACHE, show_spinner="Pintando el mapa…")
def _mapa_cacheado(
    _geometrias: list[dict[str, Any]],
    _tabla: pd.DataFrame,
    dimension: str | None,
    vista: str,
    rampa: mapa.Rampa,
    firma: int,
) -> DeckSerializado:
    """Mapa serializado; ``firma`` resume los valores pintados (la tabla no se hashea)."""
    capa = mapa.definir_capa(_tabla, dimension)
    features = mapa.construir_features(
        _geometrias, _tabla, capa, rampa, mapa.rango_de_valores(capa)
    )
    return DeckSerializado(especificacion_json(features, vista))


def dibujar_mapa(
    geometrias: list[dict[str, Any]], tabla: pd.DataFrame, dimension: str | None, vista: str
) -> Any:
    """Mapa por municipios (en caché) con su leyenda; devuelve el estado de selección por clic."""
    capa = mapa.definir_capa(tabla, dimension)
    rampa = rampa_actual()
    firma = int(pd.util.hash_pandas_object(capa.valores).sum())
    deck = _mapa_cacheado(geometrias, tabla, dimension, vista, rampa, firma)
    st.markdown(leyenda_html(rampa, mapa.rango_de_valores(capa)), unsafe_allow_html=True)
    return st.pydeck_chart(
        deck, on_select="rerun", selection_mode="single-object", key=f"mapa_{vista}",
        height=ALTURA_MAPA_PX,
    )  # fmt: skip


def texto_variables_sin_dato(variables: str) -> str:
    """Descripción legible de las variables sin dato (``crecimiento_10a_pct`` -> su texto)."""
    descripciones = {c.variable: c.descripcion for c in CRITERIOS}
    nombres = [v.strip() for v in variables.split(",") if v.strip()]
    return "; ".join(descripciones.get(v, v).lower() for v in nombres)


def puntos_cpd_existentes(existentes: pd.DataFrame) -> list[dict[str, Any]]:
    """Marcadores de los CPD existentes para :func:`especificacion_json`."""
    return [
        {"lat": float(f.lat), "lon": float(f.lon), "nombre": str(f.nombre), "texto": TEXTO_CPD_EXISTENTE}
        for f in existentes.dropna(subset=["lat", "lon"]).itertuples()
    ]  # fmt: skip


@st.cache_resource(max_entries=MAX_MAPAS_EN_CACHE, show_spinner="Pintando el mapa…")
def _mapa_ranking_cacheado(
    _geometrias: list[dict[str, Any]],
    _tabla: pd.DataFrame,
    _puntos: list[dict[str, Any]],
    vista: tuple[float, float, float],
    rampa: mapa.Rampa,
    firma: int,
) -> DeckSerializado:
    capa = mapa.definir_capa(_tabla, None)
    features = mapa.construir_features(
        _geometrias, _tabla, capa, rampa, mapa.rango_de_valores(capa)
    )
    return DeckSerializado(especificacion_json(features, vista, _puntos))


def rampa_escala(daltonico: bool) -> mapa.Rampa:
    """Escala de los mapas: semáforo (rojo → verde) o viridis en el modo daltónico."""
    return mapa.RAMPA_DALTONICO if daltonico else mapa.RAMPA_SEMAFORO


def leyenda_html(rampa: mapa.Rampa, rango: tuple[float, float]) -> str:
    """Barra de color «menos viable → más viable» con la puntuación de cada extremo."""
    minimo, maximo = (fmt_num(v, 1) for v in rango)
    return (
        '<div style="margin:0.25rem 0 0.5rem">'
        f'<div style="height:12px;border-radius:6px;background:{mapa.degradado_css(rampa)}"></div>'
        '<div style="display:flex;justify-content:space-between;font-size:0.8rem;opacity:0.8">'
        f"<span>Menos viable ({minimo})</span><span>Más viable ({maximo})</span></div></div>"
    )  # fmt: skip


def dibujar_mapa_ranking(
    tabla: pd.DataFrame, existentes: pd.DataFrame, vista: tuple[float, float, float]
) -> bool:
    """Municipios pintados según su puntuación, con leyenda, y CPD existentes encima (sin clic).

    Returns:
        ``False`` si aún no está el GeoJSON de los municipios (no se dibuja nada).
    """
    geometrias = cargar_geometrias()
    if geometrias is None:
        return False
    rampa = rampa_actual()
    puntos = puntos_cpd_existentes(existentes) if len(existentes) else []
    capa = mapa.definir_capa(tabla, None)
    firma = int(pd.util.hash_pandas_object(capa.valores).sum()) + len(puntos)
    deck = _mapa_ranking_cacheado(geometrias, tabla, puntos, vista, rampa, firma)
    st.markdown(leyenda_html(rampa, mapa.rango_de_valores(capa)), unsafe_allow_html=True)
    st.pydeck_chart(deck, height=ALTURA_MAPA_RANKING_PX, key="mapa_ranking")
    return True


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
    c1.caption(f"{TEXTO_INTERVALO}: {_texto_rango(costes.capex)}")
    c2.metric("OPEX del año 1", fmt_meur(costes.opex_anio1.central))
    c2.caption(f"{TEXTO_INTERVALO}: {_texto_rango(costes.opex_anio1)}")
    st.markdown("**CAPEX por partidas**")
    st.plotly_chart(graficos_ficha.grafico_partidas(costes.capex_partidas), width="stretch")
    st.markdown("**OPEX del año 1 por partidas**")
    st.plotly_chart(graficos_ficha.grafico_partidas(costes.opex_partidas), width="stretch")
    st.markdown("**OPEX a lo largo de la vida útil**")
    st.plotly_chart(graficos_ficha.grafico_opex(costes.serie_opex), width="stretch")
    m1, m2 = st.columns(2)
    m1.metric("Coste total de vida útil", fmt_meur(costes.coste_vida_util.central))
    m1.caption(f"{TEXTO_INTERVALO}: {_texto_rango(costes.coste_vida_util)}")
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
    if ficha.variables_sin_dato:
        st.info(
            f"Sin dato: {texto_variables_sin_dato(ficha.variables_sin_dato)}. Puntúa con la nota "
            "neutra (50 sobre 100), que no premia ni penaliza."
        )
    c1, c2 = st.columns(2)
    c1.metric(
        "Nota (1-10)",
        fmt_num(ficha.calificacion, 1),
        help=f"Puntuación 0-100: {fmt_num(ficha.puntuacion, 1)}. Se redondea a medio punto: "
        "diferencias menores no son significativas.",
    )
    puesto = "—" if ficha.ranking is None else f"{fmt_num(ficha.ranking)}º"
    c2.metric(
        f"Puesto (de {fmt_num(ficha.total_candidatos)})",
        puesto,
        help="Ranking entre los municipios que pasan los filtros",
    )
    if ficha.puesto_p05 is not None and ficha.puesto_p95 is not None:
        c2.caption(
            f"Entre el {fmt_num(ficha.puesto_p05)}º y el {fmt_num(ficha.puesto_p95)}º si cambian "
            "los pesos (90 % de 500 combinaciones sorteadas)"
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
    colorear = f1.selectbox("Colorear por", ["Nota global (1-10)", "Nota de una dimensión"])
    dimension = None
    if colorear != "Nota global (1-10)":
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
            st.caption("Gris = municipio excluido por los filtros.")
    with derecha:
        ficha = None
        codigo = st.session_state.get(CLAVE_SELECCION)
        if codigo is not None:
            ficha = mapa.construir_ficha(tabla, codigo)
        if ficha is None:
            st.info("Haz clic en un municipio del mapa o búscalo por nombre para ver su ficha.")
        else:
            mostrar_ficha(ficha, tabla, cpd, ajustes)
