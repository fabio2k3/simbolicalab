from __future__ import annotations

import dataclasses
import math
from typing import Any

from ...rs import contar_por_size, costo_fuerza_bruta
from ...rs.expresion import evaluar, tamano
from ...solvers.greedy import combinacion_lineal
from ...tecnicas.matroides import MatroideLineal, clases_paralelas
from ...tecnicas.ajuste_lineal import minimos_cuadrados, seleccion_hacia_adelante
from ...tecnicas.biblioteca import REDUCCIONES, biblioteca_de_terminos, reducir_biblioteca
from ...tecnicas.dp_tamano import costo_predicho, tabla_pd, verificar_cobertura
from ...tecnicas.seleccion_modelo import bic, eliminacion_hacia_atras, elegir_k, piso_de_error
from .. import expresiones
from ..nucleo_api import (Contexto, Param, ParametroInvalido, Params, comprobacion, endpoint, llamar, param_max_eventos, param_presupuesto, traza_a_datos)
from ...nucleo.contador import PresupuestoAgotado
from . import comunes as c

TEMA = "tema2"
CAP = "Programación dinámica y selección de modelo"


def _formula_con_series(e, d) -> dict[str, Any]:
    return {"formula": e, "tamano": tamano(e), "arbol": expresiones.arbol_de(e), "curva": c.curva_de(e, d),
            "residuos": c.residuos_de(e, d)}



@endpoint("t2_dp_tamano", TEMA, CAP, "Programación dinámica por tamaño",
          "Construye la mejor expresión por tamaño guardando un representante por firma (vector de valores en los datos): mismas "
          "funciones que la fuerza bruta con muchas menos operaciones. Con 'ancho' se poda y se puede perder el óptimo.",
          [*c.params_conjunto(), *c.params_gramatica(), c.param_metrica(),
           Param("max_tam", "int", 6, 1, 10, etiqueta="Tamaño máximo"),
           
           Param("cifras", "int", None, 1, 15, opcional=True, etiqueta="Cifras significativas de la firma",
                 ayuda="Opcional: firmas que coinciden en estas cifras se consideran la misma función."),

           Param("ancho", "int", None, 1, 100_000, opcional=True, etiqueta="Ancho de poda",
                 ayuda="Opcional: conserva solo los 'ancho' representantes de menor error por tamaño (rompe la garantía)."),

           Param("verificar_cobertura", "bool", True, etiqueta="Verificar cobertura",
                 ayuda="Comprueba que el PD cubre exactamente las firmas de la fuerza bruta (solo hasta tamaño 6)."),

           Param("vigilar", "bool", False, etiqueta="Vigilar invariantes"),

           param_presupuesto(2_000_000, 4_000_000), param_max_eventos(100)],
          cuenta_operaciones=True)
