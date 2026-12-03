import pandas as pd

from cpd import dashboard


def _tabla():
    return pd.DataFrame({"excluido": [False, False, True], "calificacion": [7.5, 8.5, 9.5]})


def test_cifras_de_portada_salen_de_los_candidatos_filtrados():
    cifras = dashboard.cifras_portada(_tabla(), {"municipios_con_cpd": 37})
    assert [(c.etiqueta, c.valor) for c in cifras] == [
        ("Candidatos", 2),
        ("Mejor nota", 8.5),
        ("Municipios con CPD", 37),
    ]
    assert cifras[1].decimales == 1


def test_sin_validacion_la_cifra_de_cpd_queda_vacia():
    assert dashboard.cifras_portada(_tabla(), {})[2].valor is None
