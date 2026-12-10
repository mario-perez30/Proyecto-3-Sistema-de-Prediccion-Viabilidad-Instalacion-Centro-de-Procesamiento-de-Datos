"""Tests de los formatos de número en español."""

from __future__ import annotations

import math

import pytest

from cpd.formatos import SIN_DATO, fmt_eur, fmt_meur, fmt_num, fmt_pct


def test_fmt_num_usa_punto_de_miles_y_coma_decimal():
    assert fmt_num(1234567.891, 2) == "1.234.567,89"


def test_fmt_num_sin_decimales_redondea():
    assert fmt_num(1234.5) == "1.234"


@pytest.mark.parametrize("funcion", [fmt_num, fmt_eur, fmt_meur, fmt_pct])
@pytest.mark.parametrize("valor", [None, math.nan, math.inf])
def test_valores_ausentes_o_no_finitos_dan_guion(funcion, valor):
    assert funcion(valor) == SIN_DATO


def test_fmt_meur_convierte_euros_a_millones():
    assert fmt_meur(12_345_678) == "12,3 M€"


def test_fmt_eur_y_fmt_pct():
    assert fmt_eur(1234.5) == "1.234 €"
    assert fmt_pct(0.1234) == "12,3 %"
