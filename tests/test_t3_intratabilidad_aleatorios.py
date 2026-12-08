import math
import random
from functools import lru_cache

import pytest

from simbolicalab.intratabilidad.aleatorios import (Corrida, Resumen, corridas_esperadas, curva_de_exito, es_exito,
                                                    exito_predicho_por_reparto, optimo_exacto, prob_exito_con_reinicios,
                                                    reinicios_con_confianza, reinicios_necesarios, repetir, resumir, wilson)
from simbolicalab.nucleo import Presupuesto
from simbolicalab.rs import Const, Gramatica, Op, Var, a_cadena, enumerar, error_cuadratico_medio, evaluar
from simbolicalab.rs.datos import Datos
from simbolicalab.solvers.aleatorio import SolverAleatorio
from simbolicalab.solvers.genetico import SolverGenetico
from simbolicalab.solvers.recocido import SolverRecocido
from simbolicalab.tecnicas.seleccion_modelo import piso_de_error

G = Gramatica()
X = Var("x")
XS = tuple(float(i) for i in range(1, 9))


def datos(ley, ruido=0.0, semilla=0):
    rng = random.Random(semilla)
    return Datos(xs=XS, ys=tuple(evaluar(ley, {"x": x}) + (rng.gauss(0, ruido) if ruido else 0.0) for x in XS), nombre_x="x", nombre="t")


AGUJA = datos(Op("-", (Op("/", (Const(2.0), X)), Const(2.0))))                   
FACIL = datos(Op("*", (X, Op("sqrt", (X,)))))                                  
RUIDO = datos(Op("-", (Op("*", (X, X)), Const(1.0))), 0.8, 3)
FABRICAS = {
    "recocido": lambda m: (lambda s: SolverRecocido(m, pasos=10 ** 9, semilla=s)),
    "genetico": lambda m: (lambda s: SolverGenetico(m, poblacion=30, generaciones=10 ** 6, semilla=s)),
    "aleatorio": lambda m: (lambda s: SolverAleatorio(m, pasos=10 ** 9, semilla=s)),
}


@lru_cache(maxsize=None)
def experimento(instancia, tope, presupuesto, semillas=40):
    d = {"AGUJA": AGUJA, "FACIL": FACIL, "RUIDO": RUIDO}[instancia]
    optimo = 0.0 if instancia != "RUIDO" else optimo_exacto(d, G, tope)[0]
    return {n: resumir(repetir(f(tope), d, G, Presupuesto(presupuesto), range(semillas), optimo)) for n, f in FABRICAS.items()}



