from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any
from datetime import date
from . import VERSION, endpoints  
from . import nucleo_api as api
from .endpoints import t3_aleatorios as _ta
from .endpoints import comunes as _c


VISUALIZACION: dict[str, str] = {
    "datasets": "Dispersión de `puntos` + línea de `curva_ley` por conjunto; selector de conjunto.",
    "t1_oraculo": "Curva + puntos + residuos; barras (escala log) del número de fórmulas por tamaño; animación de `mejoras` (cada evento es una nueva mejor fórmula); comparación con la `referencia_media`.",
    "t1_espacio": "Gráfico de `log10_formulas` por tamaño (la explosión se ve como recta); tabla del mayor tamaño alcanzable por presupuesto.",
    "t1_pareto": "Nube tamaño-error (eje y logarítmico) con el frente resaltado; al elegir un punto del frente, su `curva` sobre `puntos`.",
    "t1_primalidad": "Tabla de divisiones por valor y gráfico log de divisiones frente a bits; tabla de tiempos (segundos y años) por tamaño en bits.",
    "t1_mochila_bits": "Barras de celdas frente a capacidad (log) anotando los bits de la capacidad: cada bit extra duplica el costo.",
    "t1_aritmetica": "Dos líneas log-y: operaciones uniformes frente a costo en bits, por k y por n de Fibonacci.",
    "t1_suma_contada": "Barras apiladas por categoría para cada n y la recta T(n) = a·n + b del `ajuste`.",
    "t1_hardware": "Mapa de calor clase de costo × factor de aceleración con `mayor_n`; barras de `ganancia`.",
    "t1_turing": "Animación de la cinta con el cabezal a partir de `traza.eventos`; tabla de `transiciones` resaltando la regla en uso.",
    "t1_ram_vs_turing": "Líneas log-log de pasos de Turing y comparaciones de RAM con sus `pendientes`; tabla de incrementos.",
    "t1_asintotica": "Curvas de f, g, c·g en escala log; marcador del primer contraejemplo; razones f/g en potencias de 2.",
    "t1_enumeracion": "Tabla por nivel (generadas frente a esperadas, ✓/✗); árbol de la fórmula consultada si se envió `formula`.",
    "t1_dedup": "Tabla de métodos con ✓/✗, conservadas y violaciones; barras de operaciones por método.",
    "t1_deteccion": "Barras de la tasa de detección por número de vecinos cercanos (0 = error invisible).",
    "t1_contador_binario": "Líneas de costo real, costo amortizado y potencial por incremento; la suma real queda bajo 4k.",
    "t1_arreglo_dinamico": "Una línea de costo real por política de reducción; escalones de capacidad frente a tamaño.",
    "t1_splay": "Dibujar `arbol_inicial` y `arbol_final` de cada heurística desde la lista plana; líneas de costo por acceso, splay frente a mover-a-la-raíz.",
    "t1_union_find": "Líneas de pasos acumulados por operación para las 5 configuraciones; tabla de propiedades P1-P3.",
    "t1_simetrias": "Barras de fórmulas frente a clases por tamaño; lista de clases de ejemplo.",
    "t1_cotas_orden": "Dibujar el árbol de decisión (`pregunta`/`si`/`no`); tabla de la cota frente al peor caso exacto.",
    "t1_adversario": "Tabla de algoritmos con la instancia que engaña a cada uno.",
    "t1_omision": "Barras del error al omitir las últimas k candidatas, marcando cuándo se pierde el óptimo.",
    "t1_conteo": "Barras de operaciones del conteo frente a comparaciones del mergesort y la cota ⌈log₂ n!⌉.",
    "t1_identificacion": "Histograma de `profundidad` de las candidatas; lista paso a paso del `camino` de consultas de la ley.",
    "t2_espectro": "Espectro (amplitud frente a frecuencia) con los picos marcados; serie + curva ajustada (`resultado.curva`).",
    "t2_alias": "Dos espectros superpuestos (original y submuestreado) con líneas verticales en la frecuencia verdadera y en la alias predicha.",
    "t2_multiplicar_fft": "Líneas log-log de operaciones frente a n para los tres algoritmos con sus `pendientes`; tabla del error de redondeo y de la variante defectuosa.",
    "t2_maestro": "Barras del trabajo por nivel del árbol de recursión; línea de las razones T/g; tabla de recurrencias clásicas.",
    "t2_matroides": "Animación del goloso con `goloso.pasos` (aceptado/rechazado); comparación del costo del goloso con el óptimo; mensaje del axioma violado.",
    "t2_goloso": "Lista de `pasos` con el error decreciente; comparación goloso/exacto; curva sobre puntos.",
    "t2_dp_tamano": "Barras por nivel (generadas, representantes, descartadas); frente de Pareto con la curva de cada punto; animación de `traza`.",
    "t2_biblioteca": "Tabla de términos con marcas por reducción; grupos de columnas paralelas; embudo ninguna → paralelas → base.",
    "t2_seleccion_modelo": "Curva BIC frente a k con el elegido marcado; fórmula final sobre los puntos.",
    "t2_ajuste_lineal": "Curva ajustada + puntos + residuos; tabla de coeficientes por término.",
    "t2_mochila": "Barras de valor y de operaciones por método; razón obtenida frente a garantizada; nodos del BB por variante.",
    "t2_flujo": "Grafo dirigido con `nodos` y `aristas` (flujo/capacidad; `capacidad: null` = infinita); animar cada evento `camino` de la traza y colorear al final los dos lados del corte; en modo subexpresiones, resaltar las compartidas.",
    "t2_mochila_terminos": "Barras de `ganancia` por columna con las elegidas resaltadas; error predicho frente a error real; curva ajustada.",
    "t3_afirmaciones": "Tarjetas con insignia por `estado` (publicada, preprint, manuscrito); solo `es_hecho` se presenta como hecho.",
    "t3_mapa": "Tabla de métodos con color por garantía; tabla de problemas (lograda, posible, justa).",
    "t3_baterias": "Semáforo por batería: verde si la variante correcta pasa, rojo si la rota se detecta; contraejemplo desplegable.",
    "t3_reduccion": "Matriz de la instancia de regresión simbólica; árbol del certificado; gráfico log del tamaño del árbol frente a bits del objetivo.",
    "t3_decision": "Líneas de las consultas de la búsqueda binaria frente a la lineal; comparación buscar frente a verificar; árbol del certificado.",
    "t3_parametro": "Gráfico log de fórmulas por tamaño con ρ; líneas costo frente a N y s; predicho frente a medido.",
    "t3_bb": "Barras de nodos, podados y hojas frente a combinaciones; cota inferior frente a error (brecha); curva ajustada.",
    "t3_mitm": "Barras (log) de operaciones por método; indicador de consistencia de las respuestas.",
    "t3_pseudopolinomial": "Línea log de operaciones frente a bits con pendiente 1 por bit.",
    "t3_aproximacion": "Dispersión de la razón obtenida por instancia con líneas de las garantías 2 y 1/(1−ε).",
    "t3_certificado": "Barra del error con la cota inferior y la brecha sombreada; etiqueta de garantía antes y después del certificado.",
    "t3_aleatorios": "Curvas de convergencia (una por semilla, eje y logarítmico); tasa de éxito con su intervalo de Wilson; AVISO de heurística siempre visible.",
    "t3_curva_exito": "Curva de la tasa frente al presupuesto con banda de Wilson; tabla de 1 − (1 − p)^k por número de reinicios; AVISO visible.",
    "t3_arboles": "Histograma de frecuencias observadas frente a la esperada; indicador χ²/gl ≈ 1.",
    "t3_monte_carlo": "Barra de la tasa de falsa equivalencia junto a la cota teórica; veredicto con su testigo.",
    "libre_resolver": "Puntos de ajuste + curva (con prolongación) + ley oculta si existe + residuos; `puntos_prueba` en otro color; panel con la garantía y el aviso si es heurístico.",
    "capstone_comparar": "Mapa de calor benchmark × solver con `matriz.error_prueba_relativo` (escala log) y los ganadores marcados; tabla de `resumen_por_solver`; con `curvas_de`, curvas de cada solver sobre ajuste y prueba.",
}

