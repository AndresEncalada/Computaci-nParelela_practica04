"""Ejecución de la simulación desde la terminal, sin interfaz gráfica.

Uso: python -m distribucion.consola [--modo secuencial|multiproceso|ambos] [opciones]
Los parámetros que no se indican se toman de caso_distribucion.json.
"""

import argparse
import sys
import time
from pathlib import Path

from distribucion.acumulador import Indicadores
from distribucion.configuracion import ConfiguracionCaso
from distribucion.errores import ErrorDistribucion
from distribucion.estado import EstadoEjecucion
from distribucion.multiproceso import CoordinadorMultiproceso
from distribucion.parametros import ParametrosEjecucion
from distribucion.secuencial import EjecutorSecuencial

CASO_PREDETERMINADO = Path(__file__).resolve().parent.parent / "caso_distribucion.json"
INTERVALO_SONDEO = 0.05  # segundos entre sondeos del modo multiproceso


def main(argv: list[str] | None = None) -> int:
    """Devuelve el código de salida: 0 completada, 1 fallida, 2 datos inválidos, 130 interrumpida."""
    argumentos = _crear_analizador().parse_args(argv)
    try:
        caso = ConfiguracionCaso.desde_archivo(argumentos.caso)
        parametros = _parametros(argumentos, caso.parametros_iniciales)
    except ErrorDistribucion as error:
        print(f"Error: {error}", file=sys.stderr)
        return 2

    modos = ["secuencial", "multiproceso"] if argumentos.modo == "ambos" else [argumentos.modo]
    resultados = []
    for modo in modos:
        estado, acumulador, segundos = _ejecutar(modo, caso, parametros)
        _mostrar(modo, estado, acumulador, segundos, caso, parametros)
        resultados.append((estado, acumulador))
        if estado is not EstadoEjecucion.COMPLETADA:
            return 130 if estado is EstadoEjecucion.CANCELADA else 1

    if len(resultados) == 2:
        iguales = resultados[0][1] == resultados[1][1]
        print(f"Totales idénticos en ambos modos: {'sí' if iguales else 'NO'}")
        if not iguales:
            return 1
    return 0


def _crear_analizador() -> argparse.ArgumentParser:
    analizador = argparse.ArgumentParser(
        prog="python -m distribucion.consola",
        description="Simulación Monte Carlo de distribución urbana. "
                    "Los valores omitidos se toman del archivo del caso.",
    )
    analizador.add_argument("--caso", type=Path, default=CASO_PREDETERMINADO, help="archivo JSON del caso")
    analizador.add_argument("--modo", choices=["secuencial", "multiproceso", "ambos"], default="ambos")
    analizador.add_argument("--dias", type=int)
    analizador.add_argument("--semilla", type=int)
    analizador.add_argument("--trabajadores", type=int)
    analizador.add_argument("--lote", type=int)
    analizador.add_argument("--probabilidad", type=float, help="probabilidad de incidente por tramo (0 a 1)")
    analizador.add_argument("--demora", type=int, help="minutos que agrega un incidente")
    return analizador


def _parametros(argumentos: argparse.Namespace, iniciales: ParametrosEjecucion) -> ParametrosEjecucion:
    def elegir(valor, predeterminado):
        return predeterminado if valor is None else valor

    return ParametrosEjecucion(
        dias=elegir(argumentos.dias, iniciales.dias),
        semilla=elegir(argumentos.semilla, iniciales.semilla),
        trabajadores=elegir(argumentos.trabajadores, iniciales.trabajadores),
        tamano_lote=elegir(argumentos.lote, iniciales.tamano_lote),
        probabilidad_incidente=elegir(argumentos.probabilidad, iniciales.probabilidad_incidente),
        demora_incidente=elegir(argumentos.demora, iniciales.demora_incidente),
    )


def _ejecutar(modo: str, caso: ConfiguracionCaso, parametros: ParametrosEjecucion):
    """Ejecuta un modo y mide desde la preparación hasta la consolidación y el cierre."""
    inicio = time.perf_counter()
    if modo == "secuencial":
        ejecutor = EjecutorSecuencial(caso, parametros)
        try:
            ejecutor.ejecutar_todo()
        except KeyboardInterrupt:
            ejecutor.cancelar()
        return ejecutor.estado, ejecutor.acumulador, time.perf_counter() - inicio

    coordinador = CoordinadorMultiproceso(caso, parametros)
    try:
        coordinador.iniciar()
        while not coordinador.sondear().estado.terminal:
            time.sleep(INTERVALO_SONDEO)
    except KeyboardInterrupt:
        pass
    finally:
        coordinador.cerrar()
    for error in coordinador.sondear().errores:
        print(f"Error: {error}", file=sys.stderr)
    return coordinador.estado, coordinador.acumulador, time.perf_counter() - inicio


def _mostrar(modo, estado, acumulador, segundos, caso, parametros) -> None:
    print(f"\n=== Modo: {modo} ===")
    print(f"Estado: {estado.value}")
    print(f"Días completados: {acumulador.dias} de {parametros.dias}")
    if modo == "multiproceso":
        print(f"Trabajadores: {parametros.trabajadores}")
    print(f"Semilla: {parametros.semilla}   Lote: {parametros.tamano_lote}")
    print(f"Probabilidad de incidente: {parametros.probabilidad_incidente}   "
          f"Demora por incidente: {parametros.demora_incidente} min")
    print(f"Tiempo: {segundos:.3f} s")

    indicadores = acumulador.indicadores(caso.meta_jornadas_puntuales)
    if indicadores is None:
        print("Indicadores: sin datos")
        return
    _mostrar_indicadores(indicadores, caso, valida_para_meta=estado is EstadoEjecucion.COMPLETADA)


def _mostrar_indicadores(indicadores: Indicadores, caso: ConfiguracionCaso, valida_para_meta: bool) -> None:
    print(f"Entregas puntuales: {indicadores.entregas_puntuales_pct:.2f} %")
    print(f"Jornadas completamente puntuales: {indicadores.jornadas_completas_pct:.2f} %")
    print(f"Retraso promedio por entrega: {indicadores.retraso_promedio:.3f} min")
    print(f"Costo promedio diario: USD {indicadores.costo_promedio:.2f}")
    for ruta, puntual, tardias in zip(
        caso.rutas, indicadores.puntual_por_ruta_pct, indicadores.tardias_por_ruta
    ):
        print(f"  {ruta.vehiculo_id}: {puntual:.2f} % puntual, {tardias} entregas tardías")
    meta = f"{caso.meta_jornadas_puntuales * 100:g} %"
    if not valida_para_meta:
        print(f"Meta del {meta}: no se evalúa con una ejecución incompleta")
    else:
        print(f"Meta del {meta}: {'se alcanza' if indicadores.cumple_meta else 'no se alcanza'}")


if __name__ == "__main__":
    # Necesario con el contexto spawn: los hijos importan este módulo sin ejecutar main().
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main())
