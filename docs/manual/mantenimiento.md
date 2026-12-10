# 5 · Mantenimiento y despliegue

## Actualizar los datos periódicamente { #actualizar }

Las fuentes eléctricas cambian cada día; las territoriales, una vez al año. Para mantener las previsiones al día basta con repetir, por ejemplo cada semana:

```bash
python -m cpd descargar
python -m cpd warehouse
python -m cpd entrenar consumo
python -m cpd entrenar punta
python -m cpd entrenar precio
python -m cpd costes
```

Solo se descargan los periodos nuevos: lo ya descargado queda en `data/raw/`. Para programarlo:

=== "Windows"

    *Programador de tareas* → *Crear tarea básica* → semanal → acción: `.venv\Scripts\python.exe` con los argumentos `-m cpd descargar`. Se crea una tarea por orden o un fichero `.bat` con todas.

=== "Linux y macOS"

    ```bash
    crontab -e
    # Cada lunes a las 6:00
    0 6 * * 1 cd /ruta/proyecto && .venv/bin/python -m cpd descargar && .venv/bin/python -m cpd warehouse && .venv/bin/python -m cpd entrenar consumo && .venv/bin/python -m cpd entrenar precio && .venv/bin/python -m cpd costes
    ```

La nota (`puntuar`) y la validación (`validar`) solo hace falta repetirlas cuando cambian los datos territoriales.

## Copias de seguridad { #copias }

- La **zona bruta** (`data/raw/`) es la fuente de verdad local: copiándola se reconstruye todo lo demás sin conexión.
- Si se pierde, se vuelve a descargar con `python -m cpd descargar`.
- El almacén (`data/warehouse/`) y los modelos (`models/`) se regeneran a partir de ella.

## Integración continua { #ci }

Cada *pull request* y cada cambio en `main` o `desarrollo` ejecuta en GitHub Actions:

| Flujo | Qué comprueba |
|---|---|
| `ci.yml` | `ruff check` y `ruff format --check` (estilo) y `pytest` en Python 3.11, 3.12 y 3.13, con informe de cobertura |
| `documentacion.yml` | Que esta web compila sin avisos (`mkdocs build --strict`): enlaces rotos, anclas inexistentes o páginas fuera del índice |

Los tests no necesitan conexión: usan clientes de las APIs simulados y series sintéticas. Los que sí la necesitan llevan la marca `red` y se omiten con `pytest -m "not red"`.

## Esta web de documentación { #web }

La web se escribe en Markdown en la carpeta `docs/` y se configura en `mkdocs.yml`.

```bash
pip install -e ".[docs]"
mkdocs serve            # vista previa en http://127.0.0.1:8000, se recarga al guardar
mkdocs build --strict   # comprobación completa, como en la integración continua
```

| Pieza | Dónde |
|---|---|
| Páginas | `docs/**/*.md`; el índice de navegación está en `mkdocs.yml` |
| Estilo | `docs/estilos/emplaza.css` |
| **Enlaces tipo Wikipedia** | `scripts/web/terminos.yml`: cada término con sus variantes, la página a la que lleva y su definición. El *hook* `scripts/web/enlaces_wiki.py` enlaza la primera aparición en cada página y genera el [glosario](../glosario.md) |
| Capturas del dashboard | `docs/capturas/`; se regeneran con `python scripts/web/capturas_dashboard.py` (necesita Playwright y el dashboard arrancado) |
| Gráficos con datos reales | `docs/figuras/web/`; se regeneran con `python scripts/web/graficos_web.py` después de `puntuar`, `costes` y `entrenar consumo` |
| **Numeración de figuras** | El *hook* `scripts/web/figuras.py` numera cada figura y diagrama y genera el [índice de figuras](../informes/figuras.md) |

**Publicación.** El flujo `documentacion.yml` compila la web y, en cada cambio en `main`, la publica en la rama `gh-pages`. Para que sea visible, el propietario del repositorio tiene que activar una vez *Settings → Pages → Deploy from a branch → `gh-pages`*. La dirección será `https://mario-perez30.github.io/Proyecto-3-Sistema-de-Prediccion-Viabilidad-Instalacion-Centro-de-Procesamiento-de-Datos/`.

Para añadir una figura o un diagrama numerado, pon justo encima un comentario con un identificador único y un título corto, y debajo un párrafo que explique cómo leerlo:

```markdown
<!-- figura: coste-energia | Coste anual de la energía del CPD -->
![Coste anual de la energía](../figuras/09_coste_cpd_ejemplo.png)

Cada barra es el coste central del año y la línea, el rango entre el precio optimista y el pesimista.
```

Con `diagrama:` en lugar de `figura:` se numera como diagrama (sirve para los bloques `mermaid`). Al compilar, el comentario se convierte en la leyenda «Figura N · título» con el ancla `#coste-energia`, y la figura aparece en el índice.

Para añadir un término al sistema de enlaces:

```yaml
- termino: PUE
  variantes: [PUE, Power Usage Effectiveness]
  destino: glosario.md#pue          # página (y ancla opcional) dentro de docs/
  definicion: Energía total del CPD dividida entre la energía de los equipos TI
  mayusculas: true                  # distingue mayúsculas (para siglas)
```

## Desplegar el dashboard { #desplegar }

El dashboard está pensado para ejecutarse en local. Para abrirlo a otros equipos de la misma red:

```bash
streamlit run app.py --server.address 0.0.0.0 --server.port 8501
```

y abrir `http://<IP del equipo>:8501` desde el otro equipo. El dashboard no tiene usuarios ni contraseñas, así que no conviene exponerlo directamente a Internet. Tampoco necesita claves: la de AEMET solo se usa al descargar datos.
