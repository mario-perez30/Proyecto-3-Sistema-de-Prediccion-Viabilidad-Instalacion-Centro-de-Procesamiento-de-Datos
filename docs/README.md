> 🌐 **Castellano** · [English](en/README.md) · [Català](ca/README.md)

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="figuras/logo_emplaza_oscuro.svg">
    <img alt="Emplaza" src="figuras/logo_emplaza_claro.svg" width="300">
  </picture>
  <br><em>Elige con datos dónde vivirán tus datos</em>
</p>

# Documentación del proyecto · Emplaza

Documentación de entrega del **Proyecto 3: Sistema de Predicción de Viabilidad para la Instalación de un Centro de Procesamiento de Datos** (Máster de FP en IA y Big Data, Stucom).

La entrega es la **web de documentación** que se genera desde esta carpeta con MkDocs (`mkdocs serve` en local; se publica en GitHub Pages). Además de estos informes incluye el planteamiento, los objetivos, los experimentos, las conclusiones, el manual de uso y la página del vídeo. Los informes 07 y 08 de abajo los sustituye en la web el manual de uso (`manual/`).

El documento Word antiguo se generaba con:

```bash
python scripts/generar_docx.py
```

y queda en `docs/entrega/Proyecto3_Documentacion.docx`.

## Índice y correspondencia con los entregables

| Nº | Documento | Entregable del enunciado | RA |
|---|---|---|---|
| 1 | [Especificación del proyecto](01_especificacion.md) | Documento de especificación | M4RA1-4 |
| 2 | [Informe de origen de datos](02_origen_datos.md) | Informe de origen de datos | M4RA1 |
| 3 | [Sistema de gestión y almacenamiento de datos](03_almacenamiento.md) | Documentación del sistema de gestión y almacenamiento | M4RA3 |
| 4 | [Informe de análisis de los datos](04_analisis_datos.md) (4.14: comparación con la estructura de los modelos de Mario) | Informe de análisis de los datos | M4RA2 |
| 5 | [Informe de visualización de datos](05_visualizacion.md) | Informe de visualización | M4RA4 |
| 6 | [Informe de cuadro de mandos](06_cuadro_mandos.md) | Informe de cuadro de mandos | M4RA2 |
| 7 | [Manual de instalación y despliegue](07_manual_instalacion.md) | Manual de instalación y despliegue | M4RA1, M4RA3 |
| 8 | [Manual de usuario final](08_manual_usuario.md) | Manual de usuario final | M4RA2, M4RA4 |
| 9 | [Gestión del proyecto y control de versiones](09_gestion_proyecto.md) | Código fuente en control de versiones | M4RA1-4 |
| 10 | [Bitácora de decisiones de Arnau Higueras](10_bitacora_arnau.md) | Anexo: registro de decisiones del módulo territorial, de costes y de validación (D01-D181) | M4RA1-4 |

## Estado

| Documento | Estado |
|---|---|
| 1, 2, 3, 7, 9 | Redactados e integrados con el trabajo de Arnau Higueras (territorio, costes, validación y mapa). |
| 4 | Resultados reales de consumo y precio. Las secciones 4.11 a 4.14 (indicadores territoriales y agua con escala absoluta, costes con Monte Carlo y sensibilidad, validación ampliada con OpenStreetMap y comparación con los modelos de Mario) llevan cifras comprobadas de `models/` y `data/processed`; puntuación, costes y validación se recalcularon el 03-12-2026. |
| 5, 6, 8 | Redactados con el dashboard, incluida la pestaña «Mapa». |
| 10 | Anexo íntegro de la bitácora de Arnau; sus rutas y módulos son los de su repositorio original. |
