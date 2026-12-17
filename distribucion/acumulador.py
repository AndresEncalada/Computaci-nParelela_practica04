"""Sumas de varias jornadas y cálculo de los indicadores de la sección 5."""

from dataclasses import dataclass, field
from fractions import Fraction

from distribucion.simulador import ResultadoJornada


@dataclass(frozen=True)
class Indicadores:
    """Indicadores de las jornadas completadas. Los porcentajes van de 0 a 100."""

    dias: int
    entregas_puntuales_pct: float
    jornadas_completas_pct: float
    retraso_promedio: float  # minutos por entrega
    costo_promedio: float  # USD por día
    puntual_por_ruta_pct: tuple[float, ...]
    tardias_por_ruta: tuple[int, ...]
    cumple_meta: bool


@dataclass
class Acumulador:
    """Totales enteros de un conjunto de jornadas.

    Solo guarda enteros: así un trabajador puede devolver el de su lote, el
    proceso principal los combina en cualquier orden y los totales coinciden
    exactamente con los del modo secuencial.
    """

    numero_rutas: int
    dias: int = 0
    entregas: int = 0
    tardias: int = 0
    jornadas_completas: int = 0
    retraso_total: int = 0
    costo_total: int = 0
    tardias_por_ruta: list[int] = field(default_factory=list)
    entregas_por_ruta: list[int] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not self.tardias_por_ruta:
            self.tardias_por_ruta = [0] * self.numero_rutas
            self.entregas_por_ruta = [0] * self.numero_rutas

    @property
    def puntuales(self) -> int:
        return self.entregas - self.tardias

    def agregar(self, jornada: ResultadoJornada) -> None:
        self.dias += 1
        self.tardias += jornada.tardias
        self.jornadas_completas += jornada.completa
        self.retraso_total += jornada.retraso_total
        self.costo_total += jornada.costo
        for i, (horas, tardias) in enumerate(zip(jornada.horas_entrega, jornada.tardias_por_ruta)):
            self.entregas_por_ruta[i] += len(horas)
            self.entregas += len(horas)
            self.tardias_por_ruta[i] += tardias

    def combinar(self, otro: "Acumulador") -> None:
        if otro.numero_rutas != self.numero_rutas:
            raise ValueError("No se pueden combinar acumuladores con distinta cantidad de rutas")
        self.dias += otro.dias
        self.entregas += otro.entregas
        self.tardias += otro.tardias
        self.jornadas_completas += otro.jornadas_completas
        self.retraso_total += otro.retraso_total
        self.costo_total += otro.costo_total
        for i in range(self.numero_rutas):
            self.tardias_por_ruta[i] += otro.tardias_por_ruta[i]
            self.entregas_por_ruta[i] += otro.entregas_por_ruta[i]

    def indicadores(self, meta: float) -> Indicadores | None:
        """Calcula los indicadores; devuelve None («sin datos») si no hay días completados."""
        if self.dias == 0:
            return None
        jornadas_completas_pct = 100 * self.jornadas_completas / self.dias
        return Indicadores(
            dias=self.dias,
            entregas_puntuales_pct=100 * self.puntuales / self.entregas,
            jornadas_completas_pct=jornadas_completas_pct,
            retraso_promedio=self.retraso_total / self.entregas,
            costo_promedio=self.costo_total / self.dias,
            puntual_por_ruta_pct=tuple(
                100 * (entregas - tardias) / entregas
                for entregas, tardias in zip(self.entregas_por_ruta, self.tardias_por_ruta)
            ),
            tardias_por_ruta=tuple(self.tardias_por_ruta),
            # Fracción exacta: 19 de 20 cumple una meta de 0.95 sin errores de punto flotante.
            cumple_meta=self.jornadas_completas >= Fraction(str(meta)) * self.dias,
        )
