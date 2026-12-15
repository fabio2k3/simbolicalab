from __future__ import annotations

import math
import random
from collections import Counter
from typing import Any, Callable

from . import comunes as c

from ...intratabilidad import (Corrida, corridas_esperadas, es_exito, prob_exito_con_reinicios, reinicios_con_confianza, reinicios_necesarios, repetir, resumir)
from ...nucleo.contador import PresupuestoAgotado
from ...rs.invariantes import bien_formada
from ...rs.expresion import a_cadena, tamano
from ...rs import contar_por_size, costo_fuerza_bruta
from ...solvers import SolverAleatorio, SolverFuerzaBruta, SolverGenetico, SolverRecocido
from ...tecnicas.arboles_aleatorios import muestrear_arbol
from ...tecnicas.polinomios import es_polinomio, grado, polinomio_canonico
from ...tecnicas.seleccion_modelo import piso_de_error
from ...tecnicas.monte_carlo import cota_falsa_fusion, equivalentes_mc, rondas_necesarias


from ..nucleo_api import (Contexto, Param, ParametroInvalido, Params, comprobacion, endpoint, llamar, param_presupuesto, param_semilla)


TEMA = "tema3"
CAP = "Algoritmos aleatorios"
MAX_TRABAJO_ALEATORIO = 12_000_000  
MAX_COSTO_OPTIMO = 6_000_000 
SOLVERS_ALEATORIOS = ("recocido", "genetico", "aleatorio")


def _validar_hiperparametros(p: Params) -> None:
    if p.p_cruce + p.p_mutacion > 1:
        raise ParametroInvalido("'p_cruce' + 'p_mutacion' no puede pasar de 1.", "p_mutacion")
    
    if p.elitismo >= p.poblacion:
        raise ParametroInvalido("'elitismo' debe ser menor que 'poblacion'.", "elitismo")
    
    if p.Tf > p.T0:
        raise ParametroInvalido("Debe cumplirse Tf ≤ T0.", "Tf")


def _hiperparametros() -> list[Param]:
    return [
        Param("solver", "enum", "recocido", opciones=SOLVERS_ALEATORIOS, etiqueta="Heurística"),
        Param("max_tam", "int", 6, 1, 6, etiqueta="Tamaño máximo de la fórmula"),
        Param("pasos", "int", 5000, 1, 20_000, etiqueta="Pasos (recocido y aleatorio)"),
        Param("T0", "float", 1.0, 0.001, 100.0, etiqueta="Temperatura inicial T0"), Param("Tf", "float", 0.01, 0.0001, 100.0, etiqueta="Temperatura final Tf"),
        Param("p_puntual", "float", 0.5, 0.0, 1.0, etiqueta="Prob. de mutación puntual (recocido)"),
        Param("poblacion", "int", 40, 2, 200, etiqueta="Población (genético)"), Param("generaciones", "int", 30, 1, 200, etiqueta="Generaciones (genético)"),
        Param("torneo", "int", 3, 1, 10, etiqueta="Tamaño del torneo"), Param("p_cruce", "float", 0.7, 0.0, 1.0, etiqueta="Prob. de cruce"),
        Param("p_mutacion", "float", 0.25, 0.0, 1.0, etiqueta="Prob. de mutación"), Param("elitismo", "int", 1, 0, 10, etiqueta="Elitismo"),
        Param("parsimonia", "float", None, 0.0, 10.0, opcional=True, etiqueta="Penalización por tamaño",
              ayuda="Vacío = el valor por defecto de cada heurística (0 en recocido, 0,01 en genético)."),
        Param("reinicios", "int", 1, 1, 10, etiqueta="Reinicios dentro de cada corrida"),
    ]


def _fabrica(p: Params) -> Callable[[int], Any]:
    pars = {} if p.parsimonia is None else {"parsimonia": p.parsimonia}
    if p.solver == "recocido":
        return lambda s: SolverRecocido(p.max_tam, p.pasos, p.T0, p.Tf, p_puntual=p.p_puntual, metrica=p.metrica, semilla=s, reinicios=p.reinicios, **pars)
    if p.solver == "genetico":
        return lambda s: SolverGenetico(p.max_tam, p.poblacion, p.generaciones, p.torneo, p.p_cruce, p.p_mutacion, elitismo=p.elitismo,
                                        metrica=p.metrica, semilla=s, reinicios=p.reinicios, **pars)
    return lambda s: SolverAleatorio(p.max_tam, p.pasos, p.metrica, s)


