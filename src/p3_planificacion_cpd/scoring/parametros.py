"""Lectura y validación de `config/scoring.yaml`: indicadores, sentidos, pesos internos y tramos."""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from p3_planificacion_cpd.config import cargar_yaml
from p3_planificacion_cpd.enums import Dimension, Sentido

NOMBRE_CONFIG = "scoring"


class Metodo(StrEnum):
    """Forma de convertir un indicador en nota: por percentil o por tramos fijos."""

    PERCENTIL = "percentil"
    TRAMOS = "tramos"


@dataclass(frozen=True)
class IndicadorSpec:
    """Un indicador de silver, la dimensión a la que pertenece y cómo se puntúa."""

    columna: str
    dimension: Dimension
    sentido: Sentido
    metodo: Metodo
    peso: float


@dataclass(frozen=True)
class Tramo:
    """Tramo de una escala por umbrales: vale para valores < `hasta` (None = sin límite)."""

    hasta: float | None
    nota: float


@dataclass(frozen=True)
class Parametros:
    """Parámetros completos del modelo M1 ya validados."""

    indicadores: tuple[IndicadorSpec, ...]
    tramos: tuple[Tramo, ...]
    nota_min: float
    nota_max: float
    nota_neutra: float
    decimales: int

    def indicadores_de(self, dimension: Dimension) -> tuple[IndicadorSpec, ...]:
        """Indicadores de una dimensión, en el orden del YAML."""
        return tuple(ind for ind in self.indicadores if ind.dimension == dimension)


def _numero(valor: Any, contexto: str) -> float:
    """Comprueba que `valor` es un número finito y lo devuelve como float."""
    if isinstance(valor, bool) or not isinstance(valor, int | float) or not math.isfinite(valor):
        raise ValueError(f"{contexto} debe ser un número finito, no {valor!r}")
    return float(valor)


def _leer_tramos(
    crudos: list[dict[str, Any]], nota_min: float, nota_max: float
) -> tuple[Tramo, ...]:
    """Valida los tramos: umbrales crecientes, solo el último sin límite y notas en la escala."""
    tramos: list[Tramo] = []
    for posicion, crudo in enumerate(crudos):
        hasta = crudo.get("hasta")
        nota = _numero(crudo.get("nota"), f"La nota del tramo {posicion}")
        if not nota_min <= nota <= nota_max:
            raise ValueError(
                f"La nota del tramo {posicion} ({nota}) sale de [{nota_min}, {nota_max}]"
            )
        limite = None if hasta is None else _numero(hasta, f"El umbral del tramo {posicion}")
        tramos.append(Tramo(hasta=limite, nota=nota))
    limites = [t.hasta for t in tramos]
    if not tramos or limites[-1] is not None or None in limites[:-1]:
        raise ValueError("Los tramos deben acabar en uno sin 'hasta' y no tener otro sin límite")
    numericos = [x for x in limites if x is not None]
    if any(a >= b for a, b in zip(numericos, numericos[1:], strict=False)):
        raise ValueError("Los umbrales de los tramos deben ser estrictamente crecientes")
    return tuple(tramos)


def _leer_indicadores(crudo: dict[str, Any]) -> tuple[IndicadorSpec, ...]:
    """Convierte el bloque `dimensiones` en especificaciones y valida cada dimensión."""
    esperadas = {dim.value for dim in Dimension}
    if set(crudo) != esperadas:
        faltan, sobran = sorted(esperadas - set(crudo)), sorted(set(crudo) - esperadas)
        raise ValueError(f"Dimensiones de scoring.yaml: faltan {faltan}, sobran {sobran}")
    specs: list[IndicadorSpec] = []
    for nombre_dim, indicadores in crudo.items():
        if not isinstance(indicadores, dict) or not indicadores:
            raise ValueError(f"La dimensión '{nombre_dim}' debe tener al menos un indicador")
        for columna, definicion in indicadores.items():
            peso = _numero(definicion.get("peso"), f"El peso de {nombre_dim}.{columna}")
            if peso < 0:
                raise ValueError(f"El peso de {nombre_dim}.{columna} debe ser ≥ 0")
            specs.append(
                IndicadorSpec(
                    columna=str(columna),
                    dimension=Dimension(nombre_dim),
                    sentido=Sentido(definicion["sentido"]),
                    metodo=Metodo(definicion.get("metodo", Metodo.PERCENTIL)),
                    peso=peso,
                )
            )
    for dim in Dimension:
        if sum(s.peso for s in specs if s.dimension == dim) <= 0:
            raise ValueError(f"La suma de pesos internos de '{dim.value}' debe ser mayor que 0")
    columnas = [s.columna for s in specs]
    if len(set(columnas)) != len(columnas):
        raise ValueError("Una columna aparece en más de un indicador de scoring.yaml")
    return tuple(specs)


def cargar_parametros(config: dict[str, Any] | None = None) -> Parametros:
    """Devuelve los parámetros de M1 leídos de `config/scoring.yaml` (o de `config` si se pasa).

    Valida dimensiones, pesos internos ≥ 0 con suma > 0, tramos ordenados y nota neutra
    dentro de la escala. Lanza ValueError ante cualquier incoherencia.
    """
    cfg = cargar_yaml(NOMBRE_CONFIG) if config is None else config
    escala = cfg["escala"]
    nota_min = _numero(escala["nota_min"], "escala.nota_min")
    nota_max = _numero(escala["nota_max"], "escala.nota_max")
    nota_neutra = _numero(escala["nota_neutra"], "escala.nota_neutra")
    if not nota_min < nota_max or not nota_min <= nota_neutra <= nota_max:
        raise ValueError("La escala debe cumplir nota_min < nota_max y la neutra dentro de ella")
    indicadores = _leer_indicadores(cfg["dimensiones"])
    tramos = _leer_tramos(cfg["tramos_sismicos"], nota_min, nota_max)
    return Parametros(
        indicadores=indicadores,
        tramos=tramos,
        nota_min=nota_min,
        nota_max=nota_max,
        nota_neutra=nota_neutra,
        decimales=int(escala["decimales"]),
    )
