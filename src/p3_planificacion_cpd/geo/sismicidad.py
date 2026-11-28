"""Emparejado de la aceleración sísmica básica (NCSR-02, anejo 1) con los municipios.

El anejo lista por provincia y nombre los municipios con ``ab`` ≥ 0,04 g. El resto de
municipios queda por debajo de ese valor y recibe ``VALOR_NO_LISTADO``. El emparejamiento
usa (provincia, nombre normalizado): sin acentos, en minúsculas, sin artículos
(«Ejido, El», «El Ejido» y «(El) Ejido» dan la misma clave) y probando cada variante de los
nombres bilingües separados por «/».
"""

from __future__ import annotations

import re
import unicodedata
from difflib import SequenceMatcher
from typing import Any

import pandas as pd

VALOR_NO_LISTADO = 0.0
SEPARADOR_VARIANTES = "/"
_RE_SEPARADORES = re.compile(r"[-'’`´.()]")
_RE_ESPACIOS = re.compile(r"\s+")
_RE_CONJUNCION_Y = re.compile(r"\s+y\s+")
_RE_COMA_FINAL = re.compile(r"^(?P<nombre>.*?),\s*(?P<resto>[^,]+)$")
_RE_ARTICULO_PARENTESIS = re.compile(r"\(\s*(?P<art>[a-z]+)\s*\)")


def quitar_acentos(texto: str) -> str:
    """Quita diacríticos conservando las letras base (``ñ`` pasa a ``n``)."""
    descompuesto = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in descompuesto if not unicodedata.combining(c))


def _sin_articulo_final(texto: str, articulos: frozenset[str]) -> str:
    """Quita un artículo colocado tras la coma («ejido, el» -> «ejido»)."""
    coincide = _RE_COMA_FINAL.match(texto)
    if coincide and _RE_SEPARADORES.sub("", coincide["resto"]).strip() in articulos:
        return coincide["nombre"].strip()
    return texto


def _sin_articulo_inicial(texto: str, articulos: frozenset[str]) -> str:
    """Quita el primer token si es un artículo y queda algo más tras él."""
    partes = texto.split(" ", 1)
    if len(partes) == 2 and partes[0] in articulos:
        return partes[1]
    return texto


def _clave_variante(variante: str, articulos: frozenset[str]) -> str:
    """Clave normalizada de una sola variante del nombre (sin «/»)."""
    texto = quitar_acentos(variante).lower().strip()
    texto = _RE_ARTICULO_PARENTESIS.sub(
        lambda m: "" if m["art"] in articulos else m[0],
        texto,
    )
    texto = _sin_articulo_final(texto, articulos)
    texto = _RE_SEPARADORES.sub(" ", texto).replace(",", " ")
    texto = _RE_ESPACIOS.sub(" ", texto).strip()
    texto = _RE_CONJUNCION_Y.sub(" i ", f" {texto} ").strip()
    return _sin_articulo_inicial(texto, articulos)


def claves_nombre(nombre: str, articulos: frozenset[str]) -> frozenset[str]:
    """Claves de emparejado de un nombre: una por cada variante separada por «/».

    >>> sorted(claves_nombre("ALCOY/ALCOI", frozenset({"el"})))
    ['alcoi', 'alcoy']
    """
    variantes = (v for v in nombre.split(SEPARADOR_VARIANTES) if v.strip())
    claves = {_clave_variante(v, articulos) for v in variantes}
    return frozenset(c for c in claves if c)


def mapa_provincias(
    municipios: pd.DataFrame,
    provincias_sismo: list[str],
    articulos: frozenset[str],
    alias: dict[str, str],
) -> dict[str, str]:
    """Traduce cada nombre de provincia del anejo a su ``cod_provincia`` de silver.

    Primero por nombre normalizado (con variantes «/») y, si no coincide, por la tabla
    ``alias`` (clave normalizada -> código). Lanza ``ValueError`` si alguna queda sin código.
    """
    por_clave: dict[str, str] = {}
    pares = municipios[["cod_provincia", "provincia"]].drop_duplicates()
    for cod, nombre in zip(pares["cod_provincia"], pares["provincia"], strict=True):
        for clave in claves_nombre(nombre, articulos):
            por_clave[clave] = cod
    resultado: dict[str, str] = {}
    for nombre in provincias_sismo:
        claves = claves_nombre(nombre, articulos)
        cod = next((por_clave[c] for c in claves if c in por_clave), None)
        cod = cod or next((alias[c] for c in claves if c in alias), None)
        if cod is None:
            raise ValueError(f"Provincia del anejo sin código INE: {nombre!r}")
        resultado[nombre] = cod
    return resultado


