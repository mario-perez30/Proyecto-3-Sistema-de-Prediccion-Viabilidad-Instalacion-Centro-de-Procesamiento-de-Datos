import json

import pandas as pd
import pytest

from cpd.etl import conectividad

CABECERAS = [
    "Comunidad Autónoma",
    "CMUN",
    "FTTH \n(junio 2024)",
    "FTTH \n(junio 2025)",
    "HFC\n(junio 2025)",
    "Cob. 100Mbps condiciones máxima demanda\n(junio 2024)",
    "Cob. 100Mbps condiciones máxima demanda\n(junio 2025)",
    "Cob. 1Gbps descarga condiciones máxima demanda\n(junio 2024)",
    "Cob. 1Gbps descarga condiciones máxima demanda\n(junio 2025)",
]


def _hoja() -> pd.DataFrame:
    filas = [
        ["PV", "1001", 0.9, 0.95, 0, 0.8, 0.85, 0.5, 0.6],
        ["MD", "28079", 0.99, 1.2, 0, 0.98, 0.99, 0.9, 0.95],  # 1.2 se recorta a 1
        ["CT", "08019", 0.7, None, 0, 0.7, None, 0.4, None],  # 2025 vacío: sirve 2024
    ]
    return pd.DataFrame(filas, columns=CABECERAS)


def _ixp() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "ix_id": [1, 2, 3],
            "nombre": ["ESpanix Madrid Lower LAN", "CATNIX", "Sin coordenadas"],
            "ciudad": ["Madrid", "Barcelona", "Elche"],
            "lat": [40.60, 41.3787, None],
            "lon": [-2.92, 2.1524, None],
        }
    )


def test_cobertura_larga_tiene_una_fila_por_municipio_y_anio():
    larga = conectividad.cobertura_larga(_hoja())

    assert len(larga) == 6
    assert sorted(larga["anio"].unique()) == [2024, 2025]
    assert "01001" in set(larga["codigo_ine"])  # el código se rellena a 5 cifras


def test_cobertura_larga_falla_sin_columna_de_codigo():
    with pytest.raises(ValueError, match="CMUN"):
        conectividad.cobertura_larga(_hoja().drop(columns="CMUN"))


def test_ultimo_anio_recorta_a_0_1_y_salta_los_anios_vacios():
    ultimo = conectividad.cobertura_ultimo_anio(conectividad.cobertura_larga(_hoja()))
    ultimo = ultimo.set_index("codigo_ine")

    assert ultimo.loc["28079", "cobertura_ftth"] == 1.0
    assert ultimo.loc["28079", "anio_cobertura"] == 2025
    assert ultimo.loc["08019", "anio_cobertura"] == 2024
    assert ultimo.loc["08019", "cobertura_1gbps"] == pytest.approx(0.4)


def test_corregir_ixp_cambia_solo_los_ixp_declarados(monkeypatch):
    monkeypatch.setattr(
        conectividad, "CORRECCIONES_IXP", {"ESpanix Madrid Lower LAN": (40.4168, -3.7038, "x")}
    )

    corregido = conectividad.corregir_ixp(_ixp()).set_index("nombre")

    assert corregido.loc["ESpanix Madrid Lower LAN", "lat"] == pytest.approx(40.4168)
    assert corregido.loc["CATNIX", "lat"] == pytest.approx(41.3787)


def test_corregir_ixp_falla_si_el_ixp_ya_no_existe():
    with pytest.raises(ValueError, match="ESpanix Barcelona Lower LAN"):
        conectividad.corregir_ixp(_ixp())


def test_calcular_mide_distancia_al_ixp_con_coordenadas_mas_cercano():
    municipios = pd.DataFrame(
        {
            "codigo_ine": ["28079", "08019", "03065"],
            "lat": [40.4168, 41.39, 38.27],
            "lon": [-3.7038, 2.17, -0.70],
        }
    )
    cobertura = conectividad.cobertura_ultimo_anio(conectividad.cobertura_larga(_hoja()))

    resultado = conectividad.calcular(municipios, cobertura, _ixp())
    tabla = resultado.set_index("codigo_ine")

    assert list(resultado.columns) == conectividad.COLUMNAS_SALIDA
    assert len(tabla) == 3
    assert tabla.loc["08019", "ixp_cercano"] == "CATNIX"
    assert tabla.loc["08019", "dist_ixp_km"] < 5
    assert tabla["ixp_cercano"].ne("Sin coordenadas").all()
    assert pd.isna(tabla.loc["03065", "cobertura_ftth"])  # sin cobertura: NaN


def test_leer_ixp_promedia_las_coordenadas_de_sus_facilities(tmp_path):
    (tmp_path / "ix.json").write_text(
        json.dumps({"data": [{"id": 1, "name": "A", "city": "X"}, {"id": 2, "name": "B"}]})
    )
    (tmp_path / "ixfac.json").write_text(
        json.dumps({"1": {"data": [{"fac_id": 10}, {"fac_id": 11}]}, "2": {"data": []}})
    )
    facilities = [
        {"id": 10, "latitude": 40.0, "longitude": -4.0},
        {"id": 11, "latitude": 42.0, "longitude": -2.0},
    ]
    (tmp_path / "fac.json").write_text(json.dumps({"data": facilities}))

    ixp = conectividad.leer_ixp(
        tmp_path / "ix.json", tmp_path / "ixfac.json", tmp_path / "fac.json"
    )

    assert ixp.loc[0, "lat"] == pytest.approx(41.0)
    assert ixp.loc[0, "lon"] == pytest.approx(-3.0)
    assert pd.isna(ixp.loc[1, "lat"])


def test_descargar_no_pide_nada_si_los_ficheros_existen(tmp_path, monkeypatch):
    monkeypatch.setattr(conectividad.config, "RAW_DIR", tmp_path)
    (tmp_path / "cobertura").mkdir()
    (tmp_path / "cobertura" / conectividad.ARCHIVO_COBERTURA).write_bytes(b"x")
    carpeta = tmp_path / "peeringdb"
    carpeta.mkdir()
    for nombre in (conectividad.ARCHIVO_FAC, conectividad.ARCHIVO_IX, conectividad.ARCHIVO_IXFAC):
        (carpeta / nombre).write_text("{}")

    def sin_red(*args, **kwargs):
        raise AssertionError("no debería descargar")

    monkeypatch.setattr(conectividad, "descargar_fichero", sin_red)
    conectividad.descargar()
