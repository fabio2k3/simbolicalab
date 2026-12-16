from __future__ import annotations

import random
from typing import Any, Mapping, Sequence

from ...conjuntos import (contraejemplo_de_la_poda, datos_desde_expresion, kepler_real, kepler_sintetico, oscilador_sintetico)
from ...rs.expresion import Expr, evaluar, Const, tamano
from ...rs import Datos, Gramatica
from ...rs.error import METRICAS
from .. import expresiones
from ..nucleo_api import LIMITES, ParametroInvalido, Param

import dataclasses

from ...nucleo.mapa import garantia_efectiva, id_de
from ...nucleo.garantia import garantia_de
from ...solvers import solvers_por_tecnica
from ...solvers.catalogo import crear_solvers

CONJUNTOS_BASICOS = ("kepler_real", "kepler_sintetico", "oscilador", "contraejemplo_poda")
CONJUNTOS_TODOS = CONJUNTOS_BASICOS + ("ley_construida", "personalizado")


def _g(p: Mapping[str, Any], clave: str, defecto: Any) -> Any:
    v = p.get(clave)
    return defecto if v is None else v


def params_conjunto(completo: bool = False) -> list[Param]:
    base = [
        Param("conjunto", "enum", "kepler_real", opciones=CONJUNTOS_TODOS if completo else CONJUNTOS_BASICOS,
              etiqueta="Conjunto de datos",
              ayuda="kepler_real ignora n, ruido y semilla; los sintéticos los usan."),
        Param("n", "int", 30, 2, 2000, etiqueta="Número de puntos", ayuda="Puntos del conjunto sintético."),
        Param("ruido", "float", 0.02, 0.0, 1.0, etiqueta="Ruido relativo",
              ayuda="Desviación relativa del ruido gaussiano multiplicativo (0.02 = 2 %)."),
        Param("semilla", "int", 0, 0, 2**31 - 1, etiqueta="Semilla", ayuda="Semilla del ruido."),
    ]

    if not completo:
        return base
    
    return base + [
        Param("amplitud", "float", 2.0, 0.01, 1000.0, etiqueta="Amplitud (oscilador)"),
        Param("frecuencia", "float", 0.5, 0.001, 100.0, etiqueta="Frecuencia (oscilador)", ayuda="En ciclos por unidad de t."),
        Param("paso", "float", 0.1, 0.0001, 10.0, etiqueta="Paso de tiempo (oscilador)"),
        Param("amortiguamiento", "float", 0.0, 0.0, 10.0, etiqueta="Amortiguamiento (oscilador)"),
        Param("expresion", "expr", "2 * x + sqrt(x)", etiqueta="Ley (ley_construida)",
              ayuda="Fórmula con la gramática del paquete: + - * /, sqrt, log, exp, neg, sin, cos."),
        Param("variable", "str", "x", max_largo=8, etiqueta="Variable de la ley", ayuda="Nombre de la variable independiente."),
        Param("x_min", "float", 1.0, -1e6, 1e6, etiqueta="x mínimo (ley_construida)"),
        Param("x_max", "float", 10.0, -1e6, 1e6, etiqueta="x máximo (ley_construida)"),
        Param("puntos", "csv", None, opcional=True, min_items=2, max_items=LIMITES["max_puntos"],
              etiqueta="Puntos (personalizado)", ayuda="CSV 'x,y' por línea o lista de pares [x, y]."),
        Param("nombre_x", "str", "x", max_largo=8, etiqueta="Nombre de x (personalizado)"),
    ]


def params_gramatica() -> list[Param]:
    return [
        Param("constantes", "lista", [1.0, 2.0], -1000, 1000, elemento="float", max_items=8,
              etiqueta="Constantes", ayuda="Constantes que la gramática puede usar como hojas."),
        Param("unarios", "lista", ["sqrt"], elemento="str", opciones=expresiones.UNARIOS, max_items=6,
              etiqueta="Operadores unarios"),
        Param("binarios", "lista", list(expresiones.BINARIOS), elemento="str", opciones=expresiones.BINARIOS,
              max_items=4, etiqueta="Operadores binarios"),
    ]


def param_metrica() -> Param:
    return Param("metrica", "enum", "ecm", opciones=tuple(METRICAS), etiqueta="Métrica de error", ayuda="ecm = error cuadrático medio; relativo no admite y = 0.")


