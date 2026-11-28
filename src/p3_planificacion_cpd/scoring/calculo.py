"""Cálculo de la nota territorial: notas por indicador y dimensión (caras) y pesos (barato).

El cálculo se separa en dos pasos para que el dashboard pueda cambiar los pesos entre
dimensiones sin volver a calcular percentiles:

1. `preparar_notas`: percentiles y tramos sobre todos los municipios -> notas por indicador y
   por dimensión (sin redondear).
2. `aplicar_pesos`: media ponderada de las dimensiones, redondeo y ranking.

No hay entrenamiento: las funciones son deterministas y no ajustan nada a los datos.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass

import numpy as np
import pandas as pd

from p3_planificacion_cpd.config import cargar_pesos
from p3_planificacion_cpd.enums import Dimension, Sentido
from p3_planificacion_cpd.scoring.parametros import (
    IndicadorSpec,
    Metodo,
    Parametros,
    Tramo,
    cargar_parametros,
)

PREFIJO_NOTA = "nota_"
COLUMNA_GLOBAL = "nota_global"
COLUMNA_RANKING = "ranking"
COLUMNA_NEUTROS = "n_indicadores_neutros"
COLUMNAS_IDENTIDAD = ("cod_ine", "nombre", "provincia")


@dataclass(frozen=True)
class NotasPrecalculadas:
    """Notas independientes de los pesos entre dimensiones, indexadas por `cod_ine`."""

    indicadores: pd.DataFrame  # una columna por indicador (con la nota neutra aplicada)
    dimensiones: pd.DataFrame  # una columna por dimensión, sin redondear
    neutros: pd.Series  # nº de indicadores sin dato que recibieron la nota neutra


def nota_por_percentil(
    valores: pd.Series, sentido: Sentido, nota_min: float, nota_max: float
) -> pd.Series:
    """Nota `min + (max - min) · rango_percentil` del indicador; los NaN siguen siendo NaN.

    El rango percentil usa el método promedio para empates (`rank(pct=True)`). Si el sentido
    es «menor es mejor» el orden se invierte: el valor más bajo recibe la nota más alta.
    """
    rango = valores.rank(method="average", pct=True, ascending=sentido == Sentido.MAYOR_MEJOR)
    return nota_min + (nota_max - nota_min) * rango


def nota_por_tramos(valores: pd.Series, tramos: tuple[Tramo, ...]) -> pd.Series:
    """Nota del tramo al que pertenece cada valor (umbral superior excluido); NaN se conserva."""
    limites = np.array([t.hasta for t in tramos[:-1]], dtype=float)
    notas = np.array([t.nota for t in tramos], dtype=float)
    posicion = np.searchsorted(limites, valores.to_numpy(dtype=float), side="right")
    resultado = pd.Series(notas[posicion], index=valores.index, dtype=float)
    return resultado.where(valores.notna())


def _nota_indicador(tabla: pd.DataFrame, spec: IndicadorSpec, params: Parametros) -> pd.Series:
    """Nota 1-10 sin imputar de un indicador según su método."""
    valores = tabla[spec.columna].astype(float)
    if spec.metodo == Metodo.TRAMOS:
        return nota_por_tramos(valores, params.tramos)
    return nota_por_percentil(valores, spec.sentido, params.nota_min, params.nota_max)


def media_ponderada(tabla: pd.DataFrame, pesos: Mapping[str, float]) -> pd.Series:
    """Media de las columnas de `pesos` ponderada por sus valores (que se normalizan)."""
    columnas = list(pesos)
    vector = np.array([pesos[c] for c in columnas], dtype=float)
    total = vector.sum()
    if total <= 0:
        raise ValueError("La suma de pesos debe ser mayor que 0")
    return pd.Series(tabla[columnas].to_numpy(dtype=float) @ (vector / total), index=tabla.index)


def preparar_notas(tabla: pd.DataFrame, params: Parametros | None = None) -> NotasPrecalculadas:
    """Calcula las notas por indicador y dimensión sobre todos los municipios de `tabla`.

    `tabla` debe traer `cod_ine` (único) y las columnas de los indicadores. Los indicadores
    sin dato reciben la nota neutra y se cuentan en `neutros`. Es la parte cara: se hace una
    vez y se reutiliza con cualquier juego de pesos de dimensión.
    """
    params = params or cargar_parametros()
    _validar_entrada(tabla, params)
    base = tabla.set_index("cod_ine")
    sin_imputar = pd.DataFrame(
        {spec.columna: _nota_indicador(base, spec, params) for spec in params.indicadores}
    )
    neutros = sin_imputar.isna().sum(axis=1).astype(int)
    indicadores = sin_imputar.fillna(params.nota_neutra)
    dimensiones = pd.DataFrame(
        {
            dim.value: media_ponderada(
                indicadores, {s.columna: s.peso for s in params.indicadores_de(dim)}
            )
            for dim in Dimension
        }
    )
    return NotasPrecalculadas(indicadores=indicadores, dimensiones=dimensiones, neutros=neutros)


def validar_pesos_dimension(pesos: Mapping[Dimension | str, float]) -> dict[Dimension, float]:
    """Comprueba que hay un peso finito ≥ 0 por dimensión, con suma > 0, y lo normaliza a enum."""
    normalizados = {Dimension(clave): peso for clave, peso in pesos.items()}
    if set(normalizados) != set(Dimension):
        raise ValueError("Los pesos deben cubrir exactamente las 10 dimensiones")
    for dim, peso in normalizados.items():
        if isinstance(peso, bool) or not math.isfinite(peso) or peso < 0:
            raise ValueError(f"El peso de '{dim.value}' debe ser un número finito ≥ 0")
    if sum(normalizados.values()) <= 0:
        raise ValueError("La suma de los pesos de dimensión debe ser mayor que 0")
    return {dim: float(peso) for dim, peso in normalizados.items()}


def aplicar_pesos(
    notas: NotasPrecalculadas,
    identidad: pd.DataFrame,
    pesos: Mapping[Dimension | str, float] | None = None,
    params: Parametros | None = None,
) -> pd.DataFrame:
    """Combina las notas de dimensión con `pesos` (por defecto `config/pesos.yaml`).

    Devuelve `cod_ine`, nombre, provincia, `nota_<dimensión>` y `nota_global` redondeadas, el
    número de indicadores neutros y el `ranking` (1 = mejor), calculado sobre la nota global
    sin redondear con empates por el menor puesto. Los pesos no tienen que sumar 1.
    """
    params = params or cargar_parametros()
    pesos_validos = validar_pesos_dimension(cargar_pesos() if pesos is None else pesos)
    por_nombre = {dim.value: peso for dim, peso in pesos_validos.items()}
    global_sin_redondear = media_ponderada(notas.dimensiones, por_nombre)

    def redondear(serie: pd.Series) -> pd.Series:
        return serie.round(params.decimales).clip(params.nota_min, params.nota_max)

    columnas_texto = list(COLUMNAS_IDENTIDAD[1:])
    salida = identidad.set_index("cod_ine")[columnas_texto].loc[notas.dimensiones.index].copy()
    for dim in Dimension:
        salida[PREFIJO_NOTA + dim.value] = redondear(notas.dimensiones[dim.value])
    salida[COLUMNA_GLOBAL] = redondear(global_sin_redondear)
    salida[COLUMNA_RANKING] = global_sin_redondear.rank(method="min", ascending=False).astype(int)
    salida[COLUMNA_NEUTROS] = notas.neutros
    return salida.reset_index()


def calcular_nota(
    tabla: pd.DataFrame,
    pesos: Mapping[Dimension | str, float] | None = None,
    params: Parametros | None = None,
) -> pd.DataFrame:
    """Nota 1-10 de cada municipio: percentiles/tramos por indicador y medias ponderadas.

    `tabla` es la capa silver de indicadores (una fila por `cod_ine`). Los percentiles se
    calculan sobre todas sus filas. Equivale a `preparar_notas` + `aplicar_pesos`.
    """
    params = params or cargar_parametros()
    return aplicar_pesos(preparar_notas(tabla, params), tabla, pesos, params)


def _validar_entrada(tabla: pd.DataFrame, params: Parametros) -> None:
    """Falla si faltan columnas o hay `cod_ine` duplicados o nulos."""
    requeridas = [*COLUMNAS_IDENTIDAD, *(s.columna for s in params.indicadores)]
    faltan = [c for c in requeridas if c not in tabla.columns]
    if faltan:
        raise ValueError(f"Faltan columnas en la tabla de indicadores: {faltan}")
    if tabla["cod_ine"].isna().any() or tabla["cod_ine"].duplicated().any():
        raise ValueError("`cod_ine` debe ser único y no nulo")
