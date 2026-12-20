"""Panel de resultados empresariales (sección 5) y comparación secuencial vs. multiproceso."""

import tkinter as tk
from tkinter import ttk

from distribucion.gui.comparador import ComparacionResultados, RegistroEjecucion


class PanelResultados(ttk.LabelFrame):
    """Muestra indicadores de la última ejecución y la tabla comparativa."""

    def __init__(self, parent: tk.Misc) -> None:
        super().__init__(parent, text="Resultados e interpretación empresarial", padding=10)
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        self._var_resumen = tk.StringVar(value="Ejecute una simulación para ver los indicadores.")
        ttk.Label(
            self,
            textvariable=self._var_resumen,
            justify="left",
            wraplength=900,
        ).grid(row=0, column=0, sticky="ew", pady=(0, 8))

        columnas = (
            "modo",
            "estado",
            "dias",
            "trabajadores",
            "lote",
            "semilla",
            "segundos",
            "entregas_pct",
            "jornadas_pct",
            "retraso_min",
            "costo_usd",
            "v1",
            "v2",
            "meta",
        )
        contenedor_tabla = ttk.Frame(self)
        contenedor_tabla.grid(row=1, column=0, sticky="nsew")
        contenedor_tabla.columnconfigure(0, weight=1)
        contenedor_tabla.rowconfigure(0, weight=1)

        self._tabla = ttk.Treeview(
            contenedor_tabla,
            columns=columnas,
            show="headings",
            height=7,
        )
        encabezados = {
            "modo": ("Modo", 95),
            "estado": ("Estado", 85),
            "dias": ("Días", 95),
            "trabajadores": ("Proc.", 50),
            "lote": ("Lote", 50),
            "semilla": ("Semilla", 60),
            "segundos": ("Tiempo (s)", 80),
            "entregas_pct": ("Entregas %", 85),
            "jornadas_pct": ("Jornadas %", 85),
            "retraso_min": ("Retraso (m)", 85),
            "costo_usd": ("Costo (USD)", 85),
            "v1": ("V1 (%/tard.)", 105),
            "v2": ("V2 (%/tard.)", 105),
            "meta": ("Meta 95 %", 95),
        }
        for col, (titulo, ancho) in encabezados.items():
            self._tabla.heading(col, text=titulo)
            self._tabla.column(col, width=ancho, anchor="center", stretch=True)

        self._tabla.grid(row=0, column=0, sticky="nsew")
        scroll_y = ttk.Scrollbar(contenedor_tabla, orient="vertical", command=self._tabla.yview)
        scroll_y.grid(row=0, column=1, sticky="ns")
        scroll_x = ttk.Scrollbar(contenedor_tabla, orient="horizontal", command=self._tabla.xview)
        scroll_x.grid(row=1, column=0, sticky="ew")
        self._tabla.configure(yscrollcommand=scroll_y.set, xscrollcommand=scroll_x.set)

        self._var_comparacion = tk.StringVar(
            value="Comparación secuencial vs. multiproceso: ejecute ambos modos con configuración equivalente."
        )
        ttk.Label(
            self,
            textvariable=self._var_comparacion,
            font=("TkDefaultFont", 9, "bold"),
        ).grid(row=2, column=0, sticky="w", pady=(8, 0))

    def registrar_resultado(
        self,
        registro: RegistroEjecucion,
        comparacion: ComparacionResultados | None,
    ) -> None:
        ind = registro.indicadores
        if ind is None:
            entregas = jornadas = retraso = costo = v1 = v2 = meta = "sin datos"
            resumen = (
                f"Última ejecución ({registro.modo} — {registro.estado.value}): "
                f"0 de {registro.parametros.dias} días completados. Indicadores: sin datos."
            )
        else:
            entregas = f"{ind.entregas_puntuales_pct:.2f} %"
            jornadas = f"{ind.jornadas_completas_pct:.2f} %"
            retraso = f"{ind.retraso_promedio:.2f}"
            costo = f"{ind.costo_promedio:.2f}"
            v1 = f"{ind.puntual_por_ruta_pct[0]:.2f}% / {ind.tardias_por_ruta[0]}"
            v2 = f"{ind.puntual_por_ruta_pct[1]:.2f}% / {ind.tardias_por_ruta[1]}"
            if registro.es_valido_para_analisis:
                meta = "Se alcanza" if ind.cumple_meta else "No se alcanza"
            else:
                meta = "No evaluable"
            resumen = (
                f"Última ejecución ({registro.modo} — {registro.estado.value}): "
                f"{registro.dias_completados}/{registro.parametros.dias} días en {registro.segundos:.3f} s | "
                f"Entregas puntuales: {entregas} | Jornadas completas: {jornadas} | "
                f"Costo promedio: USD {costo} | Meta 95 %: {meta}"
            )

        self._var_resumen.set(resumen)
        trabajadores_txt = "—" if registro.modo == "secuencial" else str(registro.parametros.trabajadores)
        self._tabla.insert(
            "",
            0,
            values=(
                registro.modo,
                registro.estado.value,
                f"{registro.dias_completados}/{registro.parametros.dias}",
                trabajadores_txt,
                registro.parametros.tamano_lote,
                registro.parametros.semilla,
                f"{registro.segundos:.3f}",
                entregas,
                jornadas,
                retraso,
                costo,
                v1,
                v2,
                meta,
            ),
        )
        self._actualizar_comparacion(comparacion)

    def _actualizar_comparacion(self, comp: ComparacionResultados | None) -> None:
        if comp is None:
            return
        acel = f"{comp.aceleramiento:.2f}x" if comp.aceleramiento is not None else "N/A"
        efic = f"{comp.eficiencia * 100:.1f} %" if comp.eficiencia is not None else "N/A"
        eq = "Sí (idénticos)" if comp.equivalentes else "No (revisar)"
        self._var_comparacion.set(
            f"Comparación ({comp.secuencial.parametros.dias} días, semilla {comp.secuencial.parametros.semilla}): "
            f"Secuencial = {comp.secuencial.segundos:.3f} s | "
            f"Multiproceso ({comp.multiproceso.parametros.trabajadores} proc.) = {comp.multiproceso.segundos:.3f} s | "
            f"Aceleramiento S = {acel} | Eficiencia E = {efic} | Equivalencia: {eq}"
        )
