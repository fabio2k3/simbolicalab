from __future__ import annotations

import math

from ...costo.aritmetica import cuadrados_repetidos, fibonacci_contado
from ...costo.suma import suma_contada
from ...costo.bits import (SEGUNDOS_POR_ANIO, es_primo_contado, mochila_contada, tamaño_en_bits, tiempo_division_de_prueba)
from ...costo.crecimiento import COSTOS_CLASICOS, tabla_hardware
from ...nucleo.contador import PresupuestoAgotado
from ..nucleo_api import Contexto, Param, ParametroInvalido, Params, comprobacion, endpoint, param_presupuesto

TEMA = "tema1"
CAP = "Operaciones, bits y modelo de costo"



@endpoint("t1_primalidad", TEMA, CAP, "Primalidad por división de prueba y tamaño en bits",
          "Cuenta las divisiones de es_primo_contado para varios n y muestra que el costo es ~2^(bits/2): "
          "lineal en el valor pero exponencial en el tamaño de la entrada.",
          [Param("valores", "lista", [97, 10007, 1000003, 100000007, 1000000007], 0, 10**12, elemento="int", min_items=1,
                 max_items=12, etiqueta="Valores a probar"),
           Param("bits", "lista", [16, 32, 64, 128, 256], 1, 1000, elemento="int", min_items=1, max_items=12,
                 etiqueta="Tamaños en bits (tabla de tiempo)"),
           Param("ops_por_segundo", "float", 1e9, 1.0, 1e18, etiqueta="Operaciones por segundo"),
           param_presupuesto(2_000_000)],
          cuenta_operaciones=True)

