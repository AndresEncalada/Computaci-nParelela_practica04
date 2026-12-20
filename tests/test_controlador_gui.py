"""Pruebas del controlador de GUI y validación 4 (cierre seguro con trabajadores activos)."""

import multiprocessing
from pathlib import Path
import time

import pytest

from distribucion.configuracion import ConfiguracionCaso
from distribucion.errores import ParametrosInvalidos
from distribucion.estado import EstadoEjecucion
from distribucion.gui.controlador import ControladorGUI, parsear_parametros_texto
from distribucion.parametros import ParametrosEjecucion

CASO_PATH = Path("caso_distribucion.json")


def test_parsear_parametros_texto_valido() -> None:
    params = parsear_parametros_texto(
        {
            "dias": "100",
            "semilla": "2026",
            "trabajadores": "2",
            "tamano_lote": "25",
            "probabilidad_incidente": "0,10",
            "demora_incidente": "20",
        }
    )
    assert params.dias == 100
    assert params.probabilidad_incidente == pytest.approx(0.10)


@pytest.mark.parametrize(
    "campo,valor",
    [
        ("dias", "0"),
        ("dias", "abc"),
        ("semilla", "-1"),
        ("trabajadores", "0"),
        ("tamano_lote", ""),
        ("probabilidad_incidente", "1.5"),
        ("demora_incidente", "-5"),
    ],
)
def test_parsear_parametros_texto_invalido(campo: str, valor: str) -> None:
    base = {
        "dias": "100",
        "semilla": "2026",
        "trabajadores": "2",
        "tamano_lote": "25",
        "probabilidad_incidente": "0.10",
        "demora_incidente": "20",
    }
    base[campo] = valor
    with pytest.raises(ParametrosInvalidos):
        parsear_parametros_texto(base)


def test_controlador_impide_ejecuciones_superpuestas_y_compara_modos() -> None:
    caso = ConfiguracionCaso.desde_archivo(CASO_PATH)
    ctrl = ControladorGUI(caso)
    params = ParametrosEjecucion(
        dias=50,
        semilla=2026,
        trabajadores=2,
        tamano_lote=10,
        probabilidad_incidente=0.10,
        demora_incidente=20,
    )

    inst = ctrl.iniciar_secuencial(params)
    assert inst.en_curso is True
    with pytest.raises(RuntimeError):
        ctrl.iniciar_multiproceso(params)

    while inst.en_curso:
        inst = ctrl.avanzar(bloque_secuencial=20)
    assert inst.estado is EstadoEjecucion.COMPLETADA
    assert inst.dias_completados == 50

    inst = ctrl.iniciar_multiproceso(params)
    while inst.en_curso:
        time.sleep(0.01)
        inst = ctrl.avanzar()
    assert inst.estado is EstadoEjecucion.COMPLETADA
    assert inst.comparacion is not None
    assert inst.comparacion.equivalentes is True


def test_cierre_con_trabajadores_activos_no_deja_procesos_vivos() -> None:
    """Validación 4: cerrar la aplicación con trabajadores activos no deja hijos vivos."""
    caso = ConfiguracionCaso.desde_archivo(CASO_PATH)
    ctrl = ControladorGUI(caso)
    params = ParametrosEjecucion(
        dias=20_000,
        semilla=2026,
        trabajadores=2,
        tamano_lote=50,
        probabilidad_incidente=0.10,
        demora_incidente=20,
    )

    inst = ctrl.iniciar_multiproceso(params)
    assert inst.en_curso is True
    assert len(inst.pids) == 2

    ctrl.cerrar()
    assert ctrl.en_curso is False
    assert multiprocessing.active_children() == []
