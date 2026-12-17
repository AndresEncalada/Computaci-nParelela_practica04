"""Estados de una ejecución, compartidos por el modo secuencial y el multiproceso."""

from enum import Enum


class EstadoEjecucion(Enum):
    PREPARADA = "preparada"
    EN_CURSO = "en curso"
    COMPLETADA = "completada"
    CANCELADA = "cancelada"
    FALLIDA = "fallida"

    @property
    def terminal(self) -> bool:
        return self in (EstadoEjecucion.COMPLETADA, EstadoEjecucion.CANCELADA, EstadoEjecucion.FALLIDA)
