import datetime

import pytest

from simbolicalab.intratabilidad import AFIRMACIONES, Estado, obtener, por_estado


def test_hay_las_afirmaciones_esperadas():
    assert set(AFIRMACIONES) == {"rs_np_dura", "ussp_np_completo", "rs_np_dura_steiner", "eth_refutada_2026"}


def test_solo_lo_publicado_es_un_hecho():
    assert obtener("rs_np_dura").estado is Estado.PUBLICADA and obtener("rs_np_dura").es_hecho
    assert obtener("ussp_np_completo").estado is Estado.PUBLICADA and obtener("ussp_np_completo").es_hecho
    assert obtener("rs_np_dura_steiner").estado is Estado.PREPRINT and not obtener("rs_np_dura_steiner").es_hecho
    assert obtener("eth_refutada_2026").estado is Estado.MANUSCRITO and not obtener("eth_refutada_2026").es_hecho


def test_cada_afirmacion_tiene_fuente_fecha_valida_y_enunciado():
    for a in AFIRMACIONES.values():
        assert a.fuente and a.enunciado
        datetime.date.fromisoformat(a.consultada)
        assert a.id in AFIRMACIONES


def test_la_etiqueta_incluye_el_estado():
    assert "[publicada]" in obtener("rs_np_dura").etiqueta()
    assert "[manuscrito]" in obtener("eth_refutada_2026").etiqueta()


def test_obtener_desconocida_lista_las_opciones():
    with pytest.raises(KeyError, match="rs_np_dura"):
        obtener("no_existe")


def test_por_estado_particiona_el_registro():
    todas = [a for e in Estado for a in por_estado(e)]
    assert sorted(a.id for a in todas) == sorted(AFIRMACIONES)