"""Parecido al mercado: cuánto se parece un municipio a los que ya tienen un CPD (modelo M4).

La validación M4 (:mod:`cpd.validacion`) entrena un clasificador que distingue los municipios con
CPD a partir de sus indicadores. Aquí se guarda, para cada municipio, su probabilidad **fuera de
muestra** con la partición espacial (el modelo que la calcula no ha visto su comunidad, así que
no se la sabe de memoria) y se pasa a percentil entre los 8.132 municipios: 95 significa que se
parece a donde ya hay CPD más que el 95 % de los municipios.

Complementa la nota de viabilidad sin sustituirla: la nota mide la **idoneidad del sitio** con
criterios explícitos y el parecido mide **dónde está hoy el mercado** (sección 4.13 del informe).
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from cpd import config

CARPETA = "validacion"
FICHERO = "probabilidad_municipios.csv"
CLAVE = "codigo_ine"
COLUMNA = "parecido_mercado"  # percentil 0-100 de la probabilidad
PERCENTIL_MAXIMO = 100
#: Ayuda de la ficha y del ranking (en castellano; se traduce al mostrarla).
TEXTO_AYUDA = (
    "Percentil, entre los 8.132 municipios, de la probabilidad de tener un CPD que da el modelo "
    "de aprendizaje automático (Random Forest) entrenado sin la comunidad del municipio. Mide "
    "dónde está hoy el mercado, no la idoneidad del sitio"
)


def tabla_probabilidades(
    codigos: pd.Series, probabilidad: np.ndarray, hay_cpd: np.ndarray
) -> pd.DataFrame:
    """Una fila por municipio: probabilidad fuera de muestra, su percentil y la etiqueta real."""
    if not len(codigos) == len(probabilidad) == len(hay_cpd):
        raise ValueError("codigos, probabilidad y hay_cpd deben tener la misma longitud")
    prob = pd.Series(np.asarray(probabilidad, dtype=float))
    return pd.DataFrame(
        {
            CLAVE: pd.Series(codigos).astype(str).to_numpy(),
            "prob_cpd": prob.to_numpy(),
            COLUMNA: (prob.rank(pct=True) * PERCENTIL_MAXIMO).to_numpy(),
            "hay_cpd": np.asarray(hay_cpd, dtype=int),
        }
    )


def _ruta(carpeta: Path | None) -> Path:
    return (carpeta or config.MODELS_DIR / CARPETA) / FICHERO


def escribir(probabilidades: pd.DataFrame, carpeta: Path | None = None) -> Path:
    """Guarda la tabla de :func:`tabla_probabilidades` en ``models/validacion``."""
    destino = _ruta(carpeta)
    destino.parent.mkdir(parents=True, exist_ok=True)
    probabilidades.to_csv(destino, index=False)
    return destino


def cargar(carpeta: Path | None = None) -> pd.DataFrame | None:
    """Probabilidades guardadas por ``python -m cpd validar``; ``None`` si aún no existen."""
    ruta = _ruta(carpeta)
    if not ruta.exists():
        return None
    return pd.read_csv(ruta, dtype={CLAVE: str})


def anadir_a_tabla(tabla: pd.DataFrame, probabilidades: pd.DataFrame | None) -> pd.DataFrame:
    """``tabla`` con la columna ``parecido_mercado`` (NaN si el municipio no tiene dato)."""
    if probabilidades is None:
        return tabla.assign(**{COLUMNA: np.nan})
    percentil = probabilidades.set_index(CLAVE)[COLUMNA]
    return tabla.assign(**{COLUMNA: tabla[CLAVE].astype(str).map(percentil).to_numpy()})
