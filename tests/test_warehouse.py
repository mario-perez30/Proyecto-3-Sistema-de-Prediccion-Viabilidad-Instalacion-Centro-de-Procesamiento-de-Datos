from datetime import date

import pandas as pd

from cpd import warehouse
from cpd.etl import electricidad


def test_dim_fecha_marca_festivos_y_fines_de_semana():
    dim = warehouse.construir_dim_fecha(pd.Timestamp("2024-12-24"), pd.Timestamp("2024-12-29"))
    navidad = dim[dim["fecha"] == date(2024, 12, 25)].iloc[0]
    assert navidad["festivo"]
    assert navidad["fecha_id"] == 20241225
    assert dim[dim["fecha"] == date(2024, 12, 28)].iloc[0]["fin_de_semana"]


def test_construir_carga_el_modelo_en_estrella(cliente_falso, tmp_path):
    electricidad.demanda_diaria(cliente_falso, date(2024, 1, 1), date(2024, 1, 31)).to_parquet(
        tmp_path / "demanda_diaria.parquet"
    )
    electricidad.precio_horario(cliente_falso, date(2024, 1, 1), date(2024, 1, 2)).to_parquet(
        tmp_path / "precio_horario.parquet"
    )
    electricidad.demanda_ccaa_mensual(
        cliente_falso, date(2024, 1, 1), date(2024, 1, 31), electricidad.COMUNIDADES[:3]
    ).to_parquet(tmp_path / "demanda_ccaa_mensual.parquet")
    ruta = tmp_path / "cpd.duckdb"

    filas = warehouse.construir(tmp_path, ruta)

    assert filas["fact_demanda_diaria"] == 31
    assert filas["fact_precio_horario"] == 48
    assert filas["fact_demanda_mensual"] == 3
    assert filas["dim_territorio"] == 4
    diario = warehouse.consultar("SELECT * FROM vw_precio_diario ORDER BY fecha", ruta)
    assert len(diario) == 2
    assert diario.loc[0, "precio_spot_medio"] == 50 + 11.5


def test_construir_incluye_la_temperatura_si_existe(cliente_falso, tmp_path):
    electricidad.demanda_diaria(cliente_falso, date(2024, 1, 1), date(2024, 1, 10)).to_parquet(
        tmp_path / "demanda_diaria.parquet"
    )
    electricidad.precio_horario(cliente_falso, date(2024, 1, 1), date(2024, 1, 1)).to_parquet(
        tmp_path / "precio_horario.parquet"
    )
    electricidad.demanda_ccaa_mensual(
        cliente_falso, date(2024, 1, 1), date(2024, 1, 31), electricidad.COMUNIDADES[:1]
    ).to_parquet(tmp_path / "demanda_ccaa_mensual.parquet")
    fechas = pd.date_range("2024-01-01", "2024-01-10")
    pd.DataFrame(
        {
            "fecha": fechas,
            "tmed": 10.0,
            "tmax": 15.0,
            "tmin": 5.0,
            "grados_dia_frio": 5.0,
            "grados_dia_calor": 0.0,
            "estaciones": 18,
        }
    ).to_parquet(tmp_path / "temperatura_diaria.parquet")
    pd.DataFrame(
        {
            "fecha": fechas,
            "indicativo": "5783",
            "codigo_ccaa": "AN",
            "tmed": 25.0,
            "tmax": 30.0,
            "tmin": 20.0,
        }
    ).to_parquet(tmp_path / "temperatura_estaciones.parquet")
    ruta = tmp_path / "cpd.duckdb"

    filas = warehouse.construir(tmp_path, ruta)

    assert filas["fact_temperatura_diaria"] == 20  # 10 días nacionales + 10 de Andalucía
    andalucia = warehouse.consultar(
        "SELECT avg(grados_dia_calor) AS gdc FROM fact_temperatura_diaria JOIN dim_territorio USING (territorio_id) WHERE codigo = 'AN'",
        ruta,
    )
    assert andalucia.loc[0, "gdc"] == 4.0


def test_construir_incluye_demanda_horaria_y_vista_de_punta(cliente_falso, tmp_path):
    electricidad.demanda_diaria(cliente_falso, date(2024, 1, 1), date(2024, 1, 3)).to_parquet(
        tmp_path / "demanda_diaria.parquet"
    )
    electricidad.precio_horario(cliente_falso, date(2024, 1, 1), date(2024, 1, 1)).to_parquet(
        tmp_path / "precio_horario.parquet"
    )
    electricidad.demanda_horaria(cliente_falso, date(2024, 1, 1), date(2024, 1, 3)).to_parquet(
        tmp_path / "demanda_horaria.parquet"
    )
    ruta = tmp_path / "cpd.duckdb"

    filas = warehouse.construir(tmp_path, ruta)

    assert filas["fact_demanda_horaria"] == 72
    punta = warehouse.consultar("SELECT * FROM vw_punta_diaria ORDER BY fecha", ruta)
    assert len(punta) == 3
    assert punta.loc[0, "hora_punta"] == 23
    assert punta.loc[0, "punta_mw"] == 30_000 + 2_300 + 55
    assert (punta["horas"] == 24).all()


