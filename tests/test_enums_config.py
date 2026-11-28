from pathlib import Path

import pytest

from p3_planificacion_cpd import rutas
from p3_planificacion_cpd.config import NOMBRE_PESOS, cargar_pesos, cargar_yaml
from p3_planificacion_cpd.enums import (
    Dimension,
    PresetTamano,
    Refrigeracion,
    Sentido,
    Terreno,
    Tier,
)

PESOS_VALIDOS = "\n".join(f"{dimension.value}: 1.0" for dimension in Dimension)


def _escribir_pesos(carpeta: Path, contenido: str) -> None:
    (carpeta / f"{NOMBRE_PESOS}.yaml").write_text(contenido, encoding="utf-8")


@pytest.fixture
def config_temporal(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(rutas, "CONFIG", tmp_path)
    return tmp_path


def test_dimension_tiene_las_diez_dimensiones_en_orden():
    assert [dimension.value for dimension in Dimension] == [
        "energia",
        "renovables",
        "agua",
        "clima",
        "conectividad",
        "latencia",
        "sismicidad",
        "logistica",
        "talento",
        "terreno",
    ]


def test_tier_va_de_i_a_iv():
    assert [tier.value for tier in Tier] == ["I", "II", "III", "IV"]


def test_enums_de_cadenas_se_comparan_con_su_valor():
    assert Refrigeracion.AIRE == "aire"
    assert Terreno("alquiler") is Terreno.ALQUILER
    assert PresetTamano("hyperscale") is PresetTamano.HYPERSCALE
    assert Sentido.MENOR_MEJOR == "menor_mejor"


def test_cargar_pesos_devuelve_las_diez_dimensiones_con_el_perfil_cpd_grande():
    pesos = cargar_pesos()

    assert set(pesos) == set(Dimension)
    assert pesos[Dimension.ENERGIA] == 0.18  # perfil «CPD grande» (D152)
    assert abs(sum(pesos.values()) - 1.0) < 1e-9


def test_presets_usan_valores_validos_de_los_enums():
    presets = cargar_yaml("presets")

    assert set(presets) == {preset.value for preset in PresetTamano}
    for datos in presets.values():
        assert Tier(datos["tier"]) in Tier
        assert Refrigeracion(datos["refrigeracion"]) in Refrigeracion
        assert datos["vida_util_anios"] == 15


def test_presets_tienen_los_valores_de_diseno():
    presets = cargar_yaml("presets")

    assert presets["edge"]["potencia_it_mw"] == 1
    assert presets["empresa"]["potencia_it_mw"] == 10
    assert presets["hyperscale"]["potencia_it_mw"] == 100
    assert presets["hyperscale"]["refrigeracion"] == "evaporativa"
    assert presets["edge"]["uso"] == 0.6


def test_cargar_yaml_lanza_error_claro_si_falta_el_fichero(config_temporal: Path):
    with pytest.raises(FileNotFoundError, match="inexistente"):
        cargar_yaml("inexistente")


def test_cargar_yaml_rechaza_una_raiz_que_no_es_un_mapa(config_temporal: Path):
    (config_temporal / "lista.yaml").write_text("- uno\n- dos\n", encoding="utf-8")

    with pytest.raises(ValueError, match="mapa"):
        cargar_yaml("lista")


def test_cargar_pesos_acepta_una_configuracion_valida(config_temporal: Path):
    _escribir_pesos(config_temporal, PESOS_VALIDOS.replace("energia: 1.0", "energia: 2"))

    pesos = cargar_pesos()

    assert pesos[Dimension.ENERGIA] == 2.0
    assert len(pesos) == 10


def test_cargar_pesos_falla_si_falta_una_dimension(config_temporal: Path):
    contenido = "\n".join(
        f"{dimension.value}: 1.0" for dimension in Dimension if dimension is not Dimension.TERRENO
    )
    _escribir_pesos(config_temporal, contenido)

    with pytest.raises(ValueError, match="Faltan dimensiones.*terreno"):
        cargar_pesos()


def test_cargar_pesos_falla_con_peso_negativo(config_temporal: Path):
    _escribir_pesos(config_temporal, PESOS_VALIDOS.replace("agua: 1.0", "agua: -0.5"))

    with pytest.raises(ValueError, match="agua.*≥ 0"):
        cargar_pesos()


def test_cargar_pesos_falla_si_la_suma_no_es_positiva(config_temporal: Path):
    contenido = "\n".join(f"{dimension.value}: 0" for dimension in Dimension)
    _escribir_pesos(config_temporal, contenido)

    with pytest.raises(ValueError, match="suma"):
        cargar_pesos()


def test_cargar_pesos_falla_con_una_dimension_desconocida(config_temporal: Path):
    _escribir_pesos(config_temporal, PESOS_VALIDOS + "\nprecio_suelo: 1.0\n")

    with pytest.raises(ValueError, match="desconocidas.*precio_suelo"):
        cargar_pesos()


def test_cargar_pesos_falla_si_un_peso_no_es_numerico(config_temporal: Path):
    _escribir_pesos(config_temporal, PESOS_VALIDOS.replace("clima: 1.0", "clima: alto"))

    with pytest.raises(ValueError, match="clima.*número"):
        cargar_pesos()
