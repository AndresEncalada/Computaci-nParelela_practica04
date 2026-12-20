"""Pruebas del plan de 18 experimentos y exportación segura a CSV."""

import csv
from pathlib import Path

from distribucion.acumulador import Indicadores
from distribucion.estado import EstadoEjecucion
from distribucion.gui.comparador import RegistroEjecucion
from distribucion.gui.experimentos import (
    COLUMNAS_CSV,
    construir_fila,
    exportar_csv,
    generar_plan_experimentos,
    obtener_info_entorno,
)


def test_plan_experimentos_tiene_18_ejecuciones_exactas() -> None:
    plan = generar_plan_experimentos()
    assert len(plan) == 18
    tamanos = {e.tamano for e in plan}
    assert tamanos == {10_000, 100_000}
    assert all(e.semilla == 2026 and e.lote == 100 and e.demora == 20 for e in plan)


def test_exportar_csv_genera_columnas_requeridas(tmp_path: Path) -> None:
    esp = generar_plan_experimentos()[0]
    registro = RegistroEjecucion(
        modo=esp.modo,
        parametros=esp.a_parametros(),
        estado=EstadoEjecucion.COMPLETADA,
        dias_completados=esp.tamano,
        segundos=1.234567,
        indicadores=Indicadores(
            dias=esp.tamano,
            entregas_puntuales_pct=96.5,
            jornadas_completas_pct=85.0,
            retraso_promedio=0.45,
            costo_promedio=126.3,
            puntual_por_ruta_pct=(98.0, 95.0),
            tardias_por_ruta=(100, 200),
            cumple_meta=False,
        ),
    )
    fila = construir_fila(esp, registro)
    destino = tmp_path / "resultados.csv"
    exportar_csv([fila], destino)

    with destino.open("r", encoding="utf-8", newline="") as archivo:
        lector = csv.DictReader(archivo)
        assert tuple(lector.fieldnames or ()) == COLUMNAS_CSV
        filas = list(lector)
        assert len(filas) == 1
        assert filas[0]["tamano"] == "10000"
        assert filas[0]["estado"] == "completada"
        assert filas[0]["cumple_meta_95"] == "no"


def test_info_entorno_contiene_claves_requeridas() -> None:
    info = obtener_info_entorno("Tkinter 9.0")
    for clave in ("sistema_operativo", "cpu", "nucleos_logicos", "ram_total", "python", "biblioteca_gui", "metodo_inicio"):
        assert clave in info
        assert info[clave]