def _optimo(p: Params, d, g, ctx: Contexto):
    costo = costo_fuerza_bruta(g, p.max_tam, len(d))
    if costo > MAX_COSTO_OPTIMO:
        raise ParametroInvalido(f"Calcular el óptimo exacto de referencia costaría {costo:.2e} operaciones (tope {MAX_COSTO_OPTIMO:.0e}): "
                                "reduce 'max_tam' o el número de puntos 'n'.", "max_tam")
    
    r = SolverFuerzaBruta(p.max_tam, p.metrica).resolver(d, g, ctx.presupuesto(None))
    return r.error, r.expresion


def _adelgazar(historial: list, maximo: int = 120) -> list[list[float]]:
    puntos = [[ops, err] for ops, err, _ in historial]
    if len(puntos) <= maximo:
        return puntos
    
    paso = len(puntos) / (maximo - 1)
    return [puntos[min(len(puntos) - 1, round(i * paso))] for i in range(maximo - 1)] + [puntos[-1]]



@endpoint("t3_aleatorios", TEMA, CAP, "Recocido, genético y muestreo aleatorio con varias semillas",
          "Repite una heurística con varias semillas, mide la tasa de éxito frente al óptimo exacto (con intervalo de Wilson) y devuelve la curva de "
          "convergencia de cada corrida. Son heurísticas SIN garantía: la tasa se estima, no se demuestra, y puede ser 0.",
          [*c.con_defecto(c.params_conjunto(), conjunto="kepler_sintetico", semilla=1), *c.params_gramatica(), c.param_metrica(), *_hiperparametros(),
           Param("n_semillas", "int", 10, 1, 30, etiqueta="Número de semillas"), Param("semilla_busqueda", "int", 0, 0, 2**31 - 1, etiqueta="Semilla de la búsqueda", ayuda="Primera semilla de las corridas; las demás son consecutivas. La semilla del conjunto de datos es 'semilla'."),
           param_presupuesto(20_000, 2_000_000)],
          cuenta_operaciones=True, heuristico=True, validar=_validar_hiperparametros)
def t3_aleatorios(p: Params, ctx: Contexto) -> dict:
    if p.n_semillas * p.presupuesto > MAX_TRABAJO_ALEATORIO:
        raise ParametroInvalido(f"'n_semillas' × 'presupuesto' = {p.n_semillas * p.presupuesto:.2e} supera el tope de {MAX_TRABAJO_ALEATORIO:.0e}; "
                                "reduce el presupuesto o las semillas.", "presupuesto")
    d = c.datos_de(p)
    g = c.gramatica_de(p, d)
    opt_error, opt_expr = _optimo(p, d, g, ctx)
    piso = piso_de_error(d.ys)
    fabrica = _fabrica(p)
    corridas, convergencia, mejor = [], [], None
    for s in range(p.semilla_busqueda, p.semilla_busqueda + p.n_semillas):
        r = fabrica(s).resolver(d, g, ctx.presupuesto(p.presupuesto))
        ok = r.expresion is not None and es_exito(r.error, opt_error, piso)
        hist = r.detalle.get("historial", [])
        ops = next((h[0] for h in hist if es_exito(h[1], opt_error, piso)), None) if ok else None
        corridas.append(Corrida(s, r.error, 0 if r.expresion is None else tamano(r.expresion), r.operaciones, ok, ops, r.agotado))
        convergencia.append({"semilla": s, "puntos": _adelgazar(hist)})
        if r.expresion is not None and (mejor is None or r.error < mejor[0]):
            mejor = (r.error, r.expresion)
    res = resumir(corridas)
    return {
        "conjunto": c.info_datos(d), "solver": p.solver, "metrica": p.metrica,
        "garantia": "sin_garantia", "aviso": "Heurística aleatoria: ninguna afirmación sobre su distancia al óptimo; con probabilidad positiva falla.",
        "optimo": {"formula": opt_expr, "error": opt_error, "piso_de_ruido": piso},
        "corridas": [{"semilla": q.semilla, "error": q.error, "tamano": q.tamano, "operaciones": q.operaciones, "exito": q.exito,
                      "ops_hasta_exito": q.ops_hasta_exito, "agotado": q.agotado} for q in corridas],
        "resumen": {"n": res.n, "exitos": res.exitos, "tasa": res.tasa, "intervalo_wilson": list(res.intervalo), "error_mediano": res.error_mediano,
                    "mejor_error": res.mejor_error, "peor_error": res.peor_error, "ops_medianas": res.ops_medianas,
                    "ops_hasta_exito_medianas": res.ops_hasta_exito_medianas},
        "convergencia": [q["puntos"] for q in convergencia], "semillas": [q["semilla"] for q in convergencia],
        "mejor": None if mejor is None else {"formula": mejor[1], "error": mejor[0]}, "puntos": c.puntos_de(d),
    }


