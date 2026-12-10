import json
from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from cpd import viabilidad as v


def test_normalizar_sentido_y_recorte():
    serie = pd.Series(np.arange(101, dtype=float))
    mayor = v.normalizar(serie, "mayor")
    menor = v.normalizar(serie, "menor")
    assert mayor.iloc[-1] == 100 and mayor.iloc[0] == 0
    assert (mayor + menor == 100).all()
    con_atipico = pd.concat([serie, pd.Series([1e6])], ignore_index=True)
    # El valor extremo no aplasta la escala del resto gracias al recorte en el percentil 98.
    assert v.normalizar(con_atipico, "mayor").iloc[50] > 40


def test_normalizar_con_referencia_de_candidatos():
    serie = pd.Series([0.0, 10.0, 20.0, 1000.0])
    referencia = pd.Series([True, True, True, False])
    nota = v.normalizar(serie, "mayor", referencia=referencia)
    assert nota.iloc[2] == pytest.approx(100)  # el máximo entre candidatos ya es 100


def _municipios():
    return pd.DataFrame(
        {
            "codigo_ine": ["A", "B", "C", "D"],
            "nombre": ["Fresco", "Caluroso", "Isla", "Aldea"],
            "codigo_ccaa": ["MD", "AN", "IB", "MD"],
            "poblacion": [50_000, 50_000, 50_000, 200],
            "crecimiento_10a_pct": [5.0, 5.0, 5.0, -10.0],
            "densidad_hab_km2": [1_000.0, 1_000.0, 1_000.0, 5.0],
            "lat": [40.4, 40.5, 40.45, 40.42],
            "lon": [-3.7, -3.6, -3.65, -3.68],
        }
    )


def _clima():
    return pd.DataFrame(
        {
            "codigo_ine": ["A", "B", "C", "D"],
            "grados_dia_refrigeracion": [100.0, 900.0, 300.0, 100.0],
            "dias_calor_35": [2.0, 80.0, 1.0, 2.0],
            "tmax_absoluta": [36.0, 45.0, 35.0, 36.0],
        }
    )


def test_poblacion_en_radio_suma_vecinos():
    municipios = pd.DataFrame(
        {"poblacion": [100, 200, 300], "lat": [40.0, 40.1, 45.0], "lon": [-3.0, -3.0, -3.0]}
    )
    assert list(v.poblacion_en_radio(municipios, radio_km=50)) == [300, 300, 300]


def test_variables_calcula_peso_del_cpd_y_sistema():
    demanda = pd.Series({"MD": 25e6, "AN": 40e6, "IB": 6e6})
    cpd = v.ParametrosCPD(potencia_it_mw=50, pue=1.3, factor_carga=0.75)
    tabla = v.variables(_municipios(), _clima(), demanda, cpd).set_index("codigo_ine")
    assert tabla.loc["A", "peso_cpd_red_ccaa_pct"] == pytest.approx(
        100 * cpd.consumo_anual_mwh / 25e6
    )
    assert tabla.loc["C", "sistema_peninsular"] == 0
    assert tabla.loc["A", "densidad_desvio"] == pytest.approx(0)  # justo en la densidad objetivo


def test_puntuar_excluye_ordena_y_explica():
    demanda = pd.Series({"MD": 25e6, "AN": 40e6, "IB": 6e6})
    tabla = v.variables(_municipios(), _clima(), demanda, v.ParametrosCPD())
    resultado = v.puntuar(tabla, filtros=v.Filtros(poblacion_50km_minima=0)).set_index("codigo_ine")
    assert resultado.loc["D", "excluido"]
    assert resultado.loc["D", "motivo_exclusion"] == "menos de 5.000 habitantes en el municipio"
    assert pd.isna(resultado.loc["D", "ranking"])
    assert resultado.loc["A", "puntuacion"] > resultado.loc["B", "puntuacion"]  # más fresco
    assert resultado.loc["B", "punto_debil"] == "clima"
    assert resultado.attrs["dimensiones_pendientes"] == {
        "conectividad": v.PENDIENTES["conectividad"],
        "transporte": "sin datos",  # sin tabla de transporte, la dimensión queda pendiente
        "agua": v.PENDIENTES["agua"],
    }
    assert "nota_transporte" not in resultado.columns
    assert sum(resultado.attrs["dimensiones_usadas"].values()) == pytest.approx(1)
    islas = v.puntuar(
        tabla, filtros=v.Filtros(poblacion_50km_minima=0, excluir_extrapeninsulares=True)
    )
    assert (
        islas.set_index("codigo_ine").loc["C", "motivo_exclusion"]
        == "sistema eléctrico extrapeninsular"
    )


