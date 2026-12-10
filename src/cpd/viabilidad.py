"""Puntuación de viabilidad (0-100) de cada municipio para instalar un CPD.

Método: **análisis multicriterio** (MCDA, *Multi-Criteria Decision Analysis*), el estándar en
estudios de ubicación de infraestructuras:

1. Para cada municipio se calculan **variables** a partir del Data Lake (clima, energía,
   población, suelo…), según los parámetros del CPD que se quiere instalar.
2. Cada variable se **normaliza a 0-100** (100 = lo mejor para un CPD) con un min-max
   recortado a los percentiles 2 y 98, para que unos pocos valores extremos no aplasten la
   escala del resto.
3. Las variables se agrupan en **dimensiones** (las del enunciado) con pesos internos.
4. La puntuación global es la **media ponderada** de las dimensiones con datos. Las que aún no
   los tienen (conectividad, agua) se excluyen y los pesos de las demás se reescalan; el
   resultado indica qué dimensiones se han usado.
5. **Filtros de exclusión**: condiciones que descartan un municipio sea cual sea su nota.
6. **Explicación**: para cada municipio, su mejor y su peor dimensión.
7. **Validación**: se comprueba si los municipios donde el mercado ya ha instalado CPD
   (PeeringDB) salen bien puntuados.

Los pesos por defecto son una propuesta razonada (ver ``docs/04``) y se pueden cambiar.
"""

from __future__ import annotations

import json
import logging
import unicodedata
from dataclasses import asdict, dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd
import requests
from sklearn.neighbors import BallTree

from cpd import config, territorio

log = logging.getLogger(__name__)

RADIO_TIERRA_KM = 6371.0
#: Sistemas eléctricos aislados o con enlace limitado con la península.
EXTRAPENINSULARES = {"IB", "CN", "CE", "ML"}
URL_PEERINGDB = "https://www.peeringdb.com/api/fac?country=ES"
CARPETA = "viabilidad"
#: Consumo del CPD, en % de la demanda anual de su comunidad, a partir del cual la nota de esa
#: variable es 0. Es un umbral razonado, no medido: una carga nueva equivalente a la cuarta
#: parte de la demanda regional exigiría refuerzos de red de varios años. Con escala absoluta,
#: la potencia del CPD sí mueve la nota (con min-max, multiplicar el consumo por una constante
#: no cambiaba ninguna).
PESO_RED_MAXIMO_PCT = 25.0


@dataclass
class ParametrosCPD:
    """Características del CPD que se evalúa (entradas del simulador)."""

    potencia_it_mw: float = 50.0
    pue: float = 1.3
    factor_carga: float = 0.75

    @property
    def consumo_anual_mwh(self) -> float:
        return self.potencia_it_mw * self.factor_carga * self.pue * 8760


@dataclass(frozen=True)
class Criterio:
    """Una variable de la puntuación."""

    variable: str
    dimension: str
    sentido: str  # "mayor" (más es mejor) o "menor"
    peso: float = 1.0  # peso dentro de su dimensión
    log: bool = False  # escala logarítmica (variables muy asimétricas, como la población)
    descripcion: str = ""
    #: Escala **absoluta** ``(mejor posible, peor posible)`` en las unidades de la variable. Por
    #: defecto (``None``) la nota es relativa: min-max entre los candidatos (percentiles 2-98),
    #: así que el peor candidato siempre saca 0. Con una escala absoluta, 0 solo lo saca un
    #: valor tan malo como el extremo de la escala, aunque muchos candidatos empaten.
    escala: tuple[float, float] | None = None


