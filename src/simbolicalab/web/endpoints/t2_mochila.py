"""Tema 2 · Mochila (programación dinámica pseudopolinomial) y selección de términos con presupuesto."""
from __future__ import annotations

import math
from fractions import Fraction
from typing import Any

from ...rs.expresion import Const
from ...solvers.greedy import combinacion_lineal
from ...tecnicas.mochila import fptas_mochila, fuerza_bruta_mochila, mochila_bb, mochila_dp, mochila_golosa
from ...tecnicas.seleccion_con_presupuesto import (METODOS, biblioteca_armonica, contraejemplo_no_ortogonal, datos_armonicos, defecto_de_ortogonalidad, es_ortogonal, 
                                                   ganancias, resolver_con_mochila, seleccion_exacta_por_fuerza_bruta)
from ...tecnicas.ajuste_lineal import minimos_cuadrados
from ..nucleo_api import (Contexto, Param, ParametroInvalido, Params, comprobacion, endpoint, llamar, param_presupuesto,
                          param_semilla)
from . import comunes as c

TEMA = "tema2"
CAP = "Mochila y selección con presupuesto"

MAX_FUERZA_BRUTA = 16  


def _validar_mochila(p: Params) -> None:
    if len(p.pesos) != len(p.valores):
        raise ParametroInvalido("'pesos' y 'valores' deben tener la misma longitud.", "valores")
    
    if not p.podar and len(p.pesos) > 18:
        raise ParametroInvalido("Sin poda el branch and bound visita 2^n nodos: con más de 18 objetos activa 'podar'.", "podar")



@endpoint("t2_mochila", TEMA, CAP, "Mochila 0/1: DP, branch and bound, goloso y FPTAS",
          "Resuelve la misma instancia con programación dinámica (pseudopolinomial), branch and bound, el goloso por razón valor/peso "
          "y el FPTAS, y compara valor, operaciones, nodos y la razón obtenida con la garantizada.",
          [Param("pesos", "lista", [25, 13, 37, 8, 34, 40, 30, 30], 1, 1000, elemento="int", min_items=1, max_items=30, etiqueta="Pesos"),
           Param("valores", "lista", [61, 60, 23, 71, 91, 61, 17, 34], 0, 100_000, elemento="float", min_items=1, max_items=30, etiqueta="Valores"),
           Param("capacidad", "int", 72, 0, 100_000, etiqueta="Capacidad W"),
           Param("metodos", "lista", list(METODOS), elemento="str", opciones=tuple(METODOS), min_items=1, max_items=4, etiqueta="Métodos"),
           Param("eps", "float", 0.2, 0.01, 0.99, etiqueta="ε del FPTAS", ayuda="Razón garantizada 1/(1−ε); más pequeño = más preciso y más lento."),
           Param("ordenar", "bool", True, etiqueta="BB: ordenar por valor/peso"), Param("podar", "bool", True, etiqueta="BB: podar con la cota"),
           param_presupuesto(5_000_000)],
          cuenta_operaciones=True, validar=_validar_mochila)

