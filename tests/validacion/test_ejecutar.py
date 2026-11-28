"""Test de humo del flujo completo con datos sintéticos y SHAP."""

import json

import numpy as np
import pandas as pd
import pytest

from p3_planificacion_cpd.validacion import entrenar, evaluar
from p3_planificacion_cpd.validacion.ejecutar import ejecutar
from p3_planificacion_cpd.validacion.explicabilidad import explicar


@pytest.fixture
def rutas_tmp(tmp_path, df_sintetico):
    indicadores = tmp_path / "indicadores.parquet"
    df_sintetico.to_parquet(indicadores)
    return indicadores, tmp_path / "nota_m1.parquet", tmp_path / "m4.json", tmp_path / "img"


def test_public_api_exposes_entrenar_and_evaluar():
    assert callable(entrenar) and callable(evaluar)


def test_full_run_without_m1_writes_metrics_and_marks_contrast_pending(cfg, rutas_tmp):
    indicadores, nota, metricas, img = rutas_tmp

    resultado = ejecutar(
        cfg,
        ruta_indicadores=indicadores,
        ruta_nota_m1=nota,
        ruta_metricas=metricas,
        carpeta_figuras=img,
    )

    escrito = json.loads(metricas.read_text(encoding="utf-8"))
    assert escrito["contraste_m1"]["disponible"] is False
    assert escrito["n_positivos"] == resultado["n_positivos"]
    assert "dist_cpd_km" in escrito["variables_descartadas"]
    assert (img / "m4_shap.png").is_file()
    assert (img / "m4_cv_comparacion.png").is_file()
    assert not (img / "m4_m1_contraste.png").exists()
    assert "sin_gran_ciudad" in escrito["sensibilidad"]


def test_full_run_with_m1_adds_contrast_and_figure(cfg, rutas_tmp, df_sintetico):
    indicadores, nota, metricas, img = rutas_tmp
    pd.DataFrame(
        {
            "cod_ine": df_sintetico["cod_ine"],
            "nota_global": np.log(df_sintetico["poblacion_50km"]),
        }
    ).to_parquet(nota)

    resultado = ejecutar(
        cfg,
        ruta_indicadores=indicadores,
        ruta_nota_m1=nota,
        ruta_metricas=metricas,
        carpeta_figuras=img,
    )

    contraste = resultado["contraste_m1"]
    assert contraste["disponible"] is True
    assert contraste["nota_como_puntuacion"]["roc_auc"] > 0.9
    assert contraste["spearman_prob_oof_vs_nota"]["rho"] > 0.5
    assert (img / "m4_m1_contraste.png").is_file()


def test_metrics_json_has_no_nan_literals(cfg, rutas_tmp):
    indicadores, nota, metricas, img = rutas_tmp

    ejecutar(
        cfg,
        ruta_indicadores=indicadores,
        ruta_nota_m1=nota,
        ruta_metricas=metricas,
        carpeta_figuras=img,
    )

    assert "NaN" not in metricas.read_text(encoding="utf-8")


def test_shap_is_additive_and_ranks_the_informative_variable_first(df_sintetico, cfg):
    resultado = entrenar(df_sintetico, cfg, tipos=("espacial",))

    _, resumen = explicar(resultado.finales[resultado.mejor_arbol], resultado.x, cfg)

    assert resumen["error_aditividad_max"] < cfg["shap"]["tolerancia_aditividad"]
    assert resumen["importancia"][0]["variable"] in {"poblacion_50km", "dist_ixp_km"}
