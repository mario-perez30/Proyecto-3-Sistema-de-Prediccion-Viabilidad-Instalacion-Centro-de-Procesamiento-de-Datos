from p3_planificacion_cpd import rutas


def test_capas_del_data_lake_cuelgan_de_data():
    for capa in (rutas.BRONZE, rutas.SILVER, rutas.GOLD):
        assert capa.parent == rutas.DATOS


def test_raiz_contiene_pyproject():
    assert (rutas.RAIZ / "pyproject.toml").is_file()
