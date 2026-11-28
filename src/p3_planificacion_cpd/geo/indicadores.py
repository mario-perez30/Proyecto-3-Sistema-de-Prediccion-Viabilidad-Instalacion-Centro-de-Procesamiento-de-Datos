"""Indicadores geoespaciales por municipio: distancias, CPD, población, suelo, relieve, agua, sismo.

Entrada: ``data/silver/geo/municipios.parquet`` y las fuentes de ``data/bronze/``.
Salida: ``data/silver/geo/indicadores_geo.parquet`` con una fila por ``cod_ine``.

Distancias: haversine en km desde el punto representativo (``lon``/``lat``) de cada municipio,
con ``BallTree`` de scikit-learn. Áreas: EPSG:3035 (área igual).

Punto de entrada: ``uv run python -m p3_planificacion_cpd.geo.indicadores``.
"""

from __future__ import annotations

import logging
import re
import unicodedata
from pathlib import Path
from typing import Any

import geopandas as gpd
import numpy as np
import pandas as pd
import shapely
import yaml
from shapely.strtree import STRtree
from sklearn.neighbors import BallTree

from p3_planificacion_cpd import rutas
from p3_planificacion_cpd.geo import agua, relieve, sismicidad
from p3_planificacion_cpd.geo.municipios import normalizar_cod_ine

LOG = logging.getLogger(__name__)

NOMBRE_SALIDA = "indicadores_geo.parquet"
COLUMNAS_DISTANCIA = [
    "dist_subestacion_220kv_km",
    "dist_subestacion_400kv_km",
    "dist_ixp_km",
    "dist_autopista_km",
    "dist_aeropuerto_km",
    "dist_puerto_km",
    "dist_cpd_km",
]
COLUMNAS_PORCENTAJE = ["pct_suelo_industrial", "pct_terreno_llano"]
COLUMNAS_RESUMEN = [
    *COLUMNAS_DISTANCIA,
    "n_cpd_existentes",
    "poblacion_50km",
    "crecimiento_10a_pct",
    *COLUMNAS_PORCENTAJE,
    "pendiente_media_pct",
    "estres_hidrico_score",
    "estres_hidrico_2050",
    "sismicidad_ab_g",
]
_RE_VOLTAJE = re.compile(r"^\s*(?P<valor>\d+(?:\.\d+)?)[\s_]*(?P<kv>kv)?\s*$", re.IGNORECASE)
_RE_SEPARADOR_VOLTAJE = re.compile(r"[;:/,]")
PORCENTAJE_MAX = 100.0


def cargar_config() -> dict[str, Any]:
    """Lee la sección ``indicadores`` de ``config/geo.yaml``."""
    with (rutas.CONFIG / "geo.yaml").open(encoding="utf-8") as f:
        return yaml.safe_load(f)["indicadores"]


def cargar_config_municipios() -> dict[str, Any]:
    """Lee la sección ``municipios`` de ``config/geo.yaml`` (CRS de área igual)."""
    with (rutas.CONFIG / "geo.yaml").open(encoding="utf-8") as f:
        return yaml.safe_load(f)["municipios"]


def ruta_salida() -> Path:
    """Parquet de indicadores por municipio."""
    return rutas.SILVER / "geo" / NOMBRE_SALIDA


# --- Distancias -----------------------------------------------------------------------------


def voltaje_maximo_v(textos: pd.Series) -> pd.Series:
    """Voltaje máximo (V) de cada texto de OSM; NaN si no hay ningún valor numérico.

    El campo puede traer varios valores separados por ``;`` (también ``:``, ``/`` o ``,``) y,
    a veces, la unidad (``132_kv`` se interpreta como 132 000 V). Los valores sueltos se
    toman como voltios.
    """

    def _maximo(texto: str) -> float:
        valores = []
        for trozo in _RE_SEPARADOR_VOLTAJE.split(texto):
            coincide = _RE_VOLTAJE.match(trozo)
            if coincide:
                valor = float(coincide["valor"])
                valores.append(valor * 1000 if coincide["kv"] else valor)
        return max(valores) if valores else float("nan")

    unicos = {t: _maximo(t) for t in textos.dropna().unique()}
    return textos.map(unicos).astype(float)