NOTAS: dict[str, str] = {
    "datasets": "`n` y `ruido` en `null` significan «el valor típico de cada conjunto» (el real usado está en `parametros_usados`). `curva_ley` es `null` si la ley no se puede evaluar.",
    "t1_oraculo": "`resultado.formula` es texto; `resultado.arbol` es `{tipo, op, hijos}`. `espacio.coincide` es `null` si se agotó el presupuesto. Los números de fórmulas por tamaño pueden pasar de 2^53 y llegan como texto.",
    "t1_espacio": "`formulas`, `acumuladas` y `costo_operaciones` pasan de 2^53 desde tamaños moderados y llegan como **texto**: usa `log10_formulas` para graficar o convierte con BigInt.",
    "t1_pareto": "`frente[].indice` apunta a la posición de la fórmula en la enumeración; `coincide_con_cuadratico` es `null` con más de 1500 fórmulas.",
    "t1_primalidad": "`anios` puede ser un número gigantesco (float): muéstralo en notación científica.",
    "t1_turing": "Cada evento de `traza` describe un paso: estado, posición del cabezal, símbolo leído, escrito y movimiento. Con una entrada inválida (símbolo fuera del alfabeto) responde 422 con `parametro: \"entrada\"`.",
    "t1_ram_vs_turing": "Las `pendientes` son entre filas consecutivas (hay `n-1`); `null` si `tamanos` no está en orden creciente.",
    "t1_asintotica": "`f` y `g` usan la variable `n`. `primer_contraejemplo` es `null` si la cota se cumple en todo el rango revisado.",
    "t1_enumeracion": "`formula` solo se rellena si se envía el parámetro `formula`; si no, es `null`.",
    "t1_dedup": "`indices` de cada método se recorta a 200. Con `fuente: formulas` la rejilla hace 3^k accesos por firma: por eso `puntos_firma` ≤ 6.",
    "t1_deteccion": "`primer_contraejemplo` se recorta a 60 firmas (`contraejemplo_truncado`).",
    "t1_contador_binario": "El potencial de cada paso se deduce de la definición costo amortizado = real + ΔΦ.",
    "t1_arreglo_dinamico": "`configuraciones` trae una entrada por política de reducción pedida, cada una con su `serie` completa.",
    "t1_splay": "Los árboles son listas planas `{raiz, nodos: [{clave, izq, der}]}` (un árbol degenerado tendría profundidad n y no cabe anidado). `lema_de_acceso.violaciones` vacío = el lema se cumple.",
    "t1_union_find": "`pasos_por_operacion` va en el orden de las operaciones (uniones y luego búsquedas). Solo `solo_rango` y `rango_y_compresion` cumplen las propiedades P1-P3.",
    "t1_cotas_orden": "`arbol_de_decision.arbol` está anidado: nodo `{pregunta: [i, j], si, no}`; las hojas traen el orden resultante.",
    "t1_identificacion": "`conjunto` limita `n` a 150 por costo. `ley` es `null` si la fórmula oculta no aparece entre las candidatas.",
    "t2_espectro": "Solo admite conjuntos en rejilla uniforme (`oscilador`, `ley_construida`); con otros responde 422 con `parametro: \"conjunto\"`. `espectro` trae N/2+1 puntos.",
    "t2_alias": "`frecuencia` debe ser menor que la de Nyquist del muestreo original; `coincide` compara el pico del espectro submuestreado con la alias predicha.",
    "t2_multiplicar_fft": "`pendientes` son entre filas consecutivas. `redondeo[].coeficientes_equivocados` crece con las cifras: la FFT con coma flotante deja de ser exacta.",
    "t2_maestro": "`caso.caso` es `raiz`, `empate` u `hojas`. `n` puede ser grande (b^exponente_n).",
    "t2_matroides": "En el caso `sin_intercambio` el axioma falla (`axiomas.cumple: false`) y el goloso paga más que el óptimo. En `por_pares` hay `discrepancia` entre la independencia por pares y la lineal.",
    "t2_goloso": "`exacto` es `null` (con advertencia) cuando la búsqueda exacta superaría ~3 s de trabajo estimado.",
    "t2_dp_tamano": "`costo.coincide` compara el costo real con `costo_predicho`. Con `ancho` se poda y aparece `sin_poda` para ver si se perdió el óptimo. `presupuesto` ≤ 4 M (la tabla guarda una firma de n valores por representante).",
    "t2_biblioteca": "`reducciones[].indices` apuntan a `terminos[].indice`. La reducción `base` tiene tantos términos como el rango.",
    "t2_seleccion_modelo": "`pasos[].elegido` marca el k elegido por BIC; `hacia_atras` es el resultado tras la eliminación hacia atrás.",
    "t2_ajuste_lineal": "Si no se envía `terminos` se usan `1`, `x` y `x * sqrt(x)` (con la variable del conjunto). Términos linealmente dependientes → 422.",
    "t2_mochila": "El BB con poda pero SIN ordenar por valor/peso puede devolver un valor subóptimo: en ese caso la fila sale con `garantia: sin_garantia`. `bb_variantes` muestra los nodos de las cuatro combinaciones ordenar/podar.",
    "t2_mochila_terminos": "`garantia` es `exacto`, `aproximacion` o `sin_garantia` (columnas no ortogonales). `perdida_relativa` mide cuánto del error inicial se pierde frente al exacto. `exacto` es `null` si la fuerza bruta superaría ~3 s.",
    "t2_flujo": "`modo: subexpresiones` usa `formulas`, `beneficios`, `costo_operador` y `variable`; `modo: red` usa `n_nodos`, `origenes`, `destinos`, `capacidades`, `origen` y `sumidero` (los parámetros del otro modo se ignoran). Dos subexpresiones son la misma solo si son sintácticamente iguales (`x + 1` y `1 + x` son distintas). Si varias selecciones empatan se devuelve la más pequeña. `seleccion` es `null` en modo red.",
    "t3_afirmaciones": "`estado` ∈ publicada, preprint, manuscrito. `etiqueta` es el texto listo para mostrar.",
    "t3_mapa": "`metodos[].si_se_agota` es la garantía que queda si el presupuesto se agota. `heuristicos` lista los métodos del catálogo sin garantía.",
    "t3_baterias": "`primer_contraejemplo` se recorta si ocupa más de 2000 caracteres (`{truncado}`). Con los valores por defecto ejecuta las 22 baterías (~3 s).",
    "t3_reduccion": "`rs.arbol` y `rs.formula` solo aparecen si el certificado tiene ≤ 30 hojas. `crecimiento_del_arbol` muestra el tamaño máximo del árbol para objetivos 2^b.",
    "t3_decision": "`verificacion.motivo` ∈ ok, mal_formada, demasiado_grande, error_alto. `certificado` (parámetro) permite probar una fórmula propia.",
    "t3_parametro": "`rho` es la razón asintótica del crecimiento del espacio. `perfil[].medido` es `null` para tamaños mayores que `medir_hasta`.",
    "t3_bb": "`bb.garantia` es `exacto` si terminó y `certificado` si se agotó el presupuesto (entonces `cota_inferior` y `brecha` certifican cuánto podría mejorar). Con pocos puntos frente a términos el BB evalúa menos hojas pero puede gastar más operaciones que la fuerza bruta.",
    "t3_mitm": "Los métodos que no caben se omiten con una advertencia: fuerza bruta con n > 18 y DP con objetivo > 200 000. Por defecto el objetivo 306 es una instancia imposible (el peor caso de la fuerza bruta).",
    "t3_pseudopolinomial": "`log2_operaciones_por_bit` ≈ 1: cada bit extra del objetivo duplica el costo.",
    "t3_aproximacion": "La primera fila (`clasica`) es la instancia donde el goloso queda en 160 frente al óptimo 220. `todas_cumplen` resume si ninguna razón obtenida superó la garantizada.",
    "t3_certificado": "`garantia_del_solver` es la del método y `garantia_con_certificado` la que queda tras aplicar el certificado (`certificado` si es informativo). `razon` puede ser muy grande si la cota es floja.",
    "t3_aleatorios": "HEURÍSTICA SIN GARANTÍA. `convergencia` es una lista (una por semilla) de pares `[operaciones, error]`. `semilla` es la del conjunto de datos y `semilla_busqueda` la de las corridas. Se rechaza con 422 si `n_semillas × presupuesto` pasa de 12 M o si calcular el óptimo de referencia pasa de 6 M operaciones.",
    "t3_curva_exito": "HEURÍSTICA SIN GARANTÍA. `reinicios.reinicios_necesarios` es `null` si p = 0. Las probabilidades salen de tasas estimadas con pocas corridas: léelas con su intervalo.",
    "t3_arboles": "El χ² solo se calcula con n_s ≤ 2000 y al menos 5 muestras esperadas por fórmula; si no, `chi2` es `null` y hay `aviso_chi2`.",
    "t3_monte_carlo": "Solo fórmulas polinomiales (+, −, ·, neg) en la variable `x`; otras dan 422 con `parametro: \"e1\"` o `\"e2\"`. `p` es un texto con el primo.",
    "libre_resolver": "`semilla` es la del ruido del conjunto y `semilla_busqueda` la de los solvers aleatorios. El espectral sin rejilla uniforme no falla: devuelve `resultado.formula: null` y el motivo en `advertencias`. `heuristico` indica si el solver elegido no tiene garantía (y entonces hay `aviso`).",
    "capstone_comparar": "`filas` tiene una fila por (benchmark, solver); `matriz` trae las mismas cifras como matrices benchmark × solver listas para un mapa de calor (`null` donde no hay prueba o fórmula). `presupuesto_total` corta la petición con 422 `presupuesto_agotado`. Los ganadores son un diccionario benchmark → solver. `curvas` es `null` salvo que se pida `curvas_de`; entonces es `{benchmark, dominio: [a, b], limite_ajuste, ley: Serie | null, por_solver: {solver: Serie | null}}` con las curvas sobre ajuste y prueba (`null` si el solver no halló fórmula).",
}


