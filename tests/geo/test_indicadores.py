"""Tests de indicadores geoespaciales: funciones puras sintéticas y 3 municipios reales."""

from __future__ import annotations

import math

import geopandas as gpd
import numpy as np
import pandas as pd
import pytest
from shapely.geometry import box

from p3_planificacion_cpd import rutas
from p3_planificacion_cpd.geo import indicadores as ind

RADIO_KM = 6371.0088
MADRID = (40.4168, -3.7038)
BARCELONA = (41.3874, 2.1686)
LAS_PALMAS = (28.1235, -15.4363)
SANTA_CRUZ_TENERIFE = (28.4636, -16.2518)


def _haversine_a_mano(a: tuple[float, float], b: tuple[float, float]) -> float:
    """Fórmula de haversine escrita a mano (km) sobre la esfera de radio ``RADIO_KM``."""
    lat1, lon1, lat2, lon2 = map(math.radians, (*a, *b))
    h = (
        math.sin((lat2 - lat1) / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    )
    return 2 * RADIO_KM * math.asin(math.sqrt(h))


# --- Distancias -----------------------------------------------------------------------------


def test_distancia_madrid_barcelona_coincide_con_la_formula_y_con_el_valor_conocido():
    distancia = ind.distancia_minima_km(
        np.array([MADRID[0]]), np.array([MADRID[1]]),
        np.array([BARCELONA[0]]), np.array([BARCELONA[1]]), RADIO_KM,
    )  # fmt: skip

    assert distancia[0] == pytest.approx(_haversine_a_mano(MADRID, BARCELONA), rel=1e-9)
    assert distancia[0] == pytest.approx(505.0, abs=3.0)  # distancia en línea recta conocida


def test_distancia_elige_el_destino_mas_cercano_y_cruza_el_antimeridiano_de_canarias():
    origenes_lat = np.array([LAS_PALMAS[0], MADRID[0]])
    origenes_lon = np.array([LAS_PALMAS[1], MADRID[1]])
    destinos_lat = np.array([SANTA_CRUZ_TENERIFE[0], BARCELONA[0]])
    destinos_lon = np.array([SANTA_CRUZ_TENERIFE[1], BARCELONA[1]])

    distancia = ind.distancia_minima_km(
        origenes_lat, origenes_lon, destinos_lat, destinos_lon, RADIO_KM
    )

    assert distancia[0] == pytest.approx(
        _haversine_a_mano(LAS_PALMAS, SANTA_CRUZ_TENERIFE), rel=1e-9
    )
    assert distancia[0] == pytest.approx(88.3, abs=0.5)  # calculado a mano: 88,35 km
    assert distancia[1] == pytest.approx(_haversine_a_mano(MADRID, BARCELONA), rel=1e-9)


def test_distancia_sin_destinos_es_nan_y_nunca_negativa():
    vacia = ind.distancia_minima_km(
        np.array([40.0]), np.array([-3.0]), np.array([]), np.array([]), RADIO_KM
    )
    cero = ind.distancia_minima_km(
        np.array([40.0]), np.array([-3.0]), np.array([40.0]), np.array([-3.0]), RADIO_KM
    )

    assert np.isnan(vacia[0])
    assert cero[0] == 0.0


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("220000", 220000.0),
        ("400000;220000", 400000.0),
        ("66000;20000", 66000.0),
        ("132000;66000;20000", 132000.0),
        ("220000;", 220000.0),
        ("45000:20000", 45000.0),
        ("132_kv", 132000.0),
        ("8500_kva", float("nan")),
        ("alto", float("nan")),
    ],
)
def test_voltaje_maximo_toma_el_mayor_valor_de_la_cadena(texto, esperado):
    resultado = ind.voltaje_maximo_v(pd.Series([texto]))

    assert resultado.iloc[0] == pytest.approx(esperado, nan_ok=True)


def test_voltaje_maximo_conserva_los_nulos_y_el_indice():
    serie = pd.Series(["400000;132000", None, "66000"], index=[10, 20, 30])

    resultado = ind.voltaje_maximo_v(serie)

    assert resultado.index.tolist() == [10, 20, 30]
    assert resultado[10] == 400000.0 and math.isnan(resultado[20]) and resultado[30] == 66000.0


def test_excluir_puertos_recreativos_quita_marinas_y_conserva_los_sin_nombre():
    puertos = pd.DataFrame(
        {
            "name": [
                "Puerto de Cartagena",
                "Puerto Deportivo de Gijón",
                "Real Club Náutico",
                "Marina Ibiza",
                None,
            ]
        }
    )

    resultado = ind.excluir_puertos_recreativos(puertos, "deportiv|n[aáà]utic|marina|yate|club")

    assert resultado["name"].tolist()[:1] == ["Puerto de Cartagena"]
    assert len(resultado) == 2  # Cartagena y el puerto sin nombre


