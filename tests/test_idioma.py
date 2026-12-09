import ast
import re
from pathlib import Path

import pytest

from cpd import idioma
from cpd.formatos import fmt_num
from cpd.traducciones import TRADUCCIONES

RAIZ_SRC = Path(__file__).resolve().parents[1] / "src" / "cpd"
LLAVES = re.compile(r"\{(\w+)\}")


@pytest.fixture(autouse=True)
def _castellano_al_terminar():
    yield
    idioma.establecer(idioma.POR_DEFECTO)


def _textos_traducibles() -> set[str]:
    """Literales pasados a ``t(...)`` en el código del paquete."""
    textos = set()
    for ruta in RAIZ_SRC.rglob("*.py"):
        for nodo in ast.walk(ast.parse(ruta.read_text(encoding="utf-8"))):
            if (
                isinstance(nodo, ast.Call)
                and getattr(nodo.func, "id", getattr(nodo.func, "attr", None)) == "t"
                and nodo.args
                and isinstance(nodo.args[0], ast.Constant)
                and isinstance(nodo.args[0].value, str)
            ):
                textos.add(nodo.args[0].value)
    return textos


def test_por_defecto_el_texto_queda_en_castellano():
    assert idioma.t("Zona") == "Zona"


def test_traduce_al_ingles_y_al_catalan():
    idioma.establecer("en")
    assert idioma.t("Zona") == "Area"
    idioma.establecer("ca")
    assert idioma.t("Zona") == "Zona"
    assert idioma.t("Comunidades") == "Comunitats"


def test_rellena_los_valores_en_el_texto_traducido():
    idioma.establecer("en")
    assert idioma.t("Candidatos (de {total})", total="8,132") == "Candidates (of 8,132)"


def test_un_idioma_desconocido_no_se_acepta():
    with pytest.raises(ValueError):
        idioma.establecer("fr")


def test_todo_texto_traducible_del_codigo_tiene_ingles_y_catalan():
    textos = _textos_traducibles()
    assert len(textos) > 50  # la búsqueda encuentra las llamadas
    faltan = sorted(t for t in textos if t not in TRADUCCIONES)
    assert not faltan, f"Sin traducción: {faltan}"


def test_las_traducciones_tienen_las_mismas_variables_que_el_original():
    for original, traducciones in TRADUCCIONES.items():
        assert set(traducciones) == {"en", "ca"}, original
        for texto in traducciones.values():
            assert set(LLAVES.findall(texto)) == set(LLAVES.findall(original)), original


def test_los_numeros_en_ingles_usan_coma_de_miles_y_punto_decimal():
    assert fmt_num(1234.5, 1) == "1.234,5"
    idioma.establecer("en")
    assert fmt_num(1234.5, 1) == "1,234.5"
    idioma.establecer("ca")
    assert fmt_num(1234.5, 1) == "1.234,5"


@pytest.mark.parametrize(
    ("motivo", "ingles"),
    [
        (
            "menos de 5.000 habitantes en el municipio",
            "fewer than 5,000 inhabitants in the municipality",
        ),
        ("menos de 100.000 habitantes a 50 km", "fewer than 100,000 inhabitants within 50 km"),
        ("fuera de la zona elegida", "outside the chosen area"),
        ("sistema eléctrico extrapeninsular", "off-mainland power system"),
        ("datos incompletos", "incomplete data"),
        ("menos de 50 % de generación renovable", "less than 50 % renewable generation"),
        ("latencia al punto neutro de más de 5 ms", "latency to the internet exchange above 5 ms"),
        ("WUE estimado por encima de 0,5 L/kWh", "estimated WUE above 0.5 L/kWh"),
    ],
)
def test_los_motivos_de_exclusion_se_traducen_con_su_cifra(motivo, ingles):
    idioma.establecer("en")
    assert idioma.traducir_motivo(motivo) == ingles


def test_un_motivo_desconocido_se_deja_tal_cual():
    idioma.establecer("en")
    assert idioma.traducir_motivo("otra cosa") == "otra cosa"


def test_los_textos_que_llegan_a_t_por_variable_tambien_estan_traducidos():
    from cpd import dashboard_mapa, estilo, ficha_costes, mapa, mercado, viabilidad
    from cpd.costes import avisos

    textos = [
        *mapa.ETIQUETA_DIMENSION.values(),
        *mapa.VISTAS_MAPA,
        mapa.TEXTO_EXCLUIDO,
        *mapa.LECTURAS_MERCADO.values(),
        *(i.etiqueta for i in mapa.INDICADORES_CONTEXTO),
        *(i.ayuda for i in mapa.INDICADORES_CONTEXTO),
        mercado.TEXTO_AYUDA,
        *ficha_costes.ETIQUETA_PARTIDA.values(),
        *ficha_costes.ETIQUETA_PRESET.values(),
        *ficha_costes.ETIQUETA_REFRIGERACION.values(),
        *ficha_costes.ETIQUETA_TERRENO.values(),
        avisos.AVISO_CONEXION,
        avisos.AVISO_HIDRICO,
        avisos.AVISO_SISMICO,
        avisos.AVISO_400KV,
        estilo.TITULO_PORTADA,
        estilo.SUBTITULO_PORTADA,
        *[x for s in estilo.SECCIONES for x in (s.titulo, s.subtitulo)],
        dashboard_mapa.TEXTO_CPD_EXISTENTE,
        dashboard_mapa.TEXTO_INTERVALO,
        *dashboard_mapa.OPCIONES_COLOR.values(),
        *[c.descripcion for c in viabilidad.CRITERIOS],
        "Candidatos",
        "Mejor nota",
        "Municipios con CPD",
    ]
    faltan = sorted(t for t in textos if t not in TRADUCCIONES)
    assert not faltan, f"Sin traducción: {faltan}"
