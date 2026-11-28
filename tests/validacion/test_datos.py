"""Tests de la selección de variables: sin fuga de información."""

import pandas as pd
import pytest

from p3_planificacion_cpd.validacion.datos import (
    extraer_xyg,
    seleccionar_columnas,
    validar_tabla,
)
from p3_planificacion_cpd.validacion.entrenar import entrenar


def test_fuga_columns_never_enter_the_features(df_sintetico, cfg):
    seleccion = seleccionar_columnas(df_sintetico, cfg)

    for columna in ("n_cpd_existentes", "hay_cpd", "dist_cpd_km"):
        assert columna not in seleccion.columnas
        assert columna in seleccion.descartadas


def test_imputation_flags_booleans_constants_and_coordinates_are_excluded(df_sintetico, cfg):
    seleccion = seleccionar_columnas(df_sintetico, cfg)

    assert set(seleccion.columnas) == {
        "poblacion_50km",
        "dist_ixp_km",
        "cobertura_ftth",
        "temp_media_anual",
    }
    assert "imputación" in seleccion.descartadas["salario_medio_imputado"]
    assert "Constante" in seleccion.descartadas["constante"]
    assert "lon" in seleccion.descartadas and "nombre" in seleccion.descartadas


def test_sensitivity_exclusion_removes_extra_columns(df_sintetico, cfg):
    seleccion = seleccionar_columnas(df_sintetico, cfg, excluir_extra=("poblacion_50km",))

    assert "poblacion_50km" not in seleccion.columnas


def test_fitted_pipelines_only_see_selected_columns(df_sintetico, cfg):
    resultado = entrenar(df_sintetico, cfg, tipos=("espacial",))

    for pipeline in resultado.finales.values():
        assert list(pipeline.feature_names_in_) == list(resultado.seleccion.columnas)
        assert "dist_cpd_km" not in pipeline.feature_names_in_


def test_extraer_xyg_returns_float_matrix_binary_label_and_text_groups(df_sintetico, cfg):
    seleccion = seleccionar_columnas(df_sintetico, cfg)

    x, y, grupos = extraer_xyg(df_sintetico, cfg, seleccion.columnas)

    assert x.dtypes.eq("float64").all()
    assert set(y) == {0, 1}
    assert grupos.dtype.kind == "U" or grupos.dtype == object


def test_validar_tabla_raises_when_label_column_is_missing(df_sintetico, cfg):
    with pytest.raises(ValueError, match="Faltan columnas"):
        validar_tabla(df_sintetico.drop(columns="hay_cpd"), cfg)


def test_validar_tabla_raises_on_duplicate_keys(df_sintetico, cfg):
    duplicada = pd.concat([df_sintetico, df_sintetico.iloc[[0]]])

    with pytest.raises(ValueError, match="única"):
        validar_tabla(duplicada, cfg)


def test_real_silver_table_excludes_leaks_when_available(cfg_real):
    from p3_planificacion_cpd import rutas

    ruta = rutas.SILVER / cfg_real["entradas"]["indicadores"]
    if not ruta.is_file():
        pytest.skip("no existe data/silver/indicadores.parquet")
    df = pd.read_parquet(ruta)

    seleccion = seleccionar_columnas(df, cfg_real)

    assert not set(seleccion.columnas) & {"n_cpd_existentes", "hay_cpd", "dist_cpd_km"}
    assert not any(c.endswith("_imputado") for c in seleccion.columnas)
