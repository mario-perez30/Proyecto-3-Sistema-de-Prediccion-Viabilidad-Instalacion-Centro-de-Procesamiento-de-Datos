"""Interfaz de línea de comandos de la plataforma.

Uso::

    python -m cpd descargar            # ETL: REE y AEMET → data/raw → data/processed
    python -m cpd warehouse            # Carga del Data Warehouse (DuckDB)
    python -m cpd entrenar consumo     # Backtesting y entrenamiento de los modelos de demanda
    python -m cpd entrenar punta       # Potencia punta diaria (MW) y comparación con REE
    python -m cpd entrenar precio      # Lo mismo para el precio del mercado diario
    python -m cpd puntuar              # Puntuación de viabilidad de cada municipio
"""

from __future__ import annotations

import argparse
import logging
import sys


def _descargar(args: argparse.Namespace) -> int:
    from cpd.etl import electricidad

    informes = electricidad.ejecutar(
        incluir_ccaa=not args.sin_ccaa, incluir_horaria=not args.sin_horaria
    )
    for informe in informes:
        estado = "OK" if informe.correcto else "REVISAR"
        print(
            f"[{estado}] {informe.tabla}: {informe.filas} filas ({informe.desde} → {informe.hasta}), huecos={informe.huecos}"
        )
    correcto = all(i.correcto for i in informes)
    if not args.sin_municipios:
        from cpd.etl import municipios

        resumen = municipios.ejecutar()
        estado = "OK" if resumen.correcto else "REVISAR"
        print(
            f"[{estado}] municipios: {resumen.municipios} (padrón {resumen.anio_padron}, "
            f"{resumen.poblacion_total:,} hab.), sin coordenadas={resumen.sin_coordenadas}"
        )
        correcto = correcto and resumen.correcto
    if not args.sin_transporte:
        correcto = _descargar_transporte() and correcto
    if not args.sin_temperatura:
        correcto = _descargar_temperatura() and correcto
    if not args.sin_territorio:
        correcto = _descargar_territorio() and correcto
    return 0 if correcto else 1


#: ETL de los indicadores territoriales (``cpd.etl.<módulo>``), en orden de ejecución.
#: ``geometrias`` va primero: el relieve y el suelo industrial usan los contornos.
ETL_TERRITORIO = (
    "geometrias",
    "conectividad",
    "infraestructura",
    "relieve",
    "sismicidad",
    "agua",
    "renovables",
    "socioeconomia",
    "demografia",
    "inundacion",
    "centros_datos",
)


def _descargar_territorio() -> bool:
    """Conectividad, red eléctrica, relieve, sismicidad, agua y datos por comunidad."""
    import importlib
    from dataclasses import asdict, is_dataclass

    from cpd import config

    if not (config.PROCESSED_DIR / "municipios.parquet").exists():
        print("[AVISO] Sin municipios.parquet: se omiten los indicadores territoriales")
        return True
    correcto = True
    for nombre in ETL_TERRITORIO:
        modulo = importlib.import_module(f"cpd.etl.{nombre}")
        try:
            resumen = modulo.ejecutar()
        except Exception as error:  # una fuente caída no debe impedir las demás
            logging.getLogger(__name__).exception("Fallo en %s", nombre)
            print(f"[REVISAR] {nombre}: {error}")
            correcto = False
            continue
        detalle = asdict(resumen) if is_dataclass(resumen) else resumen
        print(f"[OK] {nombre}: {detalle}")
    return correcto


def _descargar_transporte() -> bool:
    """Distancia de cada municipio a la salida de autovía y al aeropuerto más cercanos."""
    from cpd import config
    from cpd.etl import transporte

    if not (config.PROCESSED_DIR / "municipios.parquet").exists():
        print("[AVISO] Sin municipios.parquet: se omite el transporte")
        return True
    try:
        resumen = transporte.ejecutar()
    except transporte.OverpassError as error:
        print(f"[REVISAR] transporte: OpenStreetMap no responde, vuelve a intentarlo ({error})")
        return False
    print(
        f"[OK] transporte_municipios: {resumen.municipios} municipios; "
        f"{resumen.salidas_autovia} salidas de autovía y {resumen.aeropuertos} aeropuertos; "
        f"mediana a la salida {resumen.mediana_salida_km} km y al aeropuerto "
        f"{resumen.mediana_aeropuerto_km} km"
    )
    return True


