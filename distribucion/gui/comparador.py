"""Registro y comparación de ejecuciones secuenciales y multiproceso."""

from dataclasses import dataclass, field
import math

from distribucion.acumulador import Indicadores
from distribucion.estado import EstadoEjecucion
from distribucion.parametros import ParametrosEjecucion

TOLERANCIA_MEDIA = 1e-9


@dataclass(frozen=True)
class RegistroEjecucion:
    """Resumen inmutable de una ejecución finalizada (completada, cancelada o fallida)."""

    modo: str  # "secuencial" | "multiproceso"
    parametros: ParametrosEjecucion
    estado: EstadoEjecucion
    dias_completados: int
    segundos: float
    indicadores: Indicadores | None
    pids: dict[int, int] = field(default_factory=dict)
    errores: tuple[str, ...] = ()

    @property
    def es_valido_para_analisis(self) -> bool:
        """Solo las ejecuciones completadas pueden usarse para evaluar la meta o el aceleramiento."""
        return self.estado is EstadoEjecucion.COMPLETADA and self.indicadores is not None

    @property
    def clave_equivalencia(self) -> tuple[int, int, float, int]:
        """Parámetros que determinan si dos ejecuciones simulan exactamente los mismos escenarios."""
        return (
            self.parametros.dias,
            self.parametros.semilla,
            self.parametros.probabilidad_incidente,
            self.parametros.demora_incidente,
        )


@dataclass(frozen=True)
class ComparacionResultados:
    """Comparación de rendimiento y equivalencia entre una ejecución secuencial y una multiproceso."""

    secuencial: RegistroEjecucion
    multiproceso: RegistroEjecucion
    aceleramiento: float | None
    eficiencia: float | None
    rendimiento_secuencial: float | None
    rendimiento_multiproceso: float | None
    equivalentes: bool


class ComparadorEjecuciones:
    """Conserva el último resultado secuencial y el último paralelo para compararlos."""

    def __init__(self) -> None:
        self.ultimo_secuencial: RegistroEjecucion | None = None
        self.ultimo_multiproceso: RegistroEjecucion | None = None
        self.historial: list[RegistroEjecucion] = []

    def registrar(self, registro: RegistroEjecucion) -> None:
        self.historial.append(registro)
        if not registro.es_valido_para_analisis:
            return
        if registro.modo == "secuencial":
            self.ultimo_secuencial = registro
        elif registro.modo == "multiproceso":
            self.ultimo_multiproceso = registro

    def comparar(self) -> ComparacionResultados | None:
        """Compara el último secuencial y el último multiproceso si son de configuración equivalente."""
        sec = self.ultimo_secuencial
        par = self.ultimo_multiproceso
        if sec is None or par is None:
            return None
        if sec.clave_equivalencia != par.clave_equivalencia:
            return None

        aceleramiento = sec.segundos / par.segundos if par.segundos > 0 else None
        eficiencia = (
            aceleramiento / par.parametros.trabajadores
            if aceleramiento is not None and par.parametros.trabajadores > 0
            else None
        )
        rend_sec = sec.dias_completados / sec.segundos if sec.segundos > 0 else None
        rend_par = par.dias_completados / par.segundos if par.segundos > 0 else None
        equivalentes = _indicadores_equivalentes(sec.indicadores, par.indicadores)

        return ComparacionResultados(
            secuencial=sec,
            multiproceso=par,
            aceleramiento=aceleramiento,
            eficiencia=eficiencia,
            rendimiento_secuencial=rend_sec,
            rendimiento_multiproceso=rend_par,
            equivalentes=equivalentes,
        )


def _indicadores_equivalentes(a: Indicadores | None, b: Indicadores | None) -> bool:
    if a is None or b is None:
        return False
    return (
        a.dias == b.dias
        and a.tardias_por_ruta == b.tardias_por_ruta
        and a.cumple_meta == b.cumple_meta
        and math.isclose(a.entregas_puntuales_pct, b.entregas_puntuales_pct, abs_tol=TOLERANCIA_MEDIA)
        and math.isclose(a.jornadas_completas_pct, b.jornadas_completas_pct, abs_tol=TOLERANCIA_MEDIA)
        and math.isclose(a.retraso_promedio, b.retraso_promedio, abs_tol=TOLERANCIA_MEDIA)
        and math.isclose(a.costo_promedio, b.costo_promedio, abs_tol=TOLERANCIA_MEDIA)
        and len(a.puntual_por_ruta_pct) == len(b.puntual_por_ruta_pct)
        and all(
            math.isclose(x, y, abs_tol=TOLERANCIA_MEDIA)
            for x, y in zip(a.puntual_por_ruta_pct, b.puntual_por_ruta_pct)
        )
    )
