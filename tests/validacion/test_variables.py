"""Tests de la selección de variables: sin fuga de información."""

from __future__ import annotations

import pandas as pd
import pytest

from cpd.validacion.entrenar import entrenar
from cpd.validacion.variables import extraer_xyg, seleccionar_columnas, validar_tabla


def test_columns_derived_from_the_cpd_never_enter_the_features(tabla):
    seleccion = seleccionar_columnas(tabla)

    for columna in ("n_cpd_existentes", "hay_cpd", "dist_cpd_km"):
        assert columna not in seleccion.columnas
        assert columna in seleccion.descartadas


def test_any_new_column_named_after_the_cpd_is_treated_as_a_leak(tabla):
    tabla = tabla.assign(dist_cpd_mas_cercano_km=1.0 + tabla["poblacion_50km"] / 1e6)

    seleccion = seleccionar_columnas(tabla)

    assert "dist_cpd_mas_cercano_km" not in seleccion.columnas


def test_imputation_flags_booleans_constants_coordinates_and_text_are_excluded(tabla):
    seleccion = seleccionar_columnas(tabla)

    assert set(seleccion.columnas) == {
        "poblacion_50km",
        "dist_ixp_km",
        "cobertura_ftth",
        "temp_media_anual",
    }
    assert "imputación" in seleccion.descartadas["salario_medio_imputado"]
    assert "Constante" in seleccion.descartadas["constante"]
    assert "lon" in seleccion.descartadas and "nombre" in seleccion.descartadas


def test_variables_constant_within_each_region_are_excluded(tabla):
    seleccion = seleccionar_columnas(tabla)

    assert "pct_renovable" not in seleccion.columnas
    assert "comunidad" in seleccion.descartadas["pct_renovable"]


def test_viability_score_and_its_notes_are_not_features(tabla):
    con_nota = tabla.assign(
        puntuacion=tabla["poblacion_50km"].rank(), nota_clima=tabla["cobertura_ftth"] * 100
    )

    seleccion = seleccionar_columnas(con_nota)

    assert "puntuacion" not in seleccion.columnas
    assert "nota_clima" not in seleccion.columnas
    assert "puntuación" in seleccion.descartadas["nota_clima"]


def test_the_1_to_10_grade_and_ranking_stability_are_not_features(tabla):
    nota = tabla["poblacion_50km"].rank(pct=True)
    con_salidas = tabla.assign(
        calificacion=nota * 10, puesto_p05=nota, puesto_p95=nota, prob_top10=nota
    )

    seleccion = seleccionar_columnas(con_salidas)

    for columna in ("calificacion", "puesto_p05", "puesto_p95", "prob_top10"):
        assert columna not in seleccion.columnas
        assert "puntuación" in seleccion.descartadas[columna]


def test_sensitivity_exclusion_removes_extra_columns(tabla):
    seleccion = seleccionar_columnas(tabla, excluir_extra=("poblacion_50km",))

    assert "poblacion_50km" not in seleccion.columnas


def test_raises_when_every_variable_is_excluded(tabla):
    with pytest.raises(ValueError, match="ninguna variable"):
        seleccionar_columnas(
            tabla,
            excluir_extra=("poblacion_50km", "dist_ixp_km", "cobertura_ftth", "temp_media_anual"),
        )


def test_fitted_pipelines_only_see_selected_columns(tabla, parametros):
    resultado = entrenar(tabla, parametros, tipos=("espacial",))

    for pipeline in resultado.finales.values():
        assert list(pipeline.feature_names_in_) == list(resultado.seleccion.columnas)
        assert "dist_cpd_km" not in pipeline.feature_names_in_


def test_extraer_xyg_returns_float_matrix_binary_label_and_text_groups(tabla):
    seleccion = seleccionar_columnas(tabla)

    x, y, grupos = extraer_xyg(tabla, seleccion.columnas)

    assert x.dtypes.eq("float64").all()
    assert set(y) == {0, 1}
    assert set(grupos) == {"AN", "AR", "CT", "MD", "GA", "VC"}


def test_validar_tabla_raises_when_label_column_is_missing(tabla):
    with pytest.raises(ValueError, match="Faltan columnas"):
        validar_tabla(tabla.drop(columns="hay_cpd"))


def test_validar_tabla_raises_on_duplicate_keys(tabla):
    duplicada = pd.concat([tabla, tabla.iloc[[0]]])

    with pytest.raises(ValueError, match="única"):
        validar_tabla(duplicada)


def test_validar_tabla_raises_on_missing_group(tabla):
    tabla = tabla.assign(codigo_ccaa=tabla["codigo_ccaa"].mask(tabla.index == 0))

    with pytest.raises(ValueError, match="nulos"):
        validar_tabla(tabla)