def _descargar_temperatura() -> bool:
    """Temperatura histórica y previsión a 7 días de AEMET (si hay clave en ``.env``)."""
    from cpd import config
    from cpd.etl import aemet

    if not config.leer_secreto("AEMET_API_KEY"):
        print(
            "[AVISO] Sin AEMET_API_KEY en .env: se omite la temperatura (ver el manual de instalación)"
        )
        return True
    resumen = aemet.ejecutar()
    estado = "OK" if resumen.dias_sin_dato == 0 else "REVISAR"
    print(
        f"[{estado}] temperatura_diaria: {resumen.dias} días ({resumen.desde} → {resumen.hasta}), "
        f"sin dato={resumen.dias_sin_dato}, estaciones de media={resumen.estaciones_media}"
    )
    if (config.PROCESSED_DIR / "municipios.parquet").exists():
        from cpd.etl import clima_municipal

        clima = clima_municipal.ejecutar()
        print(
            f"[OK] clima_municipios: {clima.municipios} municipios con {clima.estaciones_validas} "
            f"estaciones válidas de {clima.estaciones_inventario}; distancia media a la estación "
            f"{clima.distancia_media_km} km (máx. {clima.distancia_max_km} km)"
        )
    prevision = aemet.ejecutar_prevision()
    print(
        f"[OK] prevision_temperatura: {len(prevision)} días "
        f"({prevision['fecha'].min():%Y-%m-%d} → {prevision['fecha'].max():%Y-%m-%d})"
    )
    return resumen.dias_sin_dato == 0


def _warehouse(_: argparse.Namespace) -> int:
    from cpd import warehouse

    resumen = warehouse.construir()
    for tabla, filas in resumen.items():
        print(f"{tabla}: {filas} filas")
    return 0


def _imprimir_metricas(nombre: str, metricas: dict[str, dict]) -> None:
    print(f"\n{nombre}")
    print(f"  {'modelo':<26}{'MAE':>14}{'RMSE':>14}{'MAPE %':>9}{'MASE':>7}")
    for modelo, m in metricas.items():
        mape = f"{m['mape']:.2f}" if "mape" in m else "-"
        print(
            f"  {modelo:<26}{m['mae']:>14,.1f}{m['rmse']:>14,.1f}{mape:>9}{m.get('mase', 0):>7.2f}"
        )


def _entrenar(args: argparse.Namespace) -> int:
    if args.objetivo == "consumo":
        from cpd.models import consumo as modulo
    elif args.objetivo == "punta":
        from cpd.models import punta as modulo
    else:
        from cpd.models import precio as modulo
    informe = modulo.entrenar()
    print(f"Datos: {informe['datos']}")
    _imprimir_metricas("Corto plazo (backtesting diario)", informe["corto_plazo"]["metricas"])
    _imprimir_metricas("Largo plazo (backtesting mensual)", informe["largo_plazo"]["metricas"])
    if "comparacion_ree_1_dia" in informe:
        ree = informe["comparacion_ree_1_dia"]
        _imprimir_metricas(
            f"A 1 día frente a la previsión oficial de REE ({ree['dias']} días)",
            {"modelo_propio": ree["modelo_propio"], "prevision_ree": ree["prevision_ree"]},
        )
    return 0


def _puntuar(args: argparse.Namespace) -> int:
    from cpd import viabilidad

    cpd = viabilidad.ParametrosCPD(args.potencia_mw, args.pue, args.factor_carga)
    filtros = viabilidad.Filtros(
        poblacion_municipio_minima=args.poblacion_minima,
        poblacion_50km_minima=args.poblacion_50km_minima,
        excluir_extrapeninsulares=args.excluir_islas,
        comunidades=tuple(args.comunidad),
        provincias=tuple(args.provincia),
    )
    resultado = viabilidad.ejecutar(cpd, filtros=filtros)
    tabla = resultado.tabla
    usadas = ", ".join(f"{d} {p:.0%}" for d, p in tabla.attrs["dimensiones_usadas"].items())
    pendientes = ", ".join(f"{d} ({r})" for d, r in tabla.attrs["dimensiones_pendientes"].items())
    print(
        f"CPD: {args.potencia_mw} MW TI, PUE {args.pue} → {cpd.consumo_anual_mwh / 1000:,.0f} GWh/año"
    )
    print(f"Dimensiones usadas: {usadas}")
    print(f"Pendientes: {pendientes}")
    print(f"Candidatos: {(~tabla['excluido']).sum()} de {len(tabla)} municipios\n")
    columnas = ["ranking", "nombre", "provincia", "calificacion", "puntuacion"] + [
        c for c in tabla.columns if c.startswith("nota_")
    ]
    print(tabla.head(args.top)[columnas].to_string(index=False))
    if resultado.validacion:
        v = resultado.validacion
        print(
            f"\nValidación con {v['cpd']} CPD existentes (PeeringDB) en "
            f"{v['municipios_con_cpd']} municipios: percentil mediano {v['percentil_mediano']}; "
            f"{v['pct_en_el_25_superior']} % en el 25 % superior"
        )
    return 0


