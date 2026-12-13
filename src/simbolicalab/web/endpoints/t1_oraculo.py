from __future__ import annotations

import math

from ...rs import Gramatica, contar_por_size, costo_fuerza_bruta, enumerar, mayor_size_alcanzable
from ...rs.error import METRICAS
from ...rs.expresion import tamano
from ...cotas.ordenamiento import frente_de_pareto, frente_de_pareto_cuadratico
from ...nucleo.contador import PresupuestoAgotado
from ...solvers import SolverFuerzaBruta, SolverMedia
from ..nucleo_api import (Contexto, Param, Params, comprobacion, endpoint, param_max_eventos, param_presupuesto, traza_a_datos)
from . import comunes as c

TEMA = "tema1"
CAP = "Oráculo y explosión combinatoria"



@endpoint("t1_oraculo", TEMA, CAP, "Oráculo de fuerza bruta",
          "Enumera todas las fórmulas hasta un tamaño y devuelve la de menor error (con el invariante 'mejor = mínimo visto' "
          "vigilado), junto a la referencia SolverMedia y la coincidencia entre costo teórico y real.",
          [*c.params_conjunto(), *c.params_gramatica(), c.param_metrica(),
           Param("max_tam", "int", 5, 1, 8, etiqueta="Tamaño máximo", ayuda="Nodos máximos de la fórmula; el costo crece explosivamente."),
           Param("vigilar", "bool", True, etiqueta="Vigilar invariante", ayuda="Comprueba tras cada fórmula que 'mejor' es el mínimo visto."),
           param_presupuesto(2_000_000), param_max_eventos(100)],
          cuenta_operaciones=True)

def t1_oraculo(p: Params, ctx: Contexto) -> dict:
    d = c.datos_de(p)
    g = c.gramatica_de(p, d)
    tz = ctx.traza(p.max_eventos)
    res = SolverFuerzaBruta(p.max_tam, p.metrica, p.vigilar).resolver(d, g, ctx.presupuesto(p.presupuesto), tz)
    media = SolverMedia().resolver(d, g, ctx.presupuesto(p.presupuesto))
    em = c.expr_de(media.expresion)
    err_media = METRICAS[p.metrica](em, d, ctx.contador()) if em is not None else math.inf
    if res.agotado:
        ctx.advertir("El presupuesto se agotó: el resultado es el mejor entre las fórmulas alcanzadas, no el óptimo del espacio.")
    teorico = costo_fuerza_bruta(g, p.max_tam, len(d))
    return {
        "conjunto": c.info_datos(d), "gramatica": c.info_gramatica(g), "metrica": p.metrica,
        "resultado": c.resumen_resultado(res, d),
        "referencia_media": {"formula": em, "error": err_media, "error_ecm": media.error, "operaciones": media.operaciones},
        "mejora_sobre_media": (err_media / res.error if res.error > 0 and math.isfinite(res.error) else None),
        "espacio": {"por_tamano": [{"tamano": s, "formulas": n} for s, n in enumerate(contar_por_size(g, p.max_tam)) if s >= 1],
                    "costo_teorico": teorico, "costo_real": res.operaciones,
                    "coincide": None if res.agotado else teorico == res.operaciones},
        "puntos": c.puntos_de(d), "mejoras": traza_a_datos(tz),
    }


@comprobacion("t1_oraculo", "el oráculo encuentra a * sqrt(a) en Kepler real")
def _c_kepler(r: dict) -> bool:
    return r["datos"]["resultado"]["formula"] == "a * sqrt(a)" and r["datos"]["resultado"]["error"] < 0.01


@comprobacion("t1_oraculo", "costo teórico (costo_fuerza_bruta) == operaciones reales contadas")
def _c_costo(r: dict) -> bool:
    return r["datos"]["espacio"]["coincide"] is True


@comprobacion("t1_oraculo", "el oráculo supera a la media de referencia")
def _c_media(r: dict) -> bool:
    return r["datos"]["resultado"]["error"] < r["datos"]["referencia_media"]["error"]



@endpoint("t1_espacio", TEMA, CAP, "Explosión del espacio de búsqueda",
          "Cuenta las fórmulas de cada tamaño, el costo de la fuerza bruta y el mayor tamaño alcanzable con un presupuesto dado.",
          [c.param_variable(), *c.params_gramatica(),
           Param("max_tam", "int", 12, 1, 30, etiqueta="Tamaño máximo"),
           Param("n_puntos", "int", 30, 1, 100_000, etiqueta="Puntos de datos", ayuda="Cada fórmula se evalúa en todos los puntos."),
           Param("presupuestos", "lista", [10**6, 10**9, 10**12, 10**15], 1, 9 * 10**15, elemento="int", min_items=1, max_items=8,
                 etiqueta="Presupuestos de operaciones"),
           Param("ops_por_segundo", "float", 1e9, 1.0, 1e18, etiqueta="Operaciones por segundo",
                 ayuda="Solo para traducir operaciones a segundos estimados.")])

