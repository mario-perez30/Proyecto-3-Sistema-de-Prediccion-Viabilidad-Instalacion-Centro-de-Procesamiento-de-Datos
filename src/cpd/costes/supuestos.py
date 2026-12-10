"""Supuestos numéricos del modelo M2 (CAPEX y OPEX paramétrico).

Sustituyen al antiguo ``config/costes.yaml``: cada supuesto es un campo de una ``dataclass``
congelada con su valor por defecto y, encima, un comentario con unidad, tipo de fuente y año.
Las fuentes son **tipos de fuente** (índices de consultoras, Uptime Institute, regulación
de red, estadísticas oficiales) y no citan cifras exactas de un documento concreto: están
marcadas con ``~`` los valores que son órdenes de magnitud y no una cifra oficial, que
conviene contrastar antes de usarlos en una decisión real.

Para probar otros valores se crea una copia con ``dataclasses.replace(SUPUESTOS, ...)``.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from cpd.costes.tipos import Refrigeracion, Tier


@dataclass(frozen=True)
class TramosFactor:
    """Factor por tramos: ``desde[i]`` incluido y el siguiente límite excluido."""

    desde: tuple[float, ...]
    factor: tuple[float, ...]

    def __post_init__(self) -> None:
        if len(self.desde) != len(self.factor) or not self.desde:
            raise ValueError("desde y factor deben tener la misma longitud (y no estar vacíos)")
        if any(b <= a for a, b in zip(self.desde, self.desde[1:], strict=False)):
            raise ValueError("los límites 'desde' deben ser de orden creciente")


@dataclass(frozen=True)
class TipoRefrigeracion:
    """PUE y WUE de una refrigeración al clima de referencia, sensibilidad por °C y densidad.

    - ``pue_base``: PUE nominal (adimensional). ``pue_sens_c``: PUE por °C de temperatura media
      equivalente sobre la referencia.
    - ``wue_base`` (L/kWh de TI) y ``wue_sens_c`` (L/kWh por °C).
    - ``kw_por_rack``: densidad de potencia de TI por rack.
    """

    pue_base: float
    pue_sens_c: float
    wue_base: float
    wue_sens_c: float
    kw_por_rack: float


@dataclass(frozen=True)
class SupuestosCostes:
    """Todos los supuestos del modelo M2 con sus valores por defecto."""

    # --- General ---------------------------------------------------------------------------
    horas_anio: float = 8760  # h/año; calendario (365 días x 24 h)
    tasa_descuento: float = 0.05  # ~ tasa real típica de infraestructuras de larga vida, 2025
    ipc_anual: float = 0.02  # objetivo de inflación del BCE como supuesto de largo plazo

    # --- Ratios de dimensionamiento (~ órdenes de magnitud, 2024) ---------------------------
    parcela_m2_por_mw: float = 2500  # campus de colocación e hiperescala (con subestación propia)
    edificio_m2_por_mw: float = 1000  # densidad típica de sala y planta técnica de un CPD moderno
    servidores_por_rack: float = 16  # rack de 42U con servidores de 2U de uso general
    fte_por_mw: float = 1.0  # plantillas 24x7 de colocación (seguridad, mantenimiento), con escala
    fte_minimo: float = 2  # dotación mínima de un CPD pequeño

    # --- Clima y refrigeración (Uptime Institute, The Green Grid y operadores; ~, 2024) -------
    # El PUE/WUE base se define para un municipio con ``grados_dia_referencia`` °C·día de
    # refrigeración al año (suma anual de max(0, tmed - 21 °C), variable de Mario), lo que
    # equivale a una temperatura media anual de unos 15 °C. Cada ``grados_dia_por_grado_c``
    # °C·día de más o de menos equivalen a 1 °C de temperatura media, y a eso se aplican las
    # sensibilidades por °C. Ambas cifras salen de la recta grados-día ~ temperatura media de
    # los 8.132 municipios (clima_municipios.parquet de AEMET, 30-11-2026): pendiente 76,8
    # °C·día/°C, r = 0,88; a 15 °C (referencia de Arnau, mediana municipal) da 334 °C·día.
    grados_dia_referencia: float = 334.0  # °C·día/año a 15 °C de media
    grados_dia_por_grado_c: float = 77.0  # °C·día por °C de temperatura media
    pue_minimo: float = 1.05  # límite práctico (inmersión y free cooling en climas fríos)
    pue_maximo: float = 2.0  # techo razonable de refrigeración por aire en climas cálidos
    tipos_refrigeracion: dict[Refrigeracion, TipoRefrigeracion] = field(
        default_factory=lambda: {
            # Encuestas de PUE de Uptime Institute: industria ~1,5-1,6; hiperescala ~1,1-1,3.
            # kW por rack: encuestas de densidad (Uptime y operadores); inmersión admite mucho más.
            Refrigeracion.AIRE: TipoRefrigeracion(1.50, 0.015, 0.0, 0.0, 8),
            Refrigeracion.EVAPORATIVA: TipoRefrigeracion(1.25, 0.008, 1.8, 0.10, 10),
            Refrigeracion.ADIABATICA: TipoRefrigeracion(1.30, 0.010, 0.6, 0.04, 10),
            Refrigeracion.INMERSION: TipoRefrigeracion(1.08, 0.002, 0.0, 0.0, 40),
        }
    )

    # --- CAPEX del edificio (~, 2024) -------------------------------------------------------
    # Turner & Townsend, índice de coste de construcción de CPD 2025: Madrid 10,0 US$/W de TI
    # (edificio e instalaciones, sin suelo ni equipos TI), unos 8,9 M€/MW con el cambio medio
    # de 2025 (~1,12 US$/€). Antes se usaban 8,0 M€/MW, un 10 % por debajo de esa referencia.
    coste_mw_base_eur: float = 8_900_000  # €/MW de TI, Tier III, terreno llano, sin sismo
    # Niveles Tier de Uptime Institute y comparativas de coste por redundancia (relación aprox.).
    factor_tier: dict[Tier, float] = field(
        default_factory=lambda: {Tier.I: 0.65, Tier.II: 0.80, Tier.III: 1.00, Tier.IV: 1.35}
    )
    # Sobrecoste de movimiento de tierras y cimentación según la pendiente media (%).
    factor_pendiente: TramosFactor = TramosFactor(
        desde=(0, 5, 10, 15, 25), factor=(1.00, 1.03, 1.07, 1.12, 1.20)
    )
    # Tramos de aceleración básica (g) de la NCSE-02; sobrecoste de refuerzo estructural supuesto.
    factor_sismico: TramosFactor = TramosFactor(
        desde=(0.00, 0.04, 0.08, 0.12, 0.16), factor=(1.00, 1.01, 1.03, 1.05, 1.08)
    )
    # El rango (bajo y alto) ya no es un factor fijo: son los percentiles 5 y 95 de una
    # simulación de Monte Carlo (cpd.costes.incertidumbre).

    # --- Conexión eléctrica (costes unitarios de la regulación de transporte y distribución) -
    coste_posicion_eur: float = 3_000_000  # € por posición en la subestación ~
    coste_linea_eur_km: float = 600_000  # € por km de línea aérea de >= 220 kV ~
    umbral_potencia_400kv_mw: float = 100  # por encima de unos 100 MW se recurre a 400 kV
    radio_400kv_km: float = 40  # más allá no se considera una subestación de 400 kV cercana
    sobrecoste_sin_400kv_eur: float = 25_000_000  # subestación 400/220 kV con 2 transformadores ~
    # Decisión del usuario (Gate 3 de Arnau): por debajo de 10 MW se conecta a la red de
    # distribución con un coste fijo, sin depender de la distancia a 220 kV.
    potencia_distribucion_mw: float = 10
    coste_distribucion_eur: float = 1_500_000  # media tensión y centro de seccionamiento ~

    # --- Suelo (~, 2024) --------------------------------------------------------------------
    # El suelo industrial vale entre un tercio y la mitad del residencial (Ministerio de
    # Transportes y mercado); el precio de entrada es el del suelo urbano.
    factor_industrial: float = 0.5
    rentabilidad_alquiler: float = 0.06  # rentabilidad bruta típica del suelo industrial alquilado

    # --- Equipos TI y fotovoltaica (~, 2024) ------------------------------------------------
    coste_servidor_eur: float = 9_000  # servidor de uso general de 2U, precio de lista medio
    coste_rack_eur: float = 6_000  # armario, PDU y cableado estructurado
    horas_equivalentes_fv: float = 1700  # kWh/kWp/año, planta fija en la península (PVGIS)
    capex_fv_eur_mwp: float = 650_000  # planta a escala de servicios públicos (IRENA e IDAE)

    # --- Energía ----------------------------------------------------------------------------
    # Peajes de transporte y distribución y cargos del sistema para grandes consumidores en
    # alta tensión (CNMC, ~, 2025). Se suman al precio de mercado de la previsión de Mario.
    peajes_cargos_eur_mwh: float = 18
    # Escenario de crisis: media anual del spot de 2022 (Red Eléctrica) durante los primeros
    # ``anios_crisis`` años de la serie (decisión del usuario, Gate 3 de Arnau).
    precio_crisis_eur_mwh: float = 167.5
    anios_crisis: int = 2

    # --- Ingresos ---------------------------------------------------------------------------
    # Precio todo incluido por kW de TI vendido y mes (~, 2025): alquiler mayorista de colocation
    # en Madrid (~130 €/kW/mes) más la energía repercutida al cliente (~90 €/kW/mes con PUE 1,3
    # y ~100 €/MWh), porque el OPEX del modelo incluye la energía. M2 lo multiplica por el factor
    # de carga (solo se cobra lo vendido). Es el valor inicial del ROI en el dashboard.
    ingreso_colocation_eur_kw_mes: float = 220

    # --- Agua -------------------------------------------------------------------------------
    # Precio nacional de reserva si los indicadores no traen ``precio_agua_eur_m3`` (D103 de
    # Arnau: precio medio de abastecimiento y saneamiento, INE; ~, 2024).
    precio_agua_eur_m3: float = 1.09

    # --- OPEX (~, 2024-2025) ----------------------------------------------------------------
    mantenimiento_pct_capex: float = 0.02  # del CAPEX de edificio (2-4 % anual en CPD)
    otros_pct_capex: float = 0.01  # del CAPEX total: seguros, IBI y tasas locales
    factor_coste_empresa: float = (
        1.32  # cotización de empresa a la Seguridad Social (~30 %) y otros
    )

    # --- Emisiones (Red Eléctrica y CNMC, ~, 2024) ------------------------------------------
    factor_emision_nacional_t_mwh: float = 0.12  # t CO2/MWh de consumo de red, mix peninsular
    renovable_nacional: float = 0.50  # fracción renovable de la generación nacional
    peso_local_emisiones: float = 0.5  # 0 = solo mix nacional, 1 = solo el de la comunidad

    # --- Avisos (umbrales de decisión del proyecto) -----------------------------------------
    avisos_potencia_conexion_mw: float = 50
    avisos_distancia_conexion_km: float = 30  # a subestación de >= 220 kV
    avisos_estres_hidrico: float = 4  # escala 0-5 de WRI Aqueduct (4 = alto)
    avisos_sismicidad_g: float = 0.16  # último tramo de la NCSE-02
    avisos_potencia_400kv_mw: float = 50
    avisos_distancia_400kv_km: float = 40

    # --- Validación del orden de magnitud ---------------------------------------------------
    # Los CPD hyperscale anunciados en España suelen citarse entre 600 y 1.200 M€ (~, 2025).
    rango_hyperscale_meur: tuple[float, float] = (600, 1200)


SUPUESTOS = SupuestosCostes()