def _transporte():
    return pd.DataFrame(
        {
            "codigo_ine": ["A", "B", "C", "D"],
            "dist_salida_autovia_km": [1.0, 40.0, 5.0, 1.0],
            "aeropuerto_iata": ["MAD", "MAD", "PMI", "MAD"],
            "aeropuerto": ["Madrid", "Madrid", "Palma", "Madrid"],
            "dist_aeropuerto_km": [15.0, 120.0, 10.0, 15.0],
        }
    )


def test_puntuar_con_transporte_premia_la_accesibilidad():
    demanda = pd.Series({"MD": 25e6, "AN": 40e6, "IB": 6e6})
    tabla = v.variables(_municipios(), _clima(), demanda, v.ParametrosCPD(), _transporte())
    resultado = v.puntuar(tabla, filtros=v.Filtros(poblacion_50km_minima=0)).set_index("codigo_ine")
    assert "transporte" in resultado.attrs["dimensiones_usadas"]
    assert "transporte" not in resultado.attrs["dimensiones_pendientes"]
    assert resultado.loc["A", "nota_transporte"] > resultado.loc["B", "nota_transporte"]
    assert resultado.loc["B", "nota_transporte"] == 0  # el peor candidato en las dos distancias


def test_puntuar_dentro_de_una_zona_normaliza_solo_en_ella():
    demanda = pd.Series({"MD": 25e6, "AN": 40e6, "IB": 6e6})
    municipios = _municipios().assign(provincia=["Madrid", "Sevilla", "Balears, Illes", "Madrid"])
    tabla = v.variables(municipios, _clima(), demanda, v.ParametrosCPD(), _transporte())
    base = v.Filtros(poblacion_50km_minima=0, poblacion_municipio_minima=0)

    madrid = v.puntuar(tabla, filtros=replace(base, comunidades=("MD",))).set_index("codigo_ine")
    assert madrid.loc["B", "motivo_exclusion"] == "fuera de la zona elegida"
    assert madrid.loc["C", "excluido"]
    assert set(madrid.index[~madrid["excluido"]]) == {"A", "D"}
    assert madrid["ranking"].min() == 1

    sevilla = v.puntuar(tabla, filtros=replace(base, provincias=("Sevilla",)))
    assert sevilla.iloc[0]["codigo_ine"] == "B" and sevilla.iloc[0]["ranking"] == 1
    with pytest.raises(ValueError, match="zona elegida"):
        v.puntuar(tabla, filtros=replace(base, provincias=("No existe",)))


def test_puntuar_sin_candidatos_da_error_claro():
    tabla = v.variables(
        _municipios(), _clima(), pd.Series({"MD": 1e7, "AN": 1e7, "IB": 1e7}), v.ParametrosCPD()
    )
    with pytest.raises(ValueError, match="Ningún municipio"):
        v.puntuar(tabla, filtros=v.Filtros(poblacion_municipio_minima=1e9))


def test_validar_con_cpd_existentes():
    puntuacion = pd.DataFrame(
        {
            "excluido": False,
            "puntuacion": [90.0, 50.0, 10.0, 70.0],
            "lat": [40.0, 41.0, 42.0, 43.0],
            "lon": [-3.0] * 4,
        }
    )
    # El tercero está a ~550 km de cualquier municipio (fuera de la zona): no cuenta.
    existentes = pd.DataFrame({"lat": [40.01, 40.02, 48.0], "lon": [-3.0, -3.0, -3.0]})
    resultado = v.validar_con_cpd_existentes(puntuacion, existentes)
    assert resultado["cpd"] == 2
    assert resultado["municipios_con_cpd"] == 1
    assert resultado["percentil_mediano"] == 100.0
    assert resultado["pct_en_el_25_superior"] == 100.0


