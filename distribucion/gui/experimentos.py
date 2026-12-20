"""Planificación de las 18 ejecuciones experimentales (sección 8) y exportación a CSV."""

from collections.abc import Sequence
import csv
from dataclasses import dataclass
import os
from pathlib import Path
import platform
import sys

from distribucion.gui.comparador import RegistroEjecucion
from distribucion.parametros import ParametrosEjecucion

TAMANOS_EXPERIMENTO = (10_000, 100_000)
REPETICIONES_POR_MODO = 3
SEMILLA_EXPERIMENTO = 2026
LOTE_EXPERIMENTO = 100
PROBABILIDAD_EXPERIMENTO = 0.10
DEMORA_EXPERIMENTO = 20

COLUMNAS_CSV = (
    "tamano",
    "modo",
    "trabajadores",
    "lote",
    "semilla",
    "probabilidad",
    "demora",
    "repeticion",
    "dias_completados",
    "segundos",
    "estado",
    "entregas_puntuales_pct",
    "jornadas_puntuales_pct",
    "retraso_promedio_min",
    "costo_promedio_usd",
    "v1_puntuales_pct",
    "v1_tardias",
    "v2_puntuales_pct",
    "v2_tardias",
    "cumple_meta_95",
)

_PREFIJOS_FORMULA = ("=", "+", "-", "@", "\t", "\r")
SIN_DATOS = "sin datos"


@dataclass(frozen=True)
class EspecificacionExperimento:
    """Una de las 18 ejecuciones requeridas en la sección 8."""

    tamano: int
    modo: str  # "secuencial" | "multiproceso"
    trabajadores: int
    lote: int
    semilla: int
    probabilidad: float
    demora: int
    repeticion: int

    def a_parametros(self) -> ParametrosEjecucion:
        return ParametrosEjecucion(
            dias=self.tamano,
            semilla=self.semilla,
            trabajadores=max(1, self.trabajadores),
            tamano_lote=self.lote,
            probabilidad_incidente=self.probabilidad,
            demora_incidente=self.demora,
        )


@dataclass(frozen=True)
class FilaExperimento:
    """Registro individual serializable a una fila del CSV de resultados."""

    tamano: int
    modo: str
    trabajadores: int
    lote: int
    semilla: int
    probabilidad: float
    demora: int
    repeticion: int
    dias_completados: int
    segundos: float
    estado: str
    entregas_puntuales_pct: str
    jornadas_puntuales_pct: str
    retraso_promedio_min: str
    costo_promedio_usd: str
    v1_puntuales_pct: str
    v1_tardias: str
    v2_puntuales_pct: str
    v2_tardias: str
    cumple_meta_95: str

    def a_dict(self) -> dict[str, object]:
        return {
            "tamano": self.tamano,
            "modo": _sanitizar_celda(self.modo),
            "trabajadores": self.trabajadores,
            "lote": self.lote,
            "semilla": self.semilla,
            "probabilidad": f"{self.probabilidad:.2f}",
            "demora": self.demora,
            "repeticion": self.repeticion,
            "dias_completados": self.dias_completados,
            "segundos": f"{self.segundos:.6f}",
            "estado": _sanitizar_celda(self.estado),
            "entregas_puntuales_pct": self.entregas_puntuales_pct,
            "jornadas_puntuales_pct": self.jornadas_puntuales_pct,
            "retraso_promedio_min": self.retraso_promedio_min,
            "costo_promedio_usd": self.costo_promedio_usd,
            "v1_puntuales_pct": self.v1_puntuales_pct,
            "v1_tardias": self.v1_tardias,
            "v2_puntuales_pct": self.v2_puntuales_pct,
            "v2_tardias": self.v2_tardias,
            "cumple_meta_95": _sanitizar_celda(self.cumple_meta_95),
        }


def generar_plan_experimentos() -> list[EspecificacionExperimento]:
    """Devuelve exactamente las 18 ejecuciones exigidas por la sección 8."""
    plan: list[EspecificacionExperimento] = []
    configuraciones_modo = (
        ("secuencial", 1),
        ("multiproceso", 1),
        ("multiproceso", 2),
    )
    for tamano in TAMANOS_EXPERIMENTO:
        for modo, trabajadores in configuraciones_modo:
            for repeticion in range(1, REPETICIONES_POR_MODO + 1):
                plan.append(
                    EspecificacionExperimento(
                        tamano=tamano,
                        modo=modo,
                        trabajadores=trabajadores,
                        lote=LOTE_EXPERIMENTO,
                        semilla=SEMILLA_EXPERIMENTO,
                        probabilidad=PROBABILIDAD_EXPERIMENTO,
                        demora=DEMORA_EXPERIMENTO,
                        repeticion=repeticion,
                    )
                )
    return plan


