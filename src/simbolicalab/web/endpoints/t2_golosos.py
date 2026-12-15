from __future__ import annotations

import math
from typing import Any

from ...nucleo.contador import PresupuestoAgotado
from ...solvers.greedy import combinacion_lineal
from ...rs.expresion import tamano
from ...rs.invariantes import InvarianteViolado
from ...tecnicas.matroides import (MAX_ELEMENTOS_EXHAUSTIVO, MatroideLineal, discrepancia, greedy_base, greedy_base_lineal, mejor_base_por_fuerza_bruta, rango_exacto, sistema_sin_intercambio, verificar_axiomas)
from ...tecnicas.variantes_matroides import independencia_por_pares
from ...tecnicas.ajuste_lineal import mejor_subconjunto, minimos_cuadrados, seleccion_hacia_adelante
from ...tecnicas.biblioteca import REDUCCIONES, biblioteca_de_terminos, reducir_biblioteca
from ..nucleo_api import Contexto, Param, ParametroInvalido, Params, comprobacion, endpoint, param_presupuesto
from . import comunes as c

TEMA = "tema2"
CAP = "Golosos y matroides"


def _pasos(orden: list[int], elegidos: tuple[int, ...], costos: list[float]) -> list[dict[str, Any]]:
    return [{"paso": i + 1, "elemento": e, "costo": costos[e], "aceptado": e in elegidos} for i, e in enumerate(orden)]


def _orden(costos: list[float]) -> list[int]:
    return sorted(range(len(costos)), key=lambda i: (costos[i], i))  # mismo criterio que greedy_base



@endpoint("t2_matroides", TEMA, CAP, "Matroides: el goloso es óptimo… cuando hay intercambio",
          "Tres casos: (lineal) términos de la biblioteca como columnas, donde el goloso es óptimo; (sin_intercambio) un sistema de "
          "independencia que viola el axioma de intercambio y donde el goloso falla; (por_pares) un oráculo de independencia por "
          "pares que no coincide con la independencia lineal.",
          [Param("caso", "enum", "lineal", opciones=("lineal", "sin_intercambio", "por_pares"), etiqueta="Caso"),
           
           *c.params_conjunto(), *c.params_gramatica(),

           Param("max_tam", "int", 3, 1, 4, etiqueta="Tamaño máximo de los términos"),

           Param("n_elementos", "int", 11, 2, MAX_ELEMENTOS_EXHAUSTIVO, etiqueta="Elementos (términos) a usar",
                 ayuda="Los primeros n términos de la biblioteca; la verificación exhaustiva admite hasta 12."),
           param_presupuesto(2_000_000, 4_000_000)],
          cuenta_operaciones=True)

