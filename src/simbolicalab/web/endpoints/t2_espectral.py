from __future__ import annotations

import random
from typing import Any

from ...conjuntos import oscilador_sintetico
from ...conjuntos.oscilador import es_rejilla_uniforme
from ...costo.crecimiento import pendientes
from ...solvers.espectral import REFINADOS, _seno_coseno
from ...solvers import SolverEspectral
from ...tecnicas.analisis_espectral import alias, espectro, picos, submuestrear
from ...tecnicas.recurrencias import maestro, trabajo_por_nivel, verificar_maestro
from ...tecnicas.vairantes_fft import multiplicar_fft_mal
from ...tecnicas.fourier import (error_de_redondeo, multiplicar_escolar, multiplicar_exacta, multiplicar_fft, multiplicar_karatsuba)
from ...rs.expresion import Var
from ..nucleo_api import (Contexto, Param, ParametroInvalido, Params, comprobacion, endpoint, llamar, param_presupuesto, param_semilla)
from . import comunes as c

TEMA = "tema2"
CAP = "FFT y análisis espectral"


def _espectro_serie(e) -> list[dict[str, float]]:
    return [{"frecuencia": f, "amplitud": m} for f, m in zip(e.frecuencias, e.magnitudes)]



@endpoint("t2_espectro", TEMA, CAP, "Espectro, picos y términos periódicos",
          "Calcula la FFT de una serie en rejilla uniforme, localiza los picos, refina su frecuencia y propone los términos "
          "sin(ωt) y cos(ωt) que SolverEspectral ajusta por mínimos cuadrados.",
          [*c.con_defecto(c.params_conjunto(completo=True), conjunto="oscilador", n=128, ruido=0.05),
           Param("quitar_media", "bool", True, etiqueta="Quitar la media", ayuda="Evita el pico en frecuencia 0."),
           Param("relleno", "int", 1, 1, 8, etiqueta="Relleno con ceros", ayuda="Multiplica el largo antes de la FFT: interpola el espectro."),
           Param("cuantos", "int", 1, 1, 8, etiqueta="Picos a usar"),
           Param("refinar", "enum", "ajuste", opciones=REFINADOS, etiqueta="Refinamiento de la frecuencia"),
           Param("min_ciclos", "float", 2.0, 0.0, 50.0, etiqueta="Mínimo de ciclos en la ventana"),
           param_presupuesto(1_000_000)],
           cuenta_operaciones=True, heuristico=True)

def t2_espectro(p: Params, ctx: Contexto) -> dict:
    d = c.datos_de(p)
    if len(d) < 4 or not es_rejilla_uniforme(d):
        raise ParametroInvalido("El parámetro 'conjunto' debe dar al menos 4 puntos en rejilla uniforme (la FFT lo exige); "
                                "prueba 'oscilador' o 'ley_construida'.", "conjunto")
    
    dt = d.xs[1] - d.xs[0]
    e = espectro(d.ys, dt, p.quitar_media, p.relleno, ctx.contador(p.presupuesto))
    ps = picos(e, p.cuantos, 0.0, p.min_ciclos / (len(d) * dt))
    res = SolverEspectral(p.cuantos, p.refinar, p.quitar_media, p.relleno, p.min_ciclos).resolver(
        d, c.gramatica_de(p, d), ctx.presupuesto(p.presupuesto))
    
    det = res.detalle
    refinadas = det.get("frecuencias", [])
    
    if res.agotado:
        ctx.advertir("Se agotó el presupuesto durante el refinamiento: aumenta 'presupuesto' (o usa refinar='jacobsen' o 'ninguno').")
    elif res.expresion is None:
        ctx.advertir(det.get("motivo", "El solver espectral no encontró una fórmula."))
    terminos = []
    for f in refinadas:
        seno, coseno = _seno_coseno(2 * 3.141592653589793 * f, d.nombre_x)
        terminos += [seno, coseno]
    esperada = p.frecuencia if p.conjunto == "oscilador" else None
    
    return {
        "conjunto": c.info_datos(d), "dt": dt, "frecuencia_muestreo": 1 / dt, "nyquist": 1 / (2 * dt),
        "N": e.N, "resolucion": e.resolucion, "espectro": _espectro_serie(e),
        "picos": [{"indice": q.indice, "frecuencia": q.frecuencia, "magnitud": q.magnitud,
                   "frecuencia_refinada": refinadas[i] if i < len(refinadas) else None,
                   "periodo": 1 / q.frecuencia if q.frecuencia > 0 else None} for i, q in enumerate(ps)],
        "terminos_propuestos": terminos, "amplitudes": det.get("amplitudes"), "constante": det.get("constante"),
        "resultado": c.resumen_resultado(res, d), "puntos": c.puntos_de(d),
        "frecuencia_esperada": esperada,
        "error_relativo_frecuencia": (abs(refinadas[0] - esperada) / esperada if esperada and refinadas else None),
    }