CRITERIOS: tuple[Criterio, ...] = (
    Criterio("grados_dia_refrigeracion", "clima", "menor", 0.5, descripcion="Calor que obliga a refrigerar (°C·día/año)"),
    Criterio("dias_calor_35", "clima", "menor", 0.3, descripcion="Días al año con máxima ≥ 35 °C"),
    Criterio("tmax_absoluta", "clima", "menor", 0.2, descripcion="Máxima absoluta reciente (°C)"),
    Criterio("peso_cpd_red_ccaa_pct", "energia", "menor", 0.24, escala=(0.0, PESO_RED_MAXIMO_PCT), descripcion="Consumo del CPD sobre la demanda de su comunidad (%)"),
    Criterio("sistema_peninsular", "energia", "mayor", 0.16, descripcion="1 = sistema peninsular; 0 = islas, Ceuta o Melilla"),
    Criterio("poblacion_50km", "talento", "mayor", 0.7, log=True, descripcion="Habitantes a menos de 50 km (personal técnico y servicios)"),
    Criterio("crecimiento_10a_pct", "talento", "mayor", 0.3, descripcion="Crecimiento de la población en 10 años (%)"),
    Criterio("densidad_desvio", "suelo", "menor", 0.4, descripcion="Distancia (en órdenes de magnitud) a una densidad periurbana de 1.000 hab/km²"),
    Criterio("dist_salida_autovia_km", "transporte", "menor", 0.6, log=True, descripcion="Distancia a la salida de autovía más cercana (km)"),
    Criterio("dist_aeropuerto_km", "transporte", "menor", 0.4, descripcion="Distancia al aeropuerto con vuelos regulares más cercano (km)"),
    # Variables territoriales de Arnau (cpd.etl.*): entran dentro de las dimensiones de arriba
    # sin cambiar PESOS_DIMENSION. En energía y suelo, las variables de Mario conservan su
    # proporción (0,6/0,4 y 1) y pasan a pesar el 40 % de la dimensión. Si una tabla aún no
    # se ha generado, sus criterios se ignoran y la dimensión se calcula con el resto.
    Criterio("dist_subestacion_220kv_km", "energia", "menor", 0.25, log=True, descripcion="Distancia a la subestación de 220 kV o más (km): coste y plazo de la conexión"),
    Criterio("dist_subestacion_400kv_km", "energia", "menor", 0.15, log=True, descripcion="Distancia a la subestación de 400 kV (km): potencias de hiperescala"),
    Criterio("pct_renovable", "energia", "mayor", 0.20, descripcion="Generación renovable de la comunidad (fracción): energía verde y CO₂"),
    Criterio("dist_ixp_km", "conectividad", "menor", 0.5, log=True, descripcion="Distancia al punto neutro (IXP) más cercano (km): latencia"),
    Criterio("cobertura_1gbps", "conectividad", "mayor", 0.3, descripcion="Hogares con cobertura de 1 Gbps (fracción): fibra desplegada"),
    Criterio("cobertura_ftth", "conectividad", "mayor", 0.2, descripcion="Hogares con fibra hasta el hogar (fracción)"),
    # Agua: escalas absolutas de WRI Aqueduct (ver docs/04, 4.11). El estrés usa el índice sin
    # tope (1 = 10 % del recurso extraído, +1 cada vez que se duplica; 8 = 1.280 %): con el
    # bws_score saturado en 5 y la escala relativa, un tercio de los candidatos sacaba un 0.
    Criterio("estres_hidrico_indice", "agua", "menor", 0.35, escala=(0.0, 8.0), descripcion="Estrés hídrico actual de la subcuenca (índice de Aqueduct sin tope)"),
    Criterio("estres_hidrico_2050_indice", "agua", "menor", 0.15, escala=(0.0, 8.0), descripcion="Estrés hídrico previsto en 2050 (índice de Aqueduct sin tope)"),
    Criterio("riesgo_sequia", "agua", "menor", 0.30, escala=(0.0, 5.0), descripcion="Riesgo de sequía (WRI Aqueduct, 0-5)"),
    Criterio("variabilidad_interanual", "agua", "menor", 0.10, escala=(0.0, 5.0), descripcion="Variabilidad del recurso entre años (WRI Aqueduct, 0-5)"),
    Criterio("variabilidad_estacional", "agua", "menor", 0.10, escala=(0.0, 5.0), descripcion="Variabilidad del recurso dentro del año (WRI Aqueduct, 0-5)"),
    Criterio("pct_terreno_llano", "suelo", "mayor", 0.3, descripcion="Superficie con pendiente baja (fracción): parcelas edificables"),
    Criterio("pct_suelo_industrial", "suelo", "mayor", 0.1, descripcion="Superficie de suelo industrial (OSM, % del municipio)"),
    Criterio("sismicidad_ab_g", "suelo", "menor", 0.2, descripcion="Aceleración sísmica básica (g, NCSR-02)"),
    Criterio("dist_puerto_km", "transporte", "menor", 0.15, log=True, descripcion="Distancia al puerto comercial más cercano (km)"),
    Criterio("pct_estudios_superiores", "talento", "mayor", 0.2, descripcion="Población con estudios superiores en la comunidad (%)"),
)  # fmt: skip

