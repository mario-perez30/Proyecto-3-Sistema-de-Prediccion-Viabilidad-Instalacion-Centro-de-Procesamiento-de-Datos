from datetime import date

import pandas as pd
import pytest

from conftest import respuesta_ree
from cpd.etl import renovables
from cpd.etl.ree_client import REEError


def _respuesta(renovable: float, no_renovable: float) -> dict:
    inicio = "2025-01-01T00:00:00.000+01:00"
    return respuesta_ree(
        {"Renovable": [(inicio, renovable)], "No renovable": [(inicio, no_renovable)]}
    )


class ClienteFalso:
    """75 % renovable en todas partes salvo Ceuta (2025 vacío) y Melilla (siempre error)."""

    def consultar(self, recurso, inicio, fin, time_trunc, parametros, clave):
        assert recurso == renovables.RECURSO and time_trunc == "year"
        assert inicio == date(inicio.year, 1, 1) and fin == date(inicio.year, 12, 31)
        if clave.startswith("ML"):
            raise REEError("sin datos")
        if clave == "CE_2025":
            return {"included": []}
        return _respuesta(75.0, 25.0)


def test_pct_renovable_es_una_fraccion_0_1():
    assert renovables.pct_renovable_anual(_respuesta(75.0, 25.0)) == pytest.approx(0.75)


def test_pct_renovable_falla_si_falta_una_serie():
    respuesta = respuesta_ree({"Renovable": [("2025-01-01T00:00:00.000+01:00", 1.0)]})
    with pytest.raises(ValueError, match="No renovable"):
        renovables.pct_renovable_anual(respuesta)


def test_hay_un_ambito_por_cada_comunidad():
    assert sorted(renovables.AMBITOS_REE) == sorted(renovables.codigos_ccaa())
    assert len(renovables.codigos_ccaa()) == 19


def test_descargar_omite_los_errores_y_ultimo_anio_usa_el_mas_reciente():
    tabla = renovables.descargar_renovables(ClienteFalso(), [2024, 2025])

    assert "ML" not in set(tabla["codigo_ccaa"])
    ultimo = renovables.ultimo_anio(tabla).set_index("codigo_ccaa")
    assert ultimo.loc["AN", "anio"] == 2025
    assert ultimo.loc["CE", "anio"] == 2024  # 2025 sin series: sirve el año anterior


def test_ejecutar_falla_si_una_comunidad_no_tiene_ningun_dato(tmp_path, monkeypatch):
    monkeypatch.setattr(renovables.config, "PROCESSED_DIR", tmp_path)
    monkeypatch.setattr(renovables.config, "asegurar_directorios", lambda: None)
    with pytest.raises(RuntimeError, match="ML"):
        renovables.ejecutar(ClienteFalso())


def test_ejecutar_escribe_una_fila_por_comunidad(tmp_path, monkeypatch):
    monkeypatch.setattr(renovables.config, "PROCESSED_DIR", tmp_path)
    monkeypatch.setattr(renovables.config, "asegurar_directorios", lambda: None)

    class Completo:
        def consultar(self, *args, **kwargs):
            return _respuesta(30.0, 70.0)

    resumen = renovables.ejecutar(Completo())

    tabla = pd.read_parquet(tmp_path / "renovables_ccaa.parquet")
    assert list(tabla.columns) == ["codigo_ccaa", "anio", "pct_renovable"]
    assert len(tabla) == resumen.ccaa == 19
    assert tabla["pct_renovable"].sub(0.3).abs().lt(1e-9).all()
