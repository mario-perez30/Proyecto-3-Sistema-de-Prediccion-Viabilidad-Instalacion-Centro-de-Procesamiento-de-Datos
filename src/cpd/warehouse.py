"""Data Warehouse en DuckDB con modelo en estrella.

DuckDB es una base de datos analítica en un único fichero (``data/warehouse/cpd.duckdb``):
no necesita servidor, lee Parquet directamente y es muy rápida en consultas de agregación,
que es justo lo que piden el análisis exploratorio y el dashboard.

Esquema (ampliable por el resto de módulos con nuevas dimensiones y hechos)::

                      dim_fecha
                          │
    dim_territorio ── fact_demanda_diaria
                   ── fact_demanda_mensual
                          │
                      fact_precio_horario

Los municipios (``dim_municipio``) cuelgan de su provincia y su comunidad en ``dim_territorio``
y tienen una tabla de hechos por fuente (clima, transporte, conectividad, infraestructura,
relieve, sismicidad y agua). Los datos por comunidad (renovables, socioeconomía), por provincia
(precio del suelo) y nacionales (precio del agua) tienen su propia tabla.

Vistas de apoyo: ``vw_precio_diario``, ``vw_demanda_mensual_nacional``, ``vw_punta_diaria`` y
``vw_indicadores_municipio``: una fila por municipio con todos sus indicadores, que es lo que
leen la puntuación, los costes, la validación y el dashboard (``cpd.territorio``).
"""

from __future__ import annotations

from pathlib import Path

import duckdb
import holidays
import pandas as pd

from cpd import config

DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]

ESQUEMA = """
CREATE TABLE dim_fecha (
    fecha_id      INTEGER PRIMARY KEY,   -- AAAAMMDD
    fecha         DATE NOT NULL UNIQUE,
    anio          SMALLINT NOT NULL,
    trimestre     TINYINT NOT NULL,
    mes           TINYINT NOT NULL,
    dia           TINYINT NOT NULL,
    dia_semana    TINYINT NOT NULL,      -- 0 = lunes
    nombre_dia    VARCHAR NOT NULL,
    fin_de_semana BOOLEAN NOT NULL,
    festivo       BOOLEAN NOT NULL,      -- festivo nacional
    nombre_festivo VARCHAR
);

CREATE TABLE dim_territorio (
    territorio_id INTEGER PRIMARY KEY,
    codigo        VARCHAR NOT NULL UNIQUE,
    nombre        VARCHAR NOT NULL,
    nivel         VARCHAR NOT NULL CHECK (nivel IN ('nacional', 'ccaa', 'provincia', 'municipio'))
);

CREATE TABLE fact_demanda_diaria (
    fecha_id      INTEGER NOT NULL REFERENCES dim_fecha (fecha_id),
    territorio_id INTEGER NOT NULL REFERENCES dim_territorio (territorio_id),
    demanda_mwh   DOUBLE NOT NULL,
    PRIMARY KEY (fecha_id, territorio_id)
);

CREATE TABLE fact_demanda_mensual (
    fecha_id      INTEGER NOT NULL REFERENCES dim_fecha (fecha_id),  -- día 1 del mes
    territorio_id INTEGER NOT NULL REFERENCES dim_territorio (territorio_id),
    demanda_mwh   DOUBLE NOT NULL,
    PRIMARY KEY (fecha_id, territorio_id)
);

CREATE TABLE fact_precio_horario (
    fecha_hora_utc TIMESTAMPTZ PRIMARY KEY,
    fecha_hora     TIMESTAMP NOT NULL,   -- hora local de Madrid
    fecha_id       INTEGER NOT NULL REFERENCES dim_fecha (fecha_id),
    hora           TINYINT NOT NULL,
    precio_spot_eur_mwh DOUBLE,
    pvpc_eur_mwh        DOUBLE
);

CREATE VIEW vw_precio_diario AS
SELECT f.fecha, f.anio, f.mes, f.dia_semana, f.festivo,
       avg(p.precio_spot_eur_mwh) AS precio_spot_medio,
       min(p.precio_spot_eur_mwh) AS precio_spot_min,
       max(p.precio_spot_eur_mwh) AS precio_spot_max,
       avg(p.pvpc_eur_mwh)        AS pvpc_medio
FROM fact_precio_horario p JOIN dim_fecha f USING (fecha_id)
GROUP BY ALL;

CREATE VIEW vw_demanda_mensual_nacional AS
SELECT date_trunc('month', f.fecha) AS mes, sum(d.demanda_mwh) AS demanda_mwh
FROM fact_demanda_diaria d
JOIN dim_fecha f USING (fecha_id)
JOIN dim_territorio t USING (territorio_id)
WHERE t.nivel = 'nacional'
GROUP BY ALL;
"""


