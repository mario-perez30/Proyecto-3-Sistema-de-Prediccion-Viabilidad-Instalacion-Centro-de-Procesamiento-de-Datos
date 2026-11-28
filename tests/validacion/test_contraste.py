"""Tests del contraste con la nota M1 (con datos sintéticos)."""

import numpy as np
import pandas as pd
import pytest

from p3_planificacion_cpd.validacion.contraste import cargar_nota_m1, contrastar_con_m1


@pytest.fixture
def df_pequeno() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "cod_ine": [f"{i:05d}" for i in range(10)],
            "hay_cpd": [True, True] + [False] * 8,
        }
    )


def _nota(df: pd.DataFrame, valores: list[float]) -> pd.DataFrame:
    return pd.DataFrame({"cod_ine": df["cod_ine"], "nota": valores})


def test_note_that_ranks_cpd_first_gets_perfect_scores(df_pequeno, cfg):
    nota = _nota(df_pequeno, [10, 9, 5, 4, 3, 2, 1, 1.5, 2.5, 3.5])
    probabilidad = np.linspace(1, 0, 10)

    resultado = contrastar_con_m1(df_pequeno, probabilidad, nota, cfg)

    assert resultado["disponible"] is True
    assert resultado["nota_como_puntuacion"]["roc_auc"] == pytest.approx(1.0)
    assert resultado["nota_como_puntuacion"]["pr_auc"] == pytest.approx(1.0)
    assert resultado["nota_media_con_cpd"] == pytest.approx(9.5)


def test_spearman_is_one_for_monotone_and_minus_one_for_reversed(df_pequeno, cfg):
    nota = _nota(df_pequeno, list(range(10)))

    directa = contrastar_con_m1(df_pequeno, np.arange(10) * 0.1, nota, cfg)
    inversa = contrastar_con_m1(df_pequeno, -np.arange(10) * 0.1, nota, cfg)

    assert directa["spearman_prob_oof_vs_nota"]["rho"] == pytest.approx(1.0)
    assert inversa["spearman_prob_oof_vs_nota"]["rho"] == pytest.approx(-1.0)


def test_top_k_overlap_counts_shared_municipalities(df_pequeno, cfg):
    cfg["validacion"]["top_k"] = 3
    nota = _nota(df_pequeno, [10, 9, 8, 1, 1, 1, 1, 1, 1, 1.5])
    probabilidad = np.array([0.9, 0.1, 0.8, 0.7, 0, 0, 0, 0, 0, 0])

    resultado = contrastar_con_m1(df_pequeno, probabilidad, nota, cfg)

    assert resultado["solape_top_k"] == {"k": 3.0, "en_comun": 2.0}


def test_final_model_probability_adds_its_own_spearman(df_pequeno, cfg):
    nota = _nota(df_pequeno, list(range(10)))

    resultado = contrastar_con_m1(
        df_pequeno, np.arange(10.0), nota, cfg, probabilidad_final=-np.arange(10.0)
    )

    assert resultado["spearman_prob_final_vs_nota"]["rho"] == pytest.approx(-1.0)


def test_raises_when_note_has_no_municipality_in_common(df_pequeno, cfg):
    nota = pd.DataFrame({"cod_ine": ["99999"], "nota": [5.0]})

    with pytest.raises(ValueError, match="ningún municipio"):
        contrastar_con_m1(df_pequeno, np.zeros(10), nota, cfg)


def test_cargar_nota_returns_none_when_parquet_is_missing(cfg, tmp_path):
    assert cargar_nota_m1(cfg, tmp_path / "no_existe.parquet") is None


def test_cargar_nota_reads_and_renames_the_note_column(cfg, tmp_path, df_pequeno):
    ruta = tmp_path / "nota.parquet"
    pd.DataFrame({"cod_ine": df_pequeno["cod_ine"], "nota_global": range(10), "x": 1}).to_parquet(
        ruta
    )

    nota = cargar_nota_m1(cfg, ruta)

    assert list(nota.columns) == ["cod_ine", "nota"]


def test_cargar_nota_raises_when_note_column_is_missing(cfg, tmp_path, df_pequeno):
    ruta = tmp_path / "nota.parquet"
    df_pequeno[["cod_ine"]].to_parquet(ruta)

    with pytest.raises(ValueError, match="nota_global"):
        cargar_nota_m1(cfg, ruta)
