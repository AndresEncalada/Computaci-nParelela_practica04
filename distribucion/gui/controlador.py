"""Controlador (Presenter) desacoplado de Tkinter para coordinar la GUI."""

from dataclasses import dataclass
import time

from distribucion.configuracion import ConfiguracionCaso
from distribucion.errores import ParametrosInvalidos
from distribucion.estado import EstadoEjecucion
from distribucion.gui.comparador import (
    ComparacionResultados,
    ComparadorEjecuciones,
    RegistroEjecucion,
)
from distribucion.multiproceso import CoordinadorMultiproceso
from distribucion.parametros import ParametrosEjecucion
from distribucion.secuencial import EjecutorSecuencial

BLOQUE_SECUENCIAL_DEFECTO = 250


@dataclass(frozen=True)
class InstantaneaGUI:
    """Estado inmutable que la vista renderiza después de cada tick del temporizador."""

    en_curso: bool
    modo: str
    estado: EstadoEjecucion
    dias_pedidos: int
    dias_completados: int
    porcentaje: float
    pids: dict[int, int]
    trabajadores_activos: int
    mensajes: tuple[str, ...]
    errores: tuple[str, ...]
    ultimo_registro: RegistroEjecucion | None
    comparacion: ComparacionResultados | None


def parsear_parametros_texto(valores: dict[str, str]) -> ParametrosEjecucion:
    """Convierte y valida las entradas de texto de la GUI antes de iniciar."""
    dias = _parsear_entero(valores.get("dias", ""), "Días")
    semilla = _parsear_entero(valores.get("semilla", ""), "Semilla")
    trabajadores = _parsear_entero(valores.get("trabajadores", ""), "Trabajadores")
    tamano_lote = _parsear_entero(valores.get("tamano_lote", ""), "Tamaño de lote")
    probabilidad = _parsear_flotante(
        valores.get("probabilidad_incidente", ""), "Probabilidad de incidente"
    )
    demora = _parsear_entero(valores.get("demora_incidente", ""), "Demora por incidente")
    return ParametrosEjecucion(
        dias=dias,
        semilla=semilla,
        trabajadores=trabajadores,
        tamano_lote=tamano_lote,
        probabilidad_incidente=probabilidad,
        demora_incidente=demora,
    )


def _parsear_entero(texto: str, etiqueta: str) -> int:
    limpio = texto.strip()
    if not limpio:
        raise ParametrosInvalidos(f"{etiqueta}: este campo es obligatorio.")
    try:
        return int(limpio)
    except ValueError as exc:
        raise ParametrosInvalidos(f"{etiqueta}: debe ser un número entero válido.") from exc


def _parsear_flotante(texto: str, etiqueta: str) -> float:
    limpio = texto.strip().replace(",", ".")
    if not limpio:
        raise ParametrosInvalidos(f"{etiqueta}: este campo es obligatorio.")
    try:
        return float(limpio)
    except ValueError as exc:
        raise ParametrosInvalidos(f"{etiqueta}: debe ser un número decimal válido.") from exc


