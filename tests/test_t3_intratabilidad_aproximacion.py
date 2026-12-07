import random
import math

import pytest

from simbolicalab.nucleo import Garantia, Presupuesto, garantia_de
from simbolicalab.intratabilidad import (aplicar_certificado, certificar, certificar_resultado, cota_inferior_biblioteca, terminos_del_solver)
from simbolicalab.tecnicas import benchmarks
from simbolicalab.tecnicas.bb_seleccion import CotaDeRelajacion, bb_seleccion, fuerza_bruta_seleccion
from simbolicalab.tecnicas.seleccion_modelo import piso_de_error
from simbolicalab.intratabilidad.variantes_certificado import certificar_sin_comprobar, cota_con_las_primeras_columnas
from simbolicalab.solvers import SolverGreedy, SolverMedia
from simbolicalab.solvers.bb import SolverBB
from simbolicalab.solvers.combinado import SolverCombinado


BENCH = {b.nombre: b for b in benchmarks()}
SOLVERS = {"greedy": lambda: SolverGreedy(3, 4), "combinado": lambda: SolverCombinado(max_tam=4, k_max=4), "bb": lambda: SolverBB(2, 3)}


def instancia(rng, n, m, ruido=0.5):
    cols = [[rng.gauss(0, 1) for _ in range(n)] for _ in range(m)]
    y = [2 * cols[0][t] - 3 * cols[1 % m][t] + rng.gauss(0, ruido) for t in range(n)]
    return cols, y



def test_la_cota_coincide_con_la_raiz_del_branch_and_bound_con_otra_implementacion():
    rng = random.Random(0)
    for _ in range(40):
        n, m = rng.randint(5, 30), rng.randint(2, 12)
        cols, y = instancia(rng, n, m)
        if rng.random() < 0.4:
            cols.append(list(cols[0]))                                        
        escala = sum(v * v for v in y) / n
        assert abs(cota_inferior_biblioteca(cols, y) - CotaDeRelajacion(cols, y)([], 0)) <= 1e-9 * escala


def test_la_cota_nunca_supera_el_optimo_de_ningun_tamano():
    rng = random.Random(1)
    for _ in range(60):
        n, m = rng.randint(6, 30), rng.randint(2, 9)
        cols, y = instancia(rng, n, m, rng.choice((0.1, 1.0)))
        cota = cota_inferior_biblioteca(cols, y)
        for k in range(1, min(3, m) + 1):
            try:
                assert cota <= fuerza_bruta_seleccion(cols, y, k)[1] + 1e-9 * sum(v * v for v in y) / n
            except ValueError:
                pass


def test_la_cota_dice_algo_cuando_sobran_datos_y_se_anula_cuando_faltan():
    cols, y = instancia(random.Random(2), 80, 10, 1.0)
    assert cota_inferior_biblioteca(cols, y) > 0.1 * piso_de_error(y) * 1e12 * 1e-9     
    cols, y = instancia(random.Random(2), 10, 24, 1.0)
    assert cota_inferior_biblioteca(cols, y) <= 1e-9 * piso_de_error(y) * 1e12



def test_el_certificado_calcula_brecha_razon_y_brecha_relativa():
    y = [1.0, -1.0, 2.0, -2.0, 0.5, -0.5]
    var = sum(v * v for v in y) / len(y)
    c = certificar(0.6, 0.4, y)
    assert c.brecha == pytest.approx(0.2) and c.razon == pytest.approx(1.5) and c.informativo and not c.en_el_piso
    assert c.brecha_relativa == pytest.approx(0.2 / var)


def test_una_cota_mayor_que_el_error_no_es_una_cota_inferior():
    y = [1.0, -1.0, 2.0, -2.0]
    with pytest.raises(ValueError, match="no es una cota inferior"):
        certificar(0.3, 0.5, y)
    assert certificar(0.3, 0.3 + 1e-12, y).cota_inferior == 0.3                    
    with pytest.raises(ValueError):
        certificar(0.3, -0.1, y)
    with pytest.raises(ValueError):
        certificar(math.nan, 0.1, y)


def test_con_la_cota_en_el_piso_no_hay_razon_y_con_el_error_en_el_piso_la_razon_es_uno():
    y = [1.0, -1.0, 2.0, -2.0, 0.5, -0.5]
    sin_info = certificar(0.5, 0.0, y)
    assert sin_info.razon is None and not sin_info.informativo and sin_info.brecha == 0.5
    optimo = certificar(1e-30, 0.0, y)
    assert optimo.en_el_piso and optimo.informativo and optimo.razon == 1.0
    sin_solucion = certificar(math.inf, 0.2, y)
    assert sin_solucion.brecha == math.inf and sin_solucion.razon is None


def test_aplicar_el_certificado_etiqueta_segun_lo_que_dice():
    b = BENCH["kepler_sintetico"]
    s = SolverGreedy(3, 4)
    r = s.resolver(b.datos, b.gramatica, Presupuesto())
    cert = certificar_resultado(s, r, b.datos, b.gramatica)
    aplicar_certificado(r, cert)
    assert garantia_de(r) is Garantia.CERTIFICADO and r.detalle["razon_certificada"] == cert.razon and cert.razon > 1
    b = BENCH["kepler_real"]
    r = SolverGreedy(3, 4).resolver(b.datos, b.gramatica, Presupuesto())
    aplicar_certificado(r, certificar_resultado(SolverGreedy(3, 4), r, b.datos, b.gramatica))
    assert garantia_de(r) is Garantia.SIN_GARANTIA and "certificado" in r.detalle        
    b = BENCH["dos_terminos"]
    s = SolverBB(2, 4)
    r = s.resolver(b.datos, b.gramatica, Presupuesto())
    aplicar_certificado(r, certificar_resultado(s, r, b.datos, b.gramatica))
    assert garantia_de(r) is Garantia.CERTIFICADO and r.detalle["razon_certificada"] == 1.0   



