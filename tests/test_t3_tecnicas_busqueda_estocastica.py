import math
import random

import pytest

from simbolicalab.nucleo import Contador, PresupuestoAgotado
from simbolicalab.rs import Const, Gramatica, Op, Var, error_cuadratico_medio, evaluar, tamano
from simbolicalab.rs.datos import Datos
from simbolicalab.rs.invariantes import bien_formada
from simbolicalab.tecnicas.busqueda_estocastica import Evaluador, ResultadoEstocastico, reiniciar
from simbolicalab.tecnicas.genetica import Genetica, busqueda_aleatoria, programacion_genetica
from simbolicalab.tecnicas.recocido import Recocido, recocido
from simbolicalab.tecnicas.seleccion_modelo import piso_de_error

G = Gramatica()
X = Var("x")
XS = tuple(float(i) for i in range(1, 9))


def datos(ley, ruido=0.0, semilla=0):
    rng = random.Random(semilla)
    return Datos(xs=XS, ys=tuple(evaluar(ley, {"x": x}) + (rng.gauss(0, ruido) if ruido else 0.0) for x in XS), nombre_x="x", nombre="t")


AGUJA = datos(Op("-", (Op("/", (Const(2.0), X)), Const(2.0))))                  # (2 / x) - 2: 5 nodos, una sola representación
RUIDO = datos(Op("-", (Op("*", (X, X)), Const(1.0))), 0.8, 3)                    # con ruido el óptimo exacto no llega al piso
PISO_A = piso_de_error(AGUJA.ys)


# ------------------------------------------------------------------ el evaluador

def test_el_evaluador_memoriza_y_no_cobra_dos_veces():
    c = Contador()
    ev = Evaluador(AGUJA, "ecm", c)
    e = Op("sqrt", (X,))
    ev.error(e)
    antes = c.total
    assert antes == tamano(e) * len(AGUJA) and ev.evaluaciones == 1
    assert ev.error(e) == ev.error(e) and c.total == antes and ev.evaluaciones == 1


def test_una_evaluacion_que_agota_el_presupuesto_no_se_memoriza():
    ev = Evaluador(AGUJA, "ecm", Contador(5))
    with pytest.raises(PresupuestoAgotado):
        ev.error(Op("sqrt", (X,)))
    assert ev.evaluaciones == 0 and ev.mejor is None


def test_lo_mejor_visto_mejora_por_error_y_desempata_por_tamano():
    exacto = datos(X)                                                             # y = x
    grande, chico, malo = Op("*", (X, Const(1.0))), X, Op("+", (X, Const(1.0)))
    for orden in ([grande, chico], [chico, grande]):
        ev = Evaluador(exacto, "ecm", Contador())
        for e in orden:
            ev.error(e)
        assert ev.mejor == chico and ev.en_el_piso                                # igual error: gana el más chico
    ev = Evaluador(exacto, "ecm", Contador())
    ev.error(malo)
    ev.error(chico)
    assert ev.mejor == chico and [h[1] > 0 for h in ev.historial] == [True, False]
    ops = [h[0] for h in ev.historial]
    assert ops == sorted(ops) and ev.historial[-1][3] == chico


def test_la_energia_es_el_log_del_error_con_piso_y_parsimonia():
    ev = Evaluador(datos(X), "ecm", Contador())
    grande, chico = Op("*", (X, Const(1.0))), X
    assert ev.energia(grande) == ev.energia(chico) == math.log(ev.piso)           # ambos al piso: indistinguibles
    assert ev.energia(grande, 0.1) == pytest.approx(math.log(ev.piso) + 0.3)
    roto = Op("/", (Const(1.0), Op("-", (X, X))))                                  # divide por cero: error infinito
    assert math.isfinite(ev.energia(roto)) and ev.energia(roto) <= math.log(1e300) + 1e-9


# ------------------------------------------------------------------ el recocido

@pytest.mark.parametrize("malo", [dict(max_tam=0, pasos=5), dict(max_tam=5, pasos=0), dict(max_tam=5, pasos=5, T0=0.1, Tf=1.0),
                                  dict(max_tam=5, pasos=5, Tf=0.0), dict(max_tam=5, pasos=5, p_puntual=1.5),
                                  dict(max_tam=5, pasos=5, parsimonia=-1)])
def test_el_recocido_valida_sus_argumentos(malo):
    with pytest.raises(ValueError):
        Recocido(AGUJA, G, **malo)


