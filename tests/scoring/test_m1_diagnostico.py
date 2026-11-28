"""Tests del diagnóstico del Gate 2 con una tabla sintética de 20 municipios."""

from __future__ import annotations

import numpy as np
import pandas as pd

from p3_planificacion_cpd.enums import Dimension
from p3_planificacion_cpd.scoring import diagnostico


def _nota(n: int = 20) -> pd.DataFrame:
    generador = np.random.default_rng(0)
    datos: dict[str, object] = {
        "cod_ine": [f"{i:05d}" for i in range(n)],
        "nombre": [f"M{i}" for i in range(n)],
        "provincia": ["P"] * n,
    }
    for dim in Dimension:
        datos[f"nota_{dim.value}"] = generador.uniform(1, 10, n).round(1)
    nota = pd.DataFrame(datos)
    nota["nota_global"] = nota[diagnostico.COLUMNAS_DIMENSION].mean(axis=1).round(1)
    nota["ranking"] = nota["nota_global"].rank(method="min", ascending=False).astype(int)
    return nota


def _indicadores(n: int = 20) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "cod_ine": [f"{i:05d}" for i in range(n)],
            "cod_ccaa_ine": ["01"] * (n // 2) + ["02"] * (n - n // 2),
            "hay_cpd": [i in (0, 1, 19) for i in range(n)],
            "n_cpd_existentes": [2 if i in (0, 1, 19) else 0 for i in range(n)],
        }
    )


def test_extremos_devuelve_los_mejores_y_peores_por_ranking():
    nota = _nota()

    res = diagnostico.extremos(nota, 3, 2)

    assert [f["ranking"] for f in res["top"]] == sorted(f["ranking"] for f in res["top"])
    assert len(res["top"]) == 3
    assert len(res["bottom"]) == 2
    assert res["top"][0]["nota_global"] >= res["bottom"][-1]["nota_global"]


def test_nota_media_por_ccaa_agrupa_y_ordena():
    res = diagnostico.nota_media_por_ccaa(_nota(), _indicadores(), {"01": "Uno", "02": "Dos"})

    assert {fila["ccaa"] for fila in res} == {"Uno", "Dos"}
    assert res[0]["nota_media"] >= res[1]["nota_media"]
    assert sum(fila["municipios"] for fila in res) == 20


def test_posicion_cpd_cuenta_los_del_top():
    nota = _nota()
    nota["ranking"] = range(1, 21)

    res = diagnostico.posicion_cpd_existentes(nota, _indicadores(), [0.10, 0.25])

    assert res["municipios_con_cpd"] == 3
    assert res["dentro_del_top"] == {"top_10_pct": 2, "top_25_pct": 2}
    assert res["percentil_mediano"] == 95.0


def test_casos_concretos_etiqueta_cada_municipio():
    res = diagnostico.casos_concretos(_nota(), {"00003": "Tres"})

    assert res[0]["caso"] == "Tres"
    assert res[0]["cod_ine"] == "00003"


def test_correlacion_es_simetrica_con_diagonal_uno():
    corr = diagnostico.correlacion_dimensiones(_nota())

    assert corr["energia"]["energia"] == 1.0
    assert corr["energia"]["agua"] == corr["agua"]["energia"]
    pares = diagnostico.pares_mas_correlacionados(corr, 3)
    assert len(pares) == 3
    assert abs(pares[0]["spearman"]) >= abs(pares[-1]["spearman"])
