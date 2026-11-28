"""Tests del entrenamiento: Pipeline sin fuga, reproducibilidad y selección del mejor modelo."""

import numpy as np
import pandas as pd
import pytest
from sklearn.base import clone
from sklearn.pipeline import Pipeline

from p3_planificacion_cpd.validacion.entrenar import entrenar, validar_modelo
from p3_planificacion_cpd.validacion.modelos import construir_pipeline, nombres_modelos


def test_every_model_is_a_pipeline_with_imputer_first_and_classifier_last(cfg):
    for nombre in nombres_modelos(cfg):
        pipeline = construir_pipeline(nombre, cfg, semilla=0)

        assert isinstance(pipeline, Pipeline)
        assert pipeline.steps[0][0] == "imputador"
        assert pipeline.steps[-1][0] == "clasificador"


def test_only_the_logistic_model_scales(cfg):
    nombres = {n: [p for p, _ in construir_pipeline(n, cfg, 0).steps] for n in nombres_modelos(cfg)}

    assert "escalador" in nombres["logistica"]
    assert "escalador" not in nombres["random_forest"]


def test_unknown_model_raises(cfg):
    with pytest.raises(ValueError, match="desconocido"):
        construir_pipeline("red_neuronal", cfg, 0)


def test_preprocessing_is_fitted_on_train_fold_only(df_sintetico, cfg):
    x = df_sintetico[["poblacion_50km", "temp_media_anual"]].astype(float)
    y = df_sintetico["hay_cpd"].astype(int).to_numpy()
    pipeline = construir_pipeline("logistica", cfg, 0)
    entrenamiento = np.arange(0, 300)

    ajustado = clone(pipeline).fit(x.iloc[entrenamiento], y[entrenamiento])

    mediana_entrenamiento = x.iloc[entrenamiento].median().to_numpy()
    mediana_todo = x.median().to_numpy()
    np.testing.assert_allclose(ajustado["imputador"].statistics_, mediana_entrenamiento)
    assert not np.allclose(mediana_entrenamiento, mediana_todo)


def test_oof_has_a_prediction_for_every_municipality_and_repetition(df_sintetico, cfg):
    resultado = entrenar(df_sintetico, cfg, tipos=("espacial",), reentrenar=False)

    cv = resultado.cv[("espacial", "random_forest")]

    assert cv.oof.shape == (cfg["validacion"]["n_repeticiones"], len(df_sintetico))
    assert not np.isnan(cv.oof).any()
    assert len(cv.folds) == cfg["validacion"]["n_repeticiones"] * cfg["validacion"]["n_splits"]


def test_same_seed_gives_identical_metrics(df_sintetico, cfg):
    a = entrenar(df_sintetico, cfg, tipos=("espacial",), reentrenar=False)
    b = entrenar(df_sintetico, cfg, tipos=("espacial",), reentrenar=False)

    for clave in a.cv:
        np.testing.assert_array_equal(a.cv[clave].oof, b.cv[clave].oof)
        assert a.cv[clave].agrupadas == b.cv[clave].agrupadas


def test_different_seed_changes_the_partitions(df_sintetico, cfg):
    a = entrenar(df_sintetico, cfg, tipos=("aleatoria",), reentrenar=False)
    cfg["semilla"] = cfg["semilla"] + 1
    b = entrenar(df_sintetico, cfg, tipos=("aleatoria",), reentrenar=False)

    assert not np.array_equal(
        a.cv[("aleatoria", "random_forest")].oof, b.cv[("aleatoria", "random_forest")].oof
    )


def test_informative_model_beats_the_baseline_on_synthetic_data(df_sintetico, cfg):
    resultado = entrenar(df_sintetico, cfg, tipos=("espacial",), reentrenar=False)

    pr_dummy = resultado.cv[("espacial", "dummy")].resumen()["agrupado"]["pr_auc"]["media"]
    pr_logistica = resultado.cv[("espacial", "logistica")].resumen()["agrupado"]["pr_auc"]["media"]

    assert pr_dummy == pytest.approx(df_sintetico["hay_cpd"].mean(), abs=0.01)
    assert pr_logistica > 3 * pr_dummy


def test_best_model_excludes_the_baseline_and_tree_choice_is_a_tree(df_sintetico, cfg):
    resultado = entrenar(df_sintetico, cfg, tipos=("espacial",))

    assert resultado.mejor_modelo != "dummy"
    assert resultado.mejor_arbol in cfg["seleccion"]["arboles"]
    assert {resultado.mejor_modelo, resultado.mejor_arbol} == set(resultado.finales)


def test_validar_modelo_handles_folds_without_positives(cfg):
    n = 120
    x = pd.DataFrame({"a": np.arange(n, dtype=float)})
    y = np.zeros(n, dtype=int)
    y[[0, 1, 2, 40, 41, 42]] = 1  # positivos en g0 y g1; g2 no tiene
    grupos = np.array(["g0"] * 40 + ["g1"] * 40 + ["g2"] * 40)
    cfg["validacion"]["n_repeticiones"] = 1
    pipeline = construir_pipeline("logistica", cfg, 0)

    cv = validar_modelo(pipeline, x, y, grupos, "espacial", "logistica", cfg)

    resumen = cv.resumen()
    assert resumen["n_folds"] == 3
    assert resumen["n_folds_con_positivos"] == 2
    assert resumen["por_fold"]["pr_auc"]["n"] == 2