def t1_primalidad(p: Params, ctx: Contexto) -> dict:
    cont = ctx.contador(p.presupuesto)
    filas = []
    for n in p.valores:
        antes = cont.total
        try:
            primo = es_primo_contado(n, cont)
            agotado = False
        except PresupuestoAgotado:
            primo, agotado = None, True
            ctx.advertir("El presupuesto se agotó: los valores restantes no se probaron.")
        b = tamaño_en_bits(n)
        filas.append({"n": n, "bits": b, "es_primo": primo, "divisiones": cont.total - antes, "agotado": agotado,
                      "divisiones_si_primo": max(0, math.isqrt(n) - 1), "dos_a_bits_medios": 2.0 ** (b / 2)})
        if agotado:
            break
    tabla = []
    for b in p.bits:
        seg = tiempo_division_de_prueba(b, p.ops_por_segundo)
        tabla.append({"bits": b, "divisiones": 2 ** (b // 2), "segundos": seg, "anios": seg / SEGUNDOS_POR_ANIO})
    return {"filas": filas, "tabla_tiempo": tabla}


@comprobacion("t1_primalidad", "para cada primo, divisiones == floor(sqrt n) - 1, y 64 bits cuestan ~4,3 s a 10^9 ops/s")
def _c_primalidad(r: dict) -> bool:
    ok = all(f["divisiones"] == f["divisiones_si_primo"] for f in r["datos"]["filas"] if f["es_primo"])
    t64 = next(t for t in r["datos"]["tabla_tiempo"] if t["bits"] == 64)
    return ok and abs(t64["segundos"] - 2**32 / 1e9) < 1e-9



def _validar_mochila(p: Params) -> None:
    if len(p.pesos) != len(p.valores):
        raise ParametroInvalido("'pesos' y 'valores' deben tener la misma longitud.", "valores")


@endpoint("t1_mochila_bits", TEMA, CAP, "Mochila pseudopolinomial",
          "Resuelve la mochila 0/1 por programación dinámica con distintas capacidades: las celdas crecen con el valor de C, "
          "es decir, exponencialmente en su tamaño en bits.",
          [Param("pesos", "lista", [3, 4, 5, 9, 4], 1, 1000, elemento="int", min_items=1, max_items=30, etiqueta="Pesos"),
           Param("valores", "lista", [3, 4, 4, 10, 4], 0, 1000, elemento="int", min_items=1, max_items=30, etiqueta="Valores"),
           Param("capacidades", "lista", [10, 100, 1000, 10000], 0, 100_000, elemento="int", min_items=1, max_items=8,
                 etiqueta="Capacidades"),
           param_presupuesto(2_000_000)],
          cuenta_operaciones=True, validar=_validar_mochila)
def t1_mochila_bits(p: Params, ctx: Contexto) -> dict:
    cont = ctx.contador(p.presupuesto)
    filas = []
    for cap in p.capacidades:
        antes = cont.total
        try:
            optimo, agotado = mochila_contada(list(p.pesos), list(p.valores), cap, cont), False
        except PresupuestoAgotado:
            optimo, agotado = None, True
            ctx.advertir("El presupuesto se agotó: las capacidades restantes no se resolvieron.")
        filas.append({"capacidad": cap, "bits_capacidad": tamaño_en_bits(cap), "valor_optimo": optimo,
                      "celdas": cont.total - antes, "celdas_esperadas": len(p.pesos) * (cap + 1), "agotado": agotado})
        if agotado:
            break
    return {"n_objetos": len(p.pesos), "filas": filas,
            "bits_entrada": sum(tamaño_en_bits(x) for x in (*p.pesos, *p.valores))}


@comprobacion("t1_mochila_bits", "celdas == n*(C+1) y el óptimo de la instancia por defecto con C=10 es 10")
def _c_mochila(r: dict) -> bool:
    f = r["datos"]["filas"]
    return all(x["celdas"] == x["celdas_esperadas"] for x in f) and f[0]["valor_optimo"] == 10



def _fib_valor(n: int, f: int) -> dict:
    return {"valor": f} if n <= 78 else {"digitos": len(str(f))}


@endpoint("t1_aritmetica", TEMA, CAP, "Costo uniforme frente a costo en bits",
          "Cuadrados repetidos y Fibonacci: con costo uniforme parecen k o n operaciones, pero con costo en bits "
          "(los números crecen) el costo real es mucho mayor.",
          [Param("k_max", "int", 8, 1, 16, etiqueta="Cuadrados repetidos (k máx.)"),
           Param("fibonacci", "lista", [10, 50, 100, 500, 1000], 0, 5000, elemento="int", min_items=1, max_items=10,
                 etiqueta="Índices de Fibonacci")],
          cuenta_operaciones=True)
def t1_aritmetica(p: Params, ctx: Contexto) -> dict:
    cuadrados = []
    for k in range(1, p.k_max + 1):
        cont = ctx.contador()
        x = cuadrados_repetidos(k, cont)
        cuadrados.append({"k": k, "operaciones_uniformes": cont.por_categoria["mult_unitaria"],
                          "costo_en_bits": cont.por_categoria["bits"], "bits_resultado": tamaño_en_bits(x)})
    fib = []
    for n in p.fibonacci:
        cont = ctx.contador()
        f = fibonacci_contado(n, cont)
        fib.append({"n": n, "operaciones_uniformes": cont.por_categoria.get("suma", 0),
                    "costo_en_bits": cont.por_categoria.get("bits", 0), "bits_resultado": tamaño_en_bits(f), **_fib_valor(n, f)})
    return {"cuadrados_repetidos": cuadrados, "fibonacci": fib}


@comprobacion("t1_aritmetica", "operaciones uniformes == k (o n) y el costo en bits las supera con creces")
def _c_aritmetica(r: dict) -> bool:
    c, f = r["datos"]["cuadrados_repetidos"], r["datos"]["fibonacci"]
    return (all(x["operaciones_uniformes"] == x["k"] for x in c) and c[-1]["costo_en_bits"] > 100 * c[-1]["operaciones_uniformes"]
            and all(x["operaciones_uniformes"] == x["n"] for x in f) and f[0]["valor"] == 55)


@endpoint("t1_suma_contada", TEMA, CAP, "Contar operaciones de una suma",
          "Cuenta, por categoría, las operaciones elementales de sumar un arreglo y ajusta T(n) = a·n + b; "
          "agrupar operaciones cambia las constantes, no el orden.",
          [Param("tamanos", "lista", [10, 100, 1000, 10000], 1, 100_000, elemento="int", min_items=2, max_items=10,
                 etiqueta="Tamaños n"),
           Param("fusionar", "bool", False, etiqueta="Fusionar acceso y suma", ayuda="Cuenta acceso+suma como una sola operación.")],
          cuenta_operaciones=True)

def t1_suma_contada(p: Params, ctx: Contexto) -> dict:
    filas = []
    for n in p.tamanos:
        cont = ctx.contador()
        total = suma_contada([float(i) for i in range(n)], cont, p.fusionar)
        filas.append({"n": n, "operaciones": cont.total, "por_categoria": dict(cont.por_categoria),
                      "suma": total, "por_elemento": cont.total / n})
        
    a, b = filas[0], filas[-1]
    pendiente = (b["operaciones"] - a["operaciones"]) / (b["n"] - a["n"]) if b["n"] != a["n"] else None
    return {"filas": filas, "ajuste": {"a": pendiente, "b": a["operaciones"] - pendiente * a["n"] if pendiente is not None else None}}


@comprobacion("t1_suma_contada", "T(n) = 5n + 3 exacto (a=5, b=3) y la suma es correcta")
def _c_suma(r: dict) -> bool:
    d = r["datos"]
    return d["ajuste"] == {"a": 5.0, "b": 3.0} and all(f["suma"] == f["n"] * (f["n"] - 1) / 2 for f in d["filas"])



@endpoint("t1_hardware", TEMA, CAP, "Tabla de hardware: mayor n por clase de costo",
          "Cuál es el mayor n que se resuelve en un tiempo dado según la clase de costo y qué gana un hardware 10 o 1000 veces más rápido.",
          [Param("costos", "lista", list(COSTOS_CLASICOS), elemento="str", opciones=tuple(COSTOS_CLASICOS), min_items=1,
                 max_items=len(COSTOS_CLASICOS), etiqueta="Clases de costo"),
           Param("ops_por_segundo", "float", 1e9, 1.0, 1e18, etiqueta="Operaciones por segundo"),
           Param("segundos", "float", 3600.0, 1.0, 1e9, etiqueta="Tiempo disponible (s)"),
           Param("factores", "lista", [1, 10, 1000], 1, 10**9, elemento="int", min_items=1, max_items=6,
                 etiqueta="Factores de aceleración")])

def t1_hardware(p: Params, ctx: Contexto) -> dict:
    tabla = tabla_hardware({k: COSTOS_CLASICOS[k] for k in p.costos}, p.ops_por_segundo, p.segundos, tuple(p.factores))
    filas = [{"costo": k, "mayor_n": v, "ganancia": [x / v[0] if v[0] else None for x in v]} for k, v in tabla.items()]
    return {"factores": list(p.factores), "presupuesto_base": p.ops_por_segundo * p.segundos, "filas": filas}


@comprobacion("t1_hardware", "con 1000x de hardware, n^2 gana ~31x pero 2^n solo suma ~10")
def _c_hw(r: dict) -> bool:
    f = {x["costo"]: x["mayor_n"] for x in r["datos"]["filas"]}
    return 30 < f["n^2"][2] / f["n^2"][0] < 33 and 9 <= f["2^n"][2] - f["2^n"][0] <= 10
