from __future__ import annotations

import dataclasses
import statistics
from typing import Any

from . import comunes as c

from ...rs.expresion import evaluar
from ...tecnicas.comparacion import benchmarks, comparar, ganadores
from ..nucleo_api import Contexto, Param, ParametroInvalido, Params, comprobacion, endpoint, llamar, param_presupuesto


TEMA = "capstone"
CAP = "Comparación de solvers"
NOMBRES_BENCHMARKS = tuple(b.nombre for b in benchmarks())
PARAMS_SOLVERS = [dataclasses.replace(q, nombre="semilla", etiqueta="Semilla de los solvers aleatorios", ayuda="Semilla del recocido, el genético y el aleatorio.")
                  if q.nombre == "semilla_busqueda" else q for q in c.params_solvers()]


@endpoint("capstone_comparar", TEMA, CAP, "Comparar solvers en los benchmarks",
          "Ejecuta los solvers elegidos sobre los benchmarks elegidos (cada uno con datos de ajuste y, si los tiene, datos de prueba posteriores) y "
          "devuelve error dentro y fuera de muestra, operaciones, garantía por solver y los ganadores (menor error; a igual error, menos operaciones).",
          
          [Param("benchmarks", "lista", list(NOMBRES_BENCHMARKS), elemento="str", opciones=NOMBRES_BENCHMARKS, min_items=1,
                 max_items=len(NOMBRES_BENCHMARKS), etiqueta="Benchmarks"),
           Param("solvers", "lista", list(c.SOLVERS_IDS), elemento="str", opciones=c.SOLVERS_IDS, min_items=1, max_items=len(c.SOLVERS_IDS),
                 etiqueta="Solvers"),
           *PARAMS_SOLVERS,
           param_presupuesto(1_000_000, 4_000_000),
           Param("presupuesto_total", "int", 12_000_000, 1000, 24_000_000, etiqueta="Presupuesto total de la petición",
                 ayuda="Tope de operaciones de TODOS los solvers y benchmarks juntos; al alcanzarlo la petición falla con 422."),
           Param("tolerancia", "float", 1e-6, 0.0, 1.0, etiqueta="Tolerancia de empate", ayuda="Errores a esta distancia relativa empatan y decide el menor costo."),
           Param("curvas_de", "enum", "ninguno", opciones=("ninguno", *NOMBRES_BENCHMARKS), etiqueta="Curvas de un benchmark",
                 ayuda="Si eliges uno, la respuesta incluye la curva de cada solver sobre datos de ajuste y prueba (ver cómo extrapolan).")],
          cuenta_operaciones=True)

def capstone_comparar(p: Params, ctx: Contexto) -> dict:
    todos = {b.nombre: b for b in benchmarks()}
    bench = [todos[n] for n in dict.fromkeys(p.benchmarks)]
    catalogo = c.construir_solvers({**p, "semilla_busqueda": p.semilla})
    elegidos = {n: catalogo[n] for n in dict.fromkeys(p.solvers)}
    filas = comparar(bench, elegidos, ctx.presupuesto(p.presupuesto, p.presupuesto_total))
    fuera = ganadores(filas, p.tolerancia, True)
    dentro = ganadores(filas, p.tolerancia, False)
    nombres_b, nombres_s = [b.nombre for b in bench], list(elegidos)
    por_celda = {(f.benchmark, f.solver): f for f in filas}

    def matriz(campo: str) -> list[list[Any]]:
        return [[getattr(por_celda[(b, s)], campo) for s in nombres_s] for b in nombres_b]

    resumen = {}
    for s in nombres_s:
        propias = [f for f in filas if f.solver == s]
        rel = [f.error_prueba_relativo if f.error_prueba_relativo is not None else f.error_relativo for f in propias]
        finitos = [v for v in rel if v is not None and v == v and v != float("inf")]
        resumen[s] = {"garantia": next((f.garantia for f in propias if f.garantia), None),
                      "victorias_fuera_de_muestra": sum(v == s for v in fuera.values()), "victorias_en_muestra": sum(v == s for v in dentro.values()),
                      "operaciones_totales": sum(f.operaciones for f in propias), "benchmarks_agotados": sum(f.agotado for f in propias),
                      "error_relativo_mediano": statistics.median(finitos) if finitos else None, "benchmarks_sin_formula": sum(f.formula is None for f in propias)}
    if any(f.agotado for f in filas):
        ctx.advertir("Algún solver agotó su presupuesto en algún benchmark: su resultado es lo mejor hallado, no necesariamente el óptimo.")
    salida: dict[str, Any] = {
        "benchmarks": [{"nombre": b.nombre, "descripcion": b.descripcion, "nombre_x": b.datos.nombre_x, "ley_oculta": b.datos.ley_oculta,
                        "n_ajuste": len(b.datos), "n_prueba": None if b.prueba is None else len(b.prueba),
                        "puntos": c.puntos_de(b.datos), "puntos_prueba": None if b.prueba is None else c.puntos_de(b.prueba)} for b in bench],
        "solvers": [{"id": s, "garantia": resumen[s]["garantia"], "heuristico": resumen[s]["garantia"] == "sin_garantia"} for s in nombres_s],
        "filas": filas,
        "matriz": {"benchmarks": nombres_b, "solvers": nombres_s, "error_relativo": matriz("error_relativo"),
                   "error_prueba_relativo": matriz("error_prueba_relativo"), "operaciones": matriz("operaciones")},
        "ganadores": {"fuera_de_muestra": fuera, "en_muestra": dentro}, "resumen_por_solver": resumen, "curvas": None,
    }
    
    if p.curvas_de != "ninguno":
        if p.curvas_de not in nombres_b:
            raise ParametroInvalido("El benchmark de 'curvas_de' debe estar entre los benchmarks elegidos.", "curvas_de")
        b = todos[p.curvas_de]
        xs_all = list(b.datos.xs) + (list(b.prueba.xs) if b.prueba is not None else [])
        malla = c.malla(min(xs_all), max(xs_all), 200)
        ley = c.parsear_salida(b.datos.ley_oculta, b.datos)
        por_solver = {}
        
        for s in nombres_s:
            e = c.parsear_salida(por_celda[(p.curvas_de, s)].formula, b.datos)
            por_solver[s] = None if e is None else [{"x": x, "y": evaluar(e, {b.datos.nombre_x: x})} for x in malla]
        salida["curvas"] = {"benchmark": p.curvas_de, "dominio": [min(xs_all), max(xs_all)],
                            "limite_ajuste": max(b.datos.xs),
                            "ley": None if ley is None else [{"x": x, "y": evaluar(ley, {b.datos.nombre_x: x})} for x in malla],
                            "por_solver": por_solver}
    return salida