def _valor(v: Any) -> str:
    return json.dumps(v, ensure_ascii=False)


def _escalar(v: Any) -> str:
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "bool"
    if isinstance(v, int):
        return "int"
    if isinstance(v, float):
        return "num"
    return "texto"


def _elemento(v: list) -> Any:
    if v and all(isinstance(x, dict) for x in v):
        fusion: dict[str, Any] = {}
        for x in v:
            for k, val in x.items():
                if k not in fusion or (fusion[k] is None and val is not None):
                    fusion[k] = val
        return fusion
    if v and all(isinstance(x, list) and x and all(not isinstance(y, (dict, list)) for y in x) for x in v) and len({len(x) for x in v}) == 1:
        return [next((x[i] for x in v if x[i] is not None), None) for i in range(len(v[0]))]  # matriz: primer valor no nulo por columna
    return v[0]


def _forma_con_nombre(v: Any) -> str | None:
    if isinstance(v, list) and v and all(isinstance(x, dict) for x in v[:3]):
        claves = set(v[0])
        if claves == {"x", "y"}:
            return f"Serie × {len(v)}"
        if claves == {"x", "y", "observado", "predicho"}:
            return f"Residuos × {len(v)}"
    
    if isinstance(v, dict):
        claves = set(v)
        if claves == {"tipo", "op", "hijos"}:
            return "ArbolFormula"
        if claves == {"eventos", "truncada", "total"}:
            return "Traza"
        if claves == {"texto", "valor"}:
            return "Fraccion"
        if claves == {"raiz", "nodos"}:
            return "ArbolPlano"
    return None


def _mapa_homogeneo(v: Any) -> bool:
    return (isinstance(v, dict) and len(v) >= 3 and all(isinstance(x, dict) and x for x in v.values())
            and len({tuple(x) for x in v.values()}) == 1 and _forma_con_nombre(v) is None)


