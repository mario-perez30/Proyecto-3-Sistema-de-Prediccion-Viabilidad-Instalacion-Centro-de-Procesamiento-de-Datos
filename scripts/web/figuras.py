"""Hook de MkDocs: numera las figuras y los diagramas y genera su índice.

En el Markdown, cada figura o diagrama lleva justo encima un comentario::

    <!-- figura: id-unico | Título corto -->
    ![Texto alternativo](../figuras/x.png)

    <!-- diagrama: id-unico | Título corto -->
    ```mermaid
    ...
    ```

Al compilar, el comentario se sustituye por una leyenda numerada («Figura 12 · Título»)
con el ancla ``#id-unico``. La numeración es única en toda la web y sigue el orden del menú.
El marcador ``<!-- indice-figuras -->`` se sustituye por la tabla de todas las figuras y
diagramas, con un enlace a cada uno. En GitHub los comentarios no se ven, así que los
informes siguen leyéndose igual.
"""

from __future__ import annotations

import html
import posixpath
import re
from dataclasses import dataclass
from pathlib import Path

MARCADOR = re.compile(r"<!--\s*(figura|diagrama):\s*([a-z0-9-]+)\s*\|\s*(.+?)\s*-->")
MARCADOR_INDICE = "<!-- indice-figuras -->"
TITULO_PAGINA = re.compile(r"^#\s+(.+?)(?:\s*\{[^}]*\})?\s*$", re.MULTILINE)
NOMBRE = {"figura": "Figura", "diagrama": "Diagrama"}
#: Bloques de código: los marcadores de dentro son ejemplos y no se numeran.
BLOQUE_CODIGO = re.compile(
    r"^(?P<valla>`{3,}|~{3,})[^\n]*\n[\s\S]*?^(?P=valla)[ \t]*$", re.MULTILINE
)


@dataclass(frozen=True)
class Elemento:
    tipo: str
    numero: int
    ancla: str
    titulo: str
    pagina: str
    titulo_pagina: str


def registrar(paginas: list[tuple[str, str, str]]) -> dict[str, Elemento]:
    """Numera los marcadores de ``(ruta, título, texto)`` en el orden dado; falla si se repite un id."""
    contadores = {"figura": 0, "diagrama": 0}
    registro: dict[str, Elemento] = {}
    for ruta, titulo_pagina, texto in paginas:
        for tipo, ancla, titulo in MARCADOR.findall(BLOQUE_CODIGO.sub("", texto)):
            if ancla in registro:
                raise ValueError(f"Figura repetida «{ancla}» en {ruta} y {registro[ancla].pagina}")
            contadores[tipo] += 1
            registro[ancla] = Elemento(tipo, contadores[tipo], ancla, titulo, ruta, titulo_pagina)
    return registro


def leyenda(elemento: Elemento) -> str:
    return (
        f'<p class="leyenda" id="{elemento.ancla}"><span class="leyenda-numero">'
        f"{NOMBRE[elemento.tipo]} {elemento.numero}</span> {html.escape(elemento.titulo)}</p>"
    )


def indice(registro: dict[str, Elemento], desde: str) -> str:
    """Una tabla por tipo con el número, el título enlazado y la página donde está."""
    partes = []
    for tipo, encabezado in (("diagrama", "Diagramas"), ("figura", "Figuras y gráficos")):
        elementos = [e for e in registro.values() if e.tipo == tipo]
        if not elementos:
            continue
        filas = ["| Nº | Título | Página |", "|---|---|---|"]
        for e in elementos:
            ruta = posixpath.relpath(e.pagina, posixpath.dirname(desde) or ".")
            filas.append(f"| {e.numero} | [{e.titulo}]({ruta}#{e.ancla}) | {e.titulo_pagina} |")
        partes += [f"## {encabezado} {{ #{tipo}s }}", "", *filas, ""]
    return "\n".join(partes)


_REGISTRO: dict[str, Elemento] = {}


def _titulo(pagina, texto: str) -> str:  # noqa: ANN001
    if pagina.title:
        return pagina.title
    encontrado = TITULO_PAGINA.search(texto)
    return encontrado.group(1) if encontrado else pagina.file.src_uri


def on_nav(nav, config, files):  # noqa: ANN001, ANN201, ARG001 (firma de MkDocs)
    global _REGISTRO
    paginas = []
    for pagina in nav.pages:
        texto = Path(pagina.file.abs_src_path).read_text(encoding="utf-8")
        paginas.append((pagina.file.src_uri, _titulo(pagina, texto), texto))
    _REGISTRO = registrar(paginas)
    return nav


def on_page_markdown(markdown, page, config, files):  # noqa: ANN001, ANN201, ARG001
    def sustituir(coincidencia: re.Match[str]) -> str:
        elemento = _REGISTRO.get(coincidencia.group(2))
        return leyenda(elemento) if elemento else coincidencia.group(0)

    partes, ultimo = [], 0
    for bloque in BLOQUE_CODIGO.finditer(markdown):
        partes += [MARCADOR.sub(sustituir, markdown[ultimo : bloque.start()]), bloque.group(0)]
        ultimo = bloque.end()
    markdown = "".join([*partes, MARCADOR.sub(sustituir, markdown[ultimo:])])
    if MARCADOR_INDICE in markdown:
        markdown = markdown.replace(MARCADOR_INDICE, indice(_REGISTRO, page.file.src_uri))
    return markdown