def distancia_minima_km(
    origen_lat: np.ndarray,
    origen_lon: np.ndarray,
    destino_lat: np.ndarray,
    destino_lon: np.ndarray,
    radio_tierra_km: float,
) -> np.ndarray:
    """Distancia haversine (km) de cada origen al destino más cercano; NaN si no hay destinos."""
    if len(destino_lat) == 0:
        return np.full(len(origen_lat), np.nan)
    arbol = BallTree(np.radians(np.column_stack([destino_lat, destino_lon])), metric="haversine")
    distancia, _ = arbol.query(np.radians(np.column_stack([origen_lat, origen_lon])), k=1)
    return distancia[:, 0] * radio_tierra_km


def _con_coordenadas(tabla: pd.DataFrame) -> pd.DataFrame:
    """Filas con latitud y longitud informadas."""
    return tabla.dropna(subset=["lat", "lon"])


def _sin_acentos_minusculas(texto: pd.Series) -> pd.Series:
    """Texto en minúsculas y sin diacríticos (los nulos pasan a cadena vacía)."""
    return texto.fillna("").map(
        lambda t: "".join(
            c for c in unicodedata.normalize("NFKD", t.lower()) if not unicodedata.combining(c)
        )
    )


def excluir_puertos_recreativos(puertos: pd.DataFrame, patron: str) -> pd.DataFrame:
    """Quita puertos deportivos, clubes náuticos y marinas por nombre; los sin nombre se quedan."""
    nombre = _sin_acentos_minusculas(puertos["name"])
    return puertos[~nombre.str.contains(patron, regex=True)]


def calcular_distancias(municipios: pd.DataFrame, cfg: dict[str, Any]) -> pd.DataFrame:
    """Distancias (km) a subestaciones, IXP, autopistas, aeropuertos, puertos y CPD."""
    radio = cfg["radio_tierra_km"]
    bronze = rutas.BRONZE
    subestaciones = _con_coordenadas(pd.read_parquet(bronze / "osm" / "subestaciones.parquet"))
    voltaje = voltaje_maximo_v(subestaciones["voltage"])
    destinos = {
        "dist_subestacion_220kv_km": subestaciones[
            voltaje >= cfg["distancias"]["voltaje_220kv_min_v"]
        ],
        "dist_subestacion_400kv_km": subestaciones[
            voltaje >= cfg["distancias"]["voltaje_400kv_min_v"]
        ],
        "dist_ixp_km": _con_coordenadas(pd.read_parquet(bronze / "peeringdb" / "ix.parquet")),
        "dist_autopista_km": _con_coordenadas(
            pd.read_parquet(bronze / "osm" / "salidas_autopista.parquet")
        ),
        "dist_aeropuerto_km": _con_coordenadas(
            pd.read_parquet(bronze / "osm" / "aeropuertos.parquet")
        ),
        "dist_puerto_km": excluir_puertos_recreativos(
            _con_coordenadas(pd.read_parquet(bronze / "osm" / "puertos.parquet")),
            cfg["distancias"]["puertos_excluir_patron"],
        ),
        "dist_cpd_km": _con_coordenadas(
            pd.read_parquet(bronze / "peeringdb" / "facilities.parquet")
        ),
    }
    salida = pd.DataFrame({"cod_ine": municipios["cod_ine"].to_numpy()})
    for columna, puntos in destinos.items():
        LOG.info("%s: %d destinos", columna, len(puntos))
        salida[columna] = distancia_minima_km(
            municipios["lat"].to_numpy(),
            municipios["lon"].to_numpy(),
            puntos["lat"].to_numpy(),
            puntos["lon"].to_numpy(),
            radio,
        )
    return salida


# --- CPD existentes -------------------------------------------------------------------------


