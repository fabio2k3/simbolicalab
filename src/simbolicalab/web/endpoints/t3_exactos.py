from __future__ import annotations

import math
import random

from typing import Any

from . import comunes as c

from ...intratabilidad import (perfil_pseudopolinomial, suma_subconjuntos_dp, suma_subconjuntos_fuerza_bruta, suma_subconjuntos_mitm, tamano_entrada_en_bits)
from ...nucleo.contador import PresupuestoAgotado
from ...nucleo.garantia import Garantia
from ...solvers.greedy import combinacion_lineal

from ...tecnicas.bb_seleccion import bb_seleccion, fuerza_bruta_seleccion
from ...tecnicas.biblioteca import REDUCCIONES, biblioteca_de_terminos, reducir_biblioteca
from ...tecnicas.ajuste_lineal import MAX_COMBINACIONES, minimos_cuadrados, seleccion_hacia_adelante
from ..nucleo_api import (Contexto, Param, ParametroInvalido, Params, comprobacion, endpoint, llamar, param_presupuesto, param_semilla)


TEMA = "tema3"
CAP = "Algoritmos exactos"

@endpoint("t3_bb", TEMA, CAP, "Branch and bound para el mejor subconjunto de k términos",
          "Busca el subconjunto de k términos de la biblioteca con menor error podando con una cota de relajación, y lo compara con la "
          "fuerza bruta. Exacto si termina; si se agota el presupuesto devuelve lo hallado con una cota inferior (certificado).",
          [*c.con_defecto(c.params_conjunto(), conjunto="kepler_sintetico", n=30), *c.params_gramatica(),
           Param("max_tam", "int", 3, 1, 4, etiqueta="Tamaño máximo de los términos"), Param("k", "int", 3, 1, 5, etiqueta="Términos k"),
           Param("reduccion", "enum", "paralelas", opciones=tuple(REDUCCIONES), etiqueta="Reducción de la biblioteca"),
           Param("arranque", "enum", "goloso", opciones=("goloso", "ninguno"), etiqueta="Incumbente inicial",
                 ayuda="goloso: empieza con la selección hacia adelante como cota superior."),
           Param("comparar_fuerza_bruta", "bool", True, etiqueta="Comparar con la fuerza bruta"),
           param_presupuesto(2_000_000, 4_000_000)],
          cuenta_operaciones=True)
