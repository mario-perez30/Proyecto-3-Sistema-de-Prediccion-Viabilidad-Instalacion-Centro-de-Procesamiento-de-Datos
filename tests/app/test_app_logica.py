"""Tests de la lógica del dashboard (sin streamlit)."""

from __future__ import annotations

import ast
from types import SimpleNamespace

import numpy as np
import pytest

from p3_planificacion_cpd import rutas
from p3_planificacion_cpd.app import logica
from p3_planificacion_cpd.app.formatos import fmt_eur, fmt_meur, fmt_num, fmt_pct
from p3_planificacion_cpd.app.logica import ColorearPor, ControlesPanel
from p3_planificacion_cpd.enums import Dimension, PresetTamano, Terreno

APP = rutas.RAIZ / "src" / "p3_planificacion_cpd" / "app"


def _tabla(datos, pesos=None, preset="empresa"):
    params = logica.parametros_desde_controles(logica.controles_de_preset(preset))
    notas = logica.calcular_notas(datos, pesos or logica.pesos_por_defecto())
    return logica.tabla_municipios(notas, logica.calcular_tabla_costes(datos, params)), params


def test_pesos_de_los_sliders_cambian_el_ranking(datos):
    solo_energia = {d.value: 0.0 for d in Dimension} | {"energia": 1.0}
    solo_renovables = {d.value: 0.0 for d in Dimension} | {"renovables": 1.0}

    mejor_energia = logica.calcular_notas(datos, solo_energia).sort_values("ranking").index[0]
    mejor_renovables = logica.calcular_notas(datos, solo_renovables).sort_values("ranking").index[0]

    assert mejor_energia == "01001"
    assert mejor_renovables == "03003"


def test_seleccion_por_codigo_devuelve_la_fila_correcta(datos):
    tabla, _ = _tabla(datos)

    fila = logica.seleccionar(tabla, "03003")

    assert fila["nombre"] == "Cádiz"
    assert logica.seleccionar(tabla, "99999") is None
    assert logica.seleccionar(tabla, None) is None


def test_codigo_de_seleccion_lee_el_objeto_del_clic():
    estado = SimpleNamespace(objects={"municipios": [{"properties": {"cod_ine": "28079"}}]})

    assert logica.codigo_de_seleccion(estado) == "28079"
    assert logica.codigo_de_seleccion({"objects": {"municipios": []}}) is None
    assert logica.codigo_de_seleccion(SimpleNamespace(objects={})) is None


def test_buscador_ignora_acentos_y_mayusculas(datos):
    tabla, _ = _tabla(datos)

    assert list(logica.buscar_municipios(tabla, "CADIZ").index) == ["03003"]
    assert list(logica.buscar_municipios(tabla, "alamo").index) == ["01001"]
    assert logica.buscar_municipios(tabla, "  ").empty


def test_top_n_ordena_por_ranking(datos):
    tabla, _ = _tabla(datos)

    top = logica.top_n(tabla, 2)

    assert list(top["ranking"]) == sorted(top["ranking"])
    assert len(top) == 2


@pytest.mark.parametrize(
    ("valor", "decimales", "esperado"),
    [(1234567.891, 2, "1.234.567,89"), (0.5, 1, "0,5"), (1000, 0, "1.000"), (float("nan"), 1, "—")],
)
def test_formato_numerico_espanol(valor, decimales, esperado):
    assert fmt_num(valor, decimales) == esperado


def test_formatos_de_unidades():
    assert fmt_meur(12_345_678) == "12,3 M€"
    assert fmt_eur(1234.6) == "1.235 €"
    assert fmt_pct(0.1234) == "12,3 %"
    assert fmt_meur(None) == "—"


def test_parametros_desde_controles_con_compra_y_alquiler():
    base = logica.controles_de_preset(PresetTamano.EMPRESA)

    compra = logica.parametros_desde_controles(base)
    alquiler = logica.parametros_desde_controles(
        ControlesPanel(**{**base.__dict__, "terreno": "alquiler", "pue_objetivo": 1.25})
    )

    assert compra.terreno == Terreno.COMPRA
    assert alquiler.terreno == Terreno.ALQUILER
    assert alquiler.pue_objetivo == 1.25
    assert compra.uso == pytest.approx(0.7)


