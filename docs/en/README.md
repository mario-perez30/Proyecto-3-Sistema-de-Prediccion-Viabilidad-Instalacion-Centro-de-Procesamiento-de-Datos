> 🌐 [Castellano](../README.md) · **English** · [Català](../ca/README.md)

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../figuras/logo_emplaza_oscuro.svg">
    <img alt="Emplaza" src="../figuras/logo_emplaza_claro.svg" width="300">
  </picture>
  <br><em>Let data decide where your data will live</em>
</p>

# Project documentation · Emplaza

Delivery documentation for **Project 3: Viability Prediction System for Installing a Data Centre** (Vocational Master's in AI and Big Data, Stucom).

The documents are written in Markdown so they can be versioned alongside the code. The single Word delivery document is generated from the Spanish (Castellano) version with:

```bash
python scripts/generar_docx.py
```

and ends up in `docs/entrega/Proyecto3_Documentacion.docx`. The Word document is only generated from the Castellano version; the English and Catalan versions are not included in it.

## Index and mapping to the deliverables

| No. | Document | Deliverable in the brief | LO |
|---|---|---|---|
| 1 | [Project specification](01_especificacion.md) | Specification document | M4RA1-4 |
| 2 | [Data source report](02_origen_datos.md) | Data source report | M4RA1 |
| 3 | [Data management and storage system](03_almacenamiento.md) | Documentation of the management and storage system | M4RA3 |
| 4 | [Data analysis report](04_analisis_datos.md) (4.14: comparison with the structure of Mario's models) | Data analysis report | M4RA2 |
| 5 | [Data visualisation report](05_visualizacion.md) | Visualisation report | M4RA4 |
| 6 | [Dashboard report](06_cuadro_mandos.md) | Dashboard report | M4RA2 |
| 7 | [Installation and deployment manual](07_manual_instalacion.md) | Installation and deployment manual | M4RA1, M4RA3 |
| 8 | [End-user manual](08_manual_usuario.md) | End-user manual | M4RA2, M4RA4 |
| 9 | [Project management and version control](09_gestion_proyecto.md) | Source code under version control | M4RA1-4 |
| 10 | [Arnau Higueras's decision log](10_bitacora_arnau.md) | Annex: record of decisions for the territorial, cost and validation module (D01-D181) | M4RA1-4 |

## Status

| Document | Status |
|---|---|
| 1, 2, 3, 7, 9 | Written and integrated with Arnau Higueras's work (territory, costs, validation and map). |
| 4 | Real consumption and price results. Sections 4.11 to 4.14 (territorial and water indicators on an absolute scale, costs with Monte Carlo and sensitivity, extended validation with OpenStreetMap, and comparison with Mario's models) carry figures checked against `models/` and `data/processed`; score, costs and validation were recalculated on 03-12-2026. |
| 5, 6, 8 | Written with the dashboard, including the "Map" tab. |
| 10 | Full annex of Arnau's decision log; its paths and modules are those of his original repository. |