def construir_fila(
    especificacion: EspecificacionExperimento,
    registro: RegistroEjecucion,
) -> FilaExperimento:
    """Convierte el resultado de una ejecución en una fila del CSV."""
    ind = registro.indicadores
    if ind is None:
        return FilaExperimento(
            tamano=especificacion.tamano,
            modo=especificacion.modo,
            trabajadores=especificacion.trabajadores,
            lote=especificacion.lote,
            semilla=especificacion.semilla,
            probabilidad=especificacion.probabilidad,
            demora=especificacion.demora,
            repeticion=especificacion.repeticion,
            dias_completados=registro.dias_completados,
            segundos=registro.segundos,
            estado=registro.estado.value,
            entregas_puntuales_pct=SIN_DATOS,
            jornadas_puntuales_pct=SIN_DATOS,
            retraso_promedio_min=SIN_DATOS,
            costo_promedio_usd=SIN_DATOS,
            v1_puntuales_pct=SIN_DATOS,
            v1_tardias=SIN_DATOS,
            v2_puntuales_pct=SIN_DATOS,
            v2_tardias=SIN_DATOS,
            cumple_meta_95=SIN_DATOS,
        )

    v1_pct = f"{ind.puntual_por_ruta_pct[0]:.6f}" if len(ind.puntual_por_ruta_pct) > 0 else SIN_DATOS
    v1_tardias = str(ind.tardias_por_ruta[0]) if len(ind.tardias_por_ruta) > 0 else SIN_DATOS
    v2_pct = f"{ind.puntual_por_ruta_pct[1]:.6f}" if len(ind.puntual_por_ruta_pct) > 1 else SIN_DATOS
    v2_tardias = str(ind.tardias_por_ruta[1]) if len(ind.tardias_por_ruta) > 1 else SIN_DATOS
    if not registro.es_valido_para_analisis:
        cumple = "no evaluable"
    elif ind.cumple_meta:
        cumple = "si"
    else:
        cumple = "no"

    return FilaExperimento(
        tamano=especificacion.tamano,
        modo=especificacion.modo,
        trabajadores=especificacion.trabajadores,
        lote=especificacion.lote,
        semilla=especificacion.semilla,
        probabilidad=especificacion.probabilidad,
        demora=especificacion.demora,
        repeticion=especificacion.repeticion,
        dias_completados=registro.dias_completados,
        segundos=registro.segundos,
        estado=registro.estado.value,
        entregas_puntuales_pct=f"{ind.entregas_puntuales_pct:.6f}",
        jornadas_puntuales_pct=f"{ind.jornadas_completas_pct:.6f}",
        retraso_promedio_min=f"{ind.retraso_promedio:.6f}",
        costo_promedio_usd=f"{ind.costo_promedio:.6f}",
        v1_puntuales_pct=v1_pct,
        v1_tardias=v1_tardias,
        v2_puntuales_pct=v2_pct,
        v2_tardias=v2_tardias,
        cumple_meta_95=cumple,
    )


def exportar_csv(filas: Sequence[FilaExperimento], destino: Path) -> Path:
    """Exporta las filas experimentales a UTF-8 CSV de forma segura."""
    ruta = Path(destino)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with ruta.open("w", encoding="utf-8", newline="") as archivo:
        escritor = csv.DictWriter(archivo, fieldnames=COLUMNAS_CSV)
        escritor.writeheader()
        for fila in filas:
            escritor.writerow(fila.a_dict())
    return ruta


def obtener_info_entorno(biblioteca_gui: str = "Tkinter") -> dict[str, str]:
    """Recopila metadatos del sistema para documentar los experimentos (sección 8)."""
    return {
        "sistema_operativo": f"{platform.system()} {platform.release()} ({platform.machine()})",
        "cpu": platform.processor() or "No reportado por el SO",
        "nucleos_logicos": str(os.cpu_count() or "Desconocido"),
        "ram_total": _leer_ram_linux(),
        "python": sys.version.split()[0],
        "biblioteca_gui": biblioteca_gui,
        "metodo_inicio": "spawn",
    }


def _leer_ram_linux() -> str:
    meminfo = Path("/proc/meminfo")
    if not meminfo.is_file():
        return "Consultar en el sistema operativo"
    try:
        for linea in meminfo.read_text(encoding="utf-8").splitlines():
            if linea.startswith("MemTotal:"):
                kb = int(linea.split()[1])
                return f"{kb / (1024 * 1024):.2f} GiB"
    except (OSError, ValueError, IndexError):
        return "No disponible"
    return "No disponible"


def _sanitizar_celda(valor: str) -> str:
    """Previene CSV Injection si un texto comenzara por caracteres de fórmula."""
    if valor and valor[0] in _PREFIJOS_FORMULA:
        return f"'{valor}"
    return valor
