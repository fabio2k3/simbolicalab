import math

import pytest

from simbolicalab.conjuntos import contraejemplo_de_la_poda, datos_desde_expresion
from simbolicalab.intratabilidad import (busqueda_binaria_minimo, busqueda_lineal_minimo, costo_verificacion, cota_de_llamadas, existe_expresion, tamano_minimo, verificar_certificado)
from simbolicalab.intratabilidad import decision as D
from simbolicalab.intratabilidad.variantes_defectuosas import (busqueda_binaria_descarta_el_medio, busqueda_binaria_sin_centinela, verificar_sin_tamano)
from simbolicalab.rs import Const, Gramatica, Op, Var, enumerar, error_cuadratico_medio, tamano
from simbolicalab.solvers import SolverDP
from simbolicalab.nucleo import Presupuesto
from simbolicalab.nucleo import Contador, PresupuestoAgotado, tasa_de_deteccion


X = Var("x")
KEPLER = datos_desde_expresion(Op("*", (X, Op("sqrt", (X,)))), range(1, 9), "x")      
G = Gramatica()
S_MAX = 5


def mejor_error_hasta(datos, g, s):
    return min(error_cuadratico_medio(e, datos) for e in enumerar(g, s))


@pytest.mark.parametrize("datos", [KEPLER, contraejemplo_de_la_poda()])
def test_la_decision_coincide_con_el_oraculo_en_toda_la_rejilla(datos):
    mejores = {s: mejor_error_hasta(datos, G, s) for s in range(1, S_MAX + 1)}
    for s in range(1, S_MAX + 1):
        for eps in (0.0, 1e-9, 0.01, 1.0, 10.0, 1e6):
            assert existe_expresion(datos, G, s, eps).respuesta is (mejores[s] <= eps)


def test_la_ley_exacta_aparece_en_su_tamano_y_no_antes():
    assert not existe_expresion(KEPLER, G, 3, 0.0).respuesta
    d = existe_expresion(KEPLER, G, 4, 0.0)
    assert d.respuesta and tamano(d.certificado) == 4


def test_la_decision_es_monotona_en_s_y_en_epsilon():
    for datos in (KEPLER, contraejemplo_de_la_poda()):
        for eps in (0.0, 0.5, 5.0):
            resp = [existe_expresion(datos, G, s, eps).respuesta for s in range(1, S_MAX + 1)]
            assert resp == sorted(resp)                                 
        for s in range(1, S_MAX + 1):
            resp = [existe_expresion(datos, G, s, e).respuesta for e in (0.0, 0.5, 5.0, 50.0)]
            assert resp == sorted(resp)


def test_argumentos_invalidos():
    with pytest.raises(ValueError):
        existe_expresion(KEPLER, G, 0, 0.0)
    with pytest.raises(ValueError):
        existe_expresion(KEPLER, G, 3, -1.0)
    with pytest.raises(ValueError):
        existe_expresion(KEPLER, G, 3, math.nan)
    with pytest.raises(ValueError):
        existe_expresion(KEPLER, G, 3, 0.0, metrica="otra")


def test_el_presupuesto_se_respeta():
    with pytest.raises(PresupuestoAgotado):
        existe_expresion(KEPLER, G, S_MAX, 0.0, contador=Contador(50))


def test_el_certificado_de_un_si_pasa_el_verificador():
    d = existe_expresion(KEPLER, G, 4, 0.0)
    v = verificar_certificado(d.certificado, KEPLER, G, 4, 0.0)
    assert v.acepta and v.motivo == D.OK and v.error == 0.0


def test_el_costo_de_verificar_es_tam_por_uno_mas_n():
    for e in (X, Op("sqrt", (X,)), Op("*", (X, Op("sqrt", (X,))))):
        c = Contador()
        v = verificar_certificado(e, KEPLER, G, 10, 1e9, contador=c)
        assert v.operaciones == c.total == costo_verificacion(tamano(e), len(KEPLER))
    # crece lineal en N
    pocos = datos_desde_expresion(X, range(1, 5), "x")
    muchos = datos_desde_expresion(X, range(1, 41), "x")
    e = Op("sqrt", (X,))
    a = verificar_certificado(e, pocos, G, 5, 1e9).operaciones
    b = verificar_certificado(e, muchos, G, 5, 1e9).operaciones
    assert (a, b) == (2 * 5, 2 * 41)


def test_el_verificador_rechaza_por_cada_motivo():
    e = Op("*", (X, Op("sqrt", (X,))))
    assert verificar_certificado(e, KEPLER, G, 3, 0.0).motivo == D.DEMASIADO_GRANDE
    assert verificar_certificado(Op("+", (X, Const(1.0))), KEPLER, G, 5, 0.0).motivo == D.ERROR_ALTO
    assert verificar_certificado(Op("log", (X,)), KEPLER, G, 5, 1e9).motivo == D.MAL_FORMADA    
    assert verificar_certificado(Var("y"), KEPLER, G, 5, 1e9).motivo == D.MAL_FORMADA             
    assert verificar_certificado(Const(7.0), KEPLER, G, 5, 1e9).motivo == D.MAL_FORMADA          


def test_rechazar_sin_evaluar_cuesta_solo_la_revision_de_forma():
    e = Op("*", (X, Op("sqrt", (X,))))
    v = verificar_certificado(e, KEPLER, G, 3, 0.0)
    assert v.error is None and v.operaciones == tamano(e)


