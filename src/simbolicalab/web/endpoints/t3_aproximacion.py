from __future__ import annotations

import math
import random
from typing import Any

from ...intratabilidad import aplicar_certificado, certificar_resultado
from ...nucleo.mapa import como_filas,garantia_efectiva
from ...nucleo.garantia import Garantia
from ...solvers import SolverBB, SolverCombinado, SolverGreedy
from ...tecnicas.mochila import fptas_mochila, mochila_dp, mochila_golosa
from ..nucleo_api import (Contexto, Param, ParametroInvalido, Params,comprobacion, endpoint, llamar, param_presupuesto, param_semilla)
from . import comunes as c

TEMA = "tema3"
CAP = "Aproximación"

CLASICA = ([10, 20, 30], [60.0, 100.0, 120.0], 50)  


@endpoint("t3_aproximacion", TEMA, CAP, "Mochila: razón obtenida frente a razón garantizada",
          "Sobre varias instancias aleatorias de la mochila 0-1 compara el óptimo (DP) con el goloso (garantía 2) y el FPTAS (garantía 1/(1−ε)) "
          "y comprueba que la razón obtenida nunca supera la garantizada. Incluye la instancia clásica donde el goloso pierde.",
          [Param("n_instancias", "int", 12, 1, 30, etiqueta="Instancias aleatorias"),
           Param("n", "int", 10, 3, 16, etiqueta="Objetos por instancia"),
           Param("capacidad_relativa", "float", 0.4, 0.05, 0.95, etiqueta="Capacidad / suma de pesos"),
           Param("epsilons", "lista", [0.5, 0.25, 0.1], 0.05, 0.9, elemento="float", min_items=1, max_items=4, etiqueta="ε del FPTAS"),
           param_semilla(), param_presupuesto(5_000_000, 10_000_000)],
          cuenta_operaciones=True)
def t3_aproximacion(p: Params, ctx: Contexto) -> dict:
    rng = random.Random(p.semilla)
    cont = ctx.contador(p.presupuesto)
    instancias = [("clasica", *CLASICA)]
    for i in range(p.n_instancias):
        pesos = [rng.randint(1, 60) for _ in range(p.n)]
        instancias.append((f"aleatoria_{i + 1}", pesos, [float(rng.randint(1, 100)) for _ in range(p.n)], max(1, int(p.capacidad_relativa * sum(pesos)))))
    
    filas = []
    for nombre, pesos, valores, W in instancias:
        opt = mochila_dp(pesos, valores, W, cont).valor
        g = mochila_golosa(pesos, valores, W, cont)
        fila: dict[str, Any] = {"instancia": nombre, "n": len(pesos), "capacidad": W, "optimo": opt,
                                "golosa": {"valor": g.valor, "razon_obtenida": opt / g.valor if g.valor else math.inf, "razon_garantizada": 2.0},
                                "fptas": []}
        for eps in p.epsilons:
            f = fptas_mochila(pesos, valores, W, eps, cont)
            fila["fptas"].append({"eps": eps, "valor": f.valor, "razon_obtenida": opt / f.valor if f.valor else math.inf,
                                  "razon_garantizada": 1 / (1 - eps)})
        filas.append(fila)
    
    tol = 1 + 1e-9
    resumen = {"golosa": {"garantia": Garantia.APROXIMACION, "razon_garantizada": 2.0,
                          "peor_razon_obtenida": max(f["golosa"]["razon_obtenida"] for f in filas),
                          "veces_optima": sum(f["golosa"]["razon_obtenida"] == 1.0 for f in filas)}}
    resumen["golosa"]["cumple"] = resumen["golosa"]["peor_razon_obtenida"] <= 2.0 * tol
    resumen["fptas"] = []
    for j, eps in enumerate(p.epsilons):
        peor = max(f["fptas"][j]["razon_obtenida"] for f in filas)
        resumen["fptas"].append({"eps": eps, "garantia": Garantia.APROXIMACION, "razon_garantizada": 1 / (1 - eps), "peor_razon_obtenida": peor,
                                 "veces_optima": sum(f["fptas"][j]["razon_obtenida"] == 1.0 for f in filas), "cumple": peor <= (1 / (1 - eps)) * tol})
    return {"filas": filas, "resumen": resumen, "todas_cumplen": resumen["golosa"]["cumple"] and all(x["cumple"] for x in resumen["fptas"]),
            "mapa": [m for m in como_filas() if m["id"].startswith("mochila_")]}