def test_cpd_existentes_lee_la_cache(tmp_path):
    ruta = tmp_path / "fac_ES.json"
    datos = [
        {"name": "CPD 1", "city": "Madrid", "latitude": 40.4, "longitude": -3.7},
        {"name": "Sin coordenadas", "city": "X", "latitude": None, "longitude": None},
    ]
    ruta.write_text(json.dumps({"data": datos}), encoding="utf-8")
    tabla = v.cpd_existentes(ruta)
    assert list(tabla["nombre"]) == ["CPD 1"]


def test_con_los_dos_minimos_a_cero_nadie_queda_excluido_por_poblacion():
    # Regresión: con el mínimo del municipio a 0 seguían excluidos los municipios con menos
    # de 100.000 habitantes a 50 km (un segundo filtro que no se podía cambiar).
    demanda = pd.Series({"MD": 25e6, "AN": 40e6, "IB": 6e6})
    tabla = v.variables(_municipios(), _clima(), demanda, v.ParametrosCPD())
    filtros = v.Filtros(poblacion_municipio_minima=0, poblacion_50km_minima=0)

    resultado = v.puntuar(tabla, filtros=filtros)

    assert not resultado["motivo_exclusion"].str.contains("habitantes").any()


def test_el_motivo_de_exclusion_dice_que_minimo_no_se_cumple():
    demanda = pd.Series({"MD": 25e6, "AN": 40e6, "IB": 6e6})
    tabla = v.variables(_municipios(), _clima(), demanda, v.ParametrosCPD())
    tabla.loc[tabla["codigo_ine"] == "B", "poblacion_50km"] = 10  # solo B queda por debajo
    filtros = v.Filtros(poblacion_municipio_minima=0, poblacion_50km_minima=120_000)

    resultado = v.puntuar(tabla, filtros=filtros).set_index("codigo_ine")

    assert resultado.loc["B", "motivo_exclusion"] == "menos de 120.000 habitantes a 50 km"
    assert not resultado.loc["A", "excluido"]


def test_una_variable_sin_dato_puntua_neutra_y_no_excluye():
    # Regresión: los municipios creados hace menos de 10 años (sin crecimiento) y Melilla (sin
    # demanda de REE) quedaban excluidos por «datos incompletos».
    demanda = pd.Series({"MD": 25e6, "AN": 40e6, "IB": 6e6})
    tabla = v.variables(_municipios(), _clima(), demanda, v.ParametrosCPD())
    tabla.loc[tabla["codigo_ine"] == "B", "crecimiento_10a_pct"] = float("nan")
    filtros = v.Filtros(poblacion_50km_minima=0)

    resultado = v.puntuar(tabla, filtros=filtros).set_index("codigo_ine")

    assert not resultado.loc["B", "excluido"]
    assert resultado.loc["B", "variables_sin_dato"] == "crecimiento_10a_pct"
    assert resultado.loc["A", "variables_sin_dato"] == ""
    assert pd.notna(resultado.loc["B", "puntuacion"])


def test_la_nota_neutra_es_el_centro_de_la_escala():
    criterio = (v.Criterio("x", "talento", "mayor"),)
    tabla = pd.DataFrame(
        {
            "x": [0.0, 10.0, float("nan")],
            "poblacion": [10_000] * 3,
            "poblacion_50km": [500_000] * 3,
        }
    )

    resultado = v.puntuar(tabla, criterios=criterio).sort_values("x")

    # x = 0 -> peor (0), x = 10 -> mejor (100), sin dato -> centro de la escala
    assert resultado["nota_talento"].tolist() == [0.0, 100.0, v.NOTA_NEUTRA]


