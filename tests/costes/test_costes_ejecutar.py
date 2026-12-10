"""Tests del punto de entrada: CSV por preset, resumen serializable y validación."""

from __future__ import annotations

import json

import pandas as pd
import pytest

from cpd.costes import ejecucion as modulo
from cpd.costes.configuracion import ConfiguracionCPD
from cpd.costes.tipos import PresetTamano


@pytest.fixture
def indicadores(municipios) -> pd.DataFrame:
    datos = municipios(n=5, dist_subestacion_220kv_km=[1, 5, 10, 20, 90.0])
    datos["nombre"] = list("abcde")
    return datos


def test_ejecutar_escribe_un_csv_por_preset_y_el_resumen(tmp_path, indicadores, prevision):
    resumen = modulo.ejecutar(indicadores, tmp_path, prevision=prevision)

    for preset in PresetTamano:
        leido = pd.read_csv(tmp_path / f"costes_{preset.value}.csv", dtype={"codigo_ine": str})
        assert len(leido) == 5
        assert {"codigo_ine", "capex_total", "opex_anio1", "avisos"} <= set(leido.columns)
    escrito = json.loads((tmp_path / "resumen.json").read_text(encoding="utf-8"))
    assert set(escrito["presets"]) == {p.value for p in PresetTamano}
    assert escrito["municipios"] == 5
    assert resumen.carpeta == tmp_path


def test_ejecutar_no_escribe_la_serie_completa_de_opex(tmp_path, indicadores, prevision):
    modulo.ejecutar(indicadores, tmp_path, prevision=prevision)
    assert not list(tmp_path.glob("*serie*"))


def test_el_resumen_trae_extremos_estadisticos_y_la_fuente_del_precio(
    tmp_path, indicadores, prevision
):
    modulo.ejecutar(indicadores, tmp_path, prevision=prevision)

    preset = json.loads((tmp_path / "resumen.json").read_text(encoding="utf-8"))["presets"][
        "empresa"
    ]
    assert preset["capex_total"]["minimo"] <= preset["capex_total"]["mediana"]
    assert preset["capex_total"]["mediana"] <= preset["capex_total"]["maximo"]
    assert preset["extremos"]["capex_minimo"]["nombre"] == "a"
    assert preset["extremos"]["capex_maximo"]["nombre"] == "e"
    assert preset["derivados"]["racks"] > 0
    assert preset["efecto_crisis"]["incremento_pct"] > 0


def test_resumir_preset_es_serializable(indicadores, supuestos, prevision):
    cfg = ConfiguracionCPD.desde_preset("empresa", vida_util_anios=3)
    tabla = modulo.calcular_preset(indicadores, cfg, prevision, supuestos)

    json.dumps(modulo.resumir_preset(tabla, indicadores, cfg, supuestos))


def test_dentro_de_rango_compara_en_millones_de_euros():
    assert modulo.dentro_de_rango(800e6, (600, 1200))
    assert not modulo.dentro_de_rango(1300e6, (600, 1200))


def test_efecto_crisis_compara_el_opex_del_anio_1_mediano(indicadores, supuestos, prevision):
    cfg = ConfiguracionCPD.desde_preset("empresa", vida_util_anios=3)

    efecto = modulo.efecto_crisis(indicadores, cfg, prevision, supuestos)

    assert efecto["opex_anio1_mediano"] < efecto["opex_anio1_crisis_mediano"]
    assert efecto["precio_crisis_eur_mwh"] == supuestos.precio_crisis_eur_mwh
    json.dumps(efecto)
