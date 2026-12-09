"""Gráficos plotly de la ficha y del simulador: notas, costes y demanda (sin streamlit)."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go

from cpd import estilo, ficha_costes, mapa
from cpd.idioma import t

COLOR_PRINCIPAL = estilo.VIOLETA
COLOR_BANDA = estilo.BANDA
ALTURA_RADAR_PX = 280
MARGEN_RADAR_PX = {"l": 70, "r": 70, "t": 30, "b": 30}
ALTURA_BARRAS_PX = 230
ALTURA_SERIE_PX = 260
EUR_POR_MEUR = 1e6
MWH_POR_TWH = 1e6
MESES_ANIO = 12


def grafico_radar(notas: dict[str, float]) -> go.Figure:
    """Radar de notas por dimensión (0-100)."""
    etiquetas = [mapa.etiqueta_dimension(d) for d in notas]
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
        height=ALTURA_RADAR_PX,
        # Márgenes para que quepan las etiquetas de arriba y abajo (antes se cortaba «Suelo»).
        margin=MARGEN_RADAR_PX,
        polar={
            "radialaxis": {
                "range": [mapa.NOTA_MIN, mapa.NOTA_MAX],
                "showticklabels": False,  # las notas exactas están en el texto de debajo
                "ticks": "",
            },
            "angularaxis": {"tickfont": {"size": 11}},
        },
        showlegend=False,
    )
    return estilo.tema_plotly(figura)


def grafico_partidas(partidas: dict[str, float]) -> go.Figure:
    """Barras horizontales (M€) de las partidas de CAPEX u OPEX, de mayor a menor."""
    claves = sorted(partidas, key=lambda k: partidas[k])
    figura = go.Figure(
        go.Bar(
            x=[partidas[k] / EUR_POR_MEUR for k in claves],
            y=[t(ficha_costes.ETIQUETA_PARTIDA[k]) for k in claves],
            orientation="h",
            marker_color=COLOR_PRINCIPAL,
            hovertemplate="%{y}: %{x:,.2f} M€<extra></extra>",
        )
    )
    figura.update_layout(height=ALTURA_BARRAS_PX, margin={"l": 0, "r": 0, "t": 0, "b": 0})
    figura.update_xaxes(title="M€")
    return estilo.tema_plotly(figura)


def grafico_opex(serie: pd.DataFrame) -> go.Figure:
    """OPEX anual central con la banda del precio eléctrico bajo y alto."""
    anios = serie["anio"]
    figura = go.Figure()
    figura.add_scatter(
        x=anios,
        y=serie["opex_alto"] / EUR_POR_MEUR,
        line_width=0,
        hoverinfo="skip",
        showlegend=False,
    )
    figura.add_scatter(
        x=anios, y=serie["opex_bajo"] / EUR_POR_MEUR, fill="tonexty", fillcolor=COLOR_BANDA,
        line_width=0, name=t("Banda de precio bajo-alto"),
    )  # fmt: skip
    figura.add_scatter(
        x=anios, y=serie["opex_total"] / EUR_POR_MEUR, line_color=COLOR_PRINCIPAL, name=t("Central")
    )
    figura.update_layout(
        height=ALTURA_SERIE_PX,
        margin={"l": 0, "r": 0, "t": 10, "b": 0},
        yaxis_title=t("M€/año"),
        legend={"orientation": "h"},
        hovermode="x unified",
    )
    return estilo.tema_plotly(figura)


def grafico_demanda(prevision: pd.DataFrame, consumo_cpd_mwh_anio: float) -> go.Figure:
    """Demanda eléctrica nacional prevista (TWh/mes, banda del 90 %) y la misma con el CPD."""
    meses = prevision["mes"]
    figura = go.Figure()
    figura.add_scatter(
        x=meses, y=prevision["superior"] / MWH_POR_TWH, line_width=0, hoverinfo="skip",
        showlegend=False,
    )  # fmt: skip
    figura.add_scatter(
        x=meses, y=prevision["inferior"] / MWH_POR_TWH, fill="tonexty", fillcolor=COLOR_BANDA,
        line_width=0, name=t("Intervalo del 90 %"),
    )  # fmt: skip
    figura.add_scatter(
        x=meses, y=prevision["prediccion"] / MWH_POR_TWH, line_color=COLOR_PRINCIPAL,
        name=t("Demanda prevista"),
    )  # fmt: skip
    con_cpd = (prevision["prediccion"] + consumo_cpd_mwh_anio / MESES_ANIO) / MWH_POR_TWH
    figura.add_scatter(
        x=meses, y=con_cpd, line={"color": estilo.ROSA, "dash": "dot"}, name=t("Con el CPD")
    )
    figura.update_layout(
        height=ALTURA_SERIE_PX,
        margin={"l": 0, "r": 0, "t": 10, "b": 0},
        yaxis_title=t("TWh/mes"),
        legend={"orientation": "h"},
        hovermode="x unified",
    )
    return estilo.tema_plotly(figura)
