"""Tests del hook de la web de documentación que crea los enlaces tipo Wikipedia."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

# El hook lee YAML: PyYAML llega con las dependencias de desarrollo y de la web, no con el paquete.
pytest.importorskip("yaml")

RUTA_HOOK = Path(__file__).resolve().parents[1] / "scripts" / "web" / "enlaces_wiki.py"


@pytest.fixture(scope="module")
def hook():
    """Carga el hook desde scripts/web (no es parte del paquete ``cpd``)."""
    especificacion = importlib.util.spec_from_file_location("enlaces_wiki", RUTA_HOOK)
    assert especificacion is not None and especificacion.loader is not None
    modulo = importlib.util.module_from_spec(especificacion)
    sys.modules["enlaces_wiki"] = modulo  # los dataclass lo buscan al crearse
    especificacion.loader.exec_module(modulo)
    yield modulo
    sys.modules.pop("enlaces_wiki", None)


@pytest.fixture
def terminos(hook):
    return [
        hook.Termino("PUE", ("PUE",), "glosario.md#pue", "Energía total entre energía TI", True),
        hook.Termino(
            "DuckDB", ("DuckDB",), "objetivos/almacenamiento.md#por-que", "Base analítica", False
        ),
    ]


def enlazar(hook, terminos, texto, pagina="manual/datos.md"):
    return hook.enlazar(texto, pagina, terminos, hook.patron(terminos))


def test_enlaza_solo_la_primera_aparicion(hook, terminos):
    resultado = enlazar(hook, terminos, "El PUE importa. Otro PUE más.")

    assert resultado.count("](../glosario.md#pue") == 1
    assert resultado.endswith("Otro PUE más.")


def test_no_enlaza_titulos_codigo_ni_enlaces(hook, terminos):
    texto = "# PUE\n\n`PUE` y [el PUE](x.md)\n\n```\nPUE\n```\n"

    assert enlazar(hook, terminos, texto) == texto


def test_no_enlaza_en_la_pagina_de_destino(hook, terminos):
    texto = "DuckDB es rápido."

    assert enlazar(hook, terminos, texto, pagina="objetivos/almacenamiento.md") == texto


def test_ruta_relativa_desde_subcarpetas(hook):
    assert hook.ruta_relativa("experimentos/costes.md", "glosario.md#pue") == "../glosario.md#pue"
    assert hook.ruta_relativa("index.md", "manual/datos.md") == "manual/datos.md"


def test_distingue_mayusculas_en_siglas(hook, terminos):
    assert enlazar(hook, terminos, "pue no es una sigla") == "pue no es una sigla"
    assert "{ .wiki }" in enlazar(hook, terminos, "la duckdb local")


def test_terminos_del_proyecto_son_validos(hook):
    terminos = hook.cargar_terminos()

    assert len({t.nombre for t in terminos}) == len(terminos)
    raiz_docs = RUTA_HOOK.parents[2] / "docs"
    for termino in terminos:
        assert (raiz_docs / termino.pagina).exists(), termino.destino


def test_rechaza_definiciones_que_rompen_el_enlace(hook, tmp_path):
    fichero = tmp_path / "terminos.yml"
    fichero.write_text(
        '- termino: X\n  destino: index.md\n  definicion: con "comillas"\n', encoding="utf-8"
    )

    with pytest.raises(ValueError, match="comillas|lleva"):
        hook.cargar_terminos(fichero)
