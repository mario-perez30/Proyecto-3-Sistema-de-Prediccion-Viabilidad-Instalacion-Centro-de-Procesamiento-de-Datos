"""Ejecución de M1: lee silver, calcula la nota, escribe gold y las métricas del Gate 2."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import pandas as pd

from p3_planificacion_cpd import rutas
from p3_planificacion_cpd.config import cargar_yaml
from p3_planificacion_cpd.scoring import diagnostico
from p3_planificacion_cpd.scoring.calculo import aplicar_pesos, preparar_notas
from p3_planificacion_cpd.scoring.parametros import NOMBRE_CONFIG, cargar_parametros

LOG = logging.getLogger(__name__)
PARES_CORRELACIONADOS = 5


def construir_metricas(
    nota: pd.DataFrame, indicadores: pd.DataFrame, cfg: dict[str, Any]
) -> dict[str, Any]:
    """Reúne todas las cifras de verificación del Gate 2 en un diccionario serializable."""
    diag = cfg["diagnostico"]
    nombres_ccaa = {str(k): v for k, v in cargar_yaml("almacen")["ccaa_nombres"].items()}
    correlaciones = diagnostico.correlacion_dimensiones(nota)
    return {
        "modelo": "M1 nota territorial (percentiles + tramos NCSE-02)",
        "municipios": len(nota),
        "distribucion": diagnostico.distribucion(nota),
        "extremos": diagnostico.extremos(nota, diag["top"], diag["bottom"]),
        "por_ccaa": diagnostico.nota_media_por_ccaa(nota, indicadores, nombres_ccaa),
        "cpd_existentes": diagnostico.posicion_cpd_existentes(
            nota, indicadores, diag["percentiles_cpd"]
        ),
        "casos": diagnostico.casos_concretos(
            nota, {str(k): v for k, v in diag["municipios_caso"].items()}
        ),
        "correlacion_spearman": correlaciones,
        "pares_mas_correlacionados": diagnostico.pares_mas_correlacionados(
            correlaciones, PARES_CORRELACIONADOS
        ),
        "municipios_con_indicador_neutro": int((nota["n_indicadores_neutros"] > 0).sum()),
    }


def _escribir_json(contenido: dict[str, Any], destino: Path) -> None:
    """Escribe `contenido` en JSON UTF-8 legible, creando la carpeta si falta."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(contenido, ensure_ascii=False, indent=2), encoding="utf-8")


def main() -> None:
    """Calcula `data/gold/nota_municipios.parquet` y `reports/metricas/m1_nota_territorial.json`."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    cfg = cargar_yaml(NOMBRE_CONFIG)
    params = cargar_parametros(cfg)
    indicadores = pd.read_parquet(rutas.SILVER / cfg["entrada"])
    notas = preparar_notas(indicadores, params)
    nota = aplicar_pesos(notas, indicadores, params=params)

    rutas.GOLD.mkdir(parents=True, exist_ok=True)
    destino = rutas.GOLD / cfg["salida"]["nota"]
    nota.to_parquet(destino, index=False)
    LOG.info("Escrita %s: %d filas, %d columnas", destino, len(nota), nota.shape[1])
    destino_dim = rutas.GOLD / cfg["salida"]["dimensiones"]
    notas.dimensiones.reset_index().to_parquet(destino_dim, index=False)
    LOG.info("Escrita %s (notas de dimensión sin redondear)", destino_dim)

    metricas = construir_metricas(nota, indicadores, cfg)
    destino_metricas = rutas.RAIZ / cfg["salida"]["metricas"]
    _escribir_json(metricas, destino_metricas)
    LOG.info("Métricas: %s", destino_metricas)
