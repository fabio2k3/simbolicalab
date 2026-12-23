"""Tema 2 · Flujo máximo, corte mínimo y elección de subexpresiones compartidas."""
from __future__ import annotations

from ...rs.expresion import a_cadena
from ...tecnicas.flujo import (MAX_FORMULAS_FUERZA_BRUTA, MAX_NODOS_FUERZA_BRUTA, corte_minimo_por_fuerza_bruta,
                              elegir_subexpresiones, es_flujo_valido, flujo_maximo, seleccion_por_fuerza_bruta)
from .. import expresiones
from ..nucleo_api import (Contexto, Param, ParametroInvalido, Params, comprobacion, endpoint, llamar, param_max_eventos,
                          param_presupuesto, traza_a_datos)
from . import comunes as c

TEMA = "tema2"
CAP = "Flujo máximo y corte mínimo"


def _formulas_de(p: Params) -> list:
    salida = []
    for i, texto in enumerate(p.formulas, 1):
        try:
            salida.append(expresiones.parsear(texto, (p.variable,), max_largo=200))
        except expresiones.ErrorSintaxis as e:
            raise ParametroInvalido(f"El parámetro 'formulas' tiene un elemento inválido (posición {i}): {e}.",
                                    "formulas") from None
    return salida


def _validar(p: Params) -> None:
    if p.modo == "subexpresiones":
        if len(p.beneficios) != len(p.formulas):
            raise ParametroInvalido("El parámetro 'beneficios' debe tener la misma longitud que 'formulas'.", "beneficios")
        _formulas_de(p)
        return

    m = len(p.origenes)
    for nombre in ("destinos", "capacidades"):
        if len(p[nombre]) != m:
            raise ParametroInvalido(f"El parámetro '{nombre}' debe tener la misma longitud que 'origenes' ({m}).", nombre)
    for nombre in ("origenes", "destinos"):
        if any(v >= p.n_nodos for v in p[nombre]):
            raise ParametroInvalido(f"El parámetro '{nombre}' tiene nodos fuera de la red: deben ser menores que "
                                    f"n_nodos = {p.n_nodos}.", nombre)
    if any(u == v for u, v in zip(p.origenes, p.destinos)):
        raise ParametroInvalido("El parámetro 'destinos' define un bucle: una arista no puede volver a su origen.", "destinos")
    for nombre in ("origen", "sumidero"):
        if p[nombre] >= p.n_nodos:
            raise ParametroInvalido(f"El parámetro '{nombre}' debe ser menor que n_nodos = {p.n_nodos}.", nombre)
    if p.origen == p.sumidero:
        raise ParametroInvalido("El parámetro 'sumidero' debe ser distinto de 'origen'.", "sumidero")


@endpoint("t2_flujo", TEMA, CAP, "Flujo máximo, corte mínimo y subexpresiones compartidas",
          "Edmonds-Karp paso a paso. En modo 'subexpresiones' elige qué fórmulas calcular cuando cada subexpresión distinta se "
          "paga una sola vez: la ganancia óptima es la suma de beneficios menos el corte mínimo. En modo 'red' resuelve la red dada.",
          [Param("modo", "enum", "subexpresiones", opciones=("subexpresiones", "red"), etiqueta="Modo"),
           Param("formulas", "lista", ["x * sqrt(x)", "sqrt(x) + 1", "x * sqrt(x) + sqrt(x)", "x / (x + 1)"], elemento="str",
                 min_items=1, max_items=20, etiqueta="Fórmulas candidatas", ayuda="Solo en modo 'subexpresiones'."),
           Param("beneficios", "lista", [3, 1, 4, 1], 0, 100_000, elemento="int", min_items=1, max_items=20,
                 etiqueta="Beneficio de cada fórmula", ayuda="Solo en modo 'subexpresiones'; mismo orden que 'formulas'."),
           Param("costo_operador", "int", 2, 0, 10_000, etiqueta="Costo de cada subexpresión",
                 ayuda="Se paga una vez por subexpresión distinta (nodo operador); las hojas son gratis."),
           c.param_variable(),
           Param("n_nodos", "int", 6, 2, 60, etiqueta="Nodos (red)", ayuda="Solo en modo 'red'; numerados desde 0."),
           Param("origenes", "lista", [0, 0, 1, 2, 2, 3, 3, 4, 4], 0, 59, elemento="int", min_items=1, max_items=300,
                 etiqueta="Origen de cada arista (red)"),
           Param("destinos", "lista", [1, 2, 3, 1, 4, 2, 5, 3, 5], 0, 59, elemento="int", min_items=1, max_items=300,
                 etiqueta="Destino de cada arista (red)"),
           Param("capacidades", "lista", [16, 13, 12, 4, 14, 9, 20, 7, 4], 0, 1_000_000, elemento="int", min_items=1,
                 max_items=300, etiqueta="Capacidad de cada arista (red)"),
           Param("origen", "int", 0, 0, 59, etiqueta="Nodo fuente (red)"),
           Param("sumidero", "int", 5, 0, 59, etiqueta="Nodo sumidero (red)"),
           param_presupuesto(1_000_000), param_max_eventos()],
          cuenta_operaciones=True, validar=_validar)
