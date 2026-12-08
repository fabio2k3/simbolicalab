from simbolicalab.nucleo import Contador
from simbolicalab.rs import Const, Gramatica, Op, Var, evaluar, tamano
from simbolicalab.rs.datos import Datos
from simbolicalab.rs.invariantes import bien_formada
from simbolicalab.tecnicas.genetica import Genetica
from simbolicalab.tecnicas.recocido import Recocido
from simbolicalab.tecnicas.seleccion_modelo import piso_de_error
from simbolicalab.tecnicas.variantes_aleatorios import (GeneticaCruceSinLimite, GeneticaTorneoAlReves, RecocidoAceptacionInvertida,
                                                        RecocidoDevuelveElUltimo, RecocidoSinLimiteDeTamano)

G = Gramatica()
X = Var("x")
XS = tuple(float(i) for i in range(1, 9))
DATOS = Datos(xs=XS, ys=tuple(evaluar(Op("-", (Op("/", (Const(2.0), X)), Const(2.0))), {"x": x}) for x in XS), nombre_x="x", nombre="t")
M, PISO, SEMILLAS = 5, piso_de_error(DATOS.ys), range(40)


def recocido(cls, s, pasos=10 ** 9, T0=1.0, Tf=0.01, presupuesto=8000):
    return cls(DATOS, G, M, pasos, T0, Tf, semilla=s, contador=Contador(presupuesto))


def genetica(cls, s, presupuesto=8000):
    return cls(DATOS, G, M, 30, 10 ** 6, semilla=s, contador=Contador(presupuesto))


def tasa(fabrica):
    return sum(fabrica(s).correr().error <= PISO for s in SEMILLAS) / len(SEMILLAS)


def viola_el_tope(alg):
    try:
        alg.correr()
    except ValueError:
        return True
    return any(tamano(e) > M or not bien_formada(e, G) for e in alg.ev.memoria)



def test_la_aceptacion_invertida_hunde_el_exito_del_recocido():
    correcto, roto = tasa(lambda s: recocido(Recocido, s)), tasa(lambda s: recocido(RecocidoAceptacionInvertida, s))
    assert correcto >= 0.3 and roto <= 0.1 and correcto - roto >= 0.25


def test_el_torneo_al_reves_hunde_el_exito_de_la_genetica():
    correcto, roto = tasa(lambda s: genetica(Genetica, s)), tasa(lambda s: genetica(GeneticaTorneoAlReves, s))
    assert correcto >= 0.2 and roto <= 0.1 and correcto - roto >= 0.15



def test_el_recocido_sin_limite_de_tamano_sale_del_espacio_y_el_correcto_no():
    assert not any(viola_el_tope(recocido(Recocido, s, 400, presupuesto=10 ** 9)) for s in range(15))
    assert all(viola_el_tope(recocido(RecocidoSinLimiteDeTamano, s, 400, presupuesto=10 ** 9)) for s in range(15))


def test_el_cruce_sin_limite_sale_del_espacio_o_rompe_la_mutacion_y_el_correcto_no():
    assert not any(viola_el_tope(genetica(Genetica, s)) for s in range(15))
    assert all(viola_el_tope(genetica(GeneticaCruceSinLimite, s)) for s in range(15))



def _peor_que_el_mejor_visto(T0, Tf):
    pares = [(recocido(Recocido, s, 300, T0, Tf, 10 ** 9).correr().error, recocido(RecocidoDevuelveElUltimo, s, 300, T0, Tf, 10 ** 9).correr().error)
             for s in SEMILLAS]
    assert all(ultimo >= mejor for mejor, ultimo in pares)                      
    return sum(ultimo > mejor * (1 + 1e-9) for mejor, ultimo in pares)


def test_devolver_el_ultimo_estado_solo_se_nota_si_la_cadena_no_termina_en_su_mejor_punto():
    assert _peor_que_el_mejor_visto(1.0, 1.0) >= 10                                  # 
    assert _peor_que_el_mejor_visto(1.0, 0.01) <= 3                              