def construir_dim_fecha(desde: pd.Timestamp, hasta: pd.Timestamp) -> pd.DataFrame:
    """Calendario diario con atributos de fecha y festivos nacionales de España."""
    fechas = pd.date_range(desde.normalize(), hasta.normalize(), freq="D")
    festivos = holidays.country_holidays(
        "ES", years=range(fechas.year.min(), fechas.year.max() + 1)
    )
    nombre_festivo = [festivos.get(f.date()) for f in fechas]
    return pd.DataFrame(
        {
            "fecha_id": fechas.strftime("%Y%m%d").astype(int),
            "fecha": fechas.date,
            "anio": fechas.year,
            "trimestre": fechas.quarter,
            "mes": fechas.month,
            "dia": fechas.day,
            "dia_semana": fechas.day_of_week,
            "nombre_dia": [DIAS[d] for d in fechas.day_of_week],
            "fin_de_semana": fechas.day_of_week >= 5,
            "festivo": [n is not None for n in nombre_festivo],
            "nombre_festivo": nombre_festivo,
        }
    )


def _leer_opcional(origen: Path, nombre: str) -> pd.DataFrame | None:
    ruta = origen / f"{nombre}.parquet"
    return pd.read_parquet(ruta) if ruta.exists() else None


def construir_dim_territorio(
    demanda_ccaa: pd.DataFrame | None, municipios: pd.DataFrame | None
) -> pd.DataFrame:
    """España, sus comunidades y sus provincias, con clave sustituta ``territorio_id``.

    Las comunidades salen de la demanda de REE y de los municipios: REE no publica la demanda
    de Melilla, pero Melilla tiene municipio y % renovable, así que debe estar.
    """
    comunidades: dict[str, str] = {}
    provincias: dict[str, str] = {}
    if municipios is not None:
        comunidades |= dict(zip(municipios["codigo_ccaa"], municipios["ccaa"], strict=True))
        provincias |= dict(zip(municipios["cpro"], municipios["provincia"], strict=True))
    if demanda_ccaa is not None:  # con el nombre de REE si está en las dos fuentes
        comunidades |= dict(zip(demanda_ccaa["codigo_ccaa"], demanda_ccaa["ccaa"], strict=True))
    filas = [("ES", "España", "nacional")]
    filas += [(c, comunidades[c], "ccaa") for c in sorted(comunidades)]
    filas += [(c, provincias[c], "provincia") for c in sorted(provincias)]
    dim = pd.DataFrame(filas, columns=["codigo", "nombre", "nivel"])
    dim.insert(0, "territorio_id", range(1, len(dim) + 1))
    return dim


def _fecha_id(fechas: pd.Series) -> pd.Series:
    return fechas.dt.strftime("%Y%m%d").astype(int)