def t1_espacio(p: Params, ctx: Contexto) -> dict:
    g = c.gramatica_con_variable(p)
    n = contar_por_size(g, p.max_tam)
    acum, filas = 0, []
    for s in range(1, p.max_tam + 1):
        acum += n[s]
        costo = costo_fuerza_bruta(g, s, p.n_puntos)
        filas.append({"tamano": s, "formulas": n[s], "acumuladas": acum, "log10_formulas": math.log10(n[s]) if n[s] else None,
                      "costo_operaciones": costo, "segundos_estimados": costo / p.ops_por_segundo})
    return {"gramatica": c.info_gramatica(g), "n_puntos": p.n_puntos, "filas": filas,
            "alcanzable": [{"operaciones": o, "mayor_tamano": mayor_size_alcanzable(g, o, p.n_puntos)} for o in p.presupuestos]}


@comprobacion("t1_espacio", "el conteo coincide con la enumeración real hasta el tamaño 5")
def _c_espacio(r: dict) -> bool:
    g = Gramatica(variables=("x",))
    real = [0] * 6
    for e in enumerar(g, 5):
        real[tamano(e)] += 1
    return [f["formulas"] for f in r["datos"]["filas"][:5]] == real[1:6]


@comprobacion("t1_espacio", "el mayor tamaño alcanzable crece con el presupuesto, pero muy despacio")
def _c_alcanzable(r: dict) -> bool:
    t = [a["mayor_tamano"] for a in r["datos"]["alcanzable"]]
    return t == sorted(t) and t[-1] - t[0] <= 12 and t[0] < t[-1]



@endpoint("t1_pareto", TEMA, CAP, "Frente de Pareto error-tamaño",
          "Evalúa todas las fórmulas hasta un tamaño y devuelve el frente de Pareto (menor error por cada tamaño) "
          "con el algoritmo lineal de cotas/, contrastado con el cuadrático.",
          [*c.params_conjunto(), *c.params_gramatica(), c.param_metrica(),
           Param("max_tam", "int", 4, 1, 6, etiqueta="Tamaño máximo"),
           Param("max_nube", "int", 1500, 10, 5000, etiqueta="Puntos de la nube", ayuda="Máximo de fórmulas devueltas para el diagrama de dispersión."),
           param_presupuesto(2_000_000)],
          cuenta_operaciones=True)

def t1_pareto(p: Params, ctx: Contexto) -> dict:
    d = c.datos_de(p)
    g = c.gramatica_de(p, d)
    cont = ctx.contador(p.presupuesto)
    medir = METRICAS[p.metrica]
    formulas, tams, errs = [], [], []
    try:
        for e in enumerar(g, p.max_tam, cont):
            formulas.append(e)
            tams.append(tamano(e))
            errs.append(medir(e, d, cont))
    except PresupuestoAgotado:
        formulas, tams = formulas[:len(errs)], tams[:len(errs)]
        ctx.advertir("El presupuesto se agotó: el frente se calcula con las fórmulas evaluadas hasta ese momento.")
    if not formulas:
        return {"conjunto": c.info_datos(d), "n_formulas": 0, "frente": [], "por_tamano": [], "nube": [], "puntos": c.puntos_de(d)}
    frente = frente_de_pareto(tams, errs, ctx.contador())
    if len(formulas) <= 1500:
        coincide = frente == frente_de_pareto_cuadratico(tams, errs)
    else:
        coincide = None
        ctx.advertir("Con más de 1500 fórmulas no se ejecuta la versión cuadrática de contraste.")
    por_tam: dict[int, dict] = {}
    for i, (s, er) in enumerate(zip(tams, errs)):
        q = por_tam.setdefault(s, {"tamano": s, "formulas": 0, "mejor_error": math.inf, "mejor": None})
        q["formulas"] += 1
        if er < q["mejor_error"]:
            q["mejor_error"], q["mejor"] = er, formulas[i]
    paso = max(1, math.ceil(len(formulas) / p.max_nube))
    return {
        "conjunto": c.info_datos(d), "metrica": p.metrica, "n_formulas": len(formulas),
        "frente": [{"indice": i, "tamano": tams[i], "error": errs[i], "formula": formulas[i],
                    "curva": c.curva_de(formulas[i], d)} for i in frente],
        "coincide_con_cuadratico": coincide,
        "por_tamano": [por_tam[s] for s in sorted(por_tam)],
        "nube": [{"tamano": tams[i], "error": errs[i]} for i in range(0, len(formulas), paso)],
        "puntos": c.puntos_de(d),
    }


@comprobacion("t1_pareto", "el frente es estrictamente decreciente en error y coincide con la versión cuadrática")
def _c_pareto(r: dict) -> bool:
    f = r["datos"]["frente"]
    return (r["datos"]["coincide_con_cuadratico"] is True and len(f) >= 2
            and all(a["error"] > b["error"] and a["tamano"] < b["tamano"] for a, b in zip(f, f[1:])))
