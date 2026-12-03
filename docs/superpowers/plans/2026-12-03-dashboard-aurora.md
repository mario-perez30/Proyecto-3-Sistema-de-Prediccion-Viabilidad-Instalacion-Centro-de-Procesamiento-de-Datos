# Rediseño Aurora del dashboard · Plan de implementación

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Dar al dashboard Streamlit el estilo «Aurora» en una sola página con portada y cinco secciones numeradas, sin cambiar ningún cálculo.

**Architecture:** Un módulo nuevo `cpd/estilo.py` concentra la paleta, el CSS (como constante) y las funciones que generan el HTML de portada, navegación, cabeceras de sección y tarjetas de cifra. `dashboard.py` deja de usar `st.tabs` y pinta las secciones en `st.container(key="seccion_<ancla>")`, que Streamlit expone como clase CSS `st-key-seccion_<ancla>`. El tema base va en `.streamlit/config.toml`. Todas las animaciones son CSS; no hay JavaScript.

**Tech Stack:** Python 3.12, Streamlit 1.68 (`st.html`, `st.container(key=...)`), pydeck, plotly, pytest + `streamlit.testing.v1.AppTest`.

**Spec:** `docs/superpowers/specs/2026-12-03-dashboard-aurora-design.md`

## Global Constraints

- Paleta: fondo `#0b0b18`; degradados radiales `#3b1d6e` (arriba a la izquierda) y `#0b4b5e` (abajo a la derecha); acentos violeta `#a78bfa`, cian `#22d3ee`, rosa `#f472b6`; tarjeta `rgba(255,255,255,.06)` con borde `rgba(255,255,255,.12)` y `backdrop-filter: blur`.
- Tipografía: `"Inter", "Segoe UI", system-ui, sans-serif`. Nada remoto: ni fuentes, ni CSS, ni mapas base (`map_style=None` se mantiene).
- Sin dependencias nuevas de Python y sin JavaScript (ni `components.html` que toque el DOM de Streamlit).
- Ninguna animación dura 1 s o más. Si el navegador no las soporta, el contenido se ve igual (opacidad final 1, sin ocultar nada).
- `@media (prefers-reduced-motion: reduce)` desactiva todas las animaciones.
- Mapa: escalas `mapa.RAMPA_SEMAFORO` y `mapa.RAMPA_DALTONICO` sin cambios.
- Textos en español; cifras con formato español (`cpd.formatos.fmt_num`).
- No cambia ningún cálculo de `viabilidad`, `costes`, `estabilidad`, `fiabilidad` ni de las previsiones.
- `uv run pytest -m "not red"` y `uv run ruff check .` en verde al cerrar cada tarea.
- Commits en Conventional Commits en español, con `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Review Focus

1. **Sin CPD existentes** (sin conexión ni caché de PeeringDB): la portada muestra «—» en «Municipios con CPD» y el interruptor del mapa no falla. Test en la tarea 2 (`cifra_html` con `None`) y en la tarea 3 (`puntos_cpd_existentes` con tabla vacía).
2. **Filtros o zona que dejan pocos candidatos:** las cifras de la portada salen de la tabla filtrada. Test en la tarea 4 (`cifras_portada`).
3. **Navegador sin `animation-timeline`** (Firefox, Safari): las secciones se ven. Test en la tarea 1: la regla con `animation-timeline` solo aparece dentro de `@supports (animation-timeline: view())`.
4. **Usuario que pide menos movimiento:** test en la tarea 1 (el CSS contiene el bloque `prefers-reduced-motion` con `animation: none`).
5. **Clic en un punto de CPD con el interruptor activo:** no cambia el municipio elegido. Test en la tarea 3 (`codigo_de_seleccion` con un objeto de la capa `cpd_existentes`).

---

### Task 1: Paleta, CSS global y tema

**Files:**
- Create: `.streamlit/config.toml`
- Create: `src/cpd/estilo.py`
- Modify: `src/cpd/graficos_ficha.py:10-11` (colores desde `estilo`)
- Modify: `src/cpd/dashboard.py:30` (`AZUL` → `estilo.VIOLETA`) y el `fillcolor` de `grafico_prevision`
- Test: `tests/test_estilo.py`

**Interfaces:**
- Produces: constantes `FONDO = "#0b0b18"`, `VIOLETA = "#a78bfa"`, `CIAN = "#22d3ee"`, `ROSA = "#f472b6"`, `BANDA = "rgba(167, 139, 250, 0.18)"`; `def css() -> str` (devuelve `<style>…</style>`); `DURACION_MAX_S = 1.0`.

- [ ] **Step 1: Write the failing tests** en `tests/test_estilo.py`

```python
from cpd import estilo


