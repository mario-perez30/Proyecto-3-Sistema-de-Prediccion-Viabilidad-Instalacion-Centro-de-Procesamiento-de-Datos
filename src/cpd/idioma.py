"""Idioma del dashboard: castellano (por defecto), inglés o catalán.

El idioma se guarda en una ``ContextVar``: Streamlit ejecuta cada sesión en su propio hilo, así
que dos personas con idiomas distintos no se pisan. ``t()`` traduce un texto escrito en
castellano con el catálogo de :mod:`cpd.traducciones`; si falta la traducción, devuelve el
castellano (un test comprueba que no falte ninguna de las que usa el código).
"""

from __future__ import annotations

import re
from contextvars import ContextVar

from cpd.traducciones import TRADUCCIONES

IDIOMAS: dict[str, str] = {"es": "Castellano", "en": "English", "ca": "Català"}
POR_DEFECTO = "es"
_actual: ContextVar[str] = ContextVar("idioma", default=POR_DEFECTO)

#: Motivos de exclusión de ``cpd.viabilidad.puntuar`` con una cifra (``5.000``, ``1,0``) dentro,
#: su plantilla y los decimales con que se escribe la cifra.
_MOTIVOS_CON_CIFRA: tuple[tuple[re.Pattern[str], str, int], ...] = (
    (re.compile(r"^menos de ([\d.]+) habitantes en el municipio$"), "menos de {cifra} habitantes en el municipio", 0),
    (re.compile(r"^menos de ([\d.]+) habitantes a 50 km$"), "menos de {cifra} habitantes a 50 km", 0),
    (re.compile(r"^menos de (\d+) % de generación renovable$"), "menos de {cifra} % de generación renovable", 0),
    (re.compile(r"^latencia al punto neutro de más de (\d+) ms$"), "latencia al punto neutro de más de {cifra} ms", 0),
    (re.compile(r"^WUE estimado por encima de ([\d,]+) L/kWh$"), "WUE estimado por encima de {cifra} L/kWh", 1),
)  # fmt: skip


def establecer(codigo: str) -> None:
    """Fija el idioma de la ejecución actual (``es``, ``en`` o ``ca``)."""
    if codigo not in IDIOMAS:
        raise ValueError(f"Idioma no disponible: {codigo} (hay {', '.join(IDIOMAS)})")
    _actual.set(codigo)


def actual() -> str:
    """Código del idioma de la ejecución actual."""
    return _actual.get()


def t(texto: str, **valores: object) -> str:
    """``texto`` (en castellano) en el idioma actual, con ``{variables}`` rellenas."""
    codigo = actual()
    traducido = TRADUCCIONES.get(texto, {}).get(codigo, texto) if codigo != POR_DEFECTO else texto
    return traducido.format(**valores) if valores else traducido


def traducir_motivo(motivo: str) -> str:
    """Motivo de exclusión de ``viabilidad.puntuar`` en el idioma actual."""
    from cpd.formatos import fmt_num  # importación diferida: formatos depende de este módulo

    for patron, plantilla, decimales in _MOTIVOS_CON_CIFRA:
        encontrado = patron.match(motivo)
        if encontrado:
            cifra = float(encontrado.group(1).replace(".", "").replace(",", "."))
            return t(plantilla, cifra=fmt_num(cifra, decimales))
    return t(motivo) if motivo in TRADUCCIONES else motivo