def _inline(v: Any, prof: int = 0) -> str:
    if (nombre := _forma_con_nombre(v)) is not None:
        return nombre
    if isinstance(v, dict):
        if not v:
            return "{}"
        if prof >= 5:
            return "{…}"
        items = list(v.items())[:12]
        return "{" + ", ".join(f"{k}: {_inline(x, prof + 1)}" for k, x in items) + (", …" if len(v) > 12 else "") + "}"
    
    if isinstance(v, list):
        if not v:
            return "[]"
        if all(not isinstance(x, (dict, list)) for x in v):
            tipos = [_escalar(x) for x in v]
            if len(v) <= 3 and len(set(tipos)) > 1: 
                return "[" + ", ".join(tipos) + "]"
            return f"[{next((t for t in tipos if t != 'null'), 'null')}] × {len(v)}"
        return f"[{_inline(_elemento(v), prof + 1)}] × {len(v)}"
    return _escalar(v)


def esquema(v: Any, clave: str | None = None, ind: int = 0) -> list[str]:
    pre = " " * ind + (f"{clave}: " if clave is not None else "")
    corto = _inline(v)
    
    if not isinstance(v, (dict, list)) or (len(pre) + len(corto) <= 110 and not _mapa_homogeneo(v)) or _forma_con_nombre(v) is not None:
        return [pre + corto]
    
    if _mapa_homogeneo(v):
        claves = list(v)
        lineas = [pre + f"{{ <clave>: ... }}   // {len(claves)} claves: {', '.join(claves[:12])}{', …' if len(claves) > 12 else ''}"]
        return lineas + esquema(_elemento(list(v.values())), "<clave>", ind + 2)
    
    if isinstance(v, dict):
        lineas = [pre + "{"]
        for k, x in list(v.items())[:24]:
            lineas += esquema(x, k, ind + 2)
        if len(v) > 24:
            lineas.append(" " * (ind + 2) + f"… (+{len(v) - 24} claves)")
        return lineas + [" " * ind + "}"]
    return [pre + "["] + esquema(_elemento(v), None, ind + 2) + [" " * ind + f"] × {len(v)}"]


def _recortar(v: Any, prof: int = 0) -> Any:
    if isinstance(v, dict):
        if prof >= 5:
            return "{…}"
        return {k: _recortar(x, prof + 1) for k, x in list(v.items())[:14]} | ({"…": f"+{len(v) - 14} claves"} if len(v) > 14 else {})
    
    if isinstance(v, list):
        n = 1 if v and isinstance(v[0], (dict, list)) else 2  # los elementos compuestos ya se describen en el esquema
        return [_recortar(x, prof + 1) for x in v[:n]] + (["…"] if len(v) > n else [])
    
    if isinstance(v, float):
        return float(f"{v:.5g}")
    
    if isinstance(v, str) and len(v) > 70:
        return v[:67] + "…"
    return v



def _json_bonito(v: Any, ind: int = 0) -> list[str]:
    pre = " " * ind
    corto = _valor(v)
    if len(corto) + ind <= 100 or not isinstance(v, (dict, list)):
        return [pre + corto]
    if isinstance(v, dict):
        lineas = [pre + "{"]
        items = list(v.items())
        for i, (k, x) in enumerate(items):
            sub = _json_bonito(x, ind + 2)
            sub[0] = " " * (ind + 2) + _valor(k) + ": " + sub[0].lstrip()
            if i < len(items) - 1:
                sub[-1] += ","
            lineas += sub
        return lineas + [pre + "}"]
    
    lineas = [pre + "["]
    for i, x in enumerate(v):
        sub = _json_bonito(x, ind + 2)
        if i < len(v) - 1:
            sub[-1] += ","
        lineas += sub
    return lineas + [pre + "]"]


def _buscar_trazas(v: Any, ruta: str = "datos") -> list[tuple[str, dict]]:
    if isinstance(v, dict):
        if {"eventos", "truncada", "total"} <= set(v):
            return [(ruta, v)]
        return [t for k, x in v.items() for t in _buscar_trazas(x, f"{ruta}.{k}")]
    if isinstance(v, list):
        return [t for x in v[:1] for t in _buscar_trazas(x, ruta + "[]")]
    return []


def _celda(t: str) -> str:
    return t.replace("|", "\\|").replace("\n", " ")


AYUDA_ESTANDAR = {  
    "presupuesto": {api.param_presupuesto().ayuda: "Tope de operaciones del solver (1.9)."},
    "max_eventos": {api.param_max_eventos().ayuda: "Eventos de traza devueltos (1.8)."},
    "semilla": {api.param_semilla().ayuda: "Semilla reproducible (1.9)."},
}


def _tabla_parametros(params: list[dict]) -> list[str]:
    if not params:
        return ["Sin parámetros: se llama con cuerpo vacío o `{}`.", ""]
    lineas = ["| Parámetro | Tipo | Defecto | Rango / opciones | Ayuda |", "|---|---|---|---|---|"]
    for q in params:
        tipo = q["tipo"] + (f"<{q['elemento']}>" if q["tipo"] == "lista" else "")
        if q["obligatorio"]:
            defecto = "**obligatorio**"
        elif q["defecto"] is None:
            defecto = "`null` (opcional)"
        else:
            d = _valor(q["defecto"])
            defecto = "`" + (d if len(d) <= 60 else d[:57] + "…") + "`"
        
        if q["tipo"] in ("int", "float"):
            rango = _rango(q["minimo"], q["maximo"])
        elif q["tipo"] == "enum":
            rango = ", ".join(f"`{o}`" for o in q["opciones"])
        elif q["tipo"] == "lista":
            rango = f"{q['min_items']}–{q['max_items']} elementos"
            if q.get("elemento") == "str" and q["opciones"]:
                rango += "; opciones: " + ", ".join(f"`{o}`" for o in q["opciones"])
            elif q["minimo"] is not None or q["maximo"] is not None:
                rango += "; cada uno " + _rango(q["minimo"], q["maximo"])
        elif q["tipo"] == "csv":
            rango = f"{q['min_items']}–{q['max_items']} puntos"
        elif q["tipo"] == "expr":
            rango = f"≤ {q['max_largo']} caracteres" + (f"; variable: {', '.join(f'`{o}`' for o in q['opciones'])}" if q["opciones"] else "")
        elif q["tipo"] == "bool":
            rango = "`true` / `false`"
        else:
            rango = f"≤ {q.get('max_largo', 1000)} caracteres"
        
        ayuda = AYUDA_ESTANDAR.get(q["nombre"], {}).get(q["ayuda"]) or q["ayuda"] or q["etiqueta"]
        lineas.append(f"| `{q['nombre']}` | {tipo} | {defecto} | {_celda(rango)} | {_celda(ayuda)} |")
    return lineas + [""]


def _rango(a: Any, b: Any) -> str:
    f = lambda x: f"{x:g}" if isinstance(x, float) else str(x)  # noqa: E731
    if a is not None and b is not None:
        return f"{f(a)} … {f(b)}"
    return f"≥ {f(a)}" if a is not None else (f"≤ {f(b)}" if b is not None else "—")


