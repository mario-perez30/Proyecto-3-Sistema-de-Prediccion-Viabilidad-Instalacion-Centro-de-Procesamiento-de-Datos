"""Ejecución de M3: backtesting, elección del modelo, previsión a 15 años y salidas."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from p3_planificacion_cpd import rutas
from p3_planificacion_cpd.config import cargar_yaml
from p3_planificacion_cpd.forecast import backtesting, figuras, largo_plazo
from p3_planificacion_cpd.forecast.datos import cargar_precios_mensuales
from p3_planificacion_cpd.forecast.modelos import MODELOS, aic_sarima_candidatas, ajustar_reversion

LOG = logging.getLogger(__name__)
NOMBRE_CONFIG = "forecast"
DIR_METRICAS = rutas.RAIZ / "reports" / "metricas"
DIR_FIGURAS = rutas.RAIZ / "documentacion" / "img"


def elegir_modelo(resumen: dict[str, dict[str, Any]], cfg: dict[str, Any]) -> dict[str, Any]:
    """Elige el candidato de menor MAE y comprueba el criterio frente a la referencia.

    `resumen` es ``{modelo: {banda: métricas}}`` de la evaluación fijada en la configuración.
    El criterio del workflow es MAPE del elegido < MAPE del modelo de referencia (naïve).
    """
    sel = cfg["seleccion"]
    banda = sel["banda_criterio"]
    mae_candidatos = {m: resumen[m][banda]["mae"] for m in sel["candidatos"]}
    elegido = min(mae_candidatos, key=lambda m: mae_candidatos[m])
    mape_elegido = resumen[elegido][banda]["mape"]
    mape_ref = resumen[sel["referencia_criterio"]][banda]["mape"]
    return {
        "elegido": elegido,
        "criterio": f"menor MAE en {banda} ({sel['evaluacion_criterio']})",
        "mae_candidatos": mae_candidatos,
        "mape_elegido": mape_elegido,
        "mape_referencia": mape_ref,
        "referencia": sel["referencia_criterio"],
        "cumple_criterio": bool(mape_elegido < mape_ref),
    }


def _tabla_json(resumen: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Convierte el resumen a tipos nativos de JSON."""
    return json.loads(json.dumps(resumen))


def _referencia_pvpc(spot: pd.Series, pvpc: pd.Series) -> dict[str, Any]:
    """Media anual de spot y PVPC en los años completos de ambos (solo descriptivo)."""
    comunes = largo_plazo.anios_completos(pvpc)
    return {
        str(anio): {
            "spot": float(spot[spot.index.year == anio].mean()),
            "pvpc": float(pvpc[pvpc.index.year == anio].mean()),
        }
        for anio in comunes
    }


