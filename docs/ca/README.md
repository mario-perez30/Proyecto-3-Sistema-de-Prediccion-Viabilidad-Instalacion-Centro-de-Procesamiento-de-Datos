> 🌐 [Castellano](../README.md) · [English](../en/README.md) · **Català**

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../figuras/logo_emplaza_oscuro.svg">
    <img alt="Emplaza" src="../figuras/logo_emplaza_claro.svg" width="300">
  </picture>
  <br><em>Tria amb dades on viuran les teves dades</em>
</p>

# Documentació del projecte · Emplaza

Documentació de lliurament del **Projecte 3: Sistema de Predicció de Viabilitat per a la Instal·lació d'un Centre de Processament de Dades** (Màster de FP en IA i Big Data, Stucom).

Els documents són en Markdown per versionar-los amb el codi. El document únic de lliurament en Word es genera amb:

```bash
python scripts/generar_docx.py
```

i queda a `docs/entrega/Proyecto3_Documentacion.docx`.

> **Nota:** el document Word es genera a partir de la versió en castellà (`docs/*.md`); aquestes traduccions al català (`docs/ca/`) i a l'anglès (`docs/en/`) no intervenen en la generació del Word.

## Índex i correspondència amb els lliurables

| Nº | Document | Lliurable de l'enunciat | RA |
|---|---|---|---|
| 1 | [Especificació del projecte](01_especificacion.md) | Document d'especificació | M4RA1-4 |
| 2 | [Informe d'origen de dades](02_origen_datos.md) | Informe d'origen de dades | M4RA1 |
| 3 | [Sistema de gestió i emmagatzematge de dades](03_almacenamiento.md) | Documentació del sistema de gestió i emmagatzematge | M4RA3 |
| 4 | [Informe d'anàlisi de les dades](04_analisis_datos.md) (4.14: comparació amb l'estructura dels models de Mario) | Informe d'anàlisi de les dades | M4RA2 |
| 5 | [Informe de visualització de dades](05_visualizacion.md) | Informe de visualització | M4RA4 |
| 6 | [Informe de quadre de comandament](06_cuadro_mandos.md) | Informe de quadre de comandament | M4RA2 |
| 7 | [Manual d'instal·lació i desplegament](07_manual_instalacion.md) | Manual d'instal·lació i desplegament | M4RA1, M4RA3 |
| 8 | [Manual d'usuari final](08_manual_usuario.md) | Manual d'usuari final | M4RA2, M4RA4 |
| 9 | [Gestió del projecte i control de versions](09_gestion_proyecto.md) | Codi font en control de versions | M4RA1-4 |
| 10 | [Bitàcola de decisions d'Arnau Higueras](10_bitacora_arnau.md) | Annex: registre de decisions del mòdul territorial, de costos i de validació (D01-D181) | M4RA1-4 |

## Estat

| Document | Estat |
|---|---|
| 1, 2, 3, 7, 9 | Redactats i integrats amb el treball d'Arnau Higueras (territori, costos, validació i mapa). |
| 4 | Resultats reals de consum i preu. Les seccions 4.11 a 4.14 (indicadors territorials i aigua amb escala absoluta, costos amb Monte Carlo i sensibilitat, validació ampliada amb OpenStreetMap i comparació amb els models de Mario) porten xifres comprovades de `models/` i `data/processed`; puntuació, costos i validació es van recalcular el 03-12-2026. |
| 5, 6, 8 | Redactats amb el dashboard, inclosa la pestanya «Mapa». |
| 10 | Annex íntegre de la bitàcola d'Arnau; les seves rutes i mòduls són els del seu repositori original. |
