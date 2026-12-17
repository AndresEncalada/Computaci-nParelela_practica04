"""Simulación de una jornada completa de reparto."""

import random
from dataclasses import dataclass
from typing import Callable, Protocol

from distribucion.configuracion import ConfiguracionCaso
from distribucion.parametros import ParametrosEjecucion


class Generador(Protocol):
    """Lo que el simulador usa de random.Random; permite controlar los valores en las pruebas."""

    def randint(self, a: int, b: int) -> int: ...

    def random(self) -> float: ...


@dataclass(frozen=True, slots=True)
class ResultadoJornada:
    """Lo ocurrido en un día. Las horas están en minutos desde las 00:00."""

    id_dia: int
    horas_entrega: tuple[tuple[int, ...], ...]  # por ruta, en el orden de sus paradas
    tardias_por_ruta: tuple[int, ...]
    retraso_total: int  # minutos; las entregas puntuales cuentan 0
    costo: int  # USD

    @property
    def tardias(self) -> int:
        return sum(self.tardias_por_ruta)

    @property
    def puntuales(self) -> int:
        return sum(len(horas) for horas in self.horas_entrega) - self.tardias

    @property
    def completa(self) -> bool:
        """True si todas las entregas del día fueron puntuales."""
        return self.tardias == 0


class SimuladorJornada:
    """Simula días independientes; cada uno usa su propio generador.

    La semilla de un día es semilla_base + id_dia, sin importar qué proceso, lote
    u orden lo ejecute: así el modo secuencial y el multiproceso dan lo mismo.
    """

    def __init__(
        self,
        caso: ConfiguracionCaso,
        parametros: ParametrosEjecucion,
        crear_generador: Callable[[int], Generador] = random.Random,
    ) -> None:
        self._caso = caso
        self._parametros = parametros
        self._crear_generador = crear_generador

    def simular(self, id_dia: int) -> ResultadoJornada:
        caso = self._caso
        probabilidad = self._parametros.probabilidad_incidente
        demora = self._parametros.demora_incidente
        generador = self._crear_generador(self._parametros.semilla + id_dia)

        horas_por_ruta = []
        tardias_por_ruta = []
        retraso_total = 0
        for ruta in caso.rutas:
            reloj = caso.hora_salida
            horas = []
            tardias = 0
            for parada in ruta.paradas:
                # Siempre los tres sorteos y en este orden, aunque la probabilidad sea 0 o 1,
                # para que la secuencia de números no dependa de los parámetros.
                viaje = generador.randint(parada.viaje_min, parada.viaje_max)
                hay_incidente = generador.random() < probabilidad
                descarga = generador.randint(caso.descarga_min, caso.descarga_max)

                reloj += viaje + (demora if hay_incidente else 0) + descarga
                horas.append(reloj)
                if reloj > caso.hora_limite:
                    tardias += 1
                    retraso_total += reloj - caso.hora_limite
            horas_por_ruta.append(tuple(horas))
            tardias_por_ruta.append(tardias)

        total_tardias = sum(tardias_por_ruta)
        return ResultadoJornada(
            id_dia=id_dia,
            horas_entrega=tuple(horas_por_ruta),
            tardias_por_ruta=tuple(tardias_por_ruta),
            retraso_total=retraso_total,
            costo=caso.costo_vehiculo * len(caso.rutas) + caso.penalizacion_tardia * total_tardias,
        )
