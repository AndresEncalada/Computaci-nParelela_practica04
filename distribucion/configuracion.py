"""Carga y validación del caso de distribución desde su archivo JSON."""

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from distribucion.errores import ConfiguracionInvalida, ParametrosInvalidos
from distribucion.parametros import ParametrosEjecucion


@dataclass(frozen=True)
class Parada:
    """Tramo hasta un cliente, con el rango de viaje en minutos (ambos extremos incluidos)."""

    cliente_id: str
    origen_id: str
    viaje_min: int
    viaje_max: int


@dataclass(frozen=True)
class Ruta:
    """Paradas de un vehículo, en el orden en que las visita."""

    vehiculo_id: str
    paradas: tuple[Parada, ...]


@dataclass(frozen=True)
class ConfiguracionCaso:
    """Datos fijos del caso. Las horas se guardan como minutos desde las 00:00."""

    hora_salida: int
    hora_limite: int
    descarga_min: int
    descarga_max: int
    costo_vehiculo: int
    penalizacion_tardia: int
    meta_jornadas_puntuales: float
    rutas: tuple[Ruta, ...]
    parametros_iniciales: ParametrosEjecucion

    @property
    def entregas_por_jornada(self) -> int:
        return sum(len(ruta.paradas) for ruta in self.rutas)

    @classmethod
    def desde_archivo(cls, archivo: str | Path) -> "ConfiguracionCaso":
        try:
            datos = json.loads(Path(archivo).read_text(encoding="utf-8"))
        except FileNotFoundError as error:
            raise ConfiguracionInvalida(f"No se encontró el archivo {archivo}") from error
        except OSError as error:
            raise ConfiguracionInvalida(f"No se pudo leer el archivo {archivo}: {error}") from error
        except ValueError as error:  # incluye JSON mal formado y texto que no es UTF-8
            raise ConfiguracionInvalida(f"{archivo} no es un JSON válido: {error}") from error
        return cls.desde_dict(datos)

    @classmethod
    def desde_dict(cls, datos: Any) -> "ConfiguracionCaso":
        raiz = _Seccion(datos)
        hora_salida = raiz.hora("hora_salida")
        hora_limite = raiz.hora("hora_limite")
        if hora_limite <= hora_salida:
            raise ConfiguracionInvalida("hora_limite: debe ser posterior a hora_salida")
        descarga_min, descarga_max = raiz.rango("descarga_min_minutos", "descarga_max_minutos")

        return cls(
            hora_salida=hora_salida,
            hora_limite=hora_limite,
            descarga_min=descarga_min,
            descarga_max=descarga_max,
            costo_vehiculo=raiz.entero("costo_vehiculo_usd"),
            penalizacion_tardia=raiz.entero("penalizacion_entrega_tardia_usd"),
            meta_jornadas_puntuales=raiz.proporcion("meta_jornadas_puntuales"),
            rutas=_leer_rutas(raiz),
            parametros_iniciales=_leer_parametros(raiz),
        )