@comprobacion("t2_espectro", "el pico dominante del oscilador (0,5 Hz) se recupera con error < 2 % y el ajuste tiene error pequeño")
def _c_espectro(r: dict) -> bool:
    d = r["datos"]
    return (d["error_relativo_frecuencia"] is not None and d["error_relativo_frecuencia"] < 0.02
            and abs(d["picos"][0]["frecuencia"] - 0.5) <= d["resolucion"] and d["resultado"]["error"] < 0.05)


@comprobacion("t2_espectro", "con datos no uniformes (Kepler) se rechaza el conjunto con 422")
def _c_espectro_422(r: dict) -> bool:
    from ..nucleo_api import despachar
    codigo, e = despachar("t2_espectro", {"conjunto": "kepler_real"})
    return codigo == 422 and e["error"]["parametro"] == "conjunto"



@endpoint("t2_alias", TEMA, CAP, "Alias por submuestreo",
          "Submuestrea una senoide y compara el pico del espectro con la frecuencia alias que predice |f − fs·round(f/fs)|.",
          [Param("n", "int", 128, 16, 2000, etiqueta="Puntos"), Param("ruido", "float", 0.02, 0.0, 1.0, etiqueta="Ruido relativo"),
           param_semilla(), Param("frecuencia", "float", 0.5, 0.01, 50.0, etiqueta="Frecuencia verdadera"),
           Param("paso", "float", 0.1, 0.001, 1.0, etiqueta="Paso de muestreo"),
           Param("cada", "int", 12, 1, 40, etiqueta="Submuestrear cada k puntos")],
          cuenta_operaciones=True)

def t2_alias(p: Params, ctx: Contexto) -> dict:
    if p.frecuencia >= 1 / (2 * p.paso):
        raise ParametroInvalido(f"El parámetro 'frecuencia' debe ser menor que la de Nyquist del muestreo original ({1 / (2 * p.paso):g}).", "frecuencia")
    d = oscilador_sintetico(p.n, p.ruido, p.semilla, 2.0, p.frecuencia, p.paso)
    ts, ys = submuestrear(d.xs, d.ys, p.cada)
    
    if len(ys) < 4:
        raise ParametroInvalido("El parámetro 'cada' deja menos de 4 muestras; reduce 'cada' o aumenta 'n'.", "cada")
    dt2 = p.paso * p.cada
    e0 = espectro(d.ys, p.paso, contador=ctx.contador())
    e1 = espectro(ys, dt2, contador=ctx.contador())
    pico0, pico1 = picos(e0, 1)[0], picos(e1, 1)[0]
    predicha = alias(p.frecuencia, dt2)
    return {
        "frecuencia_verdadera": p.frecuencia,
        "original": {"dt": p.paso, "nyquist": 1 / (2 * p.paso), "n": len(d), "pico": pico0.frecuencia, "espectro": _espectro_serie(e0),
                     "puntos": c.puntos_de(d)},
        "submuestreado": {"cada": p.cada, "dt": dt2, "nyquist": 1 / (2 * dt2), "n": len(ys), "pico": pico1.frecuencia,
                          "espectro": _espectro_serie(e1), "puntos": [{"x": x, "y": y} for x, y in zip(ts, ys)]},
        "frecuencia_alias_predicha": predicha, "hay_alias": p.frecuencia > 1 / (2 * dt2),
        "coincide": abs(pico1.frecuencia - predicha) <= 2 * e1.resolucion,
        "resolucion_submuestreado": e1.resolucion,
    }


