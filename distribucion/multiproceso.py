"""Coordinación de la simulación con varios procesos trabajadores.

El proceso principal reparte lotes de días por una cola de tareas, recibe un
acumulador por lote en una cola de resultados y los combina. Todos sus métodos
públicos vuelven enseguida, para que la interfaz los llame desde su temporizador
sin congelarse.
"""

import math
import multiprocessing
import queue
from dataclasses import dataclass, field

from distribucion.acumulador import Acumulador, Indicadores
from distribucion.configuracion import ConfiguracionCaso
from distribucion.estado import EstadoEjecucion
from distribucion.mensajes import ErrorTrabajador, Lote, ResultadoLote, SalidaTrabajador
from distribucion.parametros import ParametrosEjecucion
from distribucion.trabajador import trabajador

ESPERA_CIERRE_PROCESO = 5.0  # segundos que join() espera a un trabajador que ya avisó su salida


@dataclass(frozen=True)
class Progreso:
    """Lo que la interfaz necesita mostrar después de cada sondeo."""

    estado: EstadoEjecucion
    dias_pedidos: int
    dias_completados: int
    lotes_totales: int
    lotes_recibidos: int
    pids: dict[int, int] = field(default_factory=dict)  # id del trabajador -> PID
    trabajadores_activos: int = 0
    mensajes: tuple[str, ...] = ()  # novedades desde el sondeo anterior
    errores: tuple[str, ...] = ()  # todos los errores de la ejecución


