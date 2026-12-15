from __future__ import annotations

import math
import random

from ...cotas.informacion import arbol_de_decision, cota_de_ordenar
from ...cotas.ordenamiento import insercion, mergesort, ordenar_por_conteo, ordenar_por_error, peor_caso_exacto
from ...cotas.adversario import (evaluar_todas, jugar_contra_el_adversario, mejor_formula, mirar_solo_la_mitad, saltar_la_primera, saltar_la_ultima, verificar_instancia)
from ...cotas.identificacion import (DisenoDeExperimento, candidatas_en_el_dominio, cota_de_identificacion, x_separadores)
from ...rs import enumerar
from ...rs.expresion import a_cadena
from .. import expresiones
from ..nucleo_api import Contexto, Param, Params, comprobacion, endpoint, llamar, param_semilla
from . import comunes as c

TEMA = "tema1"
CAP = "Cotas inferiores"

ALGORITMOS_ORDEN = {"insercion": insercion, "mergesort": mergesort}


@endpoint("t1_cotas_orden", TEMA, CAP, "Cota de información para ordenar",
          "Toda ordenación por comparaciones necesita ⌈log₂ n!⌉ comparaciones en el peor caso: tabla de la cota, peor caso exacto de "
          "inserción y mergesort, y el árbol de decisión completo para n pequeño.",
          [Param("n_cota", "int", 12, 1, 40, etiqueta="Tabla de la cota hasta n"),
           Param("n_exacto", "int", 6, 1, 7, etiqueta="Peor caso exacto hasta n", ayuda="Prueba las n! permutaciones."),
           Param("algoritmo", "enum", "mergesort", opciones=tuple(ALGORITMOS_ORDEN), etiqueta="Algoritmo del árbol"),
           Param("n_arbol", "int", 3, 1, 6, etiqueta="n del árbol de decisión")])

def t1_cotas_orden(p: Params, ctx: Contexto) -> dict:
    tabla = [{"n": n, "factorial": math.factorial(n), "cota": cota_de_ordenar(n), "n_log2_n": n * math.log2(n) if n > 0 else 0.0}
             for n in range(1, p.n_cota + 1)]
    exacto = [{"n": n, "cota": cota_de_ordenar(n), "insercion": peor_caso_exacto(insercion, n),
               "mergesort": peor_caso_exacto(mergesort, n)} for n in range(1, p.n_exacto + 1)]
    arbol = arbol_de_decision(ALGORITMOS_ORDEN[p.algoritmo], p.n_arbol)
    return {"tabla_cota": tabla, "peor_caso_exacto": exacto,
            "arbol_de_decision": {"algoritmo": p.algoritmo, "n": arbol.n, "altura": arbol.altura, "hojas": arbol.hojas,
                                  "factorial": math.factorial(p.n_arbol), "cota": cota_de_ordenar(p.n_arbol),
                                  "optimo": arbol.altura == cota_de_ordenar(p.n_arbol), "arbol": arbol.como_dict()}}



@comprobacion("t1_cotas_orden", "peor caso exacto >= ⌈log2 n!⌉ siempre; mergesort alcanza la cota para n=4; el árbol tiene n! hojas")
def _c_orden(r: dict) -> bool:
    d = r["datos"]
    ex = {x["n"]: x for x in d["peor_caso_exacto"]}
    return (all(x["insercion"] >= x["cota"] and x["mergesort"] >= x["cota"] for x in ex.values())
            and ex[4]["mergesort"] == ex[4]["cota"] == 5 and d["arbol_de_decision"]["hojas"] == 6
            and d["arbol_de_decision"]["altura"] >= d["arbol_de_decision"]["cota"])


ALGORITMOS_ADV = {"evaluar_todas": evaluar_todas, "saltar_la_ultima": saltar_la_ultima,
                  "saltar_la_primera": saltar_la_primera, "mirar_solo_la_mitad": mirar_solo_la_mitad}


@endpoint("t1_adversario", TEMA, CAP, "Argumento del adversario: hay que mirar todas",
          "Un adversario responde a las consultas de cuatro algoritmos para hallar el mínimo; cualquiera que se salte una candidata "
          "recibe una instancia concreta donde falla.",
          [Param("n", "int", 8, 2, 64, etiqueta="Candidatas n")])
