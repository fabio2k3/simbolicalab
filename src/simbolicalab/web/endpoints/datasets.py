from __future__ import annotations

from typing import Any
from . import comunes
from .. import expresiones
from ...rs import evaluar
from ..nucleo_api import Contexto, Param, Params, comprobacion, endpoint, registrar_preset

TITULOS = {
    "kepler_real": ("Kepler real", "Semieje mayor (UA) y periodo (años) de los 8 planetas: T = a^1.5."),
    "kepler_sintetico": ("Kepler sintético", "Tercera ley de Kepler con ruido multiplicativo gaussiano."),
    "oscilador": ("Oscilador", "Señal senoidal muestreada en rejilla uniforme, con ruido; la entrada natural de la FFT."),
    "contraejemplo_poda": ("Contraejemplo de la poda", "y = sqrt(x + 1): la subexpresión x + 1 no sobrevive a la poda por tamaño."),
    "ley_construida": ("Ley construida", "Datos generados por una fórmula elegida por el usuario."),
}

DEFECTOS: dict[str, dict[str, Any]] = {
    "kepler_real": {},
    "kepler_sintetico": {"n": 30, "ruido": 0.02, "semilla": 0},
    "oscilador": {"n": 128, "ruido": 0.05, "semilla": 0, "amplitud": 2.0, "frecuencia": 0.5, "paso": 0.1,
                  "amortiguamiento": 0.0},
    "contraejemplo_poda": {},
    "ley_construida": {"n": 20, "ruido": 0.0, "semilla": 0, "x_min": 1.0, "x_max": 10.0, "variable": "x"},
}

_OPC = lambda nombre, tipo, minimo, maximo, etiqueta: Param(nombre, tipo, None, minimo, maximo, opcional=True, etiqueta=etiqueta)

PARAMS = [
    Param("conjunto", "enum", "todos", opciones=("todos", *TITULOS), etiqueta="Conjunto",
          ayuda="'todos' devuelve los cinco conjuntos con sus parámetros típicos."),
    _OPC("n", "int", 2, 2000, "Número de puntos"),
    _OPC("ruido", "float", 0.0, 1.0, "Ruido relativo"),
    Param("semilla", "int", 0, 0, 2**31 - 1, etiqueta="Semilla"),
    _OPC("amplitud", "float", 0.01, 1000.0, "Amplitud (oscilador)"),
    _OPC("frecuencia", "float", 0.001, 100.0, "Frecuencia (oscilador)"),
    _OPC("paso", "float", 0.0001, 10.0, "Paso (oscilador)"),
    _OPC("amortiguamiento", "float", 0.0, 10.0, "Amortiguamiento (oscilador)"),
    Param("expresion", "expr", "2 * x + sqrt(x)", etiqueta="Ley (ley_construida)"),
    Param("variable", "str", "x", max_largo=8, etiqueta="Variable (ley_construida)"),
    Param("x_min", "float", 1.0, -1e6, 1e6, etiqueta="x mínimo (ley_construida)"),
    Param("x_max", "float", 10.0, -1e6, 1e6, etiqueta="x máximo (ley_construida)"),
]


@endpoint("datasets", "auxiliar", "Conjuntos de datos", "Conjuntos de datos disponibles",
          "Lista los conjuntos (kepler_real, kepler_sintetico, oscilador, contraejemplo_poda, ley_construida) "
          "con sus puntos y la curva de su ley oculta.", PARAMS)
def datasets(p: Params, ctx: Contexto) -> dict:
    ids = list(TITULOS) if p.conjunto == "todos" else [p.conjunto]
    salida = []
    for i in ids:
        mapa: dict[str, Any] = {"conjunto": i, **DEFECTOS[i]}
        for k, v in p.items():
            if k in mapa and k != "conjunto" and v is not None and k != "semilla":
                mapa[k] = v
        if "semilla" in mapa:
            mapa["semilla"] = p.semilla
        if i == "ley_construida":
            mapa["expresion"] = p.expresion
        d = comunes.datos_de(mapa)
        try:
            ley = expresiones.parsear(d.ley_oculta, (d.nombre_x,)) if d.ley_oculta else None
            curva = comunes.curva_de(ley, d) if ley is not None else None
        except expresiones.ErrorSintaxis:
            curva = None
        usados = {k: (v if k != "expresion" else d.ley_oculta) for k, v in mapa.items() if k != "conjunto"}
        titulo, desc = TITULOS[i]
        salida.append({"id": i, "titulo": titulo, "descripcion": desc, **comunes.info_datos(d),
                       "parametros_usados": usados, "puntos": comunes.puntos_de(d), "curva_ley": curva})
    return {"conjuntos": salida}


@comprobacion("datasets", "kepler_real: 8 puntos y la ley a * sqrt(a) reproduce los datos (error < 1 %)")
def _c_kepler(resp: dict) -> bool:
    k = next(c for c in resp["datos"]["conjuntos"] if c["id"] == "kepler_real")
    ley = expresiones.parsear(k["ley_oculta"], (k["nombre_x"],))
    return k["n"] == 8 and all(abs(evaluar(ley, {"a": q["x"]}) - q["y"]) / q["y"] < 0.01 for q in k["puntos"])


@comprobacion("datasets", "oscilador: rejilla uniforme y 128 puntos")
def _c_oscilador(resp: dict) -> bool:
    o = next(c for c in resp["datos"]["conjuntos"] if c["id"] == "oscilador")
    xs = [q["x"] for q in o["puntos"]]
    pasos = [b - a for a, b in zip(xs, xs[1:])]
    return len(xs) == 128 and max(pasos) - min(pasos) < 1e-9


registrar_preset("kepler_real", "Kepler real", "Los 8 planetas reales: T = a^1.5.", {"conjunto": "kepler_real"})

registrar_preset("kepler_ruido_bajo", "Kepler con poco ruido", "30 puntos sintéticos con 2 % de ruido.",
                 {"conjunto": "kepler_sintetico", "n": 30, "ruido": 0.02, "semilla": 1})

registrar_preset("kepler_ruido_alto", "Kepler con mucho ruido", "30 puntos sintéticos con 15 % de ruido.",
                 {"conjunto": "kepler_sintetico", "n": 30, "ruido": 0.15, "semilla": 1})

registrar_preset("oscilador", "Oscilador", "Senoide de 128 puntos con 5 % de ruido, en rejilla uniforme.",
                 {"conjunto": "oscilador", "n": 128, "ruido": 0.05, "semilla": 0})

registrar_preset("oscilador_amortiguado", "Oscilador amortiguado", "Senoide con amortiguamiento 0.2 y 2 % de ruido.",
                 {"conjunto": "oscilador", "n": 128, "ruido": 0.02, "semilla": 0, "amortiguamiento": 0.2})

registrar_preset("contraejemplo_poda", "Contraejemplo de la poda", "y = sqrt(x + 1), sin ruido.",
                 {"conjunto": "contraejemplo_poda"})
