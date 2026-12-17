import multiprocessing
import time
from pathlib import Path

import pytest

from distribucion.configuracion import ConfiguracionCaso
from distribucion.estado import EstadoEjecucion
from distribucion.multiproceso import CoordinadorMultiproceso
from distribucion.parametros import ParametrosEjecucion
from distribucion.secuencial import EjecutorSecuencial

CASO = ConfiguracionCaso.desde_archivo(Path(__file__).resolve().parent.parent / "caso_distribucion.json")


def parametros(dias, trabajadores=2, tamano_lote=10, probabilidad=0.1):
    return ParametrosEjecucion(
        dias=dias, semilla=2026, trabajadores=trabajadores, tamano_lote=tamano_lote,
        probabilidad_incidente=probabilidad, demora_incidente=20,
    )


def esperar_fin(coordinador, limite=60):
    """Sondea como lo haría la interfaz con su temporizador, hasta que termine."""
    fin = time.monotonic() + limite
    historial = []
    while time.monotonic() < fin:
        progreso = coordinador.sondear()
        historial.append(progreso)
        if progreso.estado.terminal:
            return historial
        time.sleep(0.01)
    coordinador.cerrar()
    pytest.fail("La ejecución multiproceso no terminó a tiempo")


def secuencial(params):
    ejecutor = EjecutorSecuencial(CASO, params)
    ejecutor.ejecutar_todo()
    return ejecutor.acumulador


def test_prueba_3_veintitres_dias_en_lotes_de_diez():
    coordinador = CoordinadorMultiproceso(CASO, parametros(dias=23, tamano_lote=10))
    coordinador.iniciar()
    final = esperar_fin(coordinador)[-1]

    assert final.estado is EstadoEjecucion.COMPLETADA
    assert (final.dias_pedidos, final.dias_completados) == (23, 23)
    assert (final.lotes_totales, final.lotes_recibidos) == (3, 3)  # 10 + 10 + 3
    assert coordinador.acumulador.dias == 23
    assert coordinador.acumulador.entregas == 276
    assert final.errores == ()
    assert coordinador.acumulador == secuencial(parametros(dias=23, tamano_lote=10))


@pytest.mark.parametrize("trabajadores", [1, 2])
def test_da_los_mismos_totales_que_el_secuencial(trabajadores):
    params = parametros(dias=1_000, trabajadores=trabajadores, tamano_lote=100)
    coordinador = CoordinadorMultiproceso(CASO, params)
    coordinador.iniciar()
    esperar_fin(coordinador)

    assert coordinador.estado is EstadoEjecucion.COMPLETADA
    assert coordinador.acumulador == secuencial(params)


def test_muestra_los_pid_y_avanza_por_dias():
    coordinador = CoordinadorMultiproceso(CASO, parametros(dias=2_000, tamano_lote=50))
    coordinador.iniciar()
    historial = esperar_fin(coordinador)

    pids = historial[0].pids
    assert sorted(pids) == [0, 1]
    assert all(isinstance(pid, int) and pid > 0 for pid in pids.values())
    avance = [progreso.dias_completados for progreso in historial]
    assert avance == sorted(avance) and avance[-1] == 2_000


def test_el_ultimo_lote_puede_ser_mas_pequeno_y_un_lote_puede_superar_los_dias():
    coordinador = CoordinadorMultiproceso(CASO, parametros(dias=7, tamano_lote=100))
    coordinador.iniciar()
    final = esperar_fin(coordinador)[-1]
    assert (final.estado, final.dias_completados, final.lotes_totales) == (
        EstadoEjecucion.COMPLETADA, 7, 1,
    )


def test_despacha_los_lotes_de_a_poco():
    coordinador = CoordinadorMultiproceso(CASO, parametros(dias=500, tamano_lote=10), lotes_por_sondeo=5)
    coordinador.iniciar()
    assert coordinador.lotes_despachados == 5
    esperar_fin(coordinador)
    assert coordinador.lotes_despachados == 50


def test_al_terminar_libera_procesos_y_colas():
    coordinador = CoordinadorMultiproceso(CASO, parametros(dias=100))
    coordinador.iniciar()
    esperar_fin(coordinador)

    assert coordinador.liberado
    assert all(codigo == 0 for codigo in coordinador.codigos_salida.values())
    assert multiprocessing.active_children() == []


def test_no_se_puede_iniciar_dos_veces():
    coordinador = CoordinadorMultiproceso(CASO, parametros(dias=10))
    coordinador.iniciar()
    try:
        with pytest.raises(RuntimeError):
            coordinador.iniciar()
    finally:
        coordinador.cerrar()


def test_sondear_antes_de_iniciar_informa_que_esta_preparada():
    progreso = CoordinadorMultiproceso(CASO, parametros(dias=10)).sondear()
    assert (progreso.estado, progreso.dias_completados) == (EstadoEjecucion.PREPARADA, 0)
