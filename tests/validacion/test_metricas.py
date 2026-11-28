"""Tests de las métricas sobre casos sintéticos con resultado conocido."""

import math

import numpy as np
import pytest

from p3_planificacion_cpd.validacion.metricas import (
    calcular_metricas,
    k_proporcional,
    media_desviacion,
    recall_en_top_k,
)


def test_perfect_ranking_gives_unit_roc_pr_and_recall():
    y = [0, 0, 0, 0, 1, 1]
    puntuacion = [0.1, 0.2, 0.15, 0.3, 0.9, 0.8]

    metricas = calcular_metricas(y, puntuacion, k=2)

    assert metricas["roc_auc"] == pytest.approx(1.0)
    assert metricas["pr_auc"] == pytest.approx(1.0)
    assert metricas["recall_top_k"] == pytest.approx(1.0)
    assert metricas["prevalencia"] == pytest.approx(2 / 6)


def test_inverted_ranking_gives_zero_roc_and_zero_recall_at_k():
    y = [0, 0, 0, 0, 1, 1]
    puntuacion = [0.9, 0.8, 0.7, 0.6, 0.2, 0.1]

    metricas = calcular_metricas(y, puntuacion, k=2)

    assert metricas["roc_auc"] == pytest.approx(0.0)
    assert metricas["recall_top_k"] == pytest.approx(0.0)


def test_average_precision_matches_hand_computation():
    # Orden por puntuación: positivo, negativo, positivo -> AP = (1/1 + 2/3) / 2 = 5/6
    y = [1, 0, 1]
    puntuacion = [0.9, 0.8, 0.7]

    assert calcular_metricas(y, puntuacion, k=1)["pr_auc"] == pytest.approx(5 / 6)


def test_recall_at_top_k_counts_positives_inside_the_top():
    y = [1, 0, 1, 0, 1]
    puntuacion = [0.9, 0.8, 0.7, 0.6, 0.1]

    assert recall_en_top_k(y, puntuacion, k=3) == pytest.approx(2 / 3)


def test_recall_at_top_k_splits_ties_evenly():
    y = [1, 0, 0, 0]
    puntuacion = [0.5, 0.5, 0.5, 0.5]  # clasificador constante

    assert recall_en_top_k(y, puntuacion, k=2) == pytest.approx(0.5)


def test_constant_classifier_has_pr_auc_equal_to_prevalence():
    y = np.array([1] * 10 + [0] * 90)

    metricas = calcular_metricas(y, np.full(100, 0.1), k=10)

    assert metricas["pr_auc"] == pytest.approx(0.1)
    assert metricas["roc_auc"] == pytest.approx(0.5)


def test_metrics_are_nan_when_only_one_class_is_present():
    metricas = calcular_metricas([0, 0, 0], [0.1, 0.2, 0.3], k=1)

    assert math.isnan(metricas["roc_auc"])
    assert math.isnan(metricas["pr_auc"])
    assert math.isnan(metricas["recall_top_k"])


def test_k_proporcional_scales_with_fold_size_and_is_at_least_one():
    assert k_proporcional(100, 1000, 8000) == 12
    assert k_proporcional(100, 1, 8000) == 1


def test_media_desviacion_ignores_nan_and_reports_valid_count():
    resumen = media_desviacion([1.0, 3.0, float("nan")])

    assert resumen == {"media": 2.0, "desv": pytest.approx(math.sqrt(2)), "n": 2}
    assert media_desviacion([float("nan")])["n"] == 0