#: Peso de cada dimensión del enunciado en la puntuación global. Se ajustaron comprobando
#: que los municipios con CPD reales (PeeringDB) salieran bien puntuados (ver ``docs/04``):
#: la energía pesa poco porque apenas distingue entre municipios peninsulares y el talento
#: (población a 50 km) pesa más porque mide la cercanía a un área metropolitana. Añadir solo
#: el transporte sube el percentil mediano de los CPD reales de 77 a 80; con los pesos
#: revisados llega a 81. Se eligieron con esos mismos CPD: no es una validación independiente.
PESOS_DIMENSION: dict[str, float] = {
    "clima": 0.20,
    "energia": 0.10,
    "conectividad": 0.20,
    "talento": 0.25,
    "transporte": 0.15,
    "suelo": 0.05,
    "agua": 0.05,
}
#: Densidad típica de un municipio periurbano con suelo industrial (hab/km²).
DENSIDAD_OBJETIVO = 1_000
#: Nota (0-100) de una variable sin dato: el centro de la escala, para que no premie ni
#: penalice. Afecta, por ejemplo, al crecimiento de los municipios creados hace menos de 10
#: años y al peso en la demanda de Melilla, que REE no publica.
NOTA_NEUTRA = 50.0
#: Nota final de 1 a 10 que pide el enunciado, en pasos de medio punto: entre el puesto 10 y
#: el 50 hay menos de 4 puntos sobre 100, así que un decimal daría una precisión que la nota no
#: tiene. Se calcula lineal desde la puntuación 0-100 (0 -> 1, 100 -> 10).
CALIFICACION_MINIMA = 1.0
CALIFICACION_MAXIMA = 10.0
PASO_CALIFICACION = 0.5
#: Variables sin las que no se pueden aplicar los filtros: si faltan, el municipio se excluye.
VARIABLES_FILTRO = ("poblacion", "poblacion_50km")
#: Dimensiones sin datos todavía y su responsable.
PENDIENTES = {
    "conectividad": "falta conectividad_municipios.parquet (cpd.etl.conectividad)",
    "agua": "falta agua_municipios.parquet (cpd.etl.agua)",
}


@dataclass
class Filtros:
    """Condiciones de exclusión."""

    #: Mercado de personal técnico y servicios: habitantes de todos los municipios cuyo
    #: centroide está a menos de 50 km. Es independiente del mínimo del propio municipio.
    poblacion_50km_minima: float = 100_000
    #: Un CPD grande necesita suelo industrial, servicios municipales y accesos.
    poblacion_municipio_minima: float = 5_000
    excluir_extrapeninsulares: bool = False
    #: Zona de búsqueda: códigos de comunidad (``MD``, ``CT``…) y nombres de provincia. Vacío =
    #: toda España. La escala 0-100 se calcula solo entre los candidatos de la zona, así que la
    #: puntuación responde a "¿cuál es el mejor municipio **dentro** de la zona elegida?".
    comunidades: tuple[str, ...] = ()
    provincias: tuple[str, ...] = ()
    #: Requisitos del CPD (decisión I20). ``None`` o 0 = sin requisito. Un municipio sin el
    #: dato no se excluye: el requisito solo quita los que seguro no lo cumplen.
    #: Generación renovable mínima de la comunidad (fracción 0-1).
    pct_renovable_minimo: float = 0.0
    #: Latencia de ida y vuelta máxima al punto neutro más cercano (ms), por fibra.
    latencia_maxima_ms: float | None = None
    #: Consumo de agua máximo (L por kWh de TI), estimado con la refrigeración y el clima.
    wue_maximo: float | None = None


#: Luz en la fibra: unos 200.000 km/s, es decir, 200 km por milisegundo.
VELOCIDAD_FIBRA_KM_MS = 200.0
#: El cable no va en línea recta: recorrido típico 1,5 veces la distancia geodésica.
FACTOR_RUTA_FIBRA = 1.5
#: Columna con el WUE estimado de cada municipio (la añade el dashboard según la refrigeración).
COLUMNA_WUE = "wue_estimado_l_kwh"


