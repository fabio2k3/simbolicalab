from __future__ import annotations

import math
from typing import Any

from ...costo.crecimiento import pendientes
from ...intratabilidad import (a_expresion, busqueda_binaria_minimo, costo_verificacion, cota_de_llamadas, crecimiento_del_espacio, decidir, decodificar, descomponer_costo, existe_expresion, 
                               hojas_maximas, perfil_parametro, reducir, tamano_minimo, tasa_asintotica, ussp_dp, ussp_fuerza_bruta, verificar_certificado)

from ...rs.expresion import tamano
from .. import expresiones
from ..nucleo_api import (Contexto, Param, ParametroInvalido, Params, comprobacion, endpoint, llamar, param_presupuesto)
from . import comunes as c

TEMA = "tema3"
CAP = "P, NP y reducciones"
MAX_HOJAS_DIBUJO = 30


@endpoint("t3_reduccion", TEMA, CAP, "Reducción: suma de subconjuntos no acotada → regresión simbólica",
          "Convierte una instancia de USSP (pesos y objetivo) en una instancia de regresión simbólica lineal (una observación x_j = w_j, y = t), "
          "la resuelve con el decisor de RS y comprueba que ambas respuestas coinciden y que el certificado de RS decodifica a una solución de USSP. "
          "El árbol del certificado mide 2·Σm−1 nodos: exponencial en los bits de t.",
          [Param("pesos", "lista", [3, 5], 1, 1000, elemento="int", min_items=1, max_items=5, etiqueta="Pesos w"),
           Param("objetivo", "int", 11, 1, 500, etiqueta="Objetivo t"),
           Param("con_constante", "bool", False, etiqueta="Con constante libre",
                 ayuda="Añade una segunda observación con todo en 0 que fuerza c = 0 (Corolario 1 de Virgolin y Pissis)."),
           param_presupuesto(1_000_000)],
          cuenta_operaciones=True)
def t3_reduccion(p: Params, ctx: Contexto) -> dict:
    w, t = list(p.pesos), p.objetivo
    cbf, cdp, crs = ctx.contador(p.presupuesto), ctx.contador(p.presupuesto), ctx.contador(p.presupuesto)
    m_bf = ussp_fuerza_bruta(w, t, cbf)
    m_dp = ussp_dp(w, t, cdp)
    inst = reducir(w, t, p.con_constante)
    hmax = hojas_maximas(w, t)
    rs = decidir(inst, hmax, crs)
    decodificado, valido, formula, arbol = None, None, None, None
    if rs.respuesta:
        decodificado = decodificar(rs.funcion, w, t)
        valido = sum(a * b for a, b in zip(w, decodificado)) == t
        if rs.funcion.hojas <= MAX_HOJAS_DIBUJO:
            formula = a_expresion(rs.funcion, ("x1", "x2", "x3", "x4", "x5")[:len(w)])
            arbol = expresiones.arbol_de(formula)
        else:
            ctx.advertir(f"El certificado tiene {rs.funcion.hojas} hojas: no se dibuja su árbol (mide {rs.funcion.tamano_arbol()} nodos).")
    f = rs.funcion
    return {
        "ussp": {"respuesta": m_bf is not None, "multiplicidades_fuerza_bruta": m_bf, "multiplicidades_dp": m_dp,
                 "nodos_fuerza_bruta": cbf.total, "celdas_dp": cdp.total, "coinciden": (m_bf is None) == (m_dp is None)},
        "reduccion": {"filas": inst.filas, "ys": inst.ys, "observaciones": inst.n, "variables": inst.d, "con_constante": inst.con_constante,
                      "hojas_maximas": hmax},
        "rs": {"respuesta": rs.respuesta, "candidatos": rs.candidatos, "operaciones": crs.total,
               "funcion": None if f is None else {"m": f.m, "c": f.c, "hojas": f.hojas, "tamano_arbol": f.tamano_arbol(),
                                                  "bits_certificado": f.bits_certificado()},
               "formula": formula, "arbol": arbol},
        "equivalentes": (m_bf is not None) == rs.respuesta, "certificado_decodificado": decodificado, "certificado_valido": valido,
        "bits_del_objetivo": t.bit_length(),
        "crecimiento_del_arbol": [{"bits": b, "objetivo": 2 ** b, "hojas_maximas": hojas_maximas(w, 2 ** b),
                                   "tamano_arbol_maximo": 2 * hojas_maximas(w, 2 ** b) - 1} for b in range(1, 21, 2)],
    }