class ControladorGUI:
    """Coordina ejecuciones secuenciales y multiproceso sin depender de widgets."""

    def __init__(self, caso: ConfiguracionCaso) -> None:
        self.caso = caso
        self.comparador = ComparadorEjecuciones()
        self._secuencial: EjecutorSecuencial | None = None
        self._multiproceso: CoordinadorMultiproceso | None = None
        self._modo_activo: str = "ninguno"
        self._parametros_activos: ParametrosEjecucion | None = None
        self._inicio_tiempo: float = 0.0
        self._ultimo_registro: RegistroEjecucion | None = None
        self._en_curso: bool = False

    @property
    def en_curso(self) -> bool:
        return self._en_curso

    def iniciar_secuencial(self, parametros: ParametrosEjecucion) -> InstantaneaGUI:
        self._verificar_disponible()
        self._inicio_tiempo = time.perf_counter()
        self._secuencial = EjecutorSecuencial(self.caso, parametros)
        self._multiproceso = None
        self._modo_activo = "secuencial"
        self._parametros_activos = parametros
        self._en_curso = True
        return InstantaneaGUI(
            en_curso=True,
            modo="secuencial",
            estado=EstadoEjecucion.EN_CURSO,
            dias_pedidos=parametros.dias,
            dias_completados=0,
            porcentaje=0.0,
            pids={},
            trabajadores_activos=0,
            mensajes=(f"Iniciando ejecución secuencial ({parametros.dias} días)...",),
            errores=(),
            ultimo_registro=self._ultimo_registro,
            comparacion=self.comparador.comparar(),
        )

    def iniciar_multiproceso(self, parametros: ParametrosEjecucion) -> InstantaneaGUI:
        self._verificar_disponible()
        self._inicio_tiempo = time.perf_counter()
        coordinador = CoordinadorMultiproceso(self.caso, parametros)
        coordinador.iniciar()
        self._multiproceso = coordinador
        self._secuencial = None
        self._modo_activo = "multiproceso"
        self._parametros_activos = parametros
        self._en_curso = True
        progreso = coordinador.sondear()
        return self._construir_instantanea_multiproceso(progreso)

    def avanzar(self, bloque_secuencial: int = BLOQUE_SECUENCIAL_DEFECTO) -> InstantaneaGUI:
        """Avanza un paso sin bloquear; debe llamarse desde el temporizador de la GUI."""
        if not self._en_curso or self._parametros_activos is None:
            return self._instantanea_inactiva()

        if self._secuencial is not None:
            self._secuencial.procesar_bloque(bloque_secuencial)
            return self._construir_instantanea_secuencial()

        if self._multiproceso is not None:
            progreso = self._multiproceso.sondear()
            return self._construir_instantanea_multiproceso(progreso)

        return self._instantanea_inactiva()

    def cancelar(self) -> None:
        if not self._en_curso:
            return
        if self._secuencial is not None:
            self._secuencial.cancelar()
        elif self._multiproceso is not None:
            self._multiproceso.cancelar()

    def cerrar(self) -> None:
        """Cierre ordenado al cerrar la ventana: garantiza 0 procesos trabajadores vivos."""
        if self._multiproceso is not None:
            self._multiproceso.cerrar()
            self._multiproceso = None
        if self._secuencial is not None:
            self._secuencial.cancelar()
            self._secuencial = None
        self._en_curso = False

    def _verificar_disponible(self) -> None:
        if self._en_curso:
            raise RuntimeError("Ya existe una ejecución en curso. Cancele o espere a que termine.")

    def _construir_instantanea_secuencial(self) -> InstantaneaGUI:
        ejecutor = self._secuencial
        parametros = self._parametros_activos
        if ejecutor is None or parametros is None:
            return self._instantanea_inactiva()
        dias_comp = ejecutor.dias_completados
        porcentaje = (100.0 * dias_comp / parametros.dias) if parametros.dias > 0 else 0.0
        mensajes: tuple[str, ...] = ()

        if ejecutor.terminado:
            segundos = time.perf_counter() - self._inicio_tiempo
            registro = RegistroEjecucion(
                modo="secuencial",
                parametros=parametros,
                estado=ejecutor.estado,
                dias_completados=dias_comp,
                segundos=segundos,
                indicadores=ejecutor.indicadores(),
            )
            self._ultimo_registro = registro
            self.comparador.registrar(registro)
            self._secuencial = None
            self._en_curso = False
            mensajes = (f"Ejecución secuencial {ejecutor.estado.value} en {segundos:.3f} s.",)

        return InstantaneaGUI(
            en_curso=self._en_curso,
            modo="secuencial",
            estado=ejecutor.estado,
            dias_pedidos=parametros.dias,
            dias_completados=dias_comp,
            porcentaje=porcentaje,
            pids={},
            trabajadores_activos=0,
            mensajes=mensajes,
            errores=(),
            ultimo_registro=self._ultimo_registro,
            comparacion=self.comparador.comparar(),
        )

    def _construir_instantanea_multiproceso(self, progreso) -> InstantaneaGUI:
        coordinador = self._multiproceso
        parametros = self._parametros_activos
        if coordinador is None or parametros is None:
            return self._instantanea_inactiva()
        porcentaje = (
            100.0 * progreso.dias_completados / progreso.dias_pedidos
            if progreso.dias_pedidos > 0
            else 0.0
        )
        mensajes = list(progreso.mensajes)

        if progreso.estado.terminal:
            coordinador.cerrar()
            segundos = time.perf_counter() - self._inicio_tiempo
            registro = RegistroEjecucion(
                modo="multiproceso",
                parametros=parametros,
                estado=progreso.estado,
                dias_completados=progreso.dias_completados,
                segundos=segundos,
                indicadores=coordinador.indicadores(),
                pids=dict(progreso.pids),
                errores=progreso.errores,
            )
            self._ultimo_registro = registro
            self.comparador.registrar(registro)
            self._multiproceso = None
            self._en_curso = False
            mensajes.append(f"Ejecución multiproceso {progreso.estado.value} en {segundos:.3f} s.")

        return InstantaneaGUI(
            en_curso=self._en_curso,
            modo="multiproceso",
            estado=progreso.estado,
            dias_pedidos=progreso.dias_pedidos,
            dias_completados=progreso.dias_completados,
            porcentaje=porcentaje,
            pids=progreso.pids,
            trabajadores_activos=progreso.trabajadores_activos,
            mensajes=tuple(mensajes),
            errores=progreso.errores,
            ultimo_registro=self._ultimo_registro,
            comparacion=self.comparador.comparar(),
        )

    def _instantanea_inactiva(self) -> InstantaneaGUI:
        estado = self._ultimo_registro.estado if self._ultimo_registro else EstadoEjecucion.PREPARADA
        return InstantaneaGUI(
            en_curso=False,
            modo=self._modo_activo,
            estado=estado,
            dias_pedidos=0,
            dias_completados=0,
            porcentaje=0.0,
            pids={},
            trabajadores_activos=0,
            mensajes=(),
            errores=(),
            ultimo_registro=self._ultimo_registro,
            comparacion=self.comparador.comparar(),
        )
