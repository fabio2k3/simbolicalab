from __future__ import annotations

import math
import random
from typing import Any

from ...costo.turing import incrementar_k_veces
from ...estructuras.arreglo_dinamico import ArregloDinamico
from ...estructuras.clases_formulas import clases_por_conmutatividad, reduccion_por_simetria
from ...estructuras.contador_binario import analizar_incrementos
from ...estructuras.splay import ArbolSplay, verificar_lema_de_acceso
from ...estructuras.union_find import UnionFind
from ...nucleo.amortizado import LibroAmortizado
from ...rs import contar_por_size, enumerar
from ...rs.expresion import tamano
from ..nucleo_api import Contexto, Param, Params, comprobacion, endpoint, param_semilla
from . import comunes as c

TEMA = "tema1"
CAP = "Análisis amortizado y estructuras"


@endpoint("t1_contador_binario", TEMA, CAP, "Contador binario: método del potencial",
          "k incrementos de un contador binario con la máquina de Turing: costo real por incremento, costo amortizado "
          "(real + Δ potencial, con Φ = 2·#unos) y comprobación de la suma telescópica.",
          [Param("k", "int", 64, 1, 5000, etiqueta="Incrementos k")], cuenta_operaciones=True)

def t1_contador_binario(p: Params, ctx: Contexto) -> dict:
    libro = analizar_incrementos(p.k)
    total_ejecucion = incrementar_k_veces(p.k, ctx.contador())  # misma ejecución, pasos contados en el Contador
    phi, serie = libro.potencial_inicial, []
    for i, (real, amort) in enumerate(zip(libro.costos_reales, libro.costos_amortizados), 1):
        phi += amort - real  # el potencial se deduce de la definición amortizado = real + Φ_i − Φ_(i-1)
        serie.append({"i": i, "real": real, "amortizado": amort, "potencial": phi})
    return {"k": p.k, "serie": serie, "total_real": libro.total_real, "total_amortizado": libro.total_amortizado,
            "max_real": libro.max_real, "max_amortizado": libro.max_amortizado, "potencial_final": libro.potencial,
            "suma_valida": libro.suma_valida(), "residuo_telescopio": libro.residuo_del_telescopio(),
            "pasos_de_la_ejecucion": total_ejecucion, "cota_total_4k": 4 * p.k}


@comprobacion("t1_contador_binario", "suma_valida; total real ≤ total amortizado = 4k; máximo real ~ log2 k; telescopio exacto")
def _c_cb(r: dict) -> bool:
    d = r["datos"]
    return (d["suma_valida"] and d["total_real"] <= d["total_amortizado"] == d["cota_total_4k"] and d["residuo_telescopio"] == 0
            and d["total_real"] == d["pasos_de_la_ejecucion"] and d["max_real"] <= 2 * math.log2(d["k"]) + 4)


def _correr_arreglo(factor: float, reduccion: str, patron: str, n: int, ctx: Contexto) -> dict[str, Any]:
    libro = LibroAmortizado()
    a = ArregloDinamico(factor, reduccion, ctx.contador(), libro)
    serie: list[dict[str, Any]] = []

    def anotar(op: str) -> None:
        serie.append({"i": len(serie) + 1, "op": op, "tamano": len(a), "capacidad": a.capacidad,
                      "real": libro.costos_reales[-1], "amortizado": libro.costos_amortizados[-1], "potencial": a.potencial()})

    ops = 0
    while ops < n:
        antes = a.capacidad
        a.append(ops)
        ops += 1
        anotar("append")
        if patron == "oscilar_en_frontera" and ops >= n // 2 and a.capacidad > antes:
            break
    if patron == "oscilar_en_frontera":
        while ops < n:
            a.pop()
            ops += 1
            anotar("pop")
            if ops < n:
                a.append(ops)
                ops += 1
                anotar("append")
    return {"reduccion": reduccion, "serie": serie, "operaciones": ops, "total_real": libro.total_real,
            "promedio_real": libro.total_real / max(ops, 1), "max_real": libro.max_real,
            "total_amortizado": libro.total_amortizado, "max_amortizado": libro.max_amortizado,
            "suma_valida": libro.suma_valida(), "credito_final": a.credito(), "capacidad_final": a.capacidad}