@comprobacion("t3_aleatorios", "etiquetado sin garantía; la tasa está en [0, 1] con su intervalo de Wilson; una corrida exitosa alcanza el error óptimo")
def _c_aleatorios(r: dict) -> bool:
    d = r["datos"]
    res, opt = d["resumen"], d["optimo"]
    lo, hi = res["intervalo_wilson"]
    ok = [q for q in d["corridas"] if q["exito"]]
    return (d["garantia"] == "sin_garantia" and 0 <= lo <= res["tasa"] <= hi <= 1 and res["n"] == 10 and res["exitos"] == len(ok)
            and all(q["error"] <= max(opt["error"], opt["piso_de_ruido"]) * (1 + 1e-9) for q in ok) and all(q["error"] >= opt["error"] - 1e-9 for q in d["corridas"])
            and len(d["convergencia"]) == 10 and all(len(c_) >= 1 for c_ in d["convergencia"]))


@comprobacion("t3_aleatorios", "la convergencia nunca empeora (error no creciente) y con poco presupuesto el recocido NO siempre acierta (tasa < 1)")
def _c_convergencia(r: dict) -> bool:
    mono = all(all(b[1] <= a[1] + 1e-12 for a, b in zip(curva, curva[1:])) for curva in r["datos"]["convergencia"])
    return mono and 0 < r["datos"]["resumen"]["tasa"] < 1


@comprobacion("t3_aleatorios", "misma semilla de búsqueda: mismas corridas; otra semilla de búsqueda: distintas corridas")
def _c_semilla_busqueda(r: dict) -> bool:
    a = llamar("t3_aleatorios", {"semilla_busqueda": 3, "n_semillas": 6})["datos"]["corridas"]
    b = llamar("t3_aleatorios", {"semilla_busqueda": 3, "n_semillas": 6})["datos"]["corridas"]
    c_ = llamar("t3_aleatorios", {"semilla_busqueda": 50, "n_semillas": 6})["datos"]["corridas"]
    return a == b and a != c_



@endpoint("t3_curva_exito", TEMA, CAP, "Tasa de éxito frente al presupuesto y reinicios",
          "Estima cuánto sube la tasa de éxito al aumentar el presupuesto por corrida y cuántos reinicios independientes hacen falta para "
          "alcanzar una confianza dada: 1 − (1 − p)^k. Heurística sin garantía: p se estima con corridas, no se demuestra.",
          [*c.con_defecto(c.params_conjunto(), conjunto="kepler_sintetico", semilla=1), *c.params_gramatica(), c.param_metrica(), *_hiperparametros(),
           Param("presupuestos", "lista", [5_000, 10_000, 20_000, 50_000], 1000, 2_000_000, elemento="int", min_items=2, max_items=6,
                 etiqueta="Presupuestos por corrida"),
           Param("n_semillas", "int", 8, 2, 30, etiqueta="Semillas por presupuesto"), Param("semilla_busqueda", "int", 0, 0, 2**31 - 1, etiqueta="Semilla de la búsqueda", ayuda="Primera semilla de las corridas; las demás son consecutivas. La semilla del conjunto de datos es 'semilla'."),
           Param("delta", "float", 0.05, 0.0001, 0.5, etiqueta="Fallo tolerado δ"),
           Param("ks", "lista", [1, 2, 4, 8], 1, 64, elemento="int", min_items=1, max_items=6, etiqueta="Reinicios k a evaluar")],
          cuenta_operaciones=True, heuristico=True, validar=_validar_hiperparametros)
