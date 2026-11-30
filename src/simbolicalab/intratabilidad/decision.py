from __future__ import annotations

import math
from typing import Callable
from dataclasses import dataclass


from ..nucleo.contador import Contador
from ..rs.datos import Datos
from ..rs.error import METRICAS
from ..rs.expresion import Expr, tamano
from ..rs.enumerador import enumerar
from ..rs.gramatica import Gramatica
from ..rs.invariantes import bien_formada

OK = "ok"
MAL_FORMADA = "mal_formada"
DEMASIADO_GRANDE = "demasiado_grande"
ERROR_ALTO = "error_alto"


def _validar(s: int, epsilon: float, metrica: str) -> None:
    if s < 1:
        raise ValueError("s debe ser al menos 1")
    
    if math.isnan(epsilon) or epsilon < 0:
        raise ValueError("epsilon debe ser un número no negativo")
    
    if metrica not in METRICAS:
        raise ValueError(f"métrica desconocida: {metrica!r}; opciones: {sorted(METRICAS)}")



@dataclass(frozen=True)
class Decision:
    respuesta: bool
    certificado: Expr | None    
    s: int
    epsilon: float
    evaluadas: int
    operaciones: int


def existe_expresion(datos: Datos, gramatica: Gramatica, s: int, epsilon: float, metrica: str = "ecm", contador: Contador | None = None) -> Decision:
    _validar(s, epsilon, metrica)
    c = contador if contador is not None else Contador()
    antes = c.total
    medir_error = METRICAS[metrica]
    evaluadas = 0

    for e in enumerar(gramatica, s, c):
        err = medir_error(e, datos, c)
        evaluadas += 1
        if err <= epsilon:
            return Decision(True, e, s, epsilon, evaluadas, c.total - antes)
        
    return Decision(False, None, s, epsilon, evaluadas, c.total - antes)


@dataclass(frozen=True)
class Verificacion:
    acepta: bool
    motivo: str                  
    tamano: int
    error: float | None           
    operaciones: int


def costo_verificacion(tam: int, n_puntos: int) -> int:
    return tam * (1 + n_puntos)


def verificar_certificado(expr: Expr, datos: Datos, gramatica: Gramatica, s: int, epsilon: float, metrica: str = "ecm", contador: Contador | None = None) -> Verificacion:
    _validar(s, epsilon, metrica)
    c = contador if contador is not None else Contador()
    antes = c.total
    tam = tamano(expr)
    c.tick(tam, "forma")

    if not bien_formada(expr, gramatica):
        return Verificacion(False, MAL_FORMADA, tam, None, c.total - antes)
    
    if tam > s:
        return Verificacion(False, DEMASIADO_GRANDE, tam, None, c.total - antes)
    
    err = METRICAS[metrica](expr, datos, c)
    if err <= epsilon:
        return Verificacion(True, OK, tam, err, c.total - antes)
    return Verificacion(False, ERROR_ALTO, tam, err, c.total - antes)


@dataclass(frozen=True)
class ResultadoBusqueda:
    valor: int | None                              
    consultas: tuple[tuple[int, bool], ...]      

    @property
    def llamadas(self) -> int:
        return len(self.consultas)


def cota_de_llamadas(s_max: int) -> int:
    if s_max < 1:
        raise ValueError("s_max debe ser al menos 1")
    return s_max.bit_length()


def busqueda_binaria_minimo(oraculo: Callable[[int], bool], s_max: int) -> ResultadoBusqueda:
    cota_de_llamadas(s_max)
    lo, hi = 1, s_max + 1                  
    consultas: list[tuple[int, bool]] = []
    while lo < hi:
        mid = (lo + hi) // 2
        r = bool(oraculo(mid))
        consultas.append((mid, r))
        if r:
            hi = mid
        else:
            lo = mid + 1

    return ResultadoBusqueda(None if lo == s_max + 1 else lo, tuple(consultas))


def busqueda_lineal_minimo(oraculo: Callable[[int], bool], s_max: int) -> ResultadoBusqueda:
    cota_de_llamadas(s_max)
    consultas: list[tuple[int, bool]] = []
    for s in range(1, s_max + 1):
        r = bool(oraculo(s))
        consultas.append((s, r))
        if r:
            return ResultadoBusqueda(s, tuple(consultas))
    return ResultadoBusqueda(None, tuple(consultas))


@dataclass(frozen=True)
class TamanoMinimo:
    tamano: int | None
    certificado: Expr | None
    llamadas: int                
    consultas: tuple[tuple[int, bool], ...]
    operaciones: int           
    metodo: str


def tamano_minimo(datos: Datos, gramatica: Gramatica, epsilon: float, s_max: int, metrica: str = "ecm", metodo: str = "binaria", 
                  contador: Contador | None = None) -> TamanoMinimo:
    if metodo not in ("binaria", "lineal"):
        raise ValueError(f"método desconocido: {metodo!r}; opciones: ('binaria', 'lineal')")
    
    _validar(1, epsilon, metrica)
    c = contador if contador is not None else Contador()
    antes = c.total

    def oraculo(s: int) -> bool:
        return existe_expresion(datos, gramatica, s, epsilon, metrica, c).respuesta

    buscar = busqueda_binaria_minimo if metodo == "binaria" else busqueda_lineal_minimo
    r = buscar(oraculo, s_max)
    certificado = None
    if r.valor is not None:
        certificado = existe_expresion(datos, gramatica, r.valor, epsilon, metrica, c).certificado

    return TamanoMinimo(r.valor, certificado, r.llamadas, r.consultas, c.total - antes, metodo)