@endpoint("t1_arreglo_dinamico", TEMA, CAP, "Arreglo dinámico: crecer y encoger",
          "Compara las políticas de reducción (nunca, cuarto, mitad) con el patrón elegido: oscilar en la frontera hace que 'mitad' "
          "copie en cada operación, mientras 'cuarto' sigue siendo O(1) amortizado.",
          [Param("factor", "float", 2.0, 1.1, 8.0, etiqueta="Factor de crecimiento"),
           Param("patron", "enum", "oscilar_en_frontera", opciones=("solo_append", "oscilar_en_frontera"), etiqueta="Patrón de operaciones"),
           Param("operaciones", "int", 200, 2, 3000, etiqueta="Número de operaciones"),
           Param("reducciones", "lista", ["nunca", "cuarto", "mitad"], elemento="str", opciones=("nunca", "cuarto", "mitad"),
                 min_items=1, max_items=3, etiqueta="Políticas de reducción")],
          cuenta_operaciones=True)
def t1_arreglo_dinamico(p: Params, ctx: Contexto) -> dict:
    return {"factor": p.factor, "patron": p.patron,
            "configuraciones": [_correr_arreglo(p.factor, r, p.patron, p.operaciones, ctx) for r in dict.fromkeys(p.reducciones)]}


@comprobacion("t1_arreglo_dinamico", "oscilando en la frontera, 'mitad' cuesta >5x más que 'cuarto'; 'cuarto' mantiene el costo amortizado acotado")
def _c_ad(r: dict) -> bool:
    cf = {x["reduccion"]: x for x in r["datos"]["configuraciones"]}
    return (cf["mitad"]["total_real"] > 5 * cf["cuarto"]["total_real"] and cf["cuarto"]["suma_valida"]
            and cf["cuarto"]["max_amortizado"] <= 6 and cf["cuarto"]["promedio_real"] < 6)



def _aplanar(arbol: ArbolSplay) -> dict[str, Any]:
    nodos, pila = [], ([arbol.raiz] if arbol.raiz is not None else [])
    while pila:
        x = pila.pop()
        nodos.append({"clave": x.clave, "izq": x.izq.clave if x.izq else None, "der": x.der.clave if x.der else None})
        pila.extend(h for h in (x.izq, x.der) if h is not None)
    return {"raiz": arbol.raiz.clave if arbol.raiz is not None else None, "nodos": nodos}


def _claves_de_acceso(patron: str, n: int, accesos: int, rng: random.Random) -> list[int]:
    if patron == "secuencial":
        return [i % n for i in range(accesos)]
    if patron == "aleatorio":
        return [rng.randrange(n) for _ in range(accesos)]
    calientes = list(range(min(5, n)))
    return [rng.choice(calientes) if rng.random() < 0.9 else rng.randrange(n) for _ in range(accesos)]


@endpoint("t1_splay", TEMA, CAP, "Árbol splay frente a mover-a-la-raíz",
          "Inserta las claves en orden creciente (árbol degenerado) y las accede con un patrón: el splay amortiza a O(log n) y cumple el "
          "lema de acceso; mover-a-la-raíz puede costar O(n) por acceso.",
          [Param("n_claves", "int", 63, 2, 200, etiqueta="Número de claves"),
           Param("accesos", "int", 300, 1, 1500, etiqueta="Número de accesos"),
           Param("patron", "enum", "secuencial", opciones=("secuencial", "aleatorio", "calientes"), etiqueta="Patrón de acceso",
                 ayuda="calientes: el 90 % de los accesos van a 5 claves."),
           param_semilla()],
          cuenta_operaciones=True)