def t2_mochila(p: Params, ctx: Contexto) -> dict:
    pesos, valores, W = list(p.pesos), list(p.valores), p.capacidad
    cont = ctx.contador(p.presupuesto)
    referencia = mochila_dp(pesos, valores, W, ctx.contador(p.presupuesto))
    exacto_fb = None

    if len(pesos) <= MAX_FUERZA_BRUTA:
        exacto_fb = fuerza_bruta_mochila(pesos, valores, W)
    else:
        ctx.advertir(f"Con más de {MAX_FUERZA_BRUTA} objetos no se contrasta con la enumeración de subconjuntos; el óptimo de referencia es el del DP.")
    
    garantias = {"dp": ("exacto", 1.0), "bb": ("exacto", 1.0), "fptas": ("aproximacion", float(1 / (1 - Fraction(p.eps)))),
                 "golosa": ("aproximacion", 2.0)}
    filas = []
    for m in p.metodos:
        inicio = cont.total
        if m == "dp":
            r = mochila_dp(pesos, valores, W, cont)
        elif m == "bb":
            r = mochila_bb(pesos, valores, W, p.ordenar, p.podar, cont)
        elif m == "fptas":
            r = fptas_mochila(pesos, valores, W, p.eps, cont)
        else:
            r = mochila_golosa(pesos, valores, W, cont)
        g, razon = garantias[m]
        if m == "bb" and p.podar and not p.ordenar:
            g, razon = "sin_garantia", None  # la cota fraccionaria solo es válida con los objetos ordenados por valor/peso
            ctx.advertir("Branch and bound con poda pero sin ordenar por valor/peso: la cota no es válida y puede podar el óptimo.")
        obtenida = referencia.valor / r.valor if r.valor > 0 else (1.0 if referencia.valor == 0 else math.inf)
        filas.append({"metodo": m, "valor": r.valor, "objetos": r.objetos, "peso": r.peso, "operaciones": cont.total - inicio, "nodos": r.nodos,
                      "garantia": g, "razon_garantizada": razon, "razon_obtenida": obtenida,
                      "cumple_la_garantia": None if razon is None else obtenida <= razon * (1 + 1e-9), "es_optimo": r.valor == referencia.valor})
    
    bb_variantes = []
    for ordenar in (True, False):
        for podar in (True, False):
            if not podar and len(pesos) > 16:
                continue
            r = mochila_bb(pesos, valores, W, ordenar, podar, ctx.contador(p.presupuesto))
            bb_variantes.append({"ordenar": ordenar, "podar": podar, "nodos": r.nodos, "valor": r.valor, "operaciones": r.operaciones})
    
    return {"n": len(pesos), "capacidad": W, "optimo_dp": referencia.valor, "optimo_fuerza_bruta": exacto_fb,
            "dp_coincide_con_fuerza_bruta": None if exacto_fb is None else exacto_fb == referencia.valor,
            "filas": filas, "bb_variantes": bb_variantes, "celdas_del_dp": (W + 1) * len(pesos), "bits_de_la_capacidad": max(1, W.bit_length())}


@comprobacion("t2_mochila", "DP = BB = fuerza bruta; el goloso y el FPTAS respetan su razón; podar reduce los nodos del BB")
def _c_mochila(r: dict) -> bool:
    d = r["datos"]
    f = {x["metodo"]: x for x in d["filas"]}
    bb = {(x["ordenar"], x["podar"]): x["nodos"] for x in d["bb_variantes"]}
    return (d["dp_coincide_con_fuerza_bruta"] and f["dp"]["valor"] == f["bb"]["valor"] == d["optimo_dp"]
            and all(x["cumple_la_garantia"] for x in d["filas"]) and f["golosa"]["valor"] <= d["optimo_dp"]
            and bb[(True, True)] < bb[(True, False)])


@comprobacion("t2_mochila", "en la instancia clásica (10,20,30 / 60,100,120 / W=50) el goloso queda en 160 y el óptimo es 220")
def _c_mochila_goloso(r: dict) -> bool:
    d = llamar("t2_mochila", {"pesos": [10, 20, 30], "valores": [60, 100, 120], "capacidad": 50})["datos"]
    f = {x["metodo"]: x for x in d["filas"]}
    return d["optimo_dp"] == 220 and f["golosa"]["valor"] == 160 and 1 < f["golosa"]["razon_obtenida"] <= 2 and f["fptas"]["valor"] == 220


def _trabajo_exacto(pesos: list[int], W: int, n_puntos: int) -> int:
    m = len(pesos)
    cuenta = [[0] * (W + 1) for _ in range(m + 1)]  
    cuenta[0][0] = 1
    for peso in pesos:
        if peso > W:
            continue
        for r in range(m - 1, -1, -1):
            for w in range(W - peso, -1, -1):
                if cuenta[r][w]:
                    cuenta[r + 1][w + peso] += cuenta[r][w]
    return sum(sum(cuenta[r]) * n_puntos * r * r for r in range(1, m + 1))