# --- CPD, población y suelo ---------------------------------------------------------------


def _municipios_cuadrados() -> gpd.GeoDataFrame:
    return gpd.GeoDataFrame(
        {"cod_ine": ["00001", "00002", "00003"]},
        geometry=[box(0, 0, 1, 1), box(1, 0, 2, 1), box(5, 5, 6, 6)],
        crs="EPSG:4326",
    )


def test_contar_cpd_cuenta_facilities_dentro_del_poligono_y_no_duplica_la_del_limite():
    # 1 y 2 dentro del municipio 1; 3 dentro del 2; 4 justo en el límite de ambos; 5 en el mar;
    # 6 sin coordenadas.
    facilities = pd.DataFrame(
        {
            "id": [1, 2, 3, 4, 5, 6],
            "lat": [0.5, 0.2, 0.5, 0.5, 0.5, np.nan],
            "lon": [0.5, 0.2, 1.5, 1.0, 9.0, 0.5],
        }
    )

    tabla = ind.contar_cpd_por_municipio(facilities, _municipios_cuadrados()).set_index("cod_ine")

    assert tabla["n_cpd_existentes"].sum() == 4  # la del límite se cuenta una sola vez
    assert tabla.loc["00003", "n_cpd_existentes"] == 0
    assert tabla["hay_cpd"].tolist() == [True, True, False]


def test_poblacion_en_radio_suma_vecinos_dentro_del_radio_e_incluye_al_propio():
    # Tres puntos en el ecuador: 0, ~11,1 km y ~111 km entre sí (0,1 y 1 grado de longitud).
    lat = np.array([0.0, 0.0, 0.0])
    lon = np.array([0.0, 0.1, 1.0])
    poblacion = np.array([100.0, 10.0, 1.0])

    suma = ind.poblacion_en_radio(lat, lon, poblacion, radio_km=50, radio_tierra_km=RADIO_KM)

    assert suma.tolist() == [110.0, 110.0, 1.0]


def test_crecimiento_es_nan_si_falta_un_anio_o_la_base_no_es_positiva():
    actual = pd.Series([110.0, 50.0, np.nan, 5.0])
    base = pd.Series([100.0, np.nan, 20.0, 0.0])

    crecimiento = ind.crecimiento_pct(actual, base)

    assert crecimiento.iloc[0] == pytest.approx(10.0)
    assert crecimiento.iloc[1:].isna().all()


def test_suelo_industrial_une_poligonos_solapados_y_solo_mide_la_parte_interior():
    municipios = gpd.GeoSeries([box(0, 0, 1000, 1000), box(2000, 0, 3000, 1000)])
    industrial = gpd.GeoSeries(
        [
            box(0, 0, 500, 500),
            box(250, 0, 750, 500),  # solapa 250 x 500 con la anterior: no se cuenta dos veces
            box(900, 900, 1100, 1100),  # cruza el límite: solo cuenta 100 x 100 dentro
        ]
    )

    porcentaje = ind.porcentaje_suelo_industrial(municipios, industrial)

    assert porcentaje[0] == pytest.approx(37.5 + 1.0)  # 375.000 + 10.000 m² sobre 1.000.000 m²
    assert porcentaje[1] == 0.0


def test_suelo_industrial_nunca_supera_100():
    municipios = gpd.GeoSeries([box(0, 0, 10, 10)])
    industrial = gpd.GeoSeries([box(-5, -5, 20, 20), box(0, 0, 10, 10)])

    porcentaje = ind.porcentaje_suelo_industrial(municipios, industrial)

    assert porcentaje[0] == pytest.approx(100.0)


# --- Validación y resumen -----------------------------------------------------------------


CFG_VALIDACION = {
    "validacion": {
        "distancia_max_km": 1000,
        "distancia_max_canarias_km": 3000,
        "provincias_canarias": ["35", "38"],
    }
}


def _tabla_valida() -> pd.DataFrame:
    tabla = pd.DataFrame({"cod_ine": ["28079", "35016"]})
    for col in ind.COLUMNAS_DISTANCIA:
        tabla[col] = [10.0, 1500.0]
    for col in ind.COLUMNAS_PORCENTAJE:
        tabla[col] = [5.0, 100.0]
    return tabla


