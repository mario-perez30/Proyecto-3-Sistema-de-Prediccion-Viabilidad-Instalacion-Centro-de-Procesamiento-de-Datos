"""Estabilidad del ranking ante los pesos de las dimensiones (análisis de sensibilidad).

Los pesos de la puntuación (``viabilidad.PESOS_DIMENSION``) son una elección razonada, no un
dato medido, y se revisaron con los mismos CPD con los que se valida. Para saber cuánto depende
el ranking de esa elección se sortean muchas combinaciones de pesos **alrededor** de los
oficiales (distribución de Dirichlet: siempre positivos y sumando 1; con ``CONCENTRACION = 40``
un peso del 20 % varía, en una desviación típica, entre el 14 % y el 26 %) y se recalcula el
puesto de cada candidato. Es la misma idea que las bandas de error de las previsiones de Mario:
el resultado no es un único puesto sino un intervalo.

Las notas por dimensión no cambian con los pesos, así que basta con recombinarlas: una
multiplicación de matrices, sin volver a normalizar nada.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

#: Cuanto mayor, más se parecen los pesos sorteados a los oficiales.
CONCENTRACION = 40.0
SIMULACIONES = 500
SEMILLA = 42
TOPS = (10, 50)


def pesos_simulados(
    pesos: dict[str, float],
    simulaciones: int = SIMULACIONES,
    concentracion: float = CONCENTRACION,
    semilla: int = SEMILLA,
) -> pd.DataFrame:
    """Combinaciones de pesos (una por fila, suman 1) sorteadas alrededor de ``pesos``."""
    activos = {d: p for d, p in pesos.items() if p > 0}
    if not activos:
        raise ValueError("Ningún peso es mayor que 0")
    base = np.array(list(activos.values()), dtype=float)
    base = base / base.sum()
    rng = np.random.default_rng(semilla)
    return pd.DataFrame(
        rng.dirichlet(base * concentracion, size=simulaciones), columns=list(activos)
    )


def estabilidad(
    tabla: pd.DataFrame,
    pesos: dict[str, float],
    simulaciones: int = SIMULACIONES,
    concentracion: float = CONCENTRACION,
    semilla: int = SEMILLA,
) -> pd.DataFrame:
    """Rango de puestos y probabilidad de estar arriba de cada candidato de ``tabla``.

    Args:
        tabla: salida de ``viabilidad.puntuar`` (``nota_<dimension>``, ``excluido``, ``ranking``).
        pesos: pesos de las dimensiones con los que se puntuó.

    Returns:
        Una fila por candidato: ``codigo_ine``, ``ranking`` (con los pesos oficiales),
        ``puesto_p05``, ``puesto_p50``, ``puesto_p95`` y ``prob_top<N>`` para cada N de
        ``TOPS`` (fracción de simulaciones en que queda entre los N primeros).
    """
    candidatos = tabla[~tabla["excluido"]]
    dimensiones = [d for d, p in pesos.items() if p > 0 and f"nota_{d}" in candidatos]
    muestras = pesos_simulados(
        {d: pesos[d] for d in dimensiones}, simulaciones, concentracion, semilla
    )
    notas = candidatos[[f"nota_{d}" for d in dimensiones]].to_numpy(dtype=float)
    puntuaciones = notas @ muestras[dimensiones].to_numpy().T  # candidatos x simulaciones
    # Puesto 1 = mayor puntuación; empates con el mismo puesto (método "min").
    puestos = pd.DataFrame(puntuaciones).rank(ascending=False, method="min").to_numpy()
    resultado = pd.DataFrame(
        {
            "codigo_ine": candidatos["codigo_ine"].to_numpy(),
            "ranking": candidatos["ranking"].to_numpy(),
            "puesto_p05": np.percentile(puestos, 5, axis=1),
            "puesto_p50": np.percentile(puestos, 50, axis=1),
            "puesto_p95": np.percentile(puestos, 95, axis=1),
        }
    )
    for top in TOPS:
        resultado[f"prob_top{top}"] = (puestos <= top).mean(axis=1)
    return resultado.sort_values("ranking").reset_index(drop=True)


COLUMNAS_TABLA = ("puesto_p05", "puesto_p95", "prob_top10")


def anadir_a_tabla(
    tabla: pd.DataFrame,
    pesos: dict[str, float],
    simulaciones: int = SIMULACIONES,
    concentracion: float = CONCENTRACION,
    semilla: int = SEMILLA,
) -> pd.DataFrame:
    """Copia de ``tabla`` con el rango de puestos (p05-p95) y la probabilidad de top 10.

    Los excluidos quedan sin valor. Es lo que muestra el dashboard junto al puesto: con pesos
    discutibles, el rango es más honesto que un único puesto.
    """
    estab = estabilidad(tabla, pesos, simulaciones, concentracion, semilla)
    return tabla.merge(estab[["codigo_ine", *COLUMNAS_TABLA]], on="codigo_ine", how="left")


def resumir(estab: pd.DataFrame, top: int = TOPS[0]) -> dict:
    """Cifras para el informe: cuántos del top oficial siguen arriba al mover los pesos."""
    oficiales = estab[estab["ranking"] <= top]
    return {
        "simulaciones": SIMULACIONES,
        "concentracion": CONCENTRACION,
        f"top{top}_oficial": int(len(oficiales)),
        f"top{top}_con_prob_mayor_50": int((oficiales[f"prob_top{top}"] > 0.5).sum()),
        f"prob_top{top}_media_del_top{top}_oficial": round(
            float(oficiales[f"prob_top{top}"].mean()), 3
        ),
        "mediana_amplitud_p05_p95_top50": float(
            (
                estab[estab["ranking"] <= 50]["puesto_p95"]
                - estab[estab["ranking"] <= 50]["puesto_p05"]
            ).median()
        ),
    }
