"""Tests de la ejecución de M1: métricas serializables y escritura de las salidas."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from p3_planificacion_cpd import rutas
from p3_planificacion_cpd.config import cargar_yaml
from p3_planificacion_cpd.scoring import calcular_nota, cargar_parametros, ejecutar

PARAMS = cargar_parametros()
N = 120


def _silver() -> pd.DataFrame:
    generador = np.random.default_rng(0)
    datos: dict[str, object] = {
        "cod_ine": [f"{i:05d}" for i in range(N)],
        "nombre": [f"M{i}" for i in range(N)],
        "provincia": ["P"] * N,
        "cod_ccaa_ine": ["01"] * 60 + ["13"] * 60,
        "hay_cpd": [i % 10 == 0 for i in range(N)],
        "n_cpd_existentes": [int(i % 10 == 0) for i in range(N)],
    }
    for spec in PARAMS.indicadores:
        escala = 0.25 if spec.columna == "sismicidad_ab_g" else 100
        datos[spec.columna] = generador.uniform(0, escala, N)
    return pd.DataFrame(datos)


def test_las_metricas_son_serializables_a_json_y_traen_los_bloques_del_gate_2():
    silver = _silver()
    cfg = cargar_yaml("scoring")
    cfg["diagnostico"]["municipios_caso"] = {"00001": "Uno"}

    metricas = ejecutar.construir_metricas(calcular_nota(silver), silver, cfg)

    texto = json.dumps(metricas, ensure_ascii=False)
    assert json.loads(texto)["municipios"] == N
    assert {"extremos", "por_ccaa", "cpd_existentes", "casos", "correlacion_spearman"} <= set(
        metricas
    )
    assert len(metricas["extremos"]["top"]) == cfg["diagnostico"]["top"]


def test_main_escribe_gold_y_metricas(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    silver_dir, gold_dir = tmp_path / "silver", tmp_path / "gold"
    silver_dir.mkdir()
    _silver().to_parquet(silver_dir / "indicadores.parquet", index=False)
    monkeypatch.setattr(rutas, "SILVER", silver_dir)
    monkeypatch.setattr(rutas, "GOLD", gold_dir)
    monkeypatch.setattr(rutas, "RAIZ", tmp_path)
    original = ejecutar.cargar_yaml

    def con_casos_sinteticos(nombre: str):
        cfg = original(nombre)
        if nombre == "scoring":
            cfg["diagnostico"]["municipios_caso"] = {"00001": "Uno"}
        return cfg

    monkeypatch.setattr(ejecutar, "cargar_yaml", con_casos_sinteticos)

    ejecutar.main()

    nota = pd.read_parquet(gold_dir / "nota_municipios.parquet")
    assert len(nota) == N
    assert {"nota_global", "ranking", "nota_terreno"} <= set(nota.columns)
    assert (gold_dir / "nota_dimensiones.parquet").exists()
    assert (tmp_path / "reports" / "metricas" / "m1_nota_territorial.json").exists()
