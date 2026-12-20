"""Panel de seguimiento en tiempo real: progreso, estado, PIDs y registro de eventos."""

import tkinter as tk
from tkinter import ttk

from distribucion.gui.controlador import InstantaneaGUI


class PanelSeguimiento(ttk.LabelFrame):
    """Muestra progreso sin congelar la interfaz gráfica."""

    def __init__(self, parent: tk.Misc) -> None:
        super().__init__(parent, text="Seguimiento de ejecución", padding=10)
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)

        resumen = ttk.Frame(self)
        resumen.grid(row=0, column=0, sticky="ew", pady=(0, 6))
        resumen.columnconfigure(1, weight=1)
        resumen.columnconfigure(3, weight=1)

        self._var_estado = tk.StringVar(value="Estado: preparada")
        self._var_modo = tk.StringVar(value="Modo: —")
        self._var_progreso = tk.StringVar(value="Días: 0 / 0 (0.0 %)")
        self._var_trabajadores = tk.StringVar(value="Trabajadores / PIDs: —")

        ttk.Label(resumen, textvariable=self._var_estado, font=("TkDefaultFont", 9, "bold")).grid(
            row=0, column=0, sticky="w", padx=(0, 16)
        )
        ttk.Label(resumen, textvariable=self._var_modo).grid(
            row=0, column=1, sticky="w", padx=(0, 16)
        )
        ttk.Label(resumen, textvariable=self._var_progreso).grid(
            row=0, column=2, sticky="w", padx=(0, 16)
        )
        ttk.Label(resumen, textvariable=self._var_trabajadores).grid(
            row=0, column=3, sticky="e"
        )

        self._barra = ttk.Progressbar(self, mode="determinate", maximum=100.0)
        self._barra.grid(row=1, column=0, sticky="ew", pady=(0, 8))

        contenedor_log = ttk.Frame(self)
        contenedor_log.grid(row=2, column=0, sticky="nsew")
        contenedor_log.columnconfigure(0, weight=1)
        contenedor_log.rowconfigure(0, weight=1)

        self._log = tk.Text(contenedor_log, height=5, state="disabled", wrap="word")
        self._log.grid(row=0, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(contenedor_log, orient="vertical", command=self._log.yview)
        scroll.grid(row=0, column=1, sticky="ns")
        self._log.configure(yscrollcommand=scroll.set)

    def actualizar(self, instantanea: InstantaneaGUI) -> None:
        self._var_estado.set(f"Estado: {instantanea.estado.value}")
        self._var_modo.set(f"Modo: {instantanea.modo}")
        self._var_progreso.set(
            f"Días: {instantanea.dias_completados} / {instantanea.dias_pedidos} "
            f"({instantanea.porcentaje:.1f} %)"
        )
        if instantanea.pids:
            pids_txt = ", ".join(f"W{k}={v}" for k, v in sorted(instantanea.pids.items()))
            self._var_trabajadores.set(
                f"Activos: {instantanea.trabajadores_activos} | PIDs: {pids_txt}"
            )
        elif instantanea.modo == "secuencial":
            self._var_trabajadores.set("Trabajadores: no aplica (secuencial)")
        else:
            self._var_trabajadores.set("Trabajadores / PIDs: —")

        self._barra["value"] = instantanea.porcentaje
        for mensaje in instantanea.mensajes:
            self.agregar_log(mensaje)

    def agregar_log(self, texto: str) -> None:
        self._log.configure(state="normal")
        self._log.insert("end", f"{texto}\n")
        self._log.see("end")
        self._log.configure(state="disabled")
