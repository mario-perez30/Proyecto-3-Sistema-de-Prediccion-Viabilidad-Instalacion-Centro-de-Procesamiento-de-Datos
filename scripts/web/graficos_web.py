"""Gráficos de la web de documentación, calculados con los resultados reales de ``models/``.

Uso (desde la raíz del proyecto, después de ``puntuar``, ``costes`` y ``entrenar consumo``)::

    python scripts/web/graficos_web.py

Escribe los PNG en ``docs/figuras/web/``. Paleta categórica en orden fijo, validada para
daltonismo (azul, naranja, aguamarina, amarillo, magenta, verde, violeta); un solo tono para
las series únicas; rejilla tenue y etiquetas directas solo donde aportan.
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

RAIZ = Path(__file__).resolve().parents[2]
MODELOS = RAIZ / "models"
DESTINO = RAIZ / "docs" / "figuras" / "web"

CATEGORICA = ("#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2")
PRINCIPAL = "#6a4ce2"
NEUTRO = "#b8b8b8"
TEXTO = "#191919"
TEXTO_SECUNDARIO = "#666666"
REJILLA = "#e6e6e6"
SUPERFICIE = "#ffffff"
PPP = 150

#: Pesos de la nota (perfil «CPD grande», Gate 2) y nombres en pantalla, en el orden fijo de
#: colores. Se comprueba que coinciden con ``cpd.viabilidad.PESOS_DIMENSION``.
DIMENSIONES = {
    "talento": ("Talento", 0.25),
    "clima": ("Clima", 0.20),
    "conectividad": ("Conectividad", 0.20),
    "transporte": ("Transporte", 0.15),
    "energia": ("Energía", 0.10),
    "suelo": ("Suelo", 0.05),
    "agua": ("Agua", 0.05),
}

#: Validación de las versiones de la nota con los CPD de PeeringDB (percentil mediano, contado
#: por CPD). Son resultados registrados en el informe de análisis (sección 4.9) y en la
#: bitácora: las versiones antiguas ya no se pueden recalcular con el código actual.
VERSIONES_NOTA = (
    ("Primera versión", 24.0),
    ("Segunda,\nsin transporte", 77.4),
    ("Con transporte\nal 10 %", 80.3),
    ("Transporte al 15 %\ny pesos revisados", 81.3),
    ("Con conectividad\ny agua", 91.0),
)

NOMBRES_MODELO_CONSUMO = {
    "ingenuo_semanal": "Ingenuo semanal",
    "ingenuo_anual": "Ingenuo anual",
    "gb_sin_temperatura": "Sin temperatura",
    "gb_climatologia": "Temperatura normal\ndesde el día 1",
    "gradient_boosting": "Previsión AEMET 7 días\n(elegido)",
    "gb_temperatura_real": "Temperatura real\n(máximo teórico)",
}

NOMBRES_SUPUESTO = {
    "precio_electrico": "Precio eléctrico",
    "coste_mw_base_eur": "Coste por MW",
    "mantenimiento_pct_capex": "Mantenimiento",
    "peajes_cargos_eur_mwh": "Peajes y cargos",
    "otros_pct_capex": "Otros (seguros, impuestos)",
    "fte_por_mw": "Personal",
    "coste_linea_eur_km": "Línea eléctrica (por km)",
    "factor_industrial": "Factor del suelo industrial",
    "sobrecoste_sin_400kv_eur": "Subestación de transformación",
    "coste_posicion_eur": "Posición de conexión",
    "coste_distribucion_eur": "Conexión de distribución",
}

PARTIDAS_CAPEX = {"edificio": "Edificio e instalaciones", "conexion": "Conexión eléctrica",
                  "suelo": "Suelo", "ti": "Equipos TI", "fv": "Fotovoltaica"}  # fmt: skip
PARTIDAS_OPEX = {"energia": "Energía", "mantenimiento": "Mantenimiento", "otros": "Otros",
                 "personal": "Personal", "agua": "Agua", "alquiler": "Alquiler del suelo"}  # fmt: skip


def estilo() -> None:
    plt.rcParams.update({
        "figure.facecolor": SUPERFICIE, "axes.facecolor": SUPERFICIE,
        "axes.edgecolor": REJILLA, "axes.labelcolor": TEXTO_SECUNDARIO,
        "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False,
        "axes.grid": True, "grid.color": REJILLA, "grid.linewidth": 0.8,
        "xtick.color": TEXTO_SECUNDARIO, "ytick.color": TEXTO, "font.size": 10,
        "legend.frameon": False, "axes.axisbelow": True,
    })  # fmt: skip


def guardar(figura: plt.Figure, nombre: str) -> None:
    figura.tight_layout()
    figura.savefig(DESTINO / nombre, dpi=PPP, facecolor=SUPERFICIE)
    plt.close(figura)
    print("gráfico:", nombre)


def leer_json(ruta: Path) -> dict:
    return json.loads(ruta.read_text(encoding="utf-8"))


def candidatos() -> pd.DataFrame:
    tabla = pd.read_csv(MODELOS / "viabilidad" / "puntuacion_municipios.csv")
    return tabla[~tabla["excluido"]].sort_values("puntuacion", ascending=False)


def pesos_dimensiones() -> None:
    nombres = [n for n, _ in DIMENSIONES.values()][::-1]
    pesos = [p * 100 for _, p in DIMENSIONES.values()][::-1]
    figura, eje = plt.subplots(figsize=(7, 3.4))
    barras = eje.barh(nombres, pesos, color=PRINCIPAL, height=0.6)
    eje.bar_label(barras, labels=[f"{p:.0f} %" for p in pesos], padding=4, color=TEXTO)
    eje.set_xlabel("Peso en la nota (%)")
    eje.set_xlim(0, 30)
    eje.grid(axis="y", visible=False)
    guardar(figura, "g01_pesos_dimensiones.png")


def contribucion_top() -> None:
    tabla = candidatos().head(15).iloc[::-1]
    figura, eje = plt.subplots(figsize=(8.5, 5.6))
    izquierda = pd.Series(0.0, index=tabla.index)
    for (clave, (nombre, peso)), color in zip(DIMENSIONES.items(), CATEGORICA, strict=True):
        aporte = tabla[f"nota_{clave}"] * peso
        eje.barh(tabla["nombre"], aporte, left=izquierda, color=color, label=nombre,
                 height=0.7, edgecolor=SUPERFICIE, linewidth=1.5)  # fmt: skip
        izquierda += aporte
    for fila, total in zip(tabla["nombre"], tabla["puntuacion"], strict=True):
        eje.text(
            total + 0.6,
            fila,
            f"{total:.1f}".replace(".", ","),
            va="center",
            color=TEXTO,
            fontsize=9,
        )
    eje.set_xlabel("Puntuación (0-100): aporte de cada dimensión")
    eje.set_xlim(0, 92)
    eje.grid(axis="y", visible=False)
    eje.legend(ncol=4, loc="upper center", bbox_to_anchor=(0.45, -0.1))
    guardar(figura, "g02_contribucion_top15.png")


def distribucion_nota() -> None:
    notas = candidatos()["calificacion"].value_counts().sort_index()
    figura, eje = plt.subplots(figsize=(7.5, 3.6))
    barras = eje.bar([f"{n:.1f}".replace(".", ",") for n in notas.index], notas.values,
                     color=PRINCIPAL, width=0.7)  # fmt: skip
    eje.bar_label(barras, padding=2, color=TEXTO_SECUNDARIO, fontsize=8)
    eje.set_xlabel("Nota de viabilidad (1-10)")
    eje.set_ylabel("Municipios candidatos")
    eje.grid(axis="x", visible=False)
    guardar(figura, "g03_distribucion_nota.png")


def auc_nota_poblacion() -> None:
    conjuntos = leer_json(MODELOS / "viabilidad" / "resumen.json")["validacion_por_municipio"]
    etiquetas = {"grandes_operadores": "Grandes operadores", "todos": "Todos los CPD",
                 "osm_no_vistos": "OpenStreetMap,\nno usados para ajustar"}  # fmt: skip
    figura, eje = plt.subplots(figsize=(7.5, 3.6))
    for desplazamiento, (clave, nombre, color) in zip(
        (-0.12, 0.12),
        (("nota", "Nota de Emplaza", CATEGORICA[0]), ("referencia_poblacion", "Solo la población", CATEGORICA[1])),
        strict=True,
    ):  # fmt: skip
        for posicion, conjunto in enumerate(etiquetas):
            datos = conjuntos["conjuntos"][conjunto][clave]
            bajo, alto = datos["ic95"]
            eje.plot([bajo, alto], [posicion + desplazamiento] * 2, color=color, linewidth=2)
            eje.plot(datos["auc"], posicion + desplazamiento, "o", color=color, markersize=8,
                     markeredgecolor=SUPERFICIE, markeredgewidth=2,
                     label=nombre if posicion == 0 else None)  # fmt: skip
            eje.text(alto + 0.01, posicion + desplazamiento, f"{datos['auc']:.2f}".replace(".", ","),
                     va="center", fontsize=8, color=TEXTO_SECUNDARIO)  # fmt: skip
    eje.axvline(0.5, color=TEXTO_SECUNDARIO, linestyle="--", linewidth=1)
    eje.text(0.505, -0.4, "azar", color=TEXTO_SECUNDARIO, fontsize=8)
    eje.set_yticks(range(len(etiquetas)), list(etiquetas.values()))
    eje.invert_yaxis()
    eje.set_xlim(0.4, 1.05)
    eje.set_xlabel("ROC-AUC con su intervalo del 95 % (1 = separa perfectamente)")
    eje.grid(axis="y", visible=False)
    eje.legend(loc="upper left")
    guardar(figura, "g04_auc_nota_poblacion.png")


def versiones_nota() -> None:
    nombres, valores = zip(*VERSIONES_NOTA, strict=True)
    figura, eje = plt.subplots(figsize=(8, 3.6))
    colores = [NEUTRO] * (len(valores) - 1) + [PRINCIPAL]
    barras = eje.bar(nombres, valores, color=colores, width=0.6)
    eje.bar_label(barras, labels=[f"{v:.1f}".replace(".", ",") for v in valores], padding=2,
                  color=TEXTO)  # fmt: skip
    eje.set_ylabel("Percentil mediano de los CPD reales")
    eje.set_ylim(0, 100)
    eje.grid(axis="x", visible=False)
    eje.tick_params(axis="x", labelsize=8.5)
    guardar(figura, "g05_validacion_versiones.png")


def temperatura_mape() -> None:
    metricas = leer_json(MODELOS / "consumo" / "metricas.json")["corto_plazo"]["metricas"]
    orden = sorted(NOMBRES_MODELO_CONSUMO, key=lambda m: -metricas[m]["mape"])
    figura, eje = plt.subplots(figsize=(7.5, 3.8))
    colores = [PRINCIPAL if m == "gradient_boosting" else NEUTRO for m in orden]
    barras = eje.barh([NOMBRES_MODELO_CONSUMO[m] for m in orden],
                      [metricas[m]["mape"] for m in orden], color=colores, height=0.6)  # fmt: skip
    eje.bar_label(barras, labels=[f"{metricas[m]['mape']:.2f} %".replace(".", ",") for m in orden],
                  padding=4, color=TEXTO)  # fmt: skip
    eje.set_xlabel("Error medio a 30 días (MAPE, %): menos es mejor")
    eje.set_xlim(0, 6.8)
    eje.grid(axis="y", visible=False)
    guardar(figura, "g06_temperatura_mape.png")


def tornado_sensibilidad() -> None:
    hyperscale = leer_json(MODELOS / "costes" / "resumen.json")["presets"]["hyperscale"]
    filas = sorted(hyperscale["sensibilidad_coste_vida_util"], key=lambda f: f["oscilacion_meur"])
    central = filas[0]["central_meur"]
    nombres = [NOMBRES_SUPUESTO.get(f["supuesto"], f["supuesto"]) for f in filas]
    figura, eje = plt.subplots(figsize=(8, 3.8))
    eje.barh(nombres, [f["extremo_bajo_meur"] - central for f in filas], left=central,
             color=CATEGORICA[0], height=0.6, label="Supuesto en su extremo bajo")  # fmt: skip
    eje.barh(nombres, [f["extremo_alto_meur"] - central for f in filas], left=central,
             color=CATEGORICA[1], height=0.6, label="Supuesto en su extremo alto")  # fmt: skip
    for fila, nombre in zip(filas, nombres, strict=True):
        eje.text(fila["extremo_alto_meur"] + 25, nombre, f"±{fila['oscilacion_meur']:,.0f} M€".replace(",", "."),
                 va="center", fontsize=8.5, color=TEXTO_SECUNDARIO)  # fmt: skip
    eje.axvline(central, color=TEXTO, linewidth=1)
    eje.set_xlabel(
        f"Coste total en la vida útil del hyperscale de 100 MW (M€; central {central:,.0f})".replace(
            ",", "."
        )
    )
    eje.grid(axis="y", visible=False)
    eje.legend(loc="lower right", fontsize=8.5)
    guardar(figura, "g07_tornado_sensibilidad.png")


def desglose_costes() -> None:
    hyperscale = leer_json(MODELOS / "costes" / "resumen.json")["presets"]["hyperscale"]
    figura, ejes = plt.subplots(1, 2, figsize=(9, 3.4))
    for eje, clave, nombres, titulo in (
        (ejes[0], "desglose_capex_mediano", PARTIDAS_CAPEX, "CAPEX (mediana de los municipios)"),
        (ejes[1], "desglose_opex_anio1_mediano", PARTIDAS_OPEX, "OPEX del año 1 (mediana)"),
    ):
        partidas = sorted(hyperscale[clave].items(), key=lambda p: p[1])
        valores = [v / 1e6 for _, v in partidas]
        barras = eje.barh([nombres[k] for k, _ in partidas], valores, color=PRINCIPAL, height=0.6)
        eje.bar_label(barras, labels=[f"{v:,.1f}".replace(",", "X").replace(".", ",").replace("X", ".")
                                      for v in valores], padding=3, fontsize=8, color=TEXTO)  # fmt: skip
        eje.set_title(titulo, fontsize=10, color=TEXTO, loc="left")
        eje.set_xlabel("M€")
        eje.set_xlim(0, max(valores) * 1.25)
        eje.grid(axis="y", visible=False)
    guardar(figura, "g08_desglose_costes.png")


def clima_energia() -> None:
    """Factura eléctrica anual del CPD de empresa (10 MW, aire) en cada municipio."""
    costes = pd.read_csv(MODELOS / "costes" / "costes_empresa.csv", usecols=["opex_energia"])
    millones = costes["opex_energia"] / 1e6
    figura, eje = plt.subplots(figsize=(7.5, 3.6))
    eje.hist(millones, bins=40, color=PRINCIPAL, edgecolor=SUPERFICIE, linewidth=0.8)
    eje.set_ylim(0, eje.get_ylim()[1] * 1.15)  # hueco para las etiquetas
    for valor, texto, alineacion in ((millones.min(), "municipio más fresco", "left"),
                                     (millones.max(), "más cálido", "right")):  # fmt: skip
        eje.axvline(valor, color=TEXTO_SECUNDARIO, linestyle="--", linewidth=1)
        eje.text(valor, eje.get_ylim()[1] * 0.95, f" {texto}: {valor:.1f} M€ ".replace(".", ","),
                 ha=alineacion, fontsize=8, color=TEXTO_SECUNDARIO)  # fmt: skip
    eje.set_xlabel("Coste de la energía del primer año (M€), CPD de 10 MW refrigerado por aire")
    eje.set_ylabel("Municipios")
    eje.grid(axis="x", visible=False)
    guardar(figura, "g09_clima_energia.png")


def origen_movil() -> None:
    """Esquema de la validación con origen móvil con los 12 cortes reales del consumo."""
    backtesting = pd.read_csv(MODELOS / "consumo" / "backtesting_diario.csv", parse_dates=["fecha"])
    columna_corte = next(c for c in ("pliegue", "corte", "origen") if c in backtesting.columns)
    cortes = backtesting.groupby(columna_corte)["fecha"].agg(["min", "max"]).sort_values("min")
    inicio_dibujo = cortes["min"].min() - pd.Timedelta(days=120)
    figura, eje = plt.subplots(figsize=(8.5, 4))
    for fila, (_, corte) in enumerate(cortes.iterrows()):
        entrenamiento = (corte["min"] - inicio_dibujo).days
        eje.barh(fila, entrenamiento, left=inicio_dibujo, color=NEUTRO, height=0.6,
                 label="Entrenamiento (desde 2011)" if fila == 0 else None)  # fmt: skip
        eje.barh(fila, (corte["max"] - corte["min"]).days + 1, left=corte["min"], color=PRINCIPAL,
                 height=0.6, label="Días que predice (no los ha visto)" if fila == 0 else None)  # fmt: skip
    eje.set_yticks(range(len(cortes)), [f"Corte {n}" for n in range(1, len(cortes) + 1)])
    eje.invert_yaxis()
    eje.grid(axis="y", visible=False)
    eje.legend(loc="upper right", fontsize=8.5)
    eje.set_xlabel("Fecha (el entrenamiento empieza en 2011; aquí se dibuja recortado)")
    guardar(figura, "g10_origen_movil.png")


def comprobar_pesos() -> None:
    from cpd import viabilidad

    oficiales = {k: round(v, 4) for k, v in viabilidad.PESOS_DIMENSION.items()}
    propios = {k: p for k, (_, p) in DIMENSIONES.items()}
    if oficiales != propios:
        raise SystemExit(f"Los pesos han cambiado: {oficiales}. Actualiza DIMENSIONES.")


def main() -> None:
    comprobar_pesos()
    DESTINO.mkdir(parents=True, exist_ok=True)
    estilo()
    for grafico in (pesos_dimensiones, contribucion_top, distribucion_nota, auc_nota_poblacion,
                    versiones_nota, temperatura_mape, tornado_sensibilidad, desglose_costes,
                    clima_energia, origen_movil):  # fmt: skip
        grafico()


if __name__ == "__main__":
    main()