def t3_curva_exito(p: Params, ctx: Contexto) -> dict:
    trabajo = p.n_semillas * sum(p.presupuestos)
    if trabajo > MAX_TRABAJO_ALEATORIO:
        raise ParametroInvalido(f"'n_semillas' × Σ'presupuestos' = {trabajo:.2e} supera el tope de {MAX_TRABAJO_ALEATORIO:.0e}.", "presupuestos")
    d = c.datos_de(p)
    g = c.gramatica_de(p, d)
    opt_error, opt_expr = _optimo(p, d, g, ctx)
    fabrica = _fabrica(p)
    semillas = list(range(p.semilla_busqueda, p.semilla_busqueda + p.n_semillas))
    curva = [(b, resumir(repetir(fabrica, d, g, ctx.presupuesto(b), semillas, opt_error))) for b in sorted(set(p.presupuestos))]
    ultimo_b, ultimo = curva[-1]
    pmax = ultimo.tasa
    reparto = {k: prob_exito_con_reinicios(max((q.tasa for b, q in curva if b <= ultimo_b / k), default=0.0), k) for k in p.ks}
    return {
        "conjunto": c.info_datos(d), "solver": p.solver, "garantia": "sin_garantia",
        "aviso": "Heurística aleatoria: ninguna afirmación sobre su distancia al óptimo; con probabilidad positiva falla.",
        "optimo": {"formula": opt_expr, "error": opt_error},
        "curva": [{"presupuesto": b, "n": q.n, "exitos": q.exitos, "tasa": q.tasa, "intervalo_wilson": list(q.intervalo),
                   "error_mediano": q.error_mediano, "mejor_error": q.mejor_error, "peor_error": q.peor_error, "ops_medianas": q.ops_medianas,
                   "ops_hasta_exito_medianas": q.ops_hasta_exito_medianas} for b, q in curva],
        "reinicios": {"p_estimada": pmax, "p_cota_inferior_wilson": ultimo.intervalo[0], "delta": p.delta,
                      "corridas_esperadas": corridas_esperadas(pmax), "reinicios_necesarios": reinicios_necesarios(pmax, p.delta),
                      "reinicios_con_confianza": reinicios_con_confianza(ultimo.exitos, ultimo.n, p.delta),
                      "prob_exito_con_k": [{"k": k, "probabilidad": prob_exito_con_reinicios(pmax, k)} for k in p.ks],
                      "exito_predicho_repartiendo_el_presupuesto": [{"k": k, "probabilidad": v} for k, v in reparto.items()],
                      "presupuesto_total": ultimo_b},
    }


@comprobacion("t3_curva_exito", "las tasas están en [0,1]; 1 − (1−p)^k crece con k; reinicios_necesarios(p, δ) alcanza la confianza 1 − δ")
def _c_curva(r: dict) -> bool:
    d = r["datos"]
    rein = d["reinicios"]
    probs = [x["probabilidad"] for x in rein["prob_exito_con_k"]]
    p, k = rein["p_estimada"], rein["reinicios_necesarios"]
    alcanza = (k is None) or p == 0 or (p == 1) or (1 - (1 - p) ** k >= 1 - rein["delta"] - 1e-12 and (k == 1 or 1 - (1 - p) ** (k - 1) < 1 - rein["delta"]))
    return (d["garantia"] == "sin_garantia" and all(0 <= q["tasa"] <= 1 for q in d["curva"]) and probs == sorted(probs)
            and [q["presupuesto"] for q in d["curva"]] == sorted(q["presupuesto"] for q in d["curva"]) and alcanza)