def construir(
    carpeta_processed: Path | None = None, ruta_warehouse: Path | None = None
) -> dict[str, int]:
    """(Re)construye el Data Warehouse a partir de la zona refinada del Data Lake.

    La carga es idempotente: el fichero se recrea desde cero en cada ejecución.

    Returns:
        Número de filas de cada tabla cargada.
    """
    origen = carpeta_processed or config.PROCESSED_DIR
    destino = ruta_warehouse or config.WAREHOUSE_PATH
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.unlink(missing_ok=True)

    demanda = pd.read_parquet(origen / "demanda_diaria.parquet")
    precios = pd.read_parquet(origen / "precio_horario.parquet")
    ruta_ccaa = origen / "demanda_ccaa_mensual.parquet"
    ccaa = pd.read_parquet(ruta_ccaa) if ruta_ccaa.exists() else None

    inicio = min(demanda["fecha"].min(), precios["fecha_hora"].min())
    fin = max(demanda["fecha"].max(), precios["fecha_hora"].max())
    dim_fecha = construir_dim_fecha(inicio, fin)

    dim_territorio = construir_dim_territorio(ccaa, _leer_opcional(origen, "municipios"))
    id_territorio = dict(
        zip(dim_territorio["codigo"], dim_territorio["territorio_id"], strict=True)
    )

    fact_diaria = pd.DataFrame(
        {
            "fecha_id": _fecha_id(demanda["fecha"]),
            "territorio_id": id_territorio["ES"],
            "demanda_mwh": demanda["demanda_mwh"],
        }
    )
    fact_precio = precios.assign(
        fecha_id=_fecha_id(precios["fecha_hora"]), hora=precios["fecha_hora"].dt.hour
    )[["fecha_hora_utc", "fecha_hora", "fecha_id", "hora", "precio_spot_eur_mwh", "pvpc_eur_mwh"]]

    with duckdb.connect(str(destino)) as con:
        con.execute(ESQUEMA)
        con.register("dim_fecha_df", dim_fecha)
        con.execute("INSERT INTO dim_fecha SELECT * FROM dim_fecha_df")
        con.register("dim_territorio_df", dim_territorio)
        con.execute("INSERT INTO dim_territorio SELECT * FROM dim_territorio_df")
        con.register("fact_diaria_df", fact_diaria)
        con.execute("INSERT INTO fact_demanda_diaria SELECT * FROM fact_diaria_df")
        con.register("fact_precio_df", fact_precio)
        con.execute("INSERT INTO fact_precio_horario SELECT * FROM fact_precio_df")
        if ccaa is not None:
            ccaa = ccaa.dropna(subset=["demanda_mwh"])
            fact_mensual = pd.DataFrame(
                {
                    "fecha_id": _fecha_id(ccaa["fecha"]),
                    "territorio_id": ccaa["codigo_ccaa"].map(id_territorio),
                    "demanda_mwh": ccaa["demanda_mwh"],
                }
            )
            con.register("fact_mensual_df", fact_mensual)
            con.execute("INSERT INTO fact_demanda_mensual SELECT * FROM fact_mensual_df")
        municipios = _dim_municipio(origen, id_territorio)
        if municipios is not None:
            con.execute(ESQUEMA_MUNICIPIO)
            con.register("dim_municipio_df", municipios)
            con.execute("INSERT INTO dim_municipio SELECT * FROM dim_municipio_df")
            clima = _clima_municipio(origen)
            if clima is not None:
                con.execute(ESQUEMA_CLIMA_MUNICIPIO)
                con.register("clima_municipio_df", clima)
                con.execute("INSERT INTO fact_clima_municipio SELECT * FROM clima_municipio_df")
            transporte = _transporte_municipio(origen)
            if transporte is not None:
                con.execute(ESQUEMA_TRANSPORTE_MUNICIPIO)
                con.register("transporte_municipio_df", transporte)
                con.execute(
                    "INSERT INTO fact_transporte_municipio SELECT * FROM transporte_municipio_df"
                )
            _cargar_territorio(con, origen, id_territorio)
            crear_vista_indicadores(con)
        horaria = _hechos_demanda_horaria(origen, dim_fecha)
        if horaria is not None:
            con.execute(ESQUEMA_DEMANDA_HORARIA)
            con.register("fact_horaria_df", horaria)
            con.execute("INSERT INTO fact_demanda_horaria SELECT * FROM fact_horaria_df")
        temperatura = _hechos_temperatura(origen, id_territorio, dim_fecha)
        if temperatura is not None:
            con.execute(ESQUEMA_TEMPERATURA)
            con.register("fact_temperatura_df", temperatura)
            con.execute("INSERT INTO fact_temperatura_diaria SELECT * FROM fact_temperatura_df")
        tablas = [
            t
            for (t,) in con.execute("SELECT table_name FROM duckdb_tables() ORDER BY 1").fetchall()
        ]
        return {t: con.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in tablas}


