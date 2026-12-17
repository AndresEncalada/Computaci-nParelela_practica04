"""El trabajador se prueba aquí dentro del mismo proceso, con colas del contexto spawn."""

import multiprocessing
from dataclasses import replace
from pathlib import Path

from distribucion.acumulador import Acumulador
from distribucion.configuracion import ConfiguracionCaso
from distribucion.mensajes import ErrorTrabajador, Lote, ResultadoLote, SalidaTrabajador
from distribucion.parametros import ParametrosEjecucion
from distribucion.simulador import SimuladorJornada
from distribucion.trabajador import trabajador

CASO = ConfiguracionCaso.desde_archivo(Path(__file__).resolve().parent.parent / "caso_distribucion.json")
PARAMETROS = ParametrosEjecucion(
    dias=30, semilla=2026, trabajadores=1, tamano_lote=10,
    probabilidad_incidente=0.1, demora_incidente=20,
)
CTX = multiprocessing.get_context("spawn")


def ejecutar(tareas, caso=CASO, cancelar_antes=False):
    cola_tareas, cola_resultados, cancelar = CTX.Queue(), CTX.Queue(), CTX.Event()
    for tarea in tareas:
        cola_tareas.put(tarea)
    if cancelar_antes:
        cancelar.set()
    trabajador(7, caso, PARAMETROS, cola_tareas, cola_resultados, cancelar)

    mensajes = []
    while not mensajes or not isinstance(mensajes[-1], SalidaTrabajador):
        mensajes.append(cola_resultados.get(timeout=5))
    return mensajes


def esperado(inicio, fin):
    acumulador = Acumulador(numero_rutas=2)
    simulador = SimuladorJornada(CASO, PARAMETROS)
    for dia in range(inicio, fin):
        acumulador.agregar(simulador.simular(dia))
    return acumulador


def test_procesa_lotes_hasta_el_centinela_y_confirma_su_salida():
    mensajes = ejecutar([Lote(0, 0, 10), Lote(1, 10, 13), None])

    assert mensajes == [
        ResultadoLote(7, 0, esperado(0, 10), completo=True),
        ResultadoLote(7, 1, esperado(10, 13), completo=True),
        SalidaTrabajador(7, lotes_procesados=2),
    ]


def test_cancelado_descarta_los_lotes_pendientes_sin_quedarse_esperando():
    mensajes = ejecutar([Lote(0, 0, 10), Lote(1, 10, 20), None], cancelar_antes=True)
    assert mensajes == [SalidaTrabajador(7, lotes_procesados=0)]


def test_un_error_se_informa_por_mensaje_y_termina_el_trabajador():
    caso_roto = replace(CASO, descarga_min=30, descarga_max=20)  # randint fallará
    mensajes = ejecutar([Lote(4, 40, 50), Lote(5, 50, 60), None], caso=caso_roto)

    assert len(mensajes) == 2
    error, salida = mensajes
    assert isinstance(error, ErrorTrabajador)
    assert (error.id_trabajador, error.id_lote) == (7, 4)
    assert "ValueError" in error.detalle
    assert salida == SalidaTrabajador(7, lotes_procesados=0)
