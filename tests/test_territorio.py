import pandas as pd
import pytest

from cpd import territorio


def _municipios() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "codigo_ine": ["28079", "08019", "07040"],
            "nombre": ["Madrid", "Barcelona", "Palma"],
            "cpro": ["28", "08", "07"],
            "codigo_ccaa": ["MD", "CT", "IB"],
        }
    )


def test_une_tablas_por_municipio_ccaa_y_provincia_sin_cambiar_filas():
    conectividad = pd.DataFrame({"codigo_ine": ["08019", "28079"], "dist_ixp_km": [1.0, 2.0]})
    renovables = pd.DataFrame(
        {"codigo_ccaa": ["MD", "CT", "IB"], "anio": 2025, "pct_renovable": [0.1, 0.4, 0.2]}
    )
    suelo = pd.DataFrame(
        {"cpro": ["28", "08"], "provincia": ["x", "y"], "precio_suelo_urbano_eur_m2": [300, 400]}
    )

    tabla = territorio.unir_indicadores(
        _municipios(), {"conectividad": conectividad}, {"renovables": renovables}, suelo
    )

    assert list(tabla["codigo_ine"]) == ["28079", "08019", "07040"]
    assert list(tabla["dist_ixp_km"].fillna(-1)) == [2.0, 1.0, -1]
    assert list(tabla["pct_renovable"]) == [0.1, 0.4, 0.2]
    assert "anio" not in tabla
    assert tabla.loc[2, "precio_suelo_urbano_eur_m2"] != tabla.loc[2, "precio_suelo_urbano_eur_m2"]
    assert list(tabla["nombre"]) == ["Madrid", "Barcelona", "Palma"]  # no la pisa "provincia"


def test_no_duplica_columnas_que_ya_estan():
    clima = pd.DataFrame({"codigo_ine": ["28079"], "nombre": ["otro"], "tmax_absoluta": [40.0]})
    tabla = territorio.unir_indicadores(_municipios(), {"clima": clima})
    assert tabla.loc[0, "nombre"] == "Madrid"
    assert "nombre_x" not in tabla


def test_rechaza_claves_repetidas():
    repetida = pd.DataFrame({"codigo_ine": ["28079", "28079"], "x": [1, 2]})
    with pytest.raises(ValueError, match="repetida"):
        territorio.unir_indicadores(_municipios(), {"x": repetida})


def test_cargar_indicadores_omite_tablas_que_faltan(tmp_path):
    _municipios().to_parquet(tmp_path / "municipios.parquet")
    pd.DataFrame({"codigo_ine": ["28079"], "sismicidad_ab_g": [0.04]}).to_parquet(
        tmp_path / "sismicidad_municipios.parquet"
    )
    tabla = territorio.cargar_indicadores(tmp_path)
    assert len(tabla) == 3
    assert "sismicidad_ab_g" in tabla
    assert "dist_ixp_km" not in tabla


def test_cargar_indicadores_exige_municipios(tmp_path):
    with pytest.raises(FileNotFoundError):
        territorio.cargar_indicadores(tmp_path)


def test_cargar_indicadores_anade_el_ultimo_precio_del_agua(tmp_path):
    _municipios().to_parquet(tmp_path / "municipios.parquet")
    pd.DataFrame({"anio": [2023, 2022], "precio_agua_eur_m3": [2.1, 1.9]}).to_parquet(
        tmp_path / "precio_agua.parquet"
    )
    tabla = territorio.cargar_indicadores(tmp_path)
    assert (tabla["precio_agua_eur_m3"] == 2.1).all()