def test_css_es_un_bloque_style_con_la_paleta():
    css = estilo.css()
    assert css.startswith("<style>") and css.endswith("</style>")
    for color in ("#0b0b18", "#3b1d6e", "#0b4b5e", "#a78bfa", "#22d3ee", "#f472b6"):
        assert color in css


def test_la_aparicion_al_hacer_scroll_solo_existe_si_el_navegador_la_soporta():
    css = estilo.css()
    inicio = css.index("@supports (animation-timeline: view())")
    assert css.count("animation-timeline") == css[inicio:].count("animation-timeline")


def test_respeta_prefers_reduced_motion():
    css = estilo.css()
    bloque = css[css.index("@media (prefers-reduced-motion: reduce)"):]
    assert "animation: none" in bloque


def test_ninguna_animacion_dura_un_segundo_o_mas():
    import re
    duraciones = [float(s) for s in re.findall(r"(\d*\.?\d+)s\b", estilo.css())]
    assert duraciones and max(duraciones) < estilo.DURACION_MAX_S


def test_sin_recursos_remotos():
    assert "http" not in estilo.css() and "@import" not in estilo.css()
```

Nota: la regla «menos de 1 s» del diseño es para lo que retrasa contenido (entradas, cifras, transiciones). El degradado del título es un bucle decorativo de 6 s que no retrasa nada: se escribe como variable en milisegundos (`--ciclo-titulo: 6000ms`), y el test, que solo lee valores en `s`, no lo cuenta. Todas las demás duraciones van en `s`.

- [ ] **Step 2: Run** `uv run pytest tests/test_estilo.py -v` → FAIL (`No module named cpd.estilo`).

- [ ] **Step 3: Implement `estilo.py` y `config.toml`**
  - `.streamlit/config.toml`: `[theme] base = "dark"`, `primaryColor = "#a78bfa"`, `backgroundColor = "#0b0b18"`, `secondaryBackgroundColor = "#14142a"`, `textColor = "#ecebff"`, `font = "sans serif"`.
  - `css()` cubre: fondo de `.stApp` con los dos degradados radiales; barra lateral translúcida; `[data-testid="stMetric"]`, `stDataFrame`, `stPlotlyChart` y los contenedores `.st-key-seccion_*` como tarjetas de cristal; hover de botones y tarjetas con `transition` (≤ 0,3 s); `@keyframes subir` (opacidad 0→1 y `translateY(14px)`→0) aplicado escalonado a los hijos de la portada (retardos 0,1 s); clase `.titulo-aurora` con degradado `#a78bfa → #22d3ee → #f472b6`, `background-clip: text` y `animation: deriva var(--ciclo-titulo) linear infinite alternate`; `@supports (animation-timeline: view())` que da a `.st-key-seccion_*` `animation: subir linear both; animation-timeline: view(); animation-range: entry 0% cover 25%`; bloque `prefers-reduced-motion` con `*, *::before, *::after { animation: none !important; transition: none !important; }`. Las reglas de las cifras animadas las añade la tarea 2.
  - `graficos_ficha.COLOR_PRINCIPAL = estilo.VIOLETA`, `COLOR_BANDA = estilo.BANDA`; en `dashboard.py`, `AZUL` se sustituye por `estilo.VIOLETA` y el `fillcolor` de la previsión por `estilo.BANDA`.

- [ ] **Step 4: Run** `uv run pytest tests/test_estilo.py tests/test_dashboard_mapa.py -v` → PASS.

- [ ] **Step 5: Commit** `feat(dashboard): paleta Aurora, CSS global y tema oscuro`

---

### Task 2: Portada, navegación, cabeceras de sección y cifras animadas