GRUPOS = [  
    ("Conjunto de datos (completo)", _c.params_conjunto(True)),
    ("Conjunto de datos", _c.params_conjunto(False)),
    ("Hiperparámetros de heurísticas aleatorias", _ta._hiperparametros()),
    ("Solvers", _c.params_solvers()),
    ("Gramática", _c.params_gramatica()),
    ("Métrica", [_c.param_metrica()]),
]
_CAMPOS_RANGO = ("tipo", "minimo", "maximo", "opciones", "elemento", "min_items", "max_items", "max_largo")


def _compatible(canonico: dict, real: dict) -> bool:
    return all(canonico.get(k) == real.get(k) for k in _CAMPOS_RANGO)


def _parametros_md(params: list[dict]) -> list[str]:
    por_nombre = {q["nombre"]: q for q in params}
    usados: set[str] = set()
    lineas = []
    
    for nombre, grupo in GRUPOS:
        canon = [q.a_dict() for q in grupo]
        if not all(g["nombre"] in por_nombre and g["nombre"] not in usados for g in canon):
            continue
        compat = [g for g in canon if _compatible(g, por_nombre[g["nombre"]])]
        if len(compat) < 2 and len(canon) > 1:
            continue
        diffs = [f"`{g['nombre']}`=`{_valor(por_nombre[g['nombre']]['defecto'])}`" for g in compat if por_nombre[g["nombre"]]["defecto"] != g["defecto"]]
        usados |= {g["nombre"] for g in compat}
        nombres = ", ".join(f"`{g['nombre']}`" for g in compat)
        lineas.append(f"- Grupo **{nombre}** (sección 1.10): {nombres}." + (f" Defectos distintos de los del grupo: {', '.join(diffs)}." if diffs else ""))
    
    propios = [q for q in params if q["nombre"] not in usados]
    return (lineas + [""] if lineas else []) + _tabla_parametros(propios) if propios else lineas + [""]


def _grupos_md() -> list[str]:
    lineas = ["### 1.10 Definición exacta de cada grupo de parámetros", "",
              "Las tablas de cada endpoint (sección 6) no repiten estos grupos: solo indican qué grupos incluyen y qué defectos cambian. "
              "Rangos, opciones y ayudas son idénticos en todos los endpoints que incluyen el grupo (salvo que la fila aparezca aparte en su tabla).", ""]
    
    for nombre, grupo in GRUPOS:
        lineas += [f"**{nombre}**", ""] + _tabla_parametros([q.a_dict() for q in grupo])
    return lineas