def contar_cpd_por_municipio(
    facilities: pd.DataFrame, municipios: gpd.GeoDataFrame
) -> pd.DataFrame:
    """``n_cpd_existentes`` y ``hay_cpd`` por ``cod_ine`` (facilities dentro del polígono).

    Una facility en el límite exacto de dos municipios se cuenta solo en el primero. Las que
    caen fuera de todos los polígonos (p. ej. en el mar) no se cuentan.
    """
    puntos = _con_coordenadas(facilities)
    geometria = gpd.points_from_xy(puntos["lon"], puntos["lat"], crs=municipios.crs)
    puntos = gpd.GeoDataFrame(puntos[["id"]], geometry=geometria)
    cruce = gpd.sjoin(
        puntos, municipios[["cod_ine", "geometry"]], predicate="intersects", how="inner"
    )
    cruce = cruce[~cruce["id"].duplicated(keep="first")]
    LOG.info("Facilities dentro de un municipio: %d de %d", len(cruce), len(puntos))
    cuenta = cruce["cod_ine"].value_counts()
    salida = pd.DataFrame({"cod_ine": municipios["cod_ine"].to_numpy()})
    salida["n_cpd_existentes"] = salida["cod_ine"].map(cuenta).fillna(0).astype(int)
    salida["hay_cpd"] = salida["n_cpd_existentes"] > 0
    return salida


# --- Población ------------------------------------------------------------------------------


def poblacion_en_radio(
    lat: np.ndarray,
    lon: np.ndarray,
    poblacion: np.ndarray,
    radio_km: float,
    radio_tierra_km: float,
) -> np.ndarray:
    """Suma de ``poblacion`` de los puntos a ≤ ``radio_km`` de cada punto (incluido él mismo)."""
    coordenadas = np.radians(np.column_stack([lat, lon]))
    arbol = BallTree(coordenadas, metric="haversine")
    vecinos = arbol.query_radius(coordenadas, r=radio_km / radio_tierra_km)
    return np.array([poblacion[indices].sum() for indices in vecinos], dtype=np.float64)


def crecimiento_pct(actual: pd.Series, base: pd.Series) -> pd.Series:
    """Crecimiento porcentual ``(actual / base - 1) * 100``; NaN si falta algún año o base ≤ 0."""
    base_valida = base.where(base > 0)
    return (actual / base_valida - 1.0) * 100.0


def calcular_poblacion(municipios: pd.DataFrame, cfg: dict[str, Any]) -> pd.DataFrame:
    """``poblacion_50km`` y ``crecimiento_10a_pct`` (padrón INE, años de ``cfg['poblacion']``)."""
    pob_cfg = cfg["poblacion"]
    padron = pd.read_parquet(rutas.BRONZE / "ine" / "poblacion" / "poblacion.parquet")
    padron["cod_ine"] = normalizar_cod_ine(padron["cod_ine"])
    por_anio = padron.pivot_table(
        index="cod_ine", columns="anio", values="poblacion", aggfunc="first"
    )
    actual = municipios["cod_ine"].map(por_anio.get(pob_cfg["anio_actual"]))
    base = municipios["cod_ine"].map(por_anio.get(pob_cfg["anio_base"]))
    salida = pd.DataFrame({"cod_ine": municipios["cod_ine"].to_numpy()})
    salida["poblacion_50km"] = poblacion_en_radio(
        municipios["lat"].to_numpy(),
        municipios["lon"].to_numpy(),
        actual.fillna(0).to_numpy(dtype=np.float64),
        pob_cfg["radio_km"],
        cfg["radio_tierra_km"],
    )
    salida["crecimiento_10a_pct"] = crecimiento_pct(actual, base).to_numpy()
    return salida


# --- Suelo industrial -----------------------------------------------------------------------


def porcentaje_suelo_industrial(
    municipios_m: gpd.GeoSeries, industrial_m: gpd.GeoSeries
) -> np.ndarray:
    """% de la superficie de cada municipio ocupada por suelo industrial (CRS métrico).

    Los polígonos industriales que se solapan se unen antes de medir (no se cuenta dos veces
    el mismo suelo) y solo se mide la parte que cae dentro del municipio.
    """
    muni = municipios_m.to_numpy()
    industrial = shapely.make_valid(industrial_m.to_numpy())
    arbol = STRtree(industrial)
    idx_muni, idx_ind = arbol.query(muni, predicate="intersects")
    porcentaje = np.zeros(len(muni), dtype=np.float64)
    if idx_muni.size == 0:
        return porcentaje
    orden = np.argsort(idx_muni, kind="stable")
    idx_muni, idx_ind = idx_muni[orden], idx_ind[orden]
    inicios = np.flatnonzero(np.r_[True, idx_muni[1:] != idx_muni[:-1]])
    for desde, hasta in zip(inicios, np.r_[inicios[1:], idx_muni.size], strict=True):
        pos = idx_muni[desde]
        union = shapely.union_all(industrial[idx_ind[desde:hasta]])
        interseccion = shapely.intersection(union, muni[pos])
        porcentaje[pos] = 100.0 * interseccion.area / muni[pos].area
    return np.clip(porcentaje, 0.0, PORCENTAJE_MAX)


