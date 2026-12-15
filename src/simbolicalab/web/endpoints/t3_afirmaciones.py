from __future__ import annotations

import json
from typing import Any

from ...intratabilidad import AFIRMACIONES, BATERIAS, Estado, correr, resumen_por_estado
from ...nucleo.garantia import Garantia
from ...nucleo.mapa import PROBLEMAS, clases_presentes, como_filas
from ..nucleo_api import Contexto, Param, Params, comprobacion, endpoint, limpiar

TEMA = "tema3"
CAP = "Afirmaciones, garantías y baterías"



@endpoint("t3_afirmaciones", TEMA, CAP, "Afirmaciones y su estado de verificación",
          "Lista cada afirmación que el proyecto usa (NP-dureza de la regresión simbólica, etc.) con su fuente, su Estado "
          "(publicada, preprint o manuscrito) y cuándo se consultó: solo las publicadas se presentan como hecho.",
          [Param("estado", "enum", "todas", opciones=("todas", *(e.value for e in Estado)), etiqueta="Filtrar por estado")])
def t3_afirmaciones(p: Params, ctx: Contexto) -> dict:
    lista = [a for a in AFIRMACIONES.values() if p.estado == "todas" or a.estado.value == p.estado]
    return {"afirmaciones": [{"id": a.id, "enunciado": a.enunciado, "fuente": a.fuente, "estado": a.estado, "es_hecho": a.es_hecho,
                              "url": a.url, "consultada": a.consultada, "notas": a.notas, "etiqueta": a.etiqueta()} for a in lista],
            "resumen_por_estado": resumen_por_estado()}


@comprobacion("t3_afirmaciones", "hay 4 afirmaciones; solo las publicadas son hecho; el manuscrito sobre ETH no se presenta como hecho")
def _c_afirmaciones(r: dict) -> bool:
    d = r["datos"]
    por_id = {a["id"]: a for a in d["afirmaciones"]}
    return (len(por_id) == 4 and d["resumen_por_estado"] == {"publicada": 2, "manuscrito": 1, "preprint": 1}
            and por_id["rs_np_dura"]["es_hecho"] and not por_id["eth_refutada_2026"]["es_hecho"]
            and por_id["eth_refutada_2026"]["estado"] == "manuscrito" and not por_id["rs_np_dura_steiner"]["es_hecho"]
            and all(a["es_hecho"] == (a["estado"] == "publicada") for a in por_id.values()))



@endpoint("t3_mapa", TEMA, CAP, "Mapa de garantías de los métodos",
          "Para cada método del catálogo: qué garantía da (exacto, aproximación, certificado o ninguna), qué pasa si se agota el "
          "presupuesto, su razón de aproximación, alcance, costo y fuente; y para cada problema, lo logrado frente a lo posible si P ≠ NP.",
          [Param("garantia", "enum", "todas", opciones=("todas", *(g.value for g in Garantia)), etiqueta="Filtrar por garantía")])
def t3_mapa(p: Params, ctx: Contexto) -> dict:
    filas = [f for f in como_filas() if p.garantia == "todas" or f["garantia"] == p.garantia]
    return {"metodos": filas,
            "problemas": [{"problema": q.problema, "lograda": q.lograda, "posible": q.posible, "justa": q.justa, "fuente": q.fuente,
                           "afirmaciones": list(q.afirmaciones)} for q in PROBLEMAS],
            "garantias": {g.value: g.descripcion for g in Garantia},
            "clases_presentes": sorted(g.value for g in clases_presentes()),
            "heuristicos": [f["id"] for f in como_filas() if f["garantia"] == "sin_garantia"]}


@comprobacion("t3_mapa", "recocido, genético y aleatorio no tienen garantía; el goloso de mochila tiene razón 2 y el FPTAS 1/(1-ε); bb es exacto o certificado")
def _c_mapa(r: dict) -> bool:
    m = {f["id"]: f for f in r["datos"]["metodos"]}
    return (all(m[i]["garantia"] == "sin_garantia" for i in ("recocido", "genetico", "aleatorio"))
            and m["mochila_golosa"]["garantia"] == "aproximacion" and m["mochila_golosa"]["razon"] == "2"
            and m["mochila_fptas"]["razon"] == "1/(1-ε)" and m["bb"]["garantia"] == "exacto" and m["bb"]["si_se_agota"] == "certificado"
            and {"recocido", "genetico", "aleatorio"} <= set(r["datos"]["heuristicos"]) and len(r["datos"]["problemas"]) == 4)



def _acotar(x: Any) -> Any:
    limpio = limpiar(x)
    texto = json.dumps(limpio, ensure_ascii=False)
    return limpio if len(texto) <= 2000 else {"truncado": texto[:1000] + "…"}


@endpoint("t3_baterias", TEMA, CAP, "Baterías: pruebas que delatan variantes defectuosas",
          "Cada batería ejecuta una variante CORRECTA y otra con un error plantado contra un oráculo: la correcta debe quedar en verde y "
          "la rota en rojo. Es la prueba de que las pruebas detectan el error.",
          [Param("ids", "lista", [b.id for b in BATERIAS], elemento="str", opciones=tuple(b.id for b in BATERIAS), min_items=1,
                 max_items=len(BATERIAS), etiqueta="Baterías a ejecutar")])
def t3_baterias(p: Params, ctx: Contexto) -> dict:
    por_id = {b.id: b for b in BATERIAS}
    filas = []
    for id_ in dict.fromkeys(p.ids):
        b = por_id[id_]
        r = correr(b)
        filas.append({"id": r.id, "variante": r.variante, "error_plantado": b.error_plantado, "se_delata_con": b.se_delata_con,
                      "entradas": r.entradas, "fallos_correcta": r.fallos_correcta, "fallos_rota": r.fallos_rota,
                      "correcta_en_verde": r.correcta_en_verde, "rota_en_rojo": r.rota_en_rojo, "ok": r.ok,
                      "primer_contraejemplo": _acotar(r.primer_contraejemplo)})
    return {"filas": filas, "total": len(filas), "ok": sum(f["ok"] for f in filas), "todas_ok": all(f["ok"] for f in filas)}


@comprobacion("t3_baterias", "en las 22 baterías la variante correcta sale en verde y la rota en rojo")
def _c_baterias(r: dict) -> bool:
    d = r["datos"]
    return d["total"] == len(BATERIAS) == 22 and d["todas_ok"] and all(f["correcta_en_verde"] and f["rota_en_rojo"] for f in d["filas"])