@comprobacion("t3_reduccion", "USSP y RS dan la misma respuesta, el certificado decodifica a una solución válida y el árbol mide 2·Σm−1")
def _c_reduccion(r: dict) -> bool:
    d = r["datos"]
    f = d["rs"]["funcion"]
    no = llamar("t3_reduccion", {"pesos": [4, 6], "objetivo": 7})["datos"]
    con = llamar("t3_reduccion", {"con_constante": True})["datos"]
    return (d["ussp"]["respuesta"] and d["rs"]["respuesta"] and d["equivalentes"] and d["certificado_valido"]
            and f["tamano_arbol"] == 2 * f["hojas"] - 1 == 5 and d["reduccion"]["filas"] == [[3, 5]] and d["reduccion"]["ys"] == [11]
            and not no["ussp"]["respuesta"] and not no["rs"]["respuesta"] and no["equivalentes"]
            and con["equivalentes"] and con["certificado_valido"] and con["reduccion"]["observaciones"] == 2)


@comprobacion("t3_reduccion", "el tamaño del árbol del certificado crece exponencialmente con los bits del objetivo")
def _c_reduccion_exp(r: dict) -> bool:
    cr = r["datos"]["crecimiento_del_arbol"]
    return all(b["tamano_arbol_maximo"] > 3.5 * a["tamano_arbol_maximo"] for a, b in zip(cr, cr[1:])) and cr[0]["objetivo"] == 2



@endpoint("t3_decision", TEMA, CAP, "Decisión, certificado y verificación",
          "¿Existe una fórmula de a lo sumo s nodos con error ≤ ε? Buscarla cuesta enumerar (el problema está en NP); verificar un certificado "
          "cuesta solo tam·(1+n). También halla el tamaño mínimo con búsqueda binaria (≤ ⌈log₂ s_max⌉ llamadas) y lineal.",
          [*c.params_conjunto(), *c.params_gramatica(), c.param_metrica(),
           Param("s", "int", 4, 1, 7, etiqueta="Tamaño máximo s"),
           Param("epsilon", "float", 0.01, 0.0, 1e9, etiqueta="Error tolerado ε"),
           Param("s_max", "int", 6, 1, 7, etiqueta="Tamaño máximo para el tamaño mínimo"),
           Param("certificado", "expr", None, opcional=True, etiqueta="Certificado a verificar",
                 ayuda="Opcional: una fórmula a comprobar. Vacío = se verifica el certificado que halló la búsqueda."),
           param_presupuesto(2_000_000, 10_000_000)],
          cuenta_operaciones=True)
def t3_decision(p: Params, ctx: Contexto) -> dict:
    d = c.datos_de(p)
    g = c.gramatica_de(p, d)
    dec = existe_expresion(d, g, p.s, p.epsilon, p.metrica, ctx.contador(p.presupuesto))
    cert = p.certificado if p.certificado is not None else dec.certificado
    ver = None
    
    if cert is not None:
        v = verificar_certificado(cert, d, g, p.s, p.epsilon, p.metrica, ctx.contador(p.presupuesto))
        ver = {"formula": cert, "tamano": v.tamano, "acepta": v.acepta, "motivo": v.motivo, "error": v.error, "operaciones": v.operaciones,
               "costo_predicho": costo_verificacion(v.tamano, len(d)), "arbol": expresiones.arbol_de(cert)}
    minimos = {}
    
    for metodo in ("binaria", "lineal"):
        tm = tamano_minimo(d, g, p.epsilon, p.s_max, p.metrica, metodo, ctx.contador(p.presupuesto))
        minimos[metodo] = {"tamano": tm.tamano, "certificado": tm.certificado, "llamadas": tm.llamadas, "operaciones": tm.operaciones,
                           "consultas": [{"s": s, "existe": e} for s, e in tm.consultas]}
    
    return {"conjunto": c.info_datos(d), "metrica": p.metrica,
            "existe": {"respuesta": dec.respuesta, "s": dec.s, "epsilon": dec.epsilon, "evaluadas": dec.evaluadas, "operaciones": dec.operaciones,
                       "certificado": dec.certificado},
            "verificacion": ver, "tamano_minimo": minimos, "cota_de_llamadas": cota_de_llamadas(p.s_max),
            "buscar_vs_verificar": (dec.operaciones / ver["operaciones"] if ver and ver["operaciones"] else None)}