def latencia_ms(distancia_km: pd.Series) -> pd.Series:
    """Latencia de ida y vuelta (ms) por fibra para una distancia en línea recta (km)."""
    return 2 * distancia_km * FACTOR_RUTA_FIBRA / VELOCIDAD_FIBRA_KM_MS


class SinCandidatosError(ValueError):
    """Ningún municipio pasa los filtros; dice cuántos quita cada filtro por separado."""

    def __init__(self, excluidos_por_filtro: dict[str, int], total: int) -> None:
        super().__init__("Ningún municipio pasa los filtros de exclusión (o la zona elegida)")
        self.excluidos_por_filtro = excluidos_por_filtro
        self.total = total


# ---------------------------------------------------------------------------
# Variables
# ---------------------------------------------------------------------------


def poblacion_en_radio(municipios: pd.DataFrame, radio_km: float = 50) -> np.ndarray:
    """Habitantes de todos los municipios cuyo centroide está a menos de ``radio_km``."""
    coordenadas = np.radians(municipios[["lat", "lon"]].to_numpy())
    arbol = BallTree(coordenadas, metric="haversine")
    vecinos = arbol.query_radius(coordenadas, r=radio_km / RADIO_TIERRA_KM)
    poblacion = municipios["poblacion"].to_numpy(dtype=float)
    return np.array([poblacion[v].sum() for v in vecinos])


def cargar_transporte(ruta: Path | None = None) -> pd.DataFrame | None:
    """Accesibilidad por transporte de cada municipio, o ``None`` si aún no se ha descargado."""
    ruta = ruta or config.PROCESSED_DIR / "transporte_municipios.parquet"
    if not ruta.exists():
        log.warning("Sin %s: la dimensión de transporte queda pendiente", ruta.name)
        return None
    return pd.read_parquet(ruta)


#: Últimos 12 meses de demanda de cada comunidad en el Data Warehouse.
SQL_DEMANDA_ANUAL_CCAA = """
SELECT t.codigo AS codigo_ccaa, sum(d.demanda_mwh) AS demanda_mwh
FROM fact_demanda_mensual d
JOIN dim_fecha f USING (fecha_id)
JOIN dim_territorio t USING (territorio_id)
WHERE f.fecha > (SELECT max(f2.fecha) FROM fact_demanda_mensual d2
                 JOIN dim_fecha f2 USING (fecha_id)) - INTERVAL 12 MONTH
GROUP BY ALL ORDER BY codigo_ccaa
"""


def demanda_anual_ccaa(ruta: Path | None = None) -> pd.Series:
    """Demanda eléctrica de los últimos 12 meses de cada comunidad (MWh).

    Sin ``ruta`` se lee del Data Warehouse si está al día; si no, del Parquet.
    """
    if ruta is None and territorio.almacen_al_dia(config.WAREHOUSE_PATH, config.PROCESSED_DIR):
        from cpd import warehouse

        tabla = warehouse.consultar(SQL_DEMANDA_ANUAL_CCAA)
        return tabla.set_index("codigo_ccaa")["demanda_mwh"]
    tabla = pd.read_parquet(ruta or config.PROCESSED_DIR / "demanda_ccaa_mensual.parquet")
    ultimos = tabla[tabla["fecha"] > tabla["fecha"].max() - pd.DateOffset(months=12)]
    return ultimos.groupby("codigo_ccaa")["demanda_mwh"].sum()


