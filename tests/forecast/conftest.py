"""Fixtures de M3: configuración real y una serie sintética con algo de ruido."""

import pandas as pd
import pytest
from m3_sintetica import serie_sintetica

from p3_planificacion_cpd.config import cargar_yaml


@pytest.fixture(scope="session")
def cfg() -> dict:
    """Configuración real de `config/forecast.yaml`."""
    return cargar_yaml("forecast")


@pytest.fixture
def serie() -> pd.Series:
    """Serie sintética de 13 años con algo de ruido."""
    return serie_sintetica(ruido=0.05)