def test_sin_poblacion_si_se_excluye_por_datos_incompletos():
    demanda = pd.Series({"MD": 25e6, "AN": 40e6, "IB": 6e6})
    tabla = v.variables(_municipios(), _clima(), demanda, v.ParametrosCPD())
    tabla.loc[tabla["codigo_ine"] == "B", "poblacion_50km"] = float("nan")

    resultado = v.puntuar(tabla, filtros=v.Filtros(poblacion_50km_minima=0)).set_index("codigo_ine")

    assert resultado.loc["B", "motivo_exclusion"] == "datos incompletos"


def test_escala_absoluta_no_da_cero_a_todos_los_empatados_en_el_peor_valor():
    # Regresión del agua: con la escala relativa, los municipios empatados en el máximo de
    # estrés sacaban un 0 aunque su valor no fuera el peor posible.
    serie = pd.Series([2.0, 6.0, 6.0, 6.0])

    relativa = v.normalizar(serie, "menor")
    absoluta = v.normalizar(serie, "menor", escala=(0.0, 8.0))

    assert relativa.tolist() == [100.0, 0.0, 0.0, 0.0]
    assert absoluta.tolist() == [75.0, 25.0, 25.0, 25.0]


def test_escala_absoluta_se_recorta_y_rechaza_extremos_iguales():
    assert v.normalizar(pd.Series([-1.0, 9.0]), "menor", escala=(0.0, 8.0)).tolist() == [100, 0]
    with pytest.raises(ValueError):
        v.normalizar(pd.Series([1.0]), "menor", escala=(1.0, 1.0))


def test_los_criterios_de_agua_usan_escala_absoluta():
    agua = [c for c in v.CRITERIOS if c.dimension == "agua"]
    assert agua and all(c.escala is not None for c in agua)
    assert sum(c.peso for c in agua) == pytest.approx(1.0)


def _nota_energia(potencia_it_mw: float) -> pd.Series:
    demanda = pd.Series({"MD": 25e6, "AN": 40e6, "IB": 6e6})
    cpd = v.ParametrosCPD(potencia_it_mw=potencia_it_mw)
    tabla = v.variables(_municipios(), _clima(), demanda, cpd)
    resultado = v.puntuar(tabla, filtros=v.Filtros(poblacion_50km_minima=0))
    return resultado.set_index("codigo_ine")["nota_energia"]


def test_un_cpd_mas_potente_baja_la_nota_de_energia():
    # Regresión: con min-max, multiplicar el consumo por una constante no cambiaba ninguna
    # nota y la potencia configurada en el panel no influía en la puntuación.
    pequeno, grande = _nota_energia(5), _nota_energia(300)
    assert (grande[["A", "B", "C"]] < pequeno[["A", "B", "C"]]).all()


def test_el_peso_en_la_red_usa_escala_absoluta():
    (criterio,) = [c for c in v.CRITERIOS if c.variable == "peso_cpd_red_ccaa_pct"]
    assert criterio.escala == (0.0, v.PESO_RED_MAXIMO_PCT)


def test_validar_con_cpd_existentes_cuenta_cada_municipio_una_vez():
    # Tres CPD en el mejor municipio y uno en el peor: por CPD la mediana sería el mejor; por
    # municipio, la media de los dos. Antes Madrid pesaba tantas veces como CPD tenía.
    puntuacion = pd.DataFrame(
        {
            "excluido": False,
            "puntuacion": [90.0, 50.0, 10.0, 70.0],
            "lat": [40.0, 41.0, 42.0, 43.0],
            "lon": [-3.0] * 4,
        }
    )
    existentes = pd.DataFrame({"lat": [40.0, 40.01, 40.02, 42.0], "lon": [-3.0] * 4})
    resultado = v.validar_con_cpd_existentes(puntuacion, existentes)
    assert resultado["cpd"] == 4
    assert resultado["municipios_con_cpd"] == 2
    assert resultado["percentil_mediano"] == pytest.approx((100.0 + 25.0) / 2)


def test_calificacion_pasa_de_0_100_a_1_10_en_medios_puntos():
    puntuacion = pd.Series([0.0, 50.0, 100.0, 72.4, 73.0, np.nan])
    resultado = v.calificacion(puntuacion)
    assert resultado.iloc[:5].tolist() == [1.0, 5.5, 10.0, 7.5, 7.5]
    assert np.isnan(resultado.iloc[5])


