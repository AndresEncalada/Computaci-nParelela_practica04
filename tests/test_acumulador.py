import pickle

import pytest

from distribucion.acumulador import Acumulador
from distribucion.simulador import ResultadoJornada


def jornada(id_dia, tardias_por_ruta, retraso=0, entregas_por_ruta=3):
    horas = tuple((0,) * entregas_por_ruta for _ in tardias_por_ruta)
    costo = 60 * len(tardias_por_ruta) + 15 * sum(tardias_por_ruta)
    return ResultadoJornada(id_dia, horas, tuple(tardias_por_ruta), retraso, costo)


def acumular(*jornadas):
    acumulador = Acumulador(numero_rutas=2)
    for resultado in jornadas:
        acumulador.agregar(resultado)
    return acumulador


def test_suma_los_enteros_de_cada_jornada():
    acumulador = acumular(jornada(0, (0, 0)), jornada(1, (1, 2), retraso=40))

    assert acumulador.dias == 2
    assert acumulador.entregas == 12
    assert acumulador.puntuales == 9
    assert acumulador.tardias == 3
    assert acumulador.jornadas_completas == 1
    assert acumulador.retraso_total == 40
    assert acumulador.costo_total == 120 + 165
    assert acumulador.tardias_por_ruta == [1, 2]
    assert acumulador.entregas_por_ruta == [6, 6]


def test_indicadores():
    acumulador = acumular(
        jornada(0, (0, 0)), jornada(1, (0, 0)), jornada(2, (0, 0)), jornada(3, (1, 0), retraso=12)
    )
    indicadores = acumulador.indicadores(meta=0.95)

    assert indicadores.dias == 4
    assert indicadores.entregas_puntuales_pct == pytest.approx(100 * 23 / 24)
    assert indicadores.jornadas_completas_pct == pytest.approx(75.0)
    assert indicadores.retraso_promedio == pytest.approx(12 / 24)
    assert indicadores.costo_promedio == pytest.approx((4 * 120 + 15) / 4)
    assert indicadores.puntual_por_ruta_pct == pytest.approx((100 * 11 / 12, 100.0))
    assert indicadores.tardias_por_ruta == (1, 0)
    assert indicadores.cumple_meta is False


def test_la_meta_se_alcanza_con_el_porcentaje_justo():
    acumulador = acumular(*[jornada(i, (0, 0)) for i in range(19)], jornada(19, (1, 0)))
    assert acumulador.indicadores(meta=0.95).cumple_meta is True  # 19 de 20 = 95 %


def test_sin_dias_no_hay_indicadores():
    assert Acumulador(numero_rutas=2).indicadores(meta=0.95) is None


def test_combinar_equivale_a_acumular_todo_junto():
    jornadas = [jornada(i, (i % 2, i % 3), retraso=i) for i in range(10)]
    total = acumular(*jornadas)
    por_partes = acumular(*jornadas[:4])
    por_partes.combinar(acumular(*jornadas[4:]))

    assert por_partes == total


def test_combinar_rechaza_otra_cantidad_de_rutas():
    with pytest.raises(ValueError):
        Acumulador(numero_rutas=2).combinar(Acumulador(numero_rutas=3))


def test_se_puede_serializar_para_enviarlo_entre_procesos():
    acumulador = acumular(jornada(0, (1, 0), retraso=5))
    assert pickle.loads(pickle.dumps(acumulador)) == acumulador


def test_la_meta_no_se_redondea():
    acumulador = acumular(*[jornada(i, (0, 0)) for i in range(19)], jornada(19, (1, 0)))
    assert acumulador.indicadores(meta=0.955).cumple_meta is False
