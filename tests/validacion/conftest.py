"""Datos sintéticos y configuración reducida para los tests de M4."""

import copy
from typing import Any

import numpy as np
import pandas as pd
import pytest

from p3_planificacion_cpd.config import cargar_yaml

N_MUNICIPIOS = 600
CCAA = ["01", "02", "03", "04", "05", "06"]


@pytest.fixture(scope="session")
def cfg_real() -> dict[str, Any]:
    """Configuración real de `config/validacion.yaml` (solo lectura)."""
    return cargar_yaml("validacion")


@pytest.fixture
def cfg(cfg_real: dict[str, Any]) -> dict[str, Any]:
    """Configuración rápida: pocos árboles, 3 folds y 2 repeticiones."""
    c = copy.deepcopy(cfg_real)
    c["validacion"].update({"n_splits": 3, "n_repeticiones": 2, "top_k": 30})
    c["modelos"]["random_forest"]["hiperparametros"].update({"n_estimators": 20, "n_jobs": 1})
    c["modelos"]["hist_gradient_boosting"]["hiperparametros"]["max_iter"] = 20
    c["shap"]["max_filas"] = 200
    return c


@pytest.fixture
def df_sintetico() -> pd.DataFrame:
    """600 municipios en 6 CCAA; `hay_cpd` depende sobre todo de `poblacion_50km`.

    Incluye columnas que deben excluirse: fuga, marcas de imputación, booleanas,
    constantes, coordenadas y texto.
    """
    rng = np.random.default_rng(0)
    poblacion = rng.lognormal(mean=11, sigma=1.5, size=N_MUNICIPIOS)
    ruido = rng.normal(size=N_MUNICIPIOS)
    puntuacion = np.log(poblacion) + 0.5 * ruido
    hay = puntuacion > np.quantile(puntuacion, 0.95)
    df = pd.DataFrame(
        {
            "cod_ine": [f"{i:05d}" for i in range(N_MUNICIPIOS)],
            "nombre": [f"M{i}" for i in range(N_MUNICIPIOS)],
            "cod_ccaa_ine": np.resize(CCAA, N_MUNICIPIOS),
            "lon": rng.normal(size=N_MUNICIPIOS),
            "lat": rng.normal(size=N_MUNICIPIOS),
            "poblacion_50km": poblacion,
            "dist_ixp_km": 500 / np.sqrt(poblacion) + rng.normal(size=N_MUNICIPIOS),
            "cobertura_ftth": rng.uniform(size=N_MUNICIPIOS),
            "temp_media_anual": rng.normal(15, 3, size=N_MUNICIPIOS),
            "constante": 1.09,
            "salario_medio_imputado": rng.uniform(size=N_MUNICIPIOS) > 0.9,
            "n_cpd_existentes": hay.astype(int) * 2,
            "dist_cpd_km": np.where(hay, 0.0, rng.uniform(1, 100, size=N_MUNICIPIOS)),
            "hay_cpd": hay,
        }
    )
    df.loc[::50, "temp_media_anual"] = np.nan
    return df
