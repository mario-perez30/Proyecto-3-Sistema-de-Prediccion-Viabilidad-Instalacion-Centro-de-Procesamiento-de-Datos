"""CPD existentes en España: PeeringDB más OpenStreetMap, sin duplicados.

La validación con CPD reales (``cpd.validacion``) tenía solo los 69 centros de PeeringDB (34
municipios), un registro voluntario que se centra en centros de colocación con puntos neutros.
OpenStreetMap etiqueta además ``telecom=data_center`` y ``building=data_center``: CPD
corporativos, de operadores y de la administración (98 elementos en el recuadro de España,
consulta del 03-12-2026). Se unen las dos fuentes y se descartan los elementos de OSM a menos de
``RADIO_DUPLICADO_KM`` de un centro de PeeringDB (son el mismo edificio).

* Bruto: ``data/raw/peeringdb/fac_ES.json`` (lo descarga ``viabilidad.cpd_existentes``) y
  ``data/raw/osm/cpd_ES.json`` (consulta Overpass, ODbL).
* Procesado: ``data/processed/cpd_existentes.parquet`` (``fuente, nombre, operador, lat, lon``).

Los elementos fuera de España (el recuadro incluye parte de Portugal, Francia y Andorra) se
descartan después, al asignar cada punto al contorno de su municipio.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.neighbors import BallTree

from cpd import config

log = logging.getLogger(__name__)

CONSULTA_OSM = """[out:json][timeout:120];
(nwr["telecom"="data_center"](27.5,-18.5,44.0,4.5); nwr["building"="data_center"](27.5,-18.5,44.0,4.5););
out center tags;"""
RADIO_DUPLICADO_KM = 0.5
RADIO_TIERRA_KM = 6371.0
COLUMNAS = ["fuente", "nombre", "operador", "lat", "lon"]


def ruta_osm() -> Path:
    return config.RAW_DIR / "osm" / "cpd_ES.json"


def descargar_osm(forzar: bool = False) -> Path:
    """Consulta Overpass (idempotente) con el cliente de reintentos de ``infraestructura``."""
    from cpd.etl import infraestructura

    destino = ruta_osm()
    if destino.exists() and not forzar:
        return destino
    destino.parent.mkdir(parents=True, exist_ok=True)
    with infraestructura._sesion_overpass() as sesion:
        destino.write_bytes(infraestructura._consultar(sesion, CONSULTA_OSM))
    return destino


def leer_osm(ruta: Path) -> pd.DataFrame:
    """Elementos de OSM con coordenadas (el centro, en vías y relaciones)."""
    filas = []
    for elemento in json.loads(ruta.read_text(encoding="utf-8"))["elements"]:
        centro = elemento if "lat" in elemento else elemento.get("center", {})
        if "lat" not in centro:
            continue
        etiquetas = elemento.get("tags", {})
        filas.append(
            {
                "fuente": "osm",
                "nombre": etiquetas.get("name"),
                "operador": etiquetas.get("operator"),
                "lat": float(centro["lat"]),
                "lon": float(centro["lon"]),
            }
        )
    return pd.DataFrame(filas, columns=COLUMNAS)


def combinar(
    peeringdb: pd.DataFrame, osm: pd.DataFrame, radio_km: float = RADIO_DUPLICADO_KM
) -> pd.DataFrame:
    """PeeringDB más los elementos de OSM que no estén a menos de ``radio_km`` de uno suyo."""
    pdb = peeringdb.dropna(subset=["lat", "lon"]).assign(fuente="peeringdb")
    if "operador" not in pdb:
        pdb = pdb.assign(operador=None)
    pdb = pdb[COLUMNAS]
    osm = osm.dropna(subset=["lat", "lon"])
    if len(pdb) and len(osm):
        arbol = BallTree(np.radians(pdb[["lat", "lon"]].to_numpy()), metric="haversine")
        distancia, _ = arbol.query(np.radians(osm[["lat", "lon"]].to_numpy()), k=1)
        osm = osm[distancia[:, 0] * RADIO_TIERRA_KM > radio_km]
    return pd.concat([pdb, osm[COLUMNAS]], ignore_index=True)


@dataclass
class ResumenCentrosDatos:
    """Cifras para imprimir en la CLI."""

    peeringdb: int
    osm: int
    osm_duplicados: int
    total: int


def ejecutar() -> ResumenCentrosDatos:
    """Une PeeringDB y OSM y escribe ``data/processed/cpd_existentes.parquet``."""
    from cpd import viabilidad

    peeringdb = viabilidad.cpd_existentes()
    osm = leer_osm(descargar_osm())
    tabla = combinar(peeringdb, osm)
    config.PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    tabla.to_parquet(config.PROCESSED_DIR / "cpd_existentes.parquet", index=False)
    nuevos = int((tabla["fuente"] == "osm").sum())
    return ResumenCentrosDatos(
        peeringdb=int((tabla["fuente"] == "peeringdb").sum()),
        osm=len(osm),
        osm_duplicados=len(osm) - nuevos,
        total=len(tabla),
    )


def cargar(ruta: Path | None = None) -> pd.DataFrame:
    """CPD existentes de las dos fuentes; si aún no se ha generado la tabla, solo PeeringDB."""
    from cpd import viabilidad

    ruta = ruta or config.PROCESSED_DIR / "cpd_existentes.parquet"
    if not ruta.exists():
        log.warning("Sin %s: se usan solo los CPD de PeeringDB", ruta.name)
        return viabilidad.cpd_existentes()
    return pd.read_parquet(ruta)
