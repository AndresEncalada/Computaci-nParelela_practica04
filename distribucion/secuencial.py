"""Ejecución secuencial: la referencia contra la que se compara el modo multiproceso."""

from distribucion.acumulador import Acumulador, Indicadores
from distribucion.configuracion import ConfiguracionCaso
from distribucion.estado import EstadoEjecucion
from distribucion.parametros import ParametrosEjecucion
from distribucion.simulador import SimuladorJornada


class EjecutorSecuencial:
    """Simula los días 0..N-1 en orden, en bloques cortos.

    No usa hilos ni procesos: la interfaz llama a procesar_bloque() desde su
    temporizador (por ejemplo after() en Tkinter) para no congelarse.
    """

    def __init__(self, caso: ConfiguracionCaso, parametros: ParametrosEjecucion) -> None:
        self._caso = caso
        self._parametros = parametros
        self._simulador = SimuladorJornada(caso, parametros)
        self.acumulador = Acumulador(numero_rutas=len(caso.rutas))
        self.estado = EstadoEjecucion.PREPARADA

    @property
    def dias_completados(self) -> int:
        return self.acumulador.dias

    @property
    def terminado(self) -> bool:
        return self.estado.terminal

    def procesar_bloque(self, tamano: int) -> int:
        """Simula hasta ``tamano`` días más y devuelve cuántos simuló."""
        if tamano < 1:
            raise ValueError("El tamaño del bloque debe ser al menos 1")
        if self.terminado:
            return 0
        self.estado = EstadoEjecucion.EN_CURSO
        inicio = self.dias_completados
        fin = min(inicio + tamano, self._parametros.dias)
        for id_dia in range(inicio, fin):
            self.acumulador.agregar(self._simulador.simular(id_dia))
        if fin == self._parametros.dias:
            self.estado = EstadoEjecucion.COMPLETADA
        return fin - inicio

    def ejecutar_todo(self) -> None:
        """Ejecuta sin pausas; útil fuera de la interfaz (consola y pruebas)."""
        while not self.terminado:
            self.procesar_bloque(self._parametros.dias)

    def cancelar(self) -> None:
        if not self.terminado:
            self.estado = EstadoEjecucion.CANCELADA

    def indicadores(self) -> Indicadores | None:
        return self.acumulador.indicadores(self._caso.meta_jornadas_puntuales)
