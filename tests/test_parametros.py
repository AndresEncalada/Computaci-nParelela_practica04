import pickle

import pytest

from distribucion.errores import ParametrosInvalidos
from distribucion.parametros import ParametrosEjecucion

VALIDOS = dict(
    dias=23,
    semilla=2026,
    trabajadores=2,
    tamano_lote=10,
    probabilidad_incidente=0.10,
    demora_incidente=20,
)


def crear(**cambios):
    return ParametrosEjecucion(**{**VALIDOS, **cambios})


def test_conserva_los_valores_validos():
    parametros = crear()
    for campo, valor in VALIDOS.items():
        assert getattr(parametros, campo) == valor


@pytest.mark.parametrize(
    "campo, valor",
    [
        ("dias", 1),
        ("semilla", 0),
        ("trabajadores", 1),
        ("tamano_lote", 1),
        ("probabilidad_incidente", 0),
        ("probabilidad_incidente", 1),
        ("demora_incidente", 0),
    ],
)
def test_acepta_los_valores_limite(campo, valor):
    assert getattr(crear(**{campo: valor}), campo) == valor


@pytest.mark.parametrize(
    "campo, valor",
    [
        ("dias", 0),
        ("semilla", -1),
        ("trabajadores", 0),
        ("tamano_lote", 0),
        ("demora_incidente", -1),
        ("probabilidad_incidente", -0.01),
        ("probabilidad_incidente", 1.01),
        ("probabilidad_incidente", float("nan")),
        ("dias", 10.5),
        ("dias", "10"),
        ("dias", True),
        ("probabilidad_incidente", "0.1"),
        ("probabilidad_incidente", True),
    ],
)
def test_rechaza_valores_invalidos_e_indica_el_campo(campo, valor):
    with pytest.raises(ParametrosInvalidos, match=campo):
        crear(**{campo: valor})


def test_es_inmutable():
    with pytest.raises(AttributeError):
        crear().dias = 5


def test_se_puede_serializar_para_enviarlo_a_otro_proceso():
    parametros = crear()
    assert pickle.loads(pickle.dumps(parametros)) == parametros
