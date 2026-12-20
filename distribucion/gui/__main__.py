"""Punto de entrada de la interfaz gráfica: python -m distribucion.gui."""

from pathlib import Path
import sys
import tkinter as tk
from tkinter import messagebox

from distribucion.configuracion import ConfiguracionCaso
from distribucion.errores import ErrorDistribucion
from distribucion.gui.ventana import VentanaPrincipal

ARCHIVO_CASO_DEFECTO = Path("caso_distribucion.json")


def main() -> int:
    ruta_caso = Path(sys.argv[1]) if len(sys.argv) > 1 else ARCHIVO_CASO_DEFECTO
    try:
        caso = ConfiguracionCaso.desde_archivo(ruta_caso)
    except ErrorDistribucion as exc:
        raiz = tk.Tk()
        raiz.withdraw()
        messagebox.showerror("Error al cargar el caso", str(exc))
        raiz.destroy()
        return 2

    app = VentanaPrincipal(caso)
    app.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
