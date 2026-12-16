from __future__ import annotations

import math
from typing import Any

from . import comunes as c
from .. import expresiones

from ...rs import Datos
from ...rs.expresion import evaluar, tamano
from ..nucleo_api import (Contexto, EntradaInvalida, Param, ParametroInvalido, Params, comprobacion, endpoint, llamar, param_presupuesto)
from ...tecnicas.comparacion import error_en, varianza

TEMA = "libre"
CAP = "Laboratorio libre"
UMBRAL_RECUPERACION = 0.05  


def _rms_relativo(pred: list[float], real: list[float]) -> float:
    if any(not math.isfinite(v) for v in pred):
        return math.inf
    num = math.sqrt(sum((a - b) ** 2 for a, b in zip(pred, real)) / len(real))
    den = math.sqrt(sum(b * b for b in real) / len(real))
    return num / den if den > 0 else (0.0 if num == 0 else math.inf)


@endpoint("libre_resolver", TEMA, CAP, "Resolver tu propio conjunto de datos con el solver que elijas",
          "Acepta un conjunto por (a) CSV o lista de pares x,y (conjunto 'personalizado') o (b) una ley + ruido + n + semilla "
          "(conjunto 'ley_construida'), lo resuelve con cualquier solver del catálogo y devuelve fórmula, error, operaciones, garantía, "
          "curva predicha y residuos; opcionalmente reserva el final de los datos para medir el error fuera de muestra.",
          [*c.con_defecto(c.params_conjunto(completo=True), conjunto="ley_construida", n=30, ruido=0.02),
           Param("solver", "enum", "combinado", opciones=c.SOLVERS_IDS, etiqueta="Solver", ayuda="Cualquiera del catálogo de solvers; el resultado trae la garantía que le corresponde."),
           *c.params_solvers(), *c.params_gramatica(),
           Param("reservar", "float", 0.0, 0.0, 0.5, etiqueta="Fracción reservada para prueba", ayuda="Los últimos puntos (en el orden dado) no se usan para ajustar: miden el error fuera de muestra."),
           Param("extrapolar", "float", 0.0, 0.0, 1.0, etiqueta="Extrapolar la curva", ayuda="Prolonga la curva más allá del último x, como fracción del rango, para ver cómo extrapola."),
           param_presupuesto(1_000_000, 4_000_000)],
          cuenta_operaciones=True)
def libre_resolver(p: Params, ctx: Contexto) -> dict:
    d = c.datos_de(p)
    n_prueba = int(len(d) * p.reservar)
    entrenamiento, prueba = d, None
    
    if n_prueba:
        if len(d) - n_prueba < 4:
            raise ParametroInvalido("El parámetro 'reservar' deja menos de 4 puntos para ajustar.", "reservar")
        entrenamiento = Datos(d.xs[:-n_prueba], d.ys[:-n_prueba], d.nombre_x, d.nombre, d.ley_oculta)
        prueba = Datos(d.xs[-n_prueba:], d.ys[-n_prueba:], d.nombre_x, d.nombre + " (prueba)", d.ley_oculta)
    
    g = c.gramatica_de(p, entrenamiento)
    solver = c.construir_solvers(p)[p.solver]
    try:
        res = solver.resolver(entrenamiento, g, ctx.presupuesto(p.presupuesto))
    except ValueError as e:
        raise EntradaInvalida(f"El solver '{p.solver}' no puede resolver este conjunto: {e}", "solver") from None
    
    garantia = c.garantia_del_resultado(p.solver, solver, res)
    e = c.expr_de(res.expresion)
    if res.agotado:
        ctx.advertir("Se agotó el presupuesto: el resultado es lo mejor hallado hasta ese momento.")
    if e is None:
        motivo = res.detalle.get("motivo")  
        ctx.advertir(f"El solver no encontró ninguna fórmula: {motivo}." if motivo else "El solver no encontró ninguna fórmula con este presupuesto.")
    
    salida: dict[str, Any] = {
        "conjunto": {**c.info_datos(d), "puntos_ajuste": len(entrenamiento), "puntos_prueba": n_prueba}, "solver": p.solver,
        "garantia": garantia, "heuristico": garantia == "sin_garantia",
        "resultado": c.resumen_resultado(res, entrenamiento, con_series=False),
        "error_relativo": res.error / varianza(entrenamiento.ys) if varianza(entrenamiento.ys) > 0 else None,
        "puntos": c.puntos_de(entrenamiento), "puntos_prueba": c.puntos_de(prueba) if prueba else [],
        "error_prueba": None, "error_prueba_relativo": None, "ley": None,
    }
    
    if garantia == "sin_garantia":
        salida["aviso"] = "Heurística sin garantía: puede no encontrar la fórmula correcta ni el óptimo."
    if e is None:
        return salida
    
    todos = list(d.xs)
    a, b = min(todos), max(todos)
    b += p.extrapolar * (b - a)
    xs = c.malla(a, b, 200)
    salida["curva"] = [{"x": x, "y": evaluar(e, {d.nombre_x: x})} for x in xs]
    salida["residuos"] = c.residuos_de(e, entrenamiento)
    salida["resultado"]["arbol"] = expresiones.arbol_de(e)
    salida["resultado"]["tamano"] = tamano(e)
    
    if prueba is not None:
        ep = error_en(e, prueba)
        salida["error_prueba"] = ep
        salida["error_prueba_relativo"] = ep / varianza(prueba.ys) if varianza(prueba.ys) > 0 else None
        salida["residuos_prueba"] = c.residuos_de(e, prueba)
    
    ley = c.parsear_salida(d.ley_oculta, d)
    if ley is not None:
        real = [evaluar(ley, {d.nombre_x: x}) for x in xs]
        pred = [evaluar(e, {d.nombre_x: x}) for x in xs]
        rel = _rms_relativo(pred, real)
        salida["ley"] = {"texto": d.ley_oculta, "curva": [{"x": x, "y": y} for x, y in zip(xs, real)], "error_relativo_vs_ley": rel, "recupera_la_ley": rel < UMBRAL_RECUPERACION, "umbral": UMBRAL_RECUPERACION}
    
    return salida