CABECERA = """# SimbólicaLab · API del backend

> Documento **generado** con `python -m simbolicalab.web.generar_api` a partir de la ejecución real de los {n} endpoints (versión {version}, {fecha}).
> Las tablas de parámetros, las formas de `datos`, los ejemplos, los costos y los tiempos salen del catálogo y de la ejecución, no están escritos a mano.
> Es la **única** referencia que necesita la interfaz: además, `GET /api/_catalogo` devuelve en tiempo de ejecución todo lo de las tablas de parámetros.

## 0. Resumen en diez líneas

1. Servidor `http.server`, solo `127.0.0.1` por defecto. `python -m simbolicalab.web [puerto]` (8000 por defecto).
2. `GET /` y cualquier ruta **sin extensión** devuelven `static/index.html` (la interfaz puede usar rutas por hash o history). Un archivo con extensión que no existe da 404 JSON.
3. `GET /api/_catalogo` → catálogo completo (endpoints, parámetros, presets, límites). `GET /api/_salud` → `{ok, version, hora, endpoints}`.
4. `POST /api/<endpoint>` con cuerpo JSON (o vacío = parámetros por defecto). Todos los endpoints responden con la **misma envoltura**.
5. Todo parámetro se valida **antes** de calcular: fuera de rango → 422 con el nombre del parámetro y el rango válido.
6. `costo` cuenta operaciones del paquete (no segundos): es la idea central del curso. Es `null` si el endpoint no cuenta operaciones.
7. Todo lo aleatorio es **determinista** dada su `semilla` (y, donde hay solvers aleatorios, su `semilla_busqueda`); ambas se devuelven en `parametros`.
8. Los endpoints heurísticos llevan `heuristico: true` en el catálogo y `datos.garantia = "sin_garantia"` + `datos.aviso`: la interfaz debe mostrarlo siempre.
9. Cada petición tiene un **tiempo límite** (20 s por defecto): si se excede, 504 y el servidor sigue vivo.
10. No hay dependencias externas ni `eval`: las fórmulas del usuario se interpretan con un parser seguro (lista blanca).

## 1. Convenciones generales

### 1.1 Envoltura uniforme

Éxito (HTTP 200) — respuesta real de `POST /api/t1_oraculo` con cuerpo vacío (`datos` abreviado, se describe en la sección 6):

```json
{ejemplo_exito}
```

- `parametros` repite lo que se usó realmente: las fórmulas vuelven como texto, las listas como arrays y los CSV como pares `[x, y]`.
- `costo` es `null` si el endpoint no cuenta operaciones; si no, `operaciones` es la suma de todos los contadores de la petición y `por_categoria` suma exactamente `operaciones`.
- `tiempo_ms` es el tiempo de cálculo en el servidor (no incluye red ni cola).
- `advertencias` es siempre una lista (vacía si no hay): muéstralas cerca del resultado.

Error — respuesta real de `POST /api/datasets` con `{{"n": 99999}}` (HTTP 422):

```json
{ejemplo_error}
```

`mensaje` está en español y es presentable tal cual. `parametro` es el nombre del control culpable o `null`.

### 1.2 Códigos HTTP y tipos de error

| HTTP | `error.tipo` | Cuándo | Qué hacer en la interfaz |
|---|---|---|---|
| 400 | `cuerpo_invalido` | Cuerpo no es JSON válido, no es un objeto, o trae NaN/Infinity | Bug del front: no debería ocurrir |
| 404 | `no_encontrado` | Endpoint o archivo estático inexistente | Bug del front o catálogo desactualizado |
| 405 | `metodo_no_permitido` | GET sobre un endpoint (solo POST), POST sobre `_catalogo`/`_salud` | Bug del front |
| 413 | `cuerpo_demasiado_grande` | Cuerpo > 1 MB | Reducir los datos subidos |
| 422 | `parametro_invalido` | Parámetro desconocido, de tipo incorrecto o fuera de rango; `parametro` lo nombra | Marcar ese control con `mensaje` |
| 422 | `entrada_invalida` | Los parámetros son válidos uno a uno pero el paquete rechaza la combinación (p. ej. datos degenerados); `parametro` puede ser un nombre o `null` | Mostrar `mensaje` junto al formulario |
| 422 | `presupuesto_agotado` | El presupuesto de operaciones se agotó y el endpoint no puede devolver resultado parcial | Sugerir subir `presupuesto` (si hay margen) o reducir tamaño |
| 422 | `error_numerico` | Desbordamiento o división por cero | Reducir parámetros |
| 422 | `respuesta_demasiado_grande` | La respuesta pasaría de 8 MB | Reducir parámetros |
| 500 | `error_interno` | Error del servidor; el mensaje trae una referencia (`ref. xxxxxxxx`) que aparece en la consola del servidor | Mostrar la referencia; no reintentar en bucle |
| 500 | `worker_caido` | El proceso de cálculo murió | Reintentar una vez |
| 503 | `servidor_ocupado` | Los procesos de cálculo siguen ocupados tras esperar el tiempo límite | Reintentar con espera |
| 504 | `tiempo_agotado` | El cálculo superó el tiempo límite y se canceló | Ver sección 4 |

### 1.3 Límites

{limites}

- **Presupuesto de operaciones:** el máximo por defecto de `presupuesto` es el de la tabla, pero cada endpoint fija el suyo (4 M en los que usan programación dinámica por la memoria, 60 M en `t3_mitm`…); mira siempre el `maximo` del parámetro en el catálogo.
- **Tiempo límite por petición:** `GET /api/_catalogo` → `limites.tiempo_limite_s` (20 por defecto, configurable con `--limite`). Con los valores por defecto ninguna petición pasa de unos 3 s en el equipo de pruebas.
- **Peor caso:** con parámetros al máximo, todos los endpoints medidos responden en ≤ 10 s o cortan antes con un 422 explicativo.

### 1.4 Tiempo límite y procesos de cálculo

Cada petición se ejecuta en un proceso hijo (método `spawn`, igual en Windows, Linux y macOS) de un pequeño pool de 2 procesos (`--trabajadores`). Si un cálculo excede el límite, el proceso se termina, se repone otro y el servidor responde 504 sin caerse. **Cerrar la conexión desde el navegador no cancela el cálculo** en el servidor: sigue hasta terminar o hasta el límite. Por eso conviene no lanzar más de 2 peticiones en paralelo y usar *debounce* (~300 ms) con deslizadores.

### 1.5 Tipos de parámetro y cómo enviarlos

| `tipo` | Se envía como | Notas |
|---|---|---|
| `int` | número JSON entero | También acepta `3.0` y `"3"`. Rango en `minimo`/`maximo`. |
| `float` | número JSON | Siempre finito. |
| `bool` | `true` / `false` | Solo booleanos JSON. |
| `str` | texto | Con `max_largo`. |
| `enum` | texto exactamente igual a una de `opciones` | Usa un `<select>`. |
| `lista` | array JSON (o texto separado por comas) | `elemento` = `int`, `float` o `str`; `minimo`/`maximo`/`opciones` valen para **cada elemento**; `min_items`/`max_items` para la longitud. |
| `csv` | texto con una pareja `x,y` por línea (separadores `,` `;` tab o espacio; cabecera opcional) **o** array de pares `[x, y]` / `{{"x":..,"y":..}}` | Máximo `max_items` puntos (5000 por defecto). |
| `expr` | texto con una fórmula | Gramática segura: números, variables, `+ - * /`, paréntesis, `-x` y las funciones `sqrt log exp neg sin cos`. Sin `^`, sin `**`, sin llamadas a nada más. Se rechaza con 422 si no cumple. `opciones` = variables permitidas. |

Un parámetro ausente o `null` toma su defecto. Un parámetro **desconocido** da 422 (así se detectan errores de escritura). Los parámetros `opcional` pueden quedar en `null`.

### 1.6 Construir los controles desde el catálogo

`GET /api/_catalogo` devuelve:

```text
{{ version, temas: [{{id, titulo}}], limites: {{...}}, presets: [...],
   endpoints: [{{ nombre, ruta, metodo: "POST", tema, capitulo, titulo, descripcion, heuristico, aviso, cuenta_operaciones,
                 parametros: [{{ nombre, tipo, defecto, minimo, maximo, opciones, etiqueta, ayuda, obligatorio,
                                 elemento?, min_items?, max_items?, max_largo? }}] }}] }}
```

No hace falta fijar nada a mano: `etiqueta` y `ayuda` son el texto del control, `defecto` el valor inicial, `minimo`/`maximo` los límites del deslizador. El campo `tema` agrupa la navegación (`tema1`, `tema2`, `tema3`, `libre`, `capstone`, `auxiliar`).

### 1.7 Serialización

- `Fraction` → `{{"texto": "1/3", "valor": 0.333…}}`. Números no finitos (NaN, ±∞) → `null`.
- Enteros mayores que 2^53 → **texto** (para no perder precisión en JavaScript). Si un campo numérico puede ser enorme, trátalo como texto o con `BigInt`.
- Fórmulas → texto con la sintaxis del paquete (p. ej. `a * sqrt(a)`); las constantes pueden aparecer con paréntesis redundantes.
- Conjuntos → listas ordenadas; claves no textuales de un diccionario → texto; enumeraciones → su valor (`"exacto"`, `"sin_garantia"`…).
- Las **trazas** y los **árboles** tienen forma fija (siguiente sección).

### 1.8 Formas comunes en `datos` (el esquema de cada endpoint las abrevia con estos nombres)

| Nombre en el esquema | Estructura |
|---|---|
| `Serie × n` | `[{{"x": num, "y": num}}]` (`puntos`, `curva`, `curva_ley`, `puntos_prueba`, `ley.curva`…). Un `y` puede ser `null` si la fórmula no está definida ahí: corta la línea. |
| `Residuos × n` | `[{{"x", "y", "observado", "predicho"}}]` con `y` = observado − predicho. |
| `ArbolFormula` | `{{"tipo": "op"\\|"var"\\|"const", "op": "+", "hijos": [...]}}`. Las hojas tienen `hijos: []`. |
| `ArbolPlano` (splay) | `{{"raiz": clave, "nodos": [{{"clave", "izq", "der"}}]}}` con `null` si no hay hijo. |
| `Traza` | `{{"eventos": [{{"tipo": "...", ...campos}}], "truncada": bool, "total": int}}`. Se limita con `max_eventos` (≤ 5000); `truncada: true` significa que hay más pasos de los devueltos. Los campos de cada tipo de evento se listan en cada endpoint. |
| `Fraccion` | `{{"texto": "1/3", "valor": 0.333…}}` |
| Árbol de decisión | `{{"pregunta": [i, j], "si": ..., "no": ...}}` anidado (solo `t1_cotas_orden`). |
| Convergencia | `[[ [operaciones, error], ... ], ...]`: una lista por semilla. |
| Intervalo de Wilson | `[inferior, superior]` de la tasa de éxito. |
| Garantía | `"exacto"`, `"aproximacion"`, `"certificado"` o `"sin_garantia"`. |

### 1.9 Grupos de parámetros que se repiten

| Grupo | Parámetros | Significado |
|---|---|---|
| **Conjunto de datos** | `conjunto`, `n`, `ruido`, `semilla` | `conjunto` ∈ `kepler_real`, `kepler_sintetico`, `oscilador`, `contraejemplo_poda` (y en el laboratorio también `ley_construida`, `personalizado`). `kepler_real` y `contraejemplo_poda` ignoran `n`, `ruido` y `semilla`. `n` por defecto 30 (128 para el oscilador en los presets). `ruido` es relativo (0.02 = 2 %). `semilla` fija el ruido. |
| **Conjunto completo** (`libre_resolver`, `t2_espectro`, …) | los anteriores + `amplitud`, `frecuencia`, `paso`, `amortiguamiento` (oscilador), `expresion`, `variable`, `x_min`, `x_max` (ley construida), `puntos`, `nombre_x` (personalizado) | Para `ley_construida` los datos son `n` puntos equiespaciados de `x_min` a `x_max`. Para `personalizado`, `puntos` es CSV o lista de pares. |
| **Gramática** | `constantes`, `unarios`, `binarios` | Hojas y operadores con los que se construyen las fórmulas. Defecto: constantes 1 y 2, unario `sqrt`, binarios `+ - * /`. La variable es la del conjunto (`a` en Kepler, `t` en el oscilador, `x` en los demás). |
| **Solvers** | `max_tam`, `k`, `m_frecuencias`, `k_max`, `pasos`, `poblacion`, `generaciones`, `semilla_busqueda` | Hiperparámetros del catálogo de solvers. |
| **Métrica** | `metrica` ∈ `ecm`, `relativo` | `relativo` no admite datos con y = 0. |
| **Presupuesto** | `presupuesto` | Máximo de operaciones del solver; al agotarse suele devolverse lo mejor hallado con una advertencia. |
| **Traza** | `max_eventos` | Cuántos eventos de la traza se devuelven. |
| **Semillas** | `semilla` (datos) y `semilla_busqueda` (solvers aleatorios) | En `libre_resolver`, `t3_aleatorios` y `t3_curva_exito` son **dos** semillas distintas. En `capstone_comparar` la única semilla es `semilla`. |

"""