@comprobacion("t2_alias", "submuestreando cada 12 la senoide de 0,5 Hz aparece con el alias que predice la fórmula")
def _c_alias(r: dict) -> bool:
    d = r["datos"]
    return d["hay_alias"] and d["coincide"] and abs(d["submuestreado"]["pico"] - 0.5) > 0.1 and abs(d["original"]["pico"] - 0.5) < 0.1



@endpoint("t2_multiplicar_fft", TEMA, CAP, "Multiplicar polinomios: escolar, Karatsuba y FFT",
          "Cuenta las operaciones de los tres algoritmos para varios grados (pendientes log-log ≈ 2, 1,58 y ~1), muestra el error de redondeo "
          "de la FFT con coeficientes grandes y una variante defectuosa con largo de FFT insuficiente.",
          [Param("tamanos", "lista", [8, 32, 128, 512], 2, 1024, elemento="int", min_items=2, max_items=8, etiqueta="Coeficientes por polinomio"),
           Param("cifras", "int", 3, 1, 6, etiqueta="Cifras por coeficiente"), param_semilla(),
           Param("n_redondeo", "int", 1024, 16, 4096, etiqueta="N para el error de redondeo"),
           Param("cifras_redondeo", "lista", [1, 3, 5, 7], 1, 12, elemento="int", min_items=1, max_items=6, etiqueta="Cifras (redondeo)"),
           Param("n_variante", "int", 9, 2, 300, etiqueta="Largo para la variante defectuosa",
                 ayuda="Falla cuando 2n − 1 = 2^k + 1 (por ejemplo n = 9): la FFT queda corta y los coeficientes se enrollan.")],
          cuenta_operaciones=True)
def t2_multiplicar_fft(p: Params, ctx: Contexto) -> dict:
    rng = random.Random(p.semilla)
    filas = []

    for n in p.tamanos:
        a = [rng.randrange(10 ** p.cifras) for _ in range(n)]
        b = [rng.randrange(10 ** p.cifras) for _ in range(n)]
        ce, ck, cf = ctx.contador(), ctx.contador(), ctx.contador()
        exacto = multiplicar_exacta(a, b)
        escolar, karatsuba, fft = multiplicar_escolar(a, b, ce), multiplicar_karatsuba(a, b, ck), multiplicar_fft(a, b, cf)
        filas.append({"n": n, "operaciones_escolar": ce.total, "operaciones_karatsuba": ck.total, "operaciones_fft": cf.total,
                      "escolar_correcto": escolar == exacto, "karatsuba_correcto": karatsuba == exacto, "fft_correcto": fft == exacto})
    
    orden_ok = list(p.tamanos) == sorted(set(p.tamanos))
    pend = {k: (pendientes([(f["n"], float(f[f"operaciones_{k}"])) for f in filas]) if orden_ok else None)
            for k in ("escolar", "karatsuba", "fft")}
    rng2 = random.Random(p.semilla + 1)
    a = [rng2.randrange(10) for _ in range(p.n_variante)]
    b = [rng2.randrange(10) for _ in range(p.n_variante)]
    bueno, malo = multiplicar_exacta(a, b), multiplicar_fft_mal(a, b)
    return {
        "filas": filas, "pendientes": pend,
        "redondeo": [error_de_redondeo(p.n_redondeo, k, p.semilla) for k in p.cifras_redondeo],
        "variante_defectuosa": {"n": p.n_variante, "esperado": bueno, "obtenido": malo, "correcta": malo == bueno,
                                "coeficientes_distintos": sum(x != y for x, y in zip(bueno, malo)),
                                "fft_correcta_en_el_mismo_caso": multiplicar_fft(a, b) == bueno},
    }