@endpoint("t3_arboles", TEMA, CAP, "Muestreo uniforme de árboles de expresión",
          "Genera árboles de s nodos con muestrear_arbol (uniforme sobre todo el espacio, contando por tamaño) y contrasta la frecuencia "
          "observada de cada fórmula con la esperada N/n_s mediante χ².",
          [c.param_variable(), *c.params_gramatica(),
           Param("s", "int", 3, 1, 8, etiqueta="Tamaño s del árbol"), Param("muestras", "int", 3000, 10, 50_000, etiqueta="Muestras N"),
           Param("max_filas", "int", 50, 1, 200, etiqueta="Filas de la tabla de frecuencias"), param_semilla()])
def t3_arboles(p: Params, ctx: Contexto) -> dict:
    g = c.gramatica_con_variable(p)
    conteos = contar_por_size(g, p.s)
    n_s = conteos[p.s]
    if n_s == 0:
        raise ParametroInvalido(f"No hay fórmulas de {p.s} nodos en esta gramática.", "s")
    rng = random.Random(p.semilla)
    muestras = [muestrear_arbol(g, p.s, rng, conteos) for _ in range(p.muestras)]
    frec = Counter(a_cadena(e) for e in muestras)
    esperada = p.muestras / n_s
    salida: dict[str, Any] = {
        "gramatica": c.info_gramatica(g), "s": p.s, "tamano_del_espacio": n_s, "muestras": p.muestras, "distintas": len(frec),
        "esperada_por_formula": esperada, "todas_bien_formadas_y_de_tamano_s": all(bien_formada(e, g) and tamano(e) == p.s for e in muestras),
        "cubre_el_espacio": len(frec) == n_s, "chi2": None, "grados_de_libertad": None, "chi2_por_grado": None, "tabla": None, "ejemplos": [a_cadena(e) for e in muestras[:5]],
    }
    if n_s <= 2000 and esperada >= 5:
        from ...rs import enumerar
        todas = [a_cadena(e) for e in enumerar(g, p.s) if tamano(e) == p.s]
        chi2 = sum((frec.get(f, 0) - esperada) ** 2 / esperada for f in todas)
        salida.update(chi2=chi2, grados_de_libertad=n_s - 1, chi2_por_grado=chi2 / (n_s - 1) if n_s > 1 else None)
        filas = sorted(((f, frec.get(f, 0)) for f in todas), key=lambda t: (-t[1], t[0]))[:p.max_filas]
        salida["tabla"] = [{"formula": f, "frecuencia": v, "esperada": esperada} for f, v in filas]
    else:
        salida["aviso_chi2"] = "El χ² solo se calcula con n_s ≤ 2000 y al menos 5 muestras esperadas por fórmula."
        salida["tabla"] = [{"formula": f, "frecuencia": v, "esperada": esperada} for f, v in frec.most_common(p.max_filas)]
    return salida


@comprobacion("t3_arboles", "todas las muestras son fórmulas válidas de tamaño s, el muestreo cubre el espacio y χ²/gl ≈ 1 (uniforme)")
def _c_arboles(r: dict) -> bool:
    d = r["datos"]
    return (d["todas_bien_formadas_y_de_tamano_s"] and d["cubre_el_espacio"] and d["tamano_del_espacio"] == 39
            and 0.5 < d["chi2_por_grado"] < 1.6 and sum(f["frecuencia"] for f in d["tabla"]) == d["muestras"])


PRIMOS = ("101", "1009", "10007", "2147483647")


@endpoint("t3_monte_carlo", TEMA, CAP, "Equivalencia de fórmulas por Monte Carlo (Schwartz-Zippel)",
          "Decide si dos fórmulas polinomiales son equivalentes evaluándolas módulo un primo en puntos aleatorios. Error de un lado: dos fórmulas "
          "equivalentes siempre coinciden; si difieren, se confunden con probabilidad ≤ (d/p)^k. Se contrasta la tasa empírica con la cota y con la "
          "forma canónica exacta.",
          [Param("e1", "expr", "x * x * x", opciones=("x",), etiqueta="Fórmula 1", ayuda="Solo +, −, ·, neg en la variable x (fragmento polinomial)."),
           Param("e2", "expr", "x * x", opciones=("x",), etiqueta="Fórmula 2"),
           Param("p", "enum", "101", opciones=PRIMOS, etiqueta="Primo p"),
           Param("rondas", "int", 1, 1, 20, etiqueta="Puntos aleatorios k"),
           Param("ensayos", "int", 500, 1, 2000, etiqueta="Ensayos para estimar la tasa de error"),
           Param("delta", "float", 1e-6, 1e-12, 0.5, etiqueta="Fallo tolerado δ"),
           param_semilla(), param_presupuesto(2_000_000, 10_000_000)],
          cuenta_operaciones=True)
