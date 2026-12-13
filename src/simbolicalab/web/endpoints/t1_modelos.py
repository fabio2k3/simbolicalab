from __future__ import annotations

import math

from ...costo.asintotica import (primer_contraejemplo_cota_inferior, primer_contraejemplo_cota_superior, razones_en_potencias_de_2)
from ...costo.crecimiento import pendientes, razon_media
from ...costo.turing import incrementar_k_veces, maquina_incremento, maquina_palindromo, palindromo_ram
from ...rs.expresion import evaluar
from ..nucleo_api import Contexto, Param, ParametroInvalido, Params, comprobacion, endpoint, param_max_eventos, traza_a_datos

TEMA = "tema1"
CAP = "Modelos de cómputo y notación asintótica"


@endpoint("t1_turing", TEMA, CAP, "Máquina de Turing paso a paso",
          "Ejecuta la máquina de palíndromos o la de incremento binario y devuelve la tabla de transiciones y la traza para animarla.",
          [Param("maquina", "enum", "palindromo", opciones=("palindromo", "incremento"), etiqueta="Máquina",
                 ayuda="palindromo: acepta/rechaza cadenas de 0 y 1. incremento: suma 1 a un número binario (bit menos significativo a la derecha)."),
           Param("entrada", "str", "0110", max_largo=40, etiqueta="Entrada", ayuda="Solo símbolos 0 y 1 (_ = blanco)."),
           Param("limite_pasos", "int", 20_000, 1, 100_000, etiqueta="Límite de pasos"), param_max_eventos(200)],
          cuenta_operaciones=True)

def t1_turing(p: Params, ctx: Contexto) -> dict:
    m = maquina_palindromo() if p.maquina == "palindromo" else maquina_incremento()
    cabezal = 0 if p.maquina == "palindromo" else max(0, len(p.entrada) - 1)
    tz = ctx.traza(p.max_eventos)
    try:
        r = m.ejecutar(p.entrada, cabezal, contador=ctx.contador(), traza=tz, limite_pasos=p.limite_pasos)
    except ValueError as e:  # símbolo fuera del alfabeto de la máquina
        raise ParametroInvalido(f"El parámetro 'entrada' contiene un símbolo que la máquina no reconoce ({e}).", "entrada") from None
    return {
        "maquina": p.maquina, "entrada": p.entrada, "cabezal_inicial": cabezal,
        "resultado": {"aceptada": r.aceptada, "pasos": r.pasos, "cinta": r.cinta, "cabezal": r.cabezal},
        "estado_inicial": m.inicial, "estados_finales": sorted(m.finales), "estados_aceptacion": sorted(m.aceptan),
        "transiciones": [{"estado": e, "lee": s, "escribe": w, "mueve": mv, "nuevo": n}
                         for (e, s), (w, mv, n) in sorted(m.transiciones.items())],
        "traza": traza_a_datos(tz),
    }


@comprobacion("t1_turing", "0110 es palíndromo (aceptada); el incremento de 0111 da 1000")
def _c_turing(r: dict) -> bool:
    from ..nucleo_api import llamar
    inc = llamar("t1_turing", {"maquina": "incremento", "entrada": "0111"})["datos"]["resultado"]["cinta"].strip("_")
    rech = llamar("t1_turing", {"entrada": "0110", "maquina": "palindromo"})["datos"]["resultado"]["aceptada"]
    no_pal = llamar("t1_turing", {"entrada": "0111"})["datos"]["resultado"]["aceptada"]
    return r["datos"]["resultado"]["aceptada"] and rech and not no_pal and inc == "1000"


@endpoint("t1_ram_vs_turing", TEMA, CAP, "Turing frente a RAM",
          "Palíndromos: la máquina de Turing hace ~n²/2 pasos y la RAM n/2 comparaciones. También cuenta los pasos de k incrementos binarios.",
          [Param("tamanos", "lista", [8, 16, 32, 64, 128], 2, 300, elemento="int", min_items=2, max_items=10, etiqueta="Longitudes n"),
           Param("incrementos", "lista", [16, 64, 256, 1024], 1, 2000, elemento="int", min_items=1, max_items=8, etiqueta="Incrementos k")],
          cuenta_operaciones=True)
