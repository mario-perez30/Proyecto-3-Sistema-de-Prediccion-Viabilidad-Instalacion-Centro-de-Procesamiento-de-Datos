"""Tests del entrenamiento: reproducibilidad, selección del mejor modelo y folds sin positivos."""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from cpd.validacion.entrenar import entrenar, validar_modelo
from cpd.validacion.modelos import construir_pipeline
from cpd.validacion.parametros import MODELOS_ARBOLES


def test_oof_has_a_prediction_for_every_municipality_and_repetition(tabla, parametros):
    resultado = entrenar(tabla, parametros, tipos=("espacial",), reentrenar=False)

    cv = resultado.cv[("espacial", "random_forest")]

    assert cv.oof.shape == (parametros.n_repeticiones, len(tabla))
    assert not np.isnan(cv.oof).any()
    assert len(cv.folds) == parametros.n_repeticiones * parametros.n_splits


def test_same_seed_gives_identical_metrics(tabla, parametros):
    a = entrenar(tabla, parametros, tipos=("espacial",), reentrenar=False)
    b = entrenar(tabla, parametros, tipos=("espacial",), reentrenar=False)

    for clave in a.cv:
        np.testing.assert_array_equal(a.cv[clave].oof, b.cv[clave].oof)
        assert a.cv[clave].agrupadas == b.cv[clave].agrupadas


def test_different_seed_changes_the_partitions(tabla, parametros):
    a = entrenar(tabla, parametros, tipos=("aleatoria",), reentrenar=False)
    b = entrenar(tabla, replace(parametros, semilla=43), tipos=("aleatoria",), reentrenar=False)

    assert not np.array_equal(
        a.cv[("aleatoria", "random_forest")].oof, b.cv[("aleatoria", "random_forest")].oof
    )


def test_informative_model_beats_the_baseline_on_synthetic_data(tabla, parametros):
    resultado = entrenar(tabla, parametros, tipos=("espacial",), reentrenar=False)

    pr_dummy = resultado.cv[("espacial", "dummy")].resumen()["agrupado"]["pr_auc"]["media"]
    pr_logistica = resultado.cv[("espacial", "logistica")].resumen()["agrupado"]["pr_auc"]["media"]

    assert pr_dummy == pytest.approx(tabla["hay_cpd"].mean(), abs=0.01)
    assert pr_logistica > 3 * pr_dummy


def test_best_model_excludes_the_baseline_and_tree_choice_is_a_tree(tabla, parametros):
    resultado = entrenar(tabla, parametros, tipos=("espacial",))

    assert resultado.mejor_modelo != "dummy"
    assert resultado.mejor_arbol in MODELOS_ARBOLES
    assert {resultado.mejor_modelo, resultado.mejor_arbol} == set(resultado.finales)


def test_raises_when_there_are_too_few_positives(tabla, parametros):
    pocos = tabla.assign(hay_cpd=False)
    pocos.loc[:2, "hay_cpd"] = True

    with pytest.raises(ValueError, match="Solo 3 municipios"):
        entrenar(pocos, parametros)


def test_validar_modelo_handles_folds_without_positives(parametros):
    n = 120
    x = pd.DataFrame({"a": np.arange(n, dtype=float)})
    y = np.zeros(n, dtype=int)
    y[[0, 1, 2, 40, 41, 42]] = 1  # positivos en g0 y g1; g2 no tiene
    grupos = np.array(["g0"] * 40 + ["g1"] * 40 + ["g2"] * 40)
    parametros = replace(parametros, n_repeticiones=1)

    cv = validar_modelo(
        construir_pipeline("logistica", parametros),
        x,
        y,
        grupos,
        "espacial",
        "logistica",
        parametros,
    )

    resumen = cv.resumen()
    assert resumen["n_folds"] == 3
    assert resumen["n_folds_con_positivos"] == 2
    assert resumen["por_fold"]["pr_auc"]["n"] == 2
