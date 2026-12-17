"""Función de entrada de cada proceso trabajador.

Está fuera de las clases porque el contexto spawn la importa por su nombre en el
proceso hijo; así el hijo no recibe objetos del coordinador ni de la interfaz.
"""

import traceback
from multiprocessing.queues import Queue
from multiprocessing.synchronize import Event

from distribucion.acumulador import Acumulador
from distribucion.configuracion import ConfiguracionCaso
from distribucion.mensajes import ErrorTrabajador, Lote, ResultadoLote, SalidaTrabajador
from distribucion.parametros import ParametrosEjecucion
from distribucion.simulador import SimuladorJornada


def trabajador(
    id_trabajador: int,
    caso: ConfiguracionCaso,
    parametros: ParametrosEjecucion,
    tareas: Queue,
    resultados: Queue,
    cancelar: Event,
) -> None:
    """Toma lotes hasta recibir el centinela None y devuelve un acumulador por lote.

    Consulta el evento de cancelación entre jornadas: si está activo, envía lo
    avanzado del lote actual y descarta los lotes siguientes, pero sigue leyendo
    la cola hasta su centinela para no dejar tareas a medias ni quedarse bloqueado.
    Ante una excepción la informa por mensaje y termina.
    """
    simulador = SimuladorJornada(caso, parametros)
    lotes_procesados = 0
    lote: Lote | None = None
    try:
        while (lote := tareas.get()) is not None:
            if cancelar.is_set():
                continue
            acumulador = Acumulador(numero_rutas=len(caso.rutas))
            completo = True
            for id_dia in range(lote.inicio, lote.fin):
                if cancelar.is_set():
                    completo = False
                    break
                acumulador.agregar(simulador.simular(id_dia))
            if acumulador.dias:
                resultados.put(ResultadoLote(id_trabajador, lote.id_lote, acumulador, completo))
            lotes_procesados += completo
    except Exception:
        id_lote = lote.id_lote if lote is not None else None
        resultados.put(ErrorTrabajador(id_trabajador, id_lote, traceback.format_exc()))
    resultados.put(SalidaTrabajador(id_trabajador, lotes_procesados))