class CoordinadorMultiproceso:
    """Administra una ejecución multiproceso de principio a fin.

    Uso desde la interfaz: iniciar() una vez, sondear() periódicamente hasta que
    el estado sea terminal, y cerrar() al salir.
    """

    def __init__(
        self,
        caso: ConfiguracionCaso,
        parametros: ParametrosEjecucion,
        lotes_por_sondeo: int = 1000,
        objetivo=trabajador,
    ) -> None:
        """``objetivo`` es la función de los procesos hijos; solo se cambia en las pruebas."""
        self._caso = caso
        self._parametros = parametros
        self._lotes_por_sondeo = lotes_por_sondeo
        self._objetivo = objetivo
        self.lotes_totales = math.ceil(parametros.dias / parametros.tamano_lote)

        self.estado = EstadoEjecucion.PREPARADA
        self.acumulador = Acumulador(numero_rutas=len(caso.rutas))
        self.lotes_despachados = 0
        self.liberado = False
        self.codigos_salida: dict[int, int | None] = {}
        self._lotes_recibidos: set[int] = set()
        self._salidas: set[int] = set()
        self._errores: list[str] = []
        self._mensajes: list[str] = []
        self._centinelas_enviados = False
        self._procesos: dict[int, multiprocessing.process.BaseProcess] = {}

    # ----- API para la interfaz -----

    def iniciar(self) -> None:
        if self.estado is not EstadoEjecucion.PREPARADA:
            raise RuntimeError("Esta ejecución ya fue iniciada; cree un coordinador nuevo")
        contexto = multiprocessing.get_context("spawn")
        self._tareas = contexto.Queue()
        self._resultados = contexto.Queue()
        self._cancelar = contexto.Event()
        for id_trabajador in range(self._parametros.trabajadores):
            proceso = contexto.Process(
                target=self._objetivo,
                args=(id_trabajador, self._caso, self._parametros,
                      self._tareas, self._resultados, self._cancelar),
                name=f"trabajador-{id_trabajador}",
                daemon=True,  # red de seguridad si el principal muere; el cierre normal usa join()
            )
            proceso.start()
            self._procesos[id_trabajador] = proceso
            self._mensajes.append(f"Trabajador {id_trabajador} iniciado con PID {proceso.pid}")
        self.estado = EstadoEjecucion.EN_CURSO
        self._despachar()

    def sondear(self) -> Progreso:
        """Despacha lotes, lee los resultados disponibles y revisa los trabajadores, sin bloquear."""
        if self.estado is EstadoEjecucion.EN_CURSO:
            self._despachar()
            self._drenar_resultados()
            if self._todos_terminaron():
                self._finalizar()
        return self._progreso()

    def indicadores(self) -> Indicadores | None:
        return self.acumulador.indicadores(self._caso.meta_jornadas_puntuales)

    def cerrar(self) -> None:
        """Libera procesos y colas. Se puede llamar varias veces."""
        if self.estado is EstadoEjecucion.EN_CURSO:
            self._finalizar()
        elif self.estado is not EstadoEjecucion.PREPARADA:
            self._liberar()

    # ----- Pasos internos -----

    def _despachar(self) -> None:
        """Envía hasta lotes_por_sondeo lotes; al acabarlos, un centinela por trabajador."""
        limite = min(self.lotes_despachados + self._lotes_por_sondeo, self.lotes_totales)
        tamano, dias = self._parametros.tamano_lote, self._parametros.dias
        for id_lote in range(self.lotes_despachados, limite):
            inicio = id_lote * tamano
            self._tareas.put(Lote(id_lote, inicio, min(inicio + tamano, dias)))
        self.lotes_despachados = limite
        if self.lotes_despachados == self.lotes_totales:
            self._enviar_centinelas()

    def _enviar_centinelas(self) -> None:
        if not self._centinelas_enviados:
            for _ in self._procesos:
                self._tareas.put(None)
            self._centinelas_enviados = True

    def _drenar_resultados(self) -> None:
        while True:
            try:
                mensaje = self._resultados.get_nowait()
            except queue.Empty:
                return
            self._procesar_mensaje(mensaje)

    def _procesar_mensaje(self, mensaje) -> None:
        if isinstance(mensaje, ResultadoLote):
            self._registrar_lote(mensaje)
        elif isinstance(mensaje, SalidaTrabajador):
            self._salidas.add(mensaje.id_trabajador)
            self._mensajes.append(
                f"Trabajador {mensaje.id_trabajador} terminó ({mensaje.lotes_procesados} lotes)"
            )

    def _registrar_lote(self, resultado: ResultadoLote) -> None:
        if resultado.id_lote in self._lotes_recibidos:
            self._errores.append(f"Lote {resultado.id_lote} recibido dos veces")
            return
        self._lotes_recibidos.add(resultado.id_lote)
        self.acumulador.combinar(resultado.acumulador)

    def _todos_terminaron(self) -> bool:
        return len(self._salidas) == len(self._procesos)

    def _finalizar(self) -> None:
        self._liberar()
        if self.acumulador.dias != self._parametros.dias:
            self._errores.append(
                f"Se esperaban {self._parametros.dias} días y se recibieron {self.acumulador.dias}"
            )
        faltantes = self.lotes_totales - len(self._lotes_recibidos)
        if faltantes:
            self._errores.append(f"Faltan {faltantes} lotes")
        for id_trabajador, codigo in self.codigos_salida.items():
            if codigo != 0:
                self._errores.append(f"Trabajador {id_trabajador} terminó con código {codigo}")
        self.estado = EstadoEjecucion.FALLIDA if self._errores else EstadoEjecucion.COMPLETADA

    def _liberar(self) -> None:
        """Espera a los trabajadores con join() y cierra las colas, en ese orden."""
        if self.liberado:
            return
        for id_trabajador, proceso in self._procesos.items():
            proceso.join(ESPERA_CIERRE_PROCESO)
            self.codigos_salida[id_trabajador] = proceso.exitcode
        # Las tareas sin leer ya no sirven; sin esto, close() podría esperar a que alguien las lea.
        self._tareas.cancel_join_thread()
        for cola in (self._tareas, self._resultados):
            cola.close()
            cola.join_thread()
        self.liberado = True

    def _progreso(self) -> Progreso:
        mensajes, self._mensajes = tuple(self._mensajes), []
        return Progreso(
            estado=self.estado,
            dias_pedidos=self._parametros.dias,
            dias_completados=self.acumulador.dias,
            lotes_totales=self.lotes_totales,
            lotes_recibidos=len(self._lotes_recibidos),
            pids={i: p.pid for i, p in self._procesos.items()},
            trabajadores_activos=sum(p.is_alive() for p in self._procesos.values()),
            mensajes=mensajes,
            errores=tuple(self._errores),
        )
