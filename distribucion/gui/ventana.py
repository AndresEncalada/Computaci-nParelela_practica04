"""Ventana principal responsiva de la aplicación (Tkinter + ttk)."""

from pathlib import Path
import tkinter as tk
from tkinter import messagebox, ttk

from distribucion.configuracion import ConfiguracionCaso
from distribucion.errores import ErrorDistribucion
from distribucion.gui.controlador import (
    BLOQUE_SECUENCIAL_DEFECTO,
    ControladorGUI,
    InstantaneaGUI,
    parsear_parametros_texto,
)
from distribucion.gui.experimentos import (
    EspecificacionExperimento,
    FilaExperimento,
    construir_fila,
    exportar_csv,
    generar_plan_experimentos,
    obtener_info_entorno,
)
from distribucion.gui.paneles.parametros import PanelParametros
from distribucion.gui.paneles.resultados import PanelResultados
from distribucion.gui.paneles.seguimiento import PanelSeguimiento

INTERVALO_SONDEO_MS = 20
RUTA_CSV_EXPERIMENTOS = Path("resultados") / "experimentos_18_ejecuciones.csv"


class VentanaPrincipal(tk.Tk):
    """Vista principal responsiva que delega toda la lógica al ControladorGUI."""

    def __init__(self, caso: ConfiguracionCaso) -> None:
        super().__init__()
        self.title("Simulación Monte Carlo — Distribución Urbana (Cuenca)")
        self.minsize(920, 620)
        self.geometry("1100x720")

        self._controlador = ControladorGUI(caso)
        self._id_temporizador: str | None = None
        self._plan_experimentos: list[EspecificacionExperimento] = []
        self._indice_experimento: int = 0
        self._filas_experimentos: list[FilaExperimento] = []
        self._ultimo_registro_mostrado = None

        self._construir_interfaz(caso)
        self.protocol("WM_DELETE_WINDOW", self._al_cerrar_ventana)

    def _construir_interfaz(self, caso: ConfiguracionCaso) -> None:
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        self._panel_parametros = PanelParametros(
            self,
            iniciales=caso.parametros_iniciales,
            on_secuencial=lambda: self._iniciar_modo("secuencial"),
            on_multiproceso=lambda: self._iniciar_modo("multiproceso"),
            on_cancelar=self._cancelar,
            on_experimentos=self._iniciar_bateria_experimentos,
        )
        self._panel_parametros.grid(row=0, column=0, sticky="ew", padx=12, pady=(12, 6))

        paned = ttk.PanedWindow(self, orient="vertical")
        paned.grid(row=1, column=0, sticky="nsew", padx=12, pady=(0, 12))

        self._panel_seguimiento = PanelSeguimiento(paned)
        self._panel_resultados = PanelResultados(paned)
        paned.add(self._panel_seguimiento, weight=1)
        paned.add(self._panel_resultados, weight=2)

    def _iniciar_modo(self, modo: str) -> None:
        try:
            parametros = parsear_parametros_texto(self._panel_parametros.obtener_valores())
            if modo == "secuencial":
                instantanea = self._controlador.iniciar_secuencial(parametros)
            else:
                instantanea = self._controlador.iniciar_multiproceso(parametros)
        except (ErrorDistribucion, RuntimeError) as exc:
            messagebox.showerror("Error de validación", str(exc))
            return

        self._panel_parametros.establecer_bloqueo(True)
        self._renderizar(instantanea)
        self._programar_sondeo()

    def _iniciar_bateria_experimentos(self) -> None:
        if self._controlador.en_curso:
            return
        self._plan_experimentos = generar_plan_experimentos()
        self._indice_experimento = 0
        self._filas_experimentos = []
        info = obtener_info_entorno(f"Tkinter {tk.TkVersion}")
        self._panel_seguimiento.agregar_log(
            f"Iniciando batería de 18 ejecuciones (SO: {info['sistema_operativo']}, "
            f"Python {info['python']}, núcleos: {info['nucleos_logicos']}, RAM: {info['ram_total']})."
        )
        self._lanzar_siguiente_experimento()

    def _lanzar_siguiente_experimento(self) -> None:
        if self._indice_experimento >= len(self._plan_experimentos):
            ruta = exportar_csv(self._filas_experimentos, RUTA_CSV_EXPERIMENTOS)
            self._panel_parametros.establecer_bloqueo(False)
            self._panel_seguimiento.agregar_log(f"Batería completada. CSV guardado en: {ruta}")
            messagebox.showinfo(
                "Experimentos completados",
                f"Se completaron las 18 ejecuciones y se exportaron a:\n{ruta.resolve()}",
            )
            self._plan_experimentos = []
            return

        esp = self._plan_experimentos[self._indice_experimento]
        self._panel_seguimiento.agregar_log(
            f"[Experimento {self._indice_experimento + 1}/18] "
            f"N={esp.tamano}, modo={esp.modo}, trabajadores={esp.trabajadores}, rep={esp.repeticion}"
        )
        parametros = esp.a_parametros()
        if esp.modo == "secuencial":
            instantanea = self._controlador.iniciar_secuencial(parametros)
        else:
            instantanea = self._controlador.iniciar_multiproceso(parametros)
        self._panel_parametros.establecer_bloqueo(True)
        self._renderizar(instantanea)
        self._programar_sondeo()

    def _programar_sondeo(self) -> None:
        self._id_temporizador = self.after(INTERVALO_SONDEO_MS, self._ciclo_sondeo)

    def _ciclo_sondeo(self) -> None:
        self._id_temporizador = None
        instantanea = self._controlador.avanzar(BLOQUE_SECUENCIAL_DEFECTO)
        self._renderizar(instantanea)

        if instantanea.en_curso:
            self._programar_sondeo()
            return

        if instantanea.errores:
            messagebox.showerror("Error en la ejecución", "\n".join(instantanea.errores))

        if self._plan_experimentos:
            esp = self._plan_experimentos[self._indice_experimento]
            if instantanea.ultimo_registro is not None:
                self._filas_experimentos.append(construir_fila(esp, instantanea.ultimo_registro))
            if instantanea.estado.value != "completada":
                self._plan_experimentos = []
                self._panel_parametros.establecer_bloqueo(False)
                self._panel_seguimiento.agregar_log("Batería de experimentos detenida.")
                return
            self._indice_experimento += 1
            self._lanzar_siguiente_experimento()
            return

        self._panel_parametros.establecer_bloqueo(False)

    def _renderizar(self, instantanea: InstantaneaGUI) -> None:
        self._panel_seguimiento.actualizar(instantanea)
        if (
            not instantanea.en_curso
            and instantanea.ultimo_registro is not None
            and instantanea.ultimo_registro is not self._ultimo_registro_mostrado
        ):
            self._ultimo_registro_mostrado = instantanea.ultimo_registro
            self._panel_resultados.registrar_resultado(
                instantanea.ultimo_registro,
                instantanea.comparacion,
            )

    def _cancelar(self) -> None:
        self._controlador.cancelar()

    def _al_cerrar_ventana(self) -> None:
        if self._id_temporizador is not None:
            self.after_cancel(self._id_temporizador)
            self._id_temporizador = None
        self._plan_experimentos = []
        self._controlador.cerrar()
        self.destroy()