@pytest.mark.parametrize("nombre", list(BENCH))
@pytest.mark.parametrize("solver", list(SOLVERS))
def test_la_biblioteca_reconstruida_es_la_del_solver_y_la_cota_es_valida(nombre, solver):
    b, s = BENCH[nombre], SOLVERS[solver]()
    r = s.resolver(b.datos, b.gramatica, Presupuesto())
    if r.expresion is None:
        pytest.skip("el solver no devolvió nada")
    terminos = terminos_del_solver(s, b.datos, b.gramatica)
    assert len(terminos) == r.detalle["terminos_tras_reducir"]                   
    cert = certificar_resultado(s, r, b.datos, b.gramatica)                      
    assert cert.cota_inferior <= cert.error and cert.brecha >= 0


def test_el_combinado_incluye_los_terminos_espectrales_en_la_cota():
    b = BENCH["oscilador"]
    con, sin = SolverCombinado(max_tam=4, k_max=4), SolverCombinado(max_tam=4, k_max=4, espectral=False)
    assert len(terminos_del_solver(con, b.datos, b.gramatica)) > len(terminos_del_solver(sin, b.datos, b.gramatica))
    r = con.resolver(b.datos, b.gramatica, Presupuesto())
    assert certificar_resultado(con, r, b.datos, b.gramatica).razon < 1.5         


def test_la_cota_de_la_biblioteca_explica_por_que_hace_falta_la_fft():
    b = BENCH["oscilador"]
    y = b.datos.ys
    var = sum((v - sum(y) / len(y)) ** 2 for v in y) / len(y)
    solo_gramatica = SolverCombinado(max_tam=4, k_max=4, espectral=False)
    cota_g = certificar_resultado(solo_gramatica, solo_gramatica.resolver(b.datos, b.gramatica, Presupuesto()), b.datos, b.gramatica).cota_inferior
    cota_e = certificar_resultado(SolverCombinado(max_tam=4, k_max=4), SolverCombinado(max_tam=4, k_max=4).resolver(b.datos, b.gramatica, Presupuesto()),
                                  b.datos, b.gramatica).cota_inferior
    assert cota_g > 0.5 * var and cota_e < 0.1 * var


@pytest.mark.parametrize("nombre,mt,k", [("kepler_sintetico", 4, 2), ("oscilador", 3, 2)])
def test_la_cota_del_branch_and_bound_truncado_mejora_con_el_presupuesto_y_nunca_miente(nombre, mt, k):
    b, s = BENCH[nombre], SolverBB(k, mt)
    pleno = s.resolver(b.datos, b.gramatica, Presupuesto())
    base = certificar_resultado(SolverGreedy(k, mt), pleno, b.datos, b.gramatica).cota_inferior   
    previo, usaron_bb = None, 0
    for fraccion in (0.6, 0.8, 0.9, 0.97, 1.5):
        r = s.resolver(b.datos, b.gramatica, Presupuesto(int(pleno.operaciones * fraccion)))
        if r.expresion is None:
            continue
        c = certificar_resultado(s, r, b.datos, b.gramatica)
        assert c.cota_inferior >= base - 1e-12 and c.cota_inferior <= pleno.error + 1e-9 * max(pleno.error, 1.0)
        if previo is not None:
            assert c.cota_inferior >= previo.cota_inferior - 1e-12                           
        usaron_bb += c.fuente == "branch and bound"
        previo = c
    assert usaron_bb > 0 and previo.razon == pytest.approx(1.0) and previo.brecha < 1e-9 * max(pleno.error, 1.0)


def test_solo_certifica_solvers_con_biblioteca():
    b = BENCH["kepler_real"]
    with pytest.raises(TypeError):
        terminos_del_solver(SolverMedia(), b.datos, b.gramatica)



def test_una_cota_calculada_con_las_primeras_columnas_no_es_inferior():

    def con_senal_en(rng, posiciones):
        cols = [[rng.gauss(0, 1) for _ in range(40)] for _ in range(8)]
        i, j = posiciones(rng)
        return cols, [2 * cols[i][t] - 3 * cols[j][t] + rng.gauss(0, 0.2) for t in range(40)]

    def excesos(posiciones):
        rng, exceso = random.Random(3), 0
        for _ in range(60):
            cols, y = con_senal_en(rng, posiciones)
            optimo = bb_seleccion(cols, y, 2).error
            exceso += cota_con_las_primeras_columnas(cols, y, 2) > optimo * (1 + 1e-6) 
            assert cota_inferior_biblioteca(cols, y) <= optimo + 1e-9  
        return exceso

    assert excesos(lambda rng: tuple(rng.sample(range(8), 2))) > 0
    assert excesos(lambda rng: (0, 1)) == 0


def test_el_certificado_sin_comprobar_acepta_una_cota_falsa_y_el_correcto_no():
    y = [1.0, -1.0, 2.0, -2.0]
    assert certificar_sin_comprobar(0.3, 0.5, y).razon < 1                     
    with pytest.raises(ValueError):
        certificar(0.3, 0.5, y)