def emparejar_sismicidad(
    municipios: pd.DataFrame,
    anejo: pd.DataFrame,
    cfg: dict[str, Any],
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Asigna ``sismicidad_ab_g`` y ``sismicidad_listado`` a cada municipio.

    ``municipios`` necesita ``cod_ine``, ``nombre``, ``cod_provincia`` y ``provincia``;
    ``anejo``, ``provincia``, ``municipio`` y ``ab_g``. ``cfg`` aporta ``articulos``,
    ``provincias_alias``, ``nombres_alias`` ("PROVINCIA|MUNICIPIO" del anejo -> ``cod_ine``),
    ``similitud_minima`` y ``longitud_minima_contencion``.

    Cada fila del anejo se empareja por orden: alias manual, clave exacta, contención de
    palabras y similitud de texto (las dos últimas solo si dan un único candidato en la
    provincia). Devuelve ``(resultado, detalle, sin_emparejar)``: ``resultado`` con una fila
    por ``cod_ine``; ``detalle`` con ``provincia``, ``municipio``, ``cod_ine`` y ``metodo`` de
    cada fila emparejada, y ``sin_emparejar`` con las filas del anejo sin municipio.
    """
    articulos = frozenset(cfg["articulos"])
    provincias = mapa_provincias(
        municipios, anejo["provincia"].unique().tolist(), articulos, cfg["provincias_alias"]
    )
    indice = _indice_claves(municipios, articulos)
    alias_nombres: dict[str, str] = cfg.get("nombres_alias") or {}
    detalle: list[dict[str, str]] = []
    sin_emparejar: list[int] = []
    valores: dict[str, float] = {}
    for pos, fila in enumerate(anejo.itertuples(index=False)):
        cod_prov = provincias[fila.provincia]
        alias = alias_nombres.get(f"{fila.provincia}|{fila.municipio}")
        cod, metodo = (alias, "alias") if alias else _buscar(fila.municipio, cod_prov, indice, cfg)
        if cod is None:
            sin_emparejar.append(pos)
            continue
        valores[cod] = max(valores.get(cod, 0.0), float(fila.ab_g))
        detalle.append(
            {
                "provincia": fila.provincia,
                "municipio": fila.municipio,
                "cod_ine": cod,
                "metodo": metodo,
            }
        )
    resultado = municipios[["cod_ine"]].copy()
    resultado["sismicidad_listado"] = resultado["cod_ine"].isin(valores)
    resultado["sismicidad_ab_g"] = resultado["cod_ine"].map(valores).fillna(VALOR_NO_LISTADO)
    return resultado, pd.DataFrame(detalle), anejo.iloc[sin_emparejar].reset_index(drop=True)


def _indice_claves(
    municipios: pd.DataFrame, articulos: frozenset[str]
) -> dict[str, dict[str, str]]:
    """Índice ``cod_provincia -> {clave de nombre -> cod_ine}`` de los municipios de silver."""
    indice: dict[str, dict[str, str]] = {}
    for fila in municipios.itertuples(index=False):
        claves = claves_nombre(fila.nombre, articulos)
        provincia = indice.setdefault(fila.cod_provincia, {})
        for clave in claves:
            provincia.setdefault(clave, fila.cod_ine)
    return indice


def _palabras_contenidas(corta: str, larga: str) -> bool:
    """``True`` si ``corta`` aparece en ``larga`` como secuencia de palabras completas."""
    return f" {corta} " in f" {larga} "


def _buscar(
    municipio: str, cod_prov: str, indice: dict[str, dict[str, str]], cfg: dict[str, Any]
) -> tuple[str | None, str]:
    """Busca el ``cod_ine`` de un nombre del anejo; devuelve ``(None, '')`` si no hay."""
    articulos = frozenset(cfg["articulos"])
    claves_prov = indice[cod_prov]
    claves = claves_nombre(municipio, articulos)
    for clave in sorted(claves):
        if clave in claves_prov:
            return claves_prov[clave], "exacto"
    minimo = cfg["longitud_minima_contencion"]
    candidatos = {
        cod
        for clave in claves
        if len(clave) >= minimo
        for otra, cod in claves_prov.items()
        if _palabras_contenidas(clave, otra)
        or (len(otra) >= minimo and _palabras_contenidas(otra, clave))
    }
    if len(candidatos) == 1:
        return next(iter(candidatos)), "contencion"
    parecidos = {
        cod
        for clave in claves
        for otra, cod in claves_prov.items()
        if SequenceMatcher(None, clave, otra).ratio() >= cfg["similitud_minima"]
    }
    if len(parecidos) == 1:
        return next(iter(parecidos)), "similitud"
    return None, ""
