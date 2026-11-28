"""Tests de las particiones: los folds espaciales no comparten CCAA."""

import numpy as np
import pytest

from p3_planificacion_cpd.validacion.particion import dividir


@pytest.fixture
def y_grupos(df_sintetico):
    return (
        df_sintetico["hay_cpd"].astype(int).to_numpy(),
        df_sintetico["cod_ccaa_ine"].to_numpy(),
    )


def test_spatial_folds_never_share_a_group_between_train_and_test(y_grupos):
    y, grupos = y_grupos

    for entrena, prueba in dividir("espacial", y, grupos, 3, semilla=1):
        assert not set(grupos[entrena]) & set(grupos[prueba])


def test_spatial_test_sets_cover_every_row_exactly_once(y_grupos):
    y, grupos = y_grupos

    pruebas = np.concatenate([p for _, p in dividir("espacial", y, grupos, 3, semilla=1)])

    assert sorted(pruebas) == list(range(len(y)))


def test_random_folds_do_share_groups_and_keep_positives_in_every_fold(y_grupos):
    y, grupos = y_grupos

    folds = list(dividir("aleatoria", y, grupos, 3, semilla=1))

    assert all(y[prueba].sum() > 0 for _, prueba in folds)
    assert any(set(grupos[e]) & set(grupos[p]) for e, p in folds)


def test_same_seed_gives_same_folds_and_different_seed_gives_different_ones(y_grupos):
    y, grupos = y_grupos

    a = [p.tolist() for _, p in dividir("aleatoria", y, grupos, 3, semilla=1)]
    b = [p.tolist() for _, p in dividir("aleatoria", y, grupos, 3, semilla=1)]
    c = [p.tolist() for _, p in dividir("aleatoria", y, grupos, 3, semilla=2)]

    assert a == b
    assert a != c


def test_raises_on_unknown_partition_type(y_grupos):
    y, grupos = y_grupos

    with pytest.raises(ValueError, match="desconocido"):
        list(dividir("temporal", y, grupos, 3, semilla=1))
