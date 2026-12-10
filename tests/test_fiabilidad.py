import numpy as np
import pandas as pd
import pytest

from cpd import fiabilidad as f


def test_operador_grande_reconoce_nombre_u_operador():
    existentes = pd.DataFrame(
        {
            "nombre": ["Equinix MD2 - Madrid", "CPD Gobierno de Navarra", None, "Lab 7"],
            "operador": [None, "Nasertic", "Amazon Web Services", None],
        }
    )
    assert f.es_operador_grande(existentes).tolist() == [True, False, True, False]


def test_auc_con_intervalo_separacion_perfecta_y_azar():
    y = np.array([1] * 10 + [0] * 90)
    perfecta = f.auc_con_intervalo(y, np.r_[np.full(10, 9.0), np.arange(90.0) / 100])
    assert perfecta["auc"] == 1.0
    assert perfecta["ic95"] == [1.0, 1.0]
    assert perfecta["n_positivos"] == 10
    azar = f.auc_con_intervalo(y, np.zeros(100))
    assert azar["auc"] == 0.5
    assert azar["ic95"][0] <= 0.5 <= azar["ic95"][1]


def test_auc_con_intervalo_es_reproducible():
    rng = np.random.default_rng(0)
    y = rng.random(200) < 0.1
    s = rng.random(200) + y * 0.3
    assert f.auc_con_intervalo(y, s) == f.auc_con_intervalo(y, s)


def test_auc_con_intervalo_rechaza_pocos_positivos():
    assert f.auc_con_intervalo(np.array([1, 0, 0, 0]), np.arange(4.0)) is None


def _candidatos(n: int = 40) -> pd.DataFrame:
    # La puntuación ordena al revés que la población: así se distinguen la nota y la referencia.
    return pd.DataFrame(
        {
            "codigo_ine": [f"{i:05d}" for i in range(n)],
            "excluido": [False] * (n - 1) + [True],
            "puntuacion": np.linspace(90, 10, n),
            "poblacion": np.linspace(1_000, 100_000, n),
        }
    )


def _asignacion() -> pd.DataFrame:
    filas = [
        ("peeringdb", "Equinix MD1", None, "00000"),
        ("peeringdb", "Equinix MD2", None, "00000"),  # mismo municipio: cuenta una vez
        ("peeringdb", "Templus DC", None, "00001"),
        ("peeringdb", "Templus DC 2", None, "00002"),
        ("osm", "Microsoft MAD01", "Microsoft", "00003"),
        ("osm", "Data 4 MAD2", "Data4", "00004"),
        ("osm", "CPD Banco", "Banco", "00005"),
        ("osm", "Duplicado", None, "00001"),  # ya está en PeeringDB: no es «no visto»
        ("osm", "Excluido", None, "00039"),  # municipio excluido: no cuenta
    ]
    return pd.DataFrame(filas, columns=["fuente", "nombre", "operador", "codigo_ine"])


def test_validar_por_municipio_cuenta_municipios_y_separa_conjuntos():
    resultado = f.validar_por_municipio(_candidatos(), _asignacion(), min_positivos=3)
    todos = resultado["conjuntos"]["todos"]
    assert todos["n_municipios_con_cpd"] == 6
    assert resultado["municipios_con_cpd_excluidos"] == 1
    assert resultado["conjuntos"]["grandes_operadores"]["n_municipios_con_cpd"] == 3
    no_vistos = resultado["conjuntos"]["osm_no_vistos"]
    assert no_vistos["n_municipios_con_cpd"] == 3
    # Los municipios de PeeringDB no entran ni como positivos ni como negativos.
    assert no_vistos["n_candidatos"] == 39 - 3
    assert todos["nota"]["auc"] > 0.9
    assert todos["referencia_poblacion"]["auc"] < 0.1
    assert todos["diferencia_auc"] == pytest.approx(
        todos["nota"]["auc"] - todos["referencia_poblacion"]["auc"], abs=1e-3
    )


def test_validar_por_municipio_sin_positivos_suficientes_lo_dice():
    resultado = f.validar_por_municipio(_candidatos(), _asignacion().head(1), min_positivos=3)
    assert resultado["conjuntos"]["todos"]["nota"] is None
