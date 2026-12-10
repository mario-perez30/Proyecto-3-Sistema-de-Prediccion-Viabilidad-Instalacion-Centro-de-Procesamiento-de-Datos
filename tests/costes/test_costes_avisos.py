"""Tests de los avisos de encaje en sus umbrales."""

from __future__ import annotations

from cpd.costes.avisos import AVISO_CONEXION, AVISO_HIDRICO, AVISO_SISMICO, avisos_encaje
from cpd.costes.configuracion import ConfiguracionCPD


def _cfg(**cambios: object) -> ConfiguracionCPD:
    base: dict[str, object] = dict(
        potencia_it_mw=50, tier="III", refrigeracion="aire", factor_carga=0.5, pue=1.5
    )
    base.update(cambios)
    return ConfiguracionCPD.crear(**base)  # type: ignore[arg-type]


def test_conexion_costosa_en_el_umbral_de_potencia_y_distancia(municipios, supuestos):
    datos = municipios(n=3, dist_subestacion_220kv_km=[30.0, 30.1, 100.0])

    avisos = avisos_encaje(datos, _cfg(), supuestos)

    assert [AVISO_CONEXION in a for a in avisos] == [False, True, True]


def test_conexion_costosa_no_salta_por_debajo_de_50_mw(municipios, supuestos):
    datos = municipios(dist_subestacion_220kv_km=100.0)
    assert AVISO_CONEXION not in avisos_encaje(datos, _cfg(potencia_it_mw=49.9), supuestos)[0]


def test_riesgo_hidrico_solo_con_refrigeracion_evaporativa_o_adiabatica(municipios, supuestos):
    datos = municipios(n=2, estres_hidrico_score=[3.99, 4.0])

    evaporativa = avisos_encaje(datos, _cfg(refrigeracion="evaporativa"), supuestos)
    adiabatica = avisos_encaje(datos, _cfg(refrigeracion="adiabatica"), supuestos)
    aire = avisos_encaje(datos, _cfg(refrigeracion="aire"), supuestos)

    assert [AVISO_HIDRICO in a for a in evaporativa] == [False, True]
    assert [AVISO_HIDRICO in a for a in adiabatica] == [False, True]
    assert all(AVISO_HIDRICO not in a for a in aire)


def test_refuerzo_sismico_desde_0_16_g(municipios, supuestos):
    datos = municipios(n=2, sismicidad_ab_g=[0.159, 0.16])

    avisos = avisos_encaje(datos, _cfg(), supuestos)

    assert [AVISO_SISMICO in a for a in avisos] == [False, True]


def test_sin_riesgos_devuelve_listas_vacias(municipios, supuestos):
    avisos = avisos_encaje(municipios(n=2), _cfg(), supuestos)
    assert list(avisos) == [[], []]
    assert list(avisos.index) == [0, 1]


def test_un_municipio_puede_acumular_varios_avisos(municipios, supuestos):
    datos = municipios(
        dist_subestacion_220kv_km=80.0, estres_hidrico_score=5.0, sismicidad_ab_g=0.2
    )
    avisos = avisos_encaje(datos, _cfg(refrigeracion="evaporativa"), supuestos)
    assert sorted(avisos[0]) == sorted([AVISO_CONEXION, AVISO_HIDRICO, AVISO_SISMICO])


def test_un_dato_ausente_no_genera_aviso(municipios, supuestos):
    datos = municipios(sismicidad_ab_g=float("nan"))
    assert avisos_encaje(datos, _cfg(), supuestos)[0] == []