def datos_de(p: Mapping[str, Any]) -> Datos:
    c = _g(p, "conjunto", "kepler_real")
    n, ruido, semilla = _g(p, "n", 30), _g(p, "ruido", 0.02), _g(p, "semilla", 0)
    if c == "kepler_real":
        return kepler_real()
    
    if c == "kepler_sintetico":
        return kepler_sintetico(n, ruido, semilla)
    
    if c == "oscilador":
        return oscilador_sintetico(n=_g(p, "n", 128) if p.get("n") is not None else 128, ruido=ruido, semilla=semilla,
                                   amplitud=_g(p, "amplitud", 2.0), frecuencia=_g(p, "frecuencia", 0.5),
                                   paso=_g(p, "paso", 0.1), amortiguamiento=_g(p, "amortiguamiento", 0.0))
    
    if c == "contraejemplo_poda":
        return contraejemplo_de_la_poda()
    
    if c == "ley_construida":
        e: Expr = p["expresion"]
        var = _g(p, "variable", "x")
        extra = expresiones.variables_de(e) - {var}
        if extra:
            raise ParametroInvalido(f"El parámetro 'expresion' usa variables {sorted(extra)} distintas de '{var}'.", "expresion")
        a, b = float(_g(p, "x_min", 1.0)), float(_g(p, "x_max", 10.0))
        if not a < b:
            raise ParametroInvalido("El parámetro 'x_max' debe ser mayor que 'x_min'.", "x_max")
        xs = [a + (b - a) * i / (n - 1) for i in range(n)]
        d = datos_desde_expresion(e, xs, var)
        if ruido > 0:
            rng = random.Random(semilla)
            d = Datos(xs=d.xs, ys=tuple(y * (1.0 + rng.gauss(0.0, ruido)) for y in d.ys), nombre_x=d.nombre_x,
                      nombre=f"{d.nombre} (ruido={ruido:g}, semilla={semilla})", ley_oculta=d.ley_oculta)
        return d
    
    if c == "personalizado":
        pares = p.get("puntos")
        if not pares:
            raise ParametroInvalido("El conjunto 'personalizado' necesita el parámetro 'puntos'.", "puntos")
        return Datos(xs=tuple(x for x, _ in pares), ys=tuple(y for _, y in pares),
                     nombre_x=_g(p, "nombre_x", "x"), nombre="Datos del usuario")
    raise ParametroInvalido(f"Conjunto desconocido {c!r}.", "conjunto")


def gramatica_de(p: Mapping[str, Any], datos: Datos) -> Gramatica:
    return Gramatica(variables=(datos.nombre_x,), constants=tuple(_g(p, "constantes", (1.0, 2.0))),
                     unarios=tuple(_g(p, "unarios", ("sqrt",))), binarios=tuple(_g(p, "binarios", ("+", "-", "*", "/"))))


def info_datos(d: Datos) -> dict[str, Any]:
    return {"nombre": d.nombre, "nombre_x": d.nombre_x, "ley_oculta": d.ley_oculta, "n": len(d)}


def puntos_de(d: Datos) -> list[dict[str, float]]:
    return [{"x": x, "y": y} for x, y in d]


def malla(a: float, b: float, n: int = 200) -> list[float]:
    if a == b or n < 2:
        return [a]
    return [a + (b - a) * i / (n - 1) for i in range(n)]


def curva_de(e: Expr, d: Datos, n: int = 200) -> list[dict[str, float]]:
    return [{"x": x, "y": evaluar(e, {d.nombre_x: x})} for x in malla(min(d.xs), max(d.xs), n)]


def residuos_de(e: Expr, d: Datos) -> list[dict[str, float]]:
    salida = []
    for x, y in d:
        pred = evaluar(e, {d.nombre_x: x})
        salida.append({"x": x, "y": y - pred, "observado": y, "predicho": pred})
    return salida


def parsear_formula(texto: str, d: Datos) -> Expr:
    return expresiones.parsear(texto, (d.nombre_x,))

def param_variable(defecto: str = "x") -> Param:
    return Param("variable", "enum", defecto, opciones=("x", "t", "a", "n"), etiqueta="Variable",
                 ayuda="Nombre de la variable independiente de la gramática.")