def crear_parser() -> argparse.ArgumentParser:
    """Define los subcomandos disponibles."""
    parser = argparse.ArgumentParser(prog="cpd", description="Plataforma de viabilidad de CPD")
    parser.add_argument(
        "-v", "--verbose", action="store_true", help="muestra el detalle del proceso"
    )
    sub = parser.add_subparsers(dest="comando", required=True)

    p = sub.add_parser("descargar", help="descarga y limpia los datos de electricidad de REE")
    p.add_argument(
        "--sin-ccaa", action="store_true", help="omite la demanda por comunidad autónoma"
    )
    p.add_argument(
        "--sin-horaria",
        action="store_true",
        help="omite la demanda horaria (cada 5 min, desde 2019)",
    )
    p.add_argument(
        "--sin-municipios", action="store_true", help="omite los municipios (INE y Eurostat)"
    )
    p.add_argument(
        "--sin-transporte",
        action="store_true",
        help="omite la accesibilidad por transporte (OpenStreetMap y OurAirports)",
    )
    p.add_argument("--sin-temperatura", action="store_true", help="omite la temperatura de AEMET")
    p.add_argument(
        "--sin-territorio",
        action="store_true",
        help="omite conectividad, red eléctrica, relieve, sismicidad, agua y datos por comunidad",
    )
    p.set_defaults(func=_descargar)

    p = sub.add_parser("warehouse", help="carga las tablas limpias en el Data Warehouse (DuckDB)")
    p.set_defaults(func=_warehouse)

    p = sub.add_parser("puntuar", help="puntuación de viabilidad de cada municipio para un CPD")
    p.add_argument("--potencia-mw", type=float, default=50.0, help="potencia TI del CPD (MW)")
    p.add_argument("--pue", type=float, default=1.3, help="PUE del CPD")
    p.add_argument("--factor-carga", type=float, default=0.75, help="uso medio de la potencia")
    p.add_argument(
        "--poblacion-minima", type=float, default=5000, help="habitantes mínimos del municipio"
    )
    p.add_argument(
        "--poblacion-50km-minima",
        type=float,
        default=100_000,
        help="habitantes mínimos a menos de 50 km (0 = sin este filtro)",
    )
    p.add_argument("--excluir-islas", action="store_true", help="solo sistema peninsular")
    p.add_argument(
        "--comunidad",
        action="append",
        default=[],
        metavar="CODIGO",
        help="busca solo en esta comunidad (MD, CT, AN…); se puede repetir",
    )
    p.add_argument(
        "--provincia",
        action="append",
        default=[],
        metavar="NOMBRE",
        help="busca solo en esta provincia (nombre del INE); se puede repetir",
    )
    p.add_argument("--top", type=int, default=20, help="municipios que se muestran")
    p.set_defaults(func=_puntuar)

    p = sub.add_parser("entrenar", help="valida y entrena los modelos predictivos")
    p.add_argument("objetivo", choices=["consumo", "punta", "precio"], help="qué modelo entrenar")
    p.set_defaults(func=_entrenar)

    p = sub.add_parser("costes", help="CAPEX y OPEX de los CPD de ejemplo en cada municipio")
    p.set_defaults(func=_costes)

    p = sub.add_parser("validar", help="validación con CPD reales: clasificador y SHAP")
    p.set_defaults(func=_validar)
    return parser


def _costes(_: argparse.Namespace) -> int:
    """Calcula los tres CPD de ejemplo (edge, empresa, hyperscale) en todos los municipios."""
    from cpd import costes, territorio

    resumen = costes.ejecutar(territorio.cargar_indicadores())
    print(f"{resumen.municipios} municipios → {resumen.carpeta}")
    for preset, cifras in resumen.presets.items():
        print(f"  {preset}: {cifras}")
    estado = "OK" if resumen.hyperscale_en_rango else "REVISAR"
    print(f"[{estado}] CAPEX hyperscale dentro del rango de referencia")
    return 0 if resumen.hyperscale_en_rango else 1


def _validar(_: argparse.Namespace) -> int:
    """Clasificador de validación cruzada espacial frente a los CPD de PeeringDB."""
    from cpd import territorio, validacion, viabilidad

    tabla = viabilidad.puntuar(
        viabilidad.variables(
            territorio.cargar_indicadores(),
            None,
            viabilidad.demanda_anual_ccaa(),
            viabilidad.ParametrosCPD(),
        )
    )
    from cpd.etl import centros_datos

    # PeeringDB más OpenStreetMap (cpd.etl.centros_datos); si no está, solo PeeringDB.
    resultado = validacion.ejecutar(tabla, centros_datos.cargar())
    print(resultado)
    return 0


def main(argv: list[str] | None = None) -> int:
    """Punto de entrada de ``python -m cpd`` y del comando ``cpd``."""
    args = crear_parser().parse_args(argv)
    logging.basicConfig(
        level=logging.INFO if args.verbose else logging.WARNING,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
