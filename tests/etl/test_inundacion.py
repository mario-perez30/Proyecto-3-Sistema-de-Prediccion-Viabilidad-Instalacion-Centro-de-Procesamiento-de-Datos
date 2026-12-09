"""Tests del riesgo de inundación (láminas del SNCZI)."""

import geopandas as gpd
import pandas as pd
import pytest
from shapely.geometry import box

from cpd import config
from cpd.etl import inundacion
from cpd.etl.infraestructura import CRS_AREA


def test_porcentaje_de_la_superficie_dentro_de_la_lamina():
    contornos = gpd.GeoDataFrame(
        {"codigo_ine": ["00001", "00002"]},
        geometry=[box(0, 0, 1000, 1000), box(5000, 5000, 6000, 6000)],
        crs=CRS_AREA,
    )
    laminas = gpd.GeoSeries([box(0, 0, 250, 1000), box(200, 0, 500, 1000)], crs=CRS_AREA)

    porcentaje = inundacion.porcentaje_inundable(contornos, laminas)

    assert porcentaje["00001"] == pytest.approx(50.0)  # las láminas solapadas no suman dos veces
    assert porcentaje["00002"] == 0.0


def test_cada_zip_cubre_su_territorio():
    codigos = pd.Series(["28079", "35016", "38038", "07040"])

    assert inundacion._cubre(codigos, None).tolist() == [True, False, False, True]
    assert inundacion._cubre(codigos, ("35", "38")).tolist() == [False, True, True, False]


def test_sin_laminas_avisa_y_no_escribe_nada(tmp_path, monkeypatch, caplog):
    monkeypatch.setattr(config, "RAW_DIR", tmp_path / "raw")
    monkeypatch.setattr(config, "PROCESSED_DIR", tmp_path / "processed")

    resumen = inundacion.ejecutar()

    assert not resumen.disponible
    assert "CAPTCHA" in caplog.text
    assert not (tmp_path / "processed" / "inundacion_municipios.parquet").exists()


def test_capas_del_zip_lista_cada_shapefile(tmp_path):
    import zipfile

    ruta = tmp_path / "laminas.zip"
    with zipfile.ZipFile(ruta, "w") as archivo:
        archivo.writestr("Tajo/q100.shp", b"")
        archivo.writestr("Tajo/q100.dbf", b"")
        archivo.writestr("Ebro/q100.SHP", b"")

    capas = inundacion.capas_del_zip(ruta)

    assert len(capas) == 2
    assert all(c.startswith("zip://") for c in capas)