def t1_adversario(p: Params, ctx: Contexto) -> dict:
    filas = []
    for nombre, alg in ALGORITMOS_ADV.items():
        partida = jugar_contra_el_adversario(alg, p.n)
        verif = None
        if partida.instancia is not None:
            ok, r = verificar_instancia(alg, partida.instancia)
            verif = {"correcto": ok, "respuesta": r}
        filas.append({"algoritmo": nombre, "consultas": partida.consultas, "respuesta": partida.respuesta,
                      "correcto_contra_adversario": partida.correcta, "instancia_que_lo_engana": partida.instancia,
                      "verificacion_en_la_instancia": verif})
    return {"n": p.n, "cota_consultas": p.n, "filas": filas}


@comprobacion("t1_adversario", "solo evaluar_todas es correcto; los demás fallan en la instancia que fabrica el adversario")
def _c_adv(r: dict) -> bool:
    f = {x["algoritmo"]: x for x in r["datos"]["filas"]}
    return (f["evaluar_todas"]["correcto_contra_adversario"] and f["evaluar_todas"]["consultas"] == r["datos"]["n"]
            and all(not f[a]["correcto_contra_adversario"] and f[a]["verificacion_en_la_instancia"]["correcto"] is False
                    for a in ("saltar_la_ultima", "saltar_la_primera", "mirar_solo_la_mitad")))


@endpoint("t1_omision", TEMA, CAP, "Omitir candidatas: el óptimo se pierde",
          "Busca la mejor fórmula con mejor_formula omitiendo las últimas k candidatas: cuando la omitida es la óptima, el error empeora.",
          [*c.params_conjunto(), *c.params_gramatica(), c.param_metrica(),
           Param("max_tam", "int", 4, 1, 5, etiqueta="Tamaño máximo"),
           Param("omitir_ultimas", "lista", [0, 20, 50, 70, 100], 0, 100_000, elemento="int", min_items=1, max_items=8,
                 etiqueta="Candidatas omitidas al final")],
          cuenta_operaciones=True)

def t1_omision(p: Params, ctx: Contexto) -> dict:
    d = c.datos_de(p)
    g = c.gramatica_de(p, d)
    candidatas = list(enumerar(g, p.max_tam, ctx.contador()))
    filas = []

    for k in p.omitir_ultimas:
        if k >= len(candidatas):
            filas.append({"omitidas": k, "indice": None, "formula": None, "error": None, "contiene_al_optimo": None})
            continue
        i, err = mejor_formula(candidatas, d, p.metrica, ctx.contador(), omitir_ultimas=k)
        filas.append({"omitidas": k, "indice": i, "formula": candidatas[i], "error": err})

    ref = next((f for f in filas if f["omitidas"] == 0), None)
    optimo = ref["indice"] if ref else mejor_formula(candidatas, d, p.metrica, ctx.contador())[0]
    for f in filas:
        if f["indice"] is not None:
            f["encuentra_el_optimo"] = f["indice"] == optimo
    return {"conjunto": c.info_datos(d), "n_candidatas": len(candidatas), "indice_optimo": optimo,
            "formula_optima": candidatas[optimo], "filas": filas}


@comprobacion("t1_omision", "sin omitir se encuentra a * sqrt(a); omitir las últimas hasta saltarse la óptima empeora el error")
def _c_omision(r: dict) -> bool:
    d = r["datos"]
    f = d["filas"]
    return (d["formula_optima"] == "a * sqrt(a)" and f[0]["encuentra_el_optimo"] is True
            and any(x["encuentra_el_optimo"] is False and x["error"] > f[0]["error"] for x in f if x["indice"] is not None))



