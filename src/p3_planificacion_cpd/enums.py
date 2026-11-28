"""Enumeraciones compartidas por la ingesta, los modelos y el dashboard.

Los valores son cadenas en minúscula sin acentos, las mismas que aparecen en `config/`.
"""

from enum import StrEnum


class Dimension(StrEnum):
    """Las 10 dimensiones que puntúan la viabilidad de un municipio para un CPD."""

    ENERGIA = "energia"
    RENOVABLES = "renovables"
    AGUA = "agua"
    CLIMA = "clima"
    CONECTIVIDAD = "conectividad"
    LATENCIA = "latencia"
    SISMICIDAD = "sismicidad"
    LOGISTICA = "logistica"
    TALENTO = "talento"
    TERRENO = "terreno"


class Tier(StrEnum):
    """Nivel de disponibilidad del CPD según la clasificación Uptime Institute (I a IV)."""

    I = "I"  # noqa: E741 (nombre del nivel, no una variable ambigua)
    II = "II"
    III = "III"
    IV = "IV"


class Refrigeracion(StrEnum):
    """Tecnología de refrigeración de la sala de servidores."""

    AIRE = "aire"
    EVAPORATIVA = "evaporativa"
    ADIABATICA = "adiabatica"
    INMERSION = "inmersion"


class Terreno(StrEnum):
    """Forma de disponer del suelo: comprado (CAPEX) o alquilado (OPEX)."""

    COMPRA = "compra"
    ALQUILER = "alquiler"


class PresetTamano(StrEnum):
    """Tamaños predefinidos del CPD en el panel lateral (definidos en `config/presets.yaml`)."""

    EDGE = "edge"
    EMPRESA = "empresa"
    HYPERSCALE = "hyperscale"


class Sentido(StrEnum):
    """Sentido en el que un indicador mejora: al subir o al bajar."""

    MAYOR_MEJOR = "mayor_mejor"
    MENOR_MEJOR = "menor_mejor"
