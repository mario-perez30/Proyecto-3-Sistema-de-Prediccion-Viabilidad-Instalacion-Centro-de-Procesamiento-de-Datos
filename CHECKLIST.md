# Checklist del proyecto

Estado de todas las fases y tareas del workflow. Defensa: **12/12/2026**. Rama de trabajo: `arnau/desarrollo`.

Actualizado: 2026-11-29 · Leyenda: `[x]` hecho · `[ ]` pendiente · 🔄 en curso

## F0 · Preparación (28–29 nov)
- [x] T1 · Rama `arnau/desarrollo`, entorno uv (Python 3.12), estructura, ruff/pytest, esqueleto de la web MkDocs y bitácora
- [x] T2 · API key de AEMET configurada en `.env` (comprobada contra la API)
- [x] T3 · Enums, carga de configuración y pesos, cliente HTTP con reintentos y descarga idempotente

## F1 · Datos (29 nov – 2 dic)
- [x] T4 · Límites de los 8.131 municipios con código INE y GeoJSON simplificado del mapa (8,4 MB)
- [x] T5 · INE: población 2015 y 2025, salario por CCAA, estudios superiores por CCAA, precio del agua (nacional)
- [x] T6 · REE: precio eléctrico diario 2014–2026, demanda diaria y % renovable por CCAA
- [x] T7 · Agua (WRI Aqueduct, estrés hídrico actual y 2050) y clima AEMET 2023–2025 (847 estaciones)
- [x] T8 · PeeringDB (72 CPD, 18 puntos neutros), sismicidad NCSE-02 y cobertura de fibra por municipio
- [x] T9 · OpenStreetMap (subestaciones, autopistas, aeropuertos, puertos, suelo industrial), modelo del terreno Copernicus y precio del suelo
- [x] T10 · Indicadores geoespaciales por municipio (distancias, pendiente, terreno llano, suelo industrial, estrés hídrico, sismicidad)
- [x] T11 · Capa silver: una fila por municipio con todos los indicadores e informe de calidad
- [x] T12 · Data Warehouse DuckDB en estrella y página «Almacenamiento»
- [x] 🚦 Gate 1 · Cobertura de datos aprobada (D123); suelo industrial al 30 % de Terreno (D124) y sismicidad por tramos (D125)

## F2 · Nota y análisis (2–4 dic)
- [x] T13 · Análisis exploratorio y correlaciones (notebook y página «Análisis»)
- [x] T14 · M1 Nota territorial 1–10 por municipio y dimensión (página del modelo)
- [x] T15 · M4 Validación con CPD reales (clasificador, validación espacial, SHAP)
- [x] 🚦 Gate 2 · Ranking revisado; pesos «CPD grande» (D152)

## F3 · Costes y previsión (4–6 dic)
- [x] T16 · M3 Previsión del precio eléctrico a 10 años con backtesting
- [x] T17 · M2 CAPEX/OPEX paramétrico con TDD (compra o alquiler, rangos, ROI, CO₂)
- [x] T18 · Cálculo de costes vectorizado para todos los municipios (< 1 s)
- [x] 🚦 Gate 3 · Costes revisados; conexión por potencia (D174) y escenario de crisis (D175)

## F4 · Dashboard (5–8 dic)
- [x] T19 · Mapa de polígonos municipales clicable (nota, CAPEX u OPEX)
- [x] T20 · Panel lateral (presets de tamaño, parámetros del CPD, terreno compra/alquiler)
- [x] T21 · Ficha del municipio (nota, desglose, avisos, CAPEX/OPEX, gráfico a 10 años)
- [ ] T22 · Rendimiento y despliegue en Render (opcional)
- [ ] 🚦 Gate 4 · Prueba del dashboard por el usuario

## F5 · Documentación (8–10 dic)
- [ ] T23 · Origen de los datos y almacenamiento (web)
- [ ] T24 · Análisis, visualización y cuadro de mandos (web)
- [ ] T25 · Documento de especificación (requisitos funcionales y no funcionales)
- [ ] T26 · Manual de instalación y despliegue, manual de usuario y README
- [ ] 🚦 Gate 5 · Revisión de la documentación

## F6 · Cierre (10–11 dic)
- [ ] T27 · Guion del vídeo con 2–3 casos de prueba
- [ ] T28 · Grabación del vídeo
- [ ] T29 · Revisión final del repositorio y decisión de merge

## Transversal
- [x] Bitácora de decisiones al día (D01–D151 a 29 nov)
- [x] Páginas de modelos: M1, M2, M3 y M4 hechas