@pytest.mark.parametrize("preset", list(PresetTamano))
def test_presets_rellenan_los_controles(preset):
    valores = logica.valores_de_preset(preset)
    params = logica.parametros_desde_controles(logica.controles_de_preset(preset))

    assert params.potencia_it_mw == valores["potencia_it_mw"]
    assert params.tier.value == valores["tier"]
    assert params.uso == pytest.approx(valores["uso_pct"] / 100)


def test_parametros_invalidos_lanzan_error():
    base = logica.controles_de_preset("edge")

    with pytest.raises(ValueError, match="potencia"):
        logica.parametros_desde_controles(ControlesPanel(**{**base.__dict__, "potencia_it_mw": 0}))


def test_crisis_solo_se_pasa_si_el_campo_existe():
    base = logica.controles_de_preset("edge")
    controles = ControlesPanel(**{**base.__dict__, "escenario_crisis": True})

    params = logica.parametros_desde_controles(controles)

    esperado = True if logica.crisis_disponible() else None
    assert getattr(params, "escenario_crisis", None) is esperado


def test_colores_van_de_claro_a_oscuro_y_nan_es_gris():
    rampa = ((255, 255, 255), (0, 0, 0))

    rgba = logica.colores_rgba(np.array([1.0, 10.0, np.nan]), rampa, 1.0, 10.0)

    assert tuple(rgba[0][:3]) == (255, 255, 255)
    assert tuple(rgba[1][:3]) == (0, 0, 0)
    assert rgba[2][0] == 200


def test_ficha_incluye_indicadores_legibles_y_rangos(datos):
    tabla, params = _tabla(datos)

    ficha = logica.construir_ficha(tabla, datos.indicadores, "01001")
    serie = logica.serie_opex_con_bandas(datos, params, "01001")

    assert "Subestación 220 kV a 3,1 km" in ficha.indicadores["energia"]
    assert ficha.capex.bajo <= ficha.capex.central <= ficha.capex.alto
    assert ficha.roi is None
    assert len(serie) == params.vida_util_anios
    assert (serie["opex_bajo"] <= serie["opex_total"]).all()
    assert (serie["opex_total"] <= serie["opex_alto"]).all()


def test_roi_aparece_con_ingreso(datos):
    base = logica.controles_de_preset("empresa")
    params = logica.parametros_desde_controles(
        ControlesPanel(**{**base.__dict__, "ingreso_eur_kw_mes": 150.0})
    )
    notas = logica.calcular_notas(datos, logica.pesos_por_defecto())
    tabla = logica.tabla_municipios(notas, logica.calcular_tabla_costes(datos, params))

    assert logica.construir_ficha(tabla, datos.indicadores, "01001").roi is not None


def test_capa_de_costes_usa_escala_por_percentiles(datos):
    tabla, _ = _tabla(datos)

    capa = logica.definir_capa(tabla, ColorearPor.CAPEX)

    assert not capa.es_nota
    assert capa.minimo <= capa.maximo


def test_la_capa_de_la_app_no_escribe_en_data():
    prohibidos = {"to_parquet", "to_csv", "to_file", "write_text", "write_bytes", "dump"}
    for ruta in APP.glob("*.py"):
        arbol = ast.parse(ruta.read_text(encoding="utf-8"))
        for nodo in ast.walk(arbol):
            if isinstance(nodo, ast.Call) and isinstance(nodo.func, ast.Attribute):
                assert nodo.func.attr not in prohibidos, f"{ruta.name}: {nodo.func.attr}"
            if isinstance(nodo, ast.Call) and getattr(nodo.func, "id", "") == "open":
                modo = [a.value for a in nodo.args[1:2] if isinstance(a, ast.Constant)]
                assert not any("w" in m or "a" in m for m in modo), f"{ruta.name}: open escribe"


def test_especificacion_del_mapa_es_json_compacto_con_la_capa_pickable():
    import json

    from p3_planificacion_cpd.app import ajustes, mapa

    feature = {
        "type": "Feature",
        "geometry": {"type": "Polygon", "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 0]]]},
        "properties": {"cod_ine": "1", "nombre": "x", "texto": "t", "color": [1, 2, 3, 4]},
    }

    texto = mapa.especificacion_json([feature], "Canarias")
    capa = json.loads(texto)["layers"][0]

    assert "\n" not in texto
    assert capa["id"] == ajustes.ID_CAPA_MAPA
    assert capa["pickable"] is True
    assert mapa.DeckSerializado(texto).to_json() == texto