@comprobacion("t3_decision", "en Kepler real existe una fórmula de ≤ 4 nodos con ε = 0,01 y su verificación es mucho más barata que la búsqueda; el tamaño mínimo es 4")
def _c_decision(r: dict) -> bool:
    d = r["datos"]
    b, l = d["tamano_minimo"]["binaria"], d["tamano_minimo"]["lineal"]
    return (d["existe"]["respuesta"] and d["existe"]["certificado"] == "a * sqrt(a)" and d["verificacion"]["acepta"]
            and d["verificacion"]["operaciones"] == d["verificacion"]["costo_predicho"] and d["buscar_vs_verificar"] > 10
            and b["tamano"] == l["tamano"] == 4 and b["llamadas"] <= d["cota_de_llamadas"] < l["llamadas"] + 1 and b["llamadas"] <= l["llamadas"])


@comprobacion("t3_decision", "el verificador rechaza certificados defectuosos: fórmula ajena, demasiado grande o con error alto")
def _c_verificador(r: dict) -> bool:
    def motivo(**kw):
        return llamar("t3_decision", kw)["datos"]["verificacion"]["motivo"]
    return (motivo(certificado="a + 1") == "error_alto" and motivo(certificado="b + 1") == "mal_formada"
            and motivo(certificado="sqrt(a) * (a + 1) + a", s=4) == "demasiado_grande" and motivo(certificado="a * sqrt(a)") == "ok")



@endpoint("t3_parametro", TEMA, CAP, "Parámetro fijo: polinomial en N, exponencial en s",
          "Con el tamaño s fijo, la fuerza bruta es lineal en el número de puntos N pero crece como ρ^s: cuenta fórmulas por tamaño, la razón "
          "entre niveles (→ ρ = u + 2√(b·t)), la descomposición del costo y el costo medido frente al predicho.",
          [c.param_variable(), *c.params_gramatica(),
           Param("s_max", "int", 12, 2, 30, etiqueta="Tamaño máximo para el crecimiento"),
           Param("s_lista", "lista", [2, 3, 4, 5], 1, 30, elemento="int", min_items=1, max_items=6, etiqueta="Tamaños s del perfil"),
           Param("n_lista", "lista", [10, 100], 1, 200, elemento="int", min_items=1, max_items=4, etiqueta="Números de puntos N del perfil"),
           Param("medir_hasta", "int", 5, 0, 5, etiqueta="Medir hasta s", ayuda="Hasta qué tamaño se ejecuta realmente la fuerza bruta para medir el costo.")])
def t3_parametro(p: Params, ctx: Contexto) -> dict:
    g = c.gramatica_con_variable(p)
    filas = crecimiento_del_espacio(g, p.s_max)
    rho = tasa_asintotica(g)
    desc = descomponer_costo(g, p.s_max, max(p.n_lista))
    perfil = perfil_parametro(g, list(p.s_lista), list(p.n_lista), p.medir_hasta)
    
    return {
        "gramatica": c.info_gramatica(g), "rho": rho,
        "crecimiento": [{"s": f.s, "cuantas": f.cuantas, "razon": f.razon, "acumulado": f.acumulado} for f in filas],
        "descomposicion": {"s_max": desc.s_max, "n_puntos": desc.n_puntos, "fija": desc.fija, "por_punto": desc.por_punto, "total": desc.total,
                           "con_puntos": [{"n_puntos": n, "costo": desc.con_puntos(n)} for n in p.n_lista]},
        "perfil": [{"s": q.s, "n_puntos": q.n_puntos, "espacio": q.espacio, "predicho": q.predicho, "medido": q.medido,
                    "coincide": None if q.medido is None else q.medido == q.predicho} for q in perfil],
    }


@comprobacion("t3_parametro", "el costo medido coincide con el predicho, la razón entre niveles tiende a ρ y el costo es lineal en N")
def _c_parametro(r: dict) -> bool:
    d = r["datos"]
    medidos = [f for f in d["perfil"] if f["medido"] is not None]
    razon_final = d["crecimiento"][-1]["razon"]
    dp = d["descomposicion"]["con_puntos"]
    desc = d["descomposicion"]
    return (len(medidos) >= 4 and all(f["coincide"] for f in medidos) and abs(razon_final - d["rho"]) / d["rho"] < 0.25
            and dp[1]["costo"] - dp[0]["costo"] == desc["por_punto"] * (dp[1]["n_puntos"] - dp[0]["n_puntos"]))
