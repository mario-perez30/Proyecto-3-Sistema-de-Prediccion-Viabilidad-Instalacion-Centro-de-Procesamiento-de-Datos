"""La tabla de ``viabilidad.puntuar`` alimenta el mapa, la ficha y los costes sin adaptar nada."""

from __future__ import annotations

import pandas as pd
import pytest

from cpd import ficha_costes, mapa, territorio, viabilidad
from cpd.viabilidad import ParametrosCPD

CODIGOS = ["28001", "41002", "07003", "28004"]


@pytest.fixture
def tabla() -> pd.DataFrame:
    """Indicadores sintéticos (como ``territorio.cargar_indicadores``) ya puntuados."""
    municipios = pd.DataFrame(
        {
            "codigo_ine": CODIGOS,
            "nombre": ["Fresco", "Caluroso", "Isla", "Aldea"],
            "provincia": ["Madrid", "Sevilla", "Mallorca", "Madrid"],
            "ccaa": ["Madrid", "Andalucía", "Baleares", "Madrid"],
            "codigo_ccaa": ["MD", "AN", "IB", "MD"],
            "poblacion": [50_000, 60_000, 70_000, 200],
            "crecimiento_10a_pct": [5.0, 3.0, 1.0, -10.0],
            "densidad_hab_km2": [1_000.0, 500.0, 2_000.0, 5.0],
            "lat": [40.4, 40.5, 40.45, 40.42],
            "lon": [-3.7, -3.6, -3.65, -3.68],
        }
    )
    clima = pd.DataFrame(
        {
            "codigo_ine": CODIGOS,
            "grados_dia_refrigeracion": [100.0, 900.0, 300.0, 100.0],
            "dias_calor_35": [2.0, 80.0, 1.0, 2.0],
            "tmax_absoluta": [36.0, 45.0, 35.0, 36.0],
        }
    )
    otros = pd.DataFrame(
        {
            "codigo_ine": CODIGOS,
            "dist_subestacion_220kv_km": [3.0, 10.0, 25.0, 5.0],
            "dist_subestacion_400kv_km": [8.0, 20.0, 60.0, 30.0],
            "estres_hidrico_score": [1.0, 3.0, 4.5, 2.0],
            "sismicidad_ab_g": [0.0, 0.04, 0.0, 0.0],
            "pendiente_media_pct": [2.0, 4.0, 6.0, 3.0],
        }
    )
    ccaa = pd.DataFrame(
        {
            "codigo_ccaa": ["MD", "AN", "IB"],
            "pct_renovable": [0.3, 0.5, 0.2],
            "salario_medio_eur": [32_000.0, 25_000.0, 27_000.0],
        }
    )
    provincia = pd.DataFrame(
        {"cpro": ["28", "41", "07"], "precio_suelo_urbano_eur_m2": [300, 90, 200]}
    )
    municipios["cpro"] = ["28", "41", "07", "28"]
    indicadores = territorio.unir_indicadores(
        municipios,
        {"clima_municipios": clima, "infraestructura_municipios": otros},
        {
            "renovables_ccaa": ccaa[["codigo_ccaa", "pct_renovable"]],
            "socioeconomia_ccaa": ccaa[["codigo_ccaa", "salario_medio_eur"]],
        },
        provincia,
    )
    demanda = pd.Series({"MD": 2e7, "AN": 3e7, "IB": 5e6})
    return viabilidad.puntuar(
        viabilidad.variables(indicadores, None, demanda, ParametrosCPD(20.0, 1.3, 0.75)),
        None,
        viabilidad.Filtros(),
    )


def test_la_puntuacion_pinta_el_mapa_y_los_excluidos_salen_en_gris(tabla):
    capa = mapa.definir_capa(tabla)
    geometrias = [
        {"type": "Feature", "properties": {"codigo_ine": c}, "geometry": {"type": "Point"}}
        for c in CODIGOS
    ]

    features = mapa.construir_features(geometrias, tabla, capa)

    colores = {f["properties"]["codigo_ine"]: f["properties"]["color"] for f in features}
    assert colores["28004"] == list(mapa.COLOR_SIN_DATO)
    assert colores["28001"] != list(mapa.COLOR_SIN_DATO)
    assert all(0 <= v <= 100 for v in capa.valores.dropna())


def test_la_ficha_toma_ranking_notas_y_motivo_de_exclusion(tabla):
    mejor = mapa.construir_ficha(tabla, tabla.iloc[0]["codigo_ine"])
    excluido = mapa.construir_ficha(tabla, "28004")

    assert mejor is not None and excluido is not None
    assert mejor.ranking == 1
    assert set(mejor.notas) <= set(mapa.ETIQUETA_DIMENSION)
    assert mejor.punto_fuerte in mejor.notas and mejor.punto_debil in mejor.notas
    assert excluido.excluido and excluido.motivo_exclusion


def test_los_costes_se_calculan_desde_la_misma_tabla(tabla):
    prevision = pd.DataFrame(
        {
            "mes": pd.date_range("2027-01-01", periods=120, freq="MS"),
            "prediccion": 80.0,
            "inferior": 60.0,
            "superior": 120.0,
        }
    )
    ajustes = ficha_costes.AjustesCostes("III", "aire", "compra", 10, False)
    cpd = ParametrosCPD(20.0, 1.3, 0.75)

    costes = ficha_costes.calcular_ficha_costes(
        tabla[tabla["codigo_ine"] == "28001"], ajustes.configuracion(cpd), prevision
    )

    assert costes.datos_completos
    assert costes.capex.central > 0 and len(costes.serie_opex) == 10
