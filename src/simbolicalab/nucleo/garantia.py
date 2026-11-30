from __future__ import annotations

from .contrato import Resultado
from enum import Enum

class Garantia(str, Enum):
    EXACTO = "exacto"
    APROXIMACION = "aproximacion"
    CERTIFICADO = "certificado"
    SIN_GARANTIA = "sin_garantia"

    @property
    def descripcion(self) -> str:
        return _DESCRIPCIONES[self]


_DESCRIPCIONES = {
    Garantia.EXACTO: "devuelve el óptimo en toda entrada (puede tardar tiempo exponencial)",
    Garantia.APROXIMACION: "tiempo polinomial y costo a lo sumo `razon` veces el óptimo, en toda entrada",
    Garantia.CERTIFICADO: "sin razón para toda entrada, pero con una cota calculable del óptimo para esta entrada",
    Garantia.SIN_GARANTIA: "heurística: ninguna afirmación sobre su distancia al óptimo",
}


def etiquetar(resultado: Resultado, garantia: Garantia, **extra: object) -> Resultado:
    if garantia is Garantia.APROXIMACION and "razon" not in extra:
        raise ValueError("una aproximación debe declarar su razón: etiquetar(r, Garantia.APROXIMACION, razon=...)")
    
    resultado.detalle["garantia"] = garantia.value
    resultado.detalle.update(extra)
    return resultado


def garantia_de(resultado: Resultado) -> Garantia | None:
    valor = resultado.detalle.get("garantia")
    return None if valor is None else Garantia(valor)