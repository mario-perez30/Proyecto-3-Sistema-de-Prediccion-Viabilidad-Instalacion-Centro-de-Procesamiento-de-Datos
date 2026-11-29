"""Parámetros del CPD, valores derivados y supuestos de costes (leídos de `config/costes.yaml`)."""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import Any, Self

from p3_planificacion_cpd.config import cargar_yaml
from p3_planificacion_cpd.enums import PresetTamano, Refrigeracion, Terreno, Tier

NOMBRE_CONFIG = "costes"
NOMBRE_PRESETS = "presets"
PUE_MINIMO_FISICO = 1.0  # el PUE no puede ser menor que 1 por definición
KW_POR_MW = 1000.0


@dataclass(frozen=True)
class ParametrosCPD:
    """Entradas del usuario para dimensionar el CPD (D08).

    `pue_objetivo` sustituye al PUE base de la refrigeración; `fv_mwp` es la fotovoltaica
    propia; `ingreso_eur_kw_mes` activa el ROI; `incluir_equipos_ti` suma servidores y racks.
    """

    potencia_it_mw: float
    tier: Tier
    refrigeracion: Refrigeracion
    uso: float
    vida_util_anios: int
    terreno: Terreno
    pue_objetivo: float | None = None
    fv_mwp: float = 0.0
    ingreso_eur_kw_mes: float | None = None
    incluir_equipos_ti: bool = False
    escenario_crisis: bool = False

    def __post_init__(self) -> None:
        # Las cadenas se convierten a enum (frozen: se usa object.__setattr__).
        object.__setattr__(self, "tier", Tier(self.tier))
        object.__setattr__(self, "refrigeracion", Refrigeracion(self.refrigeracion))
        object.__setattr__(self, "terreno", Terreno(self.terreno))
        if not self.potencia_it_mw > 0:
            raise ValueError(f"potencia_it_mw debe ser > 0, no {self.potencia_it_mw}")
        if not 0 < self.uso <= 1:
            raise ValueError(f"uso debe estar en (0, 1], no {self.uso}")
        if self.vida_util_anios < 1:
            raise ValueError(f"vida_util_anios debe ser >= 1, no {self.vida_util_anios}")
        if self.fv_mwp < 0:
            raise ValueError(f"fv_mwp debe ser >= 0, no {self.fv_mwp}")
        if self.pue_objetivo is not None and self.pue_objetivo < PUE_MINIMO_FISICO:
            raise ValueError(f"pue_objetivo debe ser >= 1, no {self.pue_objetivo}")
        if self.ingreso_eur_kw_mes is not None and self.ingreso_eur_kw_mes < 0:
            raise ValueError(f"ingreso_eur_kw_mes debe ser >= 0, no {self.ingreso_eur_kw_mes}")

    @classmethod
    def desde_preset(cls, preset: PresetTamano | str, **cambios: Any) -> Self:
        """Crea los parámetros de un preset de `config/presets.yaml`; `cambios` los sobrescribe."""
        presets = cargar_yaml(NOMBRE_PRESETS)
        clave = str(preset)
        if clave not in presets:
            raise ValueError(f"preset desconocido '{preset}'; disponibles: {sorted(presets)}")
        datos = {**presets[clave], "terreno": Terreno.COMPRA, **cambios}
        return cls(**datos)

    def con(self, **cambios: Any) -> Self:
        """Copia con algún campo cambiado."""
        return replace(self, **cambios)


@dataclass(frozen=True)
class TramosFactor:
    """Factor por tramos: `desde[i]` incluido y el siguiente límite excluido (D130)."""

    desde: tuple[float, ...]
    factor: tuple[float, ...]


@dataclass(frozen=True)
class TipoRefrigeracion:
    """PUE y WUE de una refrigeración a la temperatura de referencia y su sensibilidad por °C."""

    pue_base: float
    pue_sens_c: float
    wue_base: float
    wue_sens_c: float


@dataclass(frozen=True)
class PrecioPlano:
    """Precio de reserva (€/MWh) si falta la previsión de M3."""

    central: float
    bajo: float
    alto: float
    anio_inicio: int
    anios: int
    precio_crisis: float
    anios_crisis: int


