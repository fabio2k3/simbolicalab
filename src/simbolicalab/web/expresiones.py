from __future__ import annotations

import math
import re

from ..rs.operadores import OPERADORES
from ..rs.expresion import Const, Expr, Op, Var, tamano

MAX_LARGO = 300
MAX_NODOS = 63
MAX_PROFUNDIDAD = 40
MAX_CONSTANTE = 1e12

UNARIOS = tuple(n for n, o in OPERADORES.items() if o.aridad == 1)
BINARIOS = tuple(n for n, o in OPERADORES.items() if o.aridad == 2)

_RX = re.compile(
    r"\s*(?:(?P<num>(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?)"
    r"|(?P<id>[A-Za-z_][A-Za-z_0-9]*)"
    r"|(?P<sim>[-+*/(),]))"
)


class ErrorSintaxis(ValueError):
    """La fórmula no pertenece a la gramática permitida."""


def _tokens(texto: str) -> list[tuple[str, str, int]]:
    pos, salida = 0, []
    while True:
        m = _RX.match(texto, pos)
        if m is None:
            resto = texto[pos:]
            if resto.strip() == "":
                return salida
            ini = pos + (len(resto) - len(resto.lstrip()))
            raise ErrorSintaxis(f"carácter no permitido {texto[ini]!r} en la posición {ini}")
        salida.append((m.lastgroup or "", m.group(m.lastgroup or ""), m.start(m.lastgroup or "")))
        pos = m.end()


class _Parser:
    def __init__(self, toks: list[tuple[str, str, int]], variables: tuple[str, ...] | None) -> None:
        self.toks, self.i, self.variables = toks, 0, variables

    def _ver(self) -> tuple[str, str, int]:
        return self.toks[self.i] if self.i < len(self.toks) else ("fin", "", -1)

    def _sig(self) -> tuple[str, str, int]:
        t = self._ver()
        self.i += 1
        return t

    def _esperar(self, simbolo: str) -> None:
        t = self._sig()
        if t[1] != simbolo:
            raise ErrorSintaxis(f"se esperaba '{simbolo}'" + (f" en la posición {t[2]}" if t[2] >= 0 else " al final"))

    def parsear(self) -> Expr:
        e = self._expr(0)
        if self.i != len(self.toks):
            t = self._ver()
            raise ErrorSintaxis(f"sobra {t[1]!r} en la posición {t[2]}")
        return e

    def _expr(self, prof: int) -> Expr:
        if prof > MAX_PROFUNDIDAD:
            raise ErrorSintaxis("fórmula demasiado anidada")
        izq = self._term(prof)
        while self._ver()[0] == "sim" and self._ver()[1] in "+-":
            op = self._sig()[1]
            izq = Op(op, (izq, self._term(prof)))
        return izq

    def _term(self, prof: int) -> Expr:
        izq = self._factor(prof)
        while self._ver()[0] == "sim" and self._ver()[1] in "*/":
            op = self._sig()[1]
            izq = Op(op, (izq, self._factor(prof)))
        return izq

    def _factor(self, prof: int) -> Expr:
        if prof > MAX_PROFUNDIDAD:
            raise ErrorSintaxis("fórmula demasiado anidada")
        t = self._ver()
        if t[0] == "sim" and t[1] == "-":
            self._sig()
            if self._ver()[0] == "num":
                return Const(-self._numero(self._sig()))
            return Op("neg", (self._factor(prof + 1),))
        return self._primario(prof)

    @staticmethod
    def _numero(tok: tuple[str, str, int]) -> float:
        v = float(tok[1])
        if not math.isfinite(v) or abs(v) > MAX_CONSTANTE:
            raise ErrorSintaxis(f"constante fuera de rango ({tok[1]}); el máximo es {MAX_CONSTANTE:g}")
        return v

    def _primario(self, prof: int) -> Expr:
        tipo, val, pos = self._sig()
        if tipo == "num":
            return Const(self._numero((tipo, val, pos)))
        
        if tipo == "id":
            if self._ver()[1] == "(":
                if val not in UNARIOS:
                    raise ErrorSintaxis(f"función no permitida {val!r}; permitidas: {', '.join(UNARIOS)}")
                self._sig()
                arg = self._expr(prof + 1)
                if self._ver()[1] == ",":
                    raise ErrorSintaxis(f"{val} recibe un solo argumento")
                self._esperar(")")
                return Op(val, (arg,))
            if val in UNARIOS:
                raise ErrorSintaxis(f"falta el paréntesis después de {val!r}")
            if self.variables is not None and val not in self.variables:
                raise ErrorSintaxis(f"variable desconocida {val!r}; permitidas: {', '.join(self.variables)}")
            return Var(val)
        
        if tipo == "sim" and val == "(":
            e = self._expr(prof + 1)
            self._esperar(")")
            return e
        
        if tipo == "fin":
            raise ErrorSintaxis("la fórmula termina antes de tiempo")
        raise ErrorSintaxis(f"se esperaba un número, una variable o '(' en la posición {pos}, no {val!r}")


def parsear(texto: str, variables: tuple[str, ...] | None = None, max_nodos: int = MAX_NODOS, max_largo: int = MAX_LARGO) -> Expr:
    if not isinstance(texto, str):
        raise ErrorSintaxis("la fórmula debe ser texto")
    
    if len(texto) > max_largo:
        raise ErrorSintaxis(f"la fórmula excede {max_largo} caracteres")
    
    if texto.strip() == "":
        raise ErrorSintaxis("la fórmula está vacía")
    
    e = _Parser(_tokens(texto), variables).parsear()
    n = tamano(e)
    if n > max_nodos:
        raise ErrorSintaxis(f"la fórmula tiene {n} nodos; el máximo es {max_nodos}")
    return e


def variables_de(e: Expr) -> set[str]:
    if isinstance(e, Var):
        return {e.nombre}
    if isinstance(e, Op):
        return set().union(*(variables_de(h) for h in e.hijos))
    return set()


def arbol_de(e: Expr) -> dict:
    if isinstance(e, Const):
        return {"tipo": "const", "op": f"{e.valor:g}", "hijos": []}
    if isinstance(e, Var):
        return {"tipo": "var", "op": e.nombre, "hijos": []}
    return {"tipo": "op", "op": e.nombre, "hijos": [arbol_de(h) for h in e.hijos]}