def t1_splay(p: Params, ctx: Contexto) -> dict:
    rng = random.Random(p.semilla)
    secuencia = _claves_de_acceso(p.patron, p.n_claves, p.accesos, rng)
    heuristicas = []
    for h in ("splay", "raiz"):
        arbol = ArbolSplay(h, ctx.contador())
        for k in range(p.n_claves):
            arbol.insertar(k)
        inicial = _aplanar(arbol)
        serie = []
        for i, k in enumerate(secuencia, 1):
            a = arbol.acceso_instrumentado(k)
            serie.append({"i": i, "clave": k, "rotaciones": a["rotaciones"], "costo": a["costo"],
                          "amortizado": a["costo"] + a["phi_despues"] - a["phi_antes"], "potencial": a["phi_despues"]})
        arbol.verificar()
        costos = [s["costo"] for s in serie]
        heuristicas.append({"heuristica": h, "serie": serie, "total_costo": sum(costos), "promedio_costo": sum(costos) / len(costos),
                            "max_costo": max(costos), "altura_final": arbol.altura(), "potencial_final": arbol.potencial(),
                            "arbol_inicial": inicial, "arbol_final": _aplanar(arbol)})
    replica = ArbolSplay("splay", ctx.contador())
    for k in range(p.n_claves):
        replica.insertar(k)
    violaciones = verificar_lema_de_acceso(replica, secuencia)
    return {"n_claves": p.n_claves, "accesos": p.accesos, "patron": p.patron, "heuristicas": heuristicas,
            "lema_de_acceso": {"violaciones": violaciones, "cumple": not violaciones,
                               "cota": "amortizado <= 3·(log2 n − rango(x)) + 1"},
            "log2_n": math.log2(p.n_claves)}


@comprobacion("t1_splay", "el splay cumple el lema de acceso; con acceso secuencial, mover-a-la-raíz cuesta mucho más")
def _c_splay(r: dict) -> bool:
    d = r["datos"]
    h = {x["heuristica"]: x for x in d["heuristicas"]}
    return d["lema_de_acceso"]["cumple"] and h["raiz"]["total_costo"] > 5 * h["splay"]["total_costo"]


CONFIGURACIONES_UF = [
    ("ingenuo", "Ingenuo (sin rango ni compresión)", dict(por_rango=False, compresion=False)),
    ("solo_rango", "Solo unión por rango", dict(por_rango=True, compresion=False)),
    ("solo_compresion", "Solo compresión de caminos", dict(por_rango=False, compresion=True)),
    ("rango_y_compresion", "Rango + compresión", dict(por_rango=True, compresion=True)),
    ("sin_rango_en_empate", "Rango + compresión, sin sumar rango en empates (defectuoso)",
     dict(por_rango=True, compresion=True, rango_en_empate=False)),
]


@endpoint("t1_union_find", TEMA, CAP, "Union-Find en cinco configuraciones",
          "Ejecuta la misma secuencia de uniones y búsquedas en las cinco configuraciones y mide pasos por operación, altura "
          "y las propiedades P1-P3 del rango. Todas dan la misma partición; solo cambia el costo.",
          [Param("n", "int", 500, 2, 2000, etiqueta="Elementos n"),
           Param("patron", "enum", "cadena", opciones=("cadena", "aleatorio"), etiqueta="Patrón",
                 ayuda="cadena: uniones adversarias que alargan el árbol y luego búsquedas del elemento más profundo."),
           Param("consultas", "int", 500, 0, 2000, etiqueta="Búsquedas tras las uniones"), param_semilla()],
          cuenta_operaciones=True)
