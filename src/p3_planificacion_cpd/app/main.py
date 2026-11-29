"""Interfaz Streamlit del dashboard. Arranque:

uv run streamlit run src/p3_planificacion_cpd/app/main.py
"""

from __future__ import annotations

import sys
from pathlib import Path

# Streamlit ejecuta este archivo como script: asegura que el paquete se encuentre.
_SRC = str(Path(__file__).resolve().parents[2])
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

import pandas as pd  # noqa: E402
import plotly.graph_objects as go  # noqa: E402
import streamlit as st  # noqa: E402

from p3_planificacion_cpd.app import ajustes, logica, mapa  # noqa: E402
from p3_planificacion_cpd.app.datos import DatosApp, cargar_datos  # noqa: E402
from p3_planificacion_cpd.app.formatos import fmt_meur, fmt_num  # noqa: E402
from p3_planificacion_cpd.app.logica import ColorearPor, ControlesPanel, Ficha  # noqa: E402
from p3_planificacion_cpd.app.mapa import DeckSerializado  # noqa: E402
from p3_planificacion_cpd.enums import Dimension, PresetTamano, Refrigeracion, Terreno, Tier  # noqa: E402

ETIQUETA_PARTIDA = {
    "edificio": "Edificio e instalaciones",
    "conexion": "Conexión eléctrica",
    "suelo": "Suelo",
    "ti": "Equipos TI",
    "fv": "Fotovoltaica",
    "energia": "Energía",
    "agua": "Agua",
    "personal": "Personal",
    "mantenimiento": "Mantenimiento",
    "otros": "Otros",
    "alquiler": "Alquiler del suelo",
}
MAX_MAPAS_EN_CACHE = 6
COLOR_PRINCIPAL = "#08306b"
COLOR_BANDA = "rgba(8, 48, 107, 0.18)"


@st.cache_resource(show_spinner="Cargando datos…")
def datos_cacheados() -> DatosApp:
    """Carga única de mapa, notas e indicadores."""
    return cargar_datos()


# ------------------------------------------------------------------ panel lateral
def _aplicar_preset() -> None:
    for clave, valor in logica.valores_de_preset(st.session_state["preset"]).items():
        st.session_state[f"c_{clave}"] = valor


def _restablecer_pesos() -> None:
    for dim, peso in logica.pesos_por_defecto().items():
        st.session_state[f"peso_{dim}"] = peso


def _iniciar_estado() -> None:
    if "preset" not in st.session_state:
        st.session_state["preset"] = PresetTamano.EMPRESA.value
        _aplicar_preset()
        _restablecer_pesos()


