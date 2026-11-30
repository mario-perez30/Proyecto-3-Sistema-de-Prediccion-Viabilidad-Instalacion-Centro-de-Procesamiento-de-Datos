"""Datos sintéticos y parámetros reducidos para los tests de la validación con CPD reales."""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from cpd.validacion import Parametros, anadir_objetivo, asignar_cpd

N_MUNICIPIOS = 600
CCAA = ["AN", "AR", "CT", "MD", "GA", "VC"]
COLUMNAS_POR_FILA = 25
SEPARACION_GRADOS = 0.5  # unos 40-55 km entre centroides vecinos: la asignación es inequívoca


@pytest.fixture
def parametros() -> Parametros:
    """Parámetros rápidos: pocos árboles, 3 folds y 2 repeticiones."""
    return replace(
        Parametros(),
        n_splits=3,
        n_repeticiones=2,
        top_k=30,
        n_arboles=20,
        iteraciones_hgb=20,
        n_jobs=1,
        shap_max_filas=200,
    )


@pytest.fixture
def tabla_base() -> pd.DataFrame:
    """600 municipios en una rejilla y 6 comunidades, sin etiqueta ``hay_cpd``.

    El objetivo (``hay_cpd``) depende sobre todo de ``poblacion_50km``. Incluye columnas que
    deben excluirse: derivadas de los CPD, marcas de imputación, booleanas, constantes,
    coordenadas, texto, variables de comunidad y la puntuación.
    """
    rng = np.random.default_rng(0)
    indice = np.arange(N_MUNICIPIOS)
    poblacion = rng.lognormal(mean=11, sigma=1.5, size=N_MUNICIPIOS)
    ccaa = np.resize(CCAA, N_MUNICIPIOS)
    tabla = pd.DataFrame(
        {
            "codigo_ine": [f"{i:05d}" for i in indice],
            "nombre": [f"M{i}" for i in indice],
            "codigo_ccaa": ccaa,
            "lat": 36 + (indice // COLUMNAS_POR_FILA) * SEPARACION_GRADOS,
            "lon": -8 + (indice % COLUMNAS_POR_FILA) * SEPARACION_GRADOS,
            "poblacion_50km": poblacion,
            "dist_ixp_km": 500 / np.sqrt(poblacion) + rng.normal(size=N_MUNICIPIOS),
            "cobertura_ftth": rng.uniform(size=N_MUNICIPIOS),
            "temp_media_anual": rng.normal(15, 3, size=N_MUNICIPIOS),
            "pct_renovable": pd.Series(ccaa).map(
                dict(zip(CCAA, np.linspace(0.2, 0.7, 6), strict=True))
            ),
            "constante": 1.09,
            "salario_medio_imputado": rng.uniform(size=N_MUNICIPIOS) > 0.9,
            "dist_cpd_km": rng.uniform(1, 100, size=N_MUNICIPIOS),
        }
    )
    tabla.loc[::50, "temp_media_anual"] = np.nan
    return tabla


@pytest.fixture
def existentes(tabla_base: pd.DataFrame) -> pd.DataFrame:
    """CPD (tabla de PeeringDB) en los ~5 % de municipios con más población a 50 km y ruido."""
    rng = np.random.default_rng(1)
    puntuacion = np.log(tabla_base["poblacion_50km"]) + 0.5 * rng.normal(size=N_MUNICIPIOS)
    elegidos = tabla_base[puntuacion > np.quantile(puntuacion, 0.95)]
    return pd.DataFrame(
        {
            "nombre": [f"CPD {c}" for c in elegidos["codigo_ine"]],
            "ciudad": elegidos["nombre"].to_numpy(),
            "lat": elegidos["lat"].to_numpy() + 0.01,  # a ~1 km del centroide
            "lon": elegidos["lon"].to_numpy() + 0.01,
        }
    )


@pytest.fixture
def tabla(tabla_base: pd.DataFrame, existentes: pd.DataFrame) -> pd.DataFrame:
    """La tabla base con ``n_cpd_existentes`` y ``hay_cpd`` (asignación por centroide)."""
    return anadir_objetivo(tabla_base, asignar_cpd(existentes, tabla_base))
