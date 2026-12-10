# Manual de uso

Este manual explica **todo lo necesario para usar Emplaza**: instalarla, descargar los datos, entrenar los modelos y usar el dashboard. Hay dos caminos, según lo que se quiera hacer.

<div class="grid cards" markdown>

-   :material-rocket-launch: **Camino rápido · unos 10 minutos**

    ---

    Para **ver y usar el dashboard**. El repositorio ya trae los datos procesados y los modelos: no hacen falta claves ni descargas.

    1. [Instalar](instalacion.md)
    2. `streamlit run app.py`
    3. [Usar el dashboard](dashboard.md)

-   :material-database-refresh: **Camino completo · de 30 a 60 minutos**

    ---

    Para **regenerar todo desde cero**: descargar los datos de las 16 fuentes, construir el almacén, entrenar los modelos y calcular la nota y los costes.

    1. [Instalar](instalacion.md)
    2. [Datos y modelos desde cero](datos.md)
    3. [Usar el dashboard](dashboard.md)

</div>

## Contenido { #contenido }

| Paso | Página | Qué encontrarás |
|---|---|---|
| 1 | [Instalación](instalacion.md) | Requisitos, clonar el repositorio, entorno virtual y comprobación con los tests |
| 2 | [Datos y modelos desde cero](datos.md) | Clave de AEMET, descarga manual de las zonas inundables, el pipeline completo paso a paso y qué genera cada paso |
| 3 | [Usar el dashboard](dashboard.md) | Recorrido por la página con capturas: configurar el CPD, el mapa y la ficha, los costes, el ranking y el simulador |
| 4 | [Línea de comandos y Python](linea-comandos.md) | Todas las órdenes de `python -m cpd`, sus opciones y cómo usar los modelos desde Python o consultar el almacén con SQL |
| 5 | [Mantenimiento y despliegue](mantenimiento.md) | Actualización periódica, integración continua, publicación de esta web y despliegue del dashboard |
| 6 | [Problemas frecuentes](problemas.md) | Mensajes de error habituales y cómo resolverlos |

!!! tip "Convenciones"
    Los comandos se escriben en una terminal (PowerShell en Windows, Terminal en macOS y Linux) **desde la carpeta del proyecto y con el entorno virtual activado**. Cuando un comando cambia entre sistemas, aparecen las dos versiones en pestañas.
