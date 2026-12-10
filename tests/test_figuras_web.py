"""Tests del hook de la web que numera las figuras y los diagramas y genera su índice."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

RUTA_HOOK = Path(__file__).resolve().parents[1] / "scripts" / "web" / "figuras.py"


@pytest.fixture(scope="module")
def hook():
    """Carga el hook desde scripts/web (no es parte del paquete ``cpd``)."""
    especificacion = importlib.util.spec_from_file_location("figuras_web", RUTA_HOOK)
    assert especificacion is not None and especificacion.loader is not None
    modulo = importlib.util.module_from_spec(especificacion)
    sys.modules["figuras_web"] = modulo  # los dataclass lo buscan al crearse
    especificacion.loader.exec_module(modulo)
    yield modulo
    sys.modules.pop("figuras_web", None)


PAGINAS = [
    ("a.md", "Página A", "<!-- diagrama: d1 | Uno -->\n<!-- figura: f1 | Primera -->"),
    ("sub/b.md", "Página B", "<!-- figura: f2 | Segunda -->\n<!-- diagrama: d2 | Dos -->"),
]


def test_numera_cada_tipo_por_separado_en_orden(hook):
    registro = hook.registrar(PAGINAS)

    assert [(e.tipo, e.numero) for e in registro.values()] == [
        ("diagrama", 1),
        ("figura", 1),
        ("figura", 2),
        ("diagrama", 2),
    ]


def test_ignora_los_marcadores_dentro_de_bloques_de_codigo(hook):
    texto = "```markdown\n<!-- figura: ejemplo | Ejemplo -->\n```\n<!-- figura: real | Real -->"

    assert list(hook.registrar([("a.md", "A", texto)])) == ["real"]


def test_rechaza_identificadores_repetidos(hook):
    with pytest.raises(ValueError, match="repetida"):
        hook.registrar([*PAGINAS, ("c.md", "C", "<!-- figura: f1 | Otra -->")])


def test_leyenda_lleva_ancla_numero_y_titulo_escapado(hook):
    elemento = hook.Elemento("figura", 3, "f3", "Coste < 10 M€", "a.md", "A")

    html = hook.leyenda(elemento)

    assert 'id="f3"' in html and "Figura 3" in html and "&lt; 10" in html


def test_indice_enlaza_cada_elemento_desde_su_pagina(hook):
    indice = hook.indice(hook.registrar(PAGINAS), "informes/figuras.md")

    assert "[Segunda](../sub/b.md#f2)" in indice
    assert indice.index("## Diagramas") < indice.index("## Figuras")


def test_las_figuras_del_proyecto_tienen_identificador_unico(hook):
    docs = RUTA_HOOK.parents[2] / "docs"
    paginas = [
        (str(ruta), "", ruta.read_text(encoding="utf-8"))
        for ruta in sorted(docs.rglob("*.md"))
        if ruta.relative_to(docs).parts[0] not in {"en", "ca"}
    ]

    registro = hook.registrar(paginas)

    assert len(registro) > 50