def calcular_suelo_industrial(municipios: gpd.GeoDataFrame, crs_area: str) -> pd.DataFrame:
    """``pct_suelo_industrial`` por municipio con los polígonos OSM proyectados a ``crs_area``."""
    industrial = gpd.read_parquet(rutas.BRONZE / "osm" / "suelo_industrial.parquet")
    porcentaje = porcentaje_suelo_industrial(
        municipios.geometry.to_crs(crs_area), industrial.geometry.to_crs(crs_area)
    )
    return pd.DataFrame(
        {"cod_ine": municipios["cod_ine"].to_numpy(), "pct_suelo_industrial": porcentaje}
    )


# --- Relieve, agua y sismicidad -------------------------------------------------------------


def calcular_relieve(municipios: gpd.GeoDataFrame, cfg: dict[str, Any]) -> pd.DataFrame:
    """Pendiente por municipio: genera la caché por tesela (reanudable) y hace la zonal."""
    rel = cfg["relieve"]
    carpeta_dem = rutas.BRONZE / "mdt"
    carpeta_cache = rutas.SILVER / "geo" / rel["carpeta_cache"]
    teselas = pd.read_parquet(carpeta_dem / "teselas.parquet")
    celdas = teselas.loc[teselas["disponible"], "celda"].tolist()
    nuevas = relieve.generar_pendientes(carpeta_dem, carpeta_cache, celdas, rel)
    LOG.info("Pendiente: %d teselas nuevas, %d en caché", len(nuevas), len(celdas) - len(nuevas))
    return relieve.estadistica_zonal(municipios, carpeta_cache, rel["umbral_llano_pct"])


def calcular_agua(municipios: gpd.GeoDataFrame, cfg: dict[str, Any], crs_area: str) -> pd.DataFrame:
    """Estrés hídrico (Aqueduct 4.0) de la subcuenca de cada municipio."""
    ag = cfg["agua"]
    gdb = f"/vsizip/{(rutas.BRONZE / 'agua' / ag['zip']).as_posix()}/{ag['gdb_interno']}"
    minx, miny, maxx, maxy = municipios.total_bounds
    m = ag["bbox_margen_grados"]
    bbox = (minx - m, miny - m, maxx + m, maxy + m)
    columnas = ["gid_0", "pfaf_id", "bws_score", "bws_cat", "bws_label"]
    subcuencas = agua.leer_subcuencas(gdb, ag["capa_actual"], bbox, columnas)
    futuro = agua.leer_atributos_futuros(
        gdb, ag["capa_futura"], bbox, ["pfaf_id", ag["campo_futuro"]]
    )
    puntos = gpd.GeoSeries(
        gpd.points_from_xy(municipios["lon"], municipios["lat"]),
        index=municipios["cod_ine"].to_numpy(),
        crs=municipios.crs,
    )
    return agua.calcular_estres_hidrico(puntos, subcuencas, futuro, ag, crs_area)


def calcular_sismicidad(municipios: pd.DataFrame, cfg: dict[str, Any]) -> pd.DataFrame:
    """``sismicidad_ab_g`` y ``sismicidad_listado`` emparejando el anejo 1 de la NCSR-02."""
    anejo = pd.read_parquet(rutas.BRONZE / "sismicidad" / "anejo1_aceleracion_sismica.parquet")
    resultado, detalle, sin_emparejar = sismicidad.emparejar_sismicidad(
        municipios, anejo, cfg["sismicidad"]
    )
    LOG.info(
        "Sismicidad: %d de %d filas del anejo emparejadas (%s); sin emparejar: %d",
        len(detalle),
        len(anejo),
        detalle["metodo"].value_counts().to_dict(),
        len(sin_emparejar),
    )
    for fila in sin_emparejar.itertuples(index=False):
        LOG.warning("Sin emparejar en el anejo: %s | %s", fila.provincia, fila.municipio)
    return resultado


