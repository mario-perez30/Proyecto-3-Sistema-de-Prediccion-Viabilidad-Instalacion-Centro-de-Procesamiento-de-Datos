"""Constantes de presentación del dashboard (rangos de controles, vistas del mapa, colores).

Son valores de interfaz, no supuestos del modelo: los supuestos de costes y los pesos siguen
en `config/`.
"""

from __future__ import annotations

from p3_planificacion_cpd.enums import Dimension

NOMBRE_GEOJSON = "mapa_municipios.geojson"
NOMBRE_NOTAS = "nota_municipios.parquet"
NOMBRE_DIMENSIONES = "nota_dimensiones.parquet"
NOMBRE_INDICADORES = "indicadores.parquet"  # en data/silver, para los costes (D02)

# Etiquetas legibles
ETIQUETA_DIMENSION: dict[str, str] = {
    Dimension.ENERGIA: "Energía",
    Dimension.RENOVABLES: "Renovables",
    Dimension.AGUA: "Agua",
    Dimension.CLIMA: "Clima",
    Dimension.CONECTIVIDAD: "Conectividad",
    Dimension.LATENCIA: "Latencia",
    Dimension.SISMICIDAD: "Sismicidad",
    Dimension.LOGISTICA: "Logística",
    Dimension.TALENTO: "Talento",
    Dimension.TERRENO: "Terreno",
}
ETIQUETA_PRESET = {"edge": "Edge (1 MW)", "empresa": "Empresa (10 MW)", "hyperscale": "Hyperscale"}
ETIQUETA_REFRIGERACION = {
    "aire": "Aire",
    "evaporativa": "Evaporativa",
    "adiabatica": "Adiabática",
    "inmersion": "Inmersión",
}
ETIQUETA_TERRENO = {"compra": "Compra", "alquiler": "Alquiler"}

# Rangos de los controles
POTENCIA_MIN_MW = 0.1
POTENCIA_MAX_MW = 500.0
POTENCIA_PASO_MW = 0.5
USO_MIN_PCT = 10
USO_MAX_PCT = 100
VIDA_UTIL_MIN = 5
VIDA_UTIL_MAX = 30
PUE_MIN = 1.05
PUE_MAX = 2.0
PUE_PASO = 0.01
PUE_INICIAL = 1.3
FV_MAX_MWP = 1000.0
FV_PASO_MWP = 1.0
INGRESO_INICIAL_EUR_KW_MES = 120.0
INGRESO_MAX_EUR_KW_MES = 1000.0
PESO_MIN = 0.0
PESO_MAX = 0.5
PESO_PASO = 0.01

# Mapa
NOTA_MIN = 1.0
NOTA_MAX = 10.0
PERCENTIL_COLOR_BAJO = 2.0  # escala de color de CAPEX/OPEX recortada a estos percentiles
PERCENTIL_COLOR_ALTO = 98.0
ALFA_POLIGONO = 215
COLOR_SIN_DATO = (200, 200, 200, 160)
# Rampa secuencial de un solo tono (claro -> oscuro): azul para notas, ámbar para costes.
RAMPA_NOTA = ((235, 243, 251), (107, 174, 214), (8, 48, 107))
RAMPA_COSTE = ((254, 243, 224), (253, 174, 97), (127, 39, 4))
VISTAS_MAPA: dict[str, tuple[float, float, float]] = {  # (latitud, longitud, zoom)
    "Península y Baleares": (39.9, -3.5, 4.9),
    "Canarias": (28.3, -15.9, 6.4),
    "España completa": (35.5, -9.0, 4.0),
}
ID_CAPA_MAPA = "municipios"
TOP_N = 10
MAX_RESULTADOS_BUSQUEDA = 25