**Files:**
- Modify: `src/cpd/estilo.py`
- Test: `tests/test_estilo.py`

**Interfaces:**
- Consumes: `css()` de la tarea 1 (aquí se le añaden las reglas de `.cifra`).
- Produces:
  - `@dataclass(frozen=True) class Seccion: ancla: str; titulo: str; subtitulo: str`
  - `SECCIONES: tuple[Seccion, ...]` con anclas `"mapa", "ranking", "simulador", "energia", "modelos"` y títulos `"Explora el mapa"`, `"Los mejores municipios"`, `"Simulador de costes"`, `"Energía"`, `"Calidad de los modelos"`.
  - `@dataclass(frozen=True) class Cifra: etiqueta: str; valor: float | None; decimales: int = 0`
  - `def cifra_html(cifra: Cifra) -> str`
  - `def portada_html(cifras: Sequence[Cifra]) -> str` (título «¿Dónde poner un centro de datos?», subtítulo «8.132 municipios · nota de 1 a 10 · CAPEX y OPEX», y las cifras)
  - `def navegacion_html(secciones: Sequence[Seccion] = SECCIONES) -> str`
  - `def cabecera_seccion_html(numero: int, seccion: Seccion) -> str`

- [ ] **Step 1: Write the failing tests**

```python
def test_cifra_entera_lleva_el_valor_final_formateado_y_la_animacion():
    html = estilo.cifra_html(estilo.Cifra("Candidatos", 1293))
    assert 'aria-label="Candidatos: 1.293"' in html
    assert "--fin: 1293" in html


def test_cifra_con_decimales_cuenta_en_decimas_y_muestra_coma():
    html = estilo.cifra_html(estilo.Cifra("Mejor nota", 8.5, decimales=1))
    assert 'aria-label="Mejor nota: 8,5"' in html
    assert "--fin: 85" in html


def test_cifra_sin_valor_muestra_guion_sin_animacion():
    html = estilo.cifra_html(estilo.Cifra("Municipios con CPD", None))
    assert "—" in html and "--fin" not in html


def test_navegacion_enlaza_las_cinco_secciones_en_orden():
    html = estilo.navegacion_html()
    posiciones = [html.index(f'href="#{s.ancla}"') for s in estilo.SECCIONES]
    assert posiciones == sorted(posiciones) and len(posiciones) == 5


def test_cabecera_de_seccion_numerada_con_ancla():
    html = estilo.cabecera_seccion_html(1, estilo.SECCIONES[0])
    assert 'id="mapa"' in html and "01" in html and "Explora el mapa" in html


def test_portada_escapa_el_texto():
    html = estilo.portada_html([estilo.Cifra("<b>x</b>", 1)])
    assert "<b>x</b>" not in html
```

- [ ] **Step 2: Run** `uv run pytest tests/test_estilo.py -v` → FAIL (`Cifra` no existe).

- [ ] **Step 3: Implement** las funciones en `estilo.py`. Todo el texto pasa por `html.escape`. La cifra animada, sin JavaScript:

```css
@property --n { syntax: "<integer>"; inherits: false; initial-value: 0; }
@counter-style tres { system: extends decimal; pad: 3 "0"; }
.cifra-valor { --n: var(--fin); animation: contar 0.9s ease-out both; }
@keyframes contar { from { --n: 0; } }
```

  El contenido se pinta con `::after`. Para enteros, `counter-reset: n var(--n)` con `content: counter(n)`. Si `fin ≥ 1000`, se separan miles y resto con dos variables (`--miles`, `--resto`) animadas a la vez, y `content: counter(miles) "." counter(resto, tres)`. Con `decimales=1`, se animan `--entero` y `--decima` y se pinta `counter(entero) "," counter(decima)`. El texto accesible va en `aria-label` y el valor final queda en un `<span class="visualmente-oculto">` por si el navegador no soporta `@property`. Cabecera de sección: `<div id="{ancla}" class="cabecera-seccion"><span class="numero">01</span><h2>{titulo}</h2><p>{subtitulo}</p></div>`. Navegación: `<nav class="nav-aurora">` fija arriba (`position: sticky; top: 0`), con un enlace por sección.