def panel_lateral() -> tuple[ControlesPanel, dict[str, float]]:
    """Dibuja los controles y devuelve los parámetros del CPD y los pesos de la nota."""
    _iniciar_estado()
    sb = st.sidebar
    sb.header("CPD a evaluar")
    sb.selectbox(
        "Tamaño (preset)",
        [p.value for p in PresetTamano],
        key="preset",
        format_func=ajustes.ETIQUETA_PRESET.get,
        on_change=_aplicar_preset,
    )
    potencia = sb.number_input(
        "Potencia TI (MW)",
        ajustes.POTENCIA_MIN_MW,
        ajustes.POTENCIA_MAX_MW,
        step=ajustes.POTENCIA_PASO_MW,
        key="c_potencia_it_mw",
    )
    tier = sb.selectbox("Tier", [t.value for t in Tier], key="c_tier")
    refrigeracion = sb.selectbox(
        "Refrigeración",
        [r.value for r in Refrigeracion],
        key="c_refrigeracion",
        format_func=ajustes.ETIQUETA_REFRIGERACION.get,
    )
    uso = sb.slider("Uso medio (%)", ajustes.USO_MIN_PCT, ajustes.USO_MAX_PCT, key="c_uso_pct")
    vida = sb.slider(
        "Vida útil (años)", ajustes.VIDA_UTIL_MIN, ajustes.VIDA_UTIL_MAX, key="c_vida_util_anios"
    )
    terreno = sb.radio(
        "Terreno",
        [t.value for t in Terreno],
        horizontal=True,
        key="c_terreno",
        format_func=ajustes.ETIQUETA_TERRENO.get,
    )
    with sb.expander("Avanzado"):
        pue = (
            st.number_input(
                "PUE objetivo",
                ajustes.PUE_MIN,
                ajustes.PUE_MAX,
                ajustes.PUE_INICIAL,
                ajustes.PUE_PASO,
            )
            if st.checkbox("Fijar PUE objetivo (si no, el de la refrigeración y el clima)")
            else None
        )
        fv = st.number_input("FV propia (MWp)", 0.0, ajustes.FV_MAX_MWP, 0.0, ajustes.FV_PASO_MWP)
        ingreso = (
            st.number_input(
                "Ingreso (€/kW/mes)",
                0.0,
                ajustes.INGRESO_MAX_EUR_KW_MES,
                ajustes.INGRESO_INICIAL_EUR_KW_MES,
            )
            if st.checkbox("Calcular ROI y payback con un ingreso")
            else None
        )
        crisis = st.checkbox(
            "Escenario de crisis eléctrica (tipo 2022)",
            disabled=not logica.crisis_disponible(),
            help="Precio de la electricidad tipo 2022 durante los primeros años (D175).",
        )
    with sb.expander("Pesos de la nota"):
        st.button("Restablecer pesos (CPD grande)", on_click=_restablecer_pesos)
        pesos = {
            dim.value: st.slider(
                ajustes.ETIQUETA_DIMENSION[dim.value],
                ajustes.PESO_MIN,
                ajustes.PESO_MAX,
                step=ajustes.PESO_PASO,
                key=f"peso_{dim.value}",
            )
            for dim in Dimension
        }
    controles = ControlesPanel(
        potencia_it_mw=float(potencia),
        tier=tier,
        refrigeracion=refrigeracion,
        uso_pct=float(uso),
        vida_util_anios=int(vida),
        terreno=terreno,
        pue_objetivo=pue,
        fv_mwp=float(fv),
        ingreso_eur_kw_mes=ingreso,
        escenario_crisis=bool(crisis),
    )
    return controles, pesos


# ------------------------------------------------------------------ mapa
@st.cache_resource(max_entries=MAX_MAPAS_EN_CACHE, show_spinner="Pintando el mapa…")
def _mapa_cacheado(
    _datos: DatosApp,
    _tabla: pd.DataFrame,
    colorear: ColorearPor,
    dimension: str,
    vista: str,
    firma: str,
) -> DeckSerializado:
    """Mapa serializado; `firma` resume pesos y parámetros de los que depende el color."""
    capa = logica.definir_capa(_tabla, colorear, dimension)
    return DeckSerializado(mapa.especificacion_json(logica.construir_features(_datos, capa), vista))


def dibujar_mapa(
    datos: DatosApp,
    tabla: pd.DataFrame,
    colorear: ColorearPor,
    dimension: str,
    vista: str,
    pesos: dict[str, float],
    params,
):
    """Mapa pydeck por municipios (en caché); devuelve el estado de selección por clic."""
    depende_de_costes = colorear in (ColorearPor.CAPEX, ColorearPor.OPEX)
    firma = repr((sorted(pesos.items()), params if depende_de_costes else None))
    deck = _mapa_cacheado(datos, tabla, colorear, dimension, vista, firma)
    return st.pydeck_chart(
        deck, on_select="rerun", selection_mode="single-object", key=f"mapa_{vista}", height=560
    )


# ------------------------------------------------------------------ ficha
def _barras(partidas: dict[str, float]) -> go.Figure:
    claves = sorted(partidas, key=partidas.get)
    figura = go.Figure(
        go.Bar(
            x=[partidas[k] / 1e6 for k in claves],
            y=[ETIQUETA_PARTIDA[k] for k in claves],
            orientation="h",
            marker_color=COLOR_PRINCIPAL,
            hovertemplate="%{y}: %{x:,.2f} M€<extra></extra>",
        )
    )
    figura.update_layout(height=220, margin=dict(l=0, r=0, t=0, b=0), xaxis_title="M€")
    return figura


