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


# ----- Cancelación, errores y cierre -----

from dataclasses import replace  # noqa: E402

from tests import trabajadores_falsos  # noqa: E402


def esperar_avance(coordinador, limite=30):
    fin = time.monotonic() + limite
    while time.monotonic() < fin:
        progreso = coordinador.sondear()
        if progreso.dias_completados > 0:
            return progreso
        time.sleep(0.005)
    coordinador.cerrar()
    pytest.fail("No hubo avance")


def sin_procesos_vivos(coordinador):
    return coordinador.liberado and multiprocessing.active_children() == []


def test_cancelar_conserva_las_jornadas_completas_y_cierra_todo():
    params = parametros(dias=2_000_000, tamano_lote=100)
    coordinador = CoordinadorMultiproceso(CASO, params, lotes_por_sondeo=50)
    coordinador.iniciar()
    esperar_avance(coordinador)
    coordinador.cancelar()
    despachados = coordinador.lotes_despachados
    final = esperar_fin(coordinador)[-1]

    assert final.estado is EstadoEjecucion.CANCELADA
    assert 0 < final.dias_completados < params.dias
    assert coordinador.acumulador.entregas == 12 * final.dias_completados
    assert coordinador.lotes_despachados == despachados  # dejó de despachar
    assert final.errores == ()
    assert sin_procesos_vivos(coordinador)
    assert all(codigo == 0 for codigo in coordinador.codigos_salida.values())


def test_cancelar_apenas_iniciada():
    coordinador = CoordinadorMultiproceso(CASO, parametros(dias=1_000_000, tamano_lote=100))
    coordinador.iniciar()
    coordinador.cancelar()
    final = esperar_fin(coordinador)[-1]

    assert final.estado is EstadoEjecucion.CANCELADA
    assert final.dias_completados == coordinador.acumulador.dias
    assert sin_procesos_vivos(coordinador)


def test_error_en_un_trabajador_marca_la_ejecucion_como_fallida():
    caso_roto = replace(CASO, descarga_min=30, descarga_max=20)  # randint fallará en el hijo
    coordinador = CoordinadorMultiproceso(caso_roto, parametros(dias=100))
    coordinador.iniciar()
    final = esperar_fin(coordinador)[-1]

    assert final.estado is EstadoEjecucion.FALLIDA
    assert any("ValueError" in error for error in final.errores)
    assert sin_procesos_vivos(coordinador)


def test_detecta_un_trabajador_que_muere_sin_avisar():
    coordinador = CoordinadorMultiproceso(
        CASO, parametros(dias=100), objetivo=trabajadores_falsos.morir_de_golpe
    )
    coordinador.iniciar()
    final = esperar_fin(coordinador)[-1]

    assert final.estado is EstadoEjecucion.FALLIDA
    assert any("código 3" in error for error in final.errores)
    assert sin_procesos_vivos(coordinador)


def test_detecta_un_trabajador_que_sale_sin_confirmar():
    coordinador = CoordinadorMultiproceso(
        CASO, parametros(dias=100), objetivo=trabajadores_falsos.salir_sin_confirmar
    )
    coordinador.iniciar()
    final = esperar_fin(coordinador)[-1]

    assert final.estado is EstadoEjecucion.FALLIDA
    assert any("sin confirmar" in error for error in final.errores)


def test_detecta_lotes_duplicados():
    coordinador = CoordinadorMultiproceso(
        CASO, parametros(dias=30, trabajadores=1), objetivo=trabajadores_falsos.duplicar_lotes
    )
    coordinador.iniciar()
    final = esperar_fin(coordinador)[-1]

    assert final.estado is EstadoEjecucion.FALLIDA
    assert any("dos veces" in error for error in final.errores)
    assert final.dias_completados == 30  # los duplicados no se suman


def test_cerrar_con_trabajadores_activos_los_detiene_sin_terminate():
    coordinador = CoordinadorMultiproceso(CASO, parametros(dias=5_000_000, tamano_lote=100))
    coordinador.iniciar()
    esperar_avance(coordinador)
    coordinador.cerrar()

    assert coordinador.estado is EstadoEjecucion.CANCELADA
    assert all(codigo == 0 for codigo in coordinador.codigos_salida.values())
    assert sin_procesos_vivos(coordinador)


def test_cerrar_fuerza_la_salida_de_un_trabajador_colgado():
    coordinador = CoordinadorMultiproceso(
        CASO, parametros(dias=100), objetivo=trabajadores_falsos.colgarse
    )
    coordinador.iniciar()
    inicio = time.monotonic()
    coordinador.cerrar(espera=1.0)

    assert time.monotonic() - inicio < 10
    assert coordinador.estado is EstadoEjecucion.FALLIDA
    assert any("forzada" in error for error in coordinador.sondear().errores)
    assert sin_procesos_vivos(coordinador)


def test_cerrar_varias_veces_o_sin_iniciar_no_falla():
    CoordinadorMultiproceso(CASO, parametros(dias=10)).cerrar()
    coordinador = CoordinadorMultiproceso(CASO, parametros(dias=10))
    coordinador.iniciar()
    esperar_fin(coordinador)
    coordinador.cerrar()
    coordinador.cerrar()
    assert coordinador.estado is EstadoEjecucion.COMPLETADA