ESQUEMA_MUNICIPIO = """
CREATE TABLE dim_municipio (
    codigo_ine     VARCHAR PRIMARY KEY,   -- 5 cifras: provincia + municipio
    nombre         VARCHAR NOT NULL,
    -- Jerarquía desnormalizada (códigos y nombres) y claves de dim_territorio
    cpro           VARCHAR NOT NULL,
    provincia      VARCHAR,
    codigo_ccaa    VARCHAR NOT NULL,
    ccaa           VARCHAR,
    provincia_id   INTEGER REFERENCES dim_territorio (territorio_id),
    ccaa_id        INTEGER REFERENCES dim_territorio (territorio_id),
    poblacion      BIGINT,
    poblacion_hace_10 DOUBLE,             -- vacío si el municipio no existía hace 10 años
    crecimiento_10a_pct DOUBLE,
    superficie_km2 DOUBLE,
    densidad_hab_km2 DOUBLE,
    lat            DOUBLE,
    lon            DOUBLE
);
"""


def _dim_municipio(origen: Path, id_territorio: dict[str, int]) -> pd.DataFrame | None:
    """Municipios (INE + padrón + GISCO) enlazados a su comunidad de ``dim_territorio``."""
    ruta = origen / "municipios.parquet"
    if not ruta.exists():
        return None
    tabla = pd.read_parquet(ruta)
    return pd.DataFrame(
        {
            "codigo_ine": tabla["codigo_ine"],
            "nombre": tabla["nombre"],
            "cpro": tabla["cpro"],
            "provincia": tabla["provincia"],
            "codigo_ccaa": tabla["codigo_ccaa"],
            "ccaa": tabla["ccaa"],
            "provincia_id": tabla["cpro"].map(id_territorio).astype("Int64"),
            "ccaa_id": tabla["codigo_ccaa"].map(id_territorio).astype("Int64"),
            "poblacion": tabla["poblacion"].astype("Int64"),
            "poblacion_hace_10": tabla["poblacion_hace_10"],
            "crecimiento_10a_pct": tabla["crecimiento_10a_pct"],
            "superficie_km2": tabla["superficie_km2"],
            "densidad_hab_km2": tabla["densidad_hab_km2"],
            "lat": tabla["lat"],
            "lon": tabla["lon"],
        }
    )


ESQUEMA_CLIMA_MUNICIPIO = """
CREATE TABLE fact_clima_municipio (
    codigo_ine     VARCHAR PRIMARY KEY REFERENCES dim_municipio (codigo_ine),
    indicativo     VARCHAR NOT NULL,      -- estación de AEMET más cercana
    estacion       VARCHAR,
    altitud_estacion DOUBLE,
    distancia_km   DOUBLE,
    tmed_anual     DOUBLE,
    tmax_media_verano DOUBLE,
    dias_calor_35  DOUBLE,                -- días al año con máxima >= 35 °C
    grados_dia_refrigeracion DOUBLE,      -- suma anual de max(0, tmed - 21)
    tmax_absoluta  DOUBLE,
    humedad_media_pct DOUBLE,             -- de la estación más cercana que mide humedad
    viento_medio_ms DOUBLE,               -- de la estación más cercana que mide viento
    racha_max_ms   DOUBLE
);
"""


def _clima_municipio(origen: Path) -> pd.DataFrame | None:
    """Clima reciente de cada municipio (estación de AEMET más cercana)."""
    ruta = origen / "clima_municipios.parquet"
    if not ruta.exists():
        return None
    # Las tablas anteriores a la humedad y el viento (I19) se cargan con esas columnas vacías
    return pd.read_parquet(ruta).reindex(columns=COLUMNAS_FACT_CLIMA)


#: Columnas de ``fact_clima_municipio`` en el orden del ``CREATE TABLE``.
COLUMNAS_FACT_CLIMA = [
    linea.split()[0]
    for linea in ESQUEMA_CLIMA_MUNICIPIO.strip().splitlines()[1:-1]
    if linea.strip() and not linea.strip().startswith("--")
]


