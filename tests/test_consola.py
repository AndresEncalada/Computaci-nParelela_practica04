import subprocess
import sys
from pathlib import Path

import pytest

from distribucion.consola import main

RAIZ = Path(__file__).resolve().parent.parent
CASO = str(RAIZ / "caso_distribucion.json")


@pytest.mark.parametrize("modo", ["secuencial", "multiproceso"])
def test_ejecuta_un_modo_y_muestra_los_indicadores(capsys, modo):
    codigo = main(["--caso", CASO, "--modo", modo, "--dias", "23", "--lote", "10"])
    salida = capsys.readouterr().out

    assert codigo == 0
    assert f"Modo: {modo}" in salida
    assert "Estado: completada" in salida
    assert "Días completados: 23 de 23" in salida
    assert "Entregas puntuales:" in salida
    assert "Jornadas completamente puntuales:" in salida
    assert "Costo promedio diario:" in salida
    assert "Meta del 95 %:" in salida
    assert "V1:" in salida and "V2:" in salida
    assert "Tiempo:" in salida


def test_ambos_modos_dan_los_mismos_totales(capsys):
    codigo = main(["--caso", CASO, "--modo", "ambos", "--dias", "500", "--trabajadores", "2"])
    salida = capsys.readouterr().out

    assert codigo == 0
    assert salida.count("Estado: completada") == 2
    assert "Totales idénticos en ambos modos: sí" in salida


def test_usa_los_valores_del_json_si_no_se_indican(capsys):
    main(["--caso", CASO, "--modo", "secuencial", "--dias", "5"])
    salida = capsys.readouterr().out
    assert "Semilla: 2026" in salida
    assert "Lote: 100" in salida
    assert "Probabilidad de incidente: 0.1" in salida
    assert "Demora por incidente: 20 min" in salida


@pytest.mark.parametrize(
    "argumentos, mensaje",
    [
        (["--dias", "0"], "dias"),
        (["--probabilidad", "1.5"], "probabilidad_incidente"),
        (["--caso", "no_existe.json"], "No se encontró"),
    ],
)
def test_datos_invalidos_terminan_con_un_mensaje_claro(capsys, argumentos, mensaje):
    codigo = main(["--caso", CASO, *argumentos])
    assert codigo == 2
    assert mensaje in capsys.readouterr().err


def test_se_puede_ejecutar_como_modulo():
    resultado = subprocess.run(
        [sys.executable, "-m", "distribucion.consola", "--modo", "multiproceso", "--dias", "23", "--lote", "10"],
        cwd=RAIZ, capture_output=True, text=True, encoding="utf-8", timeout=60,
    )
    assert resultado.returncode == 0, resultado.stderr
    assert "Días completados: 23 de 23" in resultado.stdout
