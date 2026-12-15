from __future__ import annotations

import dataclasses
import enum
import json
import uuid
import logging
import math
import time
import traceback
from collections import deque
from fractions import Fraction
from typing import Any, Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timezone

from ..nucleo.traza import Evento, Traza
from ..nucleo.contador import Contador, PresupuestoAgotado
from ..rs.expresion import Const, Op, Var, a_cadena
from . import VERSION, expresiones

log = logging.getLogger("simbolicalab.web")

LIMITES: dict[str, int] = {
    "max_cuerpo_bytes": 1_048_576,
    "max_puntos": 5000,
    "max_presupuesto": 10_000_000,
    "max_respuesta_bytes": 8_000_000,
    "max_eventos_traza": 5000,
    "max_nodos_formula": expresiones.MAX_NODOS,
    "max_largo_formula": 200,
    "max_semillas": 50,
}

TEMAS: list[dict[str, str]] = [
    {"id": "tema1", "titulo": "Tema 1 · Fundamentos"},
    {"id": "tema2", "titulo": "Tema 2 · Técnicas"},
    {"id": "tema3", "titulo": "Tema 3 · Intratabilidad"},
    {"id": "libre", "titulo": "Laboratorio libre"},
    {"id": "capstone", "titulo": "Capstone"},
    {"id": "auxiliar", "titulo": "Auxiliares"},
]

# --------------------------------------------------------------------------- errores


class ErrorApi(Exception):
    http = 500
    tipo = "error_interno"

    def __init__(self, mensaje: str, parametro: str | None = None, *, tipo: str | None = None,
                 http: int | None = None) -> None:
        super().__init__(mensaje)
        self.mensaje, self.parametro = mensaje, parametro
        if tipo is not None:
            self.tipo = tipo
        if http is not None:
            self.http = http

    def a_dict(self) -> dict[str, Any]:
        return {"ok": False, "error": {"tipo": self.tipo, "mensaje": self.mensaje, "parametro": self.parametro}}


class ParametroInvalido(ErrorApi):
    http, tipo = 422, "parametro_invalido"

class EntradaInvalida(ErrorApi):
    http, tipo = 422, "entrada_invalida"

class NoEncontrado(ErrorApi):
    http, tipo = 404, "no_encontrado"

class MetodoNoPermitido(ErrorApi):
    http, tipo = 405, "metodo_no_permitido"

class CuerpoInvalido(ErrorApi):
    http, tipo = 400, "cuerpo_invalido"

class CuerpoGrande(ErrorApi):
    http, tipo = 413, "cuerpo_demasiado_grande"

class TiempoAgotado(ErrorApi):
    http, tipo = 504, "tiempo_agotado"

class ServidorOcupado(ErrorApi):
    http, tipo = 503, "servidor_ocupado"

class _Rechazo(ValueError):
    """Valor de parámetro inválido; el mensaje es una frase verbal ('debe ser ...')."""



def _fmt(v: Any) -> str:
    if isinstance(v, float) and v.is_integer() and abs(v) < 1e15:
        return str(int(v))
    return f"{v:g}" if isinstance(v, float) else str(v)


def _texto_rango(minimo: float | None, maximo: float | None) -> str:
    if minimo is not None and maximo is not None:
        return f"debe estar entre {_fmt(minimo)} y {_fmt(maximo)}"
    if minimo is not None:
        return f"debe ser al menos {_fmt(minimo)}"
    return f"debe ser como máximo {_fmt(maximo)}"


def _a_numero(v: Any, entero: bool, minimo: float | None, maximo: float | None) -> int | float:
    if isinstance(v, bool):
        raise _Rechazo("debe ser un número, no un booleano")
    if isinstance(v, str):
        try:
            v = int(v.strip()) if entero else float(v.strip())
        except ValueError:
            raise _Rechazo("debe ser un número" + (" entero" if entero else "")) from None
    if not isinstance(v, (int, float)):
        raise _Rechazo("debe ser un número" + (" entero" if entero else ""))
    if entero:
        if isinstance(v, float):
            if not math.isfinite(v) or not v.is_integer():
                raise _Rechazo("debe ser un número entero")
            v = int(v)
    else:
        v = float(v)
        if not math.isfinite(v):
            raise _Rechazo("debe ser un número finito")
    if (minimo is not None and v < minimo) or (maximo is not None and v > maximo):
        raise _Rechazo(f"{_texto_rango(minimo, maximo)} (se recibió {_fmt(v)})")
    return v


