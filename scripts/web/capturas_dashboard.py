"""Capturas del dashboard para la web de documentación (``docs/capturas/``).

Uso, con el dashboard arrancado (``streamlit run app.py``) y Playwright instalado
(``pip install playwright``; usa el Microsoft Edge o el Chrome del sistema, sin descargar navegadores)::

    python scripts/web/capturas_dashboard.py --url http://localhost:8501

Abre la página en una ventana muy alta para que Streamlit dibuje todas las secciones sin
desplazarse y recorta cada una por su título. Se repite cuando cambia el aspecto del dashboard.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

RAIZ = Path(__file__).resolve().parents[2]
DESTINO = RAIZ / "docs" / "capturas"

ANCHO_PX = 1440
ALTO_VISTA_PX = 900
ALTO_TOTAL_PX = 5200
CALIDAD_JPEG = 85
ESPERA_CALCULO_MS = 120_000
ESPERA_DIBUJO_MS = 4_000
MUNICIPIO_EJEMPLO = "Tres Cantos"
COMPARAR_CON = "Abrera"


def esperar_calculo(pagina: Page) -> None:
    """Espera a que Streamlit termine de ejecutar el script y deck.gl dibuje el mapa."""
    pagina.wait_for_selector('[data-testid="stApp"][data-test-script-state="notRunning"]',
                             timeout=ESPERA_CALCULO_MS)  # fmt: skip
    pagina.wait_for_timeout(ESPERA_DIBUJO_MS)


def guardar(pagina: Page, nombre: str, desde: str, hasta: str | None, margen: int = 16) -> None:
    """Recorta desde el título ``desde`` hasta el título ``hasta`` (o el final del contenido)."""
    inicio = pagina.get_by_text(desde, exact=True).first.bounding_box()
    principal = pagina.locator('[data-testid="stMainBlockContainer"]').bounding_box()
    if hasta:
        fin_y = pagina.get_by_text(hasta, exact=True).first.bounding_box()["y"] - margen
    else:
        fin_y = principal["y"] + principal["height"]
    recorte = {
        "x": principal["x"],
        "y": max(inicio["y"] - 3 * margen, 0),
        "width": principal["width"],
        "height": fin_y - inicio["y"] + 3 * margen,
    }
    pagina.screenshot(path=DESTINO / nombre, clip=recorte, type="jpeg", quality=CALIDAD_JPEG)
    print("captura:", nombre)


def vista(pagina: Page, nombre: str) -> None:
    """Lo que ve el usuario al abrir la página (ventana normal)."""
    pagina.screenshot(path=DESTINO / nombre, clip={"x": 0, "y": 0, "width": ANCHO_PX,
                      "height": ALTO_VISTA_PX}, type="jpeg", quality=CALIDAD_JPEG)  # fmt: skip
    print("captura:", nombre)


def abrir_bloques(pagina: Page) -> None:
    barra = pagina.locator('[data-testid="stSidebar"]')
    for bloque in ("Detalles técnicos del CPD", "Requisitos del CPD", "Costes", "Filtros"):
        barra.get_by_text(bloque, exact=True).click()
        pagina.wait_for_timeout(400)


def capturar(url: str, canal: str) -> None:
    DESTINO.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        navegador = p.chromium.launch(channel=canal)
        pagina = navegador.new_page(viewport={"width": ANCHO_PX, "height": ALTO_VISTA_PX},
                                    color_scheme="dark", locale="es-ES")  # fmt: skip
        pagina.goto(url)
        esperar_calculo(pagina)
        vista(pagina, "01-portada.jpg")

        # Barra lateral con los cuatro bloques abiertos, en una ventana alta.
        pagina.set_viewport_size({"width": ANCHO_PX, "height": 2000})
        abrir_bloques(pagina)
        barra = pagina.locator('[data-testid="stSidebarContent"]').bounding_box()
        pagina.screenshot(path=DESTINO / "02-barra-lateral.jpg", type="jpeg",
                          quality=CALIDAD_JPEG, clip={**barra, "height": min(barra["height"], 2000)})  # fmt: skip
        print("captura: 02-barra-lateral.jpg")

        # Página entera, sin desplazar: secciones recortadas por su título.
        pagina.set_viewport_size({"width": ANCHO_PX, "height": ALTO_TOTAL_PX})
        esperar_calculo(pagina)
        guardar(pagina, "03-mapa.jpg", "Explora el mapa", "Los mejores municipios")
        pagina.get_by_role("switch", name="Ver CPD reales").check(force=True)
        esperar_calculo(pagina)
        guardar(pagina, "04-mapa-cpd-reales.jpg", "Explora el mapa", "Los mejores municipios")
        pagina.get_by_role("switch", name="Ver CPD reales").uncheck(force=True)

        buscador = pagina.get_by_placeholder("Nombre del municipio")
        buscador.fill(MUNICIPIO_EJEMPLO)
        buscador.press("Enter")
        esperar_calculo(pagina)
        guardar(pagina, "05-ficha.jpg", "Explora el mapa", f"Costes en {MUNICIPIO_EJEMPLO}")
        guardar(pagina, "06-costes.jpg", f"Costes en {MUNICIPIO_EJEMPLO}", "Los mejores municipios")
        guardar(pagina, "07-ranking.jpg", "Los mejores municipios", "Simulador de costes")
        guardar(pagina, "08-simulador.jpg", "Simulador de costes", None)

        # Requisito imposible: el dashboard explica qué filtro relajar.
        pagina.set_viewport_size({"width": ANCHO_PX, "height": ALTO_VISTA_PX})
        deslizador = pagina.get_by_role("slider", name="Renovable mínima de la comunidad (%)")
        deslizador.focus()
        deslizador.press("End")
        esperar_calculo(pagina)
        vista(pagina, "09-sin-candidatos.jpg")
        deslizador.press("Home")
        esperar_calculo(pagina)

        pagina.locator('[data-testid="stSidebar"]').get_by_text("English", exact=True).click()
        esperar_calculo(pagina)
        vista(pagina, "10-ingles.jpg")
        navegador.close()


def main() -> None:
    argumentos = argparse.ArgumentParser(
        description="Capturas del dashboard para la web de documentación."
    )
    argumentos.add_argument("--url", default="http://localhost:8501")
    argumentos.add_argument("--canal", default="msedge", help="msedge o chrome")
    opciones = argumentos.parse_args()
    capturar(opciones.url, opciones.canal)


if __name__ == "__main__":
    main()