def t1_ram_vs_turing(p: Params, ctx: Contexto) -> dict:
    m = maquina_palindromo()
    filas = []
    for n in p.tamanos:
        cadena = "0" * n 
        ct, cr = ctx.contador(), ctx.contador()
        r = m.ejecutar(cadena, 0, contador=ct)
        palindromo_ram(cadena, cr)
        filas.append({"n": n, "pasos_turing": r.pasos, "comparaciones_ram": cr.total, "razon": r.pasos / max(cr.total, 1)})
    incs = []

    for k in p.incrementos:
        ci = ctx.contador()
        total = incrementar_k_veces(k, ci)
        incs.append({"k": k, "pasos_totales": total, "pasos_por_incremento": total / k})

    pts_t = [(f["n"], float(f["pasos_turing"])) for f in filas]
    pts_r = [(f["n"], float(f["comparaciones_ram"])) for f in filas]
    ordenado = sorted(set(p.tamanos)) == list(p.tamanos) and len(set(p.tamanos)) >= 2
    return {"filas": filas, "incrementos": incs,
            "pendientes_turing": pendientes(pts_t) if ordenado else None,
            "pendientes_ram": pendientes(pts_r) if ordenado else None,
            "razon_media_turing": razon_media([f["pasos_turing"] for f in filas]) if ordenado else None}


@comprobacion("t1_ram_vs_turing", "pendiente log-log ~2 en Turing y ~1 en RAM; los incrementos cuestan O(1) amortizado")
def _c_ram(r: dict) -> bool:
    d = r["datos"]
    return (all(1.8 < s < 2.2 for s in d["pendientes_turing"][1:]) and all(0.95 < s < 1.05 for s in d["pendientes_ram"])
            and all(f["pasos_totales"] <= 4 * f["k"] for f in d["incrementos"]))


_N = ("n",)


def _fn(e):
    return lambda n: evaluar(e, {"n": float(n)})


@endpoint("t1_asintotica", TEMA, CAP, "Cotas O y Ω con contraejemplos",
          "Comprueba f(n) ≤ c·g(n) y f(n) ≥ c·g(n) desde n0 buscando el primer contraejemplo, y muestra las razones f/g en potencias de 2 "
          "y las pendientes log-log.",
          [Param("f", "expr", "3 * n + 10", opciones=_N, etiqueta="f(n)", ayuda="Fórmula en la variable n (+ - * /, sqrt, log, exp, sin, cos)."),
           Param("g", "expr", "n", opciones=_N, etiqueta="g(n)"),
           Param("c_sup", "float", 4.0, 1e-9, 1e9, etiqueta="c para f ≤ c·g"),
           Param("c_inf", "float", 1.0, 1e-9, 1e9, etiqueta="c para f ≥ c·g"),
           Param("n0", "int", 10, 1, 1_000_000, etiqueta="n0"),
           Param("hasta", "int", 10_000, 1, 100_000, etiqueta="Buscar hasta n"),
           Param("hasta_exponente", "int", 20, 1, 60, etiqueta="Potencias de 2 hasta 2^k")])
def t1_asintotica(p: Params, ctx: Contexto) -> dict:
    f, g = _fn(p.f), _fn(p.g)
    sup = primer_contraejemplo_cota_superior(f, g, p.c_sup, p.n0, p.hasta)
    inf = primer_contraejemplo_cota_inferior(f, g, p.c_inf, p.n0, p.hasta)
    razones = razones_en_potencias_de_2(f, g, p.hasta_exponente)
    pend = None
    
    try:
        pend = pendientes([(2 ** k, f(2 ** k)) for k in range(1, p.hasta_exponente + 1)])
    except ValueError:
        ctx.advertir("f no es positiva en todas las potencias de 2: no se calculan las pendientes log-log.")
    top = max(p.n0 + 1, p.hasta)
    ns = sorted({int(round(p.n0 * (top / p.n0) ** (i / 59))) for i in range(60)})
    return {
        "cota_superior": {"c": p.c_sup, "n0": p.n0, "hasta": p.hasta, "primer_contraejemplo": sup, "se_cumple": sup is None},
        "cota_inferior": {"c": p.c_inf, "n0": p.n0, "hasta": p.hasta, "primer_contraejemplo": inf, "se_cumple": inf is None},
        "razones": [{"n": n, "f_sobre_g": r} for n, r in razones], "pendientes_log_log": pend,
        "serie": [{"n": n, "f": f(n), "g": g(n), "c_sup_g": p.c_sup * g(n), "c_inf_g": p.c_inf * g(n)} for n in ns],
    }


@comprobacion("t1_asintotica", "3n+10 = O(n) con c=4 desde n0=10 (sin contraejemplo) y razones f/g -> 3")
def _c_asint(r: dict) -> bool:
    d = r["datos"]
    return (d["cota_superior"]["se_cumple"] and d["cota_inferior"]["se_cumple"]
            and abs(d["razones"][-1]["f_sobre_g"] - 3) < 1e-3 and all(abs(s - 1) < 0.05 for s in d["pendientes_log_log"][5:]))


@comprobacion("t1_asintotica", "con c=2 la cota 3n+10 <= c·n falla y se informa el primer contraejemplo")
def _c_asint_contra(r: dict) -> bool:
    from ..nucleo_api import llamar
    x = llamar("t1_asintotica", {"c_sup": 2.0, "n0": 1})["datos"]["cota_superior"]
    return x["primer_contraejemplo"] == 1 and not x["se_cumple"]