def t2_matroides(p: Params, ctx: Contexto) -> dict:
    cont = ctx.contador(p.presupuesto)
    elementos: list[dict[str, Any]] = []
    extra: dict[str, Any] = {}

    if p.caso == "sin_intercambio":
        oraculo, costos, n = sistema_sin_intercambio()
        elementos = [{"indice": i, "formula": f"elemento {i}", "costo": costos[i]} for i in range(n)]
    else:
        d = c.datos_de(p)
        terminos, _ = biblioteca_de_terminos(d, c.gramatica_de(p, d), p.max_tam, contador=cont)
        terminos = terminos[:p.n_elementos]
        if len(terminos) < 2:
            raise ParametroInvalido("La biblioteca tiene menos de 2 términos: sube 'max_tam' o añade operadores.", "max_tam")
        n, costos = len(terminos), [float(t.costo) for t in terminos]
        elementos = [{"indice": i, "formula": t.expr, "costo": costos[i]} for i, t in enumerate(terminos)]
        m = MatroideLineal([t.columna for t in terminos], contador=cont)
        oraculo = m.oraculo() if p.caso == "lineal" else independencia_por_pares([t.columna for t in terminos])
        extra["rango_lineal"] = m.rango(range(n))

    try:
        axiomas = {"cumple": True, "mensaje": None, "estadisticas": verificar_axiomas(oraculo, n)}
    except InvarianteViolado as e:
        axiomas = {"cumple": False, "mensaje": str(e), "estadisticas": None}

    if p.caso == "lineal":
        g = greedy_base_lineal(m, costos)
    else:
        g = greedy_base(oraculo, costos)

    optimo, bases = mejor_base_por_fuerza_bruta(oraculo, costos)
    salida: dict[str, Any] = {
        "caso": p.caso, "n": n, "elementos": elementos, "axiomas": axiomas,
        "goloso": {"elegidos": g.elegidos, "descartados": g.descartados, "costo": g.costo, "pasos": _pasos(_orden(costos), g.elegidos, costos)},
        "optimo": {"costo": optimo, "bases": [sorted(b) for b in bases]},
        "goloso_es_optimo": math.isclose(g.costo, optimo, rel_tol=1e-12, abs_tol=1e-12),
        "razon": g.costo / optimo if optimo > 0 else None, **extra,
    }
    if p.caso == "por_pares":
        lineal = m.oraculo()
        S = discrepancia(oraculo, lineal, n)
        salida["discrepancia"] = {"conjunto": sorted(S) if S is not None else None,
                                  "independiente_por_pares": oraculo(S) if S is not None else None,
                                  "independiente_lineal": lineal(S) if S is not None else None}
        salida["goloso"]["rango_real_de_lo_elegido"] = m.rango(g.elegidos)
    return salida


@comprobacion("t2_matroides", "caso lineal: cumple los axiomas y el goloso alcanza el costo óptimo")
def _c_lineal(r: dict) -> bool:
    d = r["datos"]
    return d["axiomas"]["cumple"] and d["goloso_es_optimo"] and len(d["goloso"]["elegidos"]) == d["rango_lineal"]


@comprobacion("t2_matroides", "sin intercambio: el axioma falla y el goloso paga 6 frente al óptimo 4 (razón 1,5)")
def _c_sin(r: dict) -> bool:
    from ..nucleo_api import llamar
    d = llamar("t2_matroides", {"caso": "sin_intercambio"})["datos"]
    return (not d["axiomas"]["cumple"] and "intercambio" in d["axiomas"]["mensaje"] and not d["goloso_es_optimo"]
            and d["goloso"]["costo"] == 6 and d["optimo"]["costo"] == 4 and d["razon"] == 1.5)


@comprobacion("t2_matroides", "por pares: el oráculo difiere de la independencia lineal y el goloso elige columnas dependientes")
def _c_pares(r: dict) -> bool:
    from ..nucleo_api import llamar
    d = llamar("t2_matroides", {"caso": "por_pares"})["datos"]
    dis = d["discrepancia"]
    return (dis["conjunto"] is not None and dis["independiente_por_pares"] and not dis["independiente_lineal"]
            and d["goloso"]["rango_real_de_lo_elegido"] < len(d["goloso"]["elegidos"]))



@endpoint("t2_goloso", TEMA, CAP, "Selección hacia adelante frente al mejor subconjunto",
          "Elige k términos de la biblioteca uno a uno por mayor ganancia de error (goloso) y lo compara con el mejor subconjunto "
          "exacto cuando es calculable: aquí el criterio de error ya no es un matroide y el goloso puede perder.",
          [*c.params_conjunto(), *c.params_gramatica(),
           Param("max_tam", "int", 4, 1, 4, etiqueta="Tamaño máximo de los términos"),
           Param("k", "int", 2, 1, 6, etiqueta="Términos a elegir"),
           Param("reduccion", "enum", "paralelas", opciones=tuple(REDUCCIONES), etiqueta="Reducción de la biblioteca",
                 ayuda="ninguna, paralelas (quita columnas proporcionales) o base (solo una base lineal)."),
           param_presupuesto(2_000_000, 4_000_000)],
          cuenta_operaciones=True, heuristico=True)

