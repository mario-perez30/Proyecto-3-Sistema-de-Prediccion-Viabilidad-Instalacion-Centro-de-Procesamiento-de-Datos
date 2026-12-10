"""Los municipios de España se calculan en menos de un segundo."""

from __future__ import annotations

import time

import numpy as np
import pytest

from cpd.costes.avisos import avisos_encaje
from cpd.costes.configuracion import ConfiguracionCPD
from cpd.costes.modelo import calcular_costes

N_MUNICIPIOS = 8_132
#: En este equipo tarda alrededor de 1 s; con 1 s de límite fallaba en equipos más lentos (o en
#: el del profesor) sin que el código fuera más lento. 2 s sigue detectando un cálculo que deje
#: de estar vectorizado, que tardaría mucho más.
LIMITE_S = 2.0
#: Se mide varias veces y cuenta la mejor (como ``timeit``): una sola medida fallaba a veces
#: solo porque el equipo estaba ocupado con otra cosa.
REPETICIONES = 3


@pytest.fixture
def sinteticos(municipios):
    g = np.random.default_rng(7)
    return municipios(
        n=N_MUNICIPIOS,
        grados_dia_refrigeracion=g.uniform(0, 900, N_MUNICIPIOS),
        pendiente_media_pct=g.uniform(0, 50, N_MUNICIPIOS),
        sismicidad_ab_g=g.choice([0, 0.04, 0.08, 0.12, 0.2], N_MUNICIPIOS),
        dist_subestacion_220kv_km=g.uniform(0, 200, N_MUNICIPIOS),
        dist_subestacion_400kv_km=g.uniform(0, 500, N_MUNICIPIOS),
        estres_hidrico_score=g.uniform(0, 5, N_MUNICIPIOS),
    )


def test_calculo_completo_de_8132_municipios_en_menos_de_dos_segundos(
    sinteticos, supuestos, prevision
):
    cfg = ConfiguracionCPD.crear(
        potencia_it_mw=100,
        tier="III",
        refrigeracion="evaporativa",
        factor_carga=0.8,
        pue=1.2,
        vida_util_anios=3,
        terreno="alquiler",
        fv_mwp=10,
        ingreso_eur_kw_mes=150,
    )
    calcular_costes(sinteticos.head(10), cfg, prevision, supuestos)  # calentamiento

    duraciones = []
    for _ in range(REPETICIONES):
        inicio = time.perf_counter()
        resultado = calcular_costes(sinteticos, cfg, prevision, supuestos)
        avisos = avisos_encaje(sinteticos, cfg, supuestos)
        duraciones.append(time.perf_counter() - inicio)
    duracion = min(duraciones)

    assert len(resultado) == N_MUNICIPIOS
    assert len(avisos) == N_MUNICIPIOS
    assert duracion < LIMITE_S
