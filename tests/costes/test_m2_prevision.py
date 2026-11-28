"""Tests de la lectura de la previsión de precio de M3 y del precio plano de reserva."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from p3_planificacion_cpd.costes.prevision import cargar_prevision, precios_por_escenario


def test_lee_el_parquet_de_m3_cuando_existe(tmp_path, prevision, supuestos):
    ruta = tmp_path / "prevision.parquet"
    prevision.to_parquet(ruta, index=False)

    leida = cargar_prevision(supuestos, ruta)

    pd.testing.assert_frame_equal(leida.reset_index(drop=True), prevision)


def test_si_falta_el_fichero_usa_precio_plano_con_aviso(tmp_path, supuestos):
    with pytest.warns(UserWarning, match="precio plano"):
        plana = cargar_prevision(supuestos, tmp_path / "no_existe.parquet")

    assert len(plana) == 15
    assert plana["anio"].iloc[0] == 2027
    assert plana["anio"].iloc[-1] == 2041
    assert (plana["precio_central_eur_mwh"] == 50).all()
    assert (plana["precio_bajo_eur_mwh"] == 40).all()
    assert (plana["precio_alto_eur_mwh"] == 60).all()


def test_columnas_ausentes_en_el_parquet_fallan_con_su_nombre(tmp_path, prevision, supuestos):
    ruta = tmp_path / "mala.parquet"
    prevision.drop(columns=["precio_alto_eur_mwh"]).to_parquet(ruta, index=False)

    with pytest.raises(ValueError, match="precio_alto_eur_mwh"):
        cargar_prevision(supuestos, ruta)


def test_precios_por_escenario_en_orden_de_anio(prevision):
    desordenada = prevision.iloc[::-1]

    precios = precios_por_escenario(desordenada, 3)

    assert precios["central"] == pytest.approx([50, 60, 70])
    assert precios["bajo"] == pytest.approx([40, 50, 60])
    assert precios["alto"] == pytest.approx([60, 70, 80])


def test_si_la_vida_util_supera_la_prevision_se_repite_el_ultimo_precio(prevision):
    precios = precios_por_escenario(prevision, 5)
    assert precios["central"] == pytest.approx([50, 60, 70, 70, 70])


def test_si_la_vida_util_es_menor_se_recorta(prevision):
    assert len(precios_por_escenario(prevision, 2)["central"]) == 2
    assert isinstance(precios_por_escenario(prevision, 2)["central"], np.ndarray)