def test_wilson_valores_conocidos_y_propiedades():
    lo, hi = wilson(5, 10)
    assert lo == pytest.approx(0.2366, abs=1e-3) and hi == pytest.approx(0.7634, abs=1e-3)
    assert wilson(0, 10)[0] == 0.0 and wilson(10, 10)[1] == 1.0 and wilson(0, 0) == (0.0, 1.0)
    for e, n in [(1, 10), (7, 20), (19, 40), (300, 1000)]:
        lo, hi = wilson(e, n)
        assert 0 <= lo <= e / n <= hi <= 1
    anchos = [wilson(n // 2, n)[1] - wilson(n // 2, n)[0] for n in (10, 40, 160, 640)]
    assert anchos == sorted(anchos, reverse=True)                                 


def test_es_exito_trata_como_igual_todo_lo_que_esta_bajo_el_piso():
    assert es_exito(1e-30, 0.0, 1e-12) and es_exito(0.0, 0.0, 1e-12) and not es_exito(1e-6, 0.0, 1e-12)
    assert es_exito(0.5755, 0.5755, 1e-12) and es_exito(0.5755 * (1 + 1e-10), 0.5755, 1e-12) and not es_exito(0.6, 0.5755, 1e-12)



def test_las_cuentas_de_la_geometrica():
    assert corridas_esperadas(0.25) == 4 and corridas_esperadas(1.0) == 1 and corridas_esperadas(0.0) == math.inf
    assert prob_exito_con_reinicios(0.3, 3) == pytest.approx(1 - 0.7 ** 3) and prob_exito_con_reinicios(0.3, 0) == 0
    assert reinicios_necesarios(0.5, 0.01) == 7 and reinicios_necesarios(1.0, 0.01) == 1 and reinicios_necesarios(0.0, 0.1) == math.inf
    for p in (0.05, 0.2, 0.5, 0.9):
        for delta in (0.5, 0.1, 0.001):
            k = reinicios_necesarios(p, delta)
            assert (1 - p) ** k <= delta < (1 - p) ** (k - 1) or k == 1          


@pytest.mark.parametrize("malo", [lambda: corridas_esperadas(1.5), lambda: prob_exito_con_reinicios(-0.1, 2),
                                  lambda: prob_exito_con_reinicios(0.5, -1), lambda: reinicios_necesarios(0.5, 0.0),
                                  lambda: reinicios_necesarios(0.5, 1.0)])
def test_las_cuentas_validan_sus_argumentos(malo):
    with pytest.raises(ValueError):
        malo()


def test_con_confianza_se_piden_mas_reinicios_que_con_la_estimacion_puntual_y_con_cero_exitos_no_hay_cota():
    assert reinicios_con_confianza(30, 60, 0.01) > reinicios_necesarios(0.5, 0.01)
    assert reinicios_con_confianza(0, 20, 0.1) == math.inf                  


def test_repartir_el_presupuesto_ayuda_solo_si_el_exito_tiene_rendimientos_decrecientes():
    def curva(tasas):
        return [(b, Resumen(100, int(t * 100), t, (0, 1), 0, 0, 0, 0, None)) for b, t in tasas]
    concava = curva([(1000, 0.5), (2000, 0.7), (4000, 0.8)])
    lineal = curva([(1000, 0.1), (2000, 0.2), (4000, 0.4)])
    pc, pl = exito_predicho_por_reparto(concava, 4000, (1, 2, 4)), exito_predicho_por_reparto(lineal, 4000, (1, 2, 4))
    assert max(pc, key=pc.get) == 4 and pc[1] == 0.8 and pc[2] == pytest.approx(0.91)
    assert max(pl, key=pl.get) == 1 and pl[1] == 0.4
    assert exito_predicho_por_reparto(lineal, 500, (1,)) == {1: 0.0}           



def test_optimo_exacto_es_el_menor_error_de_todo_el_espacio():
    opt, e = optimo_exacto(RUIDO, G, 4)
    assert opt == pytest.approx(min(error_cuadratico_medio(x, RUIDO) for x in enumerar(G, 4)))
    assert error_cuadratico_medio(e, RUIDO) == pytest.approx(opt)
    assert optimo_exacto(RUIDO, G, 5)[0] == pytest.approx(0.5755, abs=1e-3) and a_cadena(optimo_exacto(RUIDO, G, 5)[1]) == "(x * x) - 1"


def test_repetir_y_resumir_tienen_campos_coherentes():
    cs = repetir(FABRICAS["recocido"](5), AGUJA, G, Presupuesto(8000), range(12), 0.0)
    assert [c.semilla for c in cs] == list(range(12)) and all(isinstance(c, Corrida) for c in cs)
    for c in cs:
        assert c.exito == (c.ops_hasta_exito is not None)
        if c.exito:
            assert c.ops_hasta_exito <= c.operaciones and c.error <= piso_de_error(AGUJA.ys)
        else:
            assert c.error > piso_de_error(AGUJA.ys)
    r = resumir(cs)
    assert r.n == 12 and r.exitos == sum(c.exito for c in cs) and r.tasa == r.exitos / 12
    assert r.intervalo == wilson(r.exitos, 12) and r.mejor_error <= r.error_mediano <= r.peor_error
    with pytest.raises(ValueError):
        resumir([])


def test_la_curva_de_exito_devuelve_un_resumen_por_presupuesto():
    cur = curva_de_exito(FABRICAS["recocido"](5), AGUJA, G, [1000, 8000], range(10), 0.0)
    assert [b for b, _ in cur] == [1000, 8000] and all(r.n == 10 for _, r in cur)



def test_cuando_el_optimo_es_escaso_el_recocido_y_la_genetica_le_ganan_al_azar():
    r = experimento("AGUJA", 5, 8000)
    assert r["recocido"].exitos >= 12 and r["genetico"].exitos >= 7 and r["aleatorio"].exitos <= 7
    assert r["recocido"].intervalo[0] > r["aleatorio"].intervalo[1]               
    assert r["recocido"].exitos >= 3 * max(r["aleatorio"].exitos, 1) and r["genetico"].exitos >= 2 * max(r["aleatorio"].exitos, 1)


def test_con_muchas_representaciones_de_la_ley_la_ventaja_sobre_el_azar_no_es_significativa():
    r = experimento("FACIL", 6, 6000)
    assert all(r[n].tasa >= 0.5 for n in r)                                         
    assert r["recocido"].intervalo[0] <= r["aleatorio"].intervalo[1]                
    assert r["genetico"].intervalo[0] <= r["aleatorio"].intervalo[1]


def test_con_ruido_ninguna_heuristica_supera_al_optimo_y_la_ventaja_es_modesta():
    r = experimento("RUIDO", 5, 6000)
    opt = optimo_exacto(RUIDO, G, 5)[0]
    assert all(r[n].mejor_error >= opt * (1 - 1e-9) for n in r)                    
    assert r["recocido"].intervalo[0] <= r["aleatorio"].intervalo[1]


def test_con_poco_presupuesto_fallan_con_probabilidad_positiva_y_su_error_no_tiene_razon():
    r = experimento("AGUJA", 5, 2000)
    piso = piso_de_error(AGUJA.ys)
    for n in ("recocido", "genetico"):
        assert 0 < r[n].exitos < r[n].n                                     
        assert r[n].peor_error > 1e6 * piso                                  


def test_mas_presupuesto_sube_la_tasa_de_exito():
    chico, grande = experimento("AGUJA", 5, 2000), experimento("AGUJA", 5, 8000)
    assert grande["recocido"].exitos > chico["recocido"].exitos and grande["genetico"].exitos > chico["genetico"].exitos



def test_la_formula_de_reinicios_coincide_con_grupos_de_corridas_independientes():
    cs = repetir(lambda s: SolverRecocido(5, pasos=10 ** 9, semilla=7000 + s), AGUJA, G, Presupuesto(8000), range(160), 0.0)
    ok = [c.exito for c in cs]
    p = sum(ok) / len(ok)
    assert 0.2 < p < 0.5
    for k in (2, 4):
        grupos = [any(ok[i * k:(i + 1) * k]) for i in range(len(ok) // k)]
        assert abs(sum(grupos) / len(grupos) - prob_exito_con_reinicios(p, k)) < 0.12