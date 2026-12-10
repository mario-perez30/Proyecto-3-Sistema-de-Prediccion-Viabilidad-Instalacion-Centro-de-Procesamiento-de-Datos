"""Orquestación de la validación con CPD reales: asigna, entrena, evalúa, explica y escribe."""

from __future__ import annotations

import json
import logging
import math
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from cpd import config, mercado
from cpd.validacion import figuras
from cpd.validacion.contraste import COLUMNA_PUNTUACION, hay_puntuacion
from cpd.validacion.entrenar import ResultadoEntrenamiento, entrenar
from cpd.validacion.evaluar import evaluar, probabilidad_oof
from cpd.validacion.explicabilidad import explicar
from cpd.validacion.objetivo import (
    anadir_objetivo,
    asignar_cpd,
    cargar_contornos,
    resumen_asignacion,
)
from cpd.validacion.parametros import SENSIBILIDAD, TIPO_ESPACIAL, Parametros
from cpd.validacion.variables import validar_tabla

log = logging.getLogger(__name__)

CARPETA = "validacion"
FICHERO_METRICAS = "metricas.json"
#: Las figuras del informe de análisis viven en ``docs/figuras`` (la 13 es esta validación).
CARPETA_FIGURAS = config.RAIZ / "docs" / "figuras"


def _a_json(valor: Any) -> Any:
    """Convierte tipos de NumPy a nativos y NaN/inf a ``None`` para escribir JSON válido."""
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
    tabla: pd.DataFrame,
    parametros: Parametros,
    carpeta: Path,
) -> list[Path]:
    """Genera las figuras ``13_validacion_*.png`` y completa ``metricas`` con la explicabilidad."""
    prefijo = figuras.PREFIJO_FIGURAS
    escritas = [
        figuras.figura_comparacion_cv(metricas, carpeta / f"{prefijo}cv.png"),
        figuras.figura_curvas_pr(resultado, metricas["prevalencia"], carpeta / f"{prefijo}pr.png"),
    ]
    explicacion, resumen = explicar(
        resultado.finales[resultado.mejor_arbol], resultado.x, parametros
    )
    metricas["explicabilidad"] = {"modelo": resultado.mejor_arbol, **resumen}
    escritas.append(figuras.figura_shap(explicacion, parametros, carpeta / f"{prefijo}shap.png"))
    if hay_puntuacion(tabla):
        probabilidad = probabilidad_oof(resultado, TIPO_ESPACIAL, resultado.mejor_modelo)
        escritas.append(
            figuras.figura_contraste(
                resultado.y,
                probabilidad,
                tabla[COLUMNA_PUNTUACION].to_numpy(dtype=float),
                carpeta / f"{prefijo}contraste.png",
            )
        )
    return escritas


def ejecutar(
    tabla: pd.DataFrame,
    existentes: pd.DataFrame,
    carpeta: Path | None = None,
    *,
    parametros: Parametros | None = None,
    contornos: Any = None,
    leer_contornos: bool = True,
    carpeta_figuras: Path | None = None,
) -> dict[str, Any]:
    """Valida la puntuación y las variables con los CPD reales y escribe métricas y figuras.

    Args:
        tabla: una fila por ``codigo_ine``, con las variables de ``cpd.viabilidad.variables``
            (o ya puntuadas con ``puntuar``: entonces se hace también el contraste con la
            puntuación) y las columnas territoriales (``codigo_ccaa``, ``lat``, ``lon``…).
        existentes: CPD de ``cpd.viabilidad.cpd_existentes()`` (``lat``, ``lon``…).
        carpeta: destino de ``metricas.json`` (por defecto ``models/validacion``).
        parametros: semilla, folds, repeticiones… (por defecto los del informe).
        contornos: ``GeoDataFrame`` con ``codigo_ine`` y ``geometry``; si es ``None`` y
            ``leer_contornos``, se leen los de GISCO de ``data/raw/gisco`` (si existen).
        carpeta_figuras: destino de las figuras (por defecto ``docs/figuras``).

    Returns:
        El diccionario de métricas escrito en el JSON.
    """
    parametros = parametros or Parametros()
    if contornos is None and leer_contornos:
        contornos = cargar_contornos()
    asignacion = asignar_cpd(existentes, tabla, contornos, parametros.radio_asignacion_km)
    tabla = validar_tabla(anadir_objetivo(tabla, asignacion))
    if not hay_puntuacion(tabla):
        log.warning("La tabla no trae la puntuación de viabilidad: el contraste queda pendiente")
    resultado = entrenar(tabla, parametros)
    sensibilidad = {
        nombre: entrenar(
            tabla,
            parametros,
            tipos=(TIPO_ESPACIAL,),
            excluir_extra=tuple(espec["excluir"]),
            reentrenar=False,
        )
        for nombre, espec in SENSIBILIDAD.items()
    }
    metricas = evaluar(resultado, tabla, parametros, sensibilidad)
    metricas["asignacion_cpd"] = resumen_asignacion(asignacion)
    # Parecido al mercado para el dashboard: probabilidad fuera de muestra del mejor modelo.
    probabilidades = mercado.tabla_probabilidades(
        tabla[mercado.CLAVE],
        probabilidad_oof(resultado, TIPO_ESPACIAL, resultado.mejor_modelo),
        resultado.y,
    )
    mercado.escribir(probabilidades, carpeta)
    carpeta_figuras = carpeta_figuras or CARPETA_FIGURAS
    escritas = _generar_figuras(resultado, metricas, tabla, parametros, carpeta_figuras)
    destino = escribir_metricas(
        metricas, (carpeta or config.MODELS_DIR / CARPETA) / FICHERO_METRICAS
    )
    log.info("Métricas en %s y %d figuras en %s", destino, len(escritas), carpeta_figuras)
    return metricas
