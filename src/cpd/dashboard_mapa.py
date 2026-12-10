"""Pestaña «Mapa» del dashboard: mapa de municipios clicable y ficha con nota y costes.

Es la parte Streamlit; la lógica está en :mod:`cpd.mapa` (colores, búsqueda, ficha) y
:mod:`cpd.ficha_costes` (CAPEX y OPEX). El mapa se serializa una sola vez por combinación de
colores y se guarda en caché, de modo que un clic no vuelve a construir los 8.000 polígonos.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from typing import Any

import pandas as pd
import pydeck as pdk
import streamlit as st

from cpd import config, ficha_costes, graficos_ficha, idioma, mapa, mercado
from cpd.costes import cargar_prevision
from cpd.ficha_costes import AjustesCostes, Rango
from cpd.formatos import fmt_meur, fmt_num
from cpd.idioma import t, traducir_motivo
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
CLAVE_PUE = "pue"
CLAVE_INGRESO = "costes_ingreso"
INGRESO_MAX_EUR_KW_MES = 1_000.0
PASO_INGRESO_EUR_KW_MES = 10.0
#: Frontera entre municipios: el color de cada polígono oscurecido (``properties.borde``, de
#: :func:`cpd.mapa.colores_borde`). El ancho va en metros para que crezca con el zoom: a
#: escala de España (8.132 municipios) un ancho fijo en píxeles tapa el color; al acercarse a
#: una provincia la frontera se ve nítida, hasta un máximo de 1,5 px.
COLOR_FRONTERA = "properties.borde"
ANCHO_FRONTERA_M = 150
ANCHO_FRONTERA_MAX_PX = 1.5
#: Recuadro de Canarias: línea clara y fina, como el marco de los mapas del INE.
COLOR_MARCO_CANARIAS = [255, 255, 255, 140]
COLOR_FONDO_CANARIAS = [24, 26, 36, 235]
ANCHO_MARCO_PX = 1.5
ANCHO_MARCO_M = 2_000
#: CPD existentes (PeeringDB) en el mapa: rosa Aurora (``estilo.ROSA``) con borde blanco. No
#: aparece en el semáforo ni en viridis y destaca sobre el fondo oscuro (el negro se perdía en
#: él y el naranja se confundía con los tonos medios del semáforo).
COLOR_CPD_EXISTENTE = [244, 114, 182, 240]
COLOR_BORDE_PUNTO = [255, 255, 255, 240]
#: Radio en metros con límites en píxeles (pydeck convierte un texto como ``"pixels"`` en
#: una expresión, así que no se puede fijar la unidad con ``radius_units``).
RADIO_PUNTO_M = 2_000
RADIO_PUNTO_MIN_PX = 4
RADIO_PUNTO_MAX_PX = 8
TEXTO_CPD_EXISTENTE = "CPD existente (PeeringDB)"
#: Interruptor del mapa que añade los CPD existentes encima de los municipios.
CLAVE_MOSTRAR_CPD = "mapa_mostrar_cpd"
#: El rango de costes son los percentiles 5 y 95 de la simulación (cpd.costes.incertidumbre).
TEXTO_INTERVALO = "Intervalo del 90 % (P5-P95)"
#: Opciones de «Colorear por» (clave interna -> texto en castellano, que se traduce).
OPCIONES_COLOR = {"global": "Nota global (1-10)", "dimension": "Nota de una dimensión"}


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
    _aplicar_refrigeracion()


def _aplicar_refrigeracion() -> None:
    """El PUE pasa al típico de la refrigeración elegida; luego se puede ajustar a mano."""
    st.session_state[CLAVE_PUE] = ficha_costes.pue_de_refrigeracion(
        st.session_state["costes_refrigeracion"]
    )


def iniciar_estado_costes() -> None:
    """Valores iniciales de los widgets de costes (antes de dibujarlos)."""
    st.session_state.setdefault("costes_tier", TIER_INICIAL)
    st.session_state.setdefault("costes_refrigeracion", REFRIGERACION_INICIAL)
    st.session_state.setdefault(
        CLAVE_PUE, ficha_costes.pue_de_refrigeracion(st.session_state["costes_refrigeracion"])
    )
    st.session_state.setdefault("costes_terreno", TERRENO_INICIAL)
    st.session_state.setdefault("costes_vida_util", VIDA_UTIL_INICIAL_ANIOS)
    st.session_state.setdefault(
        CLAVE_INGRESO, float(ficha_costes.SUPUESTOS.ingreso_colocation_eur_kw_mes)
    )


def clave_widget(clave: str, codigo: str | None = None) -> str:
    """Clave del widget de ``clave`` en un idioma (por defecto, el actual)."""
    return f"{clave}__{codigo or idioma.actual()}"


def control_traducido(
    metodo: Any,
    etiqueta: str,
    opciones: Sequence[Any],
    clave: str,
    format_func: Any,
    on_change: Any = None,
    **opciones_widget: Any,
) -> Any:
    """Desplegable o radio cuyas opciones se traducen sin perder lo elegido.

    Streamlit identifica el widget por su clave y, si se traduce la etiqueta de una opción,
    sigue mostrando la antigua. Por eso el widget lleva una clave por idioma
    (:func:`clave_widget`) y el valor elegido vive aparte, en ``st.session_state[clave]``, que es
    lo que leen los demás (por ejemplo, el tamaño de referencia al rellenar la refrigeración).
    """
    widget = clave_widget(clave)
    valor = st.session_state.get(clave, opciones_widget.pop("por_defecto", opciones[0]))
    opciones_widget.pop("por_defecto", None)
    st.session_state[widget] = valor

    def _sincronizar() -> None:
        st.session_state[clave] = st.session_state[widget]
        if on_change is not None:
            on_change()

    elegido = metodo(
        etiqueta, opciones, key=widget, format_func=format_func, on_change=_sincronizar,
        **opciones_widget,
    )  # fmt: skip
    st.session_state[clave] = elegido
    return elegido


def selector_tamano(zona: Any) -> None:
    """«Tamaño de referencia»: rellena potencia, carga, Tier y refrigeración de golpe."""
    iniciar_estado_costes()
    control_traducido(
        zona.selectbox,
        t("Tamaño de referencia"),
        ficha_costes.PRESETS_DISPONIBLES,
        "costes_preset",
        lambda v: t(ficha_costes.ETIQUETA_PRESET[v]),
        on_change=_aplicar_preset,
        por_defecto=None,
        placeholder=t("Edge, empresa o hyperscale"),
        help=t("Rellena potencia, factor de carga, Tier y refrigeración típicos de ese tamaño"),
    )


def controles_tecnicos(zona: Any) -> tuple[str, str]:
    """Tier y refrigeración (los detalles técnicos que no están en los controles de Mario)."""
    iniciar_estado_costes()
    tier = zona.selectbox(t("Nivel Tier"), ficha_costes.TIERS, key="costes_tier")
    refrigeracion = control_traducido(
        zona.selectbox,
        t("Refrigeración"),
        ficha_costes.REFRIGERACIONES,
        "costes_refrigeracion",
        lambda v: t(ficha_costes.ETIQUETA_REFRIGERACION[v]),
        on_change=_aplicar_refrigeracion,
        help=t("Cambiarla pone el PUE típico de esa refrigeración"),
    )
    return tier, refrigeracion


def controles_economicos(zona: Any, tier: str, refrigeracion: str) -> AjustesCostes:
    """Suelo, vida útil, ingreso y escenario de crisis; devuelve todos los ajustes de costes."""
    iniciar_estado_costes()
    terreno = control_traducido(
        zona.radio,
        t("Suelo"),
        ficha_costes.TERRENOS,
        "costes_terreno",
        lambda v: t(ficha_costes.ETIQUETA_TERRENO[v]),
        horizontal=True,
    )
    vida = zona.slider(
        t("Vida útil (años)"), VIDA_UTIL_MIN_ANIOS, VIDA_UTIL_MAX_ANIOS, key="costes_vida_util"
    )
    ingreso = zona.number_input(
        t("Ingreso por alquiler de potencia (€/kW/mes)"),
        0.0,
        INGRESO_MAX_EUR_KW_MES,
        step=PASO_INGRESO_EUR_KW_MES,
        key=CLAVE_INGRESO,
        help=t(
            "Precio todo incluido, también la energía, por kW de TI vendido y mes (colocation); "
            "sirve para el retorno de la inversión. 0 = sin ingresos"
        ),
    )
    crisis = zona.checkbox(
        t("Escenario de crisis eléctrica (tipo 2022)"),
        key="costes_crisis",
        help=t("Los primeros años se pagan al precio medio de 2022 en lugar del previsto"),
    )
    return AjustesCostes(
        tier, refrigeracion, terreno, int(vida), bool(crisis), float(ingreso) or None
    )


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
    puntos: list[dict[str, Any]] | None = None,
    vista: tuple[float, float, float] = mapa.VISTA_INICIAL,
) -> str:
    """JSON compacto del mapa de municipios, con su frontera y el recuadro de Canarias.

    El zoom mínimo y los límites impiden alejarse o arrastrar el mapa fuera de España.

    Args:
        puntos: marcadores opcionales (``lat``, ``lon``, ``nombre``, ``texto``) que se pintan
            encima de los municipios, p. ej. los CPD existentes.
        vista: ``(latitud, longitud, zoom)`` inicial.
    """
    latitud, longitud, zoom = vista
    capas = [
        # Fondo del recuadro de Canarias, debajo de los municipios.
        pdk.Layer(
            "PolygonLayer",
            [{"contorno": mapa.contorno_marco_canarias()}],
            id="marco_canarias",
            get_polygon="contorno",
            filled=True,
            stroked=True,
            get_fill_color=COLOR_FONDO_CANARIAS,
            get_line_color=COLOR_MARCO_CANARIAS,
            get_line_width=ANCHO_MARCO_M,  # metros (un texto "pixels" lo ignoraría deck.gl)
            line_width_min_pixels=ANCHO_MARCO_PX,
            line_width_max_pixels=ANCHO_MARCO_PX,
        ),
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
        ),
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
        initial_view_state=pdk.ViewState(
            latitude=latitud,
            longitude=longitud,
            zoom=zoom,
            min_zoom=mapa.ZOOM_MINIMO,
            max_zoom=mapa.ZOOM_MAXIMO,
            maxBounds=[list(esquina) for esquina in mapa.LIMITES_MAPA],
        ),
        map_style=None,
    )
    return json.dumps(json.loads(deck.to_json()), separators=SEPARADORES_COMPACTOS)


@st.cache_resource(show_spinner=False)
def cargar_geometrias() -> list[dict[str, Any]] | None:
    """Contornos del GeoJSON simplificado; ``None`` si aún no se ha generado."""
    try:
        return mapa.recolocar_canarias(mapa.leer_geometrias(config.PROCESSED_DIR / NOMBRE_GEOJSON))
    except FileNotFoundError:
        return None


def selector_daltonico(zona: Any) -> None:
    """Interruptor que cambia la escala del mapa (va junto a los controles del mapa)."""
    zona.toggle(
        t("Modo daltónico"),
        key=CLAVE_DALTONICO,
        help=t(
            "Cambia la escala rojo → verde del mapa por viridis (morado → amarillo), que se "
            "distingue con cualquier tipo de daltonismo y también en escala de grises."
        ),
    )


def rampa_actual() -> mapa.Rampa:
    """Escala elegida con el interruptor del mapa (semáforo por defecto)."""
    return rampa_escala(bool(st.session_state.get(CLAVE_DALTONICO, False)))


@st.cache_resource(max_entries=MAX_MAPAS_EN_CACHE, show_spinner=False)
def _mapa_cacheado(
    _geometrias: list[dict[str, Any]],
    _tabla: pd.DataFrame,
    dimension: str | None,
    rampa: mapa.Rampa,
    firma: int,
    _puntos: list[dict[str, Any]] | None = None,
    idioma_mapa: str = idioma.POR_DEFECTO,
) -> DeckSerializado:
    """Mapa serializado; ``firma`` resume los valores pintados y los puntos (no se hashean).

    ``idioma_mapa`` forma parte de la clave de la caché: los textos de los tooltips cambian con él.
    """
    capa = mapa.definir_capa(_tabla, dimension)
    features = mapa.construir_features(
        _geometrias, _tabla, capa, rampa, mapa.rango_de_valores(capa)
    )
    return DeckSerializado(especificacion_json(features, _puntos))


def dibujar_mapa(
    geometrias: list[dict[str, Any]],
    tabla: pd.DataFrame,
    dimension: str | None,
    puntos: list[dict[str, Any]] | None = None,
) -> Any:
    """Mapa por municipios (en caché) con su leyenda; devuelve el estado de selección por clic.

    Args:
        puntos: CPD existentes que se pintan encima (:func:`puntos_cpd_existentes`). Un clic en
            ellos no elige municipio: :func:`cpd.mapa.codigo_de_seleccion` solo lee polígonos.
    """
    capa = mapa.definir_capa(tabla, dimension)
    rampa = rampa_actual()
    puntos = puntos or []
    firma = int(pd.util.hash_pandas_object(capa.valores).sum()) + len(puntos)
    with st.spinner(t("Pintando el mapa…")):
        deck = _mapa_cacheado(geometrias, tabla, dimension, rampa, firma, puntos, idioma.actual())
    evento = st.pydeck_chart(
        deck, on_select="rerun", selection_mode="single-object", key="mapa",
        height=ALTURA_MAPA_PX,
    )  # fmt: skip
    # La leyenda va debajo: encima la tapaba el botón de pantalla completa del mapa.
    st.markdown(leyenda_html(rampa, mapa.rango_de_valores(capa)), unsafe_allow_html=True)
    return evento


def texto_variables_sin_dato(variables: str) -> str:
    """Descripción legible de las variables sin dato (``crecimiento_10a_pct`` -> su texto)."""
    descripciones = {c.variable: c.descripcion for c in CRITERIOS}
    nombres = [v.strip() for v in variables.split(",") if v.strip()]
    return "; ".join(t(descripciones.get(v, v)).lower() for v in nombres)


def puntos_cpd_existentes(existentes: pd.DataFrame) -> list[dict[str, Any]]:
    """Marcadores de los CPD existentes para :func:`especificacion_json`."""
    puntos = []
    for f in existentes.dropna(subset=["lat", "lon"]).itertuples():
        latitud, longitud = mapa.recolocar_punto(
            float(f.lat), float(f.lon)
        )  # Canarias, al recuadro
        puntos.append(
            {
                "lat": latitud,
                "lon": longitud,
                "nombre": str(f.nombre),
                "texto": t(TEXTO_CPD_EXISTENTE),
            }
        )
    return puntos


def rampa_escala(daltonico: bool) -> mapa.Rampa:
    """Escala de los mapas: semáforo (rojo → verde) o viridis en el modo daltónico."""
    return mapa.RAMPA_DALTONICO if daltonico else mapa.RAMPA_SEMAFORO


def leyenda_html(rampa: mapa.Rampa, rango: tuple[float, float]) -> str:
    """Barra de color «menos viable → más viable» con la puntuación de cada extremo."""
    minimo, maximo = (fmt_num(v, 1) for v in rango)
    return (
        '<div style="margin:0.6rem 0 0.25rem">'
        f'<div style="height:12px;border-radius:6px;background:{mapa.degradado_css(rampa)}"></div>'
        '<div style="display:flex;justify-content:space-between;font-size:0.8rem;opacity:0.8">'
        f"<span>{t('Menos viable ({valor})', valor=minimo)}</span><span>{t('Más viable ({valor})', valor=maximo)}</span></div></div>"
    )  # fmt: skip


# ------------------------------------------------------------------ selección y búsqueda
def _elegir(codigo: str) -> None:
    st.session_state[CLAVE_SELECCION] = codigo


def buscador(tabla: pd.DataFrame) -> None:
    """Búsqueda por nombre como alternativa al clic."""
    texto = st.text_input(
        t("Buscar municipio"), placeholder=t("Nombre del municipio"), key="mapa_buscar"
    )
    encontrados = mapa.buscar_municipios(tabla, texto)
    if texto and encontrados.empty:
        st.caption(t("Sin resultados."))
        return
    if encontrados.empty:
        return
    codigos = encontrados[mapa.CLAVE].tolist()
    etiquetas = encontrados["nombre"] + " (" + encontrados["provincia"] + ")"
    nombres = dict(zip(codigos, etiquetas, strict=True))
    elegido = st.selectbox(t("Resultados"), codigos, format_func=nombres.get, key=CLAVE_BUSQUEDA)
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


@st.cache_data(show_spinner=False)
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
        st.warning(t(aviso).capitalize())
    if not costes.datos_completos:
        st.info(
            t("Faltan datos de este municipio: algunas cifras de costes no se pueden calcular.")
        )
    # A todo el ancho: cifras en una fila, los tres gráficos en otra y, debajo, retorno y recursos.
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("CAPEX", fmt_meur(costes.capex.central), help=t("Inversión inicial"))
    c1.caption(f"{t(TEXTO_INTERVALO)}: {_texto_rango(costes.capex)}")
    c2.metric(t("OPEX del año 1"), fmt_meur(costes.opex_anio1.central))
    c2.caption(f"{t(TEXTO_INTERVALO)}: {_texto_rango(costes.opex_anio1)}")
    c3.metric(t("Coste total de vida útil"), fmt_meur(costes.coste_vida_util.central))
    c3.caption(f"{t(TEXTO_INTERVALO)}: {_texto_rango(costes.coste_vida_util)}")
    c4.metric(t("CO₂ al año"), f"{fmt_num(costes.co2_t_anio)} t")
    g1, g2, g3 = st.columns(3)
    g1.markdown(f"**{t('CAPEX por partidas')}**")
    g1.plotly_chart(graficos_ficha.grafico_partidas(costes.capex_partidas), width="stretch")
    g2.markdown(f"**{t('OPEX del año 1 por partidas')}**")
    g2.plotly_chart(graficos_ficha.grafico_partidas(costes.opex_partidas), width="stretch")
    g3.markdown(f"**{t('OPEX a lo largo de la vida útil')}**")
    g3.plotly_chart(graficos_ficha.grafico_opex(costes.serie_opex), width="stretch")
    retorno, recursos = st.columns([1, 2])
    with retorno:
        mostrar_retorno(costes)
    with recursos:
        mostrar_recursos(costes)


def mostrar_retorno(costes: ficha_costes.CostesMunicipio) -> None:
    """ROI y años para recuperar la inversión con el ingreso de la barra lateral."""
    st.markdown(f"**{t('Retorno de la inversión')}**")
    if costes.roi is None:
        st.caption(t("Indica un ingreso por alquiler de potencia en «Costes» para calcularlo."))
        return
    r1, r2 = st.columns(2)
    r1.metric(
        t("ROI en la vida útil"),
        f"{fmt_num(costes.roi * 100)} %",
        help=t("(Ingresos de la vida útil − coste total) / CAPEX, escenario central"),
    )
    r2.metric(
        t("Se recupera en"),
        t("No se recupera")
        if costes.payback_anios is None
        else t("{anios} años", anios=fmt_num(costes.payback_anios, 1)),
        help=t("Años hasta que los ingresos menos el OPEX cubren el CAPEX"),
    )


def mostrar_recursos(costes: ficha_costes.CostesMunicipio) -> None:
    """Energía, agua y dimensionamiento del CPD: su impacto sobre los recursos locales."""
    st.markdown(f"**{t('Recursos y dimensionamiento')}**")
    d = costes.dimensiones
    r1, r2, r3 = st.columns(3)
    r1.metric(
        t("Energía al año"),
        f"{fmt_num(costes.consumo_mwh_anio / 1000)} GWh",
        help=t(
            "Con el PUE corregido por el clima del municipio: {pue}",
            pue=fmt_num(costes.pue_real, 2),
        ),
    )
    r2.metric(
        t("Agua al año"),
        f"{fmt_num(costes.agua_m3_anio)} m³",
        help=t("Según el WUE de la refrigeración elegida y el clima del municipio")
        if costes.agua_m3_anio > 0
        else t("La refrigeración por aire o por inmersión no evapora agua"),
    )
    r3.metric(t("Plantilla"), t("{fte} personas", fte=fmt_num(d.fte)))
    r4, r5, r6 = st.columns(3)
    r4.metric(
        t("Parcela"),
        f"{fmt_num(d.parcela_m2)} m²",
        help=t("Edificio: {m2} m²", m2=fmt_num(d.edificio_m2)),
    )
    r5.metric("Racks", fmt_num(d.racks))
    r6.metric(t("Servidores"), fmt_num(d.servidores))


# ------------------------------------------------------------------ ficha
#: La ficha es estrecha: con tres columnas, etiquetas y cifras se cortan.
COLUMNAS_CONTEXTO = 2


def mostrar_contexto(ficha: FichaMunicipio) -> None:
    """Riesgo de inundación, clima y socioeconomía: datos que no entran en la nota."""
    indicadores = [i for i in mapa.INDICADORES_CONTEXTO if i.columna in ficha.contexto]
    if not indicadores:
        return
    st.markdown(f"**{t('Contexto del municipio')}**")
    inundable = ficha.contexto.get("pct_inundable_t100")
    if inundable is not None and inundable >= mapa.INUNDABLE_AVISO_PCT:
        st.warning(
            t(
                "El {pct} % del municipio es zona inundable con periodo de retorno de 100 años: "
                "comprueba que la parcela queda fuera.",
                pct=fmt_num(inundable, 1),
            )
        )
    columnas = st.columns(COLUMNAS_CONTEXTO)
    for posicion, indicador in enumerate(indicadores):
        valor = fmt_num(ficha.contexto[indicador.columna], indicador.decimales)
        columnas[posicion % COLUMNAS_CONTEXTO].metric(
            t(indicador.etiqueta), f"{valor} {indicador.unidad}", help=t(indicador.ayuda)
        )
    st.caption(t("Estos datos no entran en la nota: sirven para valorar el sitio."))


def mostrar_cifras(ficha: FichaMunicipio) -> None:
    """Nota y puesto en una fila y, debajo, el parecido al mercado con su lectura en una línea.

    La ficha es estrecha: con tres tarjetas en fila las etiquetas y las cifras se cortaban.
    """
    c1, c2 = st.columns(2)
    c1.metric(
        t("Nota (1-10)"),
        fmt_num(ficha.calificacion, 1),
        help=t(
            "Puntuación 0-100: {puntuacion}. Se redondea a medio punto: diferencias menores no "
            "son significativas.",
            puntuacion=fmt_num(ficha.puntuacion, 1),
        ),
    )
    c2.metric(
        t("Puesto (de {total})", total=fmt_num(ficha.total_candidatos)),
        "—" if ficha.ranking is None else f"{fmt_num(ficha.ranking)}º",
        help=t("Ranking entre los municipios que pasan los filtros"),
    )
    if ficha.parecido_mercado is None:
        return
    lectura = mapa.lectura_mercado(ficha.calificacion, ficha.parecido_mercado)
    texto = f"**{t('Parecido al mercado')}: {fmt_num(ficha.parecido_mercado)}/100**"
    st.markdown(f"{texto} · {t(lectura)}" if lectura else texto, help=t(mercado.TEXTO_AYUDA))


def _nombre_dimension(dimension: str | None) -> str:
    return "—" if dimension is None else mapa.etiqueta_dimension(dimension)


def mostrar_ficha(ficha: FichaMunicipio) -> None:
    """Ficha del municipio: nota, puesto, notas por dimensión y contexto (los costes van aparte)."""
    st.subheader(f"{ficha.nombre} ({ficha.provincia})")
    if ficha.excluido:
        st.warning(
            t(
                "Municipio excluido del ranking: {motivo}",
                motivo=traducir_motivo(ficha.motivo_exclusion),
            )
        )
    if ficha.variables_sin_dato:
        st.info(
            t(
                "Sin dato: {variables}. Puntúa con la nota neutra (50 sobre 100), que no premia "
                "ni penaliza.",
                variables=texto_variables_sin_dato(ficha.variables_sin_dato),
            )
        )
    mostrar_cifras(ficha)
    st.markdown(
        t(
            "**Punto fuerte:** {fuerte} · **punto débil:** {debil}",
            fuerte=_nombre_dimension(ficha.punto_fuerte),
            debil=_nombre_dimension(ficha.punto_debil),
        )
    )
    if len(ficha.notas) >= 3:  # un radar necesita al menos tres ejes
        st.plotly_chart(graficos_ficha.grafico_radar(ficha.notas), width="stretch")
    st.caption(
        " · ".join(f"{mapa.etiqueta_dimension(d)}: {fmt_num(n, 0)}" for d, n in ficha.notas.items())
    )
    mostrar_contexto(ficha)


def mostrar_costes_municipio(
    ficha: FichaMunicipio, tabla: pd.DataFrame, cpd: ParametrosCPD, ajustes: AjustesCostes
) -> None:
    """Costes del municipio elegido a todo el ancho, debajo del mapa y la ficha (decisión I23)."""
    st.markdown(f"### {t('Costes en {municipio}', municipio=ficha.nombre)}")
    try:
        with st.spinner(t("Calculando los costes…")):
            costes = costes_del_municipio(
                ficha.codigo_ine, cpd.potencia_it_mw, cpd.pue, cpd.factor_carga, ajustes, tabla
            )
    except (ValueError, KeyError) as error:
        st.info(t("Costes no disponibles: faltan indicadores ({error}).", error=error))
        return
    if costes is None:
        st.info(
            t("Costes no disponibles: falta la previsión de precio (`python -m cpd entrenar`).")
        )
        return
    mostrar_costes(costes)


# ------------------------------------------------------------------ pestaña
def _controles_mapa(dimensiones: list[str], hay_cpd: bool) -> tuple[str | None, bool]:
    f1, f2 = st.columns(2)
    colorear = control_traducido(
        f1.selectbox,
        t("Colorear por"),
        ["global", "dimension"],
        "mapa_colorear",
        lambda v: t(OPCIONES_COLOR[v]),
    )
    dimension = None
    if colorear != "global":
        dimension = control_traducido(
            f2.selectbox, t("Dimensión"), dimensiones, "mapa_dimension", mapa.etiqueta_dimension
        )
    interruptor_cpd, interruptor_daltonico = st.columns(2)
    mostrar_cpd = interruptor_cpd.toggle(
        t("Ver CPD reales"),
        key=CLAVE_MOSTRAR_CPD,
        disabled=not hay_cpd,
        help=t("Puntos rosa: CPD de PeeringDB. Sin conexión ni caché, no hay puntos que mostrar."),
    )
    selector_daltonico(interruptor_daltonico)
    return dimension, mostrar_cpd and hay_cpd


def pestana_mapa(
    tabla: pd.DataFrame, cpd: ParametrosCPD, ajustes: AjustesCostes, existentes: pd.DataFrame
) -> None:
    """Mapa clicable (izquierda) y ficha del municipio elegido (derecha)."""
    with st.spinner(t("Cargando los contornos municipales…")):
        geometrias = cargar_geometrias()
    izquierda, derecha = st.columns([3, 2])
    with izquierda:
        dimension, mostrar_cpd = _controles_mapa(
            mapa.dimensiones_con_nota(tabla), not existentes.empty
        )
        buscador(tabla)
        if geometrias is None:
            st.warning(
                t(
                    "No se encuentra `{fichero}` en `data/processed`: ejecuta `python -m cpd "
                    "descargar` para generarlo. Mientras tanto puedes buscar municipios por nombre.",
                    fichero=NOMBRE_GEOJSON,
                )
            )
        else:
            puntos = puntos_cpd_existentes(existentes) if mostrar_cpd else None
            evento = dibujar_mapa(geometrias, tabla, dimension, puntos)
            clic = mapa.codigo_de_seleccion(evento.selection)
            if clic is not None and clic != st.session_state.get(CLAVE_ULTIMO_CLIC):
                _elegir(clic)
            st.session_state[CLAVE_ULTIMO_CLIC] = clic
            st.caption(t("Gris = municipio excluido por los filtros."))
    with derecha:
        ficha = None
        codigo = st.session_state.get(CLAVE_SELECCION)
        if codigo is not None:
            ficha = mapa.construir_ficha(tabla, codigo)
        if ficha is None:
            st.info(t("Haz clic en un municipio del mapa o búscalo por nombre para ver su ficha."))
        else:
            mostrar_ficha(ficha)
    if ficha is not None:
        mostrar_costes_municipio(ficha, tabla, cpd, ajustes)
