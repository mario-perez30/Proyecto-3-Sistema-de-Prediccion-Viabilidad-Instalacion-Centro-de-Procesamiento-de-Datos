import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import geopandas as gpd
import pandas as pd
import pytest
import responses
from urllib3.util.retry import Retry

from p3_planificacion_cpd.config import cargar_yaml
from p3_planificacion_cpd.ingesta import osm

RESPUESTA_VACIA = b'{"version": 0.6, "elements": []}'
HTML_503 = b"<html>503 Service Unavailable</html>"
ETIQUETAS = ["voltage", "name"]


@pytest.fixture
def parametros() -> dict[str, Any]:
    return cargar_yaml(osm.CONFIG_FUENTE)


@pytest.fixture
def pausas(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """Registra las pausas en lugar de esperar; el resto de tests no tarda."""
    registradas: list[float] = []
    monkeypatch.setattr(osm.time, "sleep", registradas.append)
    return registradas


@pytest.fixture
def mock_http() -> Iterator[responses.RequestsMock]:
    with responses.RequestsMock() as simulador:
        yield simulador


@pytest.fixture
def carpeta_osm(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    carpeta = tmp_path / "osm"
    monkeypatch.setattr(osm, "CARPETA_FUENTE", carpeta)
    return carpeta


def _elemento_nodo(identificador: int, **etiquetas: str) -> dict[str, Any]:
    return {
        "type": "node",
        "id": identificador,
        "lat": 40.4,
        "lon": -3.7,
        "tags": etiquetas,
    }


def _cuadrado(lado: float, desplazamiento: float = 0.0) -> list[dict[str, float]]:
    """Vértices (lat, lon) de un cuadrado cerrado de `lado` grados desde `desplazamiento`."""
    esquinas = [(0, 0), (0, lado), (lado, lado), (lado, 0), (0, 0)]
    return [{"lat": lat + desplazamiento, "lon": lon + desplazamiento} for lat, lon in esquinas]


def test_centro_de_un_nodo_son_sus_propias_coordenadas():
    # Arrange
    elemento = _elemento_nodo(1)

    # Act
    centro = osm._centro(elemento)

    # Assert
    assert centro == (40.4, -3.7)


def test_centro_de_un_way_con_out_center_usa_el_centro_devuelto():
    # Arrange
    elemento = {"type": "way", "id": 2, "center": {"lat": 39.5, "lon": -0.4}}

    # Act
    centro = osm._centro(elemento)

    # Assert
    assert centro == (39.5, -0.4)


def test_centro_de_un_objeto_con_out_geom_es_el_punto_medio_de_sus_limites():
    # Arrange
    elemento = {
        "type": "way",
        "id": 3,
        "bounds": {"minlat": 40.0, "maxlat": 40.2, "minlon": -4.0, "maxlon": -3.8},
    }

    # Act
    centro = osm._centro(elemento)

    # Assert
    assert centro == pytest.approx((40.1, -3.9))


def test_fila_punto_incluye_las_etiquetas_pedidas_y_nulos_para_las_ausentes():
    # Arrange
    elemento = _elemento_nodo(7, voltage="400000;220000")

    # Act
    fila = osm._fila_punto(elemento, ETIQUETAS)

    # Assert
    assert fila == {
        "osm_id": 7,
        "tipo": "node",
        "lat": 40.4,
        "lon": -3.7,
        "voltage": "400000;220000",
        "name": None,
    }


def test_poligono_de_un_way_cerrado_tiene_su_area():
    # Arrange
    elemento = {"type": "way", "id": 4, "geometry": _cuadrado(2.0)}

    # Act
    geometria = osm._geometria(elemento)

    # Assert
    assert geometria is not None
    assert geometria.area == pytest.approx(4.0)


def test_way_con_menos_de_tres_vertices_no_tiene_geometria():
    # Arrange
    elemento = {"type": "way", "id": 5, "geometry": [{"lat": 0.0, "lon": 0.0}]}

    # Act
    geometria = osm._geometria(elemento)

    # Assert
    assert geometria is None


def test_relacion_une_tramos_del_exterior_y_descuenta_el_hueco():
    # Arrange: el exterior (cuadrado de 2°) va partido en dos tramos; el hueco mide 1°×1°
    tramo_a = [{"lat": 0.0, "lon": 0.0}, {"lat": 0.0, "lon": 2.0}, {"lat": 2.0, "lon": 2.0}]
    tramo_b = [{"lat": 2.0, "lon": 2.0}, {"lat": 2.0, "lon": 0.0}, {"lat": 0.0, "lon": 0.0}]
    exterior_a = {"type": "way", "role": "outer", "geometry": tramo_a}
    exterior_b = {"type": "way", "role": "outer", "geometry": tramo_b}
    hueco = {"type": "way", "role": "inner", "geometry": _cuadrado(1.0, desplazamiento=0.5)}
    elemento = {"type": "relation", "id": 6, "members": [exterior_a, exterior_b, hueco]}

    # Act
    geometria = osm._geometria(elemento)

    # Assert
    assert geometria is not None
    assert geometria.area == pytest.approx(3.0)


def test_relacion_sin_anillo_exterior_no_tiene_geometria():
    # Arrange
    elemento = {"type": "relation", "id": 8, "members": [{"type": "node", "role": "admin_centre"}]}

    # Act
    geometria = osm._geometria(elemento)

    # Assert
    assert geometria is None


def test_consultar_envia_la_consulta_por_post_al_primer_endpoint(
    mock_http: responses.RequestsMock, parametros: dict[str, Any], pausas: list[float]
):
    # Arrange
    primer_endpoint = parametros["endpoints"][0]
    mock_http.add(responses.POST, primer_endpoint, body=RESPUESTA_VACIA)

    # Act
    cuerpo = osm._consultar(osm._sesion_overpass(parametros["reintentos"]), "consulta", parametros)

    # Assert
    assert cuerpo == RESPUESTA_VACIA
    assert len(mock_http.calls) == 1
    assert mock_http.calls[0].request.body is not None
    assert "data=consulta" in mock_http.calls[0].request.body


def test_espera_la_pausa_configurada_antes_de_cada_consulta(
    mock_http: responses.RequestsMock, parametros: dict[str, Any], pausas: list[float]
):
    # Arrange
    mock_http.add(responses.POST, parametros["endpoints"][0], body=RESPUESTA_VACIA)
    mock_http.add(responses.POST, parametros["endpoints"][0], body=RESPUESTA_VACIA)

    # Act
    sesion = osm._sesion_overpass(parametros["reintentos"])
    osm._consultar(sesion, "uno", parametros)
    osm._consultar(sesion, "dos", parametros)

    # Assert
    assert pausas == [parametros["pausa_entre_consultas_segundos"]] * 2


def test_pasa_al_segundo_endpoint_si_el_primero_falla(
    mock_http: responses.RequestsMock, parametros: dict[str, Any], pausas: list[float]
):
    # Arrange
    primer, segundo = parametros["endpoints"][0], parametros["endpoints"][1]
    mock_http.add(responses.POST, primer, body=HTML_503, status=500)
    mock_http.add(responses.POST, segundo, body=RESPUESTA_VACIA)

    # Act
    cuerpo = osm._consultar(osm._sesion_overpass(parametros["reintentos"]), "c", parametros)

    # Assert
    assert cuerpo == RESPUESTA_VACIA
    assert [llamada.request.url for llamada in mock_http.calls] == [primer, segundo]


def test_lanza_error_overpass_si_ningun_endpoint_devuelve_datos_validos(
    mock_http: responses.RequestsMock, parametros: dict[str, Any], pausas: list[float]
):
    # Arrange: un 200 con HTML (página de saturación) no es un JSON válido
    for endpoint in parametros["endpoints"]:
        mock_http.add(responses.POST, endpoint, body=HTML_503)

    # Act / Assert
    with pytest.raises(osm.OverpassError):
        osm._consultar(osm._sesion_overpass(parametros["reintentos"]), "c", parametros)


def test_validar_respuesta_rechaza_errores_de_ejecucion_de_overpass():
    # Arrange
    cuerpo = json.dumps(
        {"elements": [], "remark": "runtime error: Query timed out in 'query' at line 1"}
    ).encode()

    # Act / Assert
    with pytest.raises(ValueError, match="error de ejecución"):
        osm._validar_respuesta(cuerpo)


def test_reintentos_de_overpass_incluyen_el_post(parametros: dict[str, Any]):
    # Arrange / Act
    politica = (
        osm._sesion_overpass(parametros["reintentos"])
        .get_adapter(parametros["endpoints"][0])
        .max_retries
    )

    # Assert
    assert isinstance(politica, Retry)
    assert "POST" in politica.allowed_methods


def test_tabular_puntos_escribe_parquet_con_coordenadas_y_etiquetas(
    tmp_path: Path,
):
    # Arrange
    origen = tmp_path / "subestaciones.json"
    origen.write_bytes(
        json.dumps({"elements": [_elemento_nodo(11, voltage="400000;220000")]}).encode()
    )
    destino = tmp_path / "subestaciones.parquet"

    # Act
    filas = osm._tabular_puntos(origen, destino, ETIQUETAS)

    # Assert
    tabla = pd.read_parquet(destino)
    assert filas == 1
    assert list(tabla.columns) == osm.COLUMNAS_PUNTO + ETIQUETAS
    assert tabla.loc[0, "voltage"] == "400000;220000"
    assert tabla.loc[0, "osm_id"] == 11


def test_tabular_suelo_conserva_una_vez_los_objetos_repetidos_entre_trozos(tmp_path: Path):
    # Arrange: el mismo way aparece en dos comunidades vecinas
    limites = {"minlat": 0.0, "maxlat": 1.0, "minlon": 0.0, "maxlon": 1.0}
    poligono = {
        "type": "way",
        "id": 21,
        "geometry": _cuadrado(1.0),
        "bounds": limites,
        "tags": {"name": "A"},
    }
    primer_trozo = tmp_path / "ES-AN.json"
    segundo_trozo = tmp_path / "ES-EX.json"
    primer_trozo.write_bytes(json.dumps({"elements": [poligono]}).encode())
    segundo_trozo.write_bytes(json.dumps({"elements": [poligono]}).encode())
    destino = tmp_path / "suelo_industrial.parquet"

    # Act
    filas = osm._tabular_suelo([primer_trozo, segundo_trozo], destino, ["name"])

    # Assert
    tabla = gpd.read_parquet(destino)
    assert filas == 1
    assert tabla.crs.to_string() == osm.CRS_GEOMETRIA
    assert tabla.geometry.iloc[0].area == pytest.approx(1.0)


def test_descargar_no_hace_peticiones_si_las_capas_ya_estan_en_bronze(
    mock_http: responses.RequestsMock, carpeta_osm: Path, parametros: dict[str, Any]
):
    # Arrange: sin respuestas registradas, cualquier petición fallaría
    carpeta_osm.mkdir(parents=True)
    for nombre in parametros["capas"]:
        if nombre == osm.NOMBRE_SUELO:
            continue
        (carpeta_osm / f"{nombre}.json").write_bytes(RESPUESTA_VACIA)
    (carpeta_osm / f"{osm.NOMBRE_SUELO}.json").write_bytes(RESPUESTA_VACIA)

    # Act
    resultado = osm.descargar()

    # Assert
    assert resultado == carpeta_osm
    assert len(mock_http.calls) == 0
    meta = json.loads((carpeta_osm / "_meta.json").read_text(encoding="utf-8"))
    assert meta["fuente"] == "osm"
    assert meta["filas"] == 0
    assert "ODbL" in meta["licencia"]


def test_suelo_industrial_se_pide_por_trozos_si_la_consulta_completa_falla(
    monkeypatch: pytest.MonkeyPatch, carpeta_osm: Path, parametros: dict[str, Any]
):
    # Arrange
    consulta_completa = parametros["capas"][osm.NOMBRE_SUELO]["consulta"]

    def consultar_simulado(_sesion: Any, consulta: str, _parametros: Any) -> bytes:
        if consulta == consulta_completa:
            raise osm.OverpassError("timeout simulado")
        return RESPUESTA_VACIA

    monkeypatch.setattr(osm, "_consultar", consultar_simulado)
    sesion = osm._sesion_overpass(parametros["reintentos"])

    # Act
    archivos = osm._descargar_suelo_industrial(sesion, parametros, forzar=False)

    # Assert
    codigos = parametros["capas"][osm.NOMBRE_SUELO]["trozos"]["codigos"]
    assert archivos == [osm._ruta_trozo(codigo) for codigo in codigos]
    assert all(archivo.exists() for archivo in archivos)
    assert not osm._ruta_json(osm.NOMBRE_SUELO).exists()


def test_configuracion_de_osm_define_las_cinco_capas_y_los_endpoints(
    parametros: dict[str, Any],
):
    # Arrange / Act
    capas = parametros["capas"]

    # Assert
    assert set(capas) == {
        "subestaciones",
        "salidas_autopista",
        "aeropuertos",
        "puertos",
        osm.NOMBRE_SUELO,
    }
    assert parametros["endpoints"][0].startswith("https://overpass")
    assert len(capas[osm.NOMBRE_SUELO]["trozos"]["codigos"]) == 19
