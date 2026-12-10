"""Tests de la incertidumbre de M2: Monte Carlo y sensibilidad (datos sintéticos)."""

from __future__ import annotations

import numpy as np
import pytest

from cpd.costes import ConfiguracionCPD, incertidumbre


def _cfg(**cambios) -> ConfiguracionCPD:
    return ConfiguracionCPD.crear(10, "III", "aire", factor_carga=0.5, **cambios)


def test_la_trayectoria_coincide_con_las_bandas_de_mario_en_z_igual_a_1645():
    precios = {
        "central": np.array([60.0, 60.0]),
        "bajo": np.array([40.0, 30.0]),
        "alto": np.array([100.0, 90.0]),
    }

    assert incertidumbre.trayectoria_precio(precios, 0.0).tolist() == [60.0, 60.0]
    np.testing.assert_allclose(
        incertidumbre.trayectoria_precio(precios, incertidumbre.Z_90), [100, 90]
    )
    np.testing.assert_allclose(
        incertidumbre.trayectoria_precio(precios, -incertidumbre.Z_90), [40, 30]
    )
    assert (incertidumbre.trayectoria_precio(precios, -10.0) >= 0).all()  # nunca negativo


def test_la_simulacion_es_reproducible_con_la_misma_semilla(municipios, supuestos, prevision):
    datos = municipios(n=2)

    a = incertidumbre.percentiles(datos, _cfg(), prevision, 50, semilla=7, supuestos=supuestos)
    b = incertidumbre.percentiles(datos, _cfg(), prevision, 50, semilla=7, supuestos=supuestos)
    c = incertidumbre.percentiles(datos, _cfg(), prevision, 50, semilla=8, supuestos=supuestos)

    assert a.equals(b)
    assert not a.equals(c)


def test_los_percentiles_estan_ordenados(municipios, supuestos, prevision):
    p = incertidumbre.percentiles(municipios(n=4), _cfg(), prevision, 100, supuestos=supuestos)

    for magnitud in incertidumbre.MAGNITUDES:
        assert (p[f"{magnitud}_p05"] <= p[f"{magnitud}_p50"]).all()
        assert (p[f"{magnitud}_p50"] <= p[f"{magnitud}_p95"]).all()


def test_la_simulacion_necesita_al_menos_una_muestra(municipios, supuestos, prevision):
    with pytest.raises(ValueError):
        incertidumbre.simular(municipios(), _cfg(), prevision, 0, supuestos=supuestos)


def test_la_sensibilidad_incluye_cada_supuesto_y_el_precio_ordenados(
    municipios, supuestos, prevision
):
    tabla = incertidumbre.sensibilidad(municipios(n=3), _cfg(), prevision, supuestos=supuestos)

    assert set(tabla["supuesto"]) == {*incertidumbre.INCERTIDUMBRES, "precio_electrico"}
    assert tabla["oscilacion"].is_monotonic_decreasing
    fila = tabla.set_index("supuesto").loc["coste_mw_base_eur"]
    assert fila["extremo_bajo"] < fila["central"] < fila["extremo_alto"]