def t1_union_find(p: Params, ctx: Contexto) -> dict:
    rng = random.Random(p.semilla)
    if p.patron == "cadena":
        ops = [("union", i + 1, i) for i in range(p.n - 1)] + [("find", 0, None)] * p.consultas
    else:
        ops = [("union", rng.randrange(p.n), rng.randrange(p.n)) for _ in range(p.n - 1)]
        ops += [("find", rng.randrange(p.n), None) for _ in range(p.consultas)]
    resultados = []
    for id_, nombre, cfg in CONFIGURACIONES_UF:
        cont = ctx.contador()
        uf = UnionFind(p.n, contador=cont, **cfg)
        pasos, u_pasos, f_pasos = [], 0, 0
        for op, a, b in ops:
            antes = cont.total
            uf.union(a, b) if op == "union" else uf.find(a)
            dp = cont.total - antes
            pasos.append(dp)
            if op == "union":
                u_pasos += dp
            else:
                f_pasos += dp
        try:
            uf.verificar_propiedades()
            ok, violada = True, None
        except AssertionError as e:
            ok, violada = False, str(e)
        resultados.append({"id": id_, "nombre": nombre, "pasos_totales": cont.total, "pasos_uniones": u_pasos, "pasos_busquedas": f_pasos,
                           "max_pasos_operacion": max(pasos, default=0), "altura_maxima": uf.altura_maxima(), "conjuntos": uf.conjuntos,
                           "propiedades_ok": ok, "propiedad_violada": violada, "pasos_por_operacion": pasos})
    return {"n": p.n, "patron": p.patron, "operaciones": len(ops), "log2_n": math.log2(p.n), "configuraciones": resultados}


@comprobacion("t1_union_find", "misma partición en las 5 configuraciones; rango+compresión es la más barata; P1-P3 solo valen con rango bien llevado")
def _c_uf(r: dict) -> bool:
    cf = {x["id"]: x for x in r["datos"]["configuraciones"]}
    return (len({x["conjuntos"] for x in cf.values()}) == 1
            and cf["rango_y_compresion"]["pasos_totales"] == min(x["pasos_totales"] for x in cf.values())
            and cf["ingenuo"]["pasos_totales"] > 20 * cf["rango_y_compresion"]["pasos_totales"]
            and cf["solo_rango"]["propiedades_ok"] and cf["rango_y_compresion"]["propiedades_ok"]
            and not cf["ingenuo"]["propiedades_ok"] and not cf["sin_rango_en_empate"]["propiedades_ok"]
            and cf["solo_rango"]["altura_maxima"] <= r["datos"]["log2_n"])



@endpoint("t1_simetrias", TEMA, CAP, "Simetrías por conmutatividad (Union-Find)",
          "Agrupa en clases las fórmulas equivalentes por conmutatividad de + y * usando Union-Find y mide cuánto se reduce el espacio.",
          [c.param_variable(), *c.params_gramatica(), Param("max_tam", "int", 4, 1, 6, etiqueta="Tamaño máximo"),
           Param("max_ejemplos", "int", 10, 0, 50, etiqueta="Clases de ejemplo")],
          cuenta_operaciones=True)
def t1_simetrias(p: Params, ctx: Contexto) -> dict:
    g = c.gramatica_con_variable(p)
    formulas = list(enumerar(g, p.max_tam, ctx.contador()))
    total, clases = reduccion_por_simetria(formulas)
    uf = clases_por_conmutatividad(formulas, ctx.contador())
    grupos = uf.clases()
    por_tam: dict[int, list[int]] = {}
    for miembros in grupos.values():
        s = tamano(formulas[miembros[0]])
        por_tam.setdefault(s, [0, 0])
        por_tam[s][0] += len(miembros)
        por_tam[s][1] += 1
    ejemplos = [[formulas[i] for i in m[:4]] for m in grupos.values() if len(m) > 1][:p.max_ejemplos]
    return {"gramatica": c.info_gramatica(g), "total": total, "clases": clases, "reduccion": total / clases,
            "por_tamano": [{"tamano": s, "formulas": v[0], "clases": v[1]} for s, v in sorted(por_tam.items())],
            "ejemplos": ejemplos, "pasos_union_find": ctx.costo()["por_categoria"].get("paso", 0)}


@comprobacion("t1_simetrias", "total == fórmulas enumeradas, clases < total y las clases coinciden con la cuenta por tamaño")
def _c_sim(r: dict) -> bool:
    d = r["datos"]
    from ...rs import Gramatica
    esperado = sum(contar_por_size(Gramatica(variables=("x",)), 4))
    return (d["total"] == esperado and d["clases"] < d["total"] and sum(f["clases"] for f in d["por_tamano"]) == d["clases"]
            and all(len(set(e)) == len(e) for e in d["ejemplos"]))
