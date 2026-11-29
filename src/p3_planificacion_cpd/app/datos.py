"""Carga de las tablas que consume el dashboard (solo lectura; sin streamlit).

Lee `data/gold/` (mapa, notas, previsión de precio) y, para los costes, los indicadores de
`data/silver/` mediante las funciones de `costes/`. No transforma ni descarga nada.
"""

from __future__ import annotations

import json
import warnings
from dataclasses import dataclass
from typing import Any

import pandas as pd

from p3_planificacion_cpd import rutas
from p3_planificacion_cpd.app import ajustes
from p3_planificacion_cpd.costes import SupuestosCostes, cargar_prevision, cargar_supuestos
from p3_planificacion_cpd.scoring import NotasPrecalculadas


@dataclass(frozen=True)
class DatosApp:
    """Todo lo que la app necesita en memoria; se carga una vez y no se modifica."""

    geometrias: list[dict[str, Any]]  # features GeoJSON originales (geometría + cod_ine)
    codigos_mapa: list[str]  # cod_ine de cada feature, en el orden de `geometrias`
    identidad: pd.DataFrame  # nota_municipios (cod_ine, nombre, provincia, notas, ranking)
    notas: NotasPrecalculadas  # dimensiones sin redondear, listas para `aplicar_pesos`
    indicadores: pd.DataFrame  # silver indicadores (para costes y ficha), índice por defecto
    supuestos: SupuestosCostes
    prevision: pd.DataFrame


def cargar_geojson() -> tuple[list[dict[str, Any]], list[str]]:
    """Features del GeoJSON simplificado y su `cod_ine`."""
    ruta = rutas.GOLD / ajustes.NOMBRE_GEOJSON
    with ruta.open(encoding="utf-8") as fichero:
        features = json.load(fichero)["features"]
    return features, [f["properties"]["cod_ine"] for f in features]


def cargar_datos() -> DatosApp:
    """Lee todas las tablas; lanza FileNotFoundError con un mensaje claro si falta alguna."""
    geometrias, codigos = cargar_geojson()
    identidad = pd.read_parquet(rutas.GOLD / ajustes.NOMBRE_NOTAS)
    dimensiones = pd.read_parquet(rutas.GOLD / ajustes.NOMBRE_DIMENSIONES).set_index("cod_ine")
    neutros = identidad.set_index("cod_ine")["n_indicadores_neutros"].loc[dimensiones.index]
    notas = NotasPrecalculadas(
        indicadores=pd.DataFrame(index=dimensiones.index), dimensiones=dimensiones, neutros=neutros
    )
    indicadores = pd.read_parquet(rutas.SILVER / ajustes.NOMBRE_INDICADORES)
    supuestos = cargar_supuestos()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # el aviso de precio plano ya lo da la propia M2
        prevision = cargar_prevision(supuestos)
    return DatosApp(geometrias, codigos, identidad, notas, indicadores, supuestos, prevision)