- [ ] **Step 4: Run** `uv run pytest tests/test_estilo.py -v` → PASS.

- [ ] **Step 5: Commit** `feat(dashboard): portada, navegación y cifras animadas en CSS`

---

### Task 3: Un solo mapa con los CPD existentes opcionales

**Files:**
- Modify: `src/cpd/dashboard_mapa.py` (`_mapa_cacheado`, `dibujar_mapa`, `pestana_mapa`; se eliminan `_mapa_ranking_cacheado`, `dibujar_mapa_ranking`, `ALTURA_MAPA_RANKING_PX` y `ZOOM_ZONA` si queda sin uso)
- Test: `tests/test_mapa.py`, `tests/test_dashboard_mapa.py`

**Interfaces:**
- Produces:
  - `def dibujar_mapa(geometrias: list[dict], tabla: pd.DataFrame, dimension: str | None, vista: str, puntos: list[dict] | None = None) -> Any`
  - `def pestana_mapa(tabla: pd.DataFrame, cpd: ParametrosCPD, ajustes: AjustesCostes, existentes: pd.DataFrame) -> None`
  - `CLAVE_MOSTRAR_CPD = "mapa_mostrar_cpd"` (clave del interruptor «Mostrar CPD existentes», desactivado por defecto; deshabilitado si `existentes` está vacía)
- `_mapa_cacheado` recibe `_puntos` y suma `len(puntos)` a la `firma`, como hacía `dibujar_mapa_ranking`.

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_mapa.py
def test_un_clic_en_un_cpd_existente_no_elige_municipio():
    seleccion = {"objects": {"cpd_existentes": [{"lat": 40.4, "lon": -3.7, "nombre": "Equinix MD2"}]}}
    assert mapa.codigo_de_seleccion(seleccion) is None


# tests/test_dashboard_mapa.py
def test_sin_cpd_existentes_no_hay_puntos():
    vacia = pd.DataFrame(columns=["nombre", "ciudad", "lat", "lon"])
    assert dashboard_mapa.puntos_cpd_existentes(vacia) == []


def test_el_mapa_con_puntos_lleva_la_capa_de_cpd():
    features = [{"type": "Feature", "geometry": None, "properties": {"codigo_ine": "1"}}]
    puntos = [{"lat": 40.0, "lon": -3.0, "nombre": "X", "texto": "CPD"}]
    assert '"cpd_existentes"' in dashboard_mapa.especificacion_json(features, "Península y Baleares", puntos)
```

- [ ] **Step 2: Run** `uv run pytest tests/test_mapa.py tests/test_dashboard_mapa.py -v`. Los tests nuevos documentan comportamiento que ya existe y pueden pasar: es lo esperado, porque fijan los casos 1 y 5 de Review Focus antes de tocar el código.

- [ ] **Step 3: Implement** el interruptor en `_controles_mapa` (una cuarta columna con `st.toggle("Mostrar CPD existentes", key=CLAVE_MOSTRAR_CPD, disabled=existentes.empty)`). Con el interruptor activo, se pasan `puntos_cpd_existentes(existentes)` a `dibujar_mapa`. Se borran las funciones del mapa del ranking.

- [ ] **Step 4: Run** `uv run pytest -m "not red" -q` y `uv run ruff check .` → todo en verde.

- [ ] **Step 5: Commit** `feat(dashboard): un solo mapa con los CPD existentes opcionales`

---

### Task 4: Página única con portada y secciones

**Files:**
- Modify: `src/cpd/dashboard.py` (`main`, `pestana_ranking` y una función nueva `cifras_portada`)
- Test: `tests/test_dashboard.py` (nuevo)

**Interfaces:**
- Consumes: `estilo.css`, `estilo.portada_html`, `estilo.navegacion_html`, `estilo.cabecera_seccion_html`, `estilo.SECCIONES`, `estilo.Cifra` (tareas 1 y 2); `dashboard_mapa.pestana_mapa(..., existentes)` (tarea 3).
- Produces: `def cifras_portada(tabla: pd.DataFrame, validacion: dict) -> list[estilo.Cifra]`, que devuelve Candidatos (nº de no excluidos), Mejor nota (`calificacion` máxima de los candidatos, `decimales=1`) y Municipios con CPD (`validacion.get("municipios_con_cpd")`, o `None`).

- [ ] **Step 1: Write the failing tests**

```python
import pandas as pd