ESQUEMA_TRANSPORTE_MUNICIPIO = """
CREATE TABLE fact_transporte_municipio (
    codigo_ine     VARCHAR PRIMARY KEY REFERENCES dim_municipio (codigo_ine),
    dist_salida_autovia_km DOUBLE NOT NULL,  -- salida de autopista/autovía más cercana (OSM)
    aeropuerto_iata VARCHAR NOT NULL,        -- aeropuerto con vuelos regulares más cercano
    aeropuerto     VARCHAR,
    dist_aeropuerto_km DOUBLE NOT NULL       -- distancias en línea recta desde el centroide
);
"""


def _transporte_municipio(origen: Path) -> pd.DataFrame | None:
    """Accesibilidad por carretera y avión de cada municipio."""
    ruta = origen / "transporte_municipios.parquet"
    return pd.read_parquet(ruta) if ruta.exists() else None


#: Indicadores territoriales de cada municipio (``cpd.etl``: conectividad, infraestructura,
#: relieve, sismicidad y agua). Una tabla de hechos por fuente, con la misma clave.
ESQUEMAS_TERRITORIO: dict[str, tuple[str, str]] = {
    "fact_conectividad_municipio": (
        "conectividad_municipios",
        """
        codigo_ine        VARCHAR PRIMARY KEY REFERENCES dim_municipio (codigo_ine),
        cobertura_ftth    DOUBLE,   -- fracción de hogares (SETID)
        cobertura_100mbps DOUBLE,
        cobertura_1gbps   DOUBLE,
        anio_cobertura    INTEGER,
        dist_ixp_km       DOUBLE,   -- punto neutro más cercano (PeeringDB)
        ixp_cercano       VARCHAR
        """,
    ),
    "fact_infraestructura_municipio": (
        "infraestructura_municipios",
        """
        codigo_ine                VARCHAR PRIMARY KEY REFERENCES dim_municipio (codigo_ine),
        dist_subestacion_220kv_km DOUBLE,   -- OpenStreetMap
        dist_subestacion_400kv_km DOUBLE,
        dist_puerto_km            DOUBLE,
        pct_suelo_industrial      DOUBLE    -- % de la superficie municipal (0-100)
        """,
    ),
    "fact_relieve_municipio": (
        "relieve_municipios",
        """
        codigo_ine          VARCHAR PRIMARY KEY REFERENCES dim_municipio (codigo_ine),
        pendiente_media_pct DOUBLE,   -- Copernicus DEM GLO-90
        pct_terreno_llano   DOUBLE
        """,
    ),
    "fact_sismicidad_municipio": (
        "sismicidad_municipios",
        """
        codigo_ine         VARCHAR PRIMARY KEY REFERENCES dim_municipio (codigo_ine),
        sismicidad_ab_g    DOUBLE,    -- aceleración sísmica básica (NCSR-02)
        sismicidad_listado BOOLEAN    -- figura en el anejo 1 (ab >= 0,04 g)
        """,
    ),
    "fact_agua_municipio": (
        "agua_municipios",
        """
        codigo_ine              VARCHAR PRIMARY KEY REFERENCES dim_municipio (codigo_ine),
        estres_hidrico_score    DOUBLE,   -- WRI Aqueduct 4.0, 0-5
        estres_hidrico_2050     DOUBLE,
        estres_hidrico_cat      INTEGER,
        estres_hidrico_imputado BOOLEAN,
        estres_hidrico_ratio    DOUBLE,   -- extracciones / recurso renovable (sin tope)
        estres_hidrico_indice   DOUBLE,   -- 1 + log2(ratio / 0,1): escala de Aqueduct sin tope
        estres_hidrico_2050_ratio  DOUBLE,
        estres_hidrico_2050_indice DOUBLE,
        riesgo_sequia           DOUBLE,   -- 0-5
        variabilidad_interanual DOUBLE,   -- 0-5
        variabilidad_estacional DOUBLE    -- 0-5
        """,
    ),
    "fact_demografia_municipio": (
        "demografia_municipios",
        """
        codigo_ine             VARCHAR PRIMARY KEY REFERENCES dim_municipio (codigo_ine),
        edad_media             DOUBLE,   -- INE, Atlas de Distribución de Renta (ADRH)
        pct_menor_18           DOUBLE,
        pct_65_mas             DOUBLE,   -- envejecimiento
        renta_neta_persona_eur DOUBLE,
        paro_registrado        DOUBLE,   -- SEPE, media de los 12 meses
        paro_registrado_pct    DOUBLE    -- sobre la población de 18 a 64 años
        """,
    ),
    "fact_inundacion_municipio": (
        "inundacion_municipios",
        """
        codigo_ine         VARCHAR PRIMARY KEY REFERENCES dim_municipio (codigo_ine),
        pct_inundable_t100 DOUBLE   -- % de la superficie en la lámina de T = 100 años (SNCZI)
        """,
    ),
}


