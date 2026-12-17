from pathlib import Path

import pytest

from distribucion.acumulador import Acumulador
from distribucion.configuracion import ConfiguracionCaso
from distribucion.estado import EstadoEjecucion
from distribucion.parametros import ParametrosEjecucion
from distribucion.secuencial import EjecutorSecuencial
from distribucion.simulador import SimuladorJornada

CASO = ConfiguracionCaso.desde_archivo(Path(__file__).resolve().parent.parent / "caso_distribucion.json")


def parametros(dias):
    return ParametrosEjecucion(
        dias=dias, semilla=2026, trabajadores=1, tamano_lote=10,
        probabilidad_incidente=0.1, demora_incidente=20,
    )


def test_procesa_por_bloques_hasta_completar():
    ejecutor = EjecutorSecuencial(CASO, parametros(dias=23))
    assert ejecutor.estado is EstadoEjecucion.PREPARADA

    assert ejecutor.procesar_bloque(10) == 10
    assert (ejecutor.dias_completados, ejecutor.estado) == (10, EstadoEjecucion.EN_CURSO)
    assert ejecutor.procesar_bloque(10) == 10
    assert ejecutor.procesar_bloque(10) == 3  # el último bloque es más corto
    assert (ejecutor.dias_completados, ejecutor.estado) == (23, EstadoEjecucion.COMPLETADA)
    assert ejecutor.terminado
    assert ejecutor.procesar_bloque(10) == 0


def test_da_lo_mismo_que_simular_cada_dia():
    ejecutor = EjecutorSecuencial(CASO, parametros(dias=50))
    ejecutor.ejecutar_todo()

    esperado = Acumulador(numero_rutas=2)
    simulador = SimuladorJornada(CASO, parametros(dias=50))
    for dia in range(50):
        esperado.agregar(simulador.simular(dia))

    assert ejecutor.acumulador == esperado
    assert ejecutor.acumulador.entregas == 600


def test_cancelar_conserva_los_dias_completados():
    ejecutor = EjecutorSecuencial(CASO, parametros(dias=100))
    ejecutor.procesar_bloque(30)
    ejecutor.cancelar()

    assert ejecutor.estado is EstadoEjecucion.CANCELADA
    assert ejecutor.terminado
    assert ejecutor.procesar_bloque(10) == 0
    assert ejecutor.dias_completados == ejecutor.acumulador.dias == 30


def test_cancelar_una_ejecucion_terminada_no_cambia_su_estado():
    ejecutor = EjecutorSecuencial(CASO, parametros(dias=5))
    ejecutor.ejecutar_todo()
    ejecutor.cancelar()
    assert ejecutor.estado is EstadoEjecucion.COMPLETADA


def test_indicadores_solo_con_dias_completados():
    ejecutor = EjecutorSecuencial(CASO, parametros(dias=10))
    assert ejecutor.indicadores() is None
    ejecutor.ejecutar_todo()
    assert ejecutor.indicadores().dias == 10


@pytest.mark.parametrize("tamano", [0, -1])
def test_rechaza_bloques_vacios(tamano):
    with pytest.raises(ValueError):
        EjecutorSecuencial(CASO, parametros(dias=5)).procesar_bloque(tamano)