@comprobacion("libre_resolver", "el solver correcto (combinado) recupera la ley 2x + sqrt(x) con ruido; la media no")
def _c_libre(r: dict) -> bool:
    d = r["datos"]
    media = llamar("libre_resolver", {"solver": "media"})["datos"]
    return (d["ley"]["recupera_la_ley"] and d["ley"]["error_relativo_vs_ley"] < 0.02 and d["garantia"] == "sin_garantia" and d["heuristico"]
            and d["error_relativo"] < 0.01 and not media["ley"]["recupera_la_ley"] and media["error_relativo"] > 0.9
            and len(d["curva"]) == 200 and len(d["residuos"]) == 30)


@comprobacion("libre_resolver", "con puntos propios (CSV) de y = 3x + 1 el solver halla un ajuste exacto")
def _c_libre_csv(r: dict) -> bool:
    csv = "x,y\n" + "\n".join(f"{x},{3 * x + 1}" for x in range(10))
    d = llamar("libre_resolver", {"conjunto": "personalizado", "puntos": csv})["datos"]
    lista = llamar("libre_resolver", {"conjunto": "personalizado", "puntos": [[x, 3 * x + 1] for x in range(10)]})["datos"]
    return d["resultado"]["error"] < 1e-12 and d["ley"] is None and lista["resultado"]["error"] < 1e-12 and d["conjunto"]["nombre"] == "Datos del usuario"


@comprobacion("libre_resolver", "reservando el final, la fórmula correcta (dp) extrapola con error ~0 y la media no")
def _c_libre_prueba(r: dict) -> bool:
    base = {"ruido": 0.0, "reservar": 0.3, "max_tam": 6}
    dp = llamar("libre_resolver", {**base, "solver": "dp"})["datos"]
    media = llamar("libre_resolver", {**base, "solver": "media"})["datos"]
    return (dp["conjunto"]["puntos_prueba"] == 9 and dp["error_prueba"] < 1e-9 and dp["garantia"] == "exacto" and not dp["heuristico"]
            and media["error_prueba_relativo"] > 0.5 and len(dp["puntos_prueba"]) == 9 and len(dp["residuos_prueba"]) == 9)


@comprobacion("libre_resolver", "el espectral sobre datos sin rejilla uniforme no inventa nada: sin fórmula, con el motivo del solver como advertencia")
def _c_libre_espectral(r: dict) -> bool:
    x = llamar("libre_resolver", {"conjunto": "kepler_real", "solver": "espectral"})
    return (x["ok"] and x["datos"]["resultado"]["formula"] is None and "curva" not in x["datos"] and x["datos"]["ley"] is None
            and any("rejilla uniforme" in a for a in x["advertencias"]) and x["datos"]["resultado"]["detalle"]["motivo"].startswith("la FFT"))
