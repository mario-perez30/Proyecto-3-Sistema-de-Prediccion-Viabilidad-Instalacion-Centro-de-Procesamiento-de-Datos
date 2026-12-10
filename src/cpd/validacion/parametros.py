"""Parámetros de la validación con CPD reales (antes ``config/validacion.yaml``).

Todos los valores están aquí, con su motivo, para que ningún módulo tenga números mágicos. Los
tests usan :func:`dataclasses.replace` para reducirlos (menos árboles, menos folds).
"""

from __future__ import annotations

from dataclasses import dataclass

# Columnas del contrato de la tabla por municipio.
CLAVE = "codigo_ine"
GRUPO = "codigo_ccaa"
ETIQUETA = "hay_cpd"
COLUMNA_N_CPD = "n_cpd_existentes"
COLUMNA_PUNTUACION = "puntuacion"
PREFIJO_NOTA = "nota_"

#: Tipos de partición de la validación cruzada.
TIPO_ESPACIAL = "espacial"
TIPO_ALEATORIA = "aleatoria"
TIPOS_PARTICION = (TIPO_ESPACIAL, TIPO_ALEATORIA)

#: Modelos comparados. El primero es la referencia (prevalencia), que no compite por ser el mejor.
MODELO_REFERENCIA = "dummy"
MODELOS_ARBOLES = ("random_forest", "hist_gradient_boosting")
NOMBRES_MODELOS = {
    "dummy": "Baseline (prevalencia)",
    "logistica": "Regresión logística",
    "random_forest": "Random Forest",
    "hist_gradient_boosting": "Gradient Boosting (HGB)",
}

#: Un CPD en un punto que no cae en ningún contorno se asigna al municipio de centroide más
#: cercano solo si está a menos de este radio. Un municipio español mide de media unos 62 km²
#: (radio equivalente ≈ 4,5 km) y los grandes llegan a 15-20 km: 10 km cubre los puntos de la
#: costa o del límite que el contorno simplificado no recoge sin asignar CPD de otro sitio.
RADIO_ASIGNACION_KM = 10.0
RADIO_TIERRA_KM = 6371.0

#: Con menos municipios positivos que esto no hay forma honesta de validar: cada fold de prueba
#: tendría 0-1 positivos y las métricas serían ruido.
MIN_POSITIVOS = 5

#: Variables derivadas de los CPD existentes: fuga directa de la etiqueta.
EXCLUIR_POR_FUGA = frozenset({"n_cpd_existentes", "hay_cpd", "dist_cpd_km"})
PREFIJOS_FUGA = ("dist_cpd", "n_cpd", "hay_cpd")
MOTIVO_FUGA = "Fuga de información: se calcula con los mismos CPD que definen la etiqueta."

#: Variables que se excluyen aunque sean numéricas, con su motivo.
EXCLUIR_OTRAS = {
    "lon": "Coordenada: dejaría al modelo memorizar dónde están las ciudades.",
    "lat": "Coordenada: dejaría al modelo memorizar dónde están las ciudades.",
    "dist_estacion_km": "Artefacto de medida del clima (distancia a la estación), no territorio.",
    # Nombres de las mismas medidas en clima_municipios de Mario (cpd.etl.clima_municipal).
    "distancia_km": "Artefacto de medida del clima (distancia a la estación), no territorio.",
    "altitud_estacion": "Altitud de la estación de AEMET, no del municipio.",
    "estres_hidrico_cat": "Código categórico de la misma medida que estres_hidrico_score.",
    "peso_cpd_red_ccaa_pct": "Depende del CPD hipotético que se evalúa, no del territorio.",
    "demanda_ccaa_mwh": "Constante por comunidad: identifica la comunidad, no el municipio.",
    "ranking": "Resultado de la puntuación de viabilidad, no una variable de entrada.",
    "puntuacion": "Resultado de la puntuación de viabilidad, no una variable de entrada.",
    # La nota 1-10 (decisión I14) y la estabilidad del ranking también salen de la puntuación:
    # usarlas como entrada filtraría la nota al clasificador y falsearía el contraste.
    "calificacion": "Resultado de la puntuación de viabilidad, no una variable de entrada.",
    "puesto_p05": "Resultado de la puntuación de viabilidad, no una variable de entrada.",
    "puesto_p95": "Resultado de la puntuación de viabilidad, no una variable de entrada.",
    "prob_top10": "Resultado de la puntuación de viabilidad, no una variable de entrada.",
    # Contexto del municipio (decisión I19): se probaron y empeoran la validación espacial
    # (PR-AUC del Random Forest de 0,274 a 0,255; el paro absoluto repite el tamaño urbano).
    **dict.fromkeys(
        (
            "humedad_media_pct",
            "viento_medio_ms",
            "racha_max_ms",
            "edad_media",
            "pct_menor_18",
            "pct_65_mas",
            "renta_neta_persona_eur",
            "paro_registrado",
            "paro_registrado_pct",
            "pct_inundable_t100",
        ),
        "Contexto de la ficha (I19): probada como variable, empeora la validación espacial.",
    ),
}
#: Todo lo que empiece por esto es salida de la puntuación (``nota_clima``…).
PREFIJOS_SALIDA_PUNTUACION = (PREFIJO_NOTA,)
SUFIJOS_MARCA_IMPUTACION = ("_imputado",)

#: Análisis de sensibilidad: repite la validación espacial sin las variables que codifican
#: directamente «ser gran ciudad». Se reporta junto al resultado principal, no lo sustituye.
SENSIBILIDAD = {
    "sin_gran_ciudad": {
        "descripcion": "Sin poblacion_50km ni dist_ixp_km (los IXP están en Madrid y Barcelona).",
        "excluir": ("poblacion_50km", "dist_ixp_km"),
    }
}


@dataclass(frozen=True)
class Parametros:
    """Parámetros ajustables de la validación (valores por defecto = los del informe)."""

    #: Semilla única: particiones, modelos y muestreo de SHAP.
    semilla: int = 42
    n_splits: int = 5
    #: Repeticiones con particiones distintas (semilla + repetición).
    n_repeticiones: int = 5
    #: recall@top-k: CPD que caen entre los k municipios con más probabilidad.
    top_k: int = 100
    #: Sin búsqueda de hiperparámetros: con ~30 positivos no hay datos para ajustarlos sin
    #: sobreajustar la validación.
    n_arboles: int = 300
    iteraciones_hgb: int = 200
    n_jobs: int = -1
    #: Muestra aleatoria (con semilla) si hay más filas que esto; con 8.132 se usan todas.
    shap_max_filas: int = 10_000
    shap_max_variables_figura: int = 15
    #: |base + suma(SHAP) - salida del modelo|.
    tolerancia_aditividad: float = 1e-3
    radio_asignacion_km: float = RADIO_ASIGNACION_KM