PRESETS_Y_ERRORES = """## 3. Presets de datos

Los presets son valores sugeridos de los parámetros del grupo **Conjunto de datos** para rellenar un formulario con un clic. Para aplicar uno a un endpoint, envía solo las claves del preset que ese endpoint declare en su catálogo.

{tabla_presets}

## 4. Cómo manejar errores, presupuesto agotado y el 504 desde el front

```js
async function llamar(nombre, cuerpo = {}) {
  let r, j;
  try {
    r = await fetch(`/api/${nombre}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(cuerpo) });
    j = await r.json();
  } catch (e) {                                   // servidor caído o sin red
    return { ok: false, error: { tipo: 'red', mensaje: 'No se pudo contactar con el servidor.', parametro: null } };
  }
  return j;                                       // { ok:true, ... } o { ok:false, error:{ tipo, mensaje, parametro } }
}
```

Reglas recomendadas:

1. **Siempre** mira `j.ok`; no uses solo el código HTTP. El cuerpo del error tiene la misma forma en todos los códigos.
2. **422 `parametro_invalido`**: marca el control cuyo nombre es `error.parametro` y muestra `error.mensaje` (ya incluye el rango válido). No reintentes.
3. **422 `presupuesto_agotado`**: ofrece subir `presupuesto` hasta su `maximo` (del catálogo) o bajar `max_tam`, `n` o el número de solvers/benchmarks. Los endpoints que sí pueden devolver un resultado parcial responden **200** con una entrada en `advertencias` y `agotado: true` en el resultado: muéstralo como «resultado parcial».
4. **504 `tiempo_agotado`**: el cálculo se canceló en el servidor. Muestra el mensaje y sugiere reducir lo que más cuesta: `presupuesto`, `max_tam`, `n`, `n_semillas`, `pasos`, `poblacion`, `generaciones`, `tamanos`. **No reintentes automáticamente** con los mismos parámetros. El servidor sigue vivo: la siguiente petición funciona.
5. **503 `servidor_ocupado`**: espera 1-2 s y reintenta una vez (los dos procesos de cálculo estaban ocupados).
6. **500 `error_interno`**: muestra `mensaje` (lleva una referencia para buscarla en la consola del servidor). Nunca trae trazas.
7. **Concurrencia**: como mucho 2 peticiones de cálculo a la vez; con deslizadores, *debounce* de ~300 ms y descarta las respuestas viejas (compara un contador de petición). Cancelar el `fetch` no cancela el cálculo.
8. **Estados vacíos**: algunos resultados llegan con valores `null` (p. ej. `resultado.formula` si el solver no halló fórmula, `exacto` si no se pudo calcular). Cada `null` relevante viene explicado en `advertencias`.
9. **Cálculos largos conocidos** (> 1 s con los valores por defecto): `t3_baterias` (~3 s), `capstone_comparar` (~1,2 s), `t3_curva_exito` (~1,1 s). Muestra un indicador de progreso.

## 5. Endpoints heurísticos sin garantía

{heuristicos}

Para estos endpoints la interfaz **debe** mostrar siempre `datos.aviso` junto al resultado y la etiqueta `garantia` (`sin_garantia`): una tasa de éxito se **estima**, no se demuestra, y puede ser 0. Además:

- `libre_resolver` y `capstone_comparar` mezclan solvers con y sin garantía: la garantía viene **por solver** (`datos.garantia` / `datos.heuristico` en el laboratorio; `solvers[].garantia` y `solvers[].heuristico` en el capstone). Los solvers sin garantía del catálogo (según `t3_mapa`) son: {sin_garantia_mapa}.
- `t3_certificado` y `t3_bb` sirven para ver la diferencia entre «sin garantía», «certificado» (cota a posteriori) y «exacto».
- `t3_mapa` es la fuente de verdad de la garantía de cada método y de lo que ocurre si se agota el presupuesto.

"""


def _tabla_presets(presets: list[dict]) -> str:
    lineas = ["| `id` | Etiqueta | Descripción | Parámetros |", "|---|---|---|---|"]
    for p in presets:
        lineas.append(f"| `{p['id']}` | {p['etiqueta']} | {p['descripcion']} | `{_valor(p['parametros'])}` |")
    return "\n".join(lineas)


def _ejecutar_todo(catalogo: dict) -> dict[str, dict]:
    return {e["nombre"]: api.llamar(e["nombre"], {}) for e in catalogo["endpoints"]}


def _ejemplo_envoltura(resp: dict) -> dict:
    return {**resp, "datos": "{… ver la sección 6 …}", "tiempo_ms": round(resp["tiempo_ms"], 1)}