def test_construir_incluye_municipios_enlazados_a_su_comunidad(cliente_falso, tmp_path):
    electricidad.demanda_diaria(cliente_falso, date(2024, 1, 1), date(2024, 1, 3)).to_parquet(
        tmp_path / "demanda_diaria.parquet"
    )
    electricidad.precio_horario(cliente_falso, date(2024, 1, 1), date(2024, 1, 1)).to_parquet(
        tmp_path / "precio_horario.parquet"
    )
    electricidad.demanda_ccaa_mensual(
        cliente_falso, date(2024, 1, 1), date(2024, 1, 31), electricidad.COMUNIDADES[:1]
    ).to_parquet(tmp_path / "demanda_ccaa_mensual.parquet")
    pd.DataFrame(
        {
            "codigo_ine": ["41091"],
            "nombre": ["Sevilla"],
            "cpro": ["41"],
            "provincia": ["Sevilla"],
            "codigo_ccaa": ["AN"],
            "ccaa": ["Andalucía"],
            "poblacion": [680_000],
            "poblacion_hace_10": [690_000.0],
            "crecimiento_10a_pct": [-1.4],
            "superficie_km2": [141.0],
            "densidad_hab_km2": [4_822.0],
            "lat": [37.38],
            "lon": [-5.98],
        }
    ).to_parquet(tmp_path / "municipios.parquet")
    pd.DataFrame(
        {
            "codigo_ine": ["41091"],
            "dist_salida_autovia_km": [1.2],
            "aeropuerto_iata": ["SVQ"],
            "aeropuerto": ["Sevilla"],
            "dist_aeropuerto_km": [9.5],
        }
    ).to_parquet(tmp_path / "transporte_municipios.parquet")
    ruta = tmp_path / "cpd.duckdb"

    filas = warehouse.construir(tmp_path, ruta)

    assert filas["dim_municipio"] == 1
    assert filas["fact_transporte_municipio"] == 1
    fila = warehouse.consultar(
        "SELECT m.nombre, t.codigo FROM dim_municipio m JOIN dim_territorio t ON m.ccaa_id = t.territorio_id",
        ruta,
    )
    assert fila.loc[0, "codigo"] == "AN"


def test_cargar_territorio_crea_las_tablas_que_existen(tmp_path):
    import duckdb

    from cpd import warehouse

    pd.DataFrame(
        {"codigo_ine": ["28079"], "sismicidad_ab_g": [0.04], "sismicidad_listado": [True]}
    ).to_parquet(tmp_path / "sismicidad_municipios.parquet")
    pd.DataFrame(
        {"codigo_ccaa": ["MD", "XX"], "anio": [2025, 2025], "pct_renovable": [0.1, 0.5]}
    ).to_parquet(tmp_path / "renovables_ccaa.parquet")
    with duckdb.connect() as con:
        con.execute("CREATE TABLE dim_territorio (territorio_id INTEGER PRIMARY KEY)")
        con.execute("INSERT INTO dim_territorio VALUES (1)")
        con.execute("CREATE TABLE dim_municipio (codigo_ine VARCHAR PRIMARY KEY)")
        con.execute("INSERT INTO dim_municipio VALUES ('28079')")
        warehouse._cargar_territorio(con, tmp_path, {"MD": 1})
        tablas = {t for (t,) in con.execute("SELECT table_name FROM duckdb_tables()").fetchall()}
        assert {"fact_sismicidad_municipio", "fact_renovables_ccaa"} <= tablas
        assert "fact_agua_municipio" not in tablas  # sin parquet, no se crea
        assert con.execute("SELECT count(*) FROM fact_renovables_ccaa").fetchone()[0] == 1


