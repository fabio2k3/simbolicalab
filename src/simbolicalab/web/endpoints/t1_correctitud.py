from __future__ import annotations

import random
from typing import Any

from ...nucleo.adeversario import tasa_de_deteccion
from ...nucleo.contador import PresupuestoAgotado
from ...rs import cota_de_perdida, enumerar, verificar_enumeracion
from ...rs.invariantes import InvarianteViolado, bien_formada, violaciones_dedup
from ...rs.deduplicacion import deduplicar_cuadratico, deduplicar_exacta, deduplicar_rejilla, firma
from ...rs.espacio import contar_por_size
from ...rs.expresion import tamano
from .. import expresiones
from ..nucleo_api import (Contexto, Param, Params, comprobacion, endpoint, llamar, param_presupuesto, param_semilla)
from . import comunes as c

TEMA = "tema1"
CAP = "Correctitud"


@endpoint("t1_enumeracion", TEMA, CAP, "Verificar el enumerador (invariantes)",
          "Comprueba que el enumerador genera, por nivel, exactamente las fórmulas esperadas, sin repetidas, bien formadas y en orden "
          "de tamaño; opcionalmente decide si una fórmula dada pertenece a la gramática.",
          [c.param_variable(), *c.params_gramatica(),
           Param("max_tam", "int", 5, 1, 7, etiqueta="Tamaño máximo"),
           Param("formula", "expr", None, opcional=True, etiqueta="Fórmula a comprobar (bien_formada)",
                 ayuda="Opcional. Se comprueba si pertenece a la gramática elegida.")],
          cuenta_operaciones=True)

def t1_enumeracion(p: Params, ctx: Contexto) -> dict:
    g = c.gramatica_con_variable(p)
    esperado = contar_por_size(g, p.max_tam)
    try:
        niveles = verificar_enumeracion(g, p.max_tam, contador=ctx.contador())
        violacion = None
    except InvarianteViolado as e:
        niveles, violacion = {}, str(e)
    salida: dict[str, Any] = {
        "gramatica": c.info_gramatica(g), "invariante_ok": violacion is None, "violacion": violacion,
        "niveles": [{"tamano": s, "generadas": niveles.get(s), "esperadas": esperado[s],
                     "ok": niveles.get(s) == esperado[s]} for s in range(1, p.max_tam + 1)],
        "formula": None,
    }

    if p.formula is not None:
        salida["formula"] = {"texto": p.formula, "tamano": tamano(p.formula), "bien_formada": bien_formada(p.formula, g),
                             "arbol": expresiones.arbol_de(p.formula),
                             "variables_usadas": sorted(expresiones.variables_de(p.formula))}
    return salida



@comprobacion("t1_enumeracion", "el enumerador cumple el invariante en todos los niveles")
def _c_enum(r: dict) -> bool:
    return r["datos"]["invariante_ok"] and all(n["ok"] for n in r["datos"]["niveles"])


@comprobacion("t1_enumeracion", "bien_formada acepta x + 1 y rechaza una fórmula con variable ajena")
def _c_bien(r: dict) -> bool:
    ok = llamar("t1_enumeracion", {"formula": "x + 1"})["datos"]["formula"]["bien_formada"]
    mal = llamar("t1_enumeracion", {"formula": "y + 1"})["datos"]["formula"]["bien_formada"]
    return ok is True and mal is False


def firmas_sinteticas(rng: random.Random, n_base: int, cercanas: int, dim: int, eps: float, escala: int = 40) -> list[tuple[float, ...]]:
    lado = escala * eps
    radio = 0.45 * eps / dim ** 0.5
    salida = []
    for _ in range(n_base):
        base = tuple(rng.uniform(0, lado) for _ in range(dim))
        salida.append(base)
        for _ in range(cercanas):
            salida.append(tuple(v + rng.uniform(-radio, radio) for v in base))
    return salida


