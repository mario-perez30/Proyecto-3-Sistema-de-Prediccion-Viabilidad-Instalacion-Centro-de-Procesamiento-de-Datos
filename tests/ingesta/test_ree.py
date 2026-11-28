"""Tests de la ingesta de Red Eléctrica (REData) con respuestas simuladas.

Solo el test marcado `red` usa la red real.
"""

import json
import math
import re
from datetime import date, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

import pandas as pd
import pytest
import responses

from p3_planificacion_cpd import rutas
from p3_planificacion_cpd.ingesta import ree
from p3_planificacion_cpd.ingesta.http import crear_sesion

HOY = date(2026, 11, 28)
INICIO_SIMULADO = "2024-01-01"
PATRON_REE = re.compile(r"https://apidatos\.ree\.es/.*")
TOTAL_CCAA = 19
ANIOS_RENOVABLE = 3


def _config_simulada() -> dict[str, Any]:
    """Configuración real con un histórico corto y sin pausas, para que los tests sean rápidos."""
    return {
        **ree._configuracion(),
        "inicio_historico": INICIO_SIMULADO,
        "pausa_entre_peticiones_segundos": 0,
    }


def _serie(titulo: str, valores: list[tuple[str, float]]) -> dict[str, Any]:
    """Serie de la respuesta de REData con su título y sus valores."""
    return {
        "type": titulo,
        "attributes": {
            "title": titulo,
            "values": [
                {"value": valor, "percentage": 1.0, "datetime": fecha} for fecha, valor in valores
            ],
        },
    }


def _cuerpo_renovable(anio: int) -> dict[str, Any]:
    """Respuesta anual: 600 MWh renovables y 400 no renovables."""
    instante = f"{anio}-01-01T00:00:00.000+01:00"
    return {
        "data": {"id": "gen2"},
        "included": [
            _serie(ree.TITULO_RENOVABLE, [(instante, 600.0)]),
            _serie(ree.TITULO_NO_RENOVABLE, [(instante, 400.0)]),
        ],
    }


def _cuerpo_precios(inicio: date, fin: date) -> dict[str, Any]:
    """Respuesta horaria con PVPC (valor = hora) y precio spot (valor = 100 + hora)."""
    pvpc: list[tuple[str, float]] = []
    spot: list[tuple[str, float]] = []
    for dia in _dias(inicio, fin):
        for hora in range(24):
            instante = f"{dia.isoformat()}T{hora:02d}:00:00.000+01:00"
            pvpc.append((instante, float(hora)))
            spot.append((instante, 100.0 + hora))
    return {
        "data": {"id": "precios"},
        "included": [_serie("PVPC", pvpc), _serie("Precio mercado spot", spot)],
    }


def _cuerpo_demanda(inicio: date, fin: date) -> dict[str, Any]:
    """Respuesta diaria con 1000 MWh cada día."""
    valores = [(f"{dia.isoformat()}T00:00:00.000+02:00", 1000.0) for dia in _dias(inicio, fin)]
    return {"data": {"id": "dem1"}, "included": [_serie(ree.TITULO_DEMANDA, valores)]}


def _dias(inicio: date, fin: date) -> list[date]:
    """Días entre dos fechas, ambas incluidas."""
    return [inicio + timedelta(days=i) for i in range((fin - inicio).days + 1)]


def _fechas_de(url: str) -> tuple[date, date]:
    """Fechas de inicio y fin de los parámetros `start_date` y `end_date` de una URL."""
    consulta = parse_qs(urlparse(url).query)
    return date.fromisoformat(consulta["start_date"][0][:10]), date.fromisoformat(
        consulta["end_date"][0][:10]
    )


def _cuerpo_para(url: str) -> dict[str, Any]:
    """Respuesta simulada que corresponde a la URL del widget pedido."""
    inicio, fin = _fechas_de(url)
    if "evolucion-renovable-no-renovable" in url:
        return _cuerpo_renovable(inicio.year)
    if "precios-mercados-tiempo-real" in url:
        return _cuerpo_precios(inicio, fin)
    return _cuerpo_demanda(inicio, fin)


def _crear_respuesta(fallar: frozenset[str] = frozenset()) -> Any:
    """Callback de `responses`; devuelve 400 para los meses (AAAA-MM) de `fallar`."""

    def responder(request: Any) -> tuple[int, dict[str, str], str]:
        inicio, _ = _fechas_de(request.url)
        if inicio.strftime("%Y-%m") in fallar:
            return 400, {}, json.dumps({"errors": [{"status": "400"}]})
        return 200, {"Content-Type": "application/json"}, json.dumps(_cuerpo_para(request.url))

    return responder


