from __future__ import annotations

from typing import Iterator, Sequence
from dataclasses import dataclass
from fractions import Fraction


from ..rs.expresion import Const, Expr, Op, Var
from ..nucleo.contador import Contador

def nombres_de_variables(d: int) -> tuple[str, ...]:
    return tuple(f"x{j + 1}" for j in range(d))


@dataclass(frozen=True)
class InstanciaRSLineal:
    filas: tuple[tuple[int, ...], ...]
    ys: tuple[int, ...]
    con_constante: bool = False         

    def __post_init__(self) -> None:
        if not self.filas or len(self.filas) != len(self.ys):
            raise ValueError("se necesita al menos una observación y una etiqueta por fila")
        d = len(self.filas[0])
        if d < 1 or any(len(f) != d for f in self.filas):
            raise ValueError("todas las filas deben tener el mismo número d >= 1 de variables")
        if not all(isinstance(v, int) for f in self.filas for v in f) or not all(isinstance(y, int) for y in self.ys):
            raise ValueError("los datos deben ser enteros")

    @property
    def n(self) -> int:
        return len(self.filas)

    @property
    def d(self) -> int:
        return len(self.filas[0])


@dataclass(frozen=True)
class FuncionLineal:
    m: tuple[int, ...]
    c: Fraction = Fraction(0)

    def __post_init__(self) -> None:
        if any(not isinstance(v, int) or v < 0 for v in self.m):
            raise ValueError("las multiplicidades deben ser enteros no negativos")
        object.__setattr__(self, "c", Fraction(self.c))

    def __call__(self, x: Sequence[int]) -> Fraction:
        if len(x) != len(self.m):
            raise ValueError("el punto debe tener una coordenada por variable")
        return self.c + sum(mj * xj for mj, xj in zip(self.m, x))

    @property
    def hojas(self) -> int:
        return sum(self.m)

    def tamano_arbol(self) -> int:
        hojas = self.hojas + (1 if self.c != 0 else 0)
        return 2 * max(1, hojas) - 1

    def bits_certificado(self) -> int:
        return (sum(max(1, v.bit_length()) for v in self.m)
                + max(1, abs(self.c.numerator).bit_length()) + max(1, self.c.denominator.bit_length()))


def perdida_cero(f: FuncionLineal, inst: InstanciaRSLineal, contador: Contador | None = None) -> bool:
    if len(f.m) != inst.d:
        raise ValueError("la función y la instancia tienen distinto número de variables")
    if not inst.con_constante and (f.c != 0 or f.hojas == 0):
        return False                
    
    for fila, y in zip(inst.filas, inst.ys):
        if contador is not None:
            contador.tick(inst.d, "mul")
        if f(fila) != y:
            return False
    return True


def ajustar_multiplicidades(m: tuple[int, ...], inst: InstanciaRSLineal, contador: Contador | None = None) -> FuncionLineal | None:
    residuos = []
    for fila, y in zip(inst.filas, inst.ys):
        if contador is not None:
            contador.tick(inst.d, "mul")
        residuos.append(y - sum(mj * xj for mj, xj in zip(m, fila)))

    if inst.con_constante:
        return FuncionLineal(m, Fraction(residuos[0])) if len(set(residuos)) == 1 else None
    return FuncionLineal(m) if all(r == 0 for r in residuos) else None


def _composiciones(total: int, partes: int) -> Iterator[tuple[int, ...]]:
    if partes == 1:
        yield (total,)
        return
    
    for v in range(total + 1):
        for resto in _composiciones(total - v, partes - 1):
            yield (v,) + resto


@dataclass(frozen=True)
class RespuestaRS:
    respuesta: bool
    funcion: FuncionLineal | None
    candidatos: int


def decidir(inst: InstanciaRSLineal, max_hojas: int, contador: Contador | None = None) -> RespuestaRS:
    if max_hojas < 0:
        raise ValueError("max_hojas no puede ser negativo")
    
    candidatos = 0
    for h in range(0 if inst.con_constante else 1, max_hojas + 1):
        for m in _composiciones(h, inst.d):
            candidatos += 1
            if contador is not None:
                contador.tick(1, "candidato")
            f = ajustar_multiplicidades(m, inst, contador)
            if f is not None:
                return RespuestaRS(True, f, candidatos)
            
    return RespuestaRS(False, None, candidatos)



def a_expresion(f: FuncionLineal, variables: Sequence[str] | None = None) -> Expr:
    variables = variables or nombres_de_variables(len(f.m))
    hojas: list[Expr] = [Var(v) for v, mj in zip(variables, f.m) for _ in range(mj)]
    if f.c != 0:
        hojas.append(Const(float(f.c)))

    if not hojas:
        raise ValueError("una función sin hojas no tiene árbol")
    
    e = hojas[0]
    for h in hojas[1:]:
        e = Op("+", (e, h))
    return e


def desde_expresion(e: Expr, variables: Sequence[str]) -> FuncionLineal:
    m = [0] * len(variables)
    c = Fraction(0)

    def recorrer(x: Expr) -> None:
        nonlocal c
        match x:
            case Var(n):
                m[list(variables).index(n)] += 1
            case Const(v):
                c += Fraction(v)
            case Op("+", (a, b)):
                recorrer(a)
                recorrer(b)
            case _:
                raise ValueError(f"fuera del espacio lineal: {x!r}")

    recorrer(e)
    return FuncionLineal(tuple(m), c)