def test_validar_acepta_distancias_largas_solo_en_canarias():
    tabla = _tabla_valida()

    ind.validar_indicadores(tabla, tabla[["cod_ine"]], CFG_VALIDACION)


def test_validar_rechaza_distancias_negativas_porcentajes_y_codigos_duplicados():
    tabla = _tabla_valida()
    tabla.loc[0, "dist_ixp_km"] = -1.0
    tabla.loc[0, "pct_suelo_industrial"] = 101.0
    tabla.loc[0, "dist_puerto_km"] = 1500.0  # peninsular por encima de 1.000 km
    duplicada = pd.concat([tabla, tabla.iloc[[0]]], ignore_index=True)

    with pytest.raises(ValueError) as error:
        ind.validar_indicadores(duplicada, tabla[["cod_ine"]], CFG_VALIDACION)

    mensaje = str(error.value)
    assert "negativas" in mensaje and "fuera de [0, 100]" in mensaje
    assert "límite razonable" in mensaje and "duplicado" in mensaje


def test_resumen_da_nulos_min_mediana_max_y_municipios_extremos():
    tabla = pd.DataFrame({"cod_ine": ["00001", "00002", "00003"], "x": [1.0, np.nan, 9.0]})
    municipios = pd.DataFrame({"cod_ine": tabla["cod_ine"], "nombre": ["A", "B", "C"]})

    resumen = ind.resumen_indicadores(tabla, municipios, ["x"]).iloc[0]

    assert (resumen["nulos"], resumen["min"], resumen["mediana"], resumen["max"]) == (
        1,
        1.0,
        5.0,
        9.0,
    )
    assert (resumen["municipio_min"], resumen["municipio_max"]) == ("A", "C")


# --- Tres municipios reales (usa data/silver/geo/indicadores_geo.parquet si existe) --------------


@pytest.fixture(scope="module")
def tabla_real() -> pd.DataFrame:
    ruta = ind.ruta_salida()
    if not ruta.is_file():
        pytest.skip(
            f"Falta {ruta}: ejecuta `uv run python -m p3_planificacion_cpd.geo.indicadores`"
        )
    return pd.read_parquet(ruta).set_index("cod_ine")


def test_datos_reales_una_fila_por_municipio_y_rangos_validos(tabla_real):
    municipios = gpd.read_parquet(rutas.SILVER / "geo" / "municipios.parquet")

    assert len(tabla_real) == len(municipios) == 8131
    assert tabla_real.index.is_unique
    for col in ind.COLUMNAS_DISTANCIA:
        assert tabla_real[col].min() >= 0
    for col in ind.COLUMNAS_PORCENTAJE:
        assert tabla_real[col].between(0, 100).all()


def test_datos_reales_madrid_es_un_polo_de_cpd(tabla_real):
    madrid = tabla_real.loc["28079"]

    assert madrid["n_cpd_existentes"] >= 10 and madrid["hay_cpd"]
    assert madrid["dist_ixp_km"] < 15
    assert madrid["dist_subestacion_400kv_km"] < 20
    assert madrid["poblacion_50km"] > 6_000_000
    assert madrid["dist_puerto_km"] > 250  # Madrid no tiene costa
    assert madrid["sismicidad_ab_g"] == 0.0 and not madrid["sismicidad_listado"]


def test_datos_reales_municipio_rural_albornos_no_tiene_cpd_ni_infraestructura_cercana(tabla_real):
    albornos = tabla_real.loc["05005"]  # Ávila, 17 km², sin CPD

    assert albornos["n_cpd_existentes"] == 0 and not albornos["hay_cpd"]
    assert albornos["dist_cpd_km"] > 50
    assert albornos["poblacion_50km"] < 300_000
    assert albornos["pct_terreno_llano"] > 80  # llanura de la Moraña
    assert albornos["crecimiento_10a_pct"] < 0  # despoblación rural


def test_datos_reales_las_palmas_usa_la_infraestructura_peninsular_mas_cercana(tabla_real):
    las_palmas = tabla_real.loc["35016"]

    assert las_palmas["dist_subestacion_220kv_km"] < 25  # red de 220 kV propia de Gran Canaria
    assert 1000 < las_palmas["dist_ixp_km"] < 2200  # el IXP más cercano está en la península
    assert 1000 < las_palmas["dist_subestacion_400kv_km"] < 2200
    assert las_palmas["dist_puerto_km"] < 15 and las_palmas["dist_aeropuerto_km"] < 30
    assert las_palmas["sismicidad_listado"] and las_palmas["sismicidad_ab_g"] == pytest.approx(0.04)