@endpoint("t2_mochila_terminos", TEMA, CAP, "Elegir términos con presupuesto: ortogonalidad y mochila",
          "Con columnas ortogonales (armónicos) elegir términos con un presupuesto de complejidad ES una mochila: el error predicho por las "
          "ganancias coincide con el real. Con columnas correlacionadas (contraejemplo) deja de serlo y el método pierde su garantía.",
          [Param("fuente", "enum", "armonica", opciones=("armonica", "contraejemplo"), etiqueta="Fuente",
                 ayuda="armonica: serie de senos y cosenos ortogonales. contraejemplo: tres columnas, dos casi iguales."),
           Param("n", "int", 64, 8, 256, etiqueta="Puntos (armonica)"), Param("K", "int", 6, 1, 16, etiqueta="Armónicos K (armonica)"),
           Param("constante", "float", 0.0, -100.0, 100.0, etiqueta="Constante verdadera"),
           Param("senos", "lista", [1.5, 0.0, 0.8], -100.0, 100.0, elemento="float", max_items=16, etiqueta="Amplitudes de sin(kx), k=1,2,…"),
           Param("cosenos", "lista", [0.0, 1.0], -100.0, 100.0, elemento="float", max_items=16, etiqueta="Amplitudes de cos(kx), k=1,2,…"),
           Param("ruido", "float", 0.05, 0.0, 5.0, etiqueta="Ruido (desviación absoluta)"), param_semilla(3),
           Param("W", "int", 8, 1, 200, etiqueta="Presupuesto de complejidad W", ayuda="Suma máxima de tamaños de los términos elegidos."),
           Param("metodo", "enum", "dp", opciones=tuple(METODOS), etiqueta="Método de mochila"),
           Param("eps", "float", 0.2, 0.01, 0.99, etiqueta="ε del FPTAS"),
           Param("exigir_ortogonal", "bool", False, etiqueta="Exigir ortogonalidad", ayuda="Si es true, columnas no ortogonales dan error 422."),
           Param("comparar_exacto", "bool", True, etiqueta="Comparar con el exacto (fuerza bruta)")],
          cuenta_operaciones=True)