def t2_dp_tamano(p: Params, ctx: Contexto) -> dict:
    d = c.datos_de(p)
    g = c.gramatica_de(p, d)
    cont, tz = ctx.contador(p.presupuesto), ctx.traza(p.max_eventos)
    t = tabla_pd(d, g, p.max_tam, p.metrica, cont, tz, p.cifras, p.ancho, p.vigilar)
    if t.agotado:
        ctx.advertir("El presupuesto se agotó: la tabla está incompleta y 'mejor' es el mejor de los niveles alcanzados.")
    reps = [0] + [nv.representantes for nv in t.niveles]
    reps += [0] * (p.max_tam + 1 - len(reps))
    predicho = costo_predicho(reps, g.n_terminales, len(g.unarios), len(g.binarios), len(d), p.max_tam)
    fb = costo_fuerza_bruta(g, p.max_tam, len(d))

    salida: dict[str, Any] = {
        "conjunto": c.info_datos(d), "gramatica": c.info_gramatica(g), "metrica": p.metrica, "agotado": t.agotado,
        "niveles": [dataclasses.asdict(nv) for nv in t.niveles],
        "mejor": ({"error": t.mejor_error, **_formula_con_series(t.mejor, d)} if t.mejor is not None else None),
        "mejor_por_tamano": [{"tamano": s, "formula": e, "error": er} for s, (e, er) in sorted(t.mejor_por_tamano.items())],
        "frente_pareto": [{"tamano": s, "formula": e, "error": er, "curva": c.curva_de(e, d)} for s, e, er in t.frente_de_pareto()],
        "costo": {"real": cont.total, "predicho": predicho, "coincide": None if t.agotado else predicho == cont.total,
                  "fuerza_bruta": fb, "ahorro": fb / cont.total if cont.total else None},
        "traza": traza_a_datos(tz), "puntos": c.puntos_de(d), "cobertura": None, "sin_poda": None,
    }

    formulas_a_probar = sum(contar_por_size(g, p.max_tam)) * len(d)  # la verificación evalúa todas las fórmulas: no la mide el Contador
    if p.verificar_cobertura:
        if p.max_tam <= 6 and not t.agotado and formulas_a_probar <= 1_500_000:
            try:
                salida["cobertura"] = {"ok": True, **verificar_cobertura(d, g, p.max_tam, p.cifras)}
            except Exception as e:  # InvarianteViolado: el PD habría perdido funciones
                salida["cobertura"] = {"ok": False, "mensaje": str(e)}
        else:
            ctx.advertir("La verificación de cobertura se omite con max_tam > 6, con el presupuesto agotado o si enumerar todas las fórmulas en todos los puntos pasa de 1,5 M evaluaciones.")
    if p.ancho is not None:
        completo = tabla_pd(d, g, p.max_tam, p.metrica, ctx.contador(p.presupuesto), cifras=p.cifras)
        salida["sin_poda"] = {"error": completo.mejor_error, "formula": completo.mejor,
                              "poda_pierde_el_optimo": bool(t.mejor_error > completo.mejor_error * (1 + 1e-9) + 1e-12)}
    return salida


@comprobacion("t2_dp_tamano", "el PD encuentra a * sqrt(a), su costo coincide con costo_predicho, cubre las firmas de la fuerza bruta y cuesta menos que ella")
def _c_dp(r: dict) -> bool:
    d = r["datos"]
    return (d["mejor"]["formula"] == "a * sqrt(a)" and d["costo"]["coincide"] is True and d["cobertura"]["ok"]
            and d["costo"]["real"] < d["costo"]["fuerza_bruta"] and d["frente_pareto"][-1]["formula"] == "a * sqrt(a)")


@comprobacion("t2_dp_tamano", "en el contraejemplo de la poda, ancho=1 pierde el óptimo sqrt(x + 1) y lo informa; sin poda lo encuentra")
def _c_poda(r: dict) -> bool:
    base = {"conjunto": "contraejemplo_poda", "max_tam": 4, "verificar_cobertura": False}
    podado = llamar("t2_dp_tamano", {**base, "ancho": 1})["datos"]
    completo = llamar("t2_dp_tamano", base)["datos"]
    return (podado["sin_poda"]["poda_pierde_el_optimo"] is True and podado["mejor"]["error"] > 0.1
            and podado["sin_poda"]["formula"] == "sqrt((x + 1))" and completo["mejor"]["error"] == 0.0 and r["datos"]["sin_poda"] is None)


@endpoint("t2_biblioteca", TEMA, CAP, "Biblioteca de términos y reducciones",
          "Construye la biblioteca de términos con el PD y la reduce de tres maneras: ninguna, quitando columnas paralelas, o "
          "quedándose con una base lineal de costo mínimo (matroide).",
          [*c.params_conjunto(), *c.params_gramatica(),
           Param("max_tam", "int", 4, 1, 5, etiqueta="Tamaño máximo de los términos"),

           Param("cifras", "int", None, 1, 15, opcional=True, etiqueta="Cifras significativas de la firma"),

           param_presupuesto(2_000_000, 4_000_000)],
          cuenta_operaciones=True)
