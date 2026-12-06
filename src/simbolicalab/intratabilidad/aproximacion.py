from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence
import math

from ..tecnicas.ajuste_lineal import Proyector
from ..tecnicas.biblioteca import Termino, biblioteca_de_terminos, reducir_biblioteca
from ..tecnicas.matroides import producto
from ..tecnicas.seleccion_modelo import piso_de_error
from ..nucleo.contador import Contador
from ..nucleo.contrato import Resultado
from ..nucleo.garantia import Garantia, etiquetar
from ..rs.datos import Datos
from ..rs.gramatica import Gramatica
from ..conjuntos.oscilador import es_rejilla_uniforme
from ..solvers.bb import SolverBB
from ..solvers.combinado import SolverCombinado
from ..solvers.greedy import SolverGreedy


def cota_inferior_biblioteca(columnas: Sequence[Sequence[float]], y: Sequence[float], tol: float = 1e-9, contador: Contador | None = None) -> float:
    p = Proyector(y, tol, contador)
    for c in columnas:
        p.agregar(c)
    return p.error


@dataclass(frozen=True)
class Certificado:
    error: float
    cota_inferior: float
    brecha: float              
    brecha_relativa: float       
    razon: float | None            
    informativo: bool                 
    fuente: str
    en_el_piso: bool = False      


def certificar(error: float, cota_inferior: float, y: Sequence[float], piso: float | None = None, holgura: float | None = None, fuente: str = "") -> Certificado:
    n = len(y)
    media = sum(y) / n
    var = sum((v - media) ** 2 for v in y) / n
    piso = piso_de_error(y) if piso is None else piso
    holgura = 1e-8 * producto(y, y) / n if holgura is None else holgura
    if math.isnan(error) or math.isnan(cota_inferior) or cota_inferior < 0:
        raise ValueError("el error y la cota deben ser números, y la cota no puede ser negativa")
    
    if cota_inferior > error + holgura:
        raise ValueError(f"la cota ({cota_inferior:.6g}) supera el error de una solución real ({error:.6g}): "
                         "no es una cota inferior")
    
    cota = min(cota_inferior, error)
    brecha = error - cota if math.isfinite(error) else math.inf
    en_el_piso = error <= piso                       
    if en_el_piso:
        razon = 1.0
    else:
        razon = error / cota if cota > piso and math.isfinite(error) else None
    return Certificado(error, cota, brecha, brecha / max(var, 1e-300), razon, en_el_piso or cota > piso, fuente, en_el_piso)



def terminos_del_solver(solver: object, datos: Datos, gramatica: Gramatica, contador: Contador | None = None) -> list[Termino]:
    if not isinstance(solver, (SolverGreedy, SolverBB, SolverCombinado)):
        raise TypeError(f"no sé qué biblioteca usa {type(solver).__name__}")
    
    terminos, t = biblioteca_de_terminos(datos, gramatica, solver.max_tam, solver.cifras, contador)
    if isinstance(solver, SolverCombinado) and solver.espectral and len(datos) >= 8 and es_rejilla_uniforme(datos):
        terminos = terminos + solver._terminos_espectrales(datos, contador)[0]

    return [terminos[i] for i in reducir_biblioteca(terminos, solver.reduccion, solver.tol, contador)]



def certificar_resultado(solver: object, resultado: Resultado, datos: Datos, gramatica: Gramatica, contador: Contador | None = None) -> Certificado:
    terminos = terminos_del_solver(solver, datos, gramatica, contador)
    cota = cota_inferior_biblioteca([t.columna for t in terminos], datos.ys, solver.tol, contador)
    fuente = "ajuste con la biblioteca completa"
    if isinstance(solver, SolverBB) and resultado.detalle.get("cota_inferior", 0.0) > cota:
        cota, fuente = resultado.detalle["cota_inferior"], "branch and bound"

    return certificar(resultado.error, cota, datos.ys, fuente=fuente)


def aplicar_certificado(resultado: Resultado, cert: Certificado) -> Resultado:
    if not cert.informativo:
        return etiquetar(resultado, Garantia.SIN_GARANTIA, certificado="la cota está en el piso de ruido: no dice nada")
    return etiquetar(resultado, Garantia.CERTIFICADO, cota_inferior=cert.cota_inferior, brecha=cert.brecha,
                     brecha_relativa=cert.brecha_relativa, razon_certificada=cert.razon, fuente_de_la_cota=cert.fuente)