def _cargar_territorio(
    con: duckdb.DuckDBPyConnection, origen: Path, id_territorio: dict[str, int]
) -> None:
    """Carga las tablas territoriales que existan y las renovables por comunidad."""
    for tabla, (fichero, columnas) in ESQUEMAS_TERRITORIO.items():
        ruta = origen / f"{fichero}.parquet"
        if not ruta.exists():
            continue
        nombres = [linea.split()[0] for linea in columnas.strip().splitlines()]
        datos = pd.read_parquet(ruta)[nombres]
        con.execute(f"CREATE TABLE {tabla} ({columnas})")
        con.register(f"{tabla}_df", datos)
        con.execute(f"INSERT INTO {tabla} SELECT * FROM {tabla}_df")
    ruta = origen / "renovables_ccaa.parquet"
    if ruta.exists():
        renovables = pd.read_parquet(ruta)
        datos = pd.DataFrame(
            {
                "territorio_id": renovables["codigo_ccaa"].map(id_territorio).astype("Int64"),
                "anio": renovables["anio"].astype(int),
                "pct_renovable": renovables["pct_renovable"],
            }
        ).dropna(subset=["territorio_id"])
        con.execute(
            "CREATE TABLE fact_renovables_ccaa ("
            "territorio_id INTEGER NOT NULL REFERENCES dim_territorio (territorio_id), "
            "anio INTEGER NOT NULL, pct_renovable DOUBLE, PRIMARY KEY (territorio_id, anio))"
        )
        con.register("renovables_df", datos)
        con.execute("INSERT INTO fact_renovables_ccaa SELECT * FROM renovables_df")
    for tabla, (fichero, clave, columnas) in ESQUEMAS_POR_TERRITORIO.items():
        datos = _leer_opcional(origen, fichero)
        if datos is None:
            continue
        nombres = [linea.split()[0] for linea in columnas.strip().splitlines()]
        datos = datos.assign(territorio_id=datos[clave].map(id_territorio).astype("Int64"))
        con.execute(
            f"CREATE TABLE {tabla} (territorio_id INTEGER PRIMARY KEY "
            f"REFERENCES dim_territorio (territorio_id), {columnas})"
        )
        con.register(
            f"{tabla}_df", datos[["territorio_id", *nombres]].dropna(subset=["territorio_id"])
        )
        con.execute(f"INSERT INTO {tabla} SELECT * FROM {tabla}_df")
    agua = _leer_opcional(origen, "precio_agua")
    if agua is not None:
        con.execute(
            "CREATE TABLE fact_precio_agua (anio INTEGER PRIMARY KEY, precio_agua_eur_m3 DOUBLE)"
        )
        con.register("precio_agua_df", agua[["anio", "precio_agua_eur_m3"]])
        con.execute("INSERT INTO fact_precio_agua SELECT * FROM precio_agua_df")
    existentes = _leer_opcional(origen, "cpd_existentes")
    if existentes is not None:
        con.execute(ESQUEMA_CPD_EXISTENTES)
        datos = existentes[["fuente", "nombre", "operador", "lat", "lon"]].copy()
        datos.insert(0, "cpd_id", range(1, len(datos) + 1))
        con.register("cpd_existentes_df", datos)
        con.execute("INSERT INTO dim_cpd_existente SELECT * FROM cpd_existentes_df")


#: Datos por comunidad o provincia: tabla → (fichero, clave del fichero, columnas).
ESQUEMAS_POR_TERRITORIO: dict[str, tuple[str, str, str]] = {
    "fact_socioeconomia_ccaa": (
        "socioeconomia_ccaa",
        "codigo_ccaa",
        """
        salario_medio_eur       DOUBLE,   -- INE, encuesta de estructura salarial
        salario_medio_imputado  BOOLEAN,
        pct_estudios_superiores DOUBLE
        """,
    ),
    "fact_suelo_provincia": (
        "precio_suelo_provincia",
        "cpro",
        """
        precio_suelo_urbano_eur_m2 DOUBLE,  -- MITMA, valor tasado del suelo urbano
        precio_suelo_imputado      BOOLEAN
        """,
    ),
}

