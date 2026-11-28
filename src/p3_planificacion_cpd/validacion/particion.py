"""Particiones de la validación cruzada: espacial (por CCAA) y aleatoria estratificada."""

from collections.abc import Iterator

import numpy as np
from numpy.typing import NDArray
from sklearn.model_selection import GroupKFold, StratifiedKFold

TIPO_ESPACIAL = "espacial"
TIPO_ALEATORIA = "aleatoria"


def dividir(
    tipo: str,
    y: NDArray[np.int_],
    grupos: NDArray[np.str_],
    n_splits: int,
    semilla: int,
) -> Iterator[tuple[NDArray[np.intp], NDArray[np.intp]]]:
    """Genera pares (índices de entrenamiento, índices de prueba) de la partición `tipo`.

    - `espacial`: GroupKFold por grupo (CCAA). Ningún grupo aparece a la vez en entrenamiento
      y prueba, de modo que los municipios vecinos no se filtran de un lado al otro.
    - `aleatoria`: StratifiedKFold por etiqueta, que ignora la geografía.

    Ambas barajan con `semilla`, así que la misma semilla da las mismas particiones.
    """
    marcador = np.zeros(len(y))
    if tipo == TIPO_ESPACIAL:
        cv = GroupKFold(n_splits=n_splits, shuffle=True, random_state=semilla)
        yield from cv.split(marcador, y, groups=grupos)
    elif tipo == TIPO_ALEATORIA:
        cv_estrat = StratifiedKFold(n_splits=n_splits, shuffle=True, random_state=semilla)
        yield from cv_estrat.split(marcador, y)
    else:
        raise ValueError(f"Tipo de partición desconocido '{tipo}': use 'espacial' o 'aleatoria'")
