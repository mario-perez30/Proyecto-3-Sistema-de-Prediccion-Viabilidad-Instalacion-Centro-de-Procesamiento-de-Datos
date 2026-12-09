"""Tests de la lógica pura del mapa y la ficha (colores, búsqueda, clic, ficha)."""

from __future__ import annotations

import json
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from cpd import mapa


@pytest.fixture
def tabla() -> pd.DataFrame:
    """Salida sintética de ``viabilidad.puntuar``: 4 municipios, el último excluido."""
    return pd.DataFrame(
        {
            "codigo_ine": ["28079", "08019", "41091", "01001"],
            "nombre": ["Madrid", "Barcelona", "Sevilla", "Álava Pequeña"],
            "provincia": ["Madrid", "Barcelona", "Sevilla", "Álava"],
            "ccaa": ["Madrid", "Cataluña", "Andalucía", "País Vasco"],
            "poblacion": [3_300_000, 1_600_000, 680_000, 300],
            "puntuacion": [80.0, 60.0, 40.0, 90.0],
            "nota_clima": [70.0, 50.0, 30.0, 95.0],
            "nota_energia": [90.0, 70.0, 50.0, 85.0],
            "nota_agua": [60.0, 55.0, 20.0, 99.0],
            "excluido": [False, False, False, True],
            "motivo_exclusion": ["", "", "", "municipio más pequeño que el mínimo"],
            "ranking": pd.array([1, 2, 3, pd.NA], dtype="Int64"),
            "punto_fuerte": ["energia", "energia", "energia", "agua"],
            "punto_debil": ["agua", "clima", "agua", "energia"],
        }
    )


