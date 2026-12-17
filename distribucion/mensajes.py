"""Mensajes entre el proceso principal y los trabajadores.

Solo contienen datos simples y se serializan con pickle al pasar por las colas.
En la cola de tareas, None es el centinela que indica a un trabajador que termine.
"""

from dataclasses import dataclass

from distribucion.acumulador import Acumulador


@dataclass(frozen=True)
class Lote:
    """Tarea: simular los días inicio..fin-1."""

    id_lote: int
    inicio: int
    fin: int

    @property
    def dias(self) -> int:
        return self.fin - self.inicio


@dataclass(frozen=True)
class ResultadoLote:
    """Totales de un lote. completo=False si se canceló a mitad de lote."""

    id_trabajador: int
    id_lote: int
    acumulador: Acumulador
    completo: bool


@dataclass(frozen=True)
class ErrorTrabajador:
    """Excepción ocurrida en un trabajador; detalle contiene el traceback."""

    id_trabajador: int
    id_lote: int | None
    detalle: str


@dataclass(frozen=True)
class SalidaTrabajador:
    """Último mensaje de un trabajador antes de terminar."""

    id_trabajador: int
    lotes_procesados: int