def variables(
    municipios: pd.DataFrame,
    clima: pd.DataFrame | None,
    demanda_ccaa_mwh: pd.Series,
    cpd: ParametrosCPD,
    transporte: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Tabla de variables por municipio para un CPD concreto.

    Args:
        municipios: tabla de municipios; puede ser ya la de indicadores territoriales
            (``cpd.territorio.cargar_indicadores``), que incluye clima, transporte y el resto.
        clima, transporte: tablas que se unen por ``codigo_ine`` (solo las columnas que aún no
            estén). Si falta el transporte, su dimensión queda como pendiente de datos.
    """
    tabla = municipios
    for otra in (clima, transporte):
        if otra is not None:
            nuevas = [c for c in otra.columns if c == "codigo_ine" or c not in tabla.columns]
            tabla = tabla.merge(otra[nuevas], on="codigo_ine", how="left")
    tabla = tabla.copy()
    tabla["poblacion_50km"] = poblacion_en_radio(tabla)
    tabla["demanda_ccaa_mwh"] = tabla["codigo_ccaa"].map(demanda_ccaa_mwh)
    tabla["peso_cpd_red_ccaa_pct"] = 100 * cpd.consumo_anual_mwh / tabla["demanda_ccaa_mwh"]
    tabla["sistema_peninsular"] = (~tabla["codigo_ccaa"].isin(EXTRAPENINSULARES)).astype(float)
    # Ni el centro de una ciudad (sin suelo) ni un pueblo aislado (sin infraestructuras):
    # lo mejor es una densidad periurbana.
    densidad = np.log10(tabla["densidad_hab_km2"].clip(lower=1))
    tabla["densidad_desvio"] = (densidad - np.log10(DENSIDAD_OBJETIVO)).abs()
    return tabla


# ---------------------------------------------------------------------------
# Puntuación
# ---------------------------------------------------------------------------


def _miles(valor: float) -> str:
    """Entero con punto de miles, como en el resto de la interfaz (``100.000``)."""
    return f"{valor:,.0f}".replace(",", ".")


def normalizar(
    serie: pd.Series,
    sentido: str,
    log: bool = False,
    referencia: pd.Series | None = None,
    escala: tuple[float, float] | None = None,
) -> pd.Series:
    """Escala 0-100 (100 = mejor) con min-max recortado a los percentiles 2 y 98.

    Args:
        referencia: máscara de las filas con las que se calculan los percentiles (los
            municipios candidatos). Así la escala compara candidatos entre sí y no la deforman
            los municipios ya descartados.
        escala: ``(mejor, peor)`` absolutos en las unidades de ``serie``. Si se da, se usan en
            vez de los percentiles y ``sentido``/``log`` se ignoran: 100 en ``mejor``, 0 en
            ``peor`` y lineal entre ambos.
    """
    if escala is not None:
        mejor, peor = escala
        if mejor == peor:
            raise ValueError("La escala absoluta necesita dos extremos distintos")
        fraccion = (serie.astype(float) - peor) / (mejor - peor)
        return 100 * fraccion.clip(0.0, 1.0)
    valores = np.log1p(serie.clip(lower=0)) if log else serie.astype(float)
    base = valores[referencia] if referencia is not None else valores
    bajo, alto = base.quantile(0.02), base.quantile(0.98)
    if alto == bajo:
        return pd.Series(100.0, index=serie.index)
    nota = 100 * (valores.clip(bajo, alto) - bajo) / (alto - bajo)
    return nota if sentido == "mayor" else 100 - nota


def calificacion(puntuacion: pd.Series) -> pd.Series:
    """Puntuación 0-100 a nota de 1 a 10 redondeada a medio punto (NaN se mantiene)."""
    rango = CALIFICACION_MAXIMA - CALIFICACION_MINIMA
    continua = CALIFICACION_MINIMA + rango * puntuacion.astype(float).clip(0, 100) / 100
    return (continua / PASO_CALIFICACION).round() * PASO_CALIFICACION


ZONA = "fuera de la zona elegida"


def _decimal(valor: float) -> str:
    """Un decimal con coma, como en el resto de motivos (``1,0``)."""
    return f"{valor:.1f}".replace(".", ",")


def _condiciones_exclusion(tabla: pd.DataFrame, filtros: Filtros) -> list[tuple[str, pd.Series]]:
    """Cada filtro activo con su motivo y los municipios que no lo cumplen.

    Los motivos llevan la cifra del filtro: hay dos mínimos de población distintos (del
    municipio y a 50 km) y con un texto genérico se confundían.
    """
    condiciones = [
        (
            f"menos de {_miles(filtros.poblacion_municipio_minima)} habitantes en el municipio",
            tabla["poblacion"] < filtros.poblacion_municipio_minima,
        ),
        (
            f"menos de {_miles(filtros.poblacion_50km_minima)} habitantes a 50 km",
            tabla["poblacion_50km"] < filtros.poblacion_50km_minima,
        ),
    ]
    if filtros.excluir_extrapeninsulares:
        condiciones.append(("sistema eléctrico extrapeninsular", tabla["sistema_peninsular"] == 0))
    if filtros.pct_renovable_minimo and "pct_renovable" in tabla.columns:
        condiciones.append(
            (
                f"menos de {filtros.pct_renovable_minimo * 100:.0f} % de generación renovable",
                tabla["pct_renovable"] < filtros.pct_renovable_minimo,
            )
        )
    if filtros.latencia_maxima_ms and "dist_ixp_km" in tabla.columns:
        condiciones.append(
            (
                f"latencia al punto neutro de más de {filtros.latencia_maxima_ms:.0f} ms",
                latencia_ms(tabla["dist_ixp_km"]) > filtros.latencia_maxima_ms,
            )
        )
    if filtros.wue_maximo is not None and COLUMNA_WUE in tabla.columns:
        condiciones.append(
            (
                f"WUE estimado por encima de {_decimal(filtros.wue_maximo)} L/kWh",
                tabla[COLUMNA_WUE] > filtros.wue_maximo,
            )
        )
    # Solo se excluye por falta de datos si no se pueden aplicar los filtros de población. Una
    # variable de un criterio sin dato no excluye: recibe la nota neutra (paso 2).
    condiciones.append(("datos incompletos", tabla[list(VARIABLES_FILTRO)].isna().any(axis=1)))
    if filtros.comunidades:
        condiciones.append((ZONA, ~tabla["codigo_ccaa"].isin(filtros.comunidades)))
    if filtros.provincias:
        condiciones.append((ZONA, ~tabla["provincia"].isin(filtros.provincias)))
    return condiciones


def clave_alfabetica(nombre: object) -> str:
    """Clave para ordenar nombres sin que cuenten tildes ni mayúsculas (Ávila junto a Avilés)."""
    sin_tildes = unicodedata.normalize("NFKD", str(nombre))
    return "".join(c for c in sin_tildes if not unicodedata.combining(c)).casefold()


def ordenar_y_numerar(resultado: pd.DataFrame) -> pd.DataFrame:
    """Ordena por puntuación y, a igual puntuación, por orden alfabético; numera los puestos.

    Cada candidato tiene un puesto distinto (1, 2, 3…): antes los empates compartían puesto y la
    tabla mostraba, por ejemplo, seis municipios en el 52. Los excluidos quedan sin puesto.
    """
    # Sin nombre (tablas de prueba), desempata el código INE o, en su defecto, el índice.
    columna = next((c for c in ("nombre", "codigo_ine") if c in resultado), None)
    nombres = resultado[columna] if columna else resultado.index.to_series(index=resultado.index)
    ordenado = (
        resultado.assign(_alfabetico=nombres.map(clave_alfabetica))
        .sort_values(
            ["excluido", "puntuacion", "_alfabetico"], ascending=[True, False, True], kind="stable"
        )
        .drop(columns="_alfabetico")
    )
    es_candidato = ~ordenado["excluido"].astype(bool)
    puestos = es_candidato.cumsum().where(es_candidato)
    return ordenado.assign(ranking=puestos.astype("Int64"))


def puntuar(
    tabla: pd.DataFrame,
    pesos: dict[str, float] | None = None,
    filtros: Filtros | None = None,
    criterios: tuple[Criterio, ...] = CRITERIOS,
) -> pd.DataFrame:
    """Nota por dimensión, puntuación global, exclusiones, ranking y explicación.

    Returns:
        La tabla de entrada con ``nota_<dimension>``, ``puntuacion``, ``excluido``,
        ``motivo_exclusion``, ``ranking``, ``punto_fuerte`` y ``punto_debil``, ordenada de
        mejor a peor. ``attrs`` incluye las dimensiones usadas y las pendientes.
    """
    pesos = {**PESOS_DIMENSION, **(pesos or {})}
    filtros = filtros or Filtros()
    resultado = tabla.copy()
    # Las dimensiones cuyas variables no están en la tabla (p. ej. sin datos de transporte) se
    # tratan como pendientes, igual que la conectividad.
    criterios = tuple(c for c in criterios if c.variable in resultado.columns)

    # 1. Exclusiones (antes de puntuar, para normalizar solo entre candidatos).
    condiciones = _condiciones_exclusion(resultado, filtros)
    motivo = pd.Series("", index=resultado.index)
    for texto, falla in condiciones:  # la última condición que falla da el motivo
        motivo[falla] = texto
    resultado["excluido"] = motivo != ""
    resultado["motivo_exclusion"] = motivo
    candidatos = ~resultado["excluido"]
    if not candidatos.any():
        en_zona = motivo != ZONA
        por_filtro = {
            texto: int((falla & en_zona).sum())
            for texto, falla in condiciones
            if texto != ZONA and (falla & en_zona).any()
        }
        raise SinCandidatosError(por_filtro, int(en_zona.sum()))

    # 2. Nota de cada dimensión y puntuación global. Una variable sin dato recibe la nota
    # neutra (ni premia ni penaliza) y queda anotada en ``variables_sin_dato``.
    variables = [c.variable for c in criterios]
    sin_dato = resultado[variables].isna()
    resultado["variables_sin_dato"] = sin_dato.apply(
        lambda fila: ", ".join(fila.index[fila]), axis=1
    )
    notas: dict[str, pd.Series] = {}
    for dimension in dict.fromkeys(c.dimension for c in criterios):
        propios = [c for c in criterios if c.dimension == dimension]
        suma = sum(
            normalizar(resultado[c.variable], c.sentido, c.log, candidatos, c.escala).fillna(
                NOTA_NEUTRA
            )
            * c.peso
            for c in propios
        )
        notas[dimension] = suma / sum(c.peso for c in propios)
        resultado[f"nota_{dimension}"] = notas[dimension].round(1)
    activas = {d: pesos[d] for d in notas if pesos.get(d, 0) > 0}
    if not activas:
        raise ValueError("Ninguna dimensión con datos tiene peso mayor que 0")
    total = sum(notas[d] * p for d, p in activas.items()) / sum(activas.values())
    resultado["puntuacion"] = total.round(1)
    resultado["calificacion"] = calificacion(resultado["puntuacion"])

    notas_activas = resultado[[f"nota_{d}" for d in activas]]
    resultado["punto_fuerte"] = notas_activas.idxmax(axis=1).str.removeprefix("nota_")
    resultado["punto_debil"] = notas_activas.idxmin(axis=1).str.removeprefix("nota_")
    resultado = ordenar_y_numerar(resultado)
    resultado.attrs["dimensiones_usadas"] = {
        d: round(p / sum(activas.values()), 3) for d, p in activas.items()
    }
    resultado.attrs["dimensiones_pendientes"] = {
        d: PENDIENTES.get(d, "sin datos") for d in pesos if d not in activas
    }
    return resultado


# ---------------------------------------------------------------------------
# Validación con los CPD existentes
# ---------------------------------------------------------------------------


def cpd_existentes(ruta: Path | None = None) -> pd.DataFrame:
    """CPD existentes en España según PeeringDB (``nombre | ciudad | lat | lon``), con caché."""
    ruta = ruta or config.RAW_DIR / "peeringdb" / "fac_ES.json"
    if not ruta.exists():
        ruta.parent.mkdir(parents=True, exist_ok=True)
        respuesta = requests.get(URL_PEERINGDB, timeout=60)
        respuesta.raise_for_status()
        ruta.write_text(respuesta.text, encoding="utf-8")
    datos = json.loads(ruta.read_text(encoding="utf-8"))["data"]
    tabla = pd.DataFrame(
        {
            "nombre": [d.get("name") for d in datos],
            "ciudad": [d.get("city") for d in datos],
            "lat": [d.get("latitude") for d in datos],
            "lon": [d.get("longitude") for d in datos],
        }
    )
    return tabla.dropna(subset=["lat", "lon"]).reset_index(drop=True)


def validar_con_cpd_existentes(
    puntuacion: pd.DataFrame, existentes: pd.DataFrame, distancia_maxima_km: float = 25
) -> dict:
    """¿Están bien puntuados los municipios donde el mercado ya ha instalado CPD?

    Cada CPD se asigna al municipio no excluido más cercano y se mira en qué percentil de
    puntuación cae ese municipio, **contando cada municipio una vez**. Si la puntuación tiene
    sentido, los municipios con CPD deberían concentrarse en percentiles altos. Es optimista:
    los pesos se revisaron con estos CPD. La validación completa, con intervalo y referencia de
    población, es ``cpd.fiabilidad.validar_por_municipio``. Los CPD a más de ``distancia_maxima_km`` de cualquier
    candidato no cuentan (p. ej. los que quedan fuera de la zona elegida).
    """
    validos = puntuacion[~puntuacion["excluido"]].reset_index(drop=True)
    arbol = BallTree(np.radians(validos[["lat", "lon"]].to_numpy()), metric="haversine")
    distancia, indice = arbol.query(np.radians(existentes[["lat", "lon"]].to_numpy()), k=1)
    indice = indice[distancia[:, 0] * RADIO_TIERRA_KM <= distancia_maxima_km, 0]
    if len(indice) == 0:
        return {}
    percentil = validos["puntuacion"].rank(pct=True) * 100
    # Cada municipio cuenta una vez: contando CPD, Madrid pesaba tantas veces como CPD tiene.
    municipios = pd.unique(indice)
    de_cpd = percentil.iloc[municipios]
    return {
        "cpd": len(indice),
        "municipios_con_cpd": len(municipios),
        "percentil_mediano": round(float(de_cpd.median()), 1),
        "pct_en_el_25_superior": round(float((de_cpd >= 75).mean() * 100), 1),
        "pct_en_el_10_superior": round(float((de_cpd >= 90).mean() * 100), 1),
    }


# ---------------------------------------------------------------------------
# Ejecución
# ---------------------------------------------------------------------------


@dataclass
class ResultadoViabilidad:
    tabla: pd.DataFrame
    validacion: dict = field(default_factory=dict)


def ejecutar(
    cpd: ParametrosCPD | None = None,
    pesos: dict[str, float] | None = None,
    filtros: Filtros | None = None,
    validar: bool = True,
    carpeta: Path | None = None,
) -> ResultadoViabilidad:
    """Calcula la puntuación de todos los municipios y guarda el resultado en ``models/viabilidad``."""
    cpd = cpd or ParametrosCPD()
    # Municipios con clima, transporte y los indicadores territoriales que estén generados.
    indicadores = territorio.cargar_indicadores()
    tabla = puntuar(variables(indicadores, None, demanda_anual_ccaa(), cpd), pesos, filtros)
    validacion: dict = {}
    validacion_municipios: dict = {}
    if validar:
        try:
            validacion = validar_con_cpd_existentes(tabla, cpd_existentes())
        except requests.RequestException as error:
            log.warning("Sin validación con PeeringDB: %s", error)
        from cpd import fiabilidad  # importación diferida: carga contornos y CPD de OSM

        try:
            validacion_municipios = fiabilidad.ejecutar(tabla)
        except (OSError, requests.RequestException) as error:
            log.warning("Sin validación por municipio: %s", error)
    carpeta = carpeta or config.MODELS_DIR / CARPETA
    carpeta.mkdir(parents=True, exist_ok=True)
    columnas = [
        "ranking", "codigo_ine", "nombre", "provincia", "ccaa", "calificacion", "puntuacion",
        *[c for c in tabla.columns if c.startswith("nota_")], "punto_fuerte", "punto_debil",
        "excluido", "motivo_exclusion", "variables_sin_dato", "poblacion", "poblacion_50km", "estacion",
        "grados_dia_refrigeracion", "dias_calor_35", "peso_cpd_red_ccaa_pct",
        "dist_salida_autovia_km", "aeropuerto", "dist_aeropuerto_km", "lat", "lon",
    ]  # fmt: skip
    tabla[[c for c in columnas if c in tabla]].to_csv(
        carpeta / "puntuacion_municipios.csv", index=False
    )
    from cpd import estabilidad  # importación diferida: estabilidad no depende de este módulo

    estab = estabilidad.estabilidad(tabla, {**PESOS_DIMENSION, **(pesos or {})})
    estab.merge(tabla[["codigo_ine", "nombre", "provincia"]], on="codigo_ine").round(3).to_csv(
        carpeta / "estabilidad_ranking.csv", index=False
    )
    informe = {
        "cpd": asdict(cpd),
        "filtros": asdict(filtros or Filtros()),
        "dimensiones_usadas": tabla.attrs["dimensiones_usadas"],
        "dimensiones_pendientes": tabla.attrs["dimensiones_pendientes"],
        "municipios": len(tabla),
        "excluidos": int(tabla["excluido"].sum()),
        "validacion_cpd_existentes": validacion,
        "validacion_por_municipio": validacion_municipios,
        "estabilidad_ranking": estabilidad.resumir(estab),
    }
    (carpeta / "resumen.json").write_text(
        json.dumps(informe, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return ResultadoViabilidad(tabla, validacion)