@comprobacion("t2_multiplicar_fft", "los tres métodos dan el producto exacto; pendientes ≈ 2, 1,58 y < 1,3; la variante falla en n=9 y la FFT correcta no")
def _c_mult(r: dict) -> bool:
    d = r["datos"]
    pend = d["pendientes"]
    v = d["variante_defectuosa"]
    return (all(f["escolar_correcto"] and f["karatsuba_correcto"] and f["fft_correcto"] for f in d["filas"])
            and 1.9 < pend["escolar"][-1] < 2.1 and 1.4 < pend["karatsuba"][-1] < 1.8 and pend["fft"][-1] < 1.3
            and not v["correcta"] and v["fft_correcta_en_el_mismo_caso"])


@comprobacion("t2_multiplicar_fft", "con coeficientes de 7 cifras y N=1024 la FFT con redondeo se equivoca; con 1 cifra no")
def _c_redondeo(r: dict) -> bool:
    rd = {x["cifras"]: x for x in r["datos"]["redondeo"]}
    return rd[1]["coeficientes_equivocados"] == 0 and rd[7]["coeficientes_equivocados"] > 0



CLASICOS = [("Búsqueda binaria", 1, 2, 0), ("Mergesort / FFT", 2, 2, 1), ("Karatsuba", 3, 2, 1), ("Multiplicación escolar recursiva", 4, 2, 1),
            ("Strassen", 7, 2, 2), ("Recorrido de un árbol", 2, 2, 0)]


@endpoint("t2_maestro", TEMA, CAP, "Teorema maestro: T(n) = a·T(n/b) + n^d",
          "Clasifica la recurrencia (raíz, empate u hojas), muestra el trabajo por nivel del árbol de recursión y verifica con la "
          "recurrencia resuelta que T(n)/g(n) queda acotada.",
          [Param("a", "int", 2, 1, 16, etiqueta="Subproblemas a"), Param("b", "int", 2, 2, 8, etiqueta="Factor de reducción b"),
           Param("d", "float", 1.0, 0.0, 4.0, etiqueta="Exponente del trabajo d"),
           Param("exponente_n", "int", 10, 1, 20, etiqueta="n = b^L (L)"), Param("exponente_max", "int", 12, 3, 20, etiqueta="Verificar hasta b^L")])

def t2_maestro(p: Params, ctx: Contexto) -> dict:
    caso = maestro(p.a, p.b, p.d)
    n = p.b ** p.exponente_n
    ver = verificar_maestro(p.a, p.b, p.d, p.exponente_max)
    niveles = trabajo_por_nivel(p.a, p.b, p.d, n)
    return {"caso": caso, "n": n, "niveles": [{"nivel": i, "trabajo": w, "subproblemas": p.a ** i, "tamano": n / p.b ** i}
                                              for i, w in enumerate(niveles)],
            "razones_t_sobre_g": [{"n": p.b ** (L + 1), "razon": r} for L, r in enumerate(ver["razones"])], "acotado": ver["acotado"],
            "clasicos": [{"nombre": nombre, "a": a, "b": b, "d": d, "caso": maestro(a, b, d)} for nombre, a, b, d in CLASICOS]}


@comprobacion("t2_maestro", "2T(n/2)+n es el caso de empate Θ(n log n) y T/g queda acotada; Karatsuba da n^1,585 (hojas)")
def _c_maestro(r: dict) -> bool:
    d = r["datos"]
    k = llamar("t2_maestro", {"a": 3, "b": 2, "d": 1.0})["datos"]
    cl = {x["nombre"]: x["caso"] for x in d["clasicos"]}
    return (d["caso"]["caso"] == "empate" and d["acotado"] and k["caso"]["caso"] == "hojas" and abs(k["caso"]["exponente"] - 1.585) < 1e-3
            and cl["Búsqueda binaria"]["caso"] == "empate" and cl["Strassen"]["caso"] == "hojas")