def _radar(notas: dict[str, float]) -> go.Figure:
    etiquetas = [ajustes.ETIQUETA_DIMENSION[d] for d in notas]
    valores = list(notas.values())
    figura = go.Figure(
        go.Scatterpolar(
            r=[*valores, valores[0]],
            theta=[*etiquetas, etiquetas[0]],
            fill="toself",
            line_color=COLOR_PRINCIPAL,
            hovertemplate="%{theta}: %{r:.1f}<extra></extra>",
        )
    )
    figura.update_layout(
        height=330,
        margin=dict(l=40, r=40, t=10, b=10),
        polar=dict(radialaxis=dict(range=[0, ajustes.NOTA_MAX])),
        showlegend=False,
    )
    return figura


def _grafico_opex(serie: pd.DataFrame) -> go.Figure:
    anios = serie["anio"]
    figura = go.Figure()
    figura.add_scatter(x=anios, y=serie["opex_alto"] / 1e6, line_width=0, hoverinfo="skip",
                       showlegend=False)  # fmt: skip
    figura.add_scatter(x=anios, y=serie["opex_bajo"] / 1e6, fill="tonexty", fillcolor=COLOR_BANDA,
                       line_width=0, name="Banda bajo-alto (precio)")  # fmt: skip
    figura.add_scatter(x=anios, y=serie["opex_total"] / 1e6, line_color=COLOR_PRINCIPAL,
                       name="Central")  # fmt: skip
    figura.update_layout(height=260, margin=dict(l=0, r=0, t=10, b=0), yaxis_title="M€/año",
                         legend=dict(orientation="h"))  # fmt: skip
    return figura


def _rango(rango: logica.Rango) -> str:
    return f"{fmt_meur(rango.bajo)} – {fmt_meur(rango.alto)}"


def mostrar_ficha(ficha: Ficha, datos: DatosApp, params, tabla: pd.DataFrame) -> None:
    """Ficha completa del municipio seleccionado."""
    st.subheader(f"{ficha.nombre} ({ficha.provincia})")
    c1, c2 = st.columns([1, 2])
    c1.metric("Nota global", f"{fmt_num(ficha.nota_global, 1)} / 10")
    c2.metric(
        "Puesto en el ranking",
        f"{fmt_num(ficha.ranking)} de {fmt_num(ficha.total_municipios)}",
    )
    for aviso in ficha.avisos:
        st.warning(aviso.capitalize())
    st.plotly_chart(_radar(ficha.notas_dimension), width="stretch")
    with st.expander("Indicadores clave por dimensión"):
        for dim, frases in ficha.indicadores.items():
            st.markdown(
                f"**{ajustes.ETIQUETA_DIMENSION[dim]}** ({fmt_num(ficha.notas_dimension[dim], 1)})"
            )
            st.markdown("\n".join(f"- {f}" for f in frases))
    st.markdown(f"#### CAPEX: {fmt_meur(ficha.capex.central)}")
    st.caption(f"Rango bajo–alto: {_rango(ficha.capex)}")
    st.plotly_chart(_barras(ficha.capex_partidas), width="stretch")
    st.markdown(f"#### OPEX año 1: {fmt_meur(ficha.opex.central)}")
    st.caption(f"Rango bajo–alto: {_rango(ficha.opex)}")
    st.plotly_chart(_barras(ficha.opex_partidas), width="stretch")
    st.markdown("**OPEX a lo largo de la vida útil**")
    st.plotly_chart(
        _grafico_opex(logica.serie_opex_con_bandas(datos, params, ficha.cod_ine)),
        width="stretch",
    )
    m1, m2 = st.columns(2)
    m1.metric("Coste total de vida útil", fmt_meur(ficha.coste_vida_util.central))
    m1.caption(f"Rango: {_rango(ficha.coste_vida_util)}")
    m2.metric("CO₂ anual", f"{fmt_num(ficha.co2_t_anio)} t")
    if ficha.roi is not None:
        r1, r2 = st.columns(2)
        r1.metric("ROI en la vida útil", f"{fmt_num(ficha.roi * 100, 0)} %")
        r2.metric(
            "Payback",
            "No se recupera"
            if ficha.payback_anios is None
            else f"{fmt_num(ficha.payback_anios, 1)} años",
        )