ESQUEMA_CPD_EXISTENTES = """
CREATE TABLE dim_cpd_existente (
    cpd_id   INTEGER PRIMARY KEY,
    fuente   VARCHAR NOT NULL,   -- peeringdb u osm
    nombre   VARCHAR,
    operador VARCHAR,
    lat      DOUBLE NOT NULL,
    lon      DOUBLE NOT NULL
);
"""

#: Tablas de hechos por municipio que entran en ``vw_indicadores_municipio``, en el orden de
#: ``cpd.territorio.TABLAS_MUNICIPIO`` (así las columnas salen en el mismo orden).
HECHOS_MUNICIPIO: tuple[str, ...] = (
    "fact_clima_municipio",
    "fact_transporte_municipio",
    "fact_conectividad_municipio",
    "fact_infraestructura_municipio",
    "fact_relieve_municipio",
    "fact_sismicidad_municipio",
    "fact_agua_municipio",
    "fact_demografia_municipio",
    "fact_inundacion_municipio",
)
VISTA_INDICADORES = "vw_indicadores_municipio"


def crear_vista_indicadores(con: duckdb.DuckDBPyConnection) -> None:
    """Crea ``vw_indicadores_municipio`` con las tablas que se hayan cargado.

    Reproduce ``cpd.territorio.unir_indicadores``: municipios + hechos por municipio + datos de
    su comunidad (el último año de renovables) y su provincia + el último precio del agua.
    """
    existen = {t for (t,) in con.execute("SELECT table_name FROM duckdb_tables()").fetchall()}
    columnas = ["m.* EXCLUDE (provincia_id, ccaa_id)"]
    uniones = []
    for i, tabla in enumerate(t for t in HECHOS_MUNICIPIO if t in existen):
        columnas.append(f"h{i}.* EXCLUDE (codigo_ine)")
        uniones.append(f"LEFT JOIN {tabla} h{i} USING (codigo_ine)")
    if "fact_renovables_ccaa" in existen:
        columnas.append("ren.pct_renovable")
        uniones.append(
            "LEFT JOIN (SELECT territorio_id, arg_max(pct_renovable, anio) AS pct_renovable "
            "FROM fact_renovables_ccaa GROUP BY ALL) ren ON ren.territorio_id = m.ccaa_id"
        )
    if "fact_socioeconomia_ccaa" in existen:
        columnas.append("soc.* EXCLUDE (territorio_id)")
        uniones.append("LEFT JOIN fact_socioeconomia_ccaa soc ON soc.territorio_id = m.ccaa_id")
    if "fact_suelo_provincia" in existen:
        columnas.append("sue.* EXCLUDE (territorio_id)")
        uniones.append("LEFT JOIN fact_suelo_provincia sue ON sue.territorio_id = m.provincia_id")
    if "fact_precio_agua" in existen:
        columnas.append(
            "(SELECT arg_max(precio_agua_eur_m3, anio) FROM fact_precio_agua) AS precio_agua_eur_m3"
        )
    con.execute(
        f"CREATE VIEW {VISTA_INDICADORES} AS SELECT {', '.join(columnas)} "
        f"FROM dim_municipio m {' '.join(uniones)} ORDER BY m.codigo_ine"
    )