def _bloque_endpoint(e: dict, resp: dict) -> list[str]:
    n = e["nombre"]
    if not resp["ok"]:
        raise RuntimeError(f"{n} no respondió con los valores por defecto: {resp['error']}")
    d = resp["datos"]
    costo = resp["costo"]
    L = [f'<a id="{n}"></a>', "", f"#### `{n}` — {e['titulo']}", ""]
    L.append(f"*{next(t['titulo'] for t in api.TEMAS if t['id'] == e['tema'])} · {e['capitulo']}* · `POST /api/{n}` · "
             f"cuenta operaciones: **{'sí' if e['cuenta_operaciones'] else 'no'}** · heurístico sin garantía: **{'SÍ' if e['heuristico'] else 'no'}**")
    L += ["", e["descripcion"], "", "**Parámetros**", ""]
    L += _parametros_md(e["parametros"])
    L += ["**Forma de `datos`** (tomada de la respuesta real con los parámetros por defecto)", "", "```text"]
    L += esquema(d)
    L += ["```", ""]
    
    trazas = _buscar_trazas(d)
    for ruta, tz in trazas:
        tipos: dict[str, list[str]] = {}
        for ev in tz["eventos"]:
            tipos.setdefault(ev["tipo"], [k for k in ev if k != "tipo"])
        det = "; ".join(f"`{t}` {{{', '.join(campos)}}}" for t, campos in tipos.items())
        L += [f"**Traza en `{ruta}`** — eventos observados: {det}. `truncada={_valor(tz['truncada'])}`, `total={tz['total']}`.", ""]
    
    L += ["**Ejemplo real** (recortado: listas a 1-2 elementos, números a 5 cifras)", "", "```json"]
    ejemplo = _json_bonito(_recortar(d))
    L += ejemplo[:22] + (["…"] if len(ejemplo) > 22 else [])
    L += ["```", ""]
    L += [f"**Visualización sugerida:** {VISUALIZACION[n]}", ""]
    if n in NOTAS:
        L += [f"**Notas:** {NOTAS[n]}", ""]
    if costo is None:
        tipico = f"no cuenta operaciones; ≈ {resp['tiempo_ms']:.3g} ms de cálculo"
    else:
        top = sorted(costo["por_categoria"].items(), key=lambda kv: -kv[1])[:3]
        tipico = (f"{costo['operaciones']:,} operaciones ({', '.join(f'{k}: {v:,}' for k, v in top)}); ≈ {resp['tiempo_ms']:.3g} ms de cálculo"
                  .replace(",", "."))
    L += [f"**Costo típico con los parámetros por defecto:** {tipico}.", ""]
    if resp["advertencias"]:
        L += ["**Advertencias con los valores por defecto:** " + " ".join(resp["advertencias"]), ""]
    return L


def generar() -> str:
    catalogo = api.catalogo()
    respuestas = _ejecutar_todo(catalogo)
    faltan = [e["nombre"] for e in catalogo["endpoints"] if e["nombre"] not in VISUALIZACION]
    if faltan:
        raise RuntimeError(f"falta la sugerencia de visualización de: {faltan}")
    limites = "\n".join([f"| `{k}` | {v:,} |".replace(",", ".") for k, v in catalogo["limites"].items()])
    limites = "| Límite | Valor |\n|---|---|\n" + limites
    mapa = respuestas["t3_mapa"]["datos"]
    heur = [e for e in catalogo["endpoints"] if e["heuristico"]]
    tabla_heur = ["| Endpoint | Por qué |", "|---|---|"]
    motivos = {"t2_espectro": "usa el solver espectral: propone términos, no busca el óptimo",
               "t2_goloso": "selección golosa por ganancia de error (no es un matroide)",
               "t2_seleccion_modelo": "selección hacia adelante golosa + BIC",
               "t3_aleatorios": "recocido simulado, genético o búsqueda aleatoria",
               "t3_curva_exito": "estima la tasa de éxito de una heurística aleatoria"}
    
    for e in heur:
        tabla_heur.append(f"| `{e['nombre']}` | {motivos.get(e['nombre'], e['descripcion'])} |")
    cabecera = (CABECERA.replace("{{", "{").replace("}}", "}").replace("{n}", str(len(catalogo["endpoints"]))).replace("{version}", VERSION)
                .replace("{fecha}", date.today().isoformat()).replace("{limites}", limites)
                .replace("{ejemplo_exito}", "\n".join(_json_bonito(_ejemplo_envoltura(respuestas["t1_oraculo"]))))
                .replace("{ejemplo_error}", "\n".join(_json_bonito(api.llamar("datasets", {"n": 99999})))))
    salida = [cabecera, "\n".join(_grupos_md())]
    salida.append("## 2. Catálogo de endpoints\n")
    salida.append("| Endpoint | Capítulo | Heurístico | Operaciones por defecto | Tiempo (ms) |")
    salida.append("|---|---|---|---|---|")
    
    for t in api.TEMAS:
        for e in catalogo["endpoints"]:
            if e["tema"] == t["id"]:
                r = respuestas[e["nombre"]]
                ops = "—" if r["costo"] is None else f"{r['costo']['operaciones']:,}".replace(",", ".")
                salida.append(f"| [`{e['nombre']}`](#{e['nombre']}) | {t['titulo']} · {e['capitulo']} | {'**sí**' if e['heuristico'] else ''} | {ops} | {r['tiempo_ms']:.3g} |")
    
    salida.append("")
    salida.append(PRESETS_Y_ERRORES.replace("{tabla_presets}", _tabla_presets(catalogo["presets"])).replace("{heuristicos}", "\n".join(tabla_heur))
                  .replace("{sin_garantia_mapa}", ", ".join(f"`{i}`" for i in mapa["heuristicos"])))
    salida.append("## 6. Referencia por endpoint\n")
    for t in api.TEMAS:
        propios = [e for e in catalogo["endpoints"] if e["tema"] == t["id"]]
        if not propios:
            continue
        salida.append(f"### {t['titulo']}\n")
        for e in propios:
            salida += _bloque_endpoint(e, respuestas[e["nombre"]])
    
    salida.append("## 7. Estáticos y rutas\n")
    salida.append("`GET` de cualquier archivo dentro de `static/` con el tipo MIME correcto (`.js`/`.mjs` como `application/javascript`, y `charset=utf-8` en texto, JS y JSON). "
                  "`/` y toda ruta sin extensión devuelven `static/index.html`. Un archivo con extensión que no existe da 404. "
                  "Se bloquea cualquier intento de salirse de `static/` (`..`, rutas absolutas, `\\`, `:`, archivos que empiezan por `.` y enlaces simbólicos que apunten fuera) con 404.\n")
    
    return "\n".join(salida) + "\n"


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    destino = Path(argv[0]) if argv else Path(__file__).resolve().parent / "API.md"
    texto = generar()
    destino.write_text(texto, encoding="utf-8")
    print(f"{destino}: {len(texto.splitlines())} líneas, {len(texto) // 1024} KB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
