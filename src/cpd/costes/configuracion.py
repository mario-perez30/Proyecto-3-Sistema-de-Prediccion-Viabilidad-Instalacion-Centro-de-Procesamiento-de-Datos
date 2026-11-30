"""Configuración del CPD para el modelo de costes y magnitudes físicas derivadas.

``ConfiguracionCPD`` **contiene** el ``ParametrosCPD`` de ``cpd.viabilidad`` (potencia de TI,
PUE y factor de carga) y le añade lo que solo necesitan los costes: nivel Tier, refrigeración,
compra o alquiler del suelo, vida útil, fotovoltaica propia, ingreso y escenario de crisis.
Así el dashboard usa un único objeto para puntuar (M1) y para costear (M2).

**PUE.** En ``ParametrosCPD`` el PUE es el valor *nominal* que elige el usuario. En costes se
interpreta como el PUE al clima de referencia (``SupuestosCostes.grados_dia_referencia``) y el
modelo lo corrige municipio a municipio con sus grados-día de refrigeración (ver ``ajustes``).
Si el usuario no lo fija, ``crear`` toma el PUE base de la refrigeración elegida.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import Any

from cpd.costes.supuestos import SUPUESTOS, SupuestosCostes
from cpd.costes.tipos import PresetTamano, Refrigeracion, Terreno, Tier
from cpd.viabilidad import ParametrosCPD

PUE_MINIMO_FISICO = 1.0  # el PUE no puede ser menor que 1 por definición
KW_POR_MW = 1000.0
CAMPOS_DE_PARAMETROS = ("potencia_it_mw", "pue", "factor_carga")
VIDA_UTIL_POR_DEFECTO_ANIOS = 15
FACTOR_CARGA_POR_DEFECTO = 0.75  # el mismo que ``ParametrosCPD``

#: Tamaños de ejemplo del panel lateral. El PUE de cada uno es el base de su refrigeración.
PRESETS: dict[PresetTamano, dict[str, Any]] = {
    PresetTamano.EDGE: dict(
        potencia_it_mw=1, tier=Tier.II, refrigeracion=Refrigeracion.AIRE, factor_carga=0.6
    ),
    PresetTamano.EMPRESA: dict(
        potencia_it_mw=10, tier=Tier.III, refrigeracion=Refrigeracion.AIRE, factor_carga=0.7
    ),
    PresetTamano.HYPERSCALE: dict(
        potencia_it_mw=100,
        tier=Tier.III,
        refrigeracion=Refrigeracion.EVAPORATIVA,
        factor_carga=0.8,
    ),
}


@dataclass(frozen=True)
class ConfiguracionCPD:
    """CPD que se costea: los parámetros de Mario más tier, refrigeración, terreno y opciones.

    ``fv_mwp`` es la fotovoltaica propia (MWp); ``ingreso_eur_kw_mes`` activa el ROI;
    ``incluir_equipos_ti`` suma servidores y racks al CAPEX; ``escenario_crisis`` sustituye el
    precio de los primeros años por el de la crisis de 2022.
    """

    cpd: ParametrosCPD
    tier: Tier
    refrigeracion: Refrigeracion
    terreno: Terreno = Terreno.COMPRA
    vida_util_anios: int = VIDA_UTIL_POR_DEFECTO_ANIOS
    fv_mwp: float = 0.0
    ingreso_eur_kw_mes: float | None = None
    incluir_equipos_ti: bool = False
    escenario_crisis: bool = False

    def __post_init__(self) -> None:
        # Frozen: se normalizan los enums y se copia el ParametrosCPD (mutable) por seguridad.
        object.__setattr__(self, "cpd", replace(self.cpd))
        object.__setattr__(self, "tier", Tier(self.tier))
        object.__setattr__(self, "refrigeracion", Refrigeracion(self.refrigeracion))
        object.__setattr__(self, "terreno", Terreno(self.terreno))
        if not self.potencia_it_mw > 0:
            raise ValueError(f"potencia_it_mw debe ser > 0, no {self.potencia_it_mw}")
        if not 0 < self.factor_carga <= 1:
            raise ValueError(f"factor_carga debe estar en (0, 1], no {self.factor_carga}")
        if self.pue < PUE_MINIMO_FISICO:
            raise ValueError(f"pue debe ser >= 1, no {self.pue}")
        if self.vida_util_anios < 1:
            raise ValueError(f"vida_util_anios debe ser >= 1, no {self.vida_util_anios}")
        if self.fv_mwp < 0:
            raise ValueError(f"fv_mwp debe ser >= 0, no {self.fv_mwp}")
        if self.ingreso_eur_kw_mes is not None and self.ingreso_eur_kw_mes < 0:
            raise ValueError(f"ingreso_eur_kw_mes debe ser >= 0, no {self.ingreso_eur_kw_mes}")

    @property
    def potencia_it_mw(self) -> float:
        return self.cpd.potencia_it_mw

    @property
    def pue(self) -> float:
        return self.cpd.pue

    @property
    def factor_carga(self) -> float:
        return self.cpd.factor_carga

    @classmethod
    def crear(
        cls,
        potencia_it_mw: float,
        tier: Tier | str,
        refrigeracion: Refrigeracion | str,
        factor_carga: float = FACTOR_CARGA_POR_DEFECTO,
        pue: float | None = None,
        supuestos: SupuestosCostes = SUPUESTOS,
        **opciones: Any,
    ) -> ConfiguracionCPD:
        """Crea la configuración; sin ``pue`` usa el nominal de la refrigeración elegida."""
        refrigeracion = Refrigeracion(refrigeracion)
        if pue is None:
            pue = supuestos.tipos_refrigeracion[refrigeracion].pue_base
        parametros = ParametrosCPD(
            potencia_it_mw=potencia_it_mw, pue=pue, factor_carga=factor_carga
        )
        return cls(cpd=parametros, tier=Tier(tier), refrigeracion=refrigeracion, **opciones)

    @classmethod
    def desde_preset(
        cls,
        preset: PresetTamano | str,
        supuestos: SupuestosCostes = SUPUESTOS,
        **cambios: Any,
    ) -> ConfiguracionCPD:
        """Configuración de un preset de ``PRESETS``; ``cambios`` sobrescribe cualquier campo."""
        try:
            clave = PresetTamano(preset)
        except ValueError:
            disponibles = sorted(p.value for p in PresetTamano)
            raise ValueError(f"preset desconocido '{preset}'; disponibles: {disponibles}") from None
        return cls.crear(**{**PRESETS[clave], "supuestos": supuestos, **cambios})

    def con(self, **cambios: Any) -> ConfiguracionCPD:
        """Copia con algún campo cambiado (propio o de ``ParametrosCPD``)."""
        de_parametros = {k: cambios.pop(k) for k in CAMPOS_DE_PARAMETROS if k in cambios}
        parametros = replace(self.cpd, **de_parametros)
        return replace(self, cpd=parametros, **cambios)


@dataclass(frozen=True)
class DerivadosCPD:
    """Magnitudes físicas del CPD derivadas de la potencia mediante ratios."""

    parcela_m2: float
    edificio_m2: float
    racks: int
    servidores: int
    fte: float


def derivar(config: ConfiguracionCPD, supuestos: SupuestosCostes = SUPUESTOS) -> DerivadosCPD:
    """Superficie de parcela y edificio, racks, servidores y plantilla de un CPD."""
    potencia = config.potencia_it_mw
    kw_rack = supuestos.tipos_refrigeracion[config.refrigeracion].kw_por_rack
    racks = math.ceil(round(potencia * KW_POR_MW / kw_rack, 9))
    return DerivadosCPD(
        parcela_m2=potencia * supuestos.parcela_m2_por_mw,
        edificio_m2=potencia * supuestos.edificio_m2_por_mw,
        racks=racks,
        servidores=int(racks * supuestos.servidores_por_rack),
        fte=max(supuestos.fte_minimo, supuestos.fte_por_mw * potencia),
    )
