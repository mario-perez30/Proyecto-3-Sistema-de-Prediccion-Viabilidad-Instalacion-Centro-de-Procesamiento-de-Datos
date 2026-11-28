# Bitácora de decisiones

Registro de **todas** las decisiones del proyecto: las ideas aceptadas, las rechazadas y las aceptadas con cambios, siempre con su motivo. Se actualiza en cada tarea, en el momento de decidir.

**Estados:** ✅ Aceptada · 🔶 Aceptada con cambios · ❌ Rechazada

| Id | Fecha | Decisión | Estado | Motivo | Cambios / alternativa |
|---|---|---|---|---|---|
| D01 | 2026-11-28 | Rehacer el proyecto desde cero en lugar de partir del código existente en `desarrollo` | ✅ Aceptada | La calidad del trabajo previo no se considera suficiente para el planteamiento nuevo | Se trabaja en la rama `arnau/desarrollo`; `main` y `desarrollo` no se tocan |
| D02 | 2026-11-28 | Nota de viabilidad 1-10 por municipio como media de las notas de cada dimensión | ✅ Aceptada | Es fácil de interpretar para quien decide y se puede desglosar | — |
| D03 | 2026-11-28 | Pesos iguales por defecto entre dimensiones, configurables | ✅ Aceptada | Neutralidad inicial; se revisan tras ver el ranking | Pesos en `config/` |
| D04 | 2026-11-28 | Añadir una dimensión de terreno | 🔶 Con cambios | Un CPD grande necesita suelo llano y urbanizable | Se usan % de superficie con pendiente < 5 % y % de suelo industrial. Se descartan la altitud (redundante con el clima) y la inundabilidad (sin datos agregados por municipio) |
| D05 | 2026-11-28 | Usar el precio del suelo como dimensión de la nota | ❌ Rechazada | No hay datos fiables a nivel municipal | Pasa a ser un supuesto del CAPEX (precio provincial) |
| D06 | 2026-11-28 | Predecir CAPEX y OPEX con un modelo de ML | ❌ Rechazada | No existen datos públicos de costes reales de CPD con los que entrenar | Modelo paramétrico con valores de referencia del sector y ajustes por municipio |
| D07 | 2026-11-28 | Selector de terreno comprado o alquilado | ✅ Aceptada | Cambia la estructura de costes de forma relevante | Compra → CAPEX; alquiler → OPEX anual con subida por IPC |
| D08 | 2026-11-28 | Panel lateral con presets de tamaño y pocos datos de entrada | ✅ Aceptada | Resultado plausible sin un formulario largo | Superficie, racks, servidores, plantilla y WUE se derivan de ratios en `config/` |
| D09 | 2026-11-28 | Añadir previsión del precio eléctrico (series temporales) y validación con ML frente a CPD reales | ✅ Aceptada | Cubre los objetivos 7 y 10 del enunciado | La previsión alimenta el OPEX año a año |
| D10 | 2026-11-28 | Documentación como web (MkDocs) con apartado de modelos y bitácora | ✅ Aceptada | Requisito del usuario | Una página por modelo con la decisión y el entrenamiento |
| D11 | 2026-11-28 | No abrir PR hacia `desarrollo` de momento | ✅ Aceptada | El autor trabaja por su cuenta en esta fase | Se decidirá antes de la entrega |