def t3_monte_carlo(p: Params, ctx: Contexto) -> dict:
    for nombre, e in (("e1", p.e1), ("e2", p.e2)):
        if not es_polinomio(e):
            raise ParametroInvalido(f"El parámetro '{nombre}' sale del fragmento polinomial (+, −, ·, neg): la garantía de Schwartz-Zippel no vale.", nombre)
    primo = int(p.p)
    d = max(grado(p.e1), grado(p.e2))
    cont = ctx.contador(p.presupuesto)
    v = equivalentes_mc(p.e1, p.e2, "x", p.rondas, primo, random.Random(p.semilla), cont)
    c1, c2 = polinomio_canonico(p.e1, "x"), polinomio_canonico(p.e2, "x")
    equivalentes_de_verdad = c1 == c2
    dicen_iguales = sum(equivalentes_mc(p.e1, p.e2, "x", p.rondas, primo, random.Random(p.semilla + 1 + t), cont).equivalentes for t in range(p.ensayos))
    tasa = dicen_iguales / p.ensayos
    cota = cota_falsa_fusion(d, primo, p.rondas)
    tolerancia = 3 * math.sqrt(max(cota * (1 - cota), 1e-12) / p.ensayos)
    return {
        "grado": d, "primo": primo, "rondas": p.rondas, "polinomio_1": list(c1), "polinomio_2": list(c2),
        "veredicto": {"equivalentes": v.equivalentes, "testigo": v.testigo, "rondas_usadas": v.rondas},
        "equivalentes_de_verdad": equivalentes_de_verdad,
        "error_de_un_lado": {"ensayos": p.ensayos, "dicen_equivalentes": dicen_iguales, "tasa_dicen_equivalentes": tasa,
                             "cota_teorica_de_error": cota, "tolerancia_estadistica": tolerancia,
                             "dentro_de_la_cota": True if equivalentes_de_verdad else tasa <= cota + tolerancia,
                             "nunca_falla_si_son_equivalentes": (dicen_iguales == p.ensayos) if equivalentes_de_verdad else None},
        "rondas_necesarias_para_delta": rondas_necesarias(d, primo, p.delta) if d > 0 else 1,
    }


@comprobacion("t3_monte_carlo", "no equivalentes: la tasa de falsa equivalencia ≤ (d/p)^k (más tolerancia); equivalentes: siempre dice 'sí' (error de un lado)")
def _c_mc(r: dict) -> bool:
    d = r["datos"]
    eq = llamar("t3_monte_carlo", {"e1": "(x + 1) * (x + 1)", "e2": "x * x + 2 * x + 1", "rondas": 3})["datos"]
    return (not d["equivalentes_de_verdad"] and d["error_de_un_lado"]["dentro_de_la_cota"] and 0 < d["error_de_un_lado"]["cota_teorica_de_error"] < 0.05
            and eq["equivalentes_de_verdad"] and eq["veredicto"]["equivalentes"] and eq["error_de_un_lado"]["nunca_falla_si_son_equivalentes"])


@comprobacion("t3_monte_carlo", "con más rondas la tasa de error baja; fuera del fragmento polinomial se rechaza con 422")
def _c_mc_rondas(r: dict) -> bool:
    from ..nucleo_api import despachar
    una = r["datos"]["error_de_un_lado"]["tasa_dicen_equivalentes"]
    cinco = llamar("t3_monte_carlo", {"rondas": 5})["datos"]["error_de_un_lado"]["tasa_dicen_equivalentes"]
    codigo, e = despachar("t3_monte_carlo", {"e1": "sqrt(x)", "e2": "x"})
    return cinco < una and codigo == 422 and e["error"]["parametro"] == "e1"