def t2_flujo(p: Params, ctx: Contexto) -> dict:
    cont = ctx.contador(p.presupuesto)
    tz = ctx.traza(p.max_eventos)
    seleccion = None
    contraste = None

    if p.modo == "subexpresiones":
        formulas = _formulas_de(p)
        beneficios = list(p.beneficios)
        s = elegir_subexpresiones(formulas, beneficios, p.costo_operador, cont, tz)
        r, aristas, origen, sumidero = s.flujo, list(s.aristas), 0, 1
        g = s.grafo
        textos = [a_cadena(f) for f in formulas]
        nodos = ([{"id": 0, "tipo": "fuente", "etiqueta": "fuente"}, {"id": 1, "tipo": "sumidero", "etiqueta": "sumidero"}]
                 + [{"id": 2 + i, "tipo": "formula", "etiqueta": t} for i, t in enumerate(textos)]
                 + [{"id": 2 + len(formulas) + j, "tipo": "subexpresion", "etiqueta": a_cadena(e)}
                    for j, e in enumerate(g.subexpresiones)])
        subexpresiones = []
        for j, e in enumerate(g.subexpresiones):
            usos = [i for i, usadas in enumerate(g.por_formula) if j in usadas]
            elegidos = [i for i in usos if i in s.elegidas]
            subexpresiones.append({"indice": j, "nodo": 2 + len(formulas) + j, "formula": e, "costo": p.costo_operador,
                                   "usos": usos, "usos_elegidos": elegidos, "compartida": len(elegidos) > 1,
                                   "elegida": j in s.subexpresiones})
        seleccion = {
            "formulas": [{"indice": i, "nodo": 2 + i, "formula": textos[i], "beneficio": beneficios[i], "elegida": i in s.elegidas,
                          "subexpresiones": list(g.por_formula[i])} for i in range(len(formulas))],
            "subexpresiones": subexpresiones, "beneficio_total": s.beneficio, "costo_total": s.costo, "ganancia": s.ganancia,
            "costo_sin_compartir": s.costo_sin_compartir, "ahorro_por_compartir": s.costo_sin_compartir - s.costo,
        }
        if len(formulas) <= MAX_FORMULAS_FUERZA_BRUTA:
            ganancia, _ = seleccion_por_fuerza_bruta(formulas, beneficios, p.costo_operador)
            contraste = {"metodo": "subconjuntos_de_formulas", "valor": ganancia, "coincide": ganancia == s.ganancia}
        else:
            ctx.advertir(f"Con más de {MAX_FORMULAS_FUERZA_BRUTA} fórmulas no se contrasta con la fuerza bruta.")
    else:
        aristas = list(zip(p.origenes, p.destinos, p.capacidades))
        origen, sumidero = p.origen, p.sumidero
        r = flujo_maximo(p.n_nodos, aristas, origen, sumidero, cont, tz)
        nodos = [{"id": v, "tipo": "fuente" if v == origen else "sumidero" if v == sumidero else "intermedio",
                  "etiqueta": str(v)} for v in range(p.n_nodos)]
        if p.n_nodos <= MAX_NODOS_FUERZA_BRUTA:
            minimo = corte_minimo_por_fuerza_bruta(p.n_nodos, aristas, origen, sumidero)
            contraste = {"metodo": "todos_los_cortes", "valor": minimo, "coincide": minimo == r.valor}
        else:
            ctx.advertir(f"Con más de {MAX_NODOS_FUERZA_BRUTA} nodos no se enumeran todos los cortes.")

    en_corte = set(r.corte)
    lado = set(r.lado_fuente)
    return {
        "modo": p.modo, "garantia": "exacto", "flujo_maximo": r.valor, "caminos": r.caminos,
        "corte": {"lado_fuente": list(r.lado_fuente), "lado_sumidero": [x["id"] for x in nodos if x["id"] not in lado],
                  "aristas": list(r.corte), "capacidad": r.capacidad_corte},
        "flujo_valido": es_flujo_valido(len(nodos), aristas, origen, sumidero, r.flujos),
        "fuerza_bruta": contraste, "seleccion": seleccion, "nodos": nodos,
        "aristas": [{"indice": i, "de": u, "a": v, "capacidad": cap, "flujo": r.flujos[i], "en_el_corte": i in en_corte}
                    for i, (u, v, cap) in enumerate(aristas)],
        "traza": traza_a_datos(tz),
    }


@comprobacion("t2_flujo", "flujo máximo = capacidad del corte; el flujo es válido y coincide con la fuerza bruta")
def _c_flujo(r: dict) -> bool:
    d = r["datos"]
    return (d["flujo_maximo"] == d["corte"]["capacidad"] and d["flujo_valido"] and d["fuerza_bruta"]["coincide"]
            and d["traza"]["eventos"][-1]["tipo"] == "corte")


@comprobacion("t2_flujo", "dos fórmulas que no compensan por separado sí compensan juntas al compartir subexpresiones")
def _c_flujo_compartidas(r: dict) -> bool:
    s = r["datos"]["seleccion"]
    solas = [llamar("t2_flujo", {"formulas": [f], "beneficios": [b]})["datos"]["seleccion"]["ganancia"]
             for f, b in (("x * sqrt(x)", 3), ("x * sqrt(x) + sqrt(x)", 4))]
    return (solas == [0, 0] and s["ganancia"] == 1 and s["ahorro_por_compartir"] > 0
            and [f["elegida"] for f in s["formulas"]] == [True, False, True, False])
