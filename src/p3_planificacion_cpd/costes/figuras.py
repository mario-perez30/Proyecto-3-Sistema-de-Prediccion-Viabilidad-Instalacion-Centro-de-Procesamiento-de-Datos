"""Figura de M2: desglose por MW de CAPEX y OPEX por preset y distribución del CAPEX hyperscale."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # sin ventana: se ejecuta también en servidores y tests

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from p3_planificacion_cpd.costes.modelo import PARTIDAS_CAPEX, PARTIDAS_OPEX  # noqa: E402
from p3_planificacion_cpd.enums import PresetTamano  # noqa: E402

DPI = 130
EUR_POR_MEUR = 1e6
PRESET_REFERENCIA = PresetTamano.HYPERSCALE.value
BINS_HISTOGRAMA = 40


def _apilado(
    eje: plt.Axes,
    tablas: dict[str, pd.DataFrame],
    prefijo: str,
    partidas: tuple[str, ...],
    potencias: dict[str, float],
    titulo: str,
) -> None:
    """Barras apiladas de la mediana de cada partida por MW de TI."""
    etiquetas = list(tablas)
    inferior = np.zeros(len(etiquetas))
    for partida in partidas:
        valores = np.array(
            [
                tablas[k][f"{prefijo}_{partida}"].median() / potencias[k] / EUR_POR_MEUR
                for k in etiquetas
            ]
        )
        eje.bar(etiquetas, valores, bottom=inferior, label=partida)
        inferior = inferior + valores
    eje.set_ylim(0, inferior.max() * 1.4)
    eje.set_title(titulo)
    eje.set_ylabel("M€ por MW de TI")
    eje.legend(fontsize=7, loc="upper right")


def dibujar(
    tablas: dict[str, pd.DataFrame],
    potencias: dict[str, float],
    destino: Path,
    rango_meur: tuple[float, float],
) -> Path:
    """Dibuja y guarda la figura de M2 en `destino`."""
    fig, ejes = plt.subplots(1, 3, figsize=(15, 4.4))
    _apilado(ejes[0], tablas, "capex", PARTIDAS_CAPEX, potencias, "CAPEX mediano por MW")
    _apilado(ejes[1], tablas, "opex", PARTIDAS_OPEX, potencias, "OPEX del año 1 mediano por MW")
    capex = tablas[PRESET_REFERENCIA]["capex_total"] / EUR_POR_MEUR
    ejes[2].hist(capex, bins=BINS_HISTOGRAMA, color="#2980b9")
    ejes[2].axvspan(*rango_meur, color="#27ae60", alpha=0.2, label="rango plausible")
    ejes[2].set_title("CAPEX central, preset hyperscale, 8.131 municipios")
    ejes[2].set_xlabel("M€")
    ejes[2].set_ylabel("municipios")
    ejes[2].legend(fontsize=8)
    destino.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(destino, dpi=DPI, bbox_inches="tight")
    plt.close(fig)
    return destino
