"""Hook de MkDocs: enlaces tipo Wikipedia y glosario generado.

Cada término de ``terminos.yml`` se resalta y se enlaza a la página que lo explica la
**primera vez** que aparece en cada página, como en Wikipedia. Al pasar el ratón se ve su
definición corta. No se enlaza dentro de títulos, código, enlaces existentes ni HTML, ni en la
propia página de destino.

La página ``glosario.md`` no se escribe a mano: el marcador ``<!-- glosario -->`` se sustituye
por la lista de términos, así el glosario y los enlaces salen del mismo fichero.

Además quita de los informes la línea de idiomas (``> 🌐 ...``), que enlaza a las traducciones
en Markdown del repositorio y no forma parte de la web.
"""

from __future__ import annotations

import posixpath
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

import yaml

FICHERO_TERMINOS = Path(__file__).with_name("terminos.yml")
MARCADOR_GLOSARIO = "<!-- glosario -->"
PAGINA_GLOSARIO = "glosario.md"
#: Páginas que no se procesan (traducciones de los informes).
PREFIJOS_EXCLUIDOS = ("en/", "ca/")
LINEA_IDIOMAS = re.compile(r"\A\s*> 🌐[^\n]*\n+")
#: Caracteres que romperían el título del enlace o una tabla de Markdown.
CARACTERES_PROHIBIDOS = ('"', "|", "(", ")", "[", "]")

#: Zonas en las que no se enlaza nada. Sin re.S: «.» no cruza líneas salvo en los bloques
#: de código, que usan [\s\S].
ZONAS_PROTEGIDAS = re.compile(
    r"""
    ^(?P<sangria>[ \t]*)(?P<valla>`{3,}|~{3,})[^\n]*\n[\s\S]*?^(?P=sangria)(?P=valla)[ \t]*$
    | ^[ \t]*\#{1,6}[ \t][^\n]*$                # títulos
    | ^[ \t]*(?:!!!|\?\?\?\+?)[^\n]*$           # cabecera de un aviso
    | ^\*\[[^\]\n]+\]:[^\n]*$                   # definición de abreviatura
    | `[^`\n]+`                                 # código en línea
    | !?\[[^\]\n]*\]\([^)\n]*\)(?:\{[^}\n]*\})? # enlaces e imágenes
    | !?\[[^\]\n]*\]\[[^\]\n]*\]                # enlaces por referencia
    | <[^>\n]+>                                 # etiquetas HTML
    | \{[^}\n]*\}                               # listas de atributos
    | https?://[^\s)]+                          # direcciones sueltas
    """,
    re.MULTILINE | re.VERBOSE,
)


@dataclass(frozen=True)
class Termino:
    nombre: str
    variantes: tuple[str, ...]
    destino: str
    definicion: str
    distinguir_mayusculas: bool

    @property
    def pagina(self) -> str:
        return self.destino.split("#", 1)[0]


def cargar_terminos(fichero: Path = FICHERO_TERMINOS) -> list[Termino]:
    """Lee y valida ``terminos.yml``; falla con un mensaje claro si algo no encaja."""
    datos = yaml.safe_load(fichero.read_text(encoding="utf-8"))
    terminos = []
    for entrada in datos:
        definicion = " ".join(entrada["definicion"].split())
        malos = [c for c in CARACTERES_PROHIBIDOS if c in definicion]
        if malos:
            raise ValueError(f"terminos.yml: la definición de {entrada['termino']!r} lleva {malos}")
        variantes = tuple(entrada.get("variantes") or [entrada["termino"]])
        terminos.append(
            Termino(
                nombre=entrada["termino"],
                variantes=variantes,
                destino=entrada["destino"],
                definicion=definicion,
                distinguir_mayusculas=bool(entrada.get("mayusculas", False)),
            )
        )
    return terminos