METODOS = [
    ("cuadratico", "Cuadrático (referencia)", False), ("rejilla", "Rejilla, radio 1", False),
    ("rejilla_radio_0", "Rejilla, radio 0 (defectuoso)", True), ("exacta", "Hash exacto (ignora eps)", True),
]


def _ejecutar(metodo: str, firmas, eps: float, cont):
    if metodo == "cuadratico":
        return deduplicar_cuadratico(firmas, eps, cont)
    
    if metodo == "rejilla":
        return deduplicar_rejilla(firmas, eps, cont, radio=1)
    
    if metodo == "rejilla_radio_0":
        return deduplicar_rejilla(firmas, eps, cont, radio=0)
    
    return deduplicar_exacta(firmas, cont)


@endpoint("t1_dedup", TEMA, CAP, "Deduplicación: correcta y defectuosas",
          "Compara la deduplicación cuadrática, por rejilla (radio 1), la defectuosa (radio 0) y el hash exacto sobre firmas de fórmulas "
          "o sintéticas, y comprueba separación y cobertura con violaciones_dedup.",
          [Param("fuente", "enum", "sinteticas", opciones=("sinteticas", "formulas"), etiqueta="Fuente de firmas",
                 ayuda="sinteticas: puntos con vecinos cercanos a ambos lados de las fronteras de la rejilla. formulas: firmas de la enumeración."),
           Param("eps", "float", 0.5, 1e-12, 1e6, etiqueta="Tolerancia eps"),
           Param("n_base", "int", 60, 2, 150, etiqueta="Puntos base (sinteticas)"),
           Param("cercanas", "int", 2, 0, 4, etiqueta="Vecinos por punto (sinteticas)"),
           Param("dim", "int", 2, 1, 4, etiqueta="Dimensión de la firma (sinteticas)"),
           *c.params_conjunto(), *c.params_gramatica(),
           Param("max_tam", "int", 4, 1, 5, etiqueta="Tamaño máximo (formulas)"),
           Param("puntos_firma", "int", 3, 1, 6, etiqueta="Puntos por firma (formulas)", ayuda="Dimensión k de cada firma."),
           param_presupuesto(2_000_000)],
          cuenta_operaciones=True)
def t1_dedup(p: Params, ctx: Contexto) -> dict:
    d = None
    if p.fuente == "sinteticas":
        firmas = firmas_sinteticas(random.Random(p.semilla), p.n_base, p.cercanas, p.dim, p.eps)
        dim = p.dim
    else:
        d = c.datos_de(p)
        g = c.gramatica_de(p, d)
        xs = d.xs[:p.puntos_firma]
        dim = len(xs)
        firmas = [firma(e, d.nombre_x, xs, ctx.contador()) for e in enumerar(g, p.max_tam)]
    definidas = sum(f is not None for f in firmas)
    metodos, referencia = [], None
    for id_, nombre, esperado_defectuoso in METODOS:
        cont = ctx.contador(p.presupuesto)
        try:
            K = _ejecutar(id_, firmas, p.eps, cont)
        except PresupuestoAgotado:
            ctx.advertir(f"{nombre}: presupuesto agotado.")
            metodos.append({"id": id_, "nombre": nombre, "esperado_defectuoso": esperado_defectuoso, "agotado": True,
                            "conservadas": None, "operaciones": cont.total, "violaciones": None, "correcto": None})
            continue
        viol = violaciones_dedup(firmas, p.eps, K)
        if id_ == "cuadratico":
            referencia = K
        metodos.append({"id": id_, "nombre": nombre, "esperado_defectuoso": esperado_defectuoso, "agotado": False,
                        "conservadas": len(K), "indices": K[:200], "operaciones": cont.total, "violaciones": viol,
                        "correcto": not viol, "igual_al_cuadratico": None if referencia is None else K == referencia})
    perdida = None
    if d is not None:
        try:
            perdida = cota_de_perdida(d, p.eps)
        except ValueError as e:
            ctx.advertir(f"No hay cota de pérdida: {e}.")
    if dim > 6:
        ctx.advertir("La rejilla hace 3^k accesos por firma: con k grande es peor que el método cuadrático.")
    return {"fuente": p.fuente, "n_firmas": len(firmas), "firmas_definidas": definidas, "dimension": dim, "eps": p.eps,
            "metodos": metodos, "cota_de_perdida": perdida}