@dataclass(frozen=True)
class SupuestosCostes:
    """Todos los supuestos numéricos del modelo M2 (ver `config/costes.yaml` para fuentes)."""

    horas_anio: float
    tasa_descuento: float
    ipc_anual: float
    parcela_m2_por_mw: float
    edificio_m2_por_mw: float
    kw_por_rack: dict[Refrigeracion, float]
    servidores_por_rack: float
    fte_por_mw: float
    fte_minimo: float
    temperatura_referencia_c: float
    pue_minimo: float
    pue_maximo: float
    tipos_refrigeracion: dict[Refrigeracion, TipoRefrigeracion]
    coste_mw_base_eur: float
    factor_tier: dict[Tier, float]
    factor_pendiente: TramosFactor
    factor_sismico: TramosFactor
    factor_optimista: float
    factor_pesimista: float
    coste_posicion_eur: float
    coste_linea_eur_km: float
    umbral_potencia_400kv_mw: float
    radio_400kv_km: float
    sobrecoste_sin_400kv_eur: float
    potencia_distribucion_mw: float
    coste_distribucion_eur: float
    factor_industrial: float
    rentabilidad_alquiler: float
    coste_servidor_eur: float
    coste_rack_eur: float
    horas_equivalentes_fv: float
    capex_fv_eur_mwp: float
    peajes_cargos_eur_mwh: float
    precio_plano: PrecioPlano
    mantenimiento_pct_capex: float
    otros_pct_capex: float
    factor_coste_empresa: float
    factor_emision_nacional_t_mwh: float
    pct_renovable_nacional: float
    peso_local_emisiones: float
    avisos_potencia_conexion_mw: float
    avisos_distancia_conexion_km: float
    avisos_estres_hidrico: float
    avisos_sismicidad_g: float
    avisos_potencia_400kv_mw: float
    avisos_distancia_400kv_km: float


@dataclass(frozen=True)
class DerivadosCPD:
    """Magnitudes físicas del CPD derivadas de la potencia mediante ratios."""

    parcela_m2: float
    edificio_m2: float
    racks: int
    servidores: int
    fte: float


def derivar(params: ParametrosCPD, supuestos: SupuestosCostes) -> DerivadosCPD:
    """Superficie de parcela y edificio, racks, servidores y plantilla de un CPD."""
    potencia = params.potencia_it_mw
    kw_rack = supuestos.kw_por_rack[params.refrigeracion]
    racks = math.ceil(round(potencia * KW_POR_MW / kw_rack, 9))
    return DerivadosCPD(
        parcela_m2=potencia * supuestos.parcela_m2_por_mw,
        edificio_m2=potencia * supuestos.edificio_m2_por_mw,
        racks=racks,
        servidores=int(racks * supuestos.servidores_por_rack),
        fte=max(supuestos.fte_minimo, supuestos.fte_por_mw * potencia),
    )


def _valor(cfg: dict[str, Any], seccion: str, clave: str) -> Any:
    try:
        return cfg[seccion][clave]["valor"]
    except (KeyError, TypeError) as error:
        raise ValueError(f"Falta el supuesto '{seccion}.{clave}' en config/costes.yaml") from error


def _tramos(cfg: dict[str, Any], seccion: str, clave: str) -> TramosFactor:
    bruto = _valor(cfg, seccion, clave)
    desde = tuple(float(x) for x in bruto["desde"])
    factor = tuple(float(x) for x in bruto["factor"])
    if len(desde) != len(factor) or not desde:
        raise ValueError(f"'{seccion}.{clave}': desde y factor deben tener la misma longitud")
    if any(b <= a for a, b in zip(desde, desde[1:], strict=False)):
        raise ValueError(f"'{seccion}.{clave}': los límites 'desde' deben ser de orden creciente")
    return TramosFactor(desde, factor)


def _por_enum[E: (Tier, Refrigeracion)](
    cfg: dict[str, Any], seccion: str, clave: str, enum: type[E]
) -> dict[E, float]:
    bruto = _valor(cfg, seccion, clave)
    faltan = [m.value for m in enum if m.value not in bruto]
    if faltan:
        raise ValueError(f"'{seccion}.{clave}' no define: {', '.join(faltan)}")
    return {miembro: float(bruto[miembro.value]) for miembro in enum}


