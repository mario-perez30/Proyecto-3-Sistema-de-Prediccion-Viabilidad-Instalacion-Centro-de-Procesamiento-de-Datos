"""Especificación del mapa pydeck serializada una sola vez (sin streamlit).

`st.pydeck_chart` llama a `to_json()` del objeto en cada recarga; con 8.131 polígonos pydeck
tarda ~0,8 s y genera ~31 MB (JSON con sangría). Aquí se serializa en compacto y la app
guarda el resultado en caché, de modo que un clic no vuelve a construirlo.
"""

from __future__ import annotations

import json
from typing import Any

import pydeck as pdk

from p3_planificacion_cpd.app import ajustes

SEPARADORES_COMPACTOS = (",", ":")
TEXTO_TOOLTIP = "{nombre}\n{texto}"


class DeckSerializado:
    """Sustituto de `pdk.Deck` con el JSON ya calculado (lo mínimo que lee Streamlit)."""

    layers: list[Any] = []  # noqa: RUF012 (Streamlit la recorre para preparar pandas; vacía)
    width: int | None = None
    mapbox_key: str | None = None

    def __init__(self, especificacion_json: str) -> None:
        self._json = especificacion_json
        self._tooltip = {"text": TEXTO_TOOLTIP}

    def to_json(self) -> str:
        """JSON de la especificación (ya serializado)."""
        return self._json


def especificacion_json(features: list[dict[str, Any]], vista: str) -> str:
    """JSON compacto del mapa de municipios para la vista `vista` de `ajustes.VISTAS_MAPA`."""
    latitud, longitud, zoom = ajustes.VISTAS_MAPA[vista]
    capa = pdk.Layer(
        "GeoJsonLayer",
        features,
        id=ajustes.ID_CAPA_MAPA,
        pickable=True,
        stroked=False,
        filled=True,
        get_fill_color="properties.color",
        auto_highlight=True,
    )
    deck = pdk.Deck(
        layers=[capa],
        initial_view_state=pdk.ViewState(latitude=latitud, longitude=longitud, zoom=zoom),
        map_style=None,
    )
    return json.dumps(json.loads(deck.to_json()), separators=SEPARADORES_COMPACTOS)