@comprobacion("t1_dedup", "la rejilla de radio 1 es correcta; la de radio 0 y el hash exacto violan una propiedad")
def _c_dedup(r: dict) -> bool:
    m = {x["id"]: x for x in r["datos"]["metodos"]}
    return (m["cuadratico"]["correcto"] and m["rejilla"]["correcto"] and m["rejilla"]["igual_al_cuadratico"]
            and m["rejilla_radio_0"]["correcto"] is False and "separacion" in m["rejilla_radio_0"]["violaciones"]
            and m["exacta"]["correcto"] is False)


@comprobacion("t1_dedup", "con firmas de fórmulas, la cuadrática y la rejilla coinciden y hay cota de pérdida")
def _c_dedup_f(r: dict) -> bool:
    d = llamar("t1_dedup", {"fuente": "formulas", "eps": 1e-9})["datos"]
    m = {x["id"]: x for x in d["metodos"]}
    return m["rejilla"]["igual_al_cuadratico"] and m["cuadratico"]["correcto"] and d["cota_de_perdida"] is not None


@endpoint("t1_deteccion", TEMA, CAP, "¿Las pruebas al azar ven el error?",
          "Mide con tasa_de_deteccion cuántas veces una variante defectuosa difiere de la correcta en entradas aleatorias: "
          "sin pares cercanos el error es invisible.",
          [Param("variante", "enum", "rejilla_radio_0", opciones=("rejilla_radio_0", "exacta"), etiqueta="Variante defectuosa"),
           Param("pruebas", "int", 40, 1, 150, etiqueta="Pruebas por fila"),
           Param("n_base", "int", 20, 2, 50, etiqueta="Puntos base"),
           Param("cercanas_lista", "lista", [0, 1, 2], 0, 4, elemento="int", min_items=1, max_items=5, etiqueta="Vecinos por punto"),
           Param("dim", "int", 2, 1, 3, etiqueta="Dimensión"), Param("eps", "float", 0.5, 1e-9, 1e3, etiqueta="eps"),
           param_semilla(), param_presupuesto(5_000_000)],
          cuenta_operaciones=True)

def t1_deteccion(p: Params, ctx: Contexto) -> dict:
    cont = ctx.contador(p.presupuesto)

    def variante(f):
        return deduplicar_rejilla(f, p.eps, cont, radio=0) if p.variante == "rejilla_radio_0" else deduplicar_exacta(f, cont)

    filas = []
    for cerc in p.cercanas_lista:
        det = tasa_de_deteccion(lambda rng, cerc=cerc: firmas_sinteticas(rng, p.n_base, cerc, p.dim, p.eps, escala=400),
                                lambda f: deduplicar_cuadratico(f, p.eps, cont), variante, p.pruebas, p.semilla)
        ejemplo = det.primer_contraejemplo
        filas.append({"cercanas": cerc, "pruebas": det.pruebas, "detectadas": det.detectadas, "tasa": det.tasa,
                      "primer_contraejemplo": ejemplo[:60] if ejemplo else None,
                      "contraejemplo_truncado": bool(ejemplo) and len(ejemplo) > 60})
    return {"variante": p.variante, "eps": p.eps, "filas": filas}


@comprobacion("t1_deteccion", "sin vecinos cercanos la tasa es 0 (error invisible); con vecinos el error aparece")
def _c_detec(r: dict) -> bool:
    f = {x["cercanas"]: x for x in r["datos"]["filas"]}
    return f[0]["tasa"] == 0.0 and f[0]["primer_contraejemplo"] is None and f[2]["tasa"] > 0.2
