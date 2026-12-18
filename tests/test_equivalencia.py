"""Prueba 2: el modo multiproceso reproduce exactamente la referencia secuencial.

Con la misma semilla y configuración se ejecuta el modo secuencial y el
multiproceso con 1 y 2 trabajadores. Los conteos y sumas enteras deben ser
idénticos; los indicadores (medias y porcentajes) deben coincidir dentro de
TOLERANCIA. Como cada día usa Random(semilla + id_dia) y el acumulador solo suma
enteros, en la práctica las medias también resultan idénticas.
"""

import time
from pathlib import Path

import pytest

from distribucion.configuracion import ConfiguracionCaso
from distribucion.estado import EstadoEjecucion
from distribucion.multiproceso import CoordinadorMultiproceso
from distribucion.parametros import ParametrosEjecucion
from distribucion.secuencial import EjecutorSecuencial

TOLERANCIA = 1e-9  # diferencia absoluta máxima aceptada en medias y porcentajes
CASO = ConfiguracionCaso.desde_archivo(Path(__file__).resolve().parent.parent / "caso_distribucion.json")
INICIALES = CASO.parametros_iniciales  # 10 000 días, semilla 2026, lote 100, probabilidad 0.1, demora 20

ESCENARIOS = {
    "configuracion_inicial": {},
    "lote_que_no_divide_los_dias": {"dias": 1_003, "tamano_lote": 7},
    "sin_incidentes": {"dias": 2_000, "probabilidad_incidente": 0.0},
    "incidente_en_cada_tramo": {"dias": 2_000, "probabilidad_incidente": 1.0},
}


def con(trabajadores, **cambios):
    valores = {
        "dias": INICIALES.dias, "semilla": INICIALES.semilla, "trabajadores": trabajadores,
        "tamano_lote": INICIALES.tamano_lote,
        "probabilidad_incidente": INICIALES.probabilidad_incidente,
        "demora_incidente": INICIALES.demora_incidente,
    }
    return ParametrosEjecucion(**{**valores, **cambios})


def ejecutar_secuencial(parametros):
    ejecutor = EjecutorSecuencial(CASO, parametros)
    ejecutor.ejecutar_todo()
    assert ejecutor.estado is EstadoEjecucion.COMPLETADA
    return ejecutor.acumulador


def ejecutar_multiproceso(parametros):
    coordinador = CoordinadorMultiproceso(CASO, parametros)
    coordinador.iniciar()
    limite = time.monotonic() + 120
    while not coordinador.sondear().estado.terminal:
        if time.monotonic() > limite:
            coordinador.cerrar()
            pytest.fail("La ejecución multiproceso no terminó a tiempo")
        time.sleep(0.01)
    assert coordinador.estado is EstadoEjecucion.COMPLETADA, coordinador.sondear().errores
    return coordinador.acumulador


@pytest.mark.parametrize("trabajadores", [1, 2])
@pytest.mark.parametrize("escenario", ESCENARIOS)
def test_multiproceso_equivale_al_secuencial(escenario, trabajadores):
    cambios = ESCENARIOS[escenario]
    referencia = ejecutar_secuencial(con(trabajadores=1, **cambios))
    paralelo = ejecutar_multiproceso(con(trabajadores=trabajadores, **cambios))

    # Conteos y sumas enteras: idénticos.
    for campo in ("dias", "entregas", "tardias", "jornadas_completas", "retraso_total",
                  "costo_total", "tardias_por_ruta", "entregas_por_ruta"):
        assert getattr(paralelo, campo) == getattr(referencia, campo), campo

    # Medias y porcentajes: iguales dentro de la tolerancia explícita.
    esperado = referencia.indicadores(CASO.meta_jornadas_puntuales)
    obtenido = paralelo.indicadores(CASO.meta_jornadas_puntuales)
    for campo in ("entregas_puntuales_pct", "jornadas_completas_pct", "retraso_promedio", "costo_promedio"):
        assert getattr(obtenido, campo) == pytest.approx(getattr(esperado, campo), rel=0, abs=TOLERANCIA), campo
    assert obtenido.puntual_por_ruta_pct == pytest.approx(esperado.puntual_por_ruta_pct, rel=0, abs=TOLERANCIA)
    assert obtenido.cumple_meta == esperado.cumple_meta


def test_los_escenarios_extremos_dan_lo_esperado():
    sin_incidentes = ejecutar_secuencial(con(1, dias=2_000, probabilidad_incidente=0.0))
    con_incidentes = ejecutar_secuencial(con(1, dias=2_000, probabilidad_incidente=1.0))
    assert sin_incidentes.tardias < con_incidentes.tardias
    assert con_incidentes.jornadas_completas < sin_incidentes.jornadas_completas
