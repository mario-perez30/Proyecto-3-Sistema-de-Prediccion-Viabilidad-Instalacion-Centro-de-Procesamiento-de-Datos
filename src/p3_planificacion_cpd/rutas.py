"""Rutas del proyecto: Data Lake (bronze/silver/gold), almacén DuckDB y configuración."""

from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
CONFIG = RAIZ / "config"
DATOS = RAIZ / "data"
BRONZE = DATOS / "bronze"  # datos tal como se descargan
SILVER = DATOS / "silver"  # limpios, tipados y validados
GOLD = DATOS / "gold"  # tablas listas para el dashboard y los modelos
ALMACEN = DATOS / "almacen.duckdb"  # Data Warehouse en esquema en estrella
