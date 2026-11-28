-- Esquema en estrella del Data Warehouse (T12). Se ejecuta sobre una base nueva en cada build.
-- Dimensiones: dim_ccaa, dim_provincia, dim_municipio, dim_tiempo.
-- Hechos: hecho_indicadores_municipio, hecho_precio_electrico_diario, hecho_demanda_diaria,
-- hecho_cpd_existente. Las claves foráneas las comprueba DuckDB al insertar.

CREATE TABLE dim_ccaa (
    cod_ccaa_ine VARCHAR PRIMARY KEY,  -- código INE de comunidad o ciudad autónoma (01-19)
    nombre VARCHAR NOT NULL
);

CREATE TABLE dim_provincia (
    cod_provincia VARCHAR PRIMARY KEY,  -- código INE de provincia (01-52)
    provincia VARCHAR NOT NULL,
    cod_ccaa_ine VARCHAR NOT NULL REFERENCES dim_ccaa (cod_ccaa_ine)
);

CREATE TABLE dim_municipio (
    cod_ine VARCHAR PRIMARY KEY,  -- código INE de 5 dígitos, único
    nombre VARCHAR NOT NULL,
    cod_provincia VARCHAR NOT NULL REFERENCES dim_provincia (cod_provincia),
    provincia VARCHAR NOT NULL,
    cod_ccaa_ine VARCHAR NOT NULL REFERENCES dim_ccaa (cod_ccaa_ine),
    superficie_km2 DOUBLE,
    lon DOUBLE,  -- punto representativo del municipio (WGS84)
    lat DOUBLE
);

CREATE TABLE dim_tiempo (
    fecha DATE PRIMARY KEY,
    anio INTEGER NOT NULL,
    mes INTEGER NOT NULL,
    dia INTEGER NOT NULL,
    trimestre INTEGER NOT NULL,
    dia_semana INTEGER NOT NULL  -- ISO: 1 = lunes ... 7 = domingo
);

-- Una fila por municipio con sus indicadores (silver/indicadores.parquet). Los atributos de
-- municipio viven en dim_municipio y no se repiten aquí.
CREATE TABLE hecho_indicadores_municipio (
    cod_ine VARCHAR PRIMARY KEY REFERENCES dim_municipio (cod_ine),

    -- Energía
    pct_renovable DOUBLE,  -- % de generación renovable de la CCAA (REE)

    -- Talento y salario
    salario_medio_eur DOUBLE,
    salario_medio_imputado BOOLEAN,  -- marca: salario imputado por media nacional ponderada
    pct_estudios_superiores DOUBLE,

    -- Suelo y precios
    precio_suelo_urbano_eur_m2 DOUBLE,
    precio_suelo_imputado BOOLEAN,  -- marca: precio de la provincia más cercana
    precio_agua_eur_m3 DOUBLE,  -- valor nacional del INE

    -- Conectividad
    cobertura_ftth DOUBLE,
    cobertura_100mbps DOUBLE,
    cobertura_1gbps DOUBLE,

    -- Distancias (km desde el punto representativo)
    dist_subestacion_220kv_km DOUBLE,
    dist_subestacion_400kv_km DOUBLE,
    dist_ixp_km DOUBLE,
    dist_autopista_km DOUBLE,
    dist_aeropuerto_km DOUBLE,
    dist_puerto_km DOUBLE,
    dist_cpd_km DOUBLE,

    -- CPD existentes (PeeringDB)
    n_cpd_existentes BIGINT,
    hay_cpd BOOLEAN,

    -- Población y crecimiento
    poblacion_50km DOUBLE,
    crecimiento_10a_pct DOUBLE,

    -- Terreno
    pct_suelo_industrial DOUBLE,
    pct_terreno_llano DOUBLE,
    pendiente_media_pct DOUBLE,

    -- Estrés hídrico (WRI Aqueduct)
    estres_hidrico_score DOUBLE,
    estres_hidrico_cat BIGINT,  -- codificación de WRI (-1 = árida y de bajo uso)
    estres_hidrico_label VARCHAR,
    estres_hidrico_imputado BOOLEAN,  -- marca: subcuenca vecina válida
    estres_hidrico_2050 DOUBLE,

    -- Sismicidad (NCSR-02)
    sismicidad_listado BOOLEAN,
    sismicidad_ab_g DOUBLE,

    -- Clima (AEMET); columnas a NULL mientras falte la fuente
    estacion_aemet_cod VARCHAR,
    dist_estacion_km DOUBLE,
    temp_media_anual DOUBLE,
    temp_max_abs DOUBLE,
    dias_calor DOUBLE
);

-- Precio diario por tipo (PVPC o spot) desde bronze/ree/precios_diarios.parquet.
-- ``precio_eur_mwh`` es la media de los ``intervalos`` del día (lo calcula la ingesta).
CREATE TABLE hecho_precio_electrico_diario (
    fecha DATE NOT NULL REFERENCES dim_tiempo (fecha),
    tipo_precio VARCHAR NOT NULL,
    precio_eur_mwh DOUBLE,
    intervalos BIGINT,
    PRIMARY KEY (fecha, tipo_precio)
);

-- Demanda eléctrica diaria de España desde bronze/ree/demanda_diaria.parquet.
CREATE TABLE hecho_demanda_diaria (
    fecha DATE PRIMARY KEY REFERENCES dim_tiempo (fecha),
    demanda_mwh DOUBLE
);

-- Instalaciones de PeeringDB. cod_ine es NULL si la instalación no tiene coordenadas o cae
-- fuera de todos los municipios (mar).
CREATE TABLE hecho_cpd_existente (
    id BIGINT PRIMARY KEY,
    nombre VARCHAR,
    cod_ine VARCHAR REFERENCES dim_municipio (cod_ine),
    lat DOUBLE,
    lon DOUBLE,
    organizacion VARCHAR
);