def t2_goloso(p: Params, ctx: Contexto) -> dict:
    d = c.datos_de(p)
    cont = ctx.contador(p.presupuesto)
    terminos, tabla = biblioteca_de_terminos(d, c.gramatica_de(p, d), p.max_tam, contador=cont)

    if tabla.agotado:
        raise PresupuestoAgotado(p.presupuesto, cont.total)
    
    idx = reducir_biblioteca(terminos, p.reduccion, contador=cont)
    cols = [terminos[i].columna for i in idx]
    sel = seleccion_hacia_adelante(cols, d.ys, p.k, [float(terminos[i].costo) for i in idx], contador=cont)

    if not sel.indices:
        raise ParametroInvalido("Ninguna columna de la biblioteca reduce el error; prueba otro conjunto.", "conjunto")
    
    elegidos = [idx[i] for i in sel.indices]
    coefs, ecm = minimos_cuadrados([terminos[i].columna for i in elegidos], d.ys, 1e-9, cont)
    formula = combinacion_lineal(coefs, [terminos[i].expr for i in elegidos])
    exacto = None
    k_real = len(sel.indices)
    trabajo = math.comb(len(cols), k_real) * len(d) * k_real ** 2  

    if trabajo > c.MAX_TRABAJO_EXACTO:
        ctx.advertir(f"No se calculó el subconjunto exacto: C({len(cols)}, {k_real}) combinaciones con {len(d)} puntos "
                     f"(~{trabajo:.1e} operaciones) superan el tope de {c.MAX_TRABAJO_EXACTO:.0e}; reduce k, max_tam o n.")
    else:
        try:
            S, e_ex = mejor_subconjunto(cols, d.ys, k_real)
            exacto = {"indices": [idx[i] for i in S], "terminos": [terminos[idx[i]].expr for i in S], "error": e_ex}
        except ValueError as e:
            ctx.advertir(f"No se calculó el subconjunto exacto: {e}.")
            
    return {
        "conjunto": c.info_datos(d), "terminos_en_biblioteca": len(terminos), "terminos_tras_reducir": len(idx),
        "pasos": [{"paso": i + 1, "indice": elegidos[i], "termino": terminos[elegidos[i]].expr, "costo": terminos[elegidos[i]].costo,
                   "error": e} for i, e in enumerate(sel.errores)],
        "goloso": {"indices": elegidos, "error": ecm, "formula": formula, "coeficientes": coefs},
        "exacto": exacto, "razon_error": (ecm / exacto["error"] if exacto and exacto["error"] > 0 else None),
        "goloso_es_optimo": None if exacto is None else math.isclose(ecm, exacto["error"], rel_tol=1e-9, abs_tol=1e-12),
        "curva": c.curva_de(formula, d), "residuos": c.residuos_de(formula, d), "puntos": c.puntos_de(d),
    }


@comprobacion("t2_goloso", "el error baja en cada paso y el exacto nunca es peor que el goloso")
def _c_goloso(r: dict) -> bool:
    d = r["datos"]
    errores = [x["error"] for x in d["pasos"]]
    return (all(a >= b - 1e-12 for a, b in zip(errores, errores[1:])) and d["exacto"] is not None
            and d["exacto"]["error"] <= d["goloso"]["error"] * (1 + 1e-9))


@comprobacion("t2_goloso", "en Kepler real el goloso halla a * sqrt(a) como primer término; con ruido y k=3 el goloso pierde frente al exacto")
def _c_goloso_pierde(r: dict) -> bool:
    from ..nucleo_api import llamar
    primero = r["datos"]["pasos"][0]["termino"]
    ruidoso = llamar("t2_goloso", {"conjunto": "kepler_sintetico", "ruido": 0.1, "semilla": 2, "k": 3, "max_tam": 3})["datos"]
    return primero == "a * sqrt(a)" and ruidoso["goloso_es_optimo"] is False and ruidoso["razon_error"] > 1.05