def test_correccion_y_completitud_del_verificador_frente_a_la_decision():
    for datos, s, eps in [(KEPLER, 4, 0.0), (KEPLER, 3, 0.0), (contraejemplo_de_la_poda(), 5, 0.0),
                          (contraejemplo_de_la_poda(), 3, 0.0), (KEPLER, 5, 2.0)]:
        d = existe_expresion(datos, G, s, eps)
        aceptadas = [e for e in enumerar(G, s) if verificar_certificado(e, datos, G, s, eps).acepta]
        assert d.respuesta is bool(aceptadas)
        if d.respuesta:
            assert verificar_certificado(d.certificado, datos, G, s, eps).acepta


def umbral(k):
    return lambda s: s >= k


def test_busqueda_binaria_coincide_con_la_lineal_y_respeta_la_cota():
    for s_max in range(1, 70):
        cota = cota_de_llamadas(s_max)
        assert cota == math.ceil(math.log2(s_max + 1))
        for k in range(1, s_max + 2):                      
            b = busqueda_binaria_minimo(umbral(k), s_max)
            assert b.valor == busqueda_lineal_minimo(umbral(k), s_max).valor == (k if k <= s_max else None)
            assert b.llamadas <= cota


def test_la_cota_de_llamadas_se_alcanza():
    for j in range(1, 8):
        s_max = 2 ** j - 1                                
        assert all(busqueda_binaria_minimo(umbral(k), s_max).llamadas == j for k in range(1, s_max + 2))


@pytest.mark.parametrize("datos", [KEPLER, contraejemplo_de_la_poda()])
def test_tamano_minimo_binaria_lineal_y_oraculo_coinciden(datos):
    mejores = {s: mejor_error_hasta(datos, G, s) for s in range(1, S_MAX + 1)}
    for eps in (0.0, 1e-9, 0.01, 1.0, 10.0, 1e6):
        esperado = next((s for s in range(1, S_MAX + 1) if mejores[s] <= eps), None)
        b = tamano_minimo(datos, G, eps, S_MAX, metodo="binaria")
        l = tamano_minimo(datos, G, eps, S_MAX, metodo="lineal")
        assert b.tamano == l.tamano == esperado
        assert b.llamadas <= cota_de_llamadas(S_MAX)
        if esperado is None:
            assert b.certificado is None
        else:
            assert tamano(b.certificado) == esperado
            assert verificar_certificado(b.certificado, datos, G, esperado, eps).acepta


def test_tamano_minimo_coincide_con_el_frente_de_pareto_del_dp():
    r = SolverDP(S_MAX).resolver(KEPLER, G, Presupuesto())
    frente = [(s, err) for s, _, err in r.detalle["frente_de_pareto"]]
    for eps in (0.0, 1e-6, 1.0, 100.0):
        desde_dp = next((s for s, err in frente if err <= eps), None)
        assert tamano_minimo(KEPLER, G, eps, S_MAX).tamano == desde_dp


def test_se_ahorran_llamadas_pero_no_necesariamente_operaciones():
    b = tamano_minimo(KEPLER, G, 0.0, S_MAX, metodo="binaria")
    l = tamano_minimo(KEPLER, G, 0.0, S_MAX, metodo="lineal")
    assert b.llamadas < l.llamadas
    assert b.operaciones > 0 and l.operaciones > 0                 


def test_metodo_desconocido():
    with pytest.raises(ValueError):
        tamano_minimo(KEPLER, G, 0.0, 3, metodo="ternaria")


def _entrada(rng):
    s_max = rng.randint(1, 40)
    return s_max, rng.randint(1, s_max + 1)


def _valor(f):
    return lambda e: f(umbral(e[1]), e[0]).valor


def test_sin_centinela_solo_se_delata_con_instancias_no():
    for s_max in range(1, 40):
        for k in range(1, s_max + 2):
            bueno = busqueda_binaria_minimo(umbral(k), s_max).valor
            malo = busqueda_binaria_sin_centinela(umbral(k), s_max).valor
            assert (bueno != malo) == (k == s_max + 1)


def test_descarta_el_medio_se_delata_con_instancias_si():
    d = tasa_de_deteccion(_entrada, _valor(busqueda_binaria_minimo), _valor(busqueda_binaria_descarta_el_medio), 400, 0)
    assert d.detectadas > 0
    s_max, k = d.primer_contraejemplo
    assert k <= s_max                                            # el contraejemplo tiene respuesta


def test_una_bateria_solo_de_instancias_si_no_ve_el_olvido_del_centinela():
    def solo_si(rng):
        s_max = rng.randint(1, 40)
        return s_max, rng.randint(1, s_max)
    assert tasa_de_deteccion(solo_si, _valor(busqueda_binaria_minimo), _valor(busqueda_binaria_sin_centinela), 400, 0).detectadas == 0
    assert tasa_de_deteccion(_entrada, _valor(busqueda_binaria_minimo), _valor(busqueda_binaria_sin_centinela), 400, 0).detectadas > 0


def test_el_verificador_sin_tamano_acepta_certificados_demasiado_grandes():
    grande = Op("*", (X, Op("sqrt", (X,))))                      # tamaño 4, error 0
    assert not verificar_certificado(grande, KEPLER, G, 3, 0.0).acepta
    assert verificar_sin_tamano(grande, KEPLER, G, 3, 0.0).acepta
    # y coincide con el correcto cuando el tamaño sí cabe
    assert verificar_sin_tamano(grande, KEPLER, G, 4, 0.0).acepta == verificar_certificado(grande, KEPLER, G, 4, 0.0).acepta