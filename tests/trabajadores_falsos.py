"""Funciones de trabajador defectuosas a propósito, para probar al coordinador.

Viven en un módulo propio porque el contexto spawn importa la función por su nombre.
"""

import os
import time

from distribucion.acumulador import Acumulador
from distribucion.mensajes import ResultadoLote, SalidaTrabajador
from distribucion.simulador import SimuladorJornada


def morir_de_golpe(id_trabajador, caso, parametros, tareas, resultados, cancelar):
    tareas.get()
    os._exit(3)  # simula un proceso que cae sin avisar


def salir_sin_confirmar(id_trabajador, caso, parametros, tareas, resultados, cancelar):
    while tareas.get() is not None:
        pass


def colgarse(id_trabajador, caso, parametros, tareas, resultados, cancelar):
    time.sleep(600)  # no consulta el evento ni la cola


def duplicar_lotes(id_trabajador, caso, parametros, tareas, resultados, cancelar):
    simulador = SimuladorJornada(caso, parametros)
    while (lote := tareas.get()) is not None:
        acumulador = Acumulador(numero_rutas=len(caso.rutas))
        for dia in range(lote.inicio, lote.fin):
            acumulador.agregar(simulador.simular(dia))
        resultados.put(ResultadoLote(id_trabajador, lote.id_lote, acumulador, True))
        resultados.put(ResultadoLote(id_trabajador, lote.id_lote, acumulador, True))
    resultados.put(SalidaTrabajador(id_trabajador, 0))