def t2_biblioteca(p: Params, ctx: Contexto) -> dict:
    d = c.datos_de(p)
    cont = ctx.contador(p.presupuesto)
    terminos, tabla = biblioteca_de_terminos(d, c.gramatica_de(p, d), p.max_tam, p.cifras, cont)
    
    if tabla.agotado:
        raise PresupuestoAgotado(p.presupuesto, cont.total)
    cols = [t.columna for t in terminos]
    reducciones = {m: reducir_biblioteca(terminos, m, contador=cont) for m in REDUCCIONES}
    clases = [g for g in clases_paralelas(cols) if len(g) > 1]
    rango = MatroideLineal(cols, contador=cont).rango(range(len(cols)))
    return {
        "conjunto": c.info_datos(d), "n_terminos": len(terminos), "rango": rango,
        "terminos": [{"indice": i, "formula": t.expr, "costo": t.costo, "en_paralelas": i in set(reducciones["paralelas"]),
                      "en_base": i in set(reducciones["base"])} for i, t in enumerate(terminos)],
        "reducciones": [{"modo": m, "cantidad": len(idx), "indices": idx} for m, idx in reducciones.items()],
        "clases_paralelas": clases, "niveles": [dataclasses.asdict(nv) for nv in tabla.niveles],
    }


@comprobacion("t2_biblioteca", "ninguna = todos; base = rango; base ≤ paralelas ≤ ninguna")
def _c_biblioteca(r: dict) -> bool:
    d = r["datos"]
    n = {x["modo"]: x["cantidad"] for x in d["reducciones"]}
    return n["ninguna"] == d["n_terminos"] and n["base"] == d["rango"] and n["base"] <= n["paralelas"] <= n["ninguna"] and n["base"] < n["ninguna"]



@endpoint("t2_seleccion_modelo", TEMA, CAP, "Selección de modelo: BIC hacia adelante y eliminación hacia atrás",
          "Añade términos uno a uno (goloso), elige cuántos con el criterio BIC (opcionalmente penalizando el tamaño de la biblioteca) "
          "y poda hacia atrás los términos que no compensan.",
          [*c.params_conjunto(), *c.params_gramatica(),
           Param("max_tam", "int", 4, 1, 4, etiqueta="Tamaño máximo de los términos"),

           Param("reduccion", "enum", "paralelas", opciones=tuple(REDUCCIONES), etiqueta="Reducción de la biblioteca"),

           Param("k_max", "int", 5, 1, 8, etiqueta="Términos máximos a probar"),

           Param("penalizar_biblioteca", "bool", False, etiqueta="BIC extendido",
                 ayuda="Suma 2·γ·log C(m, k): penaliza haber buscado entre m términos."),

           Param("gamma", "float", 1.0, 0.0, 5.0, etiqueta="γ del BIC extendido"),
           param_presupuesto(2_000_000, 4_000_000)],
          cuenta_operaciones=True, heuristico=True)
def t2_seleccion_modelo(p: Params, ctx: Contexto) -> dict:
    d = c.datos_de(p)
    cont = ctx.contador(p.presupuesto)
    terminos, tabla = biblioteca_de_terminos(d, c.gramatica_de(p, d), p.max_tam, contador=cont)
    
    if tabla.agotado:
        raise PresupuestoAgotado(p.presupuesto, cont.total)
    idx = reducir_biblioteca(terminos, p.reduccion, contador=cont)
    cols = [terminos[i].columna for i in idx]
    sel = seleccion_hacia_adelante(cols, d.ys, p.k_max, [float(terminos[i].costo) for i in idx], contador=cont)
    
    if not sel.indices:
        raise ParametroInvalido("Ninguna columna de la biblioteca reduce el error; prueba otro conjunto.", "conjunto")
    
    m = len(idx) if p.penalizar_biblioteca else 0
    piso = piso_de_error(d.ys)
    k_elegido, bics = elegir_k(sel.errores, len(d), piso, m, p.gamma)
    atras, ecm_atras = eliminacion_hacia_atras(cols, d.ys, list(sel.indices[:k_elegido]), piso, contador=cont, m=m, gamma=p.gamma)
    elegidos = [idx[i] for i in atras]
    coefs, ecm = minimos_cuadrados([terminos[i].columna for i in elegidos], d.ys, 1e-9, cont)
    formula = combinacion_lineal(coefs, [terminos[i].expr for i in elegidos])
    return {
        "conjunto": c.info_datos(d), "terminos_en_biblioteca": len(terminos), "terminos_tras_reducir": len(idx), "piso_de_error": piso,
        "pasos": [{"k": k, "termino": terminos[idx[j]].expr, "error": e, "bic": bics[k - 1], "elegido": k == k_elegido}
                  for k, (j, e) in enumerate(zip(sel.indices, sel.errores), 1)],
        "k_elegido": k_elegido,
        "hacia_atras": {"terminos": [terminos[idx[i]].expr for i in atras], "error": ecm_atras, "quito_terminos": len(atras) < k_elegido},
        "modelo": {"error": ecm, "coeficientes": coefs, "bic": bic(ecm, len(d), len(elegidos), piso, m, p.gamma), **_formula_con_series(formula, d)},
        "puntos": c.puntos_de(d),
    }


