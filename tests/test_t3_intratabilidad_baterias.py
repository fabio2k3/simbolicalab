import dataclasses
import importlib
import inspect

from simbolicalab.intratabilidad import BATERIAS, ResultadoBateria, correr, correr_todas
from simbolicalab.intratabilidad.baterias import _instancias_mochila
from simbolicalab.tecnicas.mochila import mochila_dp
from simbolicalab.tecnicas.variantes_mochila import mochila_golosa_sin_objeto_solo

MODULOS = ["simbolicalab.intratabilidad.variantes_defectuosas", "simbolicalab.intratabilidad.variantes_certificado",
           "simbolicalab.tecnicas.variantes_bb", "simbolicalab.tecnicas.variantes_mochila", "simbolicalab.tecnicas.variantes_aleatorios"]


def _variantes_publicas():
    nombres = set()
    for m in MODULOS:
        mod = importlib.import_module(m)
        for nombre, obj in inspect.getmembers(mod):
            if not nombre.startswith("_") and (inspect.isfunction(obj) or inspect.isclass(obj)) and obj.__module__ == mod.__name__:
                nombres.add(f"{m.rsplit('.', 1)[1]}.{nombre}")
    return nombres


def test_toda_variante_defectuosa_tiene_su_bateria_y_ninguna_bateria_sobra():
    assert {b.variante for b in BATERIAS} == _variantes_publicas()
    assert len(BATERIAS) == len({b.id for b in BATERIAS}) == len({b.variante for b in BATERIAS}) == 22


def test_todas_las_baterias_pasan_en_verde_la_correcta_y_en_rojo_la_rota():
    resultados = correr_todas()
    assert len(resultados) == len(BATERIAS)
    for r in resultados:
        assert isinstance(r, ResultadoBateria)
        assert r.correcta_en_verde, f"{r.id}: la versión correcta no coincide con el oráculo en {r.fallos_correcta} entradas"
        assert r.rota_en_rojo, f"{r.id}: la versión rota no se detectó"
        assert r.ok and r.primer_contraejemplo is not None and r.entradas > 0


def test_cada_bateria_dice_que_error_planta_y_con_que_entradas_se_delata():
    assert all(b.error_plantado and b.se_delata_con and b.entradas() for b in BATERIAS)


# ------------------------------------------------------------------ el corredor mismo funciona

def _bateria(id):
    return next(b for b in BATERIAS if b.id == id)


def test_si_se_intercambian_la_correcta_y_la_rota_el_corredor_lo_nota():
    b = _bateria("mochila_bb_sin_ordenar")
    al_reves = dataclasses.replace(b, correcta=b.rota, rota=b.correcta)
    r = correr(al_reves)
    assert not r.correcta_en_verde and not r.rota_en_rojo and not r.ok


def test_el_primer_contraejemplo_es_una_entrada_donde_la_rota_falla_de_verdad():
    b = _bateria("mochila_bb_sin_ordenar")
    r = correr(b)
    assert b.rota(r.primer_contraejemplo) != b.oraculo(r.primer_contraejemplo) and b.correcta(r.primer_contraejemplo) == b.oraculo(r.primer_contraejemplo)


def test_una_bateria_solo_de_entradas_comodas_deja_pasar_el_error():
    """La golosa sin el objeto solo se delata únicamente con la instancia construida: sin ella, la batería queda en verde."""
    b = _bateria("golosa_sin_objeto_solo")
    comodas = [e for e in b.entradas() if mochila_golosa_sin_objeto_solo(*e).valor >= mochila_dp(*e).valor / 2]
    sin_la_construida = dataclasses.replace(b, entradas=lambda: _instancias_mochila(6, 200))
    assert correr(sin_la_construida).fallos_rota == 0                                # el error pasa desapercibido
    assert correr(b).fallos_rota == len(b.entradas()) - len(comodas) >= 1             # con ella, aparece


def test_el_error_que_solo_se_ve_con_entradas_sin_respuesta_se_pierde_si_la_bateria_no_las_tiene():
    b = _bateria("binaria_sin_centinela")
    solo_con_respuesta = dataclasses.replace(b, entradas=lambda: [(s, k) for s in range(1, 13) for k in range(1, s + 1)])
    assert correr(solo_con_respuesta).fallos_rota == 0 and correr(b).fallos_rota > 0


def test_una_bateria_solo_esta_bien_si_se_cumplen_las_dos_condiciones_a_la_vez():
    b = _bateria("mochila_bb_sin_ordenar")
    correcta_rota = correr(dataclasses.replace(b, correcta=b.rota))                   # la 'correcta' es la defectuosa
    assert not correcta_rota.correcta_en_verde and correcta_rota.rota_en_rojo and not correcta_rota.ok
    rota_correcta = correr(dataclasses.replace(b, rota=b.correcta))                   # la 'rota' es la correcta
    assert rota_correcta.correcta_en_verde and not rota_correcta.rota_en_rojo and not rota_correcta.ok
