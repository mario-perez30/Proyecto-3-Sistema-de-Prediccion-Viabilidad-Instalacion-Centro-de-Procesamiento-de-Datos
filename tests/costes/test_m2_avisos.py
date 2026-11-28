"""Tests de los avisos de encaje en sus umbrales."""

from __future__ import annotations

from p3_planificacion_cpd.costes.avisos import (
    AVISO_CONEXION,
    AVISO_HIDRICO,
    AVISO_SISMICO,
    avisos_encaje,
)
from p3_planificacion_cpd.costes.parametros import ParametrosCPD


def _params(**cambios: object) -> ParametrosCPD:
    base: dict[str, object] = dict(
        potencia_it_mw=50,
        tier="III",
        refrigeracion="aire",
        uso=0.5,
        vida_util_anios=3,
        terreno="compra",
    )
    base.update(cambios)
    return ParametrosCPD(**base)  # type: ignore[arg-type]


def test_conexion_costosa_en_el_umbral_de_potencia_y_distancia(municipios, supuestos):
    datos = municipios(n=3, dist_subestacion_220kv_km=[30.0, 30.1, 100.0])

    avisos = avisos_encaje(datos, _params(), supuestos)

    assert [AVISO_CONEXION in a for a in avisos] == [False, True, True]


def test_conexion_costosa_no_salta_por_debajo_de_50_mw(municipios, supuestos):
    datos = municipios(dist_subestacion_220kv_km=100.0)
    assert AVISO_CONEXION not in avisos_encaje(datos, _params(potencia_it_mw=49.9), supuestos)[0]


def test_riesgo_hidrico_solo_con_refrigeracion_evaporativa_o_adiabatica(municipios, supuestos):
    datos = municipios(n=2, estres_hidrico_score=[3.99, 4.0])

    evaporativa = avisos_encaje(datos, _params(refrigeracion="evaporativa"), supuestos)
    adiabatica = avisos_encaje(datos, _params(refrigeracion="adiabatica"), supuestos)
    aire = avisos_encaje(datos, _params(refrigeracion="aire"), supuestos)

    assert [AVISO_HIDRICO in a for a in evaporativa] == [False, True]
    assert [AVISO_HIDRICO in a for a in adiabatica] == [False, True]
    assert all(AVISO_HIDRICO not in a for a in aire)


def test_refuerzo_sismico_desde_0_16_g(municipios, supuestos):
    datos = municipios(n=2, sismicidad_ab_g=[0.159, 0.16])

    avisos = avisos_encaje(datos, _params(), supuestos)

    assert [AVISO_SISMICO in a for a in avisos] == [False, True]


def test_sin_riesgos_devuelve_listas_vacias(municipios, supuestos):
    avisos = avisos_encaje(municipios(n=2), _params(), supuestos)
    assert list(avisos) == [[], []]
    assert list(avisos.index) == [0, 1]


def test_un_municipio_puede_acumular_varios_avisos(municipios, supuestos):
    datos = municipios(
        dist_subestacion_220kv_km=80.0, estres_hidrico_score=5.0, sismicidad_ab_g=0.2
    )
    avisos = avisos_encaje(datos, _params(refrigeracion="evaporativa"), supuestos)
    assert sorted(avisos[0]) == sorted([AVISO_CONEXION, AVISO_HIDRICO, AVISO_SISMICO])