def _escribir_json(contenido: dict[str, Any], destino: Path) -> None:
    """Escribe `contenido` en JSON UTF-8 legible, creando la carpeta si falta."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(contenido, ensure_ascii=False, indent=2), encoding="utf-8")


def ejecutar(cfg: dict[str, Any]) -> dict[str, Any]:
    """Pipeline completo de M3; escribe gold, métricas y figuras y devuelve las métricas."""
    np.random.seed(cfg["semilla"])
    spot, pvpc = cargar_precios_mensuales(cfg)
    LOG.info("Serie mensual: %d meses (%s a %s)", len(spot), spot.index[0], spot.index[-1])

    primer_origen = pd.Timestamp(cfg["backtesting"]["origen_inicial"])
    aic = aic_sarima_candidatas(spot[spot.index < primer_origen], cfg)
    errores = backtesting.ejecutar_backtest(spot, MODELOS, cfg)
    errores_sc = backtesting.excluir_crisis(errores, cfg)
    resumen = {
        "completo": backtesting.resumir_por_banda(errores, cfg),
        "sin_crisis": backtesting.resumir_por_banda(errores_sc, cfg),
    }
    seleccion = elegir_modelo(resumen[cfg["seleccion"]["evaluacion_criterio"]], cfg)
    elegido = seleccion["elegido"]
    LOG.info("Modelo elegido: %s (cumple criterio: %s)", elegido, seleccion["cumple_criterio"])

    lp = cfg["largo_plazo"]
    indice = largo_plazo.indice_estacional(spot, largo_plazo._anios_crisis(cfg))
    nivel = largo_plazo.nivel_largo_plazo(spot, indice, lp["periodos_nivel"])
    prevision_modelo = MODELOS[elegido](spot, lp["meses_convergencia"] + 1, cfg)
    central = largo_plazo.anclar_prevision(prevision_modelo, spot.index[-1], nivel, indice, cfg)
    errores_anuales = backtesting.errores_log_anuales(
        errores if lp["sigma_backtest"] == "completo" else errores_sc, elegido
    )
    sigma_hist = largo_plazo.dispersion_anual_historica(spot)
    sigma = largo_plazo.sigma_por_anio(errores_anuales, sigma_hist, cfg)
    anual, mensual = largo_plazo.construir_prevision(central, sigma, cfg)

    rutas.GOLD.mkdir(parents=True, exist_ok=True)
    anual.to_parquet(rutas.GOLD / cfg["salidas"]["gold_anual"], index=False)
    mensual_gold = mensual[mensual["fecha"].dt.year >= lp["primer_anio"]]
    mensual_gold.to_parquet(rutas.GOLD / cfg["salidas"]["gold_mensual"], index=False)

    metricas = {
        "modelo": "M3 previsión del precio spot (mensual, anclada a largo plazo)",
        "semilla": cfg["semilla"],
        "datos": {
            "meses": len(spot),
            "inicio": f"{spot.index[0]:%Y-%m}",
            "fin": f"{spot.index[-1]:%Y-%m}",
            "pvpc_referencia_anual": _referencia_pvpc(spot, pvpc),
        },
        "sarima": {
            "orden": cfg["modelos"]["sarima"]["orden"],
            "orden_estacional": cfg["modelos"]["sarima"]["orden_estacional"],
            "aic_candidatas_primera_ventana": aic,
        },
        "reversion_ajuste_completo": ajustar_reversion(
            spot, cfg["modelos"]["reversion"]["phi_max"]
        ),
        "backtesting": {
            "origenes": len(backtesting.generar_origenes(spot.index, cfg)),
            "primer_origen": f"{primer_origen:%Y-%m}",
            "ultimo_origen": f"{backtesting.generar_origenes(spot.index, cfg)[-1]:%Y-%m}",
            "observaciones_por_modelo": int(len(errores) // len(MODELOS)),
            "resumen": _tabla_json(resumen),
            "mae_por_horizonte": {
                nombre: json.loads(backtesting.mae_por_horizonte(tabla).round(3).to_json())
                for nombre, tabla in (("completo", errores), ("sin_crisis", errores_sc))
            },
        },
        "seleccion": seleccion,
        "largo_plazo": {
            "nivel_eur_mwh": nivel,
            "indice_estacional": {int(m): float(v) for m, v in indice.items()},
            "sigma_historica_anual": sigma_hist,
            "sigma_por_anio": [float(s) for s in sigma],
            "errores_log_backtest_anual": {
                str(k): {
                    "n": int(len(v)),
                    "rmse_log": float(np.sqrt(np.mean(v**2))),
                    "sesgo_log": float(v.mean()),
                }
                for k, v in errores_anuales.items()
            },
            "prevision_anual": json.loads(anual.round(3).to_json(orient="records")),
        },
    }
    _escribir_json(metricas, DIR_METRICAS / cfg["salidas"]["metricas"])

    fig = cfg["salidas"]["figuras"]
    figuras.figura_serie_prevision(
        spot,
        pvpc,
        mensual,
        nivel,
        cfg,
        DIR_FIGURAS / fig["serie"],
    )
    figuras.figura_error_horizonte(
        backtesting.mae_por_horizonte(errores),
        backtesting.mae_por_horizonte(errores_sc),
        DIR_FIGURAS / fig["error_horizonte"],
    )
    figuras.figura_backtest_origen(
        spot,
        errores,
        pd.Timestamp(cfg["backtesting"]["origen_figura"]),
        DIR_FIGURAS / fig["backtest_origen"],
    )
    return metricas


def main() -> None:
    """Calcula la previsión de M3 con `config/forecast.yaml` y escribe todas sus salidas."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    metricas = ejecutar(cargar_yaml(NOMBRE_CONFIG))
    sel = metricas["seleccion"]
    LOG.info(
        "M3 listo: elegido=%s, MAPE %.1f %% frente a %.1f %% del %s",
        sel["elegido"],
        sel["mape_elegido"],
        sel["mape_referencia"],
        sel["referencia"],
    )
