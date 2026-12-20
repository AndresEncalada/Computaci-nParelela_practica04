"""Pruebas del comparador de ejecuciones secuenciales y multiproceso."""

import pytest

from distribucion.acumulador import Indicadores
from distribucion.estado import EstadoEjecucion
from distribucion.gui.comparador import ComparadorEjecuciones, RegistroEjecucion
from distribucion.parametros import ParametrosEjecucion


def _indicadores_ejemplo() -> Indicadores:
    return Indicadores(
        dias=100,
        entregas_puntuales_pct=96.5,
        jornadas_completas_pct=85.0,
        retraso_promedio=0.45,
        costo_promedio=126.3,
        puntual_por_ruta_pct=(98.0, 95.0),
        tardias_por_ruta=(12, 30),
        cumple_meta=False,
    )


def _parametros(dias: int = 100, trabajadores: int = 2) -> ParametrosEjecucion:
    return ParametrosEjecucion(
        dias=dias,
        semilla=2026,
        trabajadores=trabajadores,
        tamano_lote=20,
        probabilidad_incidente=0.10,
        demora_incidente=20,
    )


def test_compara_secuencial_y_multiproceso_equivalentes() -> None:
    comp = ComparadorEjecuciones()
    ind = _indicadores_ejemplo()
    comp.registrar(
        RegistroEjecucion(
            modo="secuencial",
            parametros=_parametros(trabajadores=1),
            estado=EstadoEjecucion.COMPLETADA,
            dias_completados=100,
            segundos=2.0,
            indicadores=ind,
        )
    )
    comp.registrar(
        RegistroEjecucion(
            modo="multiproceso",
            parametros=_parametros(trabajadores=2),
            estado=EstadoEjecucion.COMPLETADA,
            dias_completados=100,
            segundos=1.0,
            indicadores=ind,
        )
    )

    res = comp.comparar()
    assert res is not None
    assert res.equivalentes is True
    assert res.aceleramiento == pytest.approx(2.0)
    assert res.eficiencia == pytest.approx(1.0)


def test_cancelada_no_se_usa_para_comparacion() -> None:
    comp = ComparadorEjecuciones()
    comp.registrar(
        RegistroEjecucion(
            modo="secuencial",
            parametros=_parametros(trabajadores=1),
            estado=EstadoEjecucion.COMPLETADA,
            dias_completados=100,
            segundos=2.0,
            indicadores=_indicadores_ejemplo(),
        )
    )
    comp.registrar(
        RegistroEjecucion(
            modo="multiproceso",
            parametros=_parametros(trabajadores=2),
            estado=EstadoEjecucion.CANCELADA,
            dias_completados=40,
            segundos=0.5,
            indicadores=_indicadores_ejemplo(),
        )
    )

    assert comp.ultimo_multiproceso is None
    assert comp.comparar() is None