class _Seccion:
    """Objeto del JSON que recuerda su ubicación para dar mensajes de error precisos."""

    def __init__(self, datos: Any, ubicacion: str = "") -> None:
        if not isinstance(datos, dict):
            raise ConfiguracionInvalida(f"{ubicacion or 'raíz'}: debe ser un objeto JSON")
        self._datos = datos
        self._ubicacion = ubicacion

    def error(self, campo: str, mensaje: str) -> ConfiguracionInvalida:
        return ConfiguracionInvalida(f"{self._nombre(campo)}: {mensaje}")

    def valor(self, campo: str) -> Any:
        if campo not in self._datos:
            raise self.error(campo, "falta este campo")
        return self._datos[campo]

    def texto(self, campo: str) -> str:
        valor = self.valor(campo)
        if not isinstance(valor, str) or not valor.strip():
            raise self.error(campo, f"debe ser un texto no vacío, no {valor!r}")
        return valor

    def entero(self, campo: str) -> int:
        valor = self.valor(campo)
        if isinstance(valor, bool) or not isinstance(valor, int) or valor < 0:
            raise self.error(campo, f"debe ser un entero mayor o igual que 0, no {valor!r}")
        return valor

    def rango(self, campo_min: str, campo_max: str) -> tuple[int, int]:
        minimo, maximo = self.entero(campo_min), self.entero(campo_max)
        if minimo > maximo:
            raise self.error(campo_min, f"no puede ser mayor que {campo_max}")
        return minimo, maximo

    def proporcion(self, campo: str) -> float:
        valor = self.valor(campo)
        es_numero = isinstance(valor, (int, float)) and not isinstance(valor, bool)
        if not es_numero or not 0 <= valor <= 1:
            raise self.error(campo, f"debe ser un número entre 0 y 1, no {valor!r}")
        return valor

    def hora(self, campo: str) -> int:
        valor = self.valor(campo)
        if not isinstance(valor, str) or not re.fullmatch(r"([01][0-9]|2[0-3]):[0-5][0-9]", valor):
            raise self.error(campo, f"debe ser una hora HH:MM, no {valor!r}")
        horas, minutos = valor.split(":")
        return int(horas) * 60 + int(minutos)

    def lista(self, campo: str) -> list["_Seccion"]:
        valor = self.valor(campo)
        if not isinstance(valor, list) or not valor:
            raise self.error(campo, "debe ser una lista con al menos un elemento")
        return [_Seccion(v, f"{self._nombre(campo)}[{i}]") for i, v in enumerate(valor)]

    def _nombre(self, campo: str) -> str:
        return f"{self._ubicacion}.{campo}" if self._ubicacion else campo


def _leer_rutas(raiz: _Seccion) -> tuple[Ruta, ...]:
    rutas: list[Ruta] = []
    vehiculos: set[str] = set()
    clientes: set[str] = set()
    for seccion in raiz.lista("rutas"):
        vehiculo_id = seccion.texto("vehiculo_id")
        if vehiculo_id in vehiculos:
            raise seccion.error("vehiculo_id", f"el vehículo {vehiculo_id} está repetido")
        vehiculos.add(vehiculo_id)
        rutas.append(Ruta(vehiculo_id, _leer_paradas(seccion, clientes)))
    return tuple(rutas)


def _leer_paradas(ruta: _Seccion, clientes: set[str]) -> tuple[Parada, ...]:
    """Lee las paradas y agrega sus clientes a ``clientes``, compartido entre rutas."""
    paradas: list[Parada] = []
    for seccion in ruta.lista("paradas"):
        cliente_id = seccion.texto("cliente_id")
        origen_id = seccion.texto("origen_id")
        if cliente_id in clientes:
            raise seccion.error("cliente_id", f"el cliente {cliente_id} está repetido")
        if paradas and origen_id != paradas[-1].cliente_id:
            raise seccion.error("origen_id", f"debe ser {paradas[-1].cliente_id}, la parada anterior")
        clientes.add(cliente_id)
        viaje_min, viaje_max = seccion.rango("viaje_min_minutos", "viaje_max_minutos")
        paradas.append(Parada(cliente_id, origen_id, viaje_min, viaje_max))
    return tuple(paradas)


def _leer_parametros(raiz: _Seccion) -> ParametrosEjecucion:
    valores = {
        "dias": raiz.valor("dias"),
        "semilla": raiz.valor("semilla_base"),
        "trabajadores": raiz.valor("trabajadores"),
        "tamano_lote": raiz.valor("tamano_lote"),
        "probabilidad_incidente": raiz.valor("probabilidad_incidente"),
        "demora_incidente": raiz.valor("demora_incidente_minutos"),
    }
    try:
        return ParametrosEjecucion(**valores)
    except ParametrosInvalidos as error:
        raise ConfiguracionInvalida(f"Parámetros iniciales: {error}") from error
