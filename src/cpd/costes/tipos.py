"""Enumeraciones del modelo de costes (M2): nivel Tier, refrigeración, terreno y presets."""

from __future__ import annotations

from enum import StrEnum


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
    """Tamaños predefinidos del CPD (panel lateral del dashboard)."""

    EDGE = "edge"
    EMPRESA = "empresa"
    HYPERSCALE = "hyperscale"