def patron(terminos: list[Termino]) -> re.Pattern[str]:
    """Una sola expresión con un grupo por término; las variantes largas van antes."""
    alternativas = []
    for indice, termino in enumerate(terminos):
        variantes = sorted(termino.variantes, key=len, reverse=True)
        cuerpo = "|".join(re.escape(v) for v in variantes)
        if not termino.distinguir_mayusculas:
            cuerpo = f"(?i:{cuerpo})"
        alternativas.append(f"(?P<t{indice}>{cuerpo})")
    return re.compile(r"(?<![\w-])(?:" + "|".join(alternativas) + r")(?![\w-])")


def ruta_relativa(origen: str, destino: str) -> str:
    """Ruta del enlace desde la página ``origen`` hasta ``destino`` (ambas dentro de docs/)."""
    pagina, _, ancla = destino.partition("#")
    relativa = posixpath.relpath(pagina, posixpath.dirname(origen) or ".")
    return f"{relativa}#{ancla}" if ancla else relativa


def enlazar(markdown: str, pagina: str, terminos: list[Termino], expresion: re.Pattern[str]) -> str:
    """Enlaza la primera aparición de cada término fuera de las zonas protegidas."""
    ya_enlazados: set[int] = set()

    def sustituir(coincidencia: re.Match[str]) -> str:
        indice = int(str(coincidencia.lastgroup)[1:])
        termino = terminos[indice]
        texto = coincidencia.group(0)
        if indice in ya_enlazados or termino.pagina == pagina:
            return texto
        ya_enlazados.add(indice)
        url = ruta_relativa(pagina, termino.destino)
        return f'[{texto}]({url} "{termino.definicion}"){{ .wiki }}'

    partes = []
    ultimo = 0
    for protegida in ZONAS_PROTEGIDAS.finditer(markdown):
        partes.append(expresion.sub(sustituir, markdown[ultimo : protegida.start()]))
        partes.append(protegida.group(0))
        ultimo = protegida.end()
    partes.append(expresion.sub(sustituir, markdown[ultimo:]))
    return "".join(partes)


def ancla_glosario(termino: Termino) -> str:
    """Ancla del término en el glosario: la del destino si apunta al glosario, o su nombre."""
    if termino.pagina == PAGINA_GLOSARIO and "#" in termino.destino:
        return termino.destino.split("#", 1)[1]
    sin_tildes = unicodedata.normalize("NFKD", termino.nombre).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", sin_tildes.lower()).strip("-")


def glosario(terminos: list[Termino]) -> str:
    """Un apartado por término, en orden alfabético, con su ancla y enlace a su página."""
    lineas = []
    for termino in sorted(terminos, key=lambda t: t.nombre.casefold()):
        lineas += [f"### {termino.nombre} {{ #{ancla_glosario(termino)} }}", "", termino.definicion]
        if termino.pagina != PAGINA_GLOSARIO:
            url = ruta_relativa(PAGINA_GLOSARIO, termino.destino)
            lineas[-1] += f" [Más información →]({url})"
        lineas.append("")
    return "\n".join(lineas)


_TERMINOS: list[Termino] = []
_EXPRESION: re.Pattern[str] | None = None


def on_config(config):  # noqa: ANN001, ANN201 (firma de MkDocs)
    global _TERMINOS, _EXPRESION
    _TERMINOS = cargar_terminos()
    _EXPRESION = patron(_TERMINOS)
    return config


def on_page_markdown(markdown, page, config, files):  # noqa: ANN001, ANN201, ARG001
    origen = page.file.src_uri
    if origen.startswith(PREFIJOS_EXCLUIDOS):
        return markdown
    markdown = LINEA_IDIOMAS.sub("", markdown, count=1)
    if origen == PAGINA_GLOSARIO:
        return markdown.replace(MARCADOR_GLOSARIO, glosario(_TERMINOS))
    if page.meta.get("enlaces_wiki") is False or _EXPRESION is None:
        return markdown
    return enlazar(markdown, origen, _TERMINOS, _EXPRESION)