def t3_bb(p: Params, ctx: Contexto) -> dict:
    d = c.datos_de(p)
    cont = ctx.contador(p.presupuesto)
    terminos, tabla = biblioteca_de_terminos(d, c.gramatica_de(p, d), p.max_tam, contador=cont)
    if tabla.agotado:
        raise PresupuestoAgotado(p.presupuesto, cont.total)
    idx = reducir_biblioteca(terminos, p.reduccion, contador=cont)
    cols = [terminos[i].columna for i in idx]
    if p.k > len(cols):
        raise ParametroInvalido(f"El parámetro 'k' ({p.k}) supera los {len(cols)} términos de la biblioteca reducida.", "k")
    inc = None
    if p.arranque == "goloso":
        sel = seleccion_hacia_adelante(cols, d.ys, p.k, [float(terminos[i].costo) for i in idx], contador=cont)
        inc = sel.indices if len(sel.indices) == p.k else None
    r = bb_seleccion(cols, d.ys, p.k, incumbente=inc, contador=cont)
    combinaciones = math.comb(len(cols), p.k)
    garantia = Garantia.CERTIFICADO if r.agotado else Garantia.EXACTO
    
    if r.agotado:
        ctx.advertir("Se agotó el presupuesto: el subconjunto es el mejor hallado y la cota inferior certifica cuánto podría mejorar.")
    elegidos = [idx[i] for i in r.indices] if r.indices is not None else []
    salida: dict[str, Any] = {
        "conjunto": c.info_datos(d), "biblioteca": {"terminos": len(terminos), "tras_reducir": len(idx), "reduccion": p.reduccion},
        "combinaciones": combinaciones,
        "bb": {"indices": elegidos, "terminos": [terminos[i].expr for i in elegidos], "error": r.error, "cota_inferior": r.cota_inferior,
               "brecha": r.brecha if r.indices is not None else None, "nodos": r.nodos, "podados": r.podados, "hojas": r.hojas,
               "operaciones": r.operaciones, "agotado": r.agotado, "optimo_probado": r.optimo_probado, "error_inicial": r.error_inicial,
               "garantia": garantia, "descripcion_garantia": garantia.descripcion},
        "ahorro_de_hojas": combinaciones / r.hojas if r.hojas else None,
        "fuerza_bruta": None, "mismo_error": None, "ahorro_de_operaciones": None, "formula": None,
    }
    
    if p.comparar_fuerza_bruta:
        trabajo = combinaciones * len(d) * p.k ** 2  
        if combinaciones > MAX_COMBINACIONES or trabajo > c.MAX_TRABAJO_EXACTO:
            ctx.advertir(f"No se ejecutó la fuerza bruta: C({len(cols)}, {p.k}) = {combinaciones} combinaciones (~{trabajo:.1e} operaciones) "
                         f"superan el tope; el branch and bound sí puede resolverla.")
        else:
            cf = ctx.contador()
            S, e_fb = fuerza_bruta_seleccion(cols, d.ys, p.k, contador=cf)
            salida["fuerza_bruta"] = {"indices": [idx[i] for i in S], "error": e_fb, "operaciones": cf.total}
            if not r.agotado and r.indices is not None:
                salida["mismo_error"] = math.isclose(r.error, e_fb, rel_tol=1e-9, abs_tol=1e-12)
            salida["ahorro_de_operaciones"] = cf.total / r.operaciones if r.operaciones else None
    if elegidos:
        columnas_elegidas = [terminos[i].columna for i in elegidos]
        try:
            coefs, _ = minimos_cuadrados(columnas_elegidas, d.ys, 1e-9, cont)
        except PresupuestoAgotado:  
            coefs, _ = minimos_cuadrados(columnas_elegidas, d.ys, 1e-9)
        f = combinacion_lineal(coefs, [terminos[i].expr for i in elegidos])
        salida.update(formula=f, coeficientes=coefs, curva=c.curva_de(f, d), residuos=c.residuos_de(f, d), puntos=c.puntos_de(d))
    return salida


@comprobacion("t3_bb", "el branch and bound es exacto (mismo error que la fuerza bruta), poda y evalúa menos hojas que combinaciones")
def _c_bb(r: dict) -> bool:
    d = r["datos"]
    return (d["mismo_error"] is True and d["bb"]["garantia"] == "exacto" and d["bb"]["optimo_probado"] and d["bb"]["brecha"] == 0
            and d["bb"]["hojas"] < d["combinaciones"] and d["bb"]["podados"] > 0 and d["bb"]["cota_inferior"] <= d["bb"]["error"] + 1e-12)


@comprobacion("t3_bb", "el BB siempre evalúa menos hojas, pero con pocos puntos (Kepler real: n < m) gasta MÁS operaciones que la fuerza bruta")
def _c_bb_no_siempre_gana(r: dict) -> bool:
    d = r["datos"]
    real = llamar("t3_bb", {"conjunto": "kepler_real", "k": 3, "max_tam": 4})["datos"]
    return (d["ahorro_de_operaciones"] > 1 and d["ahorro_de_hojas"] > 3
            and real["mismo_error"] is True and real["ahorro_de_hojas"] > 1 and real["ahorro_de_operaciones"] < 1)