@comprobacion("t2_seleccion_modelo", "con Kepler real el BIC elige 1 término (a * sqrt(a)) y el modelo final lo reproduce")
def _c_modelo(r: dict) -> bool:
    d = r["datos"]
    return (d["k_elegido"] == 1 and d["pasos"][0]["termino"] == "a * sqrt(a)" and d["modelo"]["error"] < 0.01
            and d["pasos"][0]["elegido"] and len(d["hacia_atras"]["terminos"]) == 1)


@endpoint("t2_ajuste_lineal", TEMA, CAP, "Ajuste lineal por mínimos cuadrados (QR)",
          "Ajusta y = Σ cᵢ·fᵢ(x) para términos fᵢ dados por el usuario (fórmulas con la gramática segura) y devuelve coeficientes, "
          "error, curva y residuos. Sin términos usa 1, x y x·sqrt(x).",
          [*c.params_conjunto(),
           Param("terminos", "lista", None, elemento="str", min_items=1, max_items=8, opcional=True, etiqueta="Términos",
                 ayuda="Fórmulas en la variable del conjunto, por ejemplo: 1, a, a * sqrt(a). Vacío = términos por defecto."),
           param_presupuesto(1_000_000)],
          cuenta_operaciones=True)
def t2_ajuste_lineal(p: Params, ctx: Contexto) -> dict:
    d = c.datos_de(p)
    x = d.nombre_x
    textos = list(p.terminos) if p.terminos else ["1", x, f"{x} * sqrt({x})"]
    exprs = []
    
    for i, texto in enumerate(textos, 1):
        try:
            e = expresiones.parsear(texto, (x,), max_largo=100)
        except expresiones.ErrorSintaxis as err:
            raise ParametroInvalido(f"El parámetro 'terminos' tiene el término {i} inválido: {err}.", "terminos") from None
        exprs.append(e)
    
    cols = [[evaluar(e, {x: v}) for v in d.xs] for e in exprs]
    if any(not math.isfinite(v) for col in cols for v in col):
        raise ParametroInvalido("Algún término no está definido (o no es finito) en los puntos del conjunto.", "terminos")
    coefs, ecm = minimos_cuadrados(cols, d.ys, 1e-9, ctx.contador(p.presupuesto))
    formula = combinacion_lineal(coefs, exprs)
    media = sum(d.ys) / len(d)
    varianza = sum((y - media) ** 2 for y in d.ys) / len(d)
    return {"conjunto": c.info_datos(d), "terminos": [{"formula": e, "coeficiente": k} for e, k in zip(exprs, coefs)],
            "error": ecm, "varianza_y": varianza, "r2": 1 - ecm / varianza if varianza > 0 else None,
            **_formula_con_series(formula, d), "puntos": c.puntos_de(d)}


@comprobacion("t2_ajuste_lineal", "con 1, a, a·sqrt(a) el coeficiente de a·sqrt(a) es ≈ 1 y R² ≈ 1; términos dependientes dan 422")
def _c_ajuste(r: dict) -> bool:
    from ..nucleo_api import despachar
    d = r["datos"]
    coef = {t["formula"]: t["coeficiente"] for t in d["terminos"]}
    codigo, e = despachar("t2_ajuste_lineal", {"terminos": ["a", "2 * a"]})
    return abs(coef["a * sqrt(a)"] - 1) < 0.01 and d["r2"] > 0.9999 and codigo == 422