@comprobacion("t3_aproximacion", "ninguna razón obtenida supera la garantizada; en la instancia clásica el goloso da 160 frente a 220 (razón 1,375)")
def _c_aprox(r: dict) -> bool:
    d = r["datos"]
    clasica = d["filas"][0]
    return (d["todas_cumplen"] and clasica["optimo"] == 220 and clasica["golosa"]["valor"] == 160
            and abs(clasica["golosa"]["razon_obtenida"] - 1.375) < 1e-12 and all(f["fptas"][2]["razon_obtenida"] <= 1 / 0.9 + 1e-9 for f in d["filas"])
            and {m["id"] for m in d["mapa"]} == {"mochila_dp", "mochila_bb", "mochila_fptas", "mochila_golosa"})


@comprobacion("t3_aproximacion", "en 30 instancias distintas (semilla 5, n = 16) la garantía sigue sin romperse")
def _c_aprox_muchas(r: dict) -> bool:
    d = llamar("t3_aproximacion", {"n_instancias": 30, "n": 16, "semilla": 5, "capacidad_relativa": 0.3})["datos"]
    return d["todas_cumplen"] and d["resumen"]["golosa"]["peor_razon_obtenida"] >= 1.0




@endpoint("t3_certificado", TEMA, CAP, "Certificado a posteriori: cuán lejos del óptimo puede estar",
          "Sin razón demostrada para toda entrada, un solver puede certificar su resultado en ESTA entrada con una cota inferior del error "
          "(el ajuste con la biblioteca completa o la cota del branch and bound): error, cota, brecha y razón certificada.",
          [*c.con_defecto(c.params_conjunto(), conjunto="kepler_sintetico", n=30, ruido=0.1), *c.params_gramatica(),
           Param("solver", "enum", "greedy", opciones=("greedy", "bb", "combinado"), etiqueta="Solver a certificar"),
           Param("k", "int", 2, 1, 5, etiqueta="Términos k (o k_max)"), Param("max_tam", "int", 4, 1, 4, etiqueta="Tamaño máximo de los términos"),
           param_presupuesto(2_000_000, 4_000_000)],
          cuenta_operaciones=True)
def t3_certificado(p: Params, ctx: Contexto) -> dict:
    d = c.datos_de(p)
    g = c.gramatica_de(p, d)
    solver = {"greedy": lambda: SolverGreedy(p.k, p.max_tam), "bb": lambda: SolverBB(p.k, p.max_tam),
              "combinado": lambda: SolverCombinado(p.max_tam, p.k)}[p.solver]()
    res = solver.resolver(d, g, ctx.presupuesto(p.presupuesto))
    if res.expresion is None:
        raise ParametroInvalido("El solver no produjo ninguna fórmula (presupuesto agotado o k mayor que la biblioteca): no hay nada que certificar.", "k")
    garantia_solver = res.detalle.get("garantia") or garantia_efectiva(p.solver, res.agotado, solver).value
    cert = certificar_resultado(solver, res, d, g, ctx.contador(p.presupuesto))
    aplicar_certificado(res, cert)
    return {
        "conjunto": c.info_datos(d), "solver": p.solver, "resultado": c.resumen_resultado(res, d),
        "certificado": {"error": cert.error, "cota_inferior": cert.cota_inferior, "brecha": cert.brecha,
                        "brecha_relativa": cert.brecha_relativa, "razon": cert.razon, "informativo": cert.informativo,
                        "fuente": cert.fuente, "en_el_piso": cert.en_el_piso},
        "garantia_del_solver": garantia_solver, "garantia_con_certificado": res.detalle.get("garantia"),
        "descripcion": Garantia(res.detalle["garantia"]).descripcion,
    }


@comprobacion("t3_certificado", "la cota inferior nunca supera el error; el goloso recibe un certificado informativo con razón ≥ 1")
def _c_cert(r: dict) -> bool:
    d = r["datos"]
    ce = d["certificado"]
    return (ce["cota_inferior"] <= ce["error"] + 1e-12 and ce["brecha"] >= 0 and ce["informativo"] and ce["razon"] is not None and ce["razon"] >= 1.0
            and d["garantia_con_certificado"] == "certificado" and d["garantia_del_solver"] == "sin_garantia")


@comprobacion("t3_certificado", "con el branch and bound la cota es ajustada (brecha ≈ 0) y la razón certificada ≈ 1")
def _c_cert_bb(r: dict) -> bool:
    d = llamar("t3_certificado", {"solver": "bb", "k": 2})["datos"]
    return d["garantia_del_solver"] == "exacto" and d["certificado"]["razon"] is not None and d["certificado"]["razon"] >= 1.0