def gramatica_con_variable(p: Mapping[str, Any]) -> Gramatica:
    return Gramatica(variables=(_g(p, "variable", "x"),), constants=tuple(_g(p, "constantes", (1.0, 2.0))),
                     unarios=tuple(_g(p, "unarios", ("sqrt",))), binarios=tuple(_g(p, "binarios", ("+", "-", "*", "/"))))


def info_gramatica(g: Gramatica) -> dict[str, Any]:
    return {"variables": list(g.variables), "constantes": list(g.constants), "unarios": list(g.unarios),
            "binarios": list(g.binarios), "terminales": g.n_terminales}


def expr_de(resultado_expresion: Any) -> Expr | None:
    if resultado_expresion is None or isinstance(resultado_expresion, (Const, Expr.__args__)):
        return resultado_expresion
    return Const(float(resultado_expresion))


def resumen_resultado(res: Any, d: Datos, con_series: bool = True) -> dict[str, Any]:
    e = expr_de(res.expresion)
    salida: dict[str, Any] = {"formula": e, "tamano": tamano(e) if e is not None else None, "error": res.error,
                              "operaciones": res.operaciones, "agotado": res.agotado, "detalle": res.detalle}
    if con_series and e is not None:
        salida.update(arbol=expresiones.arbol_de(e), curva=curva_de(e, d), residuos=residuos_de(e, d))
    return salida

def con_defecto(params: Sequence[Param], **defectos: Any) -> list[Param]:
    nombres = {p.nombre for p in params}
    desconocidos = set(defectos) - nombres
    if desconocidos:
        raise ValueError(f"parámetros inexistentes: {sorted(desconocidos)}")
    return [dataclasses.replace(p, defecto=defectos[p.nombre]) if p.nombre in defectos else p for p in params]


def con_maximo(params: Sequence[Param], **maximos: Any) -> list[Param]:
    nombres = {p.nombre for p in params}
    if set(maximos) - nombres:
        raise ValueError(f"parámetros inexistentes: {sorted(set(maximos) - nombres)}")
    return [dataclasses.replace(p, maximo=maximos[p.nombre]) if p.nombre in maximos else p for p in params]


MAX_TRABAJO_EXACTO = 20_000_000 
SOLVERS_IDS = ("media", "fuerza_bruta", "dp", "greedy", "espectral", "combinado", "bb", "recocido", "genetico", "aleatorio")

def params_solvers() -> list[Param]:
    return [
        Param("max_tam", "int", 4, 1, 6, etiqueta="Tamaño máximo de la fórmula"),
        Param("k", "int", 2, 1, 5, etiqueta="Términos k (goloso y branch and bound)"),
        Param("m_frecuencias", "int", 2, 1, 4, etiqueta="Frecuencias (espectral y combinado)"),
        Param("k_max", "int", 5, 1, 6, etiqueta="Términos máximos del combinado"),
        Param("pasos", "int", 2000, 1, 20_000, etiqueta="Pasos (recocido y aleatorio)"),
        Param("poblacion", "int", 30, 2, 100, etiqueta="Población (genético)"),
        Param("generaciones", "int", 30, 1, 100, etiqueta="Generaciones (genético)"),
        Param("semilla_busqueda", "int", 0, 0, 2**31 - 1, etiqueta="Semilla de los solvers aleatorios", ayuda="La semilla del conjunto de datos es 'semilla'."),
    ]

def construir_solvers(p: Mapping[str, Any]) -> dict[str, Any]:
    d = solvers_por_tecnica(p["max_tam"], p["k"], p["m_frecuencias"], p["k_max"])
    d.update(crear_solvers(p["max_tam"], p["k"], p["pasos"], p["poblacion"], p["generaciones"], p["semilla_busqueda"]))
    return d

def garantia_del_resultado(id_solver: str, solver: Any, res: Any) -> str | None:
    g = garantia_de(res)
    if g is None:
        clave = id_de(id_solver) or id_de(getattr(solver, "nombre", ""))
        g = garantia_efectiva(clave, res.agotado, solver) if clave is not None else None
    return None if g is None else g.value

def parsear_salida(texto: str | None, d: Datos) -> Expr | None:
    if texto is None:
        return None
    
    try:
        return expresiones.parsear(texto, (d.nombre_x,), max_nodos=2000, max_largo=20_000)
    except expresiones.ErrorSintaxis:
        return None