def test_el_recocido_es_reproducible_y_la_semilla_importa():
    a = recocido(RUIDO, G, 5, 80, semilla=4, contador=Contador())
    b = recocido(RUIDO, G, 5, 80, semilla=4, contador=Contador())
    assert a == b
    assert len({recocido(RUIDO, G, 5, 80, semilla=s, contador=Contador()).expresion for s in range(10)}) > 1


def test_el_resultado_del_recocido_es_coherente():
    for s in range(15):
        alg = Recocido(RUIDO, G, 5, 120, semilla=s, contador=Contador())
        r = alg.correr()
        assert bien_formada(r.expresion, G) and tamano(r.expresion) <= 5 and r.tamano == tamano(r.expresion)
        assert r.error == error_cuadratico_medio(r.expresion, RUIDO)              # lo que dice es lo que mide
        assert r.error == min(alg.ev.memoria.values())                            # y es lo mejor de todo lo visto
        assert all(bien_formada(e, G) and tamano(e) <= 5 for e in alg.ev.memoria)
        errores, ops = [h[1] for h in r.historial], [h[0] for h in r.historial]
        assert errores == sorted(errores, reverse=True) and ops == sorted(ops)    # solo se registra lo que mejora
        assert r.pasos == 120 and not r.agotado and r.evaluaciones == len(alg.ev.memoria)


def test_la_temperatura_baja_geometricamente_de_t0_a_tf():
    alg = Recocido(AGUJA, G, 5, 11, T0=1.0, Tf=0.01)
    T = [alg.temperatura(k) for k in range(11)]
    assert T[0] == 1.0 and T[-1] == pytest.approx(0.01)
    razones = [b / a for a, b in zip(T, T[1:])]
    assert all(r == pytest.approx(razones[0]) and r < 1 for r in razones)


def test_el_criterio_de_aceptacion_de_metropolis():
    alg = Recocido(AGUJA, G, 5, 5, semilla=1)
    assert all(alg.aceptar(d, 0.5) for d in (0.0, -1.0, -50.0))                   # lo que mejora o empata se acepta siempre
    n = 20000
    frecuencia = sum(alg.aceptar(1.0, 1.0) for _ in range(n)) / n
    assert abs(frecuencia - math.exp(-1)) < 0.02                                  # lo que empeora, con probabilidad exp(-delta / T)
    assert not any(alg.aceptar(500.0, 0.01) for _ in range(200))


def test_el_presupuesto_corta_el_recocido_y_se_devuelve_lo_mejor_visto():
    r = recocido(RUIDO, G, 5, 10 ** 9, semilla=1, contador=Contador(2000))
    assert r.agotado and r.expresion is not None and r.operaciones <= 2001 and r.evaluaciones > 5
    sin_nada = recocido(RUIDO, G, 5, 100, semilla=1, contador=Contador(3))
    assert sin_nada.agotado and sin_nada.expresion is None and sin_nada.error == math.inf and sin_nada.evaluaciones == 0


def _primeros_exitos(correr, cuantos=2, semillas=40):
    """Corre semillas hasta juntar `cuantos` corridas que llegaron al piso (sin gastar las demás)."""
    exitos = []
    for semilla in range(semillas):
        r = correr(semilla)
        if r.error <= PISO_A:
            exitos.append(r)
            if len(exitos) == cuantos:
                break
    return exitos


def test_al_llegar_al_piso_el_recocido_se_detiene_porque_el_optimo_esta_verificado():
    exitos = _primeros_exitos(lambda s: recocido(AGUJA, G, 5, 10 ** 6, semilla=s, contador=Contador(50_000)))
    assert len(exitos) == 2 and all(not r.agotado and r.operaciones < 50_000 for r in exitos)
    assert all(r.operaciones == r.historial[-1][0] for r in exitos)               # tras llegar al piso no se gasta ni una operación más


# ------------------------------------------------------------------ la programación genética

@pytest.mark.parametrize("malo", [dict(max_tam=0), dict(max_tam=5, poblacion=1), dict(max_tam=5, generaciones=0),
                                  dict(max_tam=5, torneo=0), dict(max_tam=5, p_cruce=0.8, p_mutacion=0.5),
                                  dict(max_tam=5, elitismo=40), dict(max_tam=5, parsimonia=-0.1)])
def test_la_genetica_valida_sus_argumentos(malo):
    with pytest.raises(ValueError):
        Genetica(AGUJA, G, **malo)