ESQUEMA_DEMANDA_HORARIA = """
CREATE TABLE fact_demanda_horaria (
    fecha_hora_utc TIMESTAMPTZ PRIMARY KEY,
    fecha_hora     TIMESTAMP NOT NULL,   -- hora local de Madrid
    fecha_id       INTEGER NOT NULL REFERENCES dim_fecha (fecha_id),
    hora           TINYINT NOT NULL,
    demanda_mw     DOUBLE NOT NULL,      -- media de la hora (= MWh consumidos en la hora)
    demanda_max_mw DOUBLE NOT NULL,      -- punta instantánea (máximo de 5 minutos)
    demanda_prevista_ree_mw DOUBLE       -- previsión oficial de REE
);

CREATE VIEW vw_punta_diaria AS
SELECT f.fecha, f.anio, f.mes, f.dia_semana, f.festivo,
       max(h.demanda_max_mw) AS punta_mw,
       arg_max(h.hora, h.demanda_max_mw) AS hora_punta,
       min(h.demanda_mw) AS valle_mw,
       avg(h.demanda_mw) AS media_mw,
       count(*) AS horas              -- < 23 indica un día incompleto en la fuente
FROM fact_demanda_horaria h JOIN dim_fecha f USING (fecha_id)
GROUP BY ALL;
"""


def _hechos_demanda_horaria(origen: Path, dim_fecha: pd.DataFrame) -> pd.DataFrame | None:
    """Demanda horaria peninsular (media, punta y previsión de REE) desde 2019."""
    ruta = origen / "demanda_horaria.parquet"
    if not ruta.exists():
        return None
    tabla = pd.read_parquet(ruta)
    tabla = tabla.assign(fecha_id=_fecha_id(tabla["fecha_hora"]), hora=tabla["fecha_hora"].dt.hour)
    tabla = tabla[tabla["fecha_id"].isin(dim_fecha["fecha_id"])]
    columnas = [
        "fecha_hora_utc",
        "fecha_hora",
        "fecha_id",
        "hora",
        "demanda_mw",
        "demanda_max_mw",
        "demanda_prevista_ree_mw",
    ]
    return tabla[columnas]


ESQUEMA_TEMPERATURA = """
CREATE TABLE fact_temperatura_diaria (
    fecha_id      INTEGER NOT NULL REFERENCES dim_fecha (fecha_id),
    territorio_id INTEGER NOT NULL REFERENCES dim_territorio (territorio_id),
    tmed DOUBLE, tmax DOUBLE, tmin DOUBLE,
    grados_dia_frio DOUBLE, grados_dia_calor DOUBLE,
    PRIMARY KEY (fecha_id, territorio_id)
);
"""


def _hechos_temperatura(
    origen: Path, id_territorio: dict[str, int], dim_fecha: pd.DataFrame
) -> pd.DataFrame | None:
    """Temperatura diaria nacional (ponderada) y de la estación de cada comunidad (AEMET)."""
    ruta_nacional = origen / "temperatura_diaria.parquet"
    if not ruta_nacional.exists():
        return None
    from cpd.etl.aemet import BASE_CALOR, BASE_FRIO

    columnas = ["tmed", "tmax", "tmin", "grados_dia_frio", "grados_dia_calor"]
    nacional = pd.read_parquet(ruta_nacional).assign(codigo="ES")
    partes = [nacional]
    ruta_estaciones = origen / "temperatura_estaciones.parquet"
    if ruta_estaciones.exists():
        estaciones = pd.read_parquet(ruta_estaciones).rename(columns={"codigo_ccaa": "codigo"})
        estaciones["grados_dia_frio"] = (BASE_FRIO - estaciones["tmed"]).clip(lower=0)
        estaciones["grados_dia_calor"] = (estaciones["tmed"] - BASE_CALOR).clip(lower=0)
        partes.append(estaciones[estaciones["codigo"].isin(id_territorio)])
    tabla = pd.concat([p[["fecha", "codigo", *columnas]] for p in partes], ignore_index=True)
    tabla = tabla[tabla["fecha"].dt.strftime("%Y%m%d").astype(int).isin(dim_fecha["fecha_id"])]
    return pd.DataFrame(
        {
            "fecha_id": _fecha_id(tabla["fecha"]),
            "territorio_id": tabla["codigo"].map(id_territorio),
            **{c: tabla[c] for c in columnas},
        }
    ).dropna(subset=["territorio_id"])


def consultar(sql: str, ruta_warehouse: Path | None = None) -> pd.DataFrame:
    """Ejecuta una consulta de solo lectura sobre el Data Warehouse y devuelve un DataFrame."""
    with duckdb.connect(str(ruta_warehouse or config.WAREHOUSE_PATH), read_only=True) as con:
        return con.execute(sql).df()