def _elegir(cod_ine: str) -> None:
    st.session_state["cod_sel"] = cod_ine


def buscador(tabla: pd.DataFrame) -> None:
    """Búsqueda por nombre como alternativa al clic."""
    texto = st.text_input("Buscar municipio", placeholder="Nombre del municipio")
    encontrados = logica.buscar_municipios(tabla, texto)
    if texto and encontrados.empty:
        st.caption("Sin resultados.")
    elif not encontrados.empty:
        st.selectbox(
            "Resultados",
            encontrados.index,
            format_func=lambda c: (
                f"{encontrados.at[c, 'nombre']} ({encontrados.at[c, 'provincia']})"
            ),
            key="resultado_busqueda",
            on_change=lambda: _elegir(st.session_state["resultado_busqueda"]),
        )
        if st.session_state.get("cod_sel") != st.session_state.get("resultado_busqueda") and (
            st.session_state.get("ultima_busqueda") != texto
        ):
            _elegir(st.session_state["resultado_busqueda"])
        st.session_state["ultima_busqueda"] = texto


def mostrar_top(tabla: pd.DataFrame) -> None:
    """Top-10 del ranking con los pesos actuales."""
    top = logica.top_n(tabla)
    st.markdown("#### Top 10 con los pesos actuales")
    st.dataframe(
        pd.DataFrame(
            {
                "Puesto": top["ranking"],
                "Municipio": top["nombre"],
                "Provincia": top["provincia"],
                "Nota": top["nota_global"].map(lambda v: fmt_num(v, 1)),
                "CAPEX": top["capex_total"].map(fmt_meur),
                "OPEX año 1": top["opex_anio1"].map(fmt_meur),
            }
        ).reset_index(drop=True),
        hide_index=True,
        width="stretch",
    )


def main() -> None:
    """Punto de entrada de la app."""
    st.set_page_config(page_title="Viabilidad de CPD en España", layout="wide")
    st.title("Viabilidad de un CPD por municipio")
    datos = datos_cacheados()
    controles, pesos = panel_lateral()
    try:
        params = logica.parametros_desde_controles(controles)
    except ValueError as error:
        st.error(f"Parámetros no válidos: {error}")
        st.stop()
    tabla = logica.tabla_municipios(
        logica.calcular_notas(datos, pesos), logica.calcular_tabla_costes(datos, params)
    )

    izquierda, derecha = st.columns([3, 2])
    with izquierda:
        f1, f2, f3 = st.columns(3)
        colorear = f1.selectbox("Colorear por", list(ColorearPor))
        dimension = Dimension.ENERGIA.value
        if colorear == ColorearPor.DIMENSION:
            dimension = f2.selectbox(
                "Dimensión",
                [d.value for d in Dimension],
                format_func=ajustes.ETIQUETA_DIMENSION.get,
            )
        vista = f3.selectbox("Vista", list(ajustes.VISTAS_MAPA))
        buscador(tabla)
        evento = dibujar_mapa(datos, tabla, colorear, dimension, vista, pesos, params)
        clic = logica.codigo_de_seleccion(evento.selection)
        if clic is not None and clic != st.session_state.get("ultimo_clic"):
            _elegir(clic)
        st.session_state["ultimo_clic"] = clic
        mostrar_top(tabla)
    with derecha:
        cod = st.session_state.get("cod_sel")
        if logica.seleccionar(tabla, cod) is None:
            st.info("Haz clic en un municipio del mapa o búscalo por nombre para ver su ficha.")
        else:
            mostrar_ficha(
                logica.construir_ficha(tabla, datos.indicadores, cod), datos, params, tabla
            )


main()
