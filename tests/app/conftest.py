"""Datos mínimos sintéticos para probar la lógica del dashboard sin leer `data/`."""

from __future__ import annotations

import pandas as pd
import pytest

from p3_planificacion_cpd.app.datos import DatosApp
from p3_planificacion_cpd.costes import cargar_supuestos
from p3_planificacion_cpd.enums import Dimension
from p3_planificacion_cpd.scoring import NotasPrecalculadas

CODIGOS = ["01001", "02002", "03003", "04004"]


@pytest.fixture(scope="session")
def datos() -> DatosApp:
    dims = {
        "energia": [9.0, 5.0, 3.0, 7.0],
        "renovables": [2.0, 8.0, 9.0, 4.0],
    }
    dimensiones = pd.DataFrame(
        {d.value: dims.get(d.value, [5.0, 5.0, 5.0, 5.0]) for d in Dimension},
        index=pd.Index(CODIGOS, name="cod_ine"),
    )
    identidad = pd.DataFrame(
        {
            "cod_ine": CODIGOS,
            "nombre": ["Álamo", "Béjar", "Cádiz", "Daroca"],
            "provincia": ["A", "B", "C", "D"],
            "n_indicadores_neutros": [0, 0, 0, 0],
        }
    )
    notas = NotasPrecalculadas(
        indicadores=pd.DataFrame(index=dimensiones.index),
        dimensiones=dimensiones,
        neutros=pd.Series(0, index=dimensiones.index),
    )
    indicadores = pd.DataFrame(
        {
            "cod_ine": CODIGOS,
            "temp_media_anual": [12.0, 15.0, 18.0, 10.0],
            "pendiente_media_pct": [3.0, 5.0, 2.0, 8.0],
            "sismicidad_ab_g": [0.0, 0.04, 0.08, 0.0],
            "dist_subestacion_220kv_km": [3.1, 10.0, 40.0, 5.0],
            "dist_subestacion_400kv_km": [8.0, 20.0, 60.0, 30.0],
            "precio_suelo_urbano_eur_m2": [100.0, 80.0, 150.0, 60.0],
            "precio_agua_eur_m3": [1.1] * 4,
            "salario_medio_eur": [26000.0] * 4,
            "pct_renovable": [60.0, 70.0, 80.0, 50.0],
            "estres_hidrico_score": [1.0, 2.0, 4.5, 3.0],
        }
    )
    prevision = pd.DataFrame(
        {
            "anio": range(2027, 2042),
            "precio_central_eur_mwh": 60.0,
            "precio_bajo_eur_mwh": 40.0,
            "precio_alto_eur_mwh": 100.0,
        }
    )
    return DatosApp([], CODIGOS, identidad, notas, indicadores, cargar_supuestos(), prevision)
