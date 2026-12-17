import copy
import json
import pickle
from pathlib import Path

import pytest

from distribucion.configuracion import ConfiguracionCaso
from distribucion.errores import ConfiguracionInvalida

RUTA_CASO = Path(__file__).resolve().parent.parent / "caso_distribucion.json"


@pytest.fixture
def datos():
    return json.loads(RUTA_CASO.read_text(encoding="utf-8"))


def test_carga_el_caso_original():
    caso = ConfiguracionCaso.desde_archivo(RUTA_CASO)

    assert (caso.hora_salida, caso.hora_limite) == (480, 720)
    assert (caso.descarga_min, caso.descarga_max) == (10, 20)
    assert (caso.costo_vehiculo, caso.penalizacion_tardia) == (60, 15)
    assert caso.meta_jornadas_puntuales == 0.95
    assert caso.entregas_por_jornada == 12
    assert [ruta.vehiculo_id for ruta in caso.rutas] == ["V1", "V2"]
    assert [parada.cliente_id for parada in caso.rutas[1].paradas] == [
        "R07", "R08", "R09", "R10", "R11", "R12",
    ]
    primera = caso.rutas[1].paradas[0]
    assert (primera.origen_id, primera.viaje_min, primera.viaje_max) == ("DEP", 20, 30)


def test_entrega_los_parametros_iniciales_del_archivo():
    iniciales = ConfiguracionCaso.desde_archivo(RUTA_CASO).parametros_iniciales

    assert (iniciales.dias, iniciales.semilla) == (10_000, 2026)
    assert (iniciales.trabajadores, iniciales.tamano_lote) == (2, 100)
    assert (iniciales.probabilidad_incidente, iniciales.demora_incidente) == (0.1, 20)


def test_se_puede_serializar_para_enviarla_a_otro_proceso(datos):
    caso = ConfiguracionCaso.desde_dict(datos)
    assert pickle.loads(pickle.dumps(caso)) == caso


def test_archivo_ausente(tmp_path):
    with pytest.raises(ConfiguracionInvalida, match="No se encontró"):
        ConfiguracionCaso.desde_archivo(tmp_path / "no_existe.json")


@pytest.mark.parametrize("contenido", [b"{ esto no es json", b"", b"\xff\xfe\xfa"])
def test_archivo_que_no_es_json_valido(tmp_path, contenido):
    archivo = tmp_path / "caso.json"
    archivo.write_bytes(contenido)
    with pytest.raises(ConfiguracionInvalida, match="JSON"):
        ConfiguracionCaso.desde_archivo(archivo)


@pytest.mark.parametrize(
    "campo",
    [
        "hora_salida", "hora_limite", "descarga_min_minutos", "descarga_max_minutos",
        "probabilidad_incidente", "demora_incidente_minutos", "costo_vehiculo_usd",
        "penalizacion_entrega_tardia_usd", "meta_jornadas_puntuales", "dias",
        "semilla_base", "trabajadores", "tamano_lote", "rutas",
    ],
)
def test_campo_general_faltante(datos, campo):
    del datos[campo]
    with pytest.raises(ConfiguracionInvalida, match=campo):
        ConfiguracionCaso.desde_dict(datos)


@pytest.mark.parametrize(
    "campo", ["cliente_id", "origen_id", "viaje_min_minutos", "viaje_max_minutos"]
)
def test_campo_de_parada_faltante_indica_su_ubicacion(datos, campo):
    del datos["rutas"][1]["paradas"][2][campo]
    with pytest.raises(ConfiguracionInvalida, match=rf"rutas\[1\]\.paradas\[2\]\.{campo}"):
        ConfiguracionCaso.desde_dict(datos)


@pytest.mark.parametrize(
    "campo, valor",
    [
        ("hora_salida", "8 am"),
        ("hora_salida", "25:00"),
        ("hora_salida", 480),
        ("hora_limite", "07:59"),
        ("descarga_min_minutos", 21),
        ("descarga_min_minutos", -1),
        ("descarga_max_minutos", 20.5),
        ("costo_vehiculo_usd", -1),
        ("penalizacion_entrega_tardia_usd", "15"),
        ("meta_jornadas_puntuales", 1.5),
        ("probabilidad_incidente", 2),
        ("dias", 0),
        ("rutas", []),
        ("rutas", "V1"),
    ],
)
def test_valor_general_invalido(datos, campo, valor):
    datos[campo] = valor
    with pytest.raises(ConfiguracionInvalida):
        ConfiguracionCaso.desde_dict(datos)


def test_la_raiz_debe_ser_un_objeto():
    with pytest.raises(ConfiguracionInvalida, match="objeto"):
        ConfiguracionCaso.desde_dict([])


def _rango_invertido(rutas):
    rutas[0]["paradas"][0]["viaje_min_minutos"] = 26


def _sin_paradas(rutas):
    rutas[0]["paradas"] = []


def _tramos_desconectados(rutas):
    rutas[0]["paradas"][1]["origen_id"] = "R05"


def _cliente_repetido(rutas):
    rutas[0]["paradas"][5]["cliente_id"] = "R01"


def _vehiculo_repetido(rutas):
    rutas[1] = copy.deepcopy(rutas[0])


@pytest.mark.parametrize(
    "alterar, mensaje",
    [
        (_rango_invertido, "viaje_min_minutos"),
        (_sin_paradas, "paradas"),
        (_tramos_desconectados, "origen_id"),
        (_cliente_repetido, "R01"),
        (_vehiculo_repetido, "V1"),
    ],
)
def test_rutas_incoherentes(datos, alterar, mensaje):
    alterar(datos["rutas"])
    with pytest.raises(ConfiguracionInvalida, match=mensaje):
        ConfiguracionCaso.desde_dict(datos)
