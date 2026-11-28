"""Carga de la configuración YAML de `config/` y validación de los pesos de las dimensiones."""

import math
from typing import Any

import yaml

from p3_planificacion_cpd import rutas
from p3_planificacion_cpd.enums import Dimension

NOMBRE_PESOS = "pesos"


def cargar_yaml(nombre: str) -> dict[str, Any]:
    """Lee `config/<nombre>.yaml` y devuelve su contenido como diccionario.

    Lanza FileNotFoundError si el fichero no existe y ValueError si su raíz no es un mapa.
    """
    ruta = rutas.CONFIG / f"{nombre}.yaml"
    if not ruta.is_file():
        raise FileNotFoundError(f"Falta el fichero de configuración '{nombre}': se esperaba {ruta}")
    with ruta.open(encoding="utf-8") as fichero:
        contenido = yaml.safe_load(fichero)
    if not isinstance(contenido, dict):
        raise ValueError(f"{ruta} debe contener un mapa clave-valor en su raíz")
    return contenido


def cargar_pesos() -> dict[Dimension, float]:
    """Devuelve el peso de cada dimensión leído de `config/pesos.yaml`.

    Valida que estén las 10 dimensiones y no haya claves desconocidas, que cada peso
    sea un número ≥ 0 y que la suma de los pesos sea > 0.
    """
    crudos = cargar_yaml(NOMBRE_PESOS)
    _validar_claves_pesos(crudos)
    pesos = {Dimension(clave): _validar_peso(clave, valor) for clave, valor in crudos.items()}
    if sum(pesos.values()) <= 0:
        raise ValueError(f"La suma de los pesos de {NOMBRE_PESOS}.yaml debe ser mayor que 0")
    return pesos


def _validar_claves_pesos(crudos: dict[str, Any]) -> None:
    """Comprueba que las claves son exactamente las dimensiones del enum `Dimension`."""
    esperadas = {dimension.value for dimension in Dimension}
    presentes = {str(clave) for clave in crudos}
    faltan = sorted(esperadas - presentes)
    sobran = sorted(presentes - esperadas)
    if faltan:
        raise ValueError(f"Faltan dimensiones en {NOMBRE_PESOS}.yaml: {', '.join(faltan)}")
    if sobran:
        raise ValueError(f"Dimensiones desconocidas en {NOMBRE_PESOS}.yaml: {', '.join(sobran)}")


def _validar_peso(clave: str, valor: Any) -> float:
    """Comprueba que el peso es un número finito ≥ 0 y lo devuelve como float."""
    if isinstance(valor, bool) or not isinstance(valor, int | float):
        raise ValueError(f"El peso de '{clave}' debe ser un número, no {valor!r}")
    if not math.isfinite(valor) or valor < 0:
        raise ValueError(f"El peso de '{clave}' debe ser un número ≥ 0, no {valor!r}")
    return float(valor)