def parsear_csv(texto: str, max_puntos: int) -> list[tuple[float, float]]:
    import re
    pares: list[tuple[float, float]] = []
    primera = True
    for k, linea in enumerate(texto.splitlines(), 1):
        linea = linea.strip()
        if not linea or linea.startswith("#"):
            continue
        partes = [s for s in re.split(r"[,;\t ]+", linea) if s]
        if len(partes) != 2:
            raise _Rechazo(f"línea {k}: se esperaban 2 columnas (x,y) y hay {len(partes)}")
        try:
            x, y = float(partes[0]), float(partes[1])
        except ValueError:
            if primera:  # cabecera
                primera = False
                continue
            raise _Rechazo(f"línea {k}: valores no numéricos") from None
        primera = False
        if not (math.isfinite(x) and math.isfinite(y)):
            raise _Rechazo(f"línea {k}: los valores deben ser finitos")
        pares.append((x, y))
        if len(pares) > max_puntos:
            raise _Rechazo(f"admite como máximo {max_puntos} puntos")
    return pares

_ENTERO_SEGURO = 2**53
TIPOS = ("int", "float", "str", "bool", "enum", "lista", "csv", "expr")


@dataclass(frozen=True)
class Param:
    nombre: str
    tipo: str
    defecto: Any = None
    minimo: float | None = None
    maximo: float | None = None
    opciones: tuple[str, ...] | None = None
    etiqueta: str = ""
    ayuda: str = ""
    elemento: str = "float"
    min_items: int = 0
    max_items: int | None = None
    max_largo: int | None = None
    opcional: bool = False
    _defecto_norm: Any = field(default=None, init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        if self.tipo not in TIPOS:
            raise ValueError(f"Param {self.nombre!r}: tipo desconocido {self.tipo!r}")
        if self.tipo == "enum" and not self.opciones:
            raise ValueError(f"Param {self.nombre!r}: un enum necesita opciones")
        if self.tipo == "lista" and self.elemento not in ("int", "float", "str"):
            raise ValueError(f"Param {self.nombre!r}: elemento inválido {self.elemento!r}")
        entero = self.tipo == "int" or (self.tipo == "lista" and self.elemento == "int")
        for lim in (self.minimo, self.maximo):
            if entero and lim is not None and abs(lim) > _ENTERO_SEGURO:
                raise ValueError(f"Param {self.nombre!r}: un rango entero no puede pasar de 2^53")
        if self.opciones is not None:
            object.__setattr__(self, "opciones", tuple(self.opciones))
        if self.defecto is not None:
            try:
                object.__setattr__(self, "_defecto_norm", self._convertir(self.defecto))
            except ParametroInvalido as e:
                raise ValueError(f"Param {self.nombre!r}: defecto inválido: {e.mensaje}") from None


    def normalizar(self, valor: Any) -> Any:
        """Convierte `valor` (None = ausente) al tipo del parámetro o lanza ParametroInvalido."""
        if valor is None:
            if self.defecto is not None:
                return self._defecto_norm
            if self.opcional:
                return None
            raise ParametroInvalido(f"Falta el parámetro obligatorio '{self.nombre}'.", self.nombre)
        return self._convertir(valor)


    def _convertir(self, v: Any) -> Any:
        try:
            return self._convertir_crudo(v)
        except _Rechazo as e:
            raise ParametroInvalido(f"El parámetro '{self.nombre}' {e}.", self.nombre) from None


    def _convertir_crudo(self, v: Any) -> Any:
        t = self.tipo
        if t == "int":
            return _a_numero(v, True, self.minimo, self.maximo)
        if t == "float":
            return _a_numero(v, False, self.minimo, self.maximo)
        if t == "bool":
            if isinstance(v, bool):
                return v
            raise _Rechazo("debe ser true o false")
        if t == "str":
            return self._texto(v)
        if t == "enum":
            if v not in (self.opciones or ()):
                raise _Rechazo(f"debe ser uno de: {', '.join(self.opciones or ())} (se recibió {str(v)[:40]!r})")
            return v
        if t == "lista":
            return self._lista(v)
        if t == "csv":
            return self._csv(v)
        return self._expr(v)


    def _texto(self, v: Any) -> str:
        if not isinstance(v, str):
            raise _Rechazo("debe ser texto")
        tope = self.max_largo or 1000
        if len(v) > tope or "\x00" in v:
            raise _Rechazo(f"debe ser texto de hasta {tope} caracteres, sin caracteres nulos")
        return v


    def _lista(self, v: Any) -> tuple:
        if isinstance(v, str):
            v = [s.strip() for s in v.split(",") if s.strip()]
        if not isinstance(v, (list, tuple)):
            raise _Rechazo("debe ser una lista")
        tope = self.max_items if self.max_items is not None else 100
        if len(v) > tope or len(v) < self.min_items:
            raise _Rechazo(f"debe tener entre {self.min_items} y {tope} elementos (tiene {len(v)})")
        salida = []
        for i, x in enumerate(v, 1):
            try:
                if self.elemento == "str":
                    if not isinstance(x, str) or (self.opciones is not None and x not in self.opciones):
                        raise _Rechazo("debe ser " + (f"uno de: {', '.join(self.opciones)}" if self.opciones else "texto"))
                    salida.append(x)
                else:
                    salida.append(_a_numero(x, self.elemento == "int", self.minimo, self.maximo))
            except _Rechazo as e:
                raise _Rechazo(f"tiene un elemento inválido (posición {i}): {e}") from None
        return tuple(salida)


    def _csv(self, v: Any) -> tuple[tuple[float, float], ...]:
        tope = self.max_items if self.max_items is not None else LIMITES["max_puntos"]
        if isinstance(v, str):
            if len(v) > 4_000_000:
                raise _Rechazo("excede el tamaño máximo de texto")
            pares = parsear_csv(v, tope)
        elif isinstance(v, (list, tuple)):
            if len(v) > tope:
                raise _Rechazo(f"admite como máximo {tope} puntos (se recibieron {len(v)})")
            pares = []
            for i, p in enumerate(v, 1):
                if isinstance(p, Mapping):
                    p = (p.get("x"), p.get("y"))
                if not isinstance(p, (list, tuple)) or len(p) != 2:
                    raise _Rechazo(f"el punto {i} debe ser [x, y] o {{\"x\":..,\"y\":..}}")
                try:
                    x, y = _a_numero(p[0], False, None, None), _a_numero(p[1], False, None, None)
                except _Rechazo:
                    raise _Rechazo(f"el punto {i} debe tener valores numéricos finitos") from None
                pares.append((x, y))
        else:
            raise _Rechazo("debe ser texto CSV o una lista de pares [x, y]")
        if len(pares) < self.min_items:
            raise _Rechazo(f"necesita al menos {self.min_items} puntos (tiene {len(pares)})")
        return tuple(pares)


    def _expr(self, v: Any):
        if not isinstance(v, str):
            raise _Rechazo("debe ser una fórmula en texto")
        try:
            return expresiones.parsear(v, self.opciones, int(self.maximo or LIMITES["max_nodos_formula"]),
                                       self.max_largo or LIMITES["max_largo_formula"])
        except expresiones.ErrorSintaxis as e:
            raise _Rechazo(f"no es una fórmula válida: {e}") from None

   
    def mostrar(self, valor: Any) -> Any:
        """Valor normalizado en forma serializable (para `parametros` en la respuesta)."""
        if valor is None:
            return None
        if self.tipo == "expr":
            return a_cadena(valor)
        if self.tipo in ("lista", "csv"):
            return [list(x) if isinstance(x, tuple) else x for x in valor]
        return valor


    def a_dict(self) -> dict[str, Any]:
        d = {"nombre": self.nombre, "tipo": self.tipo, "defecto": self.mostrar(self._defecto_norm),
             "minimo": self.minimo, "maximo": self.maximo,
             "opciones": list(self.opciones) if self.opciones is not None else None,
             "etiqueta": self.etiqueta or self.nombre, "ayuda": self.ayuda, "obligatorio":
             self.defecto is None and not self.opcional}
        if self.tipo == "lista":
            d.update(elemento=self.elemento, min_items=self.min_items,
                     max_items=self.max_items if self.max_items is not None else 100)
        if self.tipo == "csv":
            d.update(min_items=self.min_items,
                     max_items=self.max_items if self.max_items is not None else LIMITES["max_puntos"])
        if self.tipo in ("str", "expr"):
            d["max_largo"] = self.max_largo or (LIMITES["max_largo_formula"] if self.tipo == "expr" else 1000)
        return d


def param_semilla(defecto: int = 0) -> Param:
    return Param("semilla", "int", defecto, 0, 2**31 - 1, etiqueta="Semilla",
                 ayuda="Semilla del generador aleatorio; la misma semilla da el mismo resultado.")


def param_presupuesto(defecto: int = 1_000_000, maximo: int | None = None) -> Param:
    return Param("presupuesto", "int", defecto, 1, maximo or LIMITES["max_presupuesto"],
                 etiqueta="Presupuesto de operaciones",
                 ayuda="Máximo de operaciones elementales; al agotarse, el solver devuelve lo mejor encontrado.")


def param_max_eventos(defecto: int = 200) -> Param:
    return Param("max_eventos", "int", defecto, 1, LIMITES["max_eventos_traza"],
                 etiqueta="Máximo de eventos de la traza",
                 ayuda="Cuántos pasos de la traza se devuelven (el resto se descarta y se marca truncada).")


class Params(dict):
    """dict con acceso por atributo: p.n equivale a p["n"]."""

    def __getattr__(self, k: str) -> Any:
        try:
            return self[k]
        except KeyError:
            raise AttributeError(k) from None


# --------------------------------------------------------------------------- contexto y costo


class PresupuestoRegistrado:
    """Sustituto de rs/nucleo Presupuesto: cada contador que pide un solver queda registrado en ctx."""

    def __init__(self, ctx: "Contexto", operaciones: int | None) -> None:
        self.operaciones, self._ctx = operaciones, ctx

    def nuevo_contador(self) -> Contador:
        return self._ctx.contador(self.operaciones)


class Contexto:
    """Estado de una petición: contadores registrados (costo), advertencias y trazas."""

    def __init__(self) -> None:
        self._contadores: list[Contador] = []
        self.advertencias: list[str] = []

    def contador(self, limite: int | None = None) -> Contador:
        c = Contador(limite)
        self._contadores.append(c)
        return c

    def presupuesto(self, limite: int | None = None) -> PresupuestoRegistrado:
        return PresupuestoRegistrado(self, limite)

    def advertir(self, mensaje: str) -> None:
        if mensaje not in self.advertencias:
            self.advertencias.append(mensaje)

    @staticmethod
    def traza(maximo: int = 200) -> Traza:
        return Traza(maximo)

    def costo(self) -> dict[str, Any] | None:
        if not self._contadores:
            return None
        cat: dict[str, int] = {}
        for c in self._contadores:
            for k, v in c.por_categoria.items():
                cat[k] = cat.get(k, 0) + v
        return {"operaciones": sum(c.total for c in self._contadores), "por_categoria": cat}


def traza_a_datos(tz: Traza) -> dict[str, Any]:
    """Forma estándar de una traza en `datos`: {eventos:[{tipo,...}], truncada, total}."""
    return {"eventos": tz.a_lista(), "truncada": tz.truncada, "total": len(tz.eventos)}



def _clave(k: Any) -> str:
    if isinstance(k, str):
        return k
    if isinstance(k, enum.Enum):
        return _clave(k.value)
    if isinstance(k, (Const, Var, Op)):
        return a_cadena(k)
    if isinstance(k, (tuple, frozenset, set, list)):
        return json.dumps(limpiar(k), ensure_ascii=False, separators=(",", ":"))
    return str(k)


def limpiar(x: Any, _prof: int = 0) -> Any:
    if _prof > 80:
        raise ValueError("estructura demasiado profunda para serializar")
    p = _prof + 1
    if isinstance(x, enum.Enum):
        return limpiar(x.value, p)
    if x is None or isinstance(x, (bool, str)):
        return x
    if isinstance(x, int):
        if abs(x) <= _ENTERO_SEGURO:
            return x
        try:
            return str(x)
        except ValueError:  
            return f"≈2^{x.bit_length()}"
    if isinstance(x, float):
        return x if math.isfinite(x) else None
    if isinstance(x, Fraction):
        try:
            texto = str(x)
        except ValueError:
            texto = f"≈2^{x.numerator.bit_length()}/2^{x.denominator.bit_length()}"
        try:
            valor = limpiar(float(x), p)
        except OverflowError:
            valor = None
        return {"texto": texto, "valor": valor}
    if isinstance(x, complex):
        return {"re": limpiar(x.real, p), "im": limpiar(x.imag, p)}
    
    if isinstance(x, (Const, Var, Op)):
        return a_cadena(x)
    
    if isinstance(x, Evento):
        return limpiar(x.a_dict(), p)
    
    if isinstance(x, Traza):
        return limpiar(traza_a_datos(x), p)
    
    if dataclasses.is_dataclass(x) and not isinstance(x, type):
        return {f.name: limpiar(getattr(x, f.name), p) for f in dataclasses.fields(x)}
    
    if isinstance(x, Mapping):
        return {_clave(k): limpiar(v, p) for k, v in x.items()}
    
    if isinstance(x, (set, frozenset)):
        try:
            items = sorted(x)
        except TypeError:
            items = sorted(x, key=repr)
        return [limpiar(v, p) for v in items]
    if isinstance(x, (list, tuple, deque, range)):
        return [limpiar(v, p) for v in x]
    return str(x)


def a_json(respuesta: Any) -> bytes:
    """JSON compacto en UTF-8; respeta el tope de tamaño de respuesta."""
    texto = json.dumps(respuesta, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    return texto.encode("utf-8")



@dataclass
class Endpoint:
    nombre: str
    tema: str
    capitulo: str
    titulo: str
    descripcion: str
    parametros: tuple[Param, ...]
    funcion: Callable[[Params, Contexto], dict]
    heuristico: bool = False
    aviso: str | None = None
    cuenta_operaciones: bool = False
    validar: Callable[[Params], None] | None = None

    def normalizar(self, cuerpo: Mapping[str, Any]) -> Params:
        conocidos = {p.nombre for p in self.parametros}
        for k in cuerpo:
            if k not in conocidos:
                raise ParametroInvalido(
                    f"Parámetro desconocido '{k}'. Parámetros válidos: {', '.join(sorted(conocidos)) or '(ninguno)'}.", k)
        valores = Params((p.nombre, p.normalizar(cuerpo.get(p.nombre))) for p in self.parametros)
        if self.validar is not None:
            self.validar(valores)
        return valores

    def a_dict(self) -> dict[str, Any]:
        return {"nombre": self.nombre, "ruta": f"/api/{self.nombre}", "metodo": "POST", "tema": self.tema,
                "capitulo": self.capitulo, "titulo": self.titulo, "descripcion": self.descripcion,
                "heuristico": self.heuristico, "aviso": self.aviso,
                "cuenta_operaciones": self.cuenta_operaciones,
                "parametros": [p.a_dict() for p in self.parametros]}


ENDPOINTS: dict[str, Endpoint] = {}
PRESETS: list[dict[str, Any]] = []


def endpoint(nombre: str, tema: str, capitulo: str, titulo: str, descripcion: str, parametros: Sequence[Param] = (), *, heuristico: bool = False, aviso: str | None = None,
             cuenta_operaciones: bool = False, validar: Callable[[Params], None] | None = None):
    if tema not in {t["id"] for t in TEMAS}:
        raise ValueError(f"tema desconocido {tema!r}")
    if heuristico and aviso is None:
        aviso = "Heurística sin garantía: puede no encontrar la fórmula correcta ni el óptimo."

    def decorador(fn: Callable[[Params, Contexto], dict]):
        if nombre in ENDPOINTS:
            raise ValueError(f"endpoint duplicado: {nombre}")
        nombres = [p.nombre for p in parametros]
        if len(set(nombres)) != len(nombres):
            raise ValueError(f"{nombre}: parámetros repetidos")
        ENDPOINTS[nombre] = Endpoint(nombre, tema, capitulo, titulo, descripcion, tuple(parametros), fn,
                                     heuristico, aviso, cuenta_operaciones, validar)
        return fn

    return decorador


def registrar_preset(id: str, etiqueta: str, descripcion: str, parametros: dict[str, Any]) -> None:
    if any(p["id"] == id for p in PRESETS):
        raise ValueError(f"preset duplicado: {id}")
    PRESETS.append({"id": id, "etiqueta": etiqueta, "descripcion": descripcion, "parametros": dict(parametros)})


@dataclass
class Comprobacion:
    endpoint: str
    descripcion: str
    funcion: Callable[[dict], Any]


COMPROBACIONES: list[Comprobacion] = []


def comprobacion(nombre_endpoint: str, descripcion: str):
    def decorador(fn: Callable[[dict], Any]):
        COMPROBACIONES.append(Comprobacion(nombre_endpoint, descripcion, fn))
        return fn
    return decorador



def _error(tipo: str, mensaje: str, http: int, parametro: str | None = None) -> tuple[int, dict]:
    return http, {"ok": False, "error": {"tipo": tipo, "mensaje": mensaje, "parametro": parametro}}


def despachar(nombre: str, cuerpo: Any) -> tuple[int, dict]:
    try:
        ep = ENDPOINTS.get(nombre)
        if ep is None:
            raise NoEncontrado(f"No existe el endpoint '{nombre}'.")
        if cuerpo is None:
            cuerpo = {}
        if not isinstance(cuerpo, dict):
            raise CuerpoInvalido("El cuerpo debe ser un objeto JSON (o estar vacío).")
        t0 = time.perf_counter()
        params = ep.normalizar(cuerpo)
        ctx = Contexto()
        datos = ep.funcion(params, ctx)
        if not isinstance(datos, dict):
            raise TypeError(f"{nombre}: el endpoint debe devolver un dict, devolvió {type(datos).__name__}")
        ms = (time.perf_counter() - t0) * 1000.0
        if ep.heuristico:  
            datos.setdefault("garantia", "sin_garantia")
            datos.setdefault("aviso", ep.aviso)
        respuesta = {
            "ok": True, "endpoint": nombre,
            "parametros": {p.nombre: p.mostrar(params[p.nombre]) for p in ep.parametros},
            "datos": datos, "costo": ctx.costo(), "tiempo_ms": round(ms, 2),
            "advertencias": ctx.advertencias,
        }
        return 200, limpiar(respuesta)
    except ErrorApi as e:
        return e.http, e.a_dict()
    except PresupuestoAgotado as e:
        return _error("presupuesto_agotado", f"Se agotó el presupuesto de operaciones ({e}). Aumenta 'presupuesto' o reduce el problema.", 422)
    except ValueError as e:
        log.info("entrada inválida en %s: %s", nombre, e)
        return _error("entrada_invalida", str(e) or "Entrada inválida.", 422)
    except ArithmeticError as e:
        log.info("error numérico en %s: %r", nombre, e)
        return _error("error_numerico", "Un cálculo numérico se desbordó o dividió por cero; reduce los parámetros.", 422)
    except RecursionError:
        return _error("entrada_invalida", "La entrada produce una estructura demasiado profunda.", 422)
    except Exception:
        ref = uuid.uuid4().hex[:8]
        log.error("error interno [%s] en %s:\n%s", ref, nombre, traceback.format_exc())
        return _error("error_interno", f"Error interno del servidor (ref. {ref}); el detalle está en la consola del servidor.", 500)


def despachar_bytes(nombre: str, cuerpo: Any) -> tuple[int, bytes]:
    codigo, resp = despachar(nombre, cuerpo)
    try:
        datos = a_json(resp)
        if len(datos) > LIMITES["max_respuesta_bytes"]:
            codigo, resp = _error("respuesta_demasiado_grande",
                                  f"La respuesta ocuparía {len(datos) // 1024} KB (máximo {LIMITES['max_respuesta_bytes'] // 1024} KB); reduce los parámetros.", 422)
            datos = a_json(resp)
        return codigo, datos
    except Exception:
        ref = uuid.uuid4().hex[:8]
        log.error("no se pudo serializar la respuesta [%s] de %s:\n%s", ref, nombre, traceback.format_exc())
        codigo, resp = _error("error_interno", f"Error interno del servidor (ref. {ref}).", 500)
        return codigo, a_json(resp)


def llamar(nombre: str, params: dict[str, Any] | None = None) -> dict:
    return despachar(nombre, params or {})[1]


def visibles() -> list[Endpoint]:
    return [e for e in ENDPOINTS.values() if not e.nombre.startswith("_")]


def catalogo(limites_extra: Mapping[str, Any] | None = None) -> dict[str, Any]:
    return limpiar({
        "version": VERSION, "temas": TEMAS, "limites": {**LIMITES, **(limites_extra or {})},
        "endpoints": [e.a_dict() for e in visibles()], "presets": PRESETS,
    })


def salud() -> dict[str, Any]:
    return {"ok": True, "version": VERSION, "hora": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "endpoints": len(visibles())}
