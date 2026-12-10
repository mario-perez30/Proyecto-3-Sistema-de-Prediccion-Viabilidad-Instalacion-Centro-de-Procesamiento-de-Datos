"""Tests de los Pipelines y de las particiones (los folds espaciales no comparten comunidad)."""

from __future__ import annotations

import numpy as np
import pytest
from sklearn.base import clone
from sklearn.pipeline import Pipeline

from cpd.validacion.modelos import construir_pipeline, dividir, nombres_modelos


@pytest.fixture
def y_grupos(tabla):
    return tabla["hay_cpd"].astype(int).to_numpy(), tabla["codigo_ccaa"].to_numpy()


def test_every_model_is_a_pipeline_with_imputer_first_and_classifier_last(parametros):
    for nombre in nombres_modelos():
        pipeline = construir_pipeline(nombre, parametros)

        assert isinstance(pipeline, Pipeline)
        assert pipeline.steps[0][0] == "imputador"
        assert pipeline.steps[-1][0] == "clasificador"


def test_only_the_logistic_model_scales(parametros):
    pasos = {n: [p for p, _ in construir_pipeline(n, parametros).steps] for n in nombres_modelos()}

    assert "escalador" in pasos["logistica"]
    assert "escalador" not in pasos["random_forest"]


def test_unknown_model_raises(parametros):
    with pytest.raises(ValueError, match="desconocido"):
        construir_pipeline("red_neuronal", parametros)


def test_seed_is_injected_from_the_parameters(parametros):
    pipeline = construir_pipeline("random_forest", parametros)

    assert pipeline["clasificador"].random_state == parametros.semilla


def test_preprocessing_is_fitted_on_train_fold_only(tabla, parametros):
    x = tabla[["poblacion_50km", "temp_media_anual"]].astype(float)
    y = tabla["hay_cpd"].astype(int).to_numpy()
    entrenamiento = np.arange(0, 300)

    ajustado = clone(construir_pipeline("logistica", parametros)).fit(
        x.iloc[entrenamiento], y[entrenamiento]
    )

    np.testing.assert_allclose(
        ajustado["imputador"].statistics_, x.iloc[entrenamiento].median().to_numpy()
    )
    assert not np.allclose(ajustado["imputador"].statistics_, x.median().to_numpy())


def test_spatial_folds_never_share_a_region_between_train_and_test(y_grupos):
    y, grupos = y_grupos

    for entrena, prueba in dividir("espacial", y, grupos, 3, semilla=1):
        assert not set(grupos[entrena]) & set(grupos[prueba])


def test_spatial_test_sets_cover_every_row_exactly_once(y_grupos):
    y, grupos = y_grupos

    pruebas = np.concatenate([p for _, p in dividir("espacial", y, grupos, 3, semilla=1)])

    assert sorted(pruebas) == list(range(len(y)))


def test_random_folds_do_share_regions_and_keep_positives_in_every_fold(y_grupos):
    y, grupos = y_grupos

    folds = list(dividir("aleatoria", y, grupos, 3, semilla=1))

    assert all(y[prueba].sum() > 0 for _, prueba in folds)
    assert any(set(grupos[e]) & set(grupos[p]) for e, p in folds)


def test_same_seed_gives_same_folds_and_different_seed_gives_different_ones(y_grupos):
    y, grupos = y_grupos

    a = [p.tolist() for _, p in dividir("aleatoria", y, grupos, 3, semilla=1)]
    b = [p.tolist() for _, p in dividir("aleatoria", y, grupos, 3, semilla=1)]
    c = [p.tolist() for _, p in dividir("aleatoria", y, grupos, 3, semilla=2)]

    assert a == b
    assert a != c


def test_raises_on_unknown_partition_type(y_grupos):
    y, grupos = y_grupos

    with pytest.raises(ValueError, match="desconocido"):
        list(dividir("temporal", y, grupos, 3, semilla=1))