def _geometrias(codigos: list[str]) -> list[dict]:
    cuadrado = [[[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]]
    return [
        {
            "type": "Feature",
            "properties": {"codigo_ine": c, "nombre": f"nombre {c}"},
            "geometry": {"type": "Polygon", "coordinates": cuadrado},
        }
        for c in codigos
    ]


def test_colores_extremos_de_la_rampa_y_nan_en_gris():
    valores = np.array([0.0, 100.0, np.nan])

    rgba = mapa.colores_rgba(valores)

    assert tuple(rgba[0, :3]) == mapa.RAMPA_NOTA[0]
    assert tuple(rgba[1, :3]) == mapa.RAMPA_NOTA[-1]
    assert tuple(rgba[2]) == mapa.COLOR_SIN_DATO
    assert rgba.dtype == np.uint8


def test_colores_fuera_de_escala_se_recortan():
    rgba = mapa.colores_rgba(np.array([-50.0, 500.0]))

    assert tuple(rgba[0, :3]) == mapa.RAMPA_NOTA[0]
    assert tuple(rgba[1, :3]) == mapa.RAMPA_NOTA[-1]


def test_capa_de_puntuacion_deja_sin_valor_a_los_excluidos(tabla):
    capa = mapa.definir_capa(tabla)

    assert capa.etiqueta == "Puntuación"
    assert capa.valores["28079"] == 80.0
    assert np.isnan(capa.valores["01001"])


def test_capa_de_dimension_usa_la_nota_de_esa_dimension(tabla):
    capa = mapa.definir_capa(tabla, "agua")

    assert capa.valores["41091"] == 20.0
    assert "agua" in capa.etiqueta


def test_capa_de_dimension_inexistente_falla_con_claridad(tabla):
    with pytest.raises(KeyError, match="nota_talento"):
        mapa.definir_capa(tabla, "talento")


def test_features_llevan_color_texto_y_conservan_la_geometria(tabla):
    geometrias = _geometrias(["28079", "01001", "99999"])

    features = mapa.construir_features(geometrias, tabla, mapa.definir_capa(tabla))

    assert [f["properties"]["codigo_ine"] for f in features] == ["28079", "01001", "99999"]
    assert features[0]["properties"]["texto"] == "Puntuación: 80,0"
    assert features[0]["properties"]["nombre"] == "Madrid"
    assert features[1]["properties"]["texto"].startswith("Excluido: municipio más pequeño")
    assert features[1]["properties"]["color"] == list(mapa.COLOR_SIN_DATO)
    assert features[2]["properties"]["nombre"] == "nombre 99999"  # sin fila en la tabla
    assert features[0]["geometry"] is geometrias[0]["geometry"]
    json.dumps(features)  # serializable


def test_clic_devuelve_el_codigo_ine_del_municipio():
    seleccion = SimpleNamespace(
        objects={"municipios": [{"properties": {"codigo_ine": "28079", "nombre": "Madrid"}}]}
    )

    assert mapa.codigo_de_seleccion(seleccion) == "28079"
    assert mapa.codigo_de_seleccion({"objects": {"municipios": [{"codigo_ine": "08019"}]}}) == (
        "08019"
    )


@pytest.mark.parametrize("seleccion", [None, {}, {"objects": {}}, SimpleNamespace(objects={})])
def test_sin_clic_no_hay_codigo(seleccion):
    assert mapa.codigo_de_seleccion(seleccion) is None


def test_buscador_ignora_mayusculas_y_acentos(tabla):
    assert mapa.buscar_municipios(tabla, "ALAVA")["codigo_ine"].tolist() == ["01001"]
    assert mapa.buscar_municipios(tabla, "  sevilla ")["codigo_ine"].tolist() == ["41091"]


def test_buscador_pone_primero_los_que_empiezan_por_el_texto(tabla):
    # «a» está en todos; empiezan por «a»: «Álava Pequeña» (excluido, sin ranking)
    resultado = mapa.buscar_municipios(tabla, "a")["codigo_ine"].tolist()

    assert resultado[0] == "01001"
    assert resultado[1:] == ["28079", "08019", "41091"]  # luego por ranking


def test_buscador_vacio_o_sin_coincidencias_devuelve_tabla_vacia(tabla):
    assert mapa.buscar_municipios(tabla, "").empty
    assert mapa.buscar_municipios(tabla, "zzz").empty


def test_ficha_de_un_candidato(tabla):
    ficha = mapa.construir_ficha(tabla, "08019")

    assert ficha is not None
    assert (ficha.nombre, ficha.puntuacion, ficha.ranking) == ("Barcelona", 60.0, 2)
    assert ficha.total_candidatos == 3
    assert ficha.notas == {"clima": 50.0, "energia": 70.0, "agua": 55.0}
    assert (ficha.punto_fuerte, ficha.punto_debil) == ("energia", "clima")
    assert not ficha.excluido


def test_ficha_de_un_excluido_conserva_el_motivo_y_no_tiene_ranking(tabla):
    ficha = mapa.construir_ficha(tabla, "01001")

    assert ficha is not None
    assert ficha.excluido
    assert ficha.ranking is None
    assert "más pequeño" in ficha.motivo_exclusion


def test_ficha_de_codigo_desconocido_es_none(tabla):
    assert mapa.construir_ficha(tabla, "00000") is None


def test_leer_geometrias_lee_el_geojson(tmp_path):
    ruta = tmp_path / "mapa.geojson"
    ruta.write_text(
        json.dumps({"type": "FeatureCollection", "features": _geometrias(["28079"])}),
        encoding="utf-8",
    )

    assert mapa.leer_geometrias(ruta)[0]["properties"]["codigo_ine"] == "28079"


def test_leer_geometrias_sin_fichero_lanza_filenotfound(tmp_path):
    with pytest.raises(FileNotFoundError, match="mapa.geojson"):
        mapa.leer_geometrias(tmp_path / "mapa.geojson")


def test_la_frontera_es_el_relleno_oscurecido_y_opaco():
    import numpy as np

    from cpd import mapa as m

    rellenos = np.array([[200, 100, 50, 215]], dtype=np.uint8)

    borde = m.colores_borde(rellenos)

    assert borde.tolist() == [[110, 55, 28, 255]]
    assert rellenos.tolist() == [[200, 100, 50, 215]]  # no modifica el relleno


def test_las_escalas_del_ranking_van_de_menos_a_mas_viable():
    import numpy as np

    from cpd import mapa as m

    for rampa in (m.RAMPA_SEMAFORO, m.RAMPA_DALTONICO):
        colores = m.colores_rgba(np.array([0.0, 100.0]), rampa)
        assert tuple(colores[0, :3]) == rampa[0]  # nota 0 -> primer color (menos viable)
        assert tuple(colores[1, :3]) == rampa[-1]  # nota 100 -> último color (más viable)
    # Viridis sube de luminosidad de forma monótona: se lee también en escala de grises.
    luminosidad = [0.2126 * r + 0.7152 * g + 0.0722 * b for r, g, b in m.RAMPA_DALTONICO]
    assert luminosidad == sorted(luminosidad)


def test_construir_features_usa_la_escala_pedida():
    import pandas as pd

    from cpd import mapa as m

    tabla = pd.DataFrame(
        {
            "codigo_ine": ["28079"],
            "nombre": ["Madrid"],
            "puntuacion": [100.0],
            "excluido": [False],
            "motivo_exclusion": [""],
        }
    )
    geometrias = [{"geometry": None, "properties": {"codigo_ine": "28079"}}]

    feature = m.construir_features(geometrias, tabla, m.definir_capa(tabla), m.RAMPA_SEMAFORO)[0]

    assert feature["properties"]["color"][:3] == list(m.RAMPA_SEMAFORO[-1])


def test_degradado_css_recorre_la_rampa_en_orden():
    from cpd import mapa as m

    css = m.degradado_css(((1, 2, 3), (4, 5, 6)))

    assert css == "linear-gradient(to right, rgb(1, 2, 3), rgb(4, 5, 6))"


def test_la_escala_se_estira_entre_el_peor_y_el_mejor_candidato():
    import pandas as pd

    from cpd import mapa as m

    tabla = pd.DataFrame(
        {
            "codigo_ine": ["00001", "00002", "00003"],
            "puntuacion": [20.0, 80.0, 99.0],
            "excluido": [False, False, True],  # el excluido no cuenta para el rango
        }
    )
    capa = m.definir_capa(tabla)

    assert m.rango_de_valores(capa) == (20.0, 80.0)
    vacia = m.definir_capa(tabla.assign(excluido=True))
    assert m.rango_de_valores(vacia) == (m.NOTA_MIN, m.NOTA_MAX)


def test_la_capa_global_usa_la_calificacion_1_10_si_existe(tabla):
    con_nota = tabla.assign(calificacion=[8.0, 6.5, 4.5, 9.0])
    capa = mapa.definir_capa(con_nota)
    assert capa.etiqueta == "Nota (1-10)"
    assert capa.valores.tolist()[:3] == [8.0, 6.5, 4.5]
    features = mapa.construir_features(_geometrias(["28079"]), con_nota, capa)
    assert features[0]["properties"]["texto"] == "Nota (1-10): 8,0"


def test_la_ficha_lleva_calificacion_y_rango_de_puestos(tabla):
    con_nota = tabla.assign(
        calificacion=[8.0, 6.5, 4.5, 9.0],
        puesto_p05=[1.0, 2.0, 2.0, np.nan],
        puesto_p95=[2.0, 3.0, 3.0, np.nan],
    )
    ficha = mapa.construir_ficha(con_nota, "08019")
    assert ficha.calificacion == 6.5
    assert (ficha.puesto_p05, ficha.puesto_p95) == (2, 3)
    excluido = mapa.construir_ficha(con_nota, "01001")
    assert excluido.puesto_p05 is None and excluido.puesto_p95 is None


def test_un_clic_en_un_cpd_existente_no_elige_municipio():
    seleccion = {
        "objects": {"cpd_existentes": [{"lat": 40.4, "lon": -3.7, "nombre": "Equinix MD2"}]}
    }
    assert mapa.codigo_de_seleccion(seleccion) is None


def test_la_ficha_recoge_los_indicadores_de_contexto_con_dato():
    from cpd import mapa as modulo

    tabla = pd.DataFrame(
        {
            "codigo_ine": ["28148"],
            "nombre": ["Tres Cantos"],
            "excluido": [False],
            "humedad_media_pct": [58.0],
            "paro_registrado_pct": [float("nan")],
        }
    )

    ficha = modulo.construir_ficha(tabla, "28148")

    assert ficha.contexto == {"humedad_media_pct": 58.0}
