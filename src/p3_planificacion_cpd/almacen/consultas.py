"""Consultas de ejemplo sobre el esquema en estrella, reutilizables desde dashboard y modelos.

Los nombres de indicador son identificadores SQL, así que se validan contra las columnas de
``hecho_indicadores_municipio`` antes de incluirlos en la consulta. Los valores van ligados.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

import duckdb
import pandas as pd

from p3_planificacion_cpd import rutas
from p3_planificacion_cpd.config import cargar_yaml

TABLA_INDICADORES = "hecho_indicadores_municipio"
COLUMNA_CLAVE = "cod_ine"


def abrir_almacen(ruta: Path = rutas.ALMACEN) -> duckdb.DuckDBPyConnection:
    """Conexión de solo lectura al almacén. FileNotFoundError si la base no existe."""
    if not ruta.is_file():
        raise FileNotFoundError(f"No existe el almacén {ruta}; ejecútese el build primero")
    return duckdb.connect(str(ruta), read_only=True)


def indicadores_disponibles(con: duckdb.DuckDBPyConnection) -> list[str]:
    """Columnas de indicador de ``hecho_indicadores_municipio`` (sin la clave)."""
    filas = con.execute(
        "SELECT column_name FROM duckdb_columns() WHERE table_name = ? "
        "AND column_name <> ? ORDER BY column_index",
        [TABLA_INDICADORES, COLUMNA_CLAVE],
    ).fetchall()
    return [fila[0] for fila in filas]


def _validar_indicadores(con: duckdb.DuckDBPyConnection, pedidos: Sequence[str]) -> list[str]:
    """Comprueba que los indicadores pedidos existen y los devuelve como lista."""
    if not pedidos:
        raise ValueError("Hay que indicar al menos un indicador")
    desconocidos = sorted(set(pedidos) - set(indicadores_disponibles(con)))
    if desconocidos:
        raise ValueError(f"Indicadores desconocidos: {', '.join(desconocidos)}")
    return list(pedidos)


def _citar(identificador: str) -> str:
    """Identificador SQL entre comillas dobles (los nombres ya están validados)."""
    return '"' + identificador.replace('"', '""') + '"'


def top_municipios(
    con: duckdb.DuckDBPyConnection,
    indicador: str,
    n: int | None = None,
    descendente: bool = True,
) -> pd.DataFrame:
    """Los ``n`` municipios con mayor (o menor) valor de ``indicador``, sin nulos.

    ``n`` por defecto es ``consultas.top_n_defecto`` de config/almacen.yaml.
    """
    columna = _validar_indicadores(con, [indicador])[0]
    limite = int(n) if n is not None else int(cargar_yaml("almacen")["consultas"]["top_n_defecto"])
    orden = "DESC" if descendente else "ASC"
    consulta = (
        f"SELECT m.cod_ine, m.nombre, m.provincia, h.{_citar(columna)} AS valor "
        f"FROM {TABLA_INDICADORES} h JOIN dim_municipio m USING (cod_ine) "
        f"WHERE h.{_citar(columna)} IS NOT NULL "
        f"ORDER BY valor {orden}, m.cod_ine LIMIT ?"
    )
    return con.execute(consulta, [limite]).df()


def indicadores_medios_por_ccaa(
    con: duckdb.DuckDBPyConnection, indicadores: Sequence[str]
) -> pd.DataFrame:
    """Media municipal de cada indicador numérico por comunidad o ciudad autónoma.

    Los indicadores deben ser numéricos (``AVG`` no admite texto). Las booleanas se
    promedian como proporción (0 a 1).
    """
    columnas = _validar_indicadores(con, indicadores)
    medias = ", ".join(f"avg(CAST(h.{_citar(c)} AS DOUBLE)) AS {_citar(c)}" for c in columnas)
    consulta = (
        "SELECT c.cod_ccaa_ine, c.nombre AS ccaa, count(*) AS municipios, "
        f"{medias} "
        f"FROM {TABLA_INDICADORES} h "
        "JOIN dim_municipio m USING (cod_ine) "
        "JOIN dim_ccaa c ON c.cod_ccaa_ine = m.cod_ccaa_ine "
        "GROUP BY c.cod_ccaa_ine, c.nombre ORDER BY c.cod_ccaa_ine"
    )
    return con.execute(consulta).df()


def precio_medio_anual(
    con: duckdb.DuckDBPyConnection, tipo_precio: str | None = None
) -> pd.DataFrame:
    """Precio eléctrico medio (€/MWh) por año y tipo, con los días que lo forman.

    Si se indica ``tipo_precio`` (p. ej. ``PVPC``), solo se devuelve ese tipo.
    """
    consulta = (
        "SELECT t.anio, p.tipo_precio, avg(p.precio_eur_mwh) AS precio_medio_eur_mwh, "
        "count(*) AS dias "
        "FROM hecho_precio_electrico_diario p JOIN dim_tiempo t USING (fecha) "
        "WHERE (?::VARCHAR IS NULL OR p.tipo_precio = ?) "
        "GROUP BY t.anio, p.tipo_precio ORDER BY t.anio, p.tipo_precio"
    )
    return con.execute(consulta, [tipo_precio, tipo_precio]).df()


def municipios_con_cpd(
    con: duckdb.DuckDBPyConnection, indicadores: Sequence[str] | None = None
) -> pd.DataFrame:
    """Municipios con al menos un CPD existente, su número de CPD y sus indicadores.

    Si ``indicadores`` es None se devuelven todos los indicadores del hecho.
    """
    columnas = (
        _validar_indicadores(con, indicadores)
        if indicadores is not None
        else indicadores_disponibles(con)
    )
    seleccion = ", ".join(f"h.{_citar(c)}" for c in columnas)
    consulta = (
        "SELECT m.cod_ine, m.nombre, m.provincia, count(c.id) AS n_cpd, "
        f"{seleccion} "
        "FROM hecho_cpd_existente c "
        "JOIN dim_municipio m USING (cod_ine) "
        f"JOIN {TABLA_INDICADORES} h USING (cod_ine) "
        "GROUP BY ALL ORDER BY n_cpd DESC, m.cod_ine"
    )
    return con.execute(consulta).df()