@pytest.fixture
def bronze_temporal(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Carpeta bronze de REE dentro de un directorio temporal."""
    monkeypatch.setattr(rutas, "BRONZE", tmp_path / "bronze")
    return ree._carpeta_fuente()


def _ejecutar_simulado(carpeta: Path, fallar: frozenset[str] = frozenset()) -> list[str]:
    """Ejecuta la ingesta contra la API simulada y devuelve las URLs pedidas."""
    with responses.RequestsMock(assert_all_requests_are_fired=False) as simulador:
        simulador.add_callback(responses.GET, PATRON_REE, callback=_crear_respuesta(fallar))
        ree._ejecutar(carpeta, _config_simulada(), HOY, forzar=False)
        return [llamada.request.url for llamada in simulador.calls]


def _peticiones_por_tabla(tabla: str) -> list[ree.Peticion]:
    """Peticiones de un widget con la configuración simulada y la fecha de referencia."""
    return [p for p in ree.planificar_peticiones(_config_simulada(), HOY) if p.tabla == tabla]


def test_renovable_pide_los_ultimos_tres_anios_cerrados_de_cada_ccaa():
    # Arrange / Act
    renovables = _peticiones_por_tabla(ree.CLAVE_RENOVABLE)

    # Assert
    assert len(renovables) == TOTAL_CCAA * ANIOS_RENOVABLE
    assert {p.periodo for p in renovables} == {"2023", "2024", "2025"}
    assert not any(p.volatil for p in renovables)


def test_precios_piden_un_mes_por_peticion_y_marcan_el_mes_en_curso_como_volatil():
    # Arrange / Act
    precios = _peticiones_por_tabla(ree.CLAVE_PRECIOS)

    # Assert
    assert precios[0].periodo == "2024-01"
    assert precios[-1].periodo == "2026-11"
    assert precios[-1].volatil
    assert not precios[-2].volatil
    assert "end_date=2026-11-28T23:59" in precios[-1].url


def test_demanda_peninsular_usa_el_sistema_electrico_peninsular():
    # Arrange / Act
    demanda = _peticiones_por_tabla(ree.CLAVE_DEMANDA)

    # Assert
    assert [p.periodo for p in demanda] == ["2024", "2025", "2026"]
    assert "geo_limit=peninsular&geo_ids=8741" in demanda[0].url
    assert demanda[-1].volatil


def test_ceuta_se_pide_por_su_sistema_electrico():
    # Arrange / Act
    renovables = _peticiones_por_tabla(ree.CLAVE_RENOVABLE)
    ceuta = next(p for p in renovables if p.ambito and p.ambito.cod == "18")

    # Assert
    assert "geo_limit=ceuta&geo_ids=8744" in ceuta.url
    assert ceuta.destino.name == "18_2023.json"


def test_fila_renovable_calcula_el_porcentaje_sobre_el_total():
    # Arrange
    ambito = ree.AmbitoCcaa(cod="01", nombre="Andalucía", geo_limit="ccaa", geo_id=4)

    # Act
    fila = ree._fila_renovable(ambito, "2023", _cuerpo_renovable(2023))

    # Assert
    assert fila["cod_ccaa"] == "01"
    assert fila["anio"] == 2023
    assert fila["total_mwh"] == pytest.approx(1000.0)
    assert fila["pct_renovable"] == pytest.approx(60.0)


def test_fila_renovable_con_total_cero_da_nan():
    # Arrange
    ambito = ree.AmbitoCcaa(cod="18", nombre="Ceuta", geo_limit="ceuta", geo_id=8744)
    respuesta = {
        "included": [
            _serie(ree.TITULO_RENOVABLE, [("2023-01-01T00:00:00.000+01:00", 0.0)]),
            _serie(ree.TITULO_NO_RENOVABLE, [("2023-01-01T00:00:00.000+01:00", 0.0)]),
        ]
    }

    # Act
    fila = ree._fila_renovable(ambito, "2023", respuesta)

    # Assert
    assert math.isnan(fila["pct_renovable"])


def test_precios_se_agregan_a_media_diaria_por_tipo(tmp_path: Path):
    # Arrange
    destino = tmp_path / "2024-01.json"
    destino.write_text(
        json.dumps(_cuerpo_precios(date(2024, 1, 1), date(2024, 1, 2))), encoding="utf-8"
    )
    peticion = ree.Peticion(
        tabla=ree.CLAVE_PRECIOS,
        periodo="2024-01",
        url="",
        destino=destino,
        volatil=False,
    )

    # Act
    tabla = ree._tabla_precios([peticion])

    # Assert
    assert len(tabla) == 4
    assert set(tabla["tipo_precio"]) == {"PVPC", "Precio mercado spot"}
    assert (tabla["intervalos"] == 24).all()
    pvpc_dia_1 = tabla[(tabla["tipo_precio"] == "PVPC") & (tabla["fecha"] == "2024-01-01")]
    assert pvpc_dia_1["precio_eur_mwh"].iloc[0] == pytest.approx(11.5)


def test_demanda_devuelve_fecha_y_mwh_por_dia(tmp_path: Path):
    # Arrange
    destino = tmp_path / "2024.json"
    destino.write_text(
        json.dumps(_cuerpo_demanda(date(2024, 1, 1), date(2024, 1, 2))), encoding="utf-8"
    )
    peticion = ree.Peticion(
        tabla=ree.CLAVE_DEMANDA, periodo="2024", url="", destino=destino, volatil=False
    )

    # Act
    tabla = ree._tabla_demanda([peticion])

    # Assert
    assert len(tabla) == 2
    assert pd.api.types.is_datetime64_any_dtype(tabla["fecha"])
    assert (tabla["demanda_mwh"] == 1000.0).all()


def test_respuesta_de_error_sin_series_se_rechaza(tmp_path: Path):
    # Arrange
    ruta = tmp_path / "error.json"
    ruta.write_text(json.dumps({"errors": [{"status": "400"}]}), encoding="utf-8")

    # Act / Assert
    with pytest.raises(ree.RespuestaREEError):
        ree._leer_respuesta(ruta)


def test_primera_ejecucion_escribe_tres_tablas_y_meta(bronze_temporal: Path):
    # Arrange / Act
    _ejecutar_simulado(bronze_temporal)

    # Assert
    renovable = pd.read_parquet(bronze_temporal / "renovable_ccaa.parquet")
    precios = pd.read_parquet(bronze_temporal / "precios_diarios.parquet")
    demanda = pd.read_parquet(bronze_temporal / "demanda_diaria.parquet")
    assert len(renovable) == TOTAL_CCAA * ANIOS_RENOVABLE
    assert renovable["cod_ccaa"].iloc[0] == "01"
    assert len(demanda) == len(_dias(date(2024, 1, 1), HOY))
    meta = json.loads((bronze_temporal / "_meta.json").read_text(encoding="utf-8"))
    assert meta["fuente"] == "ree"
    assert meta["filas"] == len(renovable) + len(precios) + len(demanda)
    assert meta["descripcion"].endswith("Periodos sin datos en la API: ninguno.")


def test_segunda_ejecucion_solo_vuelve_a_pedir_los_periodos_en_curso(bronze_temporal: Path):
    # Arrange
    _ejecutar_simulado(bronze_temporal)

    # Act
    urls = _ejecutar_simulado(bronze_temporal)

    # Assert
    assert len(urls) == 2
    assert all("2026" in url for url in urls)


def test_periodo_fallido_queda_como_hueco_y_se_reintenta_en_la_siguiente_ejecucion(
    bronze_temporal: Path,
):
    # Arrange
    fallidos = frozenset({"2024-03"})

    # Act
    _ejecutar_simulado(bronze_temporal, fallar=fallidos)

    # Assert
    meta = json.loads((bronze_temporal / "_meta.json").read_text(encoding="utf-8"))
    assert "precios 2024-03" in meta["descripcion"]
    precios = pd.read_parquet(bronze_temporal / "precios_diarios.parquet")
    assert not precios["fecha"].between("2024-03-01", "2024-03-31").any()

    # Act: segunda ejecución sin fallos
    urls = _ejecutar_simulado(bronze_temporal)

    # Assert: reintenta el mes fallido y los dos periodos en curso
    assert len(urls) == 3
    assert any("start_date=2024-03-01" in url for url in urls)


@pytest.mark.red
def test_api_real_devuelve_series_de_renovable_para_andalucia():
    # Arrange
    peticion = _peticiones_por_tabla(ree.CLAVE_RENOVABLE)[0]

    # Act
    with crear_sesion() as sesion:
        respuesta = sesion.get(peticion.url, timeout=60)

    # Assert
    assert respuesta.status_code == 200
    titulos = {item["attributes"]["title"] for item in respuesta.json()["included"]}
    assert {ree.TITULO_RENOVABLE, ree.TITULO_NO_RENOVABLE} <= titulos