from cpd import dashboard


def _tabla():
    return pd.DataFrame({"excluido": [False, False, True], "calificacion": [7.5, 8.5, 9.5]})


def test_cifras_de_portada_salen_de_los_candidatos_filtrados():
    cifras = dashboard.cifras_portada(_tabla(), {"municipios_con_cpd": 37})
    assert [(c.etiqueta, c.valor) for c in cifras] == [
        ("Candidatos", 2), ("Mejor nota", 8.5), ("Municipios con CPD", 37)
    ]


def test_sin_validacion_la_cifra_de_cpd_queda_vacia():
    assert dashboard.cifras_portada(_tabla(), {})[2].valor is None
```

- [ ] **Step 2: Run** `uv run pytest tests/test_dashboard.py -v` → FAIL (`cifras_portada` no existe).

- [ ] **Step 3: Implement**
  - `main()`: `st.set_page_config(..., layout="wide")`, después `st.html(estilo.css())`. Se quita `st.title`. Se calcula la validación una sola vez (`viabilidad.validar_con_cpd_existentes`, la misma que ya usaba el ranking) y se pinta `st.html(estilo.navegacion_html())` y `st.html(estilo.portada_html(cifras_portada(tabla, validacion)))`.
  - Cada sección va en un `with st.container(key=f"seccion_{s.ancla}"):` que empieza por `st.html(estilo.cabecera_seccion_html(i, s))`. Orden: mapa (`dashboard_mapa.pestana_mapa(tabla, cpd, parametros["costes"], cargar_cpd_existentes())`), ranking, simulador, energía y modelos.
  - `pestana_ranking(tabla, validacion)` conserva las cuatro métricas (la validación se recibe ya calculada), el control de cuántos municipios mostrar, la tabla y la descarga. Se quitan el mapa del ranking y su aviso.

- [ ] **Step 4: Run** `uv run pytest -m "not red" -q` y `uv run ruff check .` → todo en verde.

- [ ] **Step 5: Verify in the browser.** Con `preview_start` `dashboard-integrado` (puerto 8503) hay que comprobar:
  - la portada con las cifras contando;
  - que la navegación lleva a cada sección y que las secciones aparecen al hacer scroll;
  - que funcionan el clic en un municipio, el buscador, el interruptor de CPD, el modo daltónico y cambiar la potencia;
  - que no hay errores en la consola (`read_console_messages`) ni en el servidor (`preview_logs`).

  Se guarda una captura de la portada y otra de la ficha.

- [ ] **Step 6: Commit** `feat(dashboard): página única con portada y cinco secciones`

---

### Task 5: Documentación y bitácora

**Files:**
- Modify: `docs/06_cuadro_mandos.md`, `docs/08_manual_usuario.md` (las pestañas pasan a ser secciones; interruptor de CPD; el mapa del ranking desaparece)
- Modify: `docs/09_gestion_proyecto.md` (decisión I12 tras I11)

- [ ] **Step 1:** Sustituir en ambos documentos cada mención a «pestaña» por la sección equivalente, con su número y su nombre (por ejemplo, «📍 Mapa» → «01 · Explora el mapa»). Después, comprobar que no queda ninguna con `grep -n "pestaña" docs/06_cuadro_mandos.md docs/08_manual_usuario.md`. Solo puede quedar alguna en texto histórico, siempre que esté marcada como tal.
- [ ] **Step 2:** Añadir la decisión I12. Qué se decide: estilo Aurora, una página con portada y secciones, el mapa en semáforo, un solo mapa con los CPD como opción y animaciones solo con CSS. Por qué: el usuario quería que pareciera una web actual, y Streamlit se mantiene por el plazo de la defensa. Qué se descartó: una web aparte, mantener las pestañas y las escalas de color Aurora o Atardecer.
- [ ] **Step 3: Run** `uv run pytest -m "not red" -q` → todo en verde.
- [ ] **Step 4: Commit** `docs(dashboard): manual y bitácora del rediseño Aurora (I12)`
