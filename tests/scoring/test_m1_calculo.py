"""Tests de M1: percentiles, tramos sísmicos, pesos, NaN neutro y salida de `calcular_nota`."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from p3_planificacion_cpd import rutas
from p3_planificacion_cpd.enums import Dimension, Sentido
from p3_planificacion_cpd.scoring import (
    aplicar_pesos,
    calcular_nota,
    cargar_parametros,
    nota_por_percentil,
    nota_por_tramos,
    preparar_notas,
)
from p3_planificacion_cpd.scoring.calculo import validar_pesos_dimension

PARAMS = cargar_parametros()
COLUMNAS_NOTA = [f"nota_{dim.value}" for dim in Dimension]
MIN, MAX = PARAMS.nota_min, PARAMS.nota_max


def _tabla(n: int = 50, semilla: int = 0) -> pd.DataFrame:
    """Tabla sintética con todas las columnas que exige M1, valores aleatorios y sin NaN."""
    generador = np.random.default_rng(semilla)
    datos: dict[str, object] = {
        "cod_ine": [f"{i:05d}" for i in range(n)],
        "nombre": [f"M{i}" for i in range(n)],
        "provincia": ["P"] * n,
    }
    for spec in PARAMS.indicadores:
        datos[spec.columna] = (
            generador.uniform(0, 0.25, n)
            if "sismi" in spec.columna
            else (generador.uniform(0, 100, n))
        )
    return pd.DataFrame(datos)


def test_percentil_mayor_mejor_da_10_al_maximo_y_casi_1_al_minimo():
    valores = pd.Series([10.0, 20.0, 30.0, 40.0])

    notas = nota_por_percentil(valores, Sentido.MAYOR_MEJOR, MIN, MAX)

    assert notas.iloc[-1] == pytest.approx(10.0)
    assert notas.iloc[0] == pytest.approx(1 + 9 / 4)
    assert notas.is_monotonic_increasing


def test_percentil_menor_mejor_invierte_el_orden():
    valores = pd.Series([10.0, 20.0, 30.0, 40.0])

    notas = nota_por_percentil(valores, Sentido.MENOR_MEJOR, MIN, MAX)

    assert notas.iloc[0] == pytest.approx(10.0)
    assert notas.iloc[-1] == pytest.approx(1 + 9 / 4)
    assert notas.is_monotonic_decreasing


def test_inversion_de_sentido_es_simetrica():
    valores = pd.Series(np.random.default_rng(1).normal(size=200))

    mayor = nota_por_percentil(valores, Sentido.MAYOR_MEJOR, MIN, MAX)
    menor = nota_por_percentil(-valores, Sentido.MENOR_MEJOR, MIN, MAX)

    pd.testing.assert_series_equal(mayor, menor)


def test_empates_reciben_la_misma_nota_y_el_rango_promedio():
    valores = pd.Series([1.0, 2.0, 2.0, 2.0, 5.0])

    notas = nota_por_percentil(valores, Sentido.MAYOR_MEJOR, MIN, MAX)

    assert notas.iloc[1] == notas.iloc[2] == notas.iloc[3]
    rango_promedio = (2 + 3 + 4) / 3 / 5
    assert notas.iloc[1] == pytest.approx(1 + 9 * rango_promedio)


def test_percentil_conserva_nan():
    valores = pd.Series([1.0, np.nan, 3.0])

    notas = nota_por_percentil(valores, Sentido.MAYOR_MEJOR, MIN, MAX)

    assert np.isnan(notas.iloc[1])
    assert notas.iloc[2] == pytest.approx(10.0)


@pytest.mark.parametrize(
    ("ab", "esperada"),
    [
        (0.0, 10),
        (0.0399, 10),
        (0.04, 8),
        (0.0799, 8),
        (0.08, 6),
        (0.1199, 6),
        (0.12, 4),
        (0.1599, 4),
        (0.16, 2),
        (0.25, 2),
    ],
)
def test_tramos_sismicos_en_los_bordes(ab: float, esperada: float):
    notas = nota_por_tramos(pd.Series([ab]), PARAMS.tramos)

    assert notas.iloc[0] == esperada


def test_tramos_conservan_nan_y_no_dependen_de_la_distribucion():
    valores = pd.Series([0.0, np.nan, 0.2])

    notas = nota_por_tramos(valores, PARAMS.tramos)

    assert notas.iloc[0] == 10
    assert np.isnan(notas.iloc[1])
    assert notas.iloc[2] == 2


def test_peor_valor_de_un_indicador_nunca_da_mejor_nota_global():
    tabla = _tabla()
    base = calcular_nota(tabla)
    for spec in PARAMS.indicadores:
        mejorada = tabla.copy()
        fila = 0
        extremo = (
            tabla[spec.columna].min()
            if spec.sentido == Sentido.MENOR_MEJOR
            else (tabla[spec.columna].max())
        )
        mejorada.loc[fila, spec.columna] = extremo

        nueva = calcular_nota(mejorada)

        # Mejorar un indicador de un municipio no puede bajar su nota global sin redondear:
        # se compara el ranking (sin redondeo) del propio municipio.
        assert nueva.loc[fila, "ranking"] <= base.loc[fila, "ranking"], spec.columna


def test_nota_global_monotona_en_cada_dimension():
    notas = preparar_notas(_tabla())
    pesos = {dim: 1.0 for dim in Dimension}
    identidad = _tabla()

    inicial = aplicar_pesos(notas, identidad, pesos)
    mejorada = notas.dimensiones.copy()
    mejorada.iloc[0] = MAX
    nueva = aplicar_pesos(type(notas)(notas.indicadores, mejorada, notas.neutros), identidad, pesos)

    assert nueva.loc[0, "nota_global"] >= inicial.loc[0, "nota_global"]


def test_notas_en_rango_y_con_un_decimal():
    salida = calcular_nota(_tabla(300))

    columnas = [*COLUMNAS_NOTA, "nota_global"]
    assert salida[columnas].to_numpy().min() >= MIN
    assert salida[columnas].to_numpy().max() <= MAX
    assert np.allclose(salida[columnas].to_numpy(), salida[columnas].round(1).to_numpy())


def test_salida_tiene_las_columnas_pedidas_y_ranking_valido():
    salida = calcular_nota(_tabla())

    assert list(salida.columns[:3]) == ["cod_ine", "nombre", "provincia"]
    assert {*COLUMNAS_NOTA, "nota_global", "ranking"} <= set(salida.columns)
    assert salida["ranking"].min() == 1
    assert salida["ranking"].max() <= len(salida)


def test_ranking_1_es_la_mejor_nota_global():
    salida = calcular_nota(_tabla(100))

    mejor = salida.loc[salida["ranking"] == 1, "nota_global"].iloc[0]
    assert mejor == salida["nota_global"].max()


def test_pesos_que_no_suman_uno_equivalen_a_los_normalizados():
    tabla = _tabla()
    pesos = {dim: float(i + 1) for i, dim in enumerate(Dimension)}
    total = sum(pesos.values())

    a = calcular_nota(tabla, pesos=pesos)
    b = calcular_nota(tabla, pesos={d: p / total for d, p in pesos.items()})

    pd.testing.assert_frame_equal(a, b)


def test_dimension_con_peso_cero_no_influye_en_la_nota_global():
    tabla = _tabla()
    pesos = {dim: 1.0 for dim in Dimension}
    pesos[Dimension.CLIMA] = 0.0
    alterada = tabla.copy()
    for spec in PARAMS.indicadores_de(Dimension.CLIMA):
        alterada[spec.columna] = alterada[spec.columna].iloc[::-1].to_numpy()

    a = calcular_nota(tabla, pesos=pesos)
    b = calcular_nota(alterada, pesos=pesos)

    pd.testing.assert_series_equal(a["nota_global"], b["nota_global"])
    assert not a["nota_clima"].equals(b["nota_clima"])


def test_todo_el_peso_en_una_dimension_da_su_nota_como_global():
    tabla = _tabla()
    pesos = {dim: 0.0 for dim in Dimension}
    pesos[Dimension.TERRENO] = 3.0

    salida = calcular_nota(tabla, pesos=pesos)

    pd.testing.assert_series_equal(salida["nota_global"], salida["nota_terreno"], check_names=False)


def test_cambiar_pesos_no_recalcula_percentiles_y_no_altera_notas_de_dimension():
    tabla = _tabla()
    precalculadas = preparar_notas(tabla)
    pesos = {dim: 1.0 for dim in Dimension}
    pesos[Dimension.ENERGIA] = 5.0

    iguales = aplicar_pesos(precalculadas, tabla)
    distintos = aplicar_pesos(precalculadas, tabla, pesos)

    pd.testing.assert_frame_equal(iguales[COLUMNAS_NOTA], distintos[COLUMNAS_NOTA])
    assert not iguales["nota_global"].equals(distintos["nota_global"])


def test_nan_en_un_indicador_recibe_la_nota_neutra_y_se_marca():
    tabla = _tabla()
    tabla.loc[3, "crecimiento_10a_pct"] = np.nan

    notas = preparar_notas(tabla)

    assert notas.indicadores.loc["00003", "crecimiento_10a_pct"] == PARAMS.nota_neutra
    assert notas.neutros.loc["00003"] == 1
    assert notas.neutros.drop("00003").sum() == 0
    assert calcular_nota(tabla).loc[3, "n_indicadores_neutros"] == 1


def test_nan_no_altera_los_percentiles_de_los_demas_mas_alla_del_recuento():
    tabla = _tabla(100)
    tabla.loc[0, "crecimiento_10a_pct"] = np.nan

    notas = preparar_notas(tabla).indicadores["crecimiento_10a_pct"]

    # Sobre 99 valores el máximo sigue siendo 10.
    assert notas.drop("00000").max() == pytest.approx(10.0)


def test_falla_si_falta_una_columna_o_hay_cod_ine_duplicado():
    tabla = _tabla()
    with pytest.raises(ValueError, match="Faltan columnas"):
        calcular_nota(tabla.drop(columns=["dist_ixp_km"]))
    duplicada = tabla.copy()
    duplicada.loc[1, "cod_ine"] = duplicada.loc[0, "cod_ine"]
    with pytest.raises(ValueError, match="único"):
        calcular_nota(duplicada)


@pytest.mark.parametrize(
    "pesos",
    [
        {dim: 0.0 for dim in Dimension},
        {**{dim: 1.0 for dim in Dimension}, Dimension.AGUA: -1.0},
        {**{dim: 1.0 for dim in Dimension}, Dimension.AGUA: float("nan")},
        {dim: 1.0 for dim in list(Dimension)[:-1]},
    ],
)
def test_pesos_invalidos_se_rechazan(pesos: dict[Dimension, float]):
    with pytest.raises(ValueError):
        validar_pesos_dimension(pesos)


def test_pesos_admiten_claves_de_texto():
    pesos = {dim.value: 1.0 for dim in Dimension}

    assert set(validar_pesos_dimension(pesos)) == set(Dimension)


def test_es_determinista():
    tabla = _tabla()

    pd.testing.assert_frame_equal(calcular_nota(tabla), calcular_nota(tabla))


def test_el_orden_de_las_filas_no_cambia_la_nota_de_un_municipio():
    tabla = _tabla()

    a = calcular_nota(tabla).set_index("cod_ine").sort_index()
    b = calcular_nota(tabla.sample(frac=1, random_state=3)).set_index("cod_ine").sort_index()

    pd.testing.assert_frame_equal(a, b)


@pytest.mark.skipif(
    not (rutas.SILVER / "indicadores.parquet").exists(), reason="no hay capa silver en disco"
)
def test_con_datos_reales_las_notas_cubren_todos_los_municipios_sin_nulos():
    silver = pd.read_parquet(rutas.SILVER / "indicadores.parquet")

    salida = calcular_nota(silver)

    assert len(salida) == len(silver)
    assert salida[[*COLUMNAS_NOTA, "nota_global"]].notna().all().all()
    assert salida[[*COLUMNAS_NOTA, "nota_global"]].to_numpy().min() >= MIN
    assert salida[[*COLUMNAS_NOTA, "nota_global"]].to_numpy().max() <= MAX
