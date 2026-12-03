import random

from simbolicalab.nucleo import tasa_de_deteccion
from simbolicalab.tecnicas.seleccion_modelo import piso_de_error
from simbolicalab.tecnicas.bb_seleccion import bb_seleccion, fuerza_bruta_seleccion
from simbolicalab.tecnicas.variantes_bb import CotaErrorParcial, CotaGolosa, CotaOlvidaLosElegidos


def generar(rng):
    n, m, k = 40, rng.randint(7, 10), rng.choice((2, 3))
    cols = [[rng.gauss(0, 1) for _ in range(n)] for _ in range(m)]
    a, b = rng.sample(range(m), 2)
    y = [2 * cols[a][t] - 3 * cols[b][t] + rng.gauss(0, 0.5) for t in range(n)]
    return cols, y, k


def error_con(cota_de):
    def f(entrada):
        cols, y, k = entrada
        r = bb_seleccion(cols, y, k, cota=None if cota_de is None else cota_de(cols, y, k))
        return float(f"{max(r.error, piso_de_error(y)):.9g}")
    return f


def generar_con_senuelo(rng):
    n = 40
    az = lambda: [rng.gauss(0, 1) for _ in range(n)]
    a, b = az(), az()
    d1 = [x + 0.05 * rng.gauss(0, 1) for x in a]
    d2 = [x + 0.05 * rng.gauss(0, 1) for x in b]
    y = [p + q for p, q in zip(a, b)]
    senuelo = [t + 0.3 * rng.gauss(0, 1) for t in y]
    return [d1, d2, a, b, senuelo] + [az() for _ in range(rng.randint(1, 3))], y, 2


CORRECTO = error_con(None)
EXACTO = lambda e: float(f"{max(fuerza_bruta_seleccion(*e)[1], piso_de_error(e[1])):.9g}")


def test_la_cota_correcta_nunca_difiere_del_exacto():
    d = tasa_de_deteccion(generar, EXACTO, CORRECTO, 80, 0)
    assert d.detectadas == 0


def test_error_parcial_como_cota_poda_el_optimo():
    d = tasa_de_deteccion(generar, EXACTO, error_con(lambda c, y, k: CotaErrorParcial(c, y)), 80, 0)
    assert d.detectadas > 0


def test_olvidar_los_elegidos_en_la_relajacion_poda_el_optimo():
    d = tasa_de_deteccion(generar, EXACTO, error_con(lambda c, y, k: CotaOlvidaLosElegidos(c, y)), 80, 0)
    assert d.detectadas > 0


def test_completar_con_el_goloso_no_es_una_cota_inferior():
    golosa = error_con(lambda c, y, k: CotaGolosa(c, y, k))
    assert tasa_de_deteccion(generar_con_senuelo, EXACTO, golosa, 60, 0).detectadas > 0
    assert tasa_de_deteccion(generar_con_senuelo, EXACTO, CORRECTO, 60, 0).detectadas == 0     
    assert tasa_de_deteccion(generar, EXACTO, golosa, 80, 0).detectadas == 0


def test_las_cotas_invalidas_se_delatan_por_dar_un_error_peor_nunca_mejor():
    """Podar de más solo puede perder el óptimo: el resultado es una solución real, pero peor."""
    rng = random.Random(1)
    for _ in range(40):
        entrada = generar(rng) if rng.random() < 0.5 else generar_con_senuelo(rng)
        exacto = EXACTO(entrada)
        for cota_de in (lambda c, y, k: CotaErrorParcial(c, y), lambda c, y, k: CotaOlvidaLosElegidos(c, y),
                        lambda c, y, k: CotaGolosa(c, y, k)):
            assert error_con(cota_de)(entrada) >= exacto