def test_puntuar_anade_la_calificacion():
    demanda = pd.Series({"MD": 25e6, "AN": 40e6, "IB": 6e6})
    tabla = v.variables(_municipios(), _clima(), demanda, v.ParametrosCPD())
    resultado = v.puntuar(tabla, filtros=v.Filtros(poblacion_50km_minima=0))
    assert (resultado["calificacion"] == v.calificacion(resultado["puntuacion"])).all()


def _tabla_requisitos():
    """Tres municipios candidatos con renovable, IXP y WUE distintos (requisitos del CPD)."""
    tabla = v.variables(
        _municipios(), _clima(), pd.Series({"MD": 25e6, "AN": 40e6, "IB": 6e6}), v.ParametrosCPD()
    )
    return tabla.assign(
        pct_renovable=[0.3, 0.6, 0.6, 0.6],
        dist_ixp_km=[10.0, 10.0, 400.0, 10.0],
        **{v.COLUMNA_WUE: [0.2, 1.5, 0.2, 0.2]},
    )


def test_latencia_ms_crece_con_la_distancia_por_fibra():
    assert v.latencia_ms(pd.Series([0.0]))[0] == 0
    assert v.latencia_ms(pd.Series([100.0]))[0] == pytest.approx(
        2 * 100 * v.FACTOR_RUTA_FIBRA / v.VELOCIDAD_FIBRA_KM_MS
    )


def test_requisitos_del_cpd_excluyen_con_su_motivo():
    filtros = v.Filtros(
        poblacion_municipio_minima=0,
        poblacion_50km_minima=0,
        pct_renovable_minimo=0.5,
        latencia_maxima_ms=2.0,
        wue_maximo=1.0,
    )
    resultado = v.puntuar(_tabla_requisitos(), filtros=filtros).set_index("codigo_ine")
    assert resultado.loc["A", "motivo_exclusion"] == "menos de 50 % de generación renovable"
    assert resultado.loc["B", "motivo_exclusion"] == "WUE estimado por encima de 1,0 L/kWh"
    assert resultado.loc["C", "motivo_exclusion"] == "latencia al punto neutro de más de 2 ms"
    assert list(resultado.index[~resultado["excluido"]]) == ["D"]


def test_requisitos_sin_limite_o_sin_columna_no_excluyen():
    tabla = _tabla_requisitos().drop(columns=[v.COLUMNA_WUE])
    filtros = v.Filtros(poblacion_municipio_minima=0, poblacion_50km_minima=0, wue_maximo=0.1)
    assert not v.puntuar(tabla, filtros=filtros)["excluido"].any()


def test_sin_candidatos_dice_cuantos_quita_cada_filtro():
    filtros = v.Filtros(
        poblacion_municipio_minima=0, poblacion_50km_minima=0, pct_renovable_minimo=0.9
    )
    with pytest.raises(v.SinCandidatosError) as error:
        v.puntuar(_tabla_requisitos(), filtros=filtros)
    assert error.value.excluidos_por_filtro == {"menos de 90 % de generación renovable": 4}
    assert error.value.total == 4


def test_a_igual_puntuacion_los_puestos_van_por_orden_alfabetico_y_no_se_repiten():
    tabla = pd.DataFrame(
        {
            "codigo_ine": ["1", "2", "3", "4", "5"],
            "nombre": ["Terrassa", "Ávila", "barcelona", "Zamora", "Excluido"],
            "puntuacion": [70.0, 70.0, 70.0, 90.0, 95.0],
            "excluido": [False, False, False, False, True],
        }
    )

    resultado = v.ordenar_y_numerar(tabla)

    assert resultado["nombre"].tolist() == ["Zamora", "Ávila", "barcelona", "Terrassa", "Excluido"]
    assert resultado["ranking"].tolist()[:4] == [1, 2, 3, 4]
    assert pd.isna(resultado["ranking"].iloc[4])
