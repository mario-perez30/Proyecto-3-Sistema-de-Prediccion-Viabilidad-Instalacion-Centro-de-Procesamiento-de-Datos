"""Tests del contraste de la puntuación de viabilidad (0-100) con los CPD reales."""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from cpd.validacion.contraste import contrastar_con_puntuacion, hay_puntuacion


@pytest.fixture
def pequena() -> pd.DataFrame:
    """Diez municipios; los dos primeros tienen CPD."""
    return pd.DataFrame(
        {
            "codigo_ine": [f"{i:05d}" for i in range(10)],
            "hay_cpd": [True, True] + [False] * 8,
            "puntuacion": [95, 90, 50, 40, 30, 20, 10, 15, 25, 35],
        }
    )


def test_score_that_ranks_cpd_first_gets_perfect_scores(pequena, parametros):
    resultado = contrastar_con_puntuacion(pequena, np.linspace(1, 0, 10), parametros)

    assert resultado["disponible"] is True
    assert resultado["puntuacion_como_clasificador"]["roc_auc"] == pytest.approx(1.0)
    assert resultado["puntuacion_como_clasificador"]["pr_auc"] == pytest.approx(1.0)
    assert resultado["puntuacion_media_con_cpd"] == pytest.approx(92.5)


def test_random_recall_baseline_is_k_over_n(pequena, parametros):
    parametros = replace(parametros, top_k=3)

    resultado = contrastar_con_puntuacion(pequena, np.zeros(10), parametros)

    assert resultado["puntuacion_como_clasificador"]["recall_top_k_azar"] == pytest.approx(0.3)


def test_spearman_is_one_for_monotone_and_minus_one_for_reversed(pequena, parametros):
    pequena["puntuacion"] = np.arange(10.0)

    directa = contrastar_con_puntuacion(pequena, np.arange(10) * 0.1, parametros)
    inversa = contrastar_con_puntuacion(pequena, -np.arange(10) * 0.1, parametros)

    assert directa["spearman_prob_oof_vs_puntuacion"]["rho"] == pytest.approx(1.0)
    assert inversa["spearman_prob_oof_vs_puntuacion"]["rho"] == pytest.approx(-1.0)


def test_top_k_overlap_counts_shared_municipalities(pequena, parametros):
    parametros = replace(parametros, top_k=3)
    pequena["puntuacion"] = [10, 9, 8, 1, 1, 1, 1, 1, 1, 1.5]
    probabilidad = np.array([0.9, 0.1, 0.8, 0.7, 0, 0, 0, 0, 0, 0])

    resultado = contrastar_con_puntuacion(pequena, probabilidad, parametros)

    assert resultado["solape_top_k"] == {"k": 3.0, "en_comun": 2.0}


def test_final_model_probability_adds_its_own_spearman(pequena, parametros):
    pequena["puntuacion"] = np.arange(10.0)

    resultado = contrastar_con_puntuacion(
        pequena, np.arange(10.0), parametros, probabilidad_final=-np.arange(10.0)
    )

    assert resultado["spearman_prob_final_vs_puntuacion"]["rho"] == pytest.approx(-1.0)


def test_each_dimension_note_is_scored_on_its_own(pequena, parametros):
    pequena["nota_clima"] = pequena["puntuacion"]  # separa perfectamente
    pequena["nota_agua"] = 100 - pequena["puntuacion"]  # al revés

    resultado = contrastar_con_puntuacion(pequena, np.zeros(10), parametros)

    assert resultado["por_dimension"]["clima"]["roc_auc"] == pytest.approx(1.0)
    assert resultado["por_dimension"]["agua"]["roc_auc"] == pytest.approx(0.0)


def test_municipalities_without_score_are_left_out_and_counted(pequena, parametros):
    pequena.loc[5:, "puntuacion"] = np.nan

    resultado = contrastar_con_puntuacion(pequena, np.zeros(10), parametros)

    assert resultado["n_municipios"] == 5
    assert resultado["n_sin_puntuacion"] == 5


def test_candidates_only_block_appears_when_the_table_has_exclusions(pequena, parametros):
    pequena["excluido"] = [False, True] + [False] * 3 + [True] * 5

    resultado = contrastar_con_puntuacion(pequena, np.zeros(10), parametros)

    candidatos = resultado["solo_candidatos"]
    assert candidatos["n_municipios"] == 4
    assert candidatos["n_con_cpd"] == 1
    assert candidatos["n_con_cpd_excluidos"] == 1


def test_reports_unavailable_when_the_table_has_no_score(pequena, parametros):
    sin_nota = pequena.drop(columns="puntuacion")

    resultado = contrastar_con_puntuacion(sin_nota, np.zeros(10), parametros)

    assert resultado["disponible"] is False
    assert not hay_puntuacion(sin_nota)