# --- Validación y resumen -------------------------------------------------------------------


def validar_indicadores(tabla: pd.DataFrame, municipios: pd.DataFrame, cfg: dict[str, Any]) -> None:
    """Comprueba una fila por municipio, distancias razonables y porcentajes en [0, 100].

    Lanza ``ValueError`` con todos los problemas encontrados.
    """
    errores: list[str] = []
    if not tabla["cod_ine"].is_unique:
        errores.append("cod_ine duplicado")
    if set(tabla["cod_ine"]) != set(municipios["cod_ine"]):
        errores.append("el conjunto de cod_ine no coincide con el de municipios")
    val = cfg["validacion"]
    es_canarias = tabla["cod_ine"].str[:2].isin(val["provincias_canarias"])
    for col in COLUMNAS_DISTANCIA:
        if (tabla[col] < 0).any():
            errores.append(f"{col}: hay distancias negativas")
        limite = np.where(es_canarias, val["distancia_max_canarias_km"], val["distancia_max_km"])
        if (tabla[col] > limite).any():
            errores.append(f"{col}: hay distancias por encima del límite razonable")
    for col in COLUMNAS_PORCENTAJE:
        if ((tabla[col] < 0) | (tabla[col] > PORCENTAJE_MAX)).any():
            errores.append(f"{col}: fuera de [0, 100]")
    if errores:
        raise ValueError("; ".join(errores))


def resumen_indicadores(
    tabla: pd.DataFrame, municipios: pd.DataFrame, columnas: list[str] | None = None
) -> pd.DataFrame:
    """Nulos, mínimo, mediana y máximo de cada indicador numérico y los municipios extremos."""
    nombres = municipios.set_index("cod_ine")["nombre"]
    filas = []
    for col in columnas or COLUMNAS_RESUMEN:
        serie = tabla.set_index("cod_ine")[col].astype(float)
        valida = serie.dropna()
        filas.append(
            {
                "indicador": col,
                "nulos": int(serie.isna().sum()),
                "min": valida.min(),
                "mediana": valida.median(),
                "max": valida.max(),
                "municipio_min": nombres[valida.idxmin()] if len(valida) else None,
                "municipio_max": nombres[valida.idxmax()] if len(valida) else None,
            }
        )
    return pd.DataFrame(filas)


# --- Orquestación ---------------------------------------------------------------------------


def calcular_indicadores() -> pd.DataFrame:
    """Calcula todos los indicadores y escribe ``indicadores_geo.parquet`` (fila por municipio)."""
    cfg = cargar_config()
    crs_area = cargar_config_municipios()["crs_area"]
    municipios = gpd.read_parquet(rutas.SILVER / "geo" / "municipios.parquet")
    tabla_municipios = pd.DataFrame(municipios.drop(columns="geometry"))
    bloques = [
        calcular_distancias(municipios, cfg),
        contar_cpd_por_municipio(
            pd.read_parquet(rutas.BRONZE / "peeringdb" / "facilities.parquet"), municipios
        ),
        calcular_poblacion(municipios, cfg),
        calcular_suelo_industrial(municipios, crs_area),
        calcular_relieve(municipios, cfg),
        calcular_agua(municipios, cfg, crs_area),
        calcular_sismicidad(tabla_municipios, cfg),
    ]
    tabla = municipios[["cod_ine"]].copy()
    for bloque in bloques:
        tabla = tabla.merge(bloque, on="cod_ine", how="left", validate="one_to_one")
    validar_indicadores(tabla, tabla_municipios, cfg)
    destino = ruta_salida()
    destino.parent.mkdir(parents=True, exist_ok=True)
    tabla.to_parquet(destino, index=False)
    LOG.info("Escrito %s (%d filas, %d columnas)", destino, len(tabla), tabla.shape[1])
    return tabla


def main() -> None:
    """Calcula los indicadores y muestra el resumen por indicador."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    tabla = calcular_indicadores()
    municipios = pd.DataFrame(
        gpd.read_parquet(rutas.SILVER / "geo" / "municipios.parquet").drop(columns="geometry")
    )
    with pd.option_context("display.width", 200, "display.max_columns", 20):
        LOG.info("\n%s", resumen_indicadores(tabla, municipios).to_string(index=False))


if __name__ == "__main__":
    main()
