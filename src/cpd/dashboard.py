"""Cuadro de mandos interactivo (Streamlit) de la plataforma de viabilidad de CPD.

Se lanza con ``streamlit run app.py`` desde la raíz del proyecto. Pestañas:

0. **Mapa**: mapa de municipios clicable (puntuación o nota por dimensión) y ficha con la nota,
   el ranking, el radar de dimensiones y el CAPEX/OPEX del CPD (:mod:`cpd.dashboard_mapa`).
1. **Ranking**: mapa y tabla de la puntuación de viabilidad, recalculada al momento con los
   parámetros del CPD, los filtros y los pesos de la barra lateral.
2. **Simulador**: indicadores del CPD en el municipio elegido (coste de la energía del modelo
   de costes, peso en la red, clima…), la demanda eléctrica nacional a 10 años con y sin el CPD
   y la comparación con otros municipios.

Toda la lógica de cálculo está en :mod:`cpd.viabilidad` y :mod:`cpd.simulador`; este módulo
solo presenta.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Any

import pandas as pd
import plotly.express as px
import streamlit as st

from cpd import (
    config,
    dashboard_mapa,
    estabilidad,
    estilo,
    ficha_costes,
    graficos_ficha,
    idioma,
    mapa,
    mercado,
    simulador,
    territorio,
    viabilidad,
)
from cpd.costes import ajustes
from cpd.costes.supuestos import SUPUESTOS
from cpd.costes.tipos import Refrigeracion
from cpd.formatos import fmt_num
from cpd.idioma import t, traducir_motivo

NOMBRES = mapa.ETIQUETA_DIMENSION  # las dimensiones de la puntuación, con su texto en español


@st.cache_data(show_spinner=False)
def cargar_base() -> tuple[pd.DataFrame, pd.Series]:
    """Indicadores de todos los municipios (clima, transporte y territoriales) y demanda."""
    return territorio.cargar_indicadores(), viabilidad.demanda_anual_ccaa()


@st.cache_data(show_spinner=False)
def calcular(
    potencia: float,
    pue: float,
    carga: float,
    poblacion_minima: float,
    sin_islas: bool,
    pesos: tuple,
    comunidades: tuple = (),
    provincias: tuple = (),
    poblacion_50km_minima: float = viabilidad.Filtros.poblacion_50km_minima,
    requisitos: tuple = (),
) -> pd.DataFrame:
    """Nota de todos los municipios con el CPD, los filtros y los requisitos elegidos.

    ``requisitos`` son los pares ``(campo, valor)`` de :func:`requisitos_cpd`. Lanza
    ``viabilidad.SinCandidatosError`` si ningún municipio pasa los filtros.
    """
    indicadores, demanda = cargar_base()
    cpd = viabilidad.ParametrosCPD(potencia, pue, carga)
    opciones = dict(requisitos)
    refrigeracion = opciones.pop("refrigeracion", None)
    filtros = viabilidad.Filtros(
        poblacion_50km_minima=poblacion_50km_minima,
        poblacion_municipio_minima=poblacion_minima,
        excluir_extrapeninsulares=sin_islas,
        comunidades=comunidades,
        provincias=provincias,
        **opciones,
    )
    variables = viabilidad.variables(indicadores, None, demanda, cpd)
    if refrigeracion and "grados_dia_refrigeracion" in variables.columns:
        variables[viabilidad.COLUMNA_WUE] = ajustes.wue_real(
            variables["grados_dia_refrigeracion"].to_numpy(dtype=float),
            Refrigeracion(refrigeracion),
            SUPUESTOS,
        )
    tabla = viabilidad.puntuar(variables, dict(pesos), filtros)
    # Rango de puestos si cambian los pesos (cpd.estabilidad): lo usan el ranking y la ficha.
    tabla = estabilidad.anadir_a_tabla(tabla, {**viabilidad.PESOS_DIMENSION, **dict(pesos)})
    # Parecido al mercado (modelo M4, probabilidad fuera de muestra): ficha y ranking.
    return mercado.anadir_a_tabla(tabla, mercado.cargar())


@st.cache_data
def cargar_cpd_existentes() -> pd.DataFrame:
    try:
        return viabilidad.cpd_existentes()
    except Exception:  # sin conexión ni caché: el dashboard funciona sin la validación
        return pd.DataFrame(columns=["nombre", "ciudad", "lat", "lon"])


CLAVE_RESTABLECER_PESOS = "restablecer_pesos"


def clave_peso(dimension: str) -> str:
    """Clave del deslizador del peso de una dimensión."""
    return f"peso_{dimension}"


def restablecer_pesos() -> None:
    """Devuelve los deslizadores de pesos a ``viabilidad.PESOS_DIMENSION``."""
    for dimension in NOMBRES:
        st.session_state[clave_peso(dimension)] = viabilidad.PESOS_DIMENSION[dimension]


def controles_pesos(zona: Any) -> dict[str, float]:
    """Un deslizador por dimensión y un botón para volver a los pesos por defecto."""
    for dimension in NOMBRES:
        st.session_state.setdefault(clave_peso(dimension), viabilidad.PESOS_DIMENSION[dimension])
    pesos = {
        d: zona.slider(mapa.etiqueta_dimension(d), 0.0, 1.0, step=0.05, key=clave_peso(d))
        for d in NOMBRES
    }
    zona.button(t("Restablecer pesos"), key=CLAVE_RESTABLECER_PESOS, on_click=restablecer_pesos)
    return pesos


def texto_pendientes(sin_datos: dict[str, str]) -> str | None:
    """Aviso de dimensiones sin datos, o ``None`` si no falta ninguna."""
    if not sin_datos:
        return None
    pendientes = ", ".join(f"{d} ({r})" for d, r in sin_datos.items())
    return t(
        "Pendientes de datos: {pendientes}. Sus pesos se reparten entre el resto.",
        pendientes=pendientes,
    )


CLAVE_IDIOMA = "idioma"


def selector_idioma() -> None:
    """Selector de idioma arriba de la barra lateral; fija el idioma de esta ejecución."""
    st.session_state.setdefault(CLAVE_IDIOMA, idioma.POR_DEFECTO)
    st.sidebar.segmented_control(
        "Idioma · Language · Idioma",
        list(idioma.IDIOMAS),
        format_func=idioma.IDIOMAS.get,
        key=CLAVE_IDIOMA,
        label_visibility="collapsed",
    )
    # Sin selección (clic sobre la opción activa) se queda el idioma por defecto.
    idioma.establecer(st.session_state.get(CLAVE_IDIOMA) or idioma.POR_DEFECTO)


def barra_lateral() -> dict:
    """Lo esencial a la vista (tamaño, potencia y zona) y el resto en bloques plegados."""
    sb = st.sidebar
    sb.header(t("CPD a instalar"))
    # Potencia y carga llevan clave para que el «tamaño de referencia» las rellene.
    st.session_state.setdefault(dashboard_mapa.CLAVE_POTENCIA, 50.0)
    st.session_state.setdefault(dashboard_mapa.CLAVE_CARGA, 0.75)
    dashboard_mapa.selector_tamano(sb)
    potencia = sb.number_input(
        t("Potencia TI (MW)"), 1.0, 1000.0, step=5.0, key=dashboard_mapa.CLAVE_POTENCIA
    )
    sb.header(t("Zona"))
    with st.spinner(t("Cargando datos del Data Lake…")):
        municipios = cargar_base()[0]
    nombres_ccaa = dict(municipios[["ccaa", "codigo_ccaa"]].drop_duplicates().to_numpy())
    elegidas = sb.multiselect(
        t("Comunidades"),
        sorted(nombres_ccaa),
        key="zona_comunidades",
        help=t("Vacío = toda España. La puntuación compara solo los municipios de la zona"),
    )
    en_zona = municipios[municipios["ccaa"].isin(elegidas)] if elegidas else municipios
    provincias = sb.multiselect(
        t("Provincias"), sorted(en_zona["provincia"].dropna().unique()), key="zona_provincias"
    )

    with sb.expander(t("Detalles técnicos del CPD")):
        dashboard_mapa.iniciar_estado_costes()  # el PUE inicial sale de la refrigeración
        pue = st.slider(
            "PUE", 1.05, 2.0, step=0.01, key=dashboard_mapa.CLAVE_PUE,
            help=t(
                "Energía total / energía de los equipos TI. Se ajusta solo al elegir la "
                "refrigeración o el tamaño de referencia"
            ),
        )  # fmt: skip
        carga = st.slider(
            t("Factor de carga"), 0.3, 1.0, step=0.05,
            help=t("Uso medio de la potencia TI"), key=dashboard_mapa.CLAVE_CARGA,
        )  # fmt: skip
        tier, refrigeracion = dashboard_mapa.controles_tecnicos(st)
    with sb.expander(t("Requisitos del CPD")):
        requisitos = requisitos_cpd(st, refrigeracion)
    with sb.expander(t("Costes")):
        ajustes_costes = dashboard_mapa.controles_economicos(st, tier, refrigeracion)
    with sb.expander(t("Filtros")):
        poblacion = st.number_input(
            t("Habitantes mínimos del municipio"), 0, 100_000, 5_000, step=1_000,
            key="filtro_poblacion",
            help=t("Un CPD grande necesita suelo industrial, servicios municipales y accesos"),
        )  # fmt: skip
        poblacion_50km = st.number_input(
            t("Habitantes mínimos a 50 km"), 0, 5_000_000,
            int(viabilidad.Filtros.poblacion_50km_minima), step=50_000, key="filtro_poblacion_50km",
            help=t(
                "Suma de los municipios a menos de 50 km: personal técnico y servicios. Es un "
                "filtro distinto del mínimo del propio municipio; ponlo a 0 para desactivarlo"
            ),
        )  # fmt: skip
        sin_islas = st.checkbox(t("Solo sistema peninsular"), key="filtro_sin_islas")
    with sb.expander(t("Pesos de la nota")):
        pesos = controles_pesos(st)
        con_datos = {c.dimension for c in viabilidad.CRITERIOS if c.variable in municipios.columns}
        sin_datos = {d: r for d, r in viabilidad.PENDIENTES.items() if d not in con_datos}
        if "dist_salida_autovia_km" not in municipios.columns:
            sin_datos["transporte"] = "ejecuta python -m cpd descargar"
        aviso = texto_pendientes(sin_datos)
        if aviso:
            st.caption(aviso)
    return {
        "potencia": potencia,
        "pue": pue,
        "carga": carga,
        "costes": ajustes_costes,
        "poblacion": poblacion,
        "poblacion_50km": poblacion_50km,
        "sin_islas": sin_islas,
        "comunidades": tuple(nombres_ccaa[c] for c in elegidas),
        "provincias": tuple(provincias),
        "pesos": pesos,
        "requisitos": requisitos,
    }


#: Topes de los requisitos del CPD en la barra lateral.
LATENCIA_MAXIMA_TOPE_MS = 20.0
WUE_MAXIMO_TOPE_L_KWH = 5.0


def requisitos_cpd(zona: Any, refrigeracion: str) -> tuple:
    """Renovable mínima, latencia máxima y WUE máximo; vacío = sin requisito (decisión I20).

    Devuelve pares ``(campo, valor)`` de ``viabilidad.Filtros`` (hashables, para la caché de
    :func:`calcular`), más la refrigeración con la que se estima el WUE de cada municipio.
    """
    renovable = zona.slider(
        t("Renovable mínima de la comunidad (%)"), 0, 100, 0, 5, key="requisito_renovable",
        help=t("Generación renovable de la comunidad autónoma (REE). 0 = sin requisito"),
    )  # fmt: skip
    latencia = zona.number_input(
        t("Latencia máxima al punto neutro (ms)"), 0.5, LATENCIA_MAXIMA_TOPE_MS, None, 0.5,
        key="requisito_latencia", placeholder=t("Sin límite"),
        help=t(
            "Ida y vuelta por fibra hasta el IXP más cercano: la distancia en línea recta × 1,5 "
            "de recorrido del cable, a 200 km por milisegundo. 1 ms ≈ 67 km"
        ),
    )  # fmt: skip
    wue = zona.number_input(
        t("WUE máximo (L/kWh)"), 0.0, WUE_MAXIMO_TOPE_L_KWH, None, 0.1, format="%.1f",
        key="requisito_wue", placeholder=t("Sin límite"),
        help=t(
            "Litros de agua por kWh de TI con la refrigeración elegida y el calor del municipio. "
            "Con aire o inmersión es 0"
        ),
    )  # fmt: skip
    return (
        ("pct_renovable_minimo", renovable / 100),
        ("latencia_maxima_ms", latencia),
        ("wue_maximo", wue),
        ("refrigeracion", refrigeracion),
    )


def mostrar_sin_candidatos(error: viabilidad.SinCandidatosError) -> None:
    """Explica por qué no queda ningún municipio y qué filtro conviene relajar."""
    if not error.total:
        st.warning(t("La zona elegida no tiene municipios. Cambia las comunidades o provincias."))
        return
    st.warning(
        t(
            "Ningún municipio cumple a la vez todos los filtros y requisitos (de {total} en la "
            "zona). Relaja alguno en la barra lateral.",
            total=fmt_num(error.total),
        )
    )
    orden = sorted(error.excluidos_por_filtro.items(), key=lambda par: -par[1])
    lineas = [f"- {traducir_motivo(motivo)}: {fmt_num(n)}" for motivo, n in orden]
    st.markdown("\n".join([t("**Cuántos municipios quita cada filtro por sí solo:**"), *lineas]))


def dimensiones(tabla: pd.DataFrame) -> list[str]:
    """Dimensiones con nota en la tabla (sin datos de transporte, por ejemplo, no hay nota)."""
    return [d for d in NOMBRES if f"nota_{d}" in tabla.columns]


def cifras_portada(tabla: pd.DataFrame, validacion: dict) -> list[estilo.Cifra]:
    """Cifras clave de la portada, calculadas con los filtros aplicados."""
    candidatos = tabla[~tabla["excluido"]]
    mejor = candidatos["calificacion"].max() if len(candidatos) else None
    return [
        estilo.Cifra("Candidatos", len(candidatos)),
        estilo.Cifra("Mejor nota", None if pd.isna(mejor) else float(mejor), decimales=1),
        estilo.Cifra("Municipios con CPD", validacion.get("municipios_con_cpd")),
    ]


def validacion_actual(tabla: pd.DataFrame) -> dict:
    """Validación con los CPD existentes (vacía si no hay CPD cargados)."""
    existentes = cargar_cpd_existentes()
    return viabilidad.validar_con_cpd_existentes(tabla, existentes) if len(existentes) else {}


def pestana_ranking(tabla: pd.DataFrame, validacion: dict) -> None:
    candidatos = tabla[~tabla["excluido"]]
    columnas = st.columns(4)
    columnas[0].metric(
        t("Candidatos (de {total})", total=fmt_num(len(tabla))),
        fmt_num(len(candidatos)),
        help=t("Municipios que pasan los filtros de exclusión"),
    )
    columnas[1].metric(
        t("Mejor municipio (nota {nota})", nota=fmt_num(candidatos.iloc[0]["calificacion"], 1)),
        candidatos.iloc[0]["nombre"],
    )
    if validacion:
        columnas[2].metric(
            t("{n} municipios con CPD: percentil mediano", n=validacion["municipios_con_cpd"]),
            fmt_num(validacion["percentil_mediano"]),
            help=t(
                "Cada municipio cuenta una vez. CPD de PeeringDB a menos de 25 km de un "
                "candidato; optimista: los pesos se revisaron con ellos"
            ),
        )
        columnas[3].metric(
            t("Municipios con CPD en el 25 % superior"),
            f"{fmt_num(validacion['pct_en_el_25_superior'])} %",
        )

    numero = st.slider(t("Municipios en la tabla"), 10, 200, 25, 5, key="ranking_numero")
    # Estabilidad ante los pesos: rango de puestos y probabilidad de top 10 si los pesos se
    # mueven alrededor de los elegidos (columnas de cpd.estabilidad.anadir_a_tabla).
    con_estab = candidatos.assign(
        puestos_p05_p95=candidatos["puesto_p05"].round().astype(int).astype(str)
        + "–"
        + candidatos["puesto_p95"].round().astype(int).astype(str),
        punto_fuerte=candidatos["punto_fuerte"].map(mapa.etiqueta_dimension),
        punto_debil=candidatos["punto_debil"].map(mapa.etiqueta_dimension),
    )
    vista = con_estab.head(numero)[
        [
            "ranking",
            "nombre",
            "provincia",
            "calificacion",
            "puntuacion",
            "puestos_p05_p95",
            "prob_top10",
            mercado.COLUMNA,
            *[f"nota_{d}" for d in dimensiones(tabla)],
            "punto_fuerte",
            "punto_debil",
        ]
    ]
    configuracion = {
        f"nota_{d}": st.column_config.ProgressColumn(
            mapa.etiqueta_dimension(d), min_value=0, max_value=100, format="%.0f"
        )
        for d in dimensiones(tabla)
    }
    configuracion["calificacion"] = st.column_config.NumberColumn(
        t("Nota (1-10)"),
        format="%.1f",
        help=t(
            "Puntuación 0-100 pasada a 1-10 en medios puntos: diferencias menores no son "
            "significativas"
        ),
    )
    configuracion["puntuacion"] = st.column_config.NumberColumn(
        t("Puntuación (0-100)"), format="%.1f"
    )
    configuracion["puestos_p05_p95"] = st.column_config.TextColumn(
        t("Puestos si cambian los pesos"),
        help=t("Del 5 % al 95 % de 500 combinaciones de pesos sorteadas alrededor de las elegidas"),
    )
    configuracion["prob_top10"] = st.column_config.ProgressColumn(
        t("Prob. top 10"),
        min_value=0,
        max_value=1,
        format="percent",
        help=t(
            "Fracción de esas combinaciones de pesos en que el municipio queda entre los 10 "
            "primeros"
        ),
    )
    configuracion[mercado.COLUMNA] = st.column_config.ProgressColumn(
        t("Parecido al mercado"),
        min_value=0,
        max_value=mercado.PERCENTIL_MAXIMO,
        format="%.0f",
        help=t(mercado.TEXTO_AYUDA),
    )
    configuracion["ranking"] = st.column_config.NumberColumn(t("Puesto"))
    configuracion["nombre"] = st.column_config.TextColumn(t("Municipio"))
    configuracion["provincia"] = st.column_config.TextColumn(t("Provincia"))
    configuracion["punto_fuerte"] = st.column_config.TextColumn(t("Punto fuerte"))
    configuracion["punto_debil"] = st.column_config.TextColumn(t("Punto débil"))
    st.dataframe(vista, hide_index=True, width="stretch", column_config=configuracion)
    st.download_button(
        t("Descargar todos los municipios (CSV)"),
        tabla.drop(columns=["geometry"], errors="ignore").to_csv(index=False).encode("utf-8"),
        "puntuacion_municipios.csv",
    )


def costes_simulador(
    fila: pd.Series, cpd: viabilidad.ParametrosCPD, ajustes: Any, tabla: pd.DataFrame
) -> ficha_costes.CostesMunicipio | None:
    """Los mismos costes (M2) que la ficha del mapa; ``None`` si no se pueden calcular."""
    try:
        return dashboard_mapa.costes_del_municipio(
            fila[mapa.CLAVE], cpd.potencia_it_mw, cpd.pue, cpd.factor_carga, ajustes, tabla
        )
    except (ValueError, KeyError):
        return None


def grafico_demanda_simulador(consumo_mwh_anio: float) -> None:
    """Demanda nacional a 10 años con y sin el CPD, y su peso en el primer año completo."""
    prevision = simulador.cargar_prevision_consumo()
    if prevision is None:
        st.info(t("Sin previsión de demanda: ejecuta `python -m cpd entrenar consumo`."))
        return
    st.markdown(f"**{t('Demanda eléctrica nacional: próximos 10 años')}**")
    st.plotly_chart(graficos_ficha.grafico_demanda(prevision, consumo_mwh_anio), width="stretch")
    st.caption(
        t(
            "El CPD supondría el {peso} % de la demanda nacional prevista. El modelo (Holt-Winters "
            "amortiguado) no incluye cambios estructurales como el vehículo eléctrico o nuevos CPD.",
            peso=fmt_num(simulador.peso_demanda_nacional_pct(prevision, consumo_mwh_anio), 2),
        )
    )


def pestana_simulador(tabla: pd.DataFrame, parametros: dict) -> None:
    etiquetas = tabla["nombre"] + " (" + tabla["provincia"].fillna("") + ")"
    elegido = st.selectbox(t("Municipio"), etiquetas.tolist(), index=0, key="simulador_municipio")
    fila = tabla.loc[etiquetas[etiquetas == elegido].index[0]]
    previsiones = simulador.cargar_previsiones()
    cpd = viabilidad.ParametrosCPD(parametros["potencia"], parametros["pue"], parametros["carga"])
    costes = costes_simulador(fila, cpd, parametros["costes"], tabla)
    if costes is not None:  # consumo y punta con el PUE corregido por el clima, como en M2
        cpd = replace(cpd, pue=costes.pue_real)
    resultado = simulador.simular(fila, cpd, *previsiones)
    consumo_mwh = resultado.consumo_anual_gwh * 1000

    if resultado.excluido:
        st.warning(
            t("Municipio excluido: {motivo}", motivo=traducir_motivo(resultado.motivo_exclusion))
        )
    columnas = st.columns(4)
    columnas[0].metric(
        t("Nota (1-10)")
        if resultado.ranking is None
        else t("Nota (1-10, puesto {puesto})", puesto=fmt_num(resultado.ranking)),
        "—"
        if resultado.puntuacion is None
        else fmt_num(float(viabilidad.calificacion(pd.Series([resultado.puntuacion])).iloc[0]), 1),
        help=None
        if resultado.puntuacion is None
        else t("Puntuación 0-100: {puntuacion}", puntuacion=fmt_num(resultado.puntuacion, 1)),
    )
    columnas[1].metric(
        t("Consumo anual ({mw} MW máx.)", mw=fmt_num(resultado.potencia_maxima_mw)),
        f"{fmt_num(resultado.consumo_anual_gwh)} GWh",
    )
    if costes is None:
        columnas[2].metric(t("Coste energía año 1"), "—")
        huella = resultado.huella_t_co2
    else:
        energia = costes.energia_anio1
        columnas[2].metric(
            t(
                "Coste energía año 1 (rango {bajo}-{alto} M€)",
                bajo=fmt_num(energia.bajo / 1e6),
                alto=fmt_num(energia.alto / 1e6),
            ),
            f"{fmt_num(energia.central / 1e6, 1)} M€",
            help=t("Escenario central; entre paréntesis, con el precio bajo y alto previsto"),
        )
        huella = costes.co2_t_anio
    columnas[3].metric(t("Huella de carbono (kt CO₂/año)"), fmt_num(huella / 1000))
    columnas = st.columns(4)
    columnas[0].metric(
        t("Peso en la demanda de su comunidad"), f"{fmt_num(resultado.peso_demanda_ccaa_pct, 2)} %"
    )
    columnas[1].metric(t("Peso en la punta nacional"), f"{fmt_num(resultado.peso_punta_pct, 2)} %")
    if resultado.clima:
        columnas[2].metric(
            t("Días ≥ 35 °C al año"), fmt_num(resultado.clima.get("dias_calor_35", float("nan")))
        )
        columnas[3].metric(
            t("Grados-día de refrigeración"),
            fmt_num(resultado.clima.get("grados_dia_refrigeracion", float("nan"))),
        )
    if pd.notna(fila.get("dist_salida_autovia_km")):
        columnas = st.columns(4)
        columnas[0].metric(
            t("Salida de autovía más cercana"),
            f"{fmt_num(fila['dist_salida_autovia_km'], 1)} km",
            help=t("En línea recta desde el centro del municipio (OpenStreetMap)"),
        )
        columnas[1].metric(
            t("Aeropuerto más cercano ({iata})", iata=fila["aeropuerto_iata"]),
            f"{fmt_num(fila['dist_aeropuerto_km'])} km",
            help=t(
                "{aeropuerto}, con vuelos regulares (OurAirports). En línea recta",
                aeropuerto=fila["aeropuerto"],
            ),
        )

    notas = pd.DataFrame(
        {
            t("Dimensión"): [mapa.etiqueta_dimension(d) for d in resultado.notas],
            t("Nota"): list(resultado.notas.values()),
        }
    )
    st.plotly_chart(
        estilo.tema_plotly(
            px.bar(
                notas,
                x=t("Nota"),
                y=t("Dimensión"),
                orientation="h",
                range_x=[0, 100],
                color_discrete_sequence=[estilo.VIOLETA],
                height=260,
                title=t("Nota por dimensión"),
            )
        ),
        width="stretch",
    )
    otros = st.multiselect(
        t("Comparar con"),
        etiquetas.tolist(),
        default=etiquetas.head(3).tolist(),
        key="simulador_comparar",
    )
    if otros:
        comparacion = tabla.loc[etiquetas[etiquetas.isin([elegido, *otros])].index]
        st.dataframe(
            comparacion[["nombre", "provincia", "puntuacion", "ranking", *[f"nota_{d}" for d in dimensiones(tabla)], "dias_calor_35", "poblacion_50km",
                         *[c for c in ("dist_salida_autovia_km", "dist_aeropuerto_km") if c in tabla]]],
            hide_index=True, width="stretch",
        )  # fmt: skip
    grafico_demanda_simulador(consumo_mwh)
    st.caption(
        t(
            "El coste de la energía y la huella salen del modelo de costes, igual que en la ficha "
            "del mapa: precio de mercado previsto más {peajes} €/MWh de peajes y cargos, con el "
            "PUE corregido por el clima del municipio y el mix eléctrico de su comunidad.",
            peajes=fmt_num(ficha_costes.SUPUESTOS.peajes_cargos_eur_mwh),
        )
    )


def main() -> None:
    st.set_page_config(page_title="Viabilidad CPD", page_icon="🏭", layout="wide")
    st.markdown(estilo.css(), unsafe_allow_html=True)  # st.html descarta un bloque solo de <style>
    selector_idioma()  # lo primero: fija el idioma de todo lo que se pinta después
    faltan = [
        f
        for f in ("municipios.parquet", "clima_municipios.parquet", "demanda_ccaa_mensual.parquet")
        if not (config.PROCESSED_DIR / f).exists()
    ]
    if faltan:
        st.error(
            t(
                "Faltan datos ({ficheros}). Ejecuta primero `python -m cpd descargar` (ver el "
                "manual de instalación).",
                ficheros=", ".join(faltan),
            )
        )
        st.stop()
    parametros = barra_lateral()
    try:
        with st.spinner(t("Calculando la puntuación…")):
            tabla = calcular(
                parametros["potencia"],
                parametros["pue"],
                parametros["carga"],
                parametros["poblacion"],
                parametros["sin_islas"],
                tuple(parametros["pesos"].items()),
                parametros["comunidades"],
                parametros["provincias"],
                parametros["poblacion_50km"],
                parametros["requisitos"],
            )
    except viabilidad.SinCandidatosError as error:
        mostrar_sin_candidatos(error)
        st.stop()
    validacion = validacion_actual(tabla)
    cpd = viabilidad.ParametrosCPD(parametros["potencia"], parametros["pue"], parametros["carga"])
    st.html(estilo.portada_html(cifras_portada(tabla, validacion)))
    st.html(estilo.navegacion_html())
    # «Mapa» va primero: es la entrada principal (clic en un municipio -> ficha con costes).
    contenido = {
        "mapa": lambda: dashboard_mapa.pestana_mapa(
            tabla, cpd, parametros["costes"], cargar_cpd_existentes()
        ),
        "ranking": lambda: pestana_ranking(tabla, validacion),
        "simulador": lambda: pestana_simulador(tabla, parametros),
    }
    for numero, seccion in enumerate(estilo.SECCIONES, start=1):
        with st.container(key=f"seccion_{seccion.ancla}"):
            st.html(estilo.cabecera_seccion_html(numero, seccion))
            contenido[seccion.ancla]()