def t2_mochila_terminos(p: Params, ctx: Contexto) -> dict:
    cont = ctx.contador()
    formula = datos = None

    if p.fuente == "armonica":
        if p.K >= p.n / 2:
            raise ParametroInvalido("El parámetro 'K' debe ser menor que n/2 para que los armónicos sean ortogonales.", "K")
        terminos = biblioteca_armonica(p.n, p.K)
        datos = datos_armonicos(p.n, p.constante, {k: a for k, a in enumerate(p.senos, 1)}, {k: b for k, b in enumerate(p.cosenos, 1)},
                                p.ruido, p.semilla)
        columnas, y, pesos = [list(t.columna) for t in terminos], list(datos.ys), [t.costo for t in terminos]
        nombres: list[Any] = [t.expr for t in terminos]
    else:
        columnas, y, pesos, W0 = contraejemplo_no_ortogonal(p.semilla)
        nombres = ["columna a", "columna b (≈ a)", "columna c"]
        if p.W == 8:
            ctx.advertir(f"El contraejemplo del paquete usa W = {W0}; con W = 8 caben todas las columnas.")
    
    try:
        r = resolver_con_mochila(columnas, y, pesos, p.W, p.metodo, p.eps if p.metodo == "fptas" else None,
                                 exigir_ortogonal=p.exigir_ortogonal, contador=cont)
    except ValueError as e:
        raise ParametroInvalido(f"El parámetro 'exigir_ortogonal' bloqueó la selección: {e}", "exigir_ortogonal") from None
   
    ganan = ganancias(columnas, y)
    exacto = None
    if p.comparar_exacto:
        trabajo = _trabajo_exacto(pesos, p.W, len(y)) if len(columnas) <= 14 else None
        if trabajo is None:
            ctx.advertir("Con más de 14 columnas no se calcula la selección exacta por fuerza bruta.")
        elif trabajo > c.MAX_TRABAJO_EXACTO:
            ctx.advertir(f"No se calculó la selección exacta: los subconjuntos factibles cuestan ~{trabajo:.1e} operaciones "
                         f"(tope {c.MAX_TRABAJO_EXACTO:.0e}); reduce W, K o n.")
        else:
            ind, err = seleccion_exacta_por_fuerza_bruta(columnas, y, pesos, p.W)
            exacto = {"indices": ind, "error": err}
    
    salida: dict[str, Any] = {
        "fuente": p.fuente, "ortogonal": es_ortogonal(columnas), "defecto_de_ortogonalidad": defecto_de_ortogonalidad(columnas),
        "columnas": [{"indice": i, "termino": nombres[i], "peso": pesos[i], "ganancia": ganan[i], "elegida": i in r.indices}
                     for i in range(len(columnas))],
        "resultado": {"indices": r.indices, "valor": r.valor, "peso": r.peso, "error_vacio": r.error_vacio, "error_predicho": r.error_predicho,
                      "error": r.error, "metodo": r.metodo, "operaciones": r.operaciones, "garantia": r.garantia, "razon": r.razon,
                      "predicho_coincide": r.predicho_coincide, "descripcion_garantia": r.garantia.descripcion},
        "exacto": exacto,
        "razon_error": (r.error / exacto["error"] if exacto and exacto["error"] > 1e-9 * max(r.error_vacio, 1e-300) else None),
        "perdida_relativa": ((r.error - exacto["error"]) / r.error_vacio if exacto and r.error_vacio > 0 else None),
        "es_el_exacto": None if exacto is None else math.isclose(r.error, exacto["error"], rel_tol=1e-9, abs_tol=1e-12),
        "formula": None,
    }
    
    if datos is not None and r.indices:
        coefs, ecm = minimos_cuadrados([columnas[i] for i in r.indices], y, 1e-9, cont)
        f = combinacion_lineal(coefs, [nombres[i] for i in r.indices])
        salida.update(formula=f, coeficientes=coefs, error_ajuste=ecm, curva=c.curva_de(f, datos, 300),
                      puntos=c.puntos_de(datos), conjunto=c.info_datos(datos))
    return salida


@comprobacion("t2_mochila_terminos", "armónicos ortogonales: el error predicho coincide con el real, la garantía es 'exacto' y el DP iguala al exacto")
def _c_mt(r: dict) -> bool:
    d = r["datos"]
    res = d["resultado"]
    return (d["ortogonal"] and res["predicho_coincide"] and res["garantia"] == "exacto" and res["razon"] == 1.0
            and d["es_el_exacto"] is True and res["error"] < res["error_vacio"] / 5)


@comprobacion("t2_mochila_terminos", "contraejemplo no ortogonal: sin garantía, el error predicho no coincide y la mochila pierde >10 % del error inicial frente al exacto")
def _c_mt_contra(r: dict) -> bool:
    d = llamar("t2_mochila_terminos", {"fuente": "contraejemplo", "W": 4})["datos"]
    res = d["resultado"]
    bloqueado = llamar("t2_mochila_terminos", {"fuente": "contraejemplo", "W": 4, "exigir_ortogonal": True})
    return (not d["ortogonal"] and res["garantia"] == "sin_garantia" and not res["predicho_coincide"]
            and d["perdida_relativa"] > 0.1 and bloqueado["ok"] is False
            and bloqueado["error"]["parametro"] == "exigir_ortogonal")


@comprobacion("t2_mochila", "BB con poda pero SIN ordenar pierde el óptimo y se etiqueta sin garantía; ordenado sí lo conserva")
def _c_bb_sin_ordenar(r: dict) -> bool:
    d = llamar("t2_mochila", {"metodos": ["bb"], "ordenar": False})
    f = d["datos"]["filas"][0]
    return f["garantia"] == "sin_garantia" and f["valor"] < d["datos"]["optimo_dp"] and f["cumple_la_garantia"] is None and bool(d["advertencias"])