def _fila(d: dict, benchmark: str, solver: str) -> dict:
    return next(f for f in d["filas"] if f["benchmark"] == benchmark and f["solver"] == solver)


@comprobacion("capstone_comparar", "7 benchmarks × 10 solvers = 70 filas; la media no gana ninguno; hay un ganador por benchmark")
def _c_capstone_estructura(r: dict) -> bool:
    d = r["datos"]
    m = d["matriz"]
    return (len(d["filas"]) == 70 and set(d["ganadores"]["fuera_de_muestra"]) == set(NOMBRES_BENCHMARKS) == set(d["ganadores"]["en_muestra"])
            and "media" not in d["ganadores"]["fuera_de_muestra"].values() and "media" not in d["ganadores"]["en_muestra"].values()
            and len(m["error_relativo"]) == 7 and len(m["error_relativo"][0]) == 10 and d["resumen_por_solver"]["media"]["victorias_en_muestra"] == 0)


@comprobacion("capstone_comparar", "dos_terminos: solo bb halla 2x + 3√x y generaliza; el goloso elige un compuesto que extrapola peor; DP y fuerza bruta no llegan")
def _c_capstone_dos_terminos(r: dict) -> bool:
    d = r["datos"]
    bb, gr, dp = (_fila(d, "dos_terminos", s) for s in ("bb", "greedy", "dp"))
    return (bb["formula"] == "(2 * x) + (3 * sqrt(x))" and bb["error_prueba_relativo"] < 1e-9 and gr["error_prueba_relativo"] > 1e-3 > bb["error_prueba_relativo"]
            and gr["error_prueba_relativo"] > 1e6 * bb["error_prueba_relativo"] and dp["error_relativo"] > 0.3 and d["ganadores"]["fuera_de_muestra"]["dos_terminos"] == "bb")


@comprobacion("capstone_comparar", "contraejemplo_poda: el DP sin poda halla sqrt(x + 1); oscilador_amortiguado: ningún solver baja de 0,3 y los de tono puro extrapolan > 10× peor")
def _c_capstone_trampas(r: dict) -> bool:
    d = r["datos"]
    dp = _fila(d, "contraejemplo_poda", "dp")
    esp, comb = _fila(d, "oscilador_amortiguado", "espectral"), _fila(d, "oscilador_amortiguado", "combinado")
    return (dp["formula"] == "sqrt((x + 1))" and dp["error"] == 0.0 and all(_fila(d, "oscilador_amortiguado", s)["error_relativo"] > 0.3 for s in c.SOLVERS_IDS)
            and esp["error_prueba_relativo"] > 10 * esp["error_relativo"] and comb["error_prueba_relativo"] > 10 * comb["error_relativo"])


@comprobacion("capstone_comparar", "medir fuera de muestra cambia al ganador en algún benchmark (oscilador: espectral dentro, combinado fuera)")
def _c_capstone_fuera(r: dict) -> bool:
    g = r["datos"]["ganadores"]
    cambian = [b for b in g["en_muestra"] if g["en_muestra"][b] != g["fuera_de_muestra"][b]]
    return len(cambian) >= 2 and g["en_muestra"]["oscilador"] == "espectral" and g["fuera_de_muestra"]["oscilador"] == "combinado"


@comprobacion("capstone_comparar", "la garantía de cada solver coincide con el mapa de garantías del paquete")
def _c_capstone_mapa(r: dict) -> bool:
    mapa = {m["id"]: m["garantia"] for m in llamar("t3_mapa")["datos"]["metodos"]}
    return all(s["garantia"] == mapa[s["id"]] for s in r["datos"]["solvers"]) and sum(s["heuristico"] for s in r["datos"]["solvers"]) == 6


@comprobacion("capstone_comparar", "el tope total corta la petición con 422; con curvas_de devuelve la curva de cada solver sobre ajuste y prueba")
def _c_capstone_tope(r: dict) -> bool:
    from ..nucleo_api import despachar
    codigo, e = despachar("capstone_comparar", {"presupuesto_total": 5000})
    curvas = llamar("capstone_comparar", {"curvas_de": "oscilador_amortiguado", "solvers": ["media", "espectral", "dp"]})["datos"]["curvas"]
    return (codigo == 422 and e["error"]["tipo"] == "presupuesto_agotado" and curvas["dominio"][0] == 0.0 and curvas["dominio"][1] > curvas["limite_ajuste"]
            and set(curvas["por_solver"]) == {"media", "espectral", "dp"} and len(curvas["ley"]) == 200
            and all(len(v) == 200 for v in curvas["por_solver"].values()))