def supuestos_desde_dict(cfg: dict[str, Any]) -> SupuestosCostes:
    """Construye los supuestos validando que cada clave exista; falla con su nombre si no."""
    tipos = _valor(cfg, "refrigeracion", "tipos")
    faltan = [r.value for r in Refrigeracion if r.value not in tipos]
    if faltan:
        raise ValueError(f"'refrigeracion.tipos' no define: {', '.join(faltan)}")
    plano = _valor(cfg, "energia", "precio_plano_eur_mwh")

    def v(seccion: str, clave: str) -> float:
        return float(_valor(cfg, seccion, clave))

    return SupuestosCostes(
        horas_anio=v("general", "horas_anio"),
        tasa_descuento=v("general", "tasa_descuento"),
        ipc_anual=v("general", "ipc_anual"),
        parcela_m2_por_mw=v("ratios", "parcela_m2_por_mw"),
        edificio_m2_por_mw=v("ratios", "edificio_m2_por_mw"),
        kw_por_rack=_por_enum(cfg, "ratios", "kw_por_rack", Refrigeracion),
        servidores_por_rack=v("ratios", "servidores_por_rack"),
        fte_por_mw=v("ratios", "fte_por_mw"),
        fte_minimo=v("ratios", "fte_minimo"),
        temperatura_referencia_c=v("refrigeracion", "temperatura_referencia_c"),
        pue_minimo=v("refrigeracion", "pue_minimo"),
        pue_maximo=v("refrigeracion", "pue_maximo"),
        tipos_refrigeracion={
            Refrigeracion(nombre): TipoRefrigeracion(**{k: float(x) for k, x in datos.items()})
            for nombre, datos in tipos.items()
        },
        coste_mw_base_eur=v("capex", "coste_mw_base_eur"),
        factor_tier=_por_enum(cfg, "capex", "factor_tier", Tier),
        factor_pendiente=_tramos(cfg, "capex", "factor_pendiente"),
        factor_sismico=_tramos(cfg, "capex", "factor_sismico"),
        factor_optimista=v("capex", "factor_optimista"),
        factor_pesimista=v("capex", "factor_pesimista"),
        coste_posicion_eur=v("conexion", "coste_posicion_eur"),
        coste_linea_eur_km=v("conexion", "coste_linea_eur_km"),
        umbral_potencia_400kv_mw=v("conexion", "umbral_potencia_400kv_mw"),
        radio_400kv_km=v("conexion", "radio_400kv_km"),
        sobrecoste_sin_400kv_eur=v("conexion", "sobrecoste_sin_400kv_eur"),
        potencia_distribucion_mw=v("conexion", "potencia_distribucion_mw"),
        coste_distribucion_eur=v("conexion", "coste_distribucion_eur"),
        factor_industrial=v("suelo", "factor_industrial"),
        rentabilidad_alquiler=v("suelo", "rentabilidad_alquiler"),
        coste_servidor_eur=v("equipos_ti", "coste_servidor_eur"),
        coste_rack_eur=v("equipos_ti", "coste_rack_eur"),
        horas_equivalentes_fv=v("fotovoltaica", "horas_equivalentes_h"),
        capex_fv_eur_mwp=v("fotovoltaica", "capex_eur_mwp"),
        peajes_cargos_eur_mwh=v("energia", "peajes_cargos_eur_mwh"),
        precio_plano=PrecioPlano(
            central=float(plano["central"]),
            bajo=float(plano["bajo"]),
            alto=float(plano["alto"]),
            anio_inicio=int(_valor(cfg, "energia", "anio_inicio_plano")),
            anios=int(_valor(cfg, "energia", "anios_plano")),
            precio_crisis=v("energia", "precio_crisis_eur_mwh"),
            anios_crisis=int(_valor(cfg, "energia", "anios_crisis")),
        ),
        mantenimiento_pct_capex=v("opex", "mantenimiento_pct_capex"),
        otros_pct_capex=v("opex", "otros_pct_capex"),
        factor_coste_empresa=v("opex", "factor_coste_empresa"),
        factor_emision_nacional_t_mwh=v("emisiones", "factor_nacional_t_mwh"),
        pct_renovable_nacional=v("emisiones", "pct_renovable_nacional"),
        peso_local_emisiones=v("emisiones", "peso_local"),
        avisos_potencia_conexion_mw=v("avisos", "potencia_conexion_costosa_mw"),
        avisos_distancia_conexion_km=v("avisos", "distancia_conexion_costosa_km"),
        avisos_estres_hidrico=v("avisos", "estres_hidrico_riesgo"),
        avisos_sismicidad_g=v("avisos", "sismicidad_refuerzo_g"),
        avisos_potencia_400kv_mw=v("avisos", "potencia_400kv_mw"),
        avisos_distancia_400kv_km=v("avisos", "distancia_400kv_km"),
    )


def cargar_supuestos() -> SupuestosCostes:
    """Lee y valida `config/costes.yaml`."""
    return supuestos_desde_dict(cargar_yaml(NOMBRE_CONFIG))
