# 6 · Problemas frecuentes

## Instalación y arranque { #instalacion }

| Síntoma | Causa probable | Solución |
|---|---|---|
| `python` no se reconoce como comando | Python no está en el PATH | Reinstalar Python marcando «Add python.exe to PATH», o usar `py` en Windows |
| Error de «ejecución de scripts deshabilitada» al activar el entorno | Política de PowerShell | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` una vez |
| `ModuleNotFoundError: No module named 'cpd'` | Entorno no activado o paquete sin instalar | Activar `.venv` y ejecutar `pip install -e .` |
| El dashboard se queda en blanco o «cargando» la primera vez | Está calculando la nota de los 8.132 municipios | Esperar unos segundos; las siguientes cargas van al momento |
| El mapa no aparece | El navegador no tiene WebGL activado | Usar Chrome, Edge o Firefox actualizados con la aceleración por hardware activada |
| Aviso de que falta `mapa_municipios.geojson` | No están los datos procesados | Comprobar que la carpeta `data/processed/` se clonó entera o ejecutar `python -m cpd descargar` |
| «Costes no disponibles: falta la previsión de precio» | Falta `models/precio/prevision_mensual.csv` | Ejecutar `python -m cpd entrenar precio` |

## Descarga de datos { #descarga }

| Síntoma | Causa probable | Solución |
|---|---|---|
| `REEError: No se pudo descargar …` | La API de REE no responde o está saturada | Repetir más tarde; lo ya descargado queda en caché |
| `[REVISAR] transporte: OpenStreetMap no responde` (o `infraestructura`, `agua`) | Los servidores públicos de Overpass o de WRI están saturados | Repetir `python -m cpd descargar` más tarde; lo ya descargado queda en caché |
| `[AVISO] Sin AEMET_API_KEY en .env` | No hay clave de AEMET | Seguir [la clave de AEMET](datos.md#aemet) o usar `--sin-temperatura` |
| `AEMETError: … 401 … API key invalido` | Clave mal copiada (espacios, comillas o incompleta) | Volver a pegarla en `.env`, en una sola línea y sin comillas |
| `AEMET intento … HTTP 429` | Límite de peticiones por minuto de AEMET | Nada: el cliente espera y reintenta solo |
| Aviso de que faltan las láminas del SNCZI | No se han descargado a mano las zonas inundables | Opcional: seguir [la descarga manual](datos.md#inundacion) |
| `[AVISO] Sin municipios.parquet: se omiten los indicadores territoriales` | Se descargó con `--sin-municipios` | Ejecutar `python -m cpd descargar` completo |

## Modelos y almacén { #modelos }

| Síntoma | Causa probable | Solución |
|---|---|---|
| `FileNotFoundError: … demanda_diaria.parquet` al entrenar | No se han descargado los datos | Ejecutar `python -m cpd descargar` |
| `FileNotFoundError: … prevision_mensual.csv` al calcular los costes | Falta la previsión de precio | Ejecutar `python -m cpd entrenar precio` antes de `costes` |
| `duckdb.IOException: Could not set lock` | El dashboard u otro proceso tiene abierto el almacén | Cerrar el otro proceso y repetir |
| Aviso de que el almacén es anterior a algún Parquet | Se regeneró una tabla sin recargar el almacén | Ejecutar `python -m cpd warehouse`; mientras tanto se leen los Parquet |
| `costes` termina con error de rango del hyperscale | Algún supuesto se ha cambiado y el CAPEX sale de 600-1.200 M€ | Revisar el cambio en `src/cpd/costes/supuestos.py` |

¿Algo que no está aquí? Abre una incidencia en el [repositorio](https://github.com/mario-perez30/Proyecto-3-Sistema-de-Prediccion-Viabilidad-Instalacion-Centro-de-Procesamiento-de-Datos/issues) con el mensaje completo y el comando que lo produjo.
