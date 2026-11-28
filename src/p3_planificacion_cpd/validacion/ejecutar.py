"""Orquestación de M4: entrena, evalúa, explica y escribe métricas y figuras."""

import json
import logging
import math
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from p3_planificacion_cpd import rutas
from p3_planificacion_cpd.config import cargar_yaml
from p3_planificacion_cpd.validacion import figuras
from p3_planificacion_cpd.validacion.contraste import cargar_nota_m1
from p3_planificacion_cpd.validacion.datos import cargar_indicadores
from p3_planificacion_cpd.validacion.entrenar import ResultadoEntrenamiento, entrenar
from p3_planificacion_cpd.validacion.evaluar import evaluar, probabilidad_oof
from p3_planificacion_cpd.validacion.explicabilidad import explicar

NOMBRE_CONFIG = "validacion"
log = logging.getLogger(__name__)


def _a_json(valor: Any) -> Any:
    """Convierte tipos de NumPy a nativos y NaN/inf a None para escribir JSON válido."""
    if isinstance(valor, dict):
        return {str(k): _a_json(v) for k, v in valor.items()}
    if isinstance(valor, list | tuple):
        return [_a_json(v) for v in valor]
    if isinstance(valor, np.generic):
        valor = valor.item()
    if isinstance(valor, float) and not math.isfinite(valor):
        return None
    return valor


def escribir_metricas(metricas: dict[str, Any], destino: Path) -> Path:
    """Escribe las métricas en JSON (UTF-8, indentado) creando la carpeta si falta."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(
        json.dumps(_a_json(metricas), indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return destino


def _generar_figuras(
    resultado: ResultadoEntrenamiento,
    metricas: dict[str, Any],
    df: pd.DataFrame,
    nota_m1: pd.DataFrame | None,
    cfg: dict[str, Any],
    carpeta: Path,
) -> list[Path]:
    """Genera las figuras de M4 y devuelve sus rutas."""
    prefijo = cfg["salida"]["prefijo_figuras"]
    escritas = [
        figuras.figura_comparacion_cv(metricas, cfg, carpeta / f"{prefijo}cv_comparacion.png"),
        figuras.figura_curvas_pr(
            resultado, cfg, metricas["prevalencia"], carpeta / f"{prefijo}curvas_pr.png"
        ),
    ]
    explicacion, resumen = explicar(resultado.finales[resultado.mejor_arbol], resultado.x, cfg)
    metricas["explicabilidad"] = {"modelo": resultado.mejor_arbol, **resumen}
    escritas.append(figuras.figura_shap(explicacion, cfg, carpeta / f"{prefijo}shap.png"))
    if nota_m1 is not None:
        clave = cfg["datos"]["clave"]
        unido = df[[clave]].merge(nota_m1, on=clave, how="left")
        probabilidad = probabilidad_oof(resultado, "espacial", resultado.mejor_modelo)
        escritas.append(
            figuras.figura_contraste_m1(
                resultado.y,
                probabilidad,
                unido["nota"].to_numpy(),
                carpeta / f"{prefijo}m1_contraste.png",
            )
        )
    return escritas


def ejecutar(
    cfg: dict[str, Any] | None = None,
    *,
    ruta_indicadores: Path | None = None,
    ruta_nota_m1: Path | None = None,
    ruta_metricas: Path | None = None,
    carpeta_figuras: Path | None = None,
) -> dict[str, Any]:
    """Ejecuta M4 de principio a fin y devuelve el diccionario de métricas escrito en JSON.

    Las rutas por defecto salen de `config/validacion.yaml` y `rutas`; los argumentos
    permiten redirigirlas (tests).
    """
    cfg = cfg or cargar_yaml(NOMBRE_CONFIG)
    df = cargar_indicadores(cfg, ruta_indicadores)
    nota_m1 = cargar_nota_m1(cfg, ruta_nota_m1)
    if nota_m1 is None:
        log.warning("No hay nota M1: el contraste queda pendiente")
    resultado = entrenar(df, cfg)
    sensibilidad = {
        nombre: entrenar(
            df, cfg, tipos=("espacial",), excluir_extra=tuple(espec["excluir"]), reentrenar=False
        )
        for nombre, espec in cfg["sensibilidad"].items()
    }
    metricas = evaluar(resultado, df, cfg, nota_m1, sensibilidad)
    carpeta = carpeta_figuras or rutas.RAIZ / cfg["salida"]["figuras"]
    escritas = _generar_figuras(resultado, metricas, df, nota_m1, cfg, carpeta)
    destino = ruta_metricas or rutas.RAIZ / cfg["salida"]["metricas"]
    escribir_metricas(metricas, destino)
    log.info("Métricas en %s y %d figuras en %s", destino, len(escritas), carpeta)
    return metricas


def main() -> None:
    """Punto de entrada de línea de comandos."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    metricas = ejecutar()
    log.info("Mejor modelo: %s", metricas["mejor_modelo"])
