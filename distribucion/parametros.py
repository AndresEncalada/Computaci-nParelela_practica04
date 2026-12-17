"""Parámetros que el usuario puede cambiar en cada ejecución."""

from dataclasses import dataclass

from distribucion.errores import ParametrosInvalidos


@dataclass(frozen=True)
class ParametrosEjecucion:
    """Valores de una ejecución, validados al crearse.

    Es inmutable y solo contiene números, por lo que puede enviarse sin riesgo
    a los procesos trabajadores.
    """

    dias: int
    semilla: int
    trabajadores: int
    tamano_lote: int
    probabilidad_incidente: float
    demora_incidente: int

    def __post_init__(self) -> None:
        self._validar_entero("dias", minimo=1)
        self._validar_entero("semilla", minimo=0)
        self._validar_entero("trabajadores", minimo=1)
        self._validar_entero("tamano_lote", minimo=1)
        self._validar_entero("demora_incidente", minimo=0)
        self._validar_probabilidad("probabilidad_incidente")

    def _validar_entero(self, campo: str, minimo: int) -> None:
        valor = getattr(self, campo)
        # bool es subclase de int: sin esta comprobación, True pasaría como 1.
        if isinstance(valor, bool) or not isinstance(valor, int):
            raise ParametrosInvalidos(f"{campo}: debe ser un número entero, no {valor!r}")
        if valor < minimo:
            raise ParametrosInvalidos(f"{campo}: debe ser mayor o igual que {minimo}, no {valor}")

    def _validar_probabilidad(self, campo: str) -> None:
        valor = getattr(self, campo)
        if isinstance(valor, bool) or not isinstance(valor, (int, float)):
            raise ParametrosInvalidos(f"{campo}: debe ser un número, no {valor!r}")
        # Escrito así, también rechaza NaN.
        if not 0 <= valor <= 1:
            raise ParametrosInvalidos(f"{campo}: debe estar entre 0 y 1, no {valor}")
