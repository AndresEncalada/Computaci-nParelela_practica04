"""Panel de configuración de parámetros y controles de ejecución."""

from collections.abc import Callable
import tkinter as tk
from tkinter import ttk

from distribucion.parametros import ParametrosEjecucion


class PanelParametros(ttk.LabelFrame):
    """Entradas editables de la sección 6 y botones de control."""

    def __init__(
        self,
        parent: tk.Misc,
        iniciales: ParametrosEjecucion,
        on_secuencial: Callable[[], None],
        on_multiproceso: Callable[[], None],
        on_cancelar: Callable[[], None],
        on_experimentos: Callable[[], None],
    ) -> None:
        super().__init__(parent, text="Parámetros de simulación", padding=10)
        self.columnconfigure(1, weight=1)
        self.columnconfigure(3, weight=1)
        self.columnconfigure(5, weight=1)

        self._vars: dict[str, tk.StringVar] = {
            "dias": tk.StringVar(value=str(iniciales.dias)),
            "semilla": tk.StringVar(value=str(iniciales.semilla)),
            "trabajadores": tk.StringVar(value=str(iniciales.trabajadores)),
            "tamano_lote": tk.StringVar(value=str(iniciales.tamano_lote)),
            "probabilidad_incidente": tk.StringVar(value=str(iniciales.probabilidad_incidente)),
            "demora_incidente": tk.StringVar(value=str(iniciales.demora_incidente)),
        }
        self._entradas: list[ttk.Entry] = []

        campos = (
            ("dias", "Días (≥ 1):", 0, 0),
            ("semilla", "Semilla (≥ 0):", 0, 2),
            ("trabajadores", "Trabajadores (≥ 1):", 0, 4),
            ("tamano_lote", "Lote (≥ 1):", 1, 0),
            ("probabilidad_incidente", "Prob. incidente (0–1):", 1, 2),
            ("demora_incidente", "Demora incidente (min ≥ 0):", 1, 4),
        )
        for clave, etiqueta, fila, col in campos:
            ttk.Label(self, text=etiqueta).grid(row=fila, column=col, sticky="w", padx=(0, 6), pady=4)
            entrada = ttk.Entry(self, textvariable=self._vars[clave], width=14)
            entrada.grid(row=fila, column=col + 1, sticky="ew", padx=(0, 14), pady=4)
            self._entradas.append(entrada)

        barra_botones = ttk.Frame(self)
        barra_botones.grid(row=2, column=0, columnspan=6, sticky="ew", pady=(10, 0))
        barra_botones.columnconfigure(3, weight=1)

        self._btn_secuencial = ttk.Button(
            barra_botones, text="Ejecutar secuencial", command=on_secuencial
        )
        self._btn_secuencial.grid(row=0, column=0, padx=(0, 8))

        self._btn_multiproceso = ttk.Button(
            barra_botones, text="Ejecutar multiproceso", command=on_multiproceso
        )
        self._btn_multiproceso.grid(row=0, column=1, padx=(0, 8))

        self._btn_cancelar = ttk.Button(
            barra_botones, text="Cancelar", command=on_cancelar, state="disabled"
        )
        self._btn_cancelar.grid(row=0, column=2, padx=(0, 8))

        self._btn_experimentos = ttk.Button(
            barra_botones,
            text="Ejecutar 18 experimentos y exportar CSV",
            command=on_experimentos,
        )
        self._btn_experimentos.grid(row=0, column=4, sticky="e")

    def obtener_valores(self) -> dict[str, str]:
        return {clave: var.get() for clave, var in self._vars.items()}

    def establecer_bloqueo(self, en_curso: bool) -> None:
        estado_edicion = "disabled" if en_curso else "normal"
        for entrada in self._entradas:
            entrada.configure(state=estado_edicion)
        self._btn_secuencial.configure(state=estado_edicion)
        self._btn_multiproceso.configure(state=estado_edicion)
        self._btn_experimentos.configure(state=estado_edicion)
        self._btn_cancelar.configure(state="normal" if en_curso else "disabled")
