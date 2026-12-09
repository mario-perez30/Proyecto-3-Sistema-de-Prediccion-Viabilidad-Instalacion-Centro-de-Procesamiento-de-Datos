"""Test de humo del flujo completo con datos sintéticos y SHAP."""

from __future__ import annotations

import json

import numpy as np
import pytest

import cpd.validacion as validacion
from cpd import mercado
from cpd.validacion.entrenar import entrenar
from cpd.validacion.explicabilidad import explicar


@pytest.fixture
def carpetas(tmp_path):
    return tmp_path / "validacion", tmp_path / "figuras"


def _ejecutar(tabla, existentes, parametros, carpetas):
    carpeta, figuras = carpetas
    return validacion.ejecutar(
        tabla,
        existentes,
        carpeta,
        parametros=parametros,
        leer_contornos=False,
        carpeta_figuras=figuras,
    )


def test_public_api_exposes_the_documented_entry_points():
    for nombre in ("ejecutar", "entrenar", "evaluar", "asignar_cpd", "contrastar_con_puntuacion"):
        assert callable(getattr(validacion, nombre))


def test_full_run_without_score_writes_metrics_and_marks_contrast_pending(
    tabla_base, existentes, parametros, carpetas
):
    resultado = _ejecutar(tabla_base, existentes, parametros, carpetas)

    escrito = json.loads((carpetas[0] / "metricas.json").read_text(encoding="utf-8"))
    assert escrito["contraste_puntuacion"]["disponible"] is False
    assert escrito["n_positivos"] == resultado["n_positivos"] == existentes.shape[0]
    assert "dist_cpd_km" in escrito["variables_descartadas"]
    assert "n_cpd_existentes" in escrito["variables_descartadas"]
    assert escrito["asignacion_cpd"]["por_centroide"] == len(existentes)
    assert "sin_gran_ciudad" in escrito["sensibilidad"]
    assert (carpetas[1] / "13_validacion_shap.png").is_file()
    assert (carpetas[1] / "13_validacion_cv.png").is_file()
    assert not (carpetas[1] / "13_validacion_contraste.png").exists()


def test_full_run_with_score_adds_contrast_and_figure(tabla_base, existentes, parametros, carpetas):
    con_puntuacion = tabla_base.assign(
        puntuacion=np.log(tabla_base["poblacion_50km"]) * 10,
        nota_talento=np.log(tabla_base["poblacion_50km"]) * 10,
    )

    resultado = _ejecutar(con_puntuacion, existentes, parametros, carpetas)

    contraste = resultado["contraste_puntuacion"]
    assert contraste["disponible"] is True
    assert contraste["puntuacion_como_clasificador"]["roc_auc"] > 0.9
    assert contraste["spearman_prob_oof_vs_puntuacion"]["rho"] > 0.5
    assert "talento" in contraste["por_dimension"]
    assert (carpetas[1] / "13_validacion_contraste.png").is_file()
    assert resultado["explicabilidad"]["error_aditividad_max"] < 1e-3


def test_full_run_writes_the_out_of_fold_market_similarity(
    tabla_base, existentes, parametros, carpetas
):
    _ejecutar(tabla_base, existentes, parametros, carpetas)

    probabilidades = mercado.cargar(carpetas[0])
    assert len(probabilidades) == len(tabla_base)
    assert probabilidades[mercado.COLUMNA].between(0, 100).all()
    # Los municipios con CPD se parecen más al mercado que la media
    con_cpd = probabilidades.loc[probabilidades["hay_cpd"] == 1, mercado.COLUMNA]
    assert con_cpd.mean() > probabilidades[mercado.COLUMNA].mean()


def test_metrics_json_has_no_nan_literals(tabla_base, existentes, parametros, carpetas):
    _ejecutar(tabla_base, existentes, parametros, carpetas)

    assert "NaN" not in (carpetas[0] / "metricas.json").read_text(encoding="utf-8")


def test_run_does_not_mutate_the_input_table(tabla_base, existentes, parametros, carpetas):
    antes = tabla_base.copy()

    _ejecutar(tabla_base, existentes, parametros, carpetas)

    assert tabla_base.equals(antes)


def test_shap_is_additive_and_ranks_the_informative_variable_first(tabla, parametros):
    resultado = entrenar(tabla, parametros, tipos=("espacial",))

    _, resumen = explicar(resultado.finales[resultado.mejor_arbol], resultado.x, parametros)

    assert resumen["error_aditividad_max"] < parametros.tolerancia_aditividad
    assert resumen["importancia"][0]["variable"] in {"poblacion_50km", "dist_ixp_km"}