@endpoint("t1_conteo", TEMA, CAP, "Ordenar por conteo rompe la cota",
          "Con claves enteras acotadas, ordenar por conteo cuesta O(n + k) y supera ⌈log₂ n!⌉: la cota solo vale para comparaciones.",
          [Param("tamanos", "lista", [100, 1000, 5000], 2, 10_000, elemento="int", min_items=1, max_items=6, etiqueta="Tamaños n"),
           Param("maximo", "int", 100, 1, 100_000, etiqueta="Valor máximo de las claves"), param_semilla()],
          cuenta_operaciones=True)

def t1_conteo(p: Params, ctx: Contexto) -> dict:
    rng = random.Random(p.semilla)
    filas = []
    for n in p.tamanos:
        claves = [rng.randint(0, p.maximo) for _ in range(n)]
        c1, c2 = ctx.contador(), ctx.contador()
        orden = ordenar_por_conteo(claves, p.maximo, c1)
        ordenar_por_error([float(k) for k in claves], c2)
        cota = cota_de_ordenar(n)
        filas.append({"n": n, "maximo": p.maximo, "operaciones_conteo": c1.total, "comparaciones_mergesort": c2.total,
                      "cota_comparaciones": cota, "conteo_bajo_la_cota": c1.total < cota,
                      "correcto": [claves[i] for i in orden] == sorted(claves)})
    return {"filas": filas}


@comprobacion("t1_conteo", "el conteo ordena bien y, con claves en [0,100], usa menos operaciones que la cota de comparaciones para n grande")
def _c_conteo(r: dict) -> bool:
    f = r["datos"]["filas"]
    return all(x["correcto"] for x in f) and f[-1]["conteo_bajo_la_cota"] and f[-1]["comparaciones_mergesort"] >= f[-1]["cota_comparaciones"]



@endpoint("t1_identificacion", TEMA, CAP, "Identificar la ley: diseño de experimento",
          "Entre las fórmulas distinguibles en los x del conjunto, calcula la cota ⌈log₂ K⌉ de consultas «¿f(x) ≤ umbral?», "
          "construye el mejor diseño de experimento y el camino de consultas que identifica la ley oculta.",
          [*c.con_maximo(c.params_conjunto(), n=150), *c.params_gramatica(), Param("max_tam", "int", 4, 1, 5, etiqueta="Tamaño máximo")],
          cuenta_operaciones=True)

def t1_identificacion(p: Params, ctx: Contexto) -> dict:
    d = c.datos_de(p)
    g = c.gramatica_de(p, d)
    formulas = list(enumerar(g, p.max_tam, ctx.contador()))
    reps, firmas = candidatas_en_el_dominio(formulas, d.nombre_x, d.xs)
    diseno = DisenoDeExperimento(firmas)
    prof = diseno.profundidades()
    cota = cota_de_identificacion(len(reps))

    def camino(i: int) -> list[dict]:
        return [{"x_indice": q.x_indice, "x": d.xs[q.x_indice], "umbral": q.umbral, "respuesta": r} for q, r in diseno.consultas_para(i)]

    ley = None
    if d.ley_oculta:
        objetivo = a_cadena(expresiones.parsear(d.ley_oculta, (d.nombre_x,)))
        for j, i in enumerate(reps):
            if a_cadena(formulas[i]) == objetivo:
                ley = {"formula": formulas[i], "profundidad": prof[j], "camino": camino(j)}
                break
    return {"conjunto": c.info_datos(d), "n_formulas": len(formulas), "n_clases_distinguibles": len(reps),
            "cota_consultas": cota, "peor_caso": max(prof), "medio": sum(prof) / len(prof),
            "x_separadores": x_separadores(firmas), "ley": ley,
            "candidatas": [{"formula": formulas[i], "profundidad": prof[j]} for j, i in enumerate(reps)]}


@comprobacion("t1_identificacion", "peor caso del diseño >= cota ⌈log2 K⌉ y la ley a * sqrt(a) se identifica con ese número de consultas")
def _c_ident(r: dict) -> bool:
    d = r["datos"]
    return (d["peor_caso"] >= d["cota_consultas"] and d["n_clases_distinguibles"] < d["n_formulas"]
            and d["ley"] is not None and d["ley"]["formula"] == "a * sqrt(a)"
            and d["ley"]["profundidad"] == len(d["ley"]["camino"]) <= d["peor_caso"])
