"""Figuras de M3: serie y previsión con bandas, error por horizonte y un origen de backtesting."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")  # sin ventana: se ejecuta también en servidores y tests

import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

DPI = 130
COLOR_SERIE = "#1f3b5c"
COLOR_PREVISION = "#c0392b"
COLOR_PVPC = "#7f8c8d"
COLOR_CRISIS = "#f1c40f"
COLORES_MODELO = {
    "media": "#95a5a6",
    "naive": "#7f8c8d",
    "naive_estacional": "#34495e",
    "ets": "#2980b9",
    "sarima": "#27ae60",
    "reversion": "#c0392b",
}
ETIQUETA_EJE_PRECIO = "Precio (EUR/MWh, nominales)"


def _guardar(figura: plt.Figure, destino: Path) -> Path:
    """Guarda la figura en `destino` (creando la carpeta) y la cierra."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    figura.savefig(destino, dpi=DPI, bbox_inches="tight")
    plt.close(figura)
    return destino


def _marcar_crisis(eje: plt.Axes, cfg: dict[str, Any]) -> None:
    """Sombrea el periodo de crisis de la configuración."""
    eje.axvspan(
        pd.Timestamp(cfg["crisis"]["inicio"]),
        pd.Timestamp(cfg["crisis"]["fin"]) + pd.offsets.MonthEnd(0),
        color=COLOR_CRISIS,
        alpha=0.18,
        label="Crisis 2021-2023",
    )


def figura_serie_prevision(
    spot: pd.Series,
    pvpc: pd.Series,
    mensual: pd.DataFrame,
    nivel: float,
    cfg: dict[str, Any],
    destino: Path,
) -> Path:
    """Serie mensual histórica (y PVPC de referencia) más previsión central con bandas."""
    fig, eje = plt.subplots(figsize=(11, 4.6))
    _marcar_crisis(eje, cfg)
    eje.plot(spot.index, spot.values, color=COLOR_SERIE, lw=1.4, label="Spot mensual (observado)")
    eje.plot(pvpc.index, pvpc.values, color=COLOR_PVPC, lw=1.0, ls=":", label="PVPC (referencia)")
    eje.plot(
        mensual["fecha"],
        mensual["precio_central_eur_mwh"],
        color=COLOR_PREVISION,
        lw=1.4,
        label="Previsión central",
    )
    eje.fill_between(
        mensual["fecha"],
        mensual["precio_bajo_eur_mwh"],
        mensual["precio_alto_eur_mwh"],
        color=COLOR_PREVISION,
        alpha=0.2,
        label=f"Banda {int(cfg['largo_plazo']['intervalo'] * 100)} %",
    )
    eje.axhline(nivel, color="black", lw=0.8, ls="--", label=f"Nivel de largo plazo ({nivel:.0f})")
    eje.set_ylabel(ETIQUETA_EJE_PRECIO)
    eje.set_title("Precio spot mensual y previsión a 15 años")
    eje.legend(loc="upper left", fontsize=8, ncol=2)
    eje.grid(alpha=0.25)
    return _guardar(fig, destino)


def figura_error_horizonte(completo: pd.DataFrame, sin_crisis: pd.DataFrame, destino: Path) -> Path:
    """MAE por horizonte de cada modelo, con y sin los meses de la crisis en la evaluación."""
    fig, ejes = plt.subplots(1, 2, figsize=(11, 4.2), sharey=False)
    for eje, tabla, titulo in (
        (ejes[0], completo, "Evaluación completa"),
        (ejes[1], sin_crisis, "Sin los meses de 2021-2023"),
    ):
        for modelo in tabla.columns:
            eje.plot(
                tabla.index,
                tabla[modelo],
                color=COLORES_MODELO.get(modelo),
                lw=1.6,
                label=modelo,
            )
        eje.set_xlabel("Horizonte (meses)")
        eje.set_title(titulo)
        eje.grid(alpha=0.25)
    ejes[0].set_ylabel("MAE (EUR/MWh)")
    ejes[0].legend(fontsize=8)
    fig.suptitle("Error absoluto medio del backtesting por horizonte")
    return _guardar(fig, destino)


def figura_backtest_origen(
    spot: pd.Series, errores: pd.DataFrame, origen: pd.Timestamp, destino: Path
) -> Path:
    """Previsiones de cada modelo desde un origen concreto frente a lo observado."""
    previsto = errores[errores["origen"] == origen]
    fig, eje = plt.subplots(figsize=(11, 4.4))
    ventana = spot[(spot.index >= origen - pd.DateOffset(months=24))]
    eje.plot(ventana.index, ventana.values, color="black", lw=1.8, label="Observado")
    for modelo, grupo in previsto.groupby("modelo", sort=False):
        eje.plot(
            grupo["fecha"],
            grupo["prevision"],
            color=COLORES_MODELO.get(str(modelo)),
            lw=1.3,
            label=str(modelo),
        )
    eje.axvline(origen, color="black", ls="--", lw=0.8)
    eje.set_ylabel(ETIQUETA_EJE_PRECIO)
    eje.set_title(f"Previsión a 24 meses desde {origen:%Y-%m} (línea discontinua = origen)")
    eje.legend(fontsize=8, ncol=3)
    eje.grid(alpha=0.25)
    return _guardar(fig, destino)