def _datos_municipales(cliente_falso, carpeta):
    """Parquet mínimos para el almacén: REE solo publica Andalucía; Melilla no tiene demanda."""
    electricidad.demanda_diaria(cliente_falso, date(2024, 1, 1), date(2024, 1, 3)).to_parquet(
        carpeta / "demanda_diaria.parquet"
    )
    electricidad.precio_horario(cliente_falso, date(2024, 1, 1), date(2024, 1, 1)).to_parquet(
        carpeta / "precio_horario.parquet"
    )
    electricidad.demanda_ccaa_mensual(
        cliente_falso, date(2024, 1, 1), date(2024, 1, 31), electricidad.COMUNIDADES[:1]
    ).to_parquet(carpeta / "demanda_ccaa_mensual.parquet")
    pd.DataFrame(
        {
            "codigo_ine": ["41091", "52001"],
            "nombre": ["Sevilla", "Melilla"],
            "cpro": ["41", "52"],
            "provincia": ["Sevilla", "Melilla"],
            "codigo_ccaa": ["AN", "ML"],
            "ccaa": ["Andalucía", "Melilla"],
            "poblacion": [680_000, 85_000],
            "poblacion_hace_10": [690_000.0, None],
            "crecimiento_10a_pct": [-1.4, None],
            "superficie_km2": [141.0, 12.3],
            "densidad_hab_km2": [4_822.0, 6_900.0],
            "lat": [37.38, 35.29],
            "lon": [-5.98, -2.94],
        }
    ).to_parquet(carpeta / "municipios.parquet")
    pd.DataFrame(
        {
            "codigo_ine": ["41091", "52001"],
            "sismicidad_ab_g": [0.07, 0.08],
            "sismicidad_listado": True,
        }
    ).to_parquet(carpeta / "sismicidad_municipios.parquet")
    pd.DataFrame(
        {"codigo_ccaa": ["AN", "ML"], "anio": 2024, "pct_renovable": [55.0, 0.0]}
    ).to_parquet(carpeta / "renovables_ccaa.parquet")
    pd.DataFrame(
        {
            "codigo_ccaa": ["AN", "ML"],
            "salario_medio_eur": [24_000.0, 26_000.0],
            "salario_medio_imputado": [False, True],
            "pct_estudios_superiores": [35.0, 30.0],
        }
    ).to_parquet(carpeta / "socioeconomia_ccaa.parquet")
    pd.DataFrame(
        {
            "cpro": ["41"],
            "provincia": ["Sevilla"],
            "precio_suelo_urbano_eur_m2": [180.0],
            "precio_suelo_imputado": [False],
        }
    ).to_parquet(carpeta / "precio_suelo_provincia.parquet")
    pd.DataFrame({"anio": [2021, 2022], "precio_agua_eur_m3": [1.9, 2.1]}).to_parquet(
        carpeta / "precio_agua.parquet"
    )


def test_la_vista_de_indicadores_es_la_union_de_los_parquet(cliente_falso, tmp_path):
    from cpd import territorio

    _datos_municipales(cliente_falso, tmp_path)
    ruta = tmp_path / "cpd.duckdb"
    warehouse.construir(tmp_path, ruta)

    vista = territorio.leer_del_almacen(ruta)

    pd.testing.assert_frame_equal(vista, territorio.cargar_indicadores(tmp_path), check_dtype=False)
    melilla = vista.set_index("codigo_ine").loc["52001"]
    assert melilla["pct_renovable"] == 0.0  # REE no da su demanda, pero está en dim_territorio
    assert melilla["salario_medio_eur"] == 26_000.0
    assert pd.isna(melilla["precio_suelo_urbano_eur_m2"])
    assert (vista["precio_agua_eur_m3"] == 2.1).all()  # el último año


def test_dim_territorio_tiene_comunidades_y_provincias_de_los_municipios(cliente_falso, tmp_path):
    _datos_municipales(cliente_falso, tmp_path)
    ruta = tmp_path / "cpd.duckdb"

    filas = warehouse.construir(tmp_path, ruta)

    niveles = warehouse.consultar(
        "SELECT nivel, count(*) AS n FROM dim_territorio GROUP BY 1", ruta
    )
    assert dict(zip(niveles["nivel"], niveles["n"], strict=True)) == {
        "nacional": 1,
        "ccaa": 2,
        "provincia": 2,
    }
    assert filas["fact_socioeconomia_ccaa"] == 2
    assert filas["fact_suelo_provincia"] == 1
    assert filas["fact_precio_agua"] == 2


def test_cargar_indicadores_lee_el_almacen_solo_si_esta_al_dia(cliente_falso, tmp_path, caplog):
    import os

    from cpd import territorio

    _datos_municipales(cliente_falso, tmp_path)
    ruta = tmp_path / "cpd.duckdb"
    warehouse.construir(tmp_path, ruta)
    assert territorio.almacen_al_dia(ruta, tmp_path)

    # Un Parquet regenerado después del almacén: se avisa y se leen los Parquet
    nuevo = ruta.stat().st_mtime + 60
    os.utime(tmp_path / "sismicidad_municipios.parquet", (nuevo, nuevo))
    tabla = territorio.cargar_indicadores(tmp_path, ruta)

    assert not territorio.almacen_al_dia(ruta, tmp_path)
    assert "python -m cpd warehouse" in caplog.text
    assert len(tabla) == 2


def test_sin_almacen_se_leen_los_parquet(cliente_falso, tmp_path):
    from cpd import territorio

    _datos_municipales(cliente_falso, tmp_path)

    tabla = territorio.cargar_indicadores(tmp_path, tmp_path / "no_existe.duckdb")

    assert list(tabla["codigo_ine"]) == ["41091", "52001"]