@comprobacion("t3_bb", "truncado a mitad de la búsqueda: garantía 'certificado', cota inferior ≤ error, error ≥ el óptimo y advertencia")
def _c_bb_trunca(r: dict) -> bool:
    base = {"max_tam": 4, "k": 3, "comparar_fuerza_bruta": False, "arranque": "ninguno"}
    completo = llamar("t3_bb", {**base, "presupuesto": 4_000_000})
    bb_ops = completo["datos"]["bb"]["operaciones"]
    biblioteca = completo["costo"]["operaciones"] - bb_ops  
    corto = llamar("t3_bb", {**base, "presupuesto": biblioteca + bb_ops // 3})
    if not corto["ok"]:
        return False
    bb, opt = corto["datos"]["bb"], completo["datos"]["bb"]
    return (bb["agotado"] and bb["garantia"] == "certificado" and not bb["optimo_probado"] and bb["nodos"] < opt["nodos"]
            and bb["cota_inferior"] <= bb["error"] + 1e-12 and bb["cota_inferior"] <= opt["error"] + 1e-12
            and bb["error"] >= opt["error"] - 1e-12 and bool(corto["advertencias"]))



METODOS_SS = ("fuerza_bruta", "mitm", "dp")
MAX_N_FUERZA_BRUTA = 18
MAX_OBJETIVO_DP = 200_000


@endpoint("t3_mitm", TEMA, CAP, "Suma de subconjuntos: fuerza bruta, meet-in-the-middle y DP",
          "Resuelve la suma de subconjuntos con tres algoritmos y cuenta sus operaciones: 2^n subconjuntos, 2·2^(n/2) sumas más una "
          "ordenación (meet-in-the-middle) y n·(t+1) celdas (pseudopolinomial). Las tres respuestas deben coincidir.",
          [Param("fuente", "enum", "lista", opciones=("lista", "aleatoria"), etiqueta="Fuente de la instancia"),
           Param("numeros", "lista", [34, 4, 12, 5, 2, 71, 43, 19, 88, 27], 0, 10**6, elemento="int", min_items=1, max_items=40, etiqueta="Números (lista)"),
           Param("objetivo", "int", 306, 0, 10**12, etiqueta="Objetivo t (lista)",
                 ayuda="Por defecto 306 = suma total + 1: instancia imposible, donde la fuerza bruta recorre los 2^n subconjuntos."),
           Param("n", "int", 24, 1, 40, etiqueta="Cuántos números (aleatoria)"), Param("bits", "int", 12, 1, 30, etiqueta="Bits de cada número (aleatoria)"),
           Param("instancia", "enum", "si", opciones=("si", "no"), etiqueta="Tipo de instancia (aleatoria)",
                 ayuda="si: el objetivo es la suma de un subconjunto elegido al azar. no: la suma total + 1 (imposible)."),
           param_semilla(), param_presupuesto(5_000_000, 60_000_000)],
          cuenta_operaciones=True)
def t3_mitm(p: Params, ctx: Contexto) -> dict:
    if p.fuente == "lista":
        nums, t = list(p.numeros), p.objetivo
    else:
        rng = random.Random(p.semilla)
        nums = [rng.randint(1, 2 ** p.bits) for _ in range(p.n)]
        t = sum(x for x in nums if rng.random() < 0.5) if p.instancia == "si" else sum(nums) + 1
    
    n = len(nums)
    filas, omitidos = [], []
    for metodo, f in (("fuerza_bruta", suma_subconjuntos_fuerza_bruta), ("mitm", suma_subconjuntos_mitm), ("dp", suma_subconjuntos_dp)):
        if metodo == "fuerza_bruta" and n > MAX_N_FUERZA_BRUTA:
            omitidos.append(f"fuerza bruta (n = {n} > {MAX_N_FUERZA_BRUTA}: 2^n subconjuntos)")
            continue
        if metodo == "dp" and t > MAX_OBJETIVO_DP:
            omitidos.append(f"dp (t = {t} > {MAX_OBJETIVO_DP}: la tabla tiene t + 1 celdas por número)")
            continue
        
        cont = ctx.contador(p.presupuesto)
        resp = f(nums, t, cont)
        filas.append({"metodo": metodo, "respuesta": resp, "operaciones": cont.total, "por_categoria": dict(cont.por_categoria)})
    if omitidos:
        ctx.advertir("Métodos omitidos por tamaño: " + "; ".join(omitidos) + ".")
    por = {f["metodo"]: f for f in filas}
    mitad = n // 2
    
    return {"n": n, "numeros": nums, "objetivo": t, "bits_de_la_entrada": tamano_entrada_en_bits(nums, t), "filas": filas,
            "predicho": {"subconjuntos_fuerza_bruta": 2 ** n, "sumas_mitm": 2 ** mitad + 2 ** (n - mitad), "celdas_dp": n * (t + 1)},
            "consistente": len({f["respuesta"] for f in filas}) <= 1,
            "mitm_sobre_fuerza_bruta": (por["fuerza_bruta"]["operaciones"] / por["mitm"]["operaciones"] if "fuerza_bruta" in por else None)}


@comprobacion("t3_mitm", "MITM coincide con la fuerza bruta y el DP en la instancia pequeña (sí y no); en el peor caso la fuerza bruta cuesta 2^n y MITM menos")
def _c_mitm(r: dict) -> bool:
    d = r["datos"]
    f = {x["metodo"]: x for x in d["filas"]}
    si = llamar("t3_mitm", {"objetivo": 100})["datos"]
    return (d["consistente"] and set(f) == {"fuerza_bruta", "mitm", "dp"} and f["mitm"]["respuesta"] is False
            and f["mitm"]["operaciones"] < f["fuerza_bruta"]["operaciones"] == d["predicho"]["subconjuntos_fuerza_bruta"]
            and si["consistente"] and all(x["respuesta"] for x in si["filas"]))


@comprobacion("t3_mitm", "en 24 instancias aleatorias (sí y no) las tres respuestas coinciden y 'no' da siempre falso")
def _c_mitm_cruce(r: dict) -> bool:
    for semilla in range(12):
        for inst in ("si", "no"):
            d = llamar("t3_mitm", {"fuente": "aleatoria", "n": 14, "bits": 8, "semilla": semilla, "instancia": inst})["datos"]
            resp = {f["respuesta"] for f in d["filas"]}
            if not d["consistente"] or (inst == "no" and resp != {False}) or (inst == "si" and resp != {True}):
                return False
    return True


@comprobacion("t3_mitm", "con n = 28 omite la fuerza bruta con una advertencia y MITM y DP siguen coincidiendo")
def _c_mitm_grande(r: dict) -> bool:
    x = llamar("t3_mitm", {"fuente": "aleatoria", "n": 28, "bits": 10})
    return x["ok"] and x["datos"]["consistente"] and len(x["datos"]["filas"]) == 2 and any("fuerza bruta" in a for a in x["advertencias"])



@endpoint("t3_pseudopolinomial", TEMA, CAP, "Pseudopolinomial: polinomial en el valor, exponencial en los bits",
          "El DP de la suma de subconjuntos cuesta n·(t+1) celdas: cada bit más en t duplica el costo, aunque el tamaño de la entrada crece solo linealmente.",
          [Param("n", "int", 8, 1, 20, etiqueta="Cantidad de números"),
           Param("bits", "lista", [4, 8, 12, 16], 1, 18, elemento="int", min_items=2, max_items=8, etiqueta="Bits del objetivo"),
           param_semilla()])
def t3_pseudopolinomial(p: Params, ctx: Contexto) -> dict:
    puntos = perfil_pseudopolinomial(p.n, list(p.bits), p.semilla)
    filas = []
    for i, q in enumerate(puntos):
        previo = puntos[i - 1] if i else None
        filas.append({"bits": q.bits, "objetivo": q.objetivo, "bits_de_la_entrada": q.entrada_bits, "operaciones": q.operaciones,
                      "celdas_predichas": q.celdas_predichas,
                      "log2_operaciones_por_bit": (math.log2(q.operaciones / previo.operaciones) / (q.bits - previo.bits)
                                                   if previo and q.bits != previo.bits else None)})
    return {"n": p.n, "filas": filas}



@comprobacion("t3_pseudopolinomial", "operaciones == n·2^bits (celdas predichas) y cada bit extra duplica el costo (≈ 1 por bit)")
def _c_pseudo(r: dict) -> bool:
    f = r["datos"]["filas"]
    return all(x["operaciones"] == x["celdas_predichas"] for x in f) and all(abs(x["log2_operaciones_por_bit"] - 1) < 0.01 for x in f[1:])
