"""Prueba 1 del enunciado: una jornada pequeña verificada a mano.

Los valores se controlan de dos formas:
- con un generador falso que devuelve valores escritos a mano y registra el orden
  en que se le piden;
- con el generador real y rangos de un solo valor (mínimo = máximo) y
  probabilidad 0 o 1, para que el resultado no dependa del azar.
"""

import random
from pathlib import Path

import pytest

from distribucion.configuracion import ConfiguracionCaso
from distribucion.parametros import ParametrosEjecucion
from distribucion.simulador import SimuladorJornada


def caso_pequeno(viajes, descarga=(10, 20)):
    """Un vehículo, salida 08:00, límite 12:00 y una parada por rango de viaje."""
    origenes = ["DEP"] + [f"C{i}" for i in range(1, len(viajes))]
    return ConfiguracionCaso.desde_dict({
        "hora_salida": "08:00",
        "hora_limite": "12:00",
        "descarga_min_minutos": descarga[0],
        "descarga_max_minutos": descarga[1],
        "probabilidad_incidente": 0.1,
        "demora_incidente_minutos": 20,
        "costo_vehiculo_usd": 60,
        "penalizacion_entrega_tardia_usd": 15,
        "meta_jornadas_puntuales": 0.95,
        "dias": 1,
        "semilla_base": 0,
        "trabajadores": 1,
        "tamano_lote": 1,
        "rutas": [{
            "vehiculo_id": "V1",
            "paradas": [
                {"cliente_id": f"C{i + 1}", "origen_id": origen,
                 "viaje_min_minutos": vmin, "viaje_max_minutos": vmax}
                for i, (origen, (vmin, vmax)) in enumerate(zip(origenes, viajes))
            ],
        }],
    })


def parametros(probabilidad=0.1, demora=20, semilla=0):
    return ParametrosEjecucion(
        dias=1, semilla=semilla, trabajadores=1, tamano_lote=1,
        probabilidad_incidente=probabilidad, demora_incidente=demora,
    )


class GeneradorControlado:
    """Devuelve valores fijados de antemano y anota cada sorteo pedido."""

    def __init__(self, valores):
        self._valores = iter(valores)
        self.sorteos = []

    def randint(self, minimo, maximo):
        self.sorteos.append(("randint", minimo, maximo))
        valor = next(self._valores)
        assert minimo <= valor <= maximo
        return valor

    def random(self):
        self.sorteos.append(("random",))
        return next(self._valores)


def test_jornada_calculada_a_mano():
    # Parada 1: 08:00 + 100 viaje + 20 incidente (0.05 < 0.1) + 20 descarga = 10:20, puntual.
    # Parada 2: 10:20 +  80 viaje +  0 (0.50 >= 0.1)          + 20 descarga = 12:00, puntual (límite inclusivo).
    # Parada 3: 12:00 +  10 viaje + 20 incidente (0.00 < 0.1) + 15 descarga = 12:45, tarde por 45 min.
    caso = caso_pequeno([(50, 150), (50, 150), (5, 15)])
    generador = GeneradorControlado([100, 0.05, 20, 80, 0.50, 20, 10, 0.0, 15])
    simulador = SimuladorJornada(caso, parametros(), crear_generador=lambda semilla: generador)

    resultado = simulador.simular(0)

    assert resultado.horas_entrega == ((620, 720, 765),)
    assert resultado.tardias_por_ruta == (1,)
    assert resultado.tardias == 1
    assert resultado.puntuales == 2
    assert resultado.retraso_total == 45
    assert resultado.costo == 60 + 15  # un vehículo y una entrega tardía
    assert not resultado.completa


def test_un_minuto_despues_del_limite_es_tarde():
    caso = caso_pequeno([(240, 240)], descarga=(1, 1))  # 08:00 + 240 + 1 = 12:01
    resultado = SimuladorJornada(caso, parametros(probabilidad=0)).simular(0)

    assert resultado.horas_entrega == ((721,),)
    assert (resultado.tardias, resultado.retraso_total, resultado.costo) == (1, 1, 75)


def test_valores_fijos_con_el_generador_real():
    caso = caso_pequeno([(30, 30), (40, 40)], descarga=(10, 10))

    sin_incidentes = SimuladorJornada(caso, parametros(probabilidad=0)).simular(7)
    con_incidentes = SimuladorJornada(caso, parametros(probabilidad=1, demora=200)).simular(7)

    assert sin_incidentes.horas_entrega == ((520, 570),)  # 08:40 y 09:30
    assert sin_incidentes.completa and sin_incidentes.costo == 60
    assert con_incidentes.horas_entrega == ((720, 970),)  # 12:00 exacto y 16:10
    assert con_incidentes.retraso_total == 250
    assert con_incidentes.costo == 75


@pytest.mark.parametrize("probabilidad", [0, 1])
def test_siempre_sortea_viaje_incidente_y_descarga_en_ese_orden(probabilidad):
    caso = caso_pequeno([(1, 9), (2, 8)], descarga=(10, 20))
    generador = GeneradorControlado([5, 0.5, 15, 6, 0.5, 12])
    SimuladorJornada(
        caso, parametros(probabilidad=probabilidad), crear_generador=lambda semilla: generador
    ).simular(0)

    assert generador.sorteos == [
        ("randint", 1, 9), ("random",), ("randint", 10, 20),
        ("randint", 2, 8), ("random",), ("randint", 10, 20),
    ]


def test_la_semilla_es_la_base_mas_el_id_del_dia():
    semillas = []

    def registrar(semilla):
        semillas.append(semilla)
        return random.Random(semilla)

    simulador = SimuladorJornada(caso_pequeno([(1, 9)]), parametros(semilla=2026), registrar)
    simulador.simular(0)
    simulador.simular(41)

    assert semillas == [2026, 2067]


def test_cada_dia_es_independiente_del_orden_de_ejecucion():
    caso = caso_pequeno([(1, 60), (1, 60), (1, 60)])
    simulador = SimuladorJornada(caso, parametros(probabilidad=0.5, semilla=2026))

    en_orden = [simulador.simular(dia) for dia in range(10)]
    al_reves = [simulador.simular(dia) for dia in reversed(range(10))]

    assert en_orden == list(reversed(al_reves))
    assert len({r.horas_entrega for r in en_orden}) > 1  # días distintos dan resultados distintos


def test_caso_original_recorre_ambos_vehiculos():
    caso = ConfiguracionCaso.desde_archivo(Path(__file__).resolve().parent.parent / "caso_distribucion.json")
    resultado = SimuladorJornada(caso, caso.parametros_iniciales).simular(0)

    assert [len(horas) for horas in resultado.horas_entrega] == [6, 6]
    assert resultado.puntuales + resultado.tardias == 12
    assert resultado.costo == 120 + 15 * resultado.tardias