def test_la_genetica_es_reproducible_y_coherente():
    a = programacion_genetica(RUIDO, G, 5, 12, 6, semilla=2, contador=Contador())
    assert a == programacion_genetica(RUIDO, G, 5, 12, 6, semilla=2, contador=Contador())
    for s in range(10):
        alg = Genetica(RUIDO, G, 5, 12, 6, elitismo=2, semilla=s, contador=Contador())
        r = alg.correr()
        assert bien_formada(r.expresion, G) and r.error == error_cuadratico_medio(r.expresion, RUIDO)
        assert r.error == min(alg.ev.memoria.values())
        assert all(bien_formada(e, G) and tamano(e) <= 5 for e in alg.ev.memoria)
        assert r.pasos == 12 + 6 * (12 - 2) and not r.agotado                      # población inicial + generaciones * no élites


def test_el_torneo_elige_al_mejor_de_los_sorteados():
    alg = Genetica(AGUJA, G, 5, 6, 2, torneo=60, semilla=0)
    pob = [(3.0, X), (1.0, Const(1.0)), (2.0, Op("sqrt", (X,))), (5.0, Const(2.0))]
    assert alg.seleccionar(pob) == Const(1.0)                                     # con 60 sorteos entre 4, el mejor sale seguro
    chico = Genetica(AGUJA, G, 5, 6, 2, torneo=1, semilla=0)
    assert len({chico.seleccionar(pob) for _ in range(100)}) == 4                  # torneo de 1: elección uniforme


def test_al_llegar_al_piso_la_genetica_se_detiene_y_no_gasta_mas():
    exitos = _primeros_exitos(lambda s: programacion_genetica(AGUJA, G, 5, 20, 10 ** 6, semilla=s, contador=Contador(50_000)))
    assert len(exitos) == 2 and all(r.operaciones == r.historial[-1][0] and not r.agotado for r in exitos)


def test_el_presupuesto_corta_la_genetica():
    r = programacion_genetica(RUIDO, G, 5, 20, 10 ** 6, semilla=1, contador=Contador(3000))
    assert r.agotado and r.expresion is not None and r.operaciones <= 3001


# ------------------------------------------------------------------ el control al azar

def test_la_busqueda_aleatoria_es_reproducible_cuenta_pasos_y_respeta_el_presupuesto():
    a = busqueda_aleatoria(RUIDO, G, 5, 60, semilla=3, contador=Contador())
    assert a == busqueda_aleatoria(RUIDO, G, 5, 60, semilla=3, contador=Contador()) and a.pasos == 60
    assert bien_formada(a.expresion, G) and tamano(a.expresion) <= 5 and a.error == error_cuadratico_medio(a.expresion, RUIDO)
    cortada = busqueda_aleatoria(RUIDO, G, 5, 10 ** 9, semilla=3, contador=Contador(1500))
    assert cortada.agotado and cortada.operaciones <= 1501


# ------------------------------------------------------------------ los reinicios

def _corridas_falsas(errores):
    it = iter(errores)

    def corrida(semilla, contador):
        e = next(it)
        contador.tick(10, "falsa")
        return ResultadoEstocastico(X, e, 1, 1, 1, 10, False, ((10, e, 1, X),), semilla)
    return corrida


def test_los_reinicios_se_detienen_al_llegar_al_piso_y_si_no_toman_la_mejor():
    r = reiniciar(_corridas_falsas([5.0, 0.0, 7.0]), 3, 0, Contador(), 1e-12)
    assert r.corridas == 2 and r.error == 0.0 and r.operaciones == 20             # la tercera ni se corre
    r = reiniciar(_corridas_falsas([5.0, 3.0, 4.0]), 3, 0, Contador(), 1e-12)
    assert r.corridas == 3 and r.error == 3.0 and r.operaciones == 30 and r.pasos == 3


def test_con_tope_por_corrida_cada_corrida_gasta_a_lo_sumo_su_parte():
    c = Contador()
    r = reiniciar(lambda s, cont: recocido(RUIDO, G, 5, 10 ** 9, semilla=s, contador=cont), 3, 0, c, 1e-12, por_corrida=1500)
    assert r.corridas == 3 and 4500 <= c.total <= 3 * 1502 and r.operaciones == c.total
    c = Contador(2000)                                                             # el presupuesto común manda sobre el de cada corrida
    r = reiniciar(lambda s, cont: recocido(RUIDO, G, 5, 10 ** 9, semilla=s, contador=cont), 5, 0, c, 1e-12, por_corrida=1500)
    assert r.agotado and r.corridas == 2 and r.expresion is not None