# SimbólicaLab · API del backend

> Documento **generado** con `python -m simbolicalab.web.generar_api` a partir de la ejecución real de los 55 endpoints (versión 0.0.1, 2026-12-22).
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
{
  "ok": true,
  "endpoint": "t1_oraculo",
  "parametros": {
    "conjunto": "kepler_real",
    "n": 30,
    "ruido": 0.02,
    "semilla": 0,
    "constantes": [1.0, 2.0],
    "unarios": ["sqrt"],
    "binarios": ["+", "-", "*", "/"],
    "metrica": "ecm",
    "max_tam": 5,
    "vigilar": true,
    "presupuesto": 2000000,
    "max_eventos": 100
  },
  "datos": "{… ver la sección 6 …}",
  "costo": {"operaciones": 49143, "por_categoria": {"construccion": 1239, "nodo": 47888, "lectura": 16}},
  "tiempo_ms": 56.6,
  "advertencias": []
}
```

- `parametros` repite lo que se usó realmente: las fórmulas vuelven como texto, las listas como arrays y los CSV como pares `[x, y]`.
- `costo` es `null` si el endpoint no cuenta operaciones; si no, `operaciones` es la suma de todos los contadores de la petición y `por_categoria` suma exactamente `operaciones`.
- `tiempo_ms` es el tiempo de cálculo en el servidor (no incluye red ni cola).
- `advertencias` es siempre una lista (vacía si no hay): muéstralas cerca del resultado.

Error — respuesta real de `POST /api/datasets` con `{"n": 99999}` (HTTP 422):

```json
{
  "ok": false,
  "error": {
    "tipo": "parametro_invalido",
    "mensaje": "El parámetro 'n' debe estar entre 2 y 2000 (se recibió 99999).",
    "parametro": "n"
  }
}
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

| Límite | Valor |
|---|---|
| `max_cuerpo_bytes` | 1.048.576 |
| `max_puntos` | 5.000 |
| `max_presupuesto` | 10.000.000 |
| `max_respuesta_bytes` | 8.000.000 |
| `max_eventos_traza` | 5.000 |
| `max_nodos_formula` | 63 |
| `max_largo_formula` | 200 |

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
| `csv` | texto con una pareja `x,y` por línea (separadores `,` `;` tab o espacio; cabecera opcional) **o** array de pares `[x, y]` / `{"x":..,"y":..}` | Máximo `max_items` puntos (5000 por defecto). |
| `expr` | texto con una fórmula | Gramática segura: números, variables, `+ - * /`, paréntesis, `-x` y las funciones `sqrt log exp neg sin cos`. Sin `^`, sin `**`, sin llamadas a nada más. Se rechaza con 422 si no cumple. `opciones` = variables permitidas. |

Un parámetro ausente o `null` toma su defecto. Un parámetro **desconocido** da 422 (así se detectan errores de escritura). Los parámetros `opcional` pueden quedar en `null`.

### 1.6 Construir los controles desde el catálogo

`GET /api/_catalogo` devuelve:

```text
{ version, temas: [{id, titulo}], limites: {...}, presets: [...],
   endpoints: [{ nombre, ruta, metodo: "POST", tema, capitulo, titulo, descripcion, heuristico, aviso, cuenta_operaciones,
                 parametros: [{ nombre, tipo, defecto, minimo, maximo, opciones, etiqueta, ayuda, obligatorio,
                                 elemento?, min_items?, max_items?, max_largo? }] }] }
```

No hace falta fijar nada a mano: `etiqueta` y `ayuda` son el texto del control, `defecto` el valor inicial, `minimo`/`maximo` los límites del deslizador. El campo `tema` agrupa la navegación (`tema1`, `tema2`, `tema3`, `libre`, `capstone`, `auxiliar`).

### 1.7 Serialización

- `Fraction` → `{"texto": "1/3", "valor": 0.333…}`. Números no finitos (NaN, ±∞) → `null`.
- Enteros mayores que 2^53 → **texto** (para no perder precisión en JavaScript). Si un campo numérico puede ser enorme, trátalo como texto o con `BigInt`.
- Fórmulas → texto con la sintaxis del paquete (p. ej. `a * sqrt(a)`); las constantes pueden aparecer con paréntesis redundantes.
- Conjuntos → listas ordenadas; claves no textuales de un diccionario → texto; enumeraciones → su valor (`"exacto"`, `"sin_garantia"`…).
- Las **trazas** y los **árboles** tienen forma fija (siguiente sección).

### 1.8 Formas comunes en `datos` (el esquema de cada endpoint las abrevia con estos nombres)

| Nombre en el esquema | Estructura |
|---|---|
| `Serie × n` | `[{"x": num, "y": num}]` (`puntos`, `curva`, `curva_ley`, `puntos_prueba`, `ley.curva`…). Un `y` puede ser `null` si la fórmula no está definida ahí: corta la línea. |
| `Residuos × n` | `[{"x", "y", "observado", "predicho"}]` con `y` = observado − predicho. |
| `ArbolFormula` | `{"tipo": "op"\|"var"\|"const", "op": "+", "hijos": [...]}`. Las hojas tienen `hijos: []`. |
| `ArbolPlano` (splay) | `{"raiz": clave, "nodos": [{"clave", "izq", "der"}]}` con `null` si no hay hijo. |
| `Traza` | `{"eventos": [{"tipo": "...", ...campos}], "truncada": bool, "total": int}`. Se limita con `max_eventos` (≤ 5000); `truncada: true` significa que hay más pasos de los devueltos. Los campos de cada tipo de evento se listan en cada endpoint. |
| `Fraccion` | `{"texto": "1/3", "valor": 0.333…}` |
| Árbol de decisión | `{"pregunta": [i, j], "si": ..., "no": ...}` anidado (solo `t1_cotas_orden`). |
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


### 1.10 Definición exacta de cada grupo de parámetros

Las tablas de cada endpoint (sección 6) no repiten estos grupos: solo indican qué grupos incluyen y qué defectos cambian. Rangos, opciones y ayudas son idénticos en todos los endpoints que incluyen el grupo (salvo que la fila aparezca aparte en su tabla).

**Conjunto de datos (completo)**

| Parámetro | Tipo | Defecto | Rango / opciones | Ayuda |
|---|---|---|---|---|
| `conjunto` | enum | `"kepler_real"` | `kepler_real`, `kepler_sintetico`, `oscilador`, `contraejemplo_poda`, `ley_construida`, `personalizado` | kepler_real ignora n, ruido y semilla; los sintéticos los usan. |
| `n` | int | `30` | 2 … 2000 | Puntos del conjunto sintético. |
| `ruido` | float | `0.02` | 0 … 1 | Desviación relativa del ruido gaussiano multiplicativo (0.02 = 2 %). |
| `semilla` | int | `0` | 0 … 2147483647 | Semilla del ruido. |
| `amplitud` | float | `2.0` | 0.01 … 1000 | Amplitud (oscilador) |
| `frecuencia` | float | `0.5` | 0.001 … 100 | En ciclos por unidad de t. |
| `paso` | float | `0.1` | 0.0001 … 10 | Paso de tiempo (oscilador) |
| `amortiguamiento` | float | `0.0` | 0 … 10 | Amortiguamiento (oscilador) |
| `expresion` | expr | `"(2 * x) + sqrt(x)"` | ≤ 200 caracteres | Fórmula con la gramática del paquete: + - * /, sqrt, log, exp, neg, sin, cos. |
| `variable` | str | `"x"` | ≤ 8 caracteres | Nombre de la variable independiente. |
| `x_min` | float | `1.0` | -1e+06 … 1e+06 | x mínimo (ley_construida) |
| `x_max` | float | `10.0` | -1e+06 … 1e+06 | x máximo (ley_construida) |
| `puntos` | csv | `null` (opcional) | 2–5000 puntos | CSV 'x,y' por línea o lista de pares [x, y]. |
| `nombre_x` | str | `"x"` | ≤ 8 caracteres | Nombre de x (personalizado) |

**Conjunto de datos**

| Parámetro | Tipo | Defecto | Rango / opciones | Ayuda |
|---|---|---|---|---|
| `conjunto` | enum | `"kepler_real"` | `kepler_real`, `kepler_sintetico`, `oscilador`, `contraejemplo_poda` | kepler_real ignora n, ruido y semilla; los sintéticos los usan. |
| `n` | int | `30` | 2 … 2000 | Puntos del conjunto sintético. |
| `ruido` | float | `0.02` | 0 … 1 | Desviación relativa del ruido gaussiano multiplicativo (0.02 = 2 %). |
| `semilla` | int | `0` | 0 … 2147483647 | Semilla del ruido. |

**Hiperparámetros de heurísticas aleatorias**

| Parámetro | Tipo | Defecto | Rango / opciones | Ayuda |
|---|---|---|---|---|
| `solver` | enum | `"recocido"` | `recocido`, `genetico`, `aleatorio` | Heurística |
| `max_tam` | int | `6` | 1 … 6 | Tamaño máximo de la fórmula |
| `pasos` | int | `5000` | 1 … 20000 | Pasos (recocido y aleatorio) |
| `T0` | float | `1.0` | 0.001 … 100 | Temperatura inicial T0 |
| `Tf` | float | `0.01` | 0.0001 … 100 | Temperatura final Tf |
| `p_puntual` | float | `0.5` | 0 … 1 | Prob. de mutación puntual (recocido) |
| `poblacion` | int | `40` | 2 … 200 | Población (genético) |
| `generaciones` | int | `30` | 1 … 200 | Generaciones (genético) |
| `torneo` | int | `3` | 1 … 10 | Tamaño del torneo |
| `p_cruce` | float | `0.7` | 0 … 1 | Prob. de cruce |
| `p_mutacion` | float | `0.25` | 0 … 1 | Prob. de mutación |
| `elitismo` | int | `1` | 0 … 10 | Elitismo |
| `parsimonia` | float | `null` (opcional) | 0 … 10 | Vacío = el valor por defecto de cada heurística (0 en recocido, 0,01 en genético). |
| `reinicios` | int | `1` | 1 … 10 | Reinicios dentro de cada corrida |

**Solvers**

| Parámetro | Tipo | Defecto | Rango / opciones | Ayuda |
|---|---|---|---|---|
| `max_tam` | int | `4` | 1 … 6 | Tamaño máximo de la fórmula |
| `k` | int | `2` | 1 … 5 | Términos k (goloso y branch and bound) |
| `m_frecuencias` | int | `2` | 1 … 4 | Frecuencias (espectral y combinado) |
| `k_max` | int | `5` | 1 … 6 | Términos máximos del combinado |
| `pasos` | int | `2000` | 1 … 20000 | Pasos (recocido y aleatorio) |
| `poblacion` | int | `30` | 2 … 100 | Población (genético) |
| `generaciones` | int | `30` | 1 … 100 | Generaciones (genético) |
| `semilla_busqueda` | int | `0` | 0 … 2147483647 | La semilla del conjunto de datos es 'semilla'. |

**Gramática**

| Parámetro | Tipo | Defecto | Rango / opciones | Ayuda |
|---|---|---|---|---|
| `constantes` | lista<float> | `[1.0, 2.0]` | 0–8 elementos; cada uno -1000 … 1000 | Constantes que la gramática puede usar como hojas. |
| `unarios` | lista<str> | `["sqrt"]` | 0–6 elementos; opciones: `sqrt`, `log`, `exp`, `neg`, `sin`, `cos` | Operadores unarios |
| `binarios` | lista<str> | `["+", "-", "*", "/"]` | 0–4 elementos; opciones: `+`, `-`, `*`, `/` | Operadores binarios |

**Métrica**

| Parámetro | Tipo | Defecto | Rango / opciones | Ayuda |
|---|---|---|---|---|
| `metrica` | enum | `"ecm"` | `ecm`, `relativo` | ecm = error cuadrático medio; relativo no admite y = 0. |

## 2. Catálogo de endpoints

| Endpoint | Capítulo | Heurístico | Operaciones por defecto | Tiempo (ms) |
|---|---|---|---|---|
| [`t1_oraculo`](#t1_oraculo) | Tema 1 · Fundamentos · Oráculo y explosión combinatoria |  | 49.143 | 56.6 |
| [`t1_espacio`](#t1_espacio) | Tema 1 · Fundamentos · Oráculo y explosión combinatoria |  | — | 0.8 |
| [`t1_pareto`](#t1_pareto) | Tema 1 · Fundamentos · Oráculo y explosión combinatoria |  | 4.876 | 7.95 |
| [`t1_primalidad`](#t1_primalidad) | Tema 1 · Fundamentos · Operaciones, bits y modelo de costo |  | 42.726 | 16.3 |
| [`t1_mochila_bits`](#t1_mochila_bits) | Tema 1 · Fundamentos · Operaciones, bits y modelo de costo |  | 55.570 | 5.98 |
| [`t1_aritmetica`](#t1_aritmetica) | Tema 1 · Fundamentos · Operaciones, bits y modelo de costo |  | 469.624 | 1.86 |
| [`t1_suma_contada`](#t1_suma_contada) | Tema 1 · Fundamentos · Operaciones, bits y modelo de costo |  | 55.562 | 16.2 |
| [`t1_hardware`](#t1_hardware) | Tema 1 · Fundamentos · Operaciones, bits y modelo de costo |  | — | 0.26 |
| [`t1_turing`](#t1_turing) | Tema 1 · Fundamentos · Modelos de cómputo y notación asintótica |  | 15 | 0.14 |
| [`t1_ram_vs_turing`](#t1_ram_vs_turing) | Tema 1 · Fundamentos · Modelos de cómputo y notación asintótica |  | 16.845 | 22.1 |
| [`t1_asintotica`](#t1_asintotica) | Tema 1 · Fundamentos · Modelos de cómputo y notación asintótica |  | — | 68.4 |
| [`t1_enumeracion`](#t1_enumeracion) | Tema 1 · Fundamentos · Correctitud |  | 1.239 | 12.5 |
| [`t1_dedup`](#t1_dedup) | Tema 1 · Fundamentos · Correctitud |  | 6.972 | 25.6 |
| [`t1_deteccion`](#t1_deteccion) | Tema 1 · Fundamentos · Correctitud |  | 54.568 | 122 |
| [`t1_contador_binario`](#t1_contador_binario) | Tema 1 · Fundamentos · Análisis amortizado y estructuras |  | 254 | 1.75 |
| [`t1_arreglo_dinamico`](#t1_arreglo_dinamico) | Tema 1 · Fundamentos · Análisis amortizado y estructuras |  | 10.453 | 1.72 |
| [`t1_splay`](#t1_splay) | Tema 1 · Fundamentos · Análisis amortizado y estructuras |  | 26.070 | 92 |
| [`t1_union_find`](#t1_union_find) | Tema 1 · Fundamentos · Análisis amortizado y estructuras |  | 253.490 | 110 |
| [`t1_simetrias`](#t1_simetrias) | Tema 1 · Fundamentos · Análisis amortizado y estructuras |  | 186 | 1.55 |
| [`t1_cotas_orden`](#t1_cotas_orden) | Tema 1 · Fundamentos · Cotas inferiores |  | — | 16.6 |
| [`t1_adversario`](#t1_adversario) | Tema 1 · Fundamentos · Cotas inferiores |  | — | 0.09 |
| [`t1_omision`](#t1_omision) | Tema 1 · Fundamentos · Cotas inferiores |  | 15.276 | 16.6 |
| [`t1_conteo`](#t1_conteo) | Tema 1 · Fundamentos · Cotas inferiores |  | 76.795 | 147 |
| [`t1_identificacion`](#t1_identificacion) | Tema 1 · Fundamentos · Cotas inferiores |  | 156 | 10.3 |
| [`t2_espectro`](#t2_espectro) | Tema 2 · Técnicas · FFT y análisis espectral | **sí** | 68.736 | 27.8 |
| [`t2_alias`](#t2_alias) | Tema 2 · Técnicas · FFT y análisis espectral |  | 1.440 | 0.85 |
| [`t2_multiplicar_fft`](#t2_multiplicar_fft) | Tema 2 · Técnicas · FFT y análisis espectral |  | 843.584 | 176 |
| [`t2_maestro`](#t2_maestro) | Tema 2 · Técnicas · FFT y análisis espectral |  | — | 0.17 |
| [`t2_matroides`](#t2_matroides) | Tema 2 · Técnicas · Golosos y matroides |  | 459.704 | 157 |
| [`t2_goloso`](#t2_goloso) | Tema 2 · Técnicas · Golosos y matroides | **sí** | 1.868 | 11.4 |
| [`t2_dp_tamano`](#t2_dp_tamano) | Tema 2 · Técnicas · Programación dinámica y selección de modelo |  | 20.630 | 215 |
| [`t2_biblioteca`](#t2_biblioteca) | Tema 2 · Técnicas · Programación dinámica y selección de modelo |  | 27.788 | 8.81 |
| [`t2_seleccion_modelo`](#t2_seleccion_modelo) | Tema 2 · Técnicas · Programación dinámica y selección de modelo | **sí** | 7.820 | 4.36 |
| [`t2_ajuste_lineal`](#t2_ajuste_lineal) | Tema 2 · Técnicas · Programación dinámica y selección de modelo |  | 96 | 1.69 |
| [`t2_mochila`](#t2_mochila) | Tema 2 · Técnicas · Mochila y selección con presupuesto |  | 3.106 | 1.22 |
| [`t2_mochila_terminos`](#t2_mochila_terminos) | Tema 2 · Técnicas · Mochila y selección con presupuesto |  | 885 | 33.7 |
| [`t2_flujo`](#t2_flujo) | Tema 2 · Técnicas · Flujo máximo y corte mínimo |  | 145 | 0.67 |
| [`t3_afirmaciones`](#t3_afirmaciones) | Tema 3 · Intratabilidad · Afirmaciones, garantías y baterías |  | — | 0.04 |
| [`t3_mapa`](#t3_mapa) | Tema 3 · Intratabilidad · Afirmaciones, garantías y baterías |  | — | 0.09 |
| [`t3_baterias`](#t3_baterias) | Tema 3 · Intratabilidad · Afirmaciones, garantías y baterías |  | — | 5.07e+03 |
| [`t3_aproximacion`](#t3_aproximacion) | Tema 3 · Intratabilidad · Aproximación |  | 115.422 | 17.6 |
| [`t3_certificado`](#t3_certificado) | Tema 3 · Intratabilidad · Aproximación |  | 29.240 | 12.3 |
| [`t3_aleatorios`](#t3_aleatorios) | Tema 3 · Intratabilidad · Algoritmos aleatorios | **sí** | 1.228.422 | 1.15e+03 |
| [`t3_curva_exito`](#t3_curva_exito) | Tema 3 · Intratabilidad · Algoritmos aleatorios | **sí** | 1.708.444 | 1.83e+03 |
| [`t3_arboles`](#t3_arboles) | Tema 3 · Intratabilidad · Algoritmos aleatorios |  | — | 38.5 |
| [`t3_monte_carlo`](#t3_monte_carlo) | Tema 3 · Intratabilidad · Algoritmos aleatorios |  | 4.008 | 15.9 |
| [`t3_bb`](#t3_bb) | Tema 3 · Intratabilidad · Algoritmos exactos |  | 78.991 | 24.2 |
| [`t3_mitm`](#t3_mitm) | Tema 3 · Intratabilidad · Algoritmos exactos |  | 4.572 | 2.23 |
| [`t3_pseudopolinomial`](#t3_pseudopolinomial) | Tema 3 · Intratabilidad · Algoritmos exactos |  | — | 14.3 |
| [`t3_reduccion`](#t3_reduccion) | Tema 3 · Intratabilidad · P, NP y reducciones |  | 59 | 0.6 |
| [`t3_decision`](#t3_decision) | Tema 3 · Intratabilidad · P, NP y reducciones |  | 14.520 | 13.6 |
| [`t3_parametro`](#t3_parametro) | Tema 3 · Intratabilidad · P, NP y reducciones |  | — | 613 |
| [`libre_resolver`](#libre_resolver) | Laboratorio libre · Laboratorio libre |  | 65.440 | 23.7 |
| [`capstone_comparar`](#capstone_comparar) | Capstone · Comparación de solvers |  | 4.551.073 | 2.26e+03 |
| [`datasets`](#datasets) | Auxiliares · Conjuntos de datos |  | — | 3.66 |

## 3. Presets de datos

Los presets son valores sugeridos de los parámetros del grupo **Conjunto de datos** para rellenar un formulario con un clic. Para aplicar uno a un endpoint, envía solo las claves del preset que ese endpoint declare en su catálogo.

| `id` | Etiqueta | Descripción | Parámetros |
|---|---|---|---|
| `kepler_real` | Kepler real | Los 8 planetas reales: T = a^1.5. | `{"conjunto": "kepler_real"}` |
| `kepler_ruido_bajo` | Kepler con poco ruido | 30 puntos sintéticos con 2 % de ruido. | `{"conjunto": "kepler_sintetico", "n": 30, "ruido": 0.02, "semilla": 1}` |
| `kepler_ruido_alto` | Kepler con mucho ruido | 30 puntos sintéticos con 15 % de ruido. | `{"conjunto": "kepler_sintetico", "n": 30, "ruido": 0.15, "semilla": 1}` |
| `oscilador` | Oscilador | Senoide de 128 puntos con 5 % de ruido, en rejilla uniforme. | `{"conjunto": "oscilador", "n": 128, "ruido": 0.05, "semilla": 0}` |
| `oscilador_amortiguado` | Oscilador amortiguado | Senoide con amortiguamiento 0.2 y 2 % de ruido. | `{"conjunto": "oscilador", "n": 128, "ruido": 0.02, "semilla": 0, "amortiguamiento": 0.2}` |
| `contraejemplo_poda` | Contraejemplo de la poda | y = sqrt(x + 1), sin ruido. | `{"conjunto": "contraejemplo_poda"}` |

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

| Endpoint | Por qué |
|---|---|
| `t2_espectro` | usa el solver espectral: propone términos, no busca el óptimo |
| `t2_goloso` | selección golosa por ganancia de error (no es un matroide) |
| `t2_seleccion_modelo` | selección hacia adelante golosa + BIC |
| `t3_aleatorios` | recocido simulado, genético o búsqueda aleatoria |
| `t3_curva_exito` | estima la tasa de éxito de una heurística aleatoria |

Para estos endpoints la interfaz **debe** mostrar siempre `datos.aviso` junto al resultado y la etiqueta `garantia` (`sin_garantia`): una tasa de éxito se **estima**, no se demuestra, y puede ser 0. Además:

- `libre_resolver` y `capstone_comparar` mezclan solvers con y sin garantía: la garantía viene **por solver** (`datos.garantia` / `datos.heuristico` en el laboratorio; `solvers[].garantia` y `solvers[].heuristico` en el capstone). Los solvers sin garantía del catálogo (según `t3_mapa`) son: `greedy`, `espectral`, `combinado`, `recocido`, `genetico`, `aleatorio`.
- `t3_certificado` y `t3_bb` sirven para ver la diferencia entre «sin garantía», «certificado» (cota a posteriori) y «exacto».
- `t3_mapa` es la fuente de verdad de la garantía de cada método y de lo que ocurre si se agota el presupuesto.


## 6. Referencia por endpoint

### Tema 1 · Fundamentos

<a id="t1_oraculo"></a>

#### `t1_oraculo` — Oráculo de fuerza bruta

*Tema 1 · Fundamentos · Oráculo y explosión combinatoria* · `POST /api/t1_oraculo` · cuenta operaciones: **sí** · heurístico sin garantía: **no**

Enumera todas las fórmulas hasta un tamaño y devuelve la de menor error (con el invariante 'mejor = mínimo visto' vigilado), junto a la referencia SolverMedia y la coincidencia entre costo teórico y real.

**Parámetros**

- Grupo **Conjunto de datos** (sección 1.10): `conjunto`, `n`, `ruido`, `semilla`.
- Grupo **Gramática** (sección 1.10): `constantes`, `unarios`, `binarios`.
- Grupo **Métrica** (sección 1.10): `metrica`.

| Parámetro | Tipo | Defecto | Rango / opciones | Ayuda |
|---|---|---|---|---|
| `max_tam` | int | `5` | 1 … 8 | Nodos máximos de la fórmula; el costo crece explosivamente. |
| `vigilar` | bool | `true` | `true` / `false` | Comprueba tras cada fórmula que 'mejor' es el mínimo visto. |
| `presupuesto` | int | `2000000` | 1 … 10000000 | Tope de operaciones del solver (1.9). |
| `max_eventos` | int | `100` | 1 … 5000 | Eventos de traza devueltos (1.8). |

**Forma de `datos`** (tomada de la respuesta real con los parámetros por defecto)

```text
{
  conjunto: {nombre: texto, nombre_x: texto, ley_oculta: texto, n: int}
  gramatica: {
    variables: [texto] × 1
    constantes: [num] × 2
    unarios: [texto] × 1
    binarios: [texto] × 4
    terminales: int
  }
  metrica: texto
  resultado: {
    formula: texto
    tamano: int
    error: num
    operaciones: int
    agotado: bool
    detalle: {evaluadas: int, max_tam: int, metrica: texto, min_visto: num}
    arbol: ArbolFormula
    curva: Serie × 200
    residuos: Residuos × 8
  }
  referencia_media: {formula: texto, error: num, error_ecm: num, operaciones: int}
  mejora_sobre_media: num
  espacio: {
    por_tamano: [{tamano: int, formulas: int}] × 5
    costo_teorico: int
    costo_real: int
    coincide: bool
  }
  puntos: Serie × 8
  mejoras: Traza
}
```

**Traza en `datos.mejoras`** — eventos observados: `mejora` {formula, tamano, error}. `truncada=false`, `total=3`.

**Ejemplo real** (recortado: listas a 1-2 elementos, números a 5 cifras)

```json
{
  "conjunto": {"nombre": "Kepler (8 planetas)", "nombre_x": "a", "ley_oculta": "a * sqrt(a)", "n": 8},
  "gramatica": {
    "variables": ["a"],
    "constantes": [1.0, 2.0],
    "unarios": ["sqrt"],
    "binarios": ["+", "-", "…"],
    "terminales": 3
  },
  "metrica": "ecm",
  "resultado": {
    "formula": "a * sqrt(a)",
    "tamano": 4,
    "error": 0.0015623,
    "operaciones": 49119,
    "agotado": false,
    "detalle": {"evaluadas": 1239, "max_tam": 5, "metrica": "ecm", "min_visto": 0.0015623},
    "arbol": {"tipo": "op", "op": "*", "hijos": [{"tipo": "var", "op": "a", "hijos": []}, "…"]},
    "curva": [{"x": 0.387, "y": 0.24075}, "…"],
    "residuos": [{"x": 0.387, "y": 0.00024992, "observado": 0.241, "predicho": 0.24075}, "…"]
  },
  "referencia_media": {"formula": "36.7321", "error": 3054.1, "error_ecm": 3054.1, "operaciones": 16},
…
```

**Visualización sugerida:** Curva + puntos + residuos; barras (escala log) del número de fórmulas por tamaño; animación de `mejoras` (cada evento es una nueva mejor fórmula); comparación con la `referencia_media`.

**Notas:** `resultado.formula` es texto; `resultado.arbol` es `{tipo, op, hijos}`. `espacio.coincide` es `null` si se agotó el presupuesto. Los números de fórmulas por tamaño pueden pasar de 2^53 y llegan como texto.

**Costo típico con los parámetros por defecto:** 49.143 operaciones (nodo: 47.888. construccion: 1.239. lectura: 16); ≈ 56.6 ms de cálculo.

<a id="t1_espacio"></a>

#### `t1_espacio` — Explosión del espacio de búsqueda

*Tema 1 · Fundamentos · Oráculo y explosión combinatoria* · `POST /api/t1_espacio` · cuenta operaciones: **no** · heurístico sin garantía: **no**

Cuenta las fórmulas de cada tamaño, el costo de la fuerza bruta y el mayor tamaño alcanzable con un presupuesto dado.

**Parámetros**

- Grupo **Gramática** (sección 1.10): `constantes`, `unarios`, `binarios`.

| Parámetro | Tipo | Defecto | Rango / opciones | Ayuda |
|---|---|---|---|---|
| `variable` | enum | `"x"` | `x`, `t`, `a`, `n` | Nombre de la variable independiente de la gramática. |
| `max_tam` | int | `12` | 1 … 30 | Tamaño máximo |
| `n_puntos` | int | `30` | 1 … 100000 | Cada fórmula se evalúa en todos los puntos. |
| `presupuestos` | lista<int> | `[1000000, 1000000000, 1000000000000, 1000000000000000]` | 1–8 elementos; cada uno 1 … 9000000000000000 | Presupuestos de operaciones |
| `ops_por_segundo` | float | `1000000000.0` | 1 … 1e+18 | Solo para traducir operaciones a segundos estimados. |

**Forma de `datos`** (tomada de la respuesta real con los parámetros por defecto)

```text
{
  gramatica: {
    variables: [texto] × 1
    constantes: [num] × 2
    unarios: [texto] × 1
    binarios: [texto] × 4
    terminales: int
  }
  n_puntos: int
  filas: [
    {
      tamano: int
      formulas: int
      acumuladas: int
      log10_formulas: num
      costo_operaciones: int
      segundos_estimados: num
    }
  ] × 12
  alcanzable: [{operaciones: int, mayor_tamano: int}] × 4
}
```

**Ejemplo real** (recortado: listas a 1-2 elementos, números a 5 cifras)

```json
{
  "gramatica": {
    "variables": ["x"],
    "constantes": [1.0, 2.0],
    "unarios": ["sqrt"],
    "binarios": ["+", "-", "…"],
    "terminales": 3
  },
  "n_puntos": 30,
  "filas": [
    {
      "tamano": 1,
      "formulas": 3,
      "acumuladas": 3,
      "log10_formulas": 0.47712,
      "costo_operaciones": 93,
      "segundos_estimados": 9.3e-08
    },
    "…"
  ],
  "alcanzable": [{"operaciones": 1000000, "mayor_tamano": 5}, "…"]
}
```

**Visualización sugerida:** Gráfico de `log10_formulas` por tamaño (la explosión se ve como recta); tabla del mayor tamaño alcanzable por presupuesto.

**Notas:** `formulas`, `acumuladas` y `costo_operaciones` pasan de 2^53 desde tamaños moderados y llegan como **texto**: usa `log10_formulas` para graficar o convierte con BigInt.

**Costo típico con los parámetros por defecto:** no cuenta operaciones; ≈ 0.8 ms de cálculo.

<a id="t1_pareto"></a>

#### `t1_pareto` — Frente de Pareto error-tamaño

*Tema 1 · Fundamentos · Oráculo y explosión combinatoria* · `POST /api/t1_pareto` · cuenta operaciones: **sí** · heurístico sin garantía: **no**

Evalúa todas las fórmulas hasta un tamaño y devuelve el frente de Pareto (menor error por cada tamaño) con el algoritmo lineal de cotas/, contrastado con el cuadrático.

**Parámetros**

- Grupo **Conjunto de datos** (sección 1.10): `conjunto`, `n`, `ruido`, `semilla`.
- Grupo **Gramática** (sección 1.10): `constantes`, `unarios`, `binarios`.
- Grupo **Métrica** (sección 1.10): `metrica`.

| Parámetro | Tipo | Defecto | Rango / opciones | Ayuda |
|---|---|---|---|---|
| `max_tam` | int | `4` | 1 … 6 | Tamaño máximo |
| `max_nube` | int | `1500` | 10 … 5000 | Máximo de fórmulas devueltas para el diagrama de dispersión. |
| `presupuesto` | int | `2000000` | 1 … 10000000 | Tope de operaciones del solver (1.9). |

**Forma de `datos`** (tomada de la respuesta real con los parámetros por defecto)

```text
{
  conjunto: {nombre: texto, nombre_x: texto, ley_oculta: texto, n: int}
  metrica: texto
  n_formulas: int
  frente: [{indice: int, tamano: int, error: num, formula: texto, curva: Serie × 200}] × 3
  coincide_con_cuadratico: bool
  por_tamano: [{tamano: int, formulas: int, mejor_error: num, mejor: texto}] × 4
  nube: [{tamano: int, error: num}] × 156
  puntos: Serie × 8
}
```

**Ejemplo real** (recortado: listas a 1-2 elementos, números a 5 cifras)

```json
{
  "conjunto": {"nombre": "Kepler (8 planetas)", "nombre_x": "a", "ley_oculta": "a * sqrt(a)", "n": 8},
  "metrica": "ecm",
  "n_formulas": 156,
  "frente": [
    {
      "indice": 0,
      "tamano": 1,
      "error": 2849.1,
      "formula": "a",
      "curva": [{"x": 0.387, "y": 0.387}, "…"]
    },
    "…"
  ],
  "coincide_con_cuadratico": true,
  "por_tamano": [{"tamano": 1, "formulas": 3, "mejor_error": 2849.1, "mejor": "a"}, "…"],
  "nube": [{"tamano": 1, "error": 2849.1}, "…"],
  "puntos": [{"x": 0.387, "y": 0.241}, "…"]
}
```

**Visualización sugerida:** Nube tamaño-error (eje y logarítmico) con el frente resaltado; al elegir un punto del frente, su `curva` sobre `puntos`.

**Notas:** `frente[].indice` apunta a la posición de la fórmula en la enumeración; `coincide_con_cuadratico` es `null` con más de 1500 fórmulas.

**Costo típico con los parámetros por defecto:** 4.876 operaciones (nodo: 4.560. construccion: 156. acceso: 156); ≈ 7.95 ms de cálculo.

<a id="t1_primalidad"></a>

#### `t1_primalidad` — Primalidad por división de prueba y tamaño en bits

*Tema 1 · Fundamentos · Operaciones, bits y modelo de costo* · `POST /api/t1_primalidad` · cuenta operaciones: **sí** · heurístico sin garantía: **no**

Cuenta las divisiones de es_primo_contado para varios n y muestra que el costo es ~2^(bits/2): lineal en el valor pero exponencial en el tamaño de la entrada.

**Parámetros**

| Parámetro | Tipo | Defecto | Rango / opciones | Ayuda |
|---|---|---|---|---|
| `valores` | lista<int> | `[97, 10007, 1000003, 100000007, 1000000007]` | 1–12 elementos; cada uno 0 … 1000000000000 | Valores a probar |
| `bits` | lista<int> | `[16, 32, 64, 128, 256]` | 1–12 elementos; cada uno 1 … 1000 | Tamaños en bits (tabla de tiempo) |
| `ops_por_segundo` | float | `1000000000.0` | 1 … 1e+18 | Operaciones por segundo |
| `presupuesto` | int | `2000000` | 1 … 10000000 | Tope de operaciones del solver (1.9). |

**Forma de `datos`** (tomada de la respuesta real con los parámetros por defecto)

```text
{
  filas: [
    {
      n: int
      bits: int
      es_primo: bool
      divisiones: int
      agotado: bool
      divisiones_si_primo: int
      dos_a_bits_medios: num
    }
  ] × 5
  tabla_tiempo: [{bits: int, divisiones: int, segundos: num, anios: num}] × 5
}
```

**Ejemplo real** (recortado: listas a 1-2 elementos, números a 5 cifras)

```json
{
  "filas": [
    {
      "n": 97,
      "bits": 7,
      "es_primo": true,
      "divisiones": 8,
      "agotado": false,
      "divisiones_si_primo": 8,
      "dos_a_bits_medios": 11.314
    },
    "…"
  ],
  "tabla_tiempo": [{"bits": 16, "divisiones": 256, "segundos": 2.56e-07, "anios": 8.1177e-15}, "…"]
}
```

**Visualización sugerida:** Tabla de divisiones por valor y gráfico log de divisiones frente a bits; tabla de tiempos (segundos y años) por tamaño en bits.

**Notas:** `anios` puede ser un número gigantesco (float): muéstralo en notación científica.

**Costo típico con los parámetros por defecto:** 42.726 operaciones (division: 42.726); ≈ 16.3 ms de cálculo.

<a id="t1_mochila_bits"></a>

#### `t1_mochila_bits` — Mochila pseudopolinomial

*Tema 1 · Fundamentos · Operaciones, bits y modelo de costo* · `POST /api/t1_mochila_bits` · cuenta operaciones: **sí** · heurístico sin garantía: **no**

Resuelve la mochila 0/1 por programación dinámica con distintas capacidades: las celdas crecen con el valor de C, es decir, exponencialmente en su tamaño en bits.

**Parámetros**

| Parámetro | Tipo | Defecto | Rango / opciones | Ayuda |
|---|---|---|---|---|
| `pesos` | lista<int> | `[3, 4, 5, 9, 4]` | 1–30 elementos; cada uno 1 … 1000 | Pesos |
| `valores` | lista<int> | `[3, 4, 4, 10, 4]` | 1–30 elementos; cada uno 0 … 1000 | Valores |
| `capacidades` | lista<int> | `[10, 100, 1000, 10000]` | 1–8 elementos; cada uno 0 … 100000 | Capacidades |
| `presupuesto` | int | `2000000` | 1 … 10000000 | Tope de operaciones del solver (1.9). |

**Forma de `datos`** (tomada de la respuesta real con los parámetros por defecto)

```text
{
  n_objetos: int
  filas: [
    {
      capacidad: int
      bits_capacidad: int
      valor_optimo: int
      celdas: int
      celdas_esperadas: int
      agotado: bool
    }
  ] × 4
  bits_entrada: int
}
```

**Ejemplo real** (recortado: listas a 1-2 elementos, números a 5 cifras)

```json
{
  "n_objetos": 5,
  "filas": [
    {
      "capacidad": 10,
      "bits_capacidad": 4,
      "valor_optimo": 10,
      "celdas": 55,
      "celdas_esperadas": 55,
      "agotado": false
    },
    "…"
  ],
  "bits_entrada": 30
}
```

**Visualización sugerida:** Barras de celdas frente a capacidad (log) anotando los bits de la capacidad: cada bit extra duplica el costo.

**Costo típico con los parámetros por defecto:** 55.570 operaciones (celda: 55.570); ≈ 5.98 ms de cálculo.

<a id="t1_aritmetica"></a>

#### `t1_aritmetica` — Costo uniforme frente a costo en bits

*Tema 1 · Fundamentos · Operaciones, bits y modelo de costo* · `POST /api/t1_aritmetica` · cuenta operaciones: **sí** · heurístico sin garantía: **no**

Cuadrados repetidos y Fibonacci: con costo uniforme parecen k o n operaciones, pero con costo en bits (los números crecen) el costo real es mucho mayor.

**Parámetros**

| Parámetro | Tipo | Defecto | Rango / opciones | Ayuda |
|---|---|---|---|---|
| `k_max` | int | `8` | 1 … 16 | Cuadrados repetidos (k máx.) |
| `fibonacci` | lista<int> | `[10, 50, 100, 500, 1000]` | 1–10 elementos; cada uno 0 … 5000 | Índices de Fibonacci |

**Forma de `datos`** (tomada de la respuesta real con los parámetros por defecto)

```text
{
  cuadrados_repetidos: [{k: int, operaciones_uniformes: int, costo_en_bits: int, bits_resultado: int}] × 8
  fibonacci: [
    {n: int, operaciones_uniformes: int, costo_en_bits: int, bits_resultado: int, valor: int, digitos: int}
  ] × 5
}
```

**Ejemplo real** (recortado: listas a 1-2 elementos, números a 5 cifras)

```json
{
  "cuadrados_repetidos": [{"k": 1, "operaciones_uniformes": 1, "costo_en_bits": 4, "bits_resultado": 3}, "…"],
  "fibonacci": [
    {"n": 10, "operaciones_uniformes": 10, "costo_en_bits": 34, "bits_resultado": 6, "valor": 55},
    "…"
  ]
}
```

**Visualización sugerida:** Dos líneas log-y: operaciones uniformes frente a costo en bits, por k y por n de Fibonacci.

**Costo típico con los parámetros por defecto:** 469.624 operaciones (bits: 467.928. suma: 1.660. mult_unitaria: 36); ≈ 1.86 ms de cálculo.

<a id="t1_suma_contada"></a>

#### `t1_suma_contada` — Contar operaciones de una suma

*Tema 1 · Fundamentos · Operaciones, bits y modelo de costo* · `POST /api/t1_suma_contada` · cuenta operaciones: **sí** · heurístico sin garantía: **no**

Cuenta, por categoría, las operaciones elementales de sumar un arreglo y ajusta T(n) = a·n + b; agrupar operaciones cambia las constantes, no el orden.

**Parámetros**

| Parámetro | Tipo | Defecto | Rango / opciones | Ayuda |
|---|---|---|---|---|
| `tamanos` | lista<int> | `[10, 100, 1000, 10000]` | 2–10 elementos; cada uno 1 … 100000 | Tamaños n |
| `fusionar` | bool | `false` | `true` / `false` | Cuenta acceso+suma como una sola operación. |

**Forma de `datos`** (tomada de la respuesta real con los parámetros por defecto)

```text
{
  filas: [
    {
      n: int
      operaciones: int
      por_categoria: {
        asignacion: int
        comparacion: int
        acceso: int
        suma: int
        incremento: int
        retorno: int
      }
      suma: num
      por_elemento: num
    }
  ] × 4
  ajuste: {a: num, b: num}
}
```

**Ejemplo real** (recortado: listas a 1-2 elementos, números a 5 cifras)

```json
{
  "filas": [
    {
      "n": 10,
      "operaciones": 53,
      "por_categoria": {
        "asignacion": 11,
        "comparacion": 11,
        "acceso": 10,
        "suma": 10,
        "incremento": 10,
        "retorno": 1
      },
      "suma": 45.0,
      "por_elemento": 5.3
    },
    "…"
  ],
  "ajuste": {"a": 5.0, "b": 3.0}
}
```

**Visualización sugerida:** Barras apiladas por categoría para cada n y la recta T(n) = a·n + b del `ajuste`.

**Costo típico con los parámetros por defecto:** 55.562 operaciones (asignacion: 11.114. comparacion: 11.114. acceso: 11.110); ≈ 16.2 ms de cálculo.

<a id="t1_hardware"></a>

#### `t1_hardware` — Tabla de hardware: mayor n por clase de costo

*Tema 1 · Fundamentos · Operaciones, bits y modelo de costo* · `POST /api/t1_hardware` · cuenta operaciones: **no** · heurístico sin garantía: **no**

Cuál es el mayor n que se resuelve en un tiempo dado según la clase de costo y qué gana un hardware 10 o 1000 veces más rápido.

**Parámetros**

| Parámetro | Tipo | Defecto | Rango / opciones | Ayuda |
|---|---|---|---|---|
| `costos` | lista<str> | `["n", "n log n", "n^2", "n^3", "2^n"]` | 1–5 elementos; opciones: `n`, `n log n`, `n^2`, `n^3`, `2^n` | Clases de costo |
| `ops_por_segundo` | float | `1000000000.0` | 1 … 1e+18 | Operaciones por segundo |
| `segundos` | float | `3600.0` | 1 … 1e+09 | Tiempo disponible (s) |
| `factores` | lista<int> | `[1, 10, 1000]` | 1–6 elementos; cada uno 1 … 1000000000 | Factores de aceleración |

**Forma de `datos`** (tomada de la respuesta real con los parámetros por defecto)

```text
{
  factores: [int] × 3
  presupuesto_base: num
  filas: [{costo: texto, mayor_n: [int] × 3, ganancia: [num] × 3}] × 5
}
```

**Ejemplo real** (recortado: listas a 1-2 elementos, números a 5 cifras)

```json
{
  "factores": [1, 10, "…"],
  "presupuesto_base": 3600000000000.0,
  "filas": [
    {"costo": "n", "mayor_n": [3600000000000, 36000000000000, "…"], "ganancia": [1.0, 10.0, "…"]},
    "…"
  ]
}
```

**Visualización sugerida:** Mapa de calor clase de costo × factor de aceleración con `mayor_n`; barras de `ganancia`.

**Costo típico con los parámetros por defecto:** no cuenta operaciones; ≈ 0.26 ms de cálculo.

<a id="t1_turing"></a>

#### `t1_turing` — Máquina de Turing paso a paso

*Tema 1 · Fundamentos · Modelos de cómputo y notación asintótica* · `POST /api/t1_turing` · cuenta operaciones: **sí** · heurístico sin garantía: **no**

Ejecuta la máquina de palíndromos o la de incremento binario y devuelve la tabla de transiciones y la traza para animarla.

**Parámetros**

| Parámetro | Tipo | Defecto | Rango / opciones | Ayuda |
|---|---|---|---|---|
| `maquina` | enum | `"palindromo"` | `palindromo`, `incremento` | palindromo: acepta/rechaza cadenas de 0 y 1. incremento: suma 1 a un número binario (bit menos significativo a la derecha). |
| `entrada` | str | `"0110"` | ≤ 40 caracteres | Solo símbolos 0 y 1 (_ = blanco). |
| `limite_pasos` | int | `20000` | 1 … 100000 | Límite de pasos |
| `max_eventos` | int | `200` | 1 … 5000 | Eventos de traza devueltos (1.8). |

**Forma de `datos`** (tomada de la respuesta real con los parámetros por defecto)

```text
{
  maquina: texto
  entrada: texto
  cabezal_inicial: int
  resultado: {aceptada: bool, pasos: int, cinta: texto, cabezal: int}
  estado_inicial: texto
  estados_finales: [texto] × 2
  estados_aceptacion: [texto] × 1
  transiciones: [{estado: texto, lee: texto, escribe: texto, mueve: texto, nuevo: texto}] × 18
  traza: Traza
}
```

**Traza en `datos.traza`** — eventos observados: `paso` {estado, posicion, leido, escrito, mueve}. `truncada=false`, `total=15`.

**Ejemplo real** (recortado: listas a 1-2 elementos, números a 5 cifras)

```json
{
  "maquina": "palindromo",
  "entrada": "0110",
  "cabezal_inicial": 0,
  "resultado": {"aceptada": true, "pasos": 15, "cinta": "", "cabezal": 2},
  "estado_inicial": "inicio",
  "estados_finales": ["acepta", "rechaza"],
  "estados_aceptacion": ["acepta"],
  "transiciones": [{"estado": "compara0", "lee": "0", "escribe": "_", "mueve": "L", "nuevo": "regresa"}, "…"],
  "traza": {
    "eventos": [
      {
        "tipo": "paso",
        "estado": "inicio",
        "posicion": 0,
        "leido": "0",
        "escrito": "_",
        "mueve": "R"
      },
      "…"
    ],
    "truncada": false,
…
```

**Visualización sugerida:** Animación de la cinta con el cabezal a partir de `traza.eventos`; tabla de `transiciones` resaltando la regla en uso.

**Notas:** Cada evento de `traza` describe un paso: estado, posición del cabezal, símbolo leído, escrito y movimiento. Con una entrada inválida (símbolo fuera del alfabeto) responde 422 con `parametro: "entrada"`.

**Costo típico con los parámetros por defecto:** 15 operaciones (paso: 15); ≈ 0.14 ms de cálculo.

<a id="t1_ram_vs_turing"></a>

#### `t1_ram_vs_turing` — Turing frente a RAM

*Tema 1 · Fundamentos · Modelos de cómputo y notación asintótica* · `POST /api/t1_ram_vs_turing` · cuenta operaciones: **sí** · heurístico sin garantía: **no**

Palíndromos: la máquina de Turing hace ~n²/2 pasos y la RAM n/2 comparaciones. También cuenta los pasos de k incrementos binarios.

**Parámetros**

| Parámetro | Tipo | Defecto | Rango / opciones | Ayuda |
|---|---|---|---|---|
| `tamanos` | lista<int> | `[8, 16, 32, 64, 128]` | 2–10 elementos; cada uno 2 … 300 | Longitudes n |
| `incrementos` | lista<int> | `[16, 64, 256, 1024]` | 1–8 elementos; cada uno 1 … 2000 | Incrementos k |

**Forma de `datos`** (tomada de la respuesta real con los parámetros por defecto)

```text
{
  filas: [{n: int, pasos_turing: int, comparaciones_ram: int, razon: num}] × 5
  incrementos: [{k: int, pasos_totales: int, pasos_por_incremento: num}] × 4
  pendientes_turing: [num] × 4
  pendientes_ram: [num] × 4
  razon_media_turing: num
}
```

**Ejemplo real** (recortado: listas a 1-2 elementos, números a 5 cifras)

```json
{
  "filas": [{"n": 8, "pasos_turing": 45, "comparaciones_ram": 4, "razon": 11.25}, "…"],
  "incrementos": [{"k": 16, "pasos_totales": 62, "pasos_por_incremento": 3.875}, "…"],
  "pendientes_turing": [1.7655, 1.8745, "…"],
  "pendientes_ram": [1.0, 1.0, "…"],
  "razon_media_turing": 3.6946
}
```

**Visualización sugerida:** Líneas log-log de pasos de Turing y comparaciones de RAM con sus `pendientes`; tabla de incrementos.

**Notas:** Las `pendientes` son entre filas consecutivas (hay `n-1`); `null` si `tamanos` no está en orden creciente.

**Costo típico con los parámetros por defecto:** 16.845 operaciones (paso: 16.721. comparacion: 124); ≈ 22.1 ms de cálculo.

<a id="t1_asintotica"></a>

#### `t1_asintotica` — Cotas O y Ω con contraejemplos

*Tema 1 · Fundamentos · Modelos de cómputo y notación asintótica* · `POST /api/t1_asintotica` · cuenta operaciones: **no** · heurístico sin garantía: **no**

Comprueba f(n) ≤ c·g(n) y f(n) ≥ c·g(n) desde n0 buscando el primer contraejemplo, y muestra las razones f/g en potencias de 2 y las pendientes log-log.

**Parámetros**

| Parámetro | Tipo | Defecto | Rango / opciones | Ayuda |
|---|---|---|---|---|
| `f` | expr | `"(3 * n) + 10"` | ≤ 200 caracteres; variable: `n` | Fórmula en la variable n (+ - * /, sqrt, log, exp, sin, cos). |
| `g` | expr | `"n"` | ≤ 200 caracteres; variable: `n` | g(n) |
| `c_sup` | float | `4.0` | 1e-09 … 1e+09 | c para f ≤ c·g |
| `c_inf` | float | `1.0` | 1e-09 … 1e+09 | c para f ≥ c·g |
| `n0` | int | `10` | 1 … 1000000 | n0 |
| `hasta` | int | `10000` | 1 … 100000 | Buscar hasta n |
| `hasta_exponente` | int | `20` | 1 … 60 | Potencias de 2 hasta 2^k |

**Forma de `datos`** (tomada de la respuesta real con los parámetros por defecto)

```text
{
  cota_superior: {c: num, n0: int, hasta: int, primer_contraejemplo: null, se_cumple: bool}
  cota_inferior: {c: num, n0: int, hasta: int, primer_contraejemplo: null, se_cumple: bool}
  razones: [{n: int, f_sobre_g: num}] × 20
  pendientes_log_log: [num] × 19
  serie: [{n: int, f: num, g: num, c_sup_g: num, c_inf_g: num}] × 60
}
```

**Ejemplo real** (recortado: listas a 1-2 elementos, números a 5 cifras)

```json
{
  "cota_superior": {"c": 4.0, "n0": 10, "hasta": 10000, "primer_contraejemplo": null, "se_cumple": true},
  "cota_inferior": {"c": 1.0, "n0": 10, "hasta": 10000, "primer_contraejemplo": null, "se_cumple": true},
  "razones": [{"n": 2, "f_sobre_g": 8.0}, "…"],
  "pendientes_log_log": [0.45943, 0.62803, "…"],
  "serie": [{"n": 10, "f": 40.0, "g": 10.0, "c_sup_g": 40.0, "c_inf_g": 10.0}, "…"]
}
```

**Visualización sugerida:** Curvas de f, g, c·g en escala log; marcador del primer contraejemplo; razones f/g en potencias de 2.

**Notas:** `f` y `g` usan la variable `n`. `primer_contraejemplo` es `null` si la cota se cumple en todo el rango revisado.

**Costo típico con los parámetros por defecto:** no cuenta operaciones; ≈ 68.4 ms de cálculo.

<a id="t1_enumeracion"></a>

#### `t1_enumeracion` — Verificar el enumerador (invariantes)

*Tema 1 · Fundamentos · Correctitud* · `POST /api/t1_enumeracion` · cuenta operaciones: **sí** · heurístico sin garantía: **no**

Comprueba que el enumerador genera, por nivel, exactamente las fórmulas esperadas, sin repetidas, bien formadas y en orden de tamaño; opcionalmente decide si una fórmula dada pertenece a la gramática.

**Parámetros**

- Grupo **Gramática** (sección 1.10): `constantes`, `unarios`, `binarios`.

| Parámetro | Tipo | Defecto | Rango / opciones | Ayuda |
|---|---|---|---|---|
| `variable` | enum | `"x"` | `x`, `t`, `a`, `n` | Nombre de la variable independiente de la gramática. |
| `max_tam` | int | `5` | 1 … 7 | Tamaño máximo |
| `formula` | expr | `null` (opcional) | ≤ 200 caracteres | Opcional. Se comprueba si pertenece a la gramática elegida. |

**Forma de `datos`** (tomada de la respuesta real con los parámetros por defecto)

```text
{
  gramatica: {
    variables: [texto] × 1
    constantes: [num] × 2
    unarios: [texto] × 1
    binarios: [texto] × 4
    terminales: int
  }
  invariante_ok: bool
  violacion: null
  niveles: [{tamano: int, generadas: int, esperadas: int, ok: bool}] × 5
  formula: null
}
```

**Ejemplo real** (recortado: listas a 1-2 elementos, números a 5 cifras)

```json
{
  "gramatica": {
    "variables": ["x"],
    "constantes": [1.0, 2.0],
    "unarios": ["sqrt"],
    "binarios": ["+", "-", "…"],
    "terminales": 3
  },
  "invariante_ok": true,
  "violacion": null,
  "niveles": [{"tamano": 1, "generadas": 3, "esperadas": 3, "ok": true}, "…"],
  "formula": null
}
```

**Visualización sugerida:** Tabla por nivel (generadas frente a esperadas, ✓/✗); árbol de la fórmula consultada si se envió `formula`.

**Notas:** `formula` solo se rellena si se envía el parámetro `formula`; si no, es `null`.

**Costo típico con los parámetros por defecto:** 1.239 operaciones (construccion: 1.239); ≈ 12.5 ms de cálculo.

<a id="t1_dedup"></a>

#### `t1_dedup` — Deduplicación: correcta y defectuosas

*Tema 1 · Fundamentos · Correctitud* · `POST /api/t1_dedup` · cuenta operaciones: **sí** · heurístico sin garantía: **no**

Compara la deduplicación cuadrática, por rejilla (radio 1), la defectuosa (radio 0) y el hash exacto sobre firmas de fórmulas o sintéticas, y comprueba separación y cobertura con violaciones_dedup.

**Parámetros**

- Grupo **Conjunto de datos** (sección 1.10): `conjunto`, `n`, `ruido`, `semilla`.
- Grupo **Gramática** (sección 1.10): `constantes`, `unarios`, `binarios`.

| Parámetro | Tipo | Defecto | Rango / opciones | Ayuda |
|---|---|---|---|---|
| `fuente` | enum | `"sinteticas"` | `sinteticas`, `formulas` | sinteticas: puntos con vecinos cercanos a ambos lados de las fronteras de la rejilla. formulas: firmas de la enumeración. |
| `eps` | float | `0.5` | 1e-12 … 1e+06 | Tolerancia eps |
| `n_base` | int | `60` | 2 … 150 | Puntos base (sinteticas) |
| `cercanas` | int | `2` | 0 … 4 | Vecinos por punto (sinteticas) |
| `dim` | int | `2` | 1 … 4 | Dimensión de la firma (sinteticas) |
| `max_tam` | int | `4` | 1 … 5 | Tamaño máximo (formulas) |
| `puntos_firma` | int | `3` | 1 … 6 | Dimensión k de cada firma. |
| `presupuesto` | int | `2000000` | 1 … 10000000 | Tope de operaciones del solver (1.9). |

**Forma de `datos`** (tomada de la respuesta real con los parámetros por defecto)

```text
{
  fuente: texto
  n_firmas: int
  firmas_definidas: int
  dimension: int
  eps: num
  metodos: [
    {
      id: texto
      nombre: texto
      esperado_defectuoso: bool
      agotado: bool
      conservadas: int
      indices: [int] × 59
      operaciones: int
      violaciones: {}
      correcto: bool
      igual_al_cuadratico: bool
    }
  ] × 4
  cota_de_perdida: null
}
```

**Ejemplo real** (recortado: listas a 1-2 elementos, números a 5 cifras)

```json
{
  "fuente": "sinteticas",
  "n_firmas": 180,
  "firmas_definidas": 180,
  "dimension": 2,
  "eps": 0.5,
  "metodos": [
    {
      "id": "cuadratico",
      "nombre": "Cuadrático (referencia)",
      "esperado_defectuoso": false,
      "agotado": false,
      "conservadas": 59,
      "indices": [0, 3, "…"],
      "operaciones": 5267,
      "violaciones": {},
      "correcto": true,
      "igual_al_cuadratico": true
    },
    "…"
  ],
  "cota_de_perdida": null
…
```

**Visualización sugerida:** Tabla de métodos con ✓/✗, conservadas y violaciones; barras de operaciones por método.

**Notas:** `indices` de cada método se recorta a 200. Con `fuente: formulas` la rejilla hace 3^k accesos por firma: por eso `puntos_firma` ≤ 6.

**Costo típico con los parámetros por defecto:** 6.972 operaciones (comparacion_firma: 5.492. acceso_hash: 1.480); ≈ 25.6 ms de cálculo.

<a id="t1_deteccion"></a>

#### `t1_deteccion` — ¿Las pruebas al azar ven el error?

*Tema 1 · Fundamentos · Correctitud* · `POST /api/t1_deteccion` · cuenta operaciones: **sí** · heurístico sin garantía: **no**

Mide con tasa_de_deteccion cuántas veces una variante defectuosa difiere de la correcta en entradas aleatorias: sin pares cercanos el error es invisible.

**Parámetros**

| Parámetro | Tipo | Defecto | Rango / opciones | Ayuda |
|---|---|---|---|---|
| `variante` | enum | `"rejilla_radio_0"` | `rejilla_radio_0`, `exacta` | Variante defectuosa |
| `pruebas` | int | `40` | 1 … 150 | Pruebas por fila |
| `n_base` | int | `20` | 2 … 50 | Puntos base |
| `cercanas_lista` | lista<int> | `[0, 1, 2]` | 1–5 elementos; cada uno 0 … 4 | Vecinos por punto |
| `dim` | int | `2` | 1 … 3 | Dimensión |
| `eps` | float | `0.5` | 1e-09 … 1000 | eps |
| `semilla` | int | `0` | 0 … 2147483647 | Semilla reproducible (1.9). |
| `presupuesto` | int | `5000000` | 1 … 10000000 | Tope de operaciones del solver (1.9). |

**Forma de `datos`** (tomada de la respuesta real con los parámetros por defecto)

```text
{
  variante: texto
  eps: num
  filas: [
    {
      cercanas: int
      pruebas: int
      detectadas: int
      tasa: num
      primer_contraejemplo: [[num] × 2] × 40
      contraejemplo_truncado: bool
    }
  ] × 3
}
```

**Ejemplo real** (recortado: listas a 1-2 elementos, números a 5 cifras)

```json
{
  "variante": "rejilla_radio_0",
  "eps": 0.5,
  "filas": [
    {
      "cercanas": 0,
      "pruebas": 40,
      "detectadas": 0,
      "tasa": 0.0,
      "primer_contraejemplo": null,
      "contraejemplo_truncado": false
    },
    "…"
  ]
}
```

**Visualización sugerida:** Barras de la tasa de detección por número de vecinos cercanos (0 = error invisible).

**Notas:** `primer_contraejemplo` se recorta a 60 firmas (`contraejemplo_truncado`).

**Costo típico con los parámetros por defecto:** 54.568 operaciones (comparacion_firma: 49.768. acceso_hash: 4.800); ≈ 122 ms de cálculo.

<a id="t1_contador_binario"></a>

#### `t1_contador_binario` — Contador binario: método del potencial

*Tema 1 · Fundamentos · Análisis amortizado y estructuras* · `POST /api/t1_contador_binario` · cuenta operaciones: **sí** · heurístico sin garantía: **no**

k incrementos de un contador binario con la máquina de Turing: costo real por incremento, costo amortizado (real + Δ potencial, con Φ = 2·#unos) y comprobación de la suma telescópica.

**Parámetros**

| Parámetro | Tipo | Defecto | Rango / opciones | Ayuda |
|---|---|---|---|---|
| `k` | int | `64` | 1 … 5000 | Incrementos k |

**Forma de `datos`** (tomada de la respuesta real con los parámetros por defecto)

```text
{
  k: int
  serie: [{i: int, real: int, amortizado: num, potencial: num}] × 64
  total_real: int
  total_amortizado: num
  max_real: int
  max_amortizado: num
  potencial_final: num
  suma_valida: bool
  residuo_telescopio: num
  pasos_de_la_ejecucion: int
  cota_total_4k: int
}
```

**Ejemplo real** (recortado: listas a 1-2 elementos, números a 5 cifras)

```json
{
  "k": 64,
  "serie": [{"i": 1, "real": 2, "amortizado": 4.0, "potencial": 2.0}, "…"],
  "total_real": 254,
  "total_amortizado": 256.0,
  "max_real": 14,
  "max_amortizado": 4.0,
  "potencial_final": 2.0,
  "suma_valida": true,
  "residuo_telescopio": 0.0,
  "pasos_de_la_ejecucion": 254,
  "cota_total_4k": 256
}
```

**Visualización sugerida:** Líneas de costo real, costo amortizado y potencial por incremento; la suma real queda bajo 4k.

**Notas:** El potencial de cada paso se deduce de la definición costo amortizado = real + ΔΦ.

**Costo típico con los parámetros por defecto:** 254 operaciones (paso: 254); ≈ 1.75 ms de cálculo.

<a id="t1_arreglo_dinamico"></a>

#### `t1_arreglo_dinamico` — Arreglo dinámico: crecer y encoger

*Tema 1 · Fundamentos · Análisis amortizado y estructuras* · `POST /api/t1_arreglo_dinamico` · cuenta operaciones: **sí** · heurístico sin garantía: **no**

Compara las políticas de reducción (nunca, cuarto, mitad) con el patrón elegido: oscilar en la frontera hace que 'mitad' copie en cada operación, mientras 'cuarto' sigue siendo O(1) amortizado.

**Parámetros**

| Parámetro | Tipo | Defecto | Rango / opciones | Ayuda |
|---|---|---|---|---|
| `factor` | float | `2.0` | 1.1 … 8 | Factor de crecimiento |
| `patron` | enum | `"oscilar_en_frontera"` | `solo_append`, `oscilar_en_frontera` | Patrón de operaciones |
| `operaciones` | int | `200` | 2 … 3000 | Número de operaciones |
| `reducciones` | lista<str> | `["nunca", "cuarto", "mitad"]` | 1–3 elementos; opciones: `nunca`, `cuarto`, `mitad` | Políticas de reducción |

**Forma de `datos`** (tomada de la respuesta real con los parámetros por defecto)

```text
{
  factor: num
  patron: texto
  configuraciones: [
    {
      reduccion: texto
      serie: [
        {i: int, op: texto, tamano: int, capacidad: int, real: int, amortizado: num, potencial: int}
      ] × 200
      operaciones: int
      total_real: int
      promedio_real: num
      max_real: int
      total_amortizado: num
      max_amortizado: int
      suma_valida: bool
      credito_final: int
      capacidad_final: int
    }
  ] × 3
}
```

**Ejemplo real** (recortado: listas a 1-2 elementos, números a 5 cifras)

```json
{
  "factor": 2.0,
  "patron": "oscilar_en_frontera",
  "configuraciones": [
    {
      "reduccion": "nunca",
      "serie": [
        {
          "i": 1,
          "op": "append",
          "tamano": 1,
          "capacidad": 1,
          "real": 1,
          "amortizado": 2.0,
          "potencial": 1
        },
        "…"
      ],
      "operaciones": 200,
      "total_real": 455,
      "promedio_real": 2.275,
      "max_real": 129,
…
```

**Visualización sugerida:** Una línea de costo real por política de reducción; escalones de capacidad frente a tamaño.

**Notas:** `configuraciones` trae una entrada por política de reducción pedida, cada una con su `serie` completa.

**Costo típico con los parámetros por defecto:** 10.453 operaciones (copia: 9.853. escritura: 492. pop: 108); ≈ 1.72 ms de cálculo.

<a id="t1_splay"></a>

#### `t1_splay` — Árbol splay frente a mover-a-la-raíz

*Tema 1 · Fundamentos · Análisis amortizado y estructuras* · `POST /api/t1_splay` · cuenta operaciones: **sí** · heurístico sin garantía: **no**

Inserta las claves en orden creciente (árbol degenerado) y las accede con un patrón: el splay amortiza a O(log n) y cumple el lema de acceso; mover-a-la-raíz puede costar O(n) por acceso.

**Parámetros**

| Parámetro | Tipo | Defecto | Rango / opciones | Ayuda |
|---|---|---|---|---|
| `n_claves` | int | `63` | 2 … 200 | Número de claves |
| `accesos` | int | `300` | 1 … 1500 | Número de accesos |
| `patron` | enum | `"secuencial"` | `secuencial`, `aleatorio`, `calientes` | calientes: el 90 % de los accesos van a 5 claves. |
| `semilla` | int | `0` | 0 … 2147483647 | Semilla reproducible (1.9). |

**Forma de `datos`** (tomada de la respuesta real con los parámetros por defecto)

```text
{
  n_claves: int
  accesos: int
  patron: texto
  heuristicas: [
    {
      heuristica: texto
      serie: [{i: int, clave: int, rotaciones: int, costo: int, amortizado: num, potencial: num}] × 300
      total_costo: int
      promedio_costo: num
      max_costo: int
      altura_final: int
      potencial_final: num
      arbol_inicial: ArbolPlano
      arbol_final: ArbolPlano
    }
  ] × 2
  lema_de_acceso: {violaciones: [], cumple: bool, cota: texto}
  log2_n: num
}
```

**Ejemplo real** (recortado: listas a 1-2 elementos, números a 5 cifras)

```json
{
  "n_claves": 63,
  "accesos": 300,
  "patron": "secuencial",
  "heuristicas": [
    {
      "heuristica": "splay",
      "serie": [
        {
          "i": 1,
          "clave": 0,
          "rotaciones": 62,
          "costo": 62,
          "amortizado": -78.355,
          "potencial": 149.64
        },
        "…"
      ],
      "total_costo": 1222,
      "promedio_costo": 4.0733,
      "max_costo": 62,
      "altura_final": 48,
…
```

**Visualización sugerida:** Dibujar `arbol_inicial` y `arbol_final` de cada heurística desde la lista plana; líneas de costo por acceso, splay frente a mover-a-la-raíz.

**Notas:** Los árboles son listas planas `{raiz, nodos: [{clave, izq, der}]}` (un árbol degenerado tendría profundidad n y no cabe anidado). `lema_de_acceso.violaciones` vacío = el lema se cumple.

**Costo típico con los parámetros por defecto:** 26.070 operaciones (comparacion: 13.485. rotacion: 12.585); ≈ 92 ms de cálculo.

<a id="t1_union_find"></a>

#### `t1_union_find` — Union-Find en cinco configuraciones

*Tema 1 · Fundamentos · Análisis amortizado y estructuras* · `POST /api/t1_union_find` · cuenta operaciones: **sí** · heurístico sin garantía: **no**

Ejecuta la misma secuencia de uniones y búsquedas en las cinco configuraciones y mide pasos por operación, altura y las propiedades P1-P3 del rango. Todas dan la misma partición; solo cambia el costo.

**Parámetros**

| Parámetro | Tipo | Defecto | Rango / opciones | Ayuda |
|---|---|---|---|---|
| `n` | int | `500` | 2 … 2000 | Elementos n |
| `patron` | enum | `"cadena"` | `cadena`, `aleatorio` | cadena: uniones adversarias que alargan el árbol y luego búsquedas del elemento más profundo. |
| `consultas` | int | `500` | 0 … 2000 | Búsquedas tras las uniones |
| `semilla` | int | `0` | 0 … 2147483647 | Semilla reproducible (1.9). |

**Forma de `datos`** (tomada de la respuesta real con los parámetros por defecto)

```text
{
  n: int
  patron: texto
  operaciones: int
  log2_n: num
  configuraciones: [
    {
      id: texto
      nombre: texto
      pasos_totales: int
      pasos_uniones: int
      pasos_busquedas: int
      max_pasos_operacion: int
      altura_maxima: int
      conjuntos: int
      propiedades_ok: bool
      propiedad_violada: texto
      pasos_por_operacion: [int] × 999
    }
  ] × 5
}
```

**Ejemplo real** (recortado: listas a 1-2 elementos, números a 5 cifras)

```json
{
  "n": 500,
  "patron": "cadena",
  "operaciones": 999,
  "log2_n": 8.9658,
  "configuraciones": [
    {
      "id": "ingenuo",
      "nombre": "Ingenuo (sin rango ni compresión)",
      "pasos_totales": 249500,
      "pasos_uniones": 0,
      "pasos_busquedas": 249500,
      "max_pasos_operacion": 499,
      "altura_maxima": 499,
      "conjuntos": 1,
      "propiedades_ok": false,
      "propiedad_violada": "P1: el nodo 0 (rango 0) no tiene rango menor que su padre 1",
      "pasos_por_operacion": [0, 0, "…"]
    },
    "…"
  ]
}
```

**Visualización sugerida:** Líneas de pasos acumulados por operación para las 5 configuraciones; tabla de propiedades P1-P3.

**Notas:** `pasos_por_operacion` va en el orden de las operaciones (uniones y luego búsquedas). Solo `solo_rango` y `rango_y_compresion` cumplen las propiedades P1-P3.

**Costo típico con los parámetros por defecto:** 253.490 operaciones (paso: 253.490); ≈ 110 ms de cálculo.

<a id="t1_simetrias"></a>

#### `t1_simetrias` — Simetrías por conmutatividad (Union-Find)

*Tema 1 · Fundamentos · Análisis amortizado y estructuras* · `POST /api/t1_simetrias` · cuenta operaciones: **sí** · heurístico sin garantía: **no**

Agrupa en clases las fórmulas equivalentes por conmutatividad de + y * usando Union-Find y mide cuánto se reduce el espacio.

**Parámetros**

- Grupo **Gramática** (sección 1.10): `constantes`, `unarios`, `binarios`.

| Parámetro | Tipo | Defecto | Rango / opciones | Ayuda |
|---|---|---|---|---|
| `variable` | enum | `"x"` | `x`, `t`, `a`, `n` | Nombre de la variable independiente de la gramática. |
| `max_tam` | int | `4` | 1 … 6 | Tamaño máximo |
| `max_ejemplos` | int | `10` | 0 … 50 | Clases de ejemplo |

**Forma de `datos`** (tomada de la respuesta real con los parámetros por defecto)

```text
{
  gramatica: {
    variables: [texto] × 1
    constantes: [num] × 2
    unarios: [texto] × 1
    binarios: [texto] × 4
    terminales: int
  }
  total: int
  clases: int
  reduccion: num
  por_tamano: [{tamano: int, formulas: int, clases: int}] × 4
  ejemplos: [[texto] × 2] × 10
  pasos_union_find: int
}
```

**Ejemplo real** (recortado: listas a 1-2 elementos, números a 5 cifras)

```json
{
  "gramatica": {
    "variables": ["x"],
    "constantes": [1.0, 2.0],
    "unarios": ["sqrt"],
    "binarios": ["+", "-", "…"],
    "terminales": 3
  },
  "total": 156,
  "clases": 126,
  "reduccion": 1.2381,
  "por_tamano": [{"tamano": 1, "formulas": 3, "clases": 3}, "…"],
  "ejemplos": [["x + 1", "1 + x"], "…"],
  "pasos_union_find": 30
}
```

**Visualización sugerida:** Barras de fórmulas frente a clases por tamaño; lista de clases de ejemplo.

**Costo típico con los parámetros por defecto:** 186 operaciones (construccion: 156. paso: 30); ≈ 1.55 ms de cálculo.

<a id="t1_cotas_orden"></a>

#### `t1_cotas_orden` — Cota de información para ordenar

*Tema 1 · Fundamentos · Cotas inferiores* · `POST /api/t1_cotas_orden` · cuenta operaciones: **no** · heurístico sin garantía: **no**

Toda ordenación por comparaciones necesita ⌈log₂ n!⌉ comparaciones en el peor caso: tabla de la cota, peor caso exacto de inserción y mergesort, y el árbol de decisión completo para n pequeño.

**Parámetros**

| Parámetro | Tipo | Defecto | Rango / opciones | Ayuda |
|---|---|---|---|---|
| `n_cota` | int | `12` | 1 … 40 | Tabla de la cota hasta n |
| `n_exacto` | int | `6` | 1 … 7 | Prueba las n! permutaciones. |
| `algoritmo` | enum | `"mergesort"` | `insercion`, `mergesort` | Algoritmo del árbol |
| `n_arbol` | int | `3` | 1 … 6 | n del árbol de decisión |

**Forma de `datos`** (tomada de la respuesta real con los parámetros por defecto)

```text
{
  tabla_cota: [{n: int, factorial: int, cota: int, n_log2_n: num}] × 12
  peor_caso_exacto: [{n: int, cota: int, insercion: int, mergesort: int}] × 6
  arbol_de_decision: {
    algoritmo: texto
    n: int
    altura: int
    hojas: int
    factorial: int
    cota: int
    optimo: bool
    arbol: {
      pregunta: [int] × 2
      si: {
        pregunta: [int] × 2
        si: {pregunta: [int] × 2, si: {salida: [int] × 3}, no: {salida: [int] × 3}}
        no: {salida: [int] × 3}
      }
      no: {
        pregunta: [int] × 2
        si: {pregunta: [int] × 2, si: {salida: [int] × 3}, no: {salida: [int] × 3}}
        no: {salida: [int] × 3}
      }
    }
  }
}
```

**Ejemplo real** (recortado: listas a 1-2 elementos, números a 5 cifras)

```json
{
  "tabla_cota": [{"n": 1, "factorial": 1, "cota": 0, "n_log2_n": 0.0}, "…"],
  "peor_caso_exacto": [{"n": 1, "cota": 0, "insercion": 0, "mergesort": 0}, "…"],
  "arbol_de_decision": {
    "algoritmo": "mergesort",
    "n": 3,
    "altura": 3,
    "hojas": 6,
    "factorial": 6,
    "cota": 3,
    "optimo": true,
    "arbol": {
      "pregunta": [2, 1],
      "si": {
        "pregunta": [2, 0],
        "si": {"pregunta": [1, 0], "si": "{…}", "no": "{…}"},
        "no": {"salida": [0, 2, "…"]}
      },
      "no": {
        "pregunta": [1, 0],
        "si": {"pregunta": [2, 0], "si": "{…}", "no": "{…}"},
        "no": {"salida": [0, 1, "…"]}
…
```

**Visualización sugerida:** Dibujar el árbol de decisión (`pregunta`/`si`/`no`); tabla de la cota frente al peor caso exacto.

**Notas:** `arbol_de_decision.arbol` está anidado: nodo `{pregunta: [i, j], si, no}`; las hojas traen el orden resultante.

**Costo típico con los parámetros por defecto:** no cuenta operaciones; ≈ 16.6 ms de cálculo.

<a id="t1_adversario"></a>

#### `t1_adversario` — Argumento del adversario: hay que mirar todas

*Tema 1 · Fundamentos · Cotas inferiores* · `POST /api/t1_adversario` · cuenta operaciones: **no** · heurístico sin garantía: **no**

Un adversario responde a las consultas de cuatro algoritmos para hallar el mínimo; cualquiera que se salte una candidata recibe una instancia concreta donde falla.

**Parámetros**

| Parámetro | Tipo | Defecto | Rango / opciones | Ayuda |
|---|---|---|---|---|
| `n` | int | `8` | 2 … 64 | Candidatas n |

**Forma de `datos`** (tomada de la respuesta real con los parámetros por defecto)

```text
{
  n: int
  cota_consultas: int
  filas: [
    {
      algoritmo: texto
      consultas: int
      respuesta: int
      correcto_contra_adversario: bool
      instancia_que_lo_engana: [num] × 8
      verificacion_en_la_instancia: {correcto: bool, respuesta: int}
    }
  ] × 4
}
```

**Ejemplo real** (recortado: listas a 1-2 elementos, números a 5 cifras)

```json
{
  "n": 8,
  "cota_consultas": 8,
  "filas": [
    {
      "algoritmo": "evaluar_todas",
      "consultas": 8,
      "respuesta": 0,
      "correcto_contra_adversario": true,
      "instancia_que_lo_engana": null,
      "verificacion_en_la_instancia": null
    },
    "…"
  ]
}
```

**Visualización sugerida:** Tabla de algoritmos con la instancia que engaña a cada uno.

**Costo típico con los parámetros por defecto:** no cuenta operaciones; ≈ 0.09 ms de cálculo.

<a id="t1_omision"></a>

#### `t1_omision` — Omitir candidatas: el óptimo se pierde

*Tema 1 · Fundamentos · Cotas inferiores* · `POST /api/t1_omision` · cuenta operaciones: **sí** · heurístico sin garantía: **no**

Busca la mejor fórmula con mejor_formula omitiendo las últimas k candidatas: cuando la omitida es la óptima, el error empeora.

**Parámetros**

- Grupo **Conjunto de datos** (sección 1.10): `conjunto`, `n`, `ruido`, `semilla`.
- Grupo **Gramática** (sección 1.10): `constantes`, `unarios`, `binarios`.
- Grupo **Métrica** (sección 1.10): `metrica`.

| Parámetro | Tipo | Defecto | Rango / opciones | Ayuda |
|---|---|---|---|---|
| `max_tam` | int | `4` | 1 … 5 | Tamaño máximo |
| `omitir_ultimas` | lista<int> | `[0, 20, 50, 70, 100]` | 1–8 elementos; cada uno 0 … 100000 | Candidatas omitidas al final |

**Forma de `datos`** (tomada de la respuesta real con los parámetros por defecto)

```text
{
  conjunto: {nombre: texto, nombre_x: texto, ley_oculta: texto, n: int}
  n_candidatas: int
  indice_optimo: int
  formula_optima: texto
  filas: [{omitidas: int, indice: int, formula: texto, error: num, encuentra_el_optimo: bool}] × 5
}
```

**Ejemplo real** (recortado: listas a 1-2 elementos, números a 5 cifras)

```json
{
  "conjunto": {"nombre": "Kepler (8 planetas)", "nombre_x": "a", "ley_oculta": "a * sqrt(a)", "n": 8},
  "n_candidatas": 156,
  "indice_optimo": 86,
  "formula_optima": "a * sqrt(a)",
  "filas": [
    {
      "omitidas": 0,
      "indice": 86,
      "formula": "a * sqrt(a)",
      "error": 0.0015623,
      "encuentra_el_optimo": true
    },
    "…"
  ]
}
```

**Visualización sugerida:** Barras del error al omitir las últimas k candidatas, marcando cuándo se pierde el óptimo.

**Costo típico con los parámetros por defecto:** 15.276 operaciones (nodo: 15.120. construccion: 156); ≈ 16.6 ms de cálculo.

<a id="t1_conteo"></a>

#### `t1_conteo` — Ordenar por conteo rompe la cota

*Tema 1 · Fundamentos · Cotas inferiores* · `POST /api/t1_conteo` · cuenta operaciones: **sí** · heurístico sin garantía: **no**

Con claves enteras acotadas, ordenar por conteo cuesta O(n + k) y supera ⌈log₂ n!⌉: la cota solo vale para comparaciones.

**Parámetros**

| Parámetro | Tipo | Defecto | Rango / opciones | Ayuda |
|---|---|---|---|---|
| `tamanos` | lista<int> | `[100, 1000, 5000]` | 1–6 elementos; cada uno 2 … 10000 | Tamaños n |
| `maximo` | int | `100` | 1 … 100000 | Valor máximo de las claves |
| `semilla` | int | `0` | 0 … 2147483647 | Semilla reproducible (1.9). |

**Forma de `datos`** (tomada de la respuesta real con los parámetros por defecto)

```text
{
  filas: [
    {
      n: int
      maximo: int
      operaciones_conteo: int
      comparaciones_mergesort: int
      cota_comparaciones: int
      conteo_bajo_la_cota: bool
      correcto: bool
    }
  ] × 3
}
```

**Ejemplo real** (recortado: listas a 1-2 elementos, números a 5 cifras)

```json
{
  "filas": [
    {
      "n": 100,
      "maximo": 100,
      "operaciones_conteo": 301,
      "comparaciones_mergesort": 539,
      "cota_comparaciones": 525,
      "conteo_bajo_la_cota": true,
      "correcto": true
    },
    "…"
  ]
}
```

**Visualización sugerida:** Barras de operaciones del conteo frente a comparaciones del mergesort y la cota ⌈log₂ n!⌉.

**Costo típico con los parámetros por defecto:** 76.795 operaciones (comparacion: 64.292. acceso: 12.200. acumular: 303); ≈ 147 ms de cálculo.

<a id="t1_identificacion"></a>

#### `t1_identificacion` — Identificar la ley: diseño de experimento

*Tema 1 · Fundamentos · Cotas inferiores* · `POST /api/t1_identificacion` · cuenta operaciones: **sí** · heurístico sin garantía: **no**

Entre las fórmulas distinguibles en los x del conjunto, calcula la cota ⌈log₂ K⌉ de consultas «¿f(x) ≤ umbral?», construye el mejor diseño de experimento y el camino de consultas que identifica la ley oculta.

**Parámetros**

- Grupo **Conjunto de datos** (sección 1.10): `conjunto`, `ruido`, `semilla`.
- Grupo **Gramática** (sección 1.10): `constantes`, `unarios`, `binarios`.

| Parámetro | Tipo | Defecto | Rango / opciones | Ayuda |
|---|---|---|---|---|
| `n` | int | `30` | 2 … 150 | Puntos del conjunto sintético. |
| `max_tam` | int | `4` | 1 … 5 | Tamaño máximo |

**Forma de `datos`** (tomada de la respuesta real con los parámetros por defecto)

```text
{
  conjunto: {nombre: texto, nombre_x: texto, ley_oculta: texto, n: int}
  n_formulas: int
  n_clases_distinguibles: int
  cota_consultas: int
  peor_caso: int
  medio: num
  x_separadores: [int] × 7
  ley: {formula: texto, profundidad: int, camino: [{x_indice: int, x: num, umbral: num, respuesta: bool}] × 6}
  candidatas: [{formula: texto, profundidad: int}] × 59
}
```

**Ejemplo real** (recortado: listas a 1-2 elementos, números a 5 cifras)

```json
{
  "conjunto": {"nombre": "Kepler (8 planetas)", "nombre_x": "a", "ley_oculta": "a * sqrt(a)", "n": 8},
  "n_formulas": 156,
  "n_clases_distinguibles": 59,
  "cota_consultas": 6,
  "peor_caso": 6,
  "medio": 5.9153,
  "x_separadores": [0, 1, "…"],
  "ley": {
    "formula": "a * sqrt(a)",
    "profundidad": 6,
    "camino": [{"x_indice": 0, "x": 0.387, "umbral": 0.87977, "respuesta": true}, "…"]
  },
  "candidatas": [{"formula": "a", "profundidad": 6}, "…"]
}
```

**Visualización sugerida:** Histograma de `profundidad` de las candidatas; lista paso a paso del `camino` de consultas de la ley.

**Notas:** `conjunto` limita `n` a 150 por costo. `ley` es `null` si la fórmula oculta no aparece entre las candidatas.

**Costo típico con los parámetros por defecto:** 156 operaciones (construccion: 156); ≈ 10.3 ms de cálculo.

### Tema 2 · Técnicas

<a id="t2_espectro"></a>

#### `t2_espectro` — Espectro, picos y términos periódicos

*Tema 2 · Técnicas · FFT y análisis espectral* · `POST /api/t2_espectro` · cuenta operaciones: **sí** · heurístico sin garantía: **SÍ**

Calcula la FFT de una serie en rejilla uniforme, localiza los picos, refina su frecuencia y propone los términos sin(ωt) y cos(ωt) que SolverEspectral ajusta por mínimos cuadrados.

**Parámetros**

- Grupo **Conjunto de datos (completo)** (sección 1.10): `conjunto`, `n`, `ruido`, `semilla`, `amplitud`, `frecuencia`, `paso`, `amortiguamiento`, `expresion`, `variable`, `x_min`, `x_max`, `puntos`, `nombre_x`. Defectos distintos de los del grupo: `conjunto`=`"oscilador"`, `n`=`128`, `ruido`=`0.05`.

| Parámetro | Tipo | Defecto | Rango / opciones | Ayuda |
|---|---|---|---|---|
| `quitar_media` | bool | `true` | `true` / `false` | Evita el pico en frecuencia 0. |
| `relleno` | int | `1` | 1 … 8 | Multiplica el largo antes de la FFT: interpola el espectro. |
| `cuantos` | int | `1` | 1 … 8 | Picos a usar |
| `refinar` | enum | `"ajuste"` | `ninguno`, `jacobsen`, `ajuste` | Refinamiento de la frecuencia |
| `min_ciclos` | float | `2.0` | 0 … 50 | Mínimo de ciclos en la ventana |
| `presupuesto` | int | `1000000` | 1 … 10000000 | Tope de operaciones del solver (1.9). |

**Forma de `datos`** (tomada de la respuesta real con los parámetros por defecto)

```text
{
  conjunto: {nombre: texto, nombre_x: texto, ley_oculta: texto, n: int}
  dt: num
  frecuencia_muestreo: num
  nyquist: num
  N: int
  resolucion: num
  espectro: [{frecuencia: num, amplitud: num}] × 65
  picos: [{indice: int, frecuencia: num, magnitud: num, frecuencia_refinada: num, periodo: num}] × 1
  terminos_propuestos: [texto] × 2
  amplitudes: [num] × 1
  constante: num
  resultado: {
    formula: texto
    tamano: int
    error: num
    operaciones: int
    agotado: bool
    detalle: {
      m: int
      refinar: texto
      frecuencias_sin_refinar: [num] × 1
      frecuencias: [num] × 1
      amplitudes: [num] × 1
      constante: num
      resolucion: num
      N: int
    }
    arbol: ArbolFormula
    curva: Serie × 200
    residuos: Residuos × 128
  }
  puntos: Serie × 128
  frecuencia_esperada: num
  error_relativo_frecuencia: num
  garantia: texto
  aviso: texto
}
```

**Ejemplo real** (recortado: listas a 1-2 elementos, números a 5 cifras)

```json
{
  "conjunto": {
    "nombre": "Oscilador sintético (n=128, ruido=0.05, f=0.5, paso=0.1, semilla=0)",
    "nombre_x": "t",
    "ley_oculta": "2 * sin(3.14159 * t)",
    "n": 128
  },
  "dt": 0.1,
  "frecuencia_muestreo": 10.0,
  "nyquist": 5.0,
  "N": 128,
  "resolucion": 0.078125,
  "espectro": [{"frecuencia": 0.0, "amplitud": 2.2204e-16}, "…"],
  "picos": [
    {
      "indice": 6,
      "frecuencia": 0.46875,
      "magnitud": 99.321,
      "frecuencia_refinada": 0.49965,
      "periodo": 2.1333
    }
  ],
…
```

**Visualización sugerida:** Espectro (amplitud frente a frecuencia) con los picos marcados; serie + curva ajustada (`resultado.curva`).

**Notas:** Solo admite conjuntos en rejilla uniforme (`oscilador`, `ley_construida`); con otros responde 422 con `parametro: "conjunto"`. `espectro` trae N/2+1 puntos.

**Costo típico con los parámetros por defecto:** 68.736 operaciones (op_vectorial: 66.048. suma: 1.792. mult: 896); ≈ 27.8 ms de cálculo.

<a id="t2_alias"></a>

#### `t2_alias` — Alias por submuestreo

*Tema 2 · Técnicas · FFT y análisis espectral* · `POST /api/t2_alias` · cuenta operaciones: **sí** · heurístico sin garantía: **no**

Submuestrea una senoide y compara el pico del espectro con la frecuencia alias que predice |f − fs·round(f/fs)|.

**Parámetros**

| Parámetro | Tipo | Defecto | Rango / opciones | Ayuda |
|---|---|---|---|---|
| `n` | int | `128` | 16 … 2000 | Puntos |
| `ruido` | float | `0.02` | 0 … 1 | Ruido relativo |
| `semilla` | int | `0` | 0 … 2147483647 | Semilla reproducible (1.9). |
| `frecuencia` | float | `0.5` | 0.01 … 50 | Frecuencia verdadera |
| `paso` | float | `0.1` | 0.001 … 1 | Paso de muestreo |
| `cada` | int | `12` | 1 … 40 | Submuestrear cada k puntos |

**Forma de `datos`** (tomada de la respuesta real con los parámetros por defecto)

```text
{
  frecuencia_verdadera: num
  original: {
    dt: num
    nyquist: num
    n: int
    pico: num
    espectro: [{frecuencia: num, amplitud: num}] × 65
    puntos: Serie × 128
  }
  submuestreado: {
    cada: int
    dt: num
    nyquist: num
    n: int
    pico: num
    espectro: [{frecuencia: num, amplitud: num}] × 9
    puntos: Serie × 11
  }
  frecuencia_alias_predicha: num
  hay_alias: bool
  coincide: bool
  resolucion_submuestreado: num
}
```

**Ejemplo real** (recortado: listas a 1-2 elementos, números a 5 cifras)

```json
{
  "frecuencia_verdadera": 0.5,
  "original": {
    "dt": 0.1,
    "nyquist": 5.0,
    "n": 128,
    "pico": 0.46875,
    "espectro": [{"frecuencia": 0.0, "amplitud": 2.4425e-15}, "…"],
    "puntos": [{"x": 0.0, "y": 0.037669}, "…"]
  },
  "submuestreado": {
    "cada": 12,
    "dt": 1.2,
    "nyquist": 0.41667,
    "n": 11,
    "pico": 0.36458,
    "espectro": [{"frecuencia": 0.0, "amplitud": 8.2573e-16}, "…"],
    "puntos": [{"x": 0.0, "y": 0.037669}, "…"]
  },
  "frecuencia_alias_predicha": 0.33333,
  "hay_alias": true,
  "coincide": true,
…
```

**Visualización sugerida:** Dos espectros superpuestos (original y submuestreado) con líneas verticales en la frecuencia verdadera y en la alias predicha.

**Notas:** `frecuencia` debe ser menor que la de Nyquist del muestreo original; `coincide` compara el pico del espectro submuestreado con la alias predicha.

**Costo típico con los parámetros por defecto:** 1.440 operaciones (suma: 960. mult: 480); ≈ 0.85 ms de cálculo.

<a id="t2_multiplicar_fft"></a>

#### `t2_multiplicar_fft` — Multiplicar polinomios: escolar, Karatsuba y FFT

*Tema 2 · Técnicas · FFT y análisis espectral* · `POST /api/t2_multiplicar_fft` · cuenta operaciones: **sí** · heurístico sin garantía: **no**

Cuenta las operaciones de los tres algoritmos para varios grados (pendientes log-log ≈ 2, 1,58 y ~1), muestra el error de redondeo de la FFT con coeficientes grandes y una variante defectuosa con largo de FFT insuficiente.

**Parámetros**

| Parámetro | Tipo | Defecto | Rango / opciones | Ayuda |
|---|---|---|---|---|
| `tamanos` | lista<int> | `[8, 32, 128, 512]` | 2–8 elementos; cada uno 2 … 1024 | Coeficientes por polinomio |
| `cifras` | int | `3` | 1 … 6 | Cifras por coeficiente |
| `semilla` | int | `0` | 0 … 2147483647 | Semilla reproducible (1.9). |
| `n_redondeo` | int | `1024` | 16 … 4096 | N para el error de redondeo |
| `cifras_redondeo` | lista<int> | `[1, 3, 5, 7]` | 1–6 elementos; cada uno 1 … 12 | Cifras (redondeo) |
| `n_variante` | int | `9` | 2 … 300 | Falla cuando 2n − 1 = 2^k + 1 (por ejemplo n = 9): la FFT queda corta y los coeficientes se enrollan. |

**Forma de `datos`** (tomada de la respuesta real con los parámetros por defecto)

```text
{
  filas: [
    {
      n: int
      operaciones_escolar: int
      operaciones_karatsuba: int
      operaciones_fft: int
      escolar_correcto: bool
      karatsuba_correcto: bool
      fft_correcto: bool
    }
  ] × 4
  pendientes: {escolar: [num] × 3, karatsuba: [num] × 3, fft: [num] × 3}
  redondeo: [
    {
      N: int
      cifras: int
      error_maximo: num
      coeficientes_equivocados: int
      coeficiente_maximo: int
      suma_de_coeficientes: int
    }
  ] × 4
  variante_defectuosa: {
    n: int
    esperado: [int] × 17
    obtenido: [int] × 16
    correcta: bool
    coeficientes_distintos: int
    fft_correcta_en_el_mismo_caso: bool
  }
}
```

**Ejemplo real** (recortado: listas a 1-2 elementos, números a 5 cifras)

```json
{
  "filas": [
    {
      "n": 8,
      "operaciones_escolar": 128,
      "operaciones_karatsuba": 190,
      "operaciones_fft": 320,
      "escolar_correcto": true,
      "karatsuba_correcto": true,
      "fft_correcto": true
    },
    "…"
  ],
  "pendientes": {"escolar": [2.0, 2.0, "…"], "karatsuba": [1.7568, 1.6519, "…"], "fft": [1.268, 1.195, "…"]},
  "redondeo": [
    {
      "N": 1024,
      "cifras": 1,
      "error_maximo": 2.7285e-12,
      "coeficientes_equivocados": 0,
      "coeficiente_maximo": 10063,
      "suma_de_coeficientes": 5006064
…
```

**Visualización sugerida:** Líneas log-log de operaciones frente a n para los tres algoritmos con sus `pendientes`; tabla del error de redondeo y de la variante defectuosa.

**Notas:** `pendientes` son entre filas consecutivas. `redondeo[].coeficientes_equivocados` crece con las cifras: la FFT con coma flotante deja de ser exacta.

**Costo típico con los parámetros por defecto:** 843.584 operaciones (suma: 520.004. mult: 323.580); ≈ 176 ms de cálculo.

<a id="t2_maestro"></a>

#### `t2_maestro` — Teorema maestro: T(n) = a·T(n/b) + n^d

*Tema 2 · Técnicas · FFT y análisis espectral* · `POST /api/t2_maestro` · cuenta operaciones: **no** · heurístico sin garantía: **no**

Clasifica la recurrencia (raíz, empate u hojas), muestra el trabajo por nivel del árbol de recursión y verifica con la recurrencia resuelta que T(n)/g(n) queda acotada.

**Parámetros**

| Parámetro | Tipo | Defecto | Rango / opciones | Ayuda |
|---|---|---|---|---|
| `a` | int | `2` | 1 … 16 | Subproblemas a |
| `b` | int | `2` | 2 … 8 | Factor de reducción b |
| `d` | float | `1.0` | 0 … 4 | Exponente del trabajo d |
| `exponente_n` | int | `10` | 1 … 20 | n = b^L (L) |
| `exponente_max` | int | `12` | 3 … 20 | Verificar hasta b^L |

**Forma de `datos`** (tomada de la respuesta real con los parámetros por defecto)

```text
{
  caso: {caso: texto, razon: num, exponente: num, con_log: bool, notacion: texto}
  n: int
  niveles: [{nivel: int, trabajo: num, subproblemas: int, tamano: num}] × 11
  razones_t_sobre_g: [{n: int, razon: num}] × 12
  acotado: bool
  clasicos: [
    {
      nombre: texto
      a: int
      b: int
      d: int
      caso: {caso: texto, razon: num, exponente: int, con_log: bool, notacion: texto}
    }
  ] × 6
}
```

**Ejemplo real** (recortado: listas a 1-2 elementos, números a 5 cifras)

```json
{
  "caso": {"caso": "empate", "razon": 1.0, "exponente": 1.0, "con_log": true, "notacion": "Θ(n^1 log n)"},
  "n": 1024,
  "niveles": [{"nivel": 0, "trabajo": 1024.0, "subproblemas": 1, "tamano": 1024.0}, "…"],
  "razones_t_sobre_g": [{"n": 2, "razon": 2.8854}, "…"],
  "acotado": true,
  "clasicos": [
    {
      "nombre": "Búsqueda binaria",
      "a": 1,
      "b": 2,
      "d": 0,
      "caso": {"caso": "empate", "razon": 1.0, "exponente": 0, "con_log": true, "notacion": "Θ(log n)"}
    },
    "…"
  ]
}
```

**Visualización sugerida:** Barras del trabajo por nivel del árbol de recursión; línea de las razones T/g; tabla de recurrencias clásicas.

**Notas:** `caso.caso` es `raiz`, `empate` u `hojas`. `n` puede ser grande (b^exponente_n).

**Costo típico con los parámetros por defecto:** no cuenta operaciones; ≈ 0.17 ms de cálculo.

<a id="t2_matroides"></a>

#### `t2_matroides` — Matroides: el goloso es óptimo… cuando hay intercambio

*Tema 2 · Técnicas · Golosos y matroides* · `POST /api/t2_matroides` · cuenta operaciones: **sí** · heurístico sin garantía: **no**

Tres casos: (lineal) términos de la biblioteca como columnas, donde el goloso es óptimo; (sin_intercambio) un sistema de independencia que viola el axioma de intercambio y donde el goloso falla; (por_pares) un oráculo de independencia por pares que no coincide con la independencia lineal.

**Parámetros**

- Grupo **Conjunto de datos** (sección 1.10): `conjunto`, `n`, `ruido`, `semilla`.
- Grupo **Gramática** (sección 1.10): `constantes`, `unarios`, `binarios`.

| Parámetro | Tipo | Defecto | Rango / opciones | Ayuda |
|---|---|---|---|---|
| `caso` | enum | `"lineal"` | `lineal`, `sin_intercambio`, `por_pares` | Caso |
| `max_tam` | int | `3` | 1 … 4 | Tamaño máximo de los términos |
| `n_elementos` | int | `11` | 2 … 12 | Los primeros n términos de la biblioteca; la verificación exhaustiva admite hasta 12. |
| `presupuesto` | int | `2000000` | 1 … 4000000 | Tope de operaciones del solver (1.9). |

**Forma de `datos`** (tomada de la respuesta real con los parámetros por defecto)

```text
{
  caso: texto
  n: int
  elementos: [{indice: int, formula: texto, costo: num}] × 11
  axiomas: {
    cumple: bool
    mensaje: null
    estadisticas: {subconjuntos: int, independientes: int, bases: int, rango: int}
  }
  goloso: {
    elegidos: [int] × 5
    descartados: [int] × 6
    costo: num
    pasos: [{paso: int, elemento: int, costo: num, aceptado: bool}] × 11
  }
  optimo: {costo: num, bases: [[int] × 5] × 2}
  goloso_es_optimo: bool
  razon: num
  rango_lineal: int
}
```

**Ejemplo real** (recortado: listas a 1-2 elementos, números a 5 cifras)

```json
{
  "caso": "lineal",
  "n": 11,
  "elementos": [{"indice": 0, "formula": "a", "costo": 1.0}, "…"],
  "axiomas": {
    "cumple": true,
    "mensaje": null,
    "estadisticas": {"subconjuntos": 2048, "independientes": 176, "bases": 14, "rango": 5}
  },
  "goloso": {
    "elegidos": [0, 1, "…"],
    "descartados": [2, 4, "…"],
    "costo": 10.0,
    "pasos": [{"paso": 1, "elemento": 0, "costo": 1.0, "aceptado": true}, "…"]
  },
  "optimo": {"costo": 10.0, "bases": [[0, 1, "…"], "…"]},
  "goloso_es_optimo": true,
  "razon": 1.0,
  "rango_lineal": 5
}
```

**Visualización sugerida:** Animación del goloso con `goloso.pasos` (aceptado/rechazado); comparación del costo del goloso con el óptimo; mensaje del axioma violado.

**Notas:** En el caso `sin_intercambio` el axioma falla (`axiomas.cumple: false`) y el goloso paga más que el óptimo. En `por_pares` hay `discrepancia` entre la independencia por pares y la lineal.

**Costo típico con los parámetros por defecto:** 459.704 operaciones (op_vectorial: 459.264. nodo: 352. construccion: 44); ≈ 157 ms de cálculo.

<a id="t2_goloso"></a>

#### `t2_goloso` — Selección hacia adelante frente al mejor subconjunto

*Tema 2 · Técnicas · Golosos y matroides* · `POST /api/t2_goloso` · cuenta operaciones: **sí** · heurístico sin garantía: **SÍ**

Elige k términos de la biblioteca uno a uno por mayor ganancia de error (goloso) y lo compara con el mejor subconjunto exacto cuando es calculable: aquí el criterio de error ya no es un matroide y el goloso puede perder.

**Parámetros**

- Grupo **Conjunto de datos** (sección 1.10): `conjunto`, `n`, `ruido`, `semilla`.
- Grupo **Gramática** (sección 1.10): `constantes`, `unarios`, `binarios`.

| Parámetro | Tipo | Defecto | Rango / opciones | Ayuda |
|---|---|---|---|---|
| `max_tam` | int | `4` | 1 … 4 | Tamaño máximo de los términos |
| `k` | int | `2` | 1 … 6 | Términos a elegir |
| `reduccion` | enum | `"paralelas"` | `ninguna`, `paralelas`, `base` | ninguna, paralelas (quita columnas proporcionales) o base (solo una base lineal). |
| `presupuesto` | int | `2000000` | 1 … 4000000 | Tope de operaciones del solver (1.9). |

**Forma de `datos`** (tomada de la respuesta real con los parámetros por defecto)

```text
{
  conjunto: {nombre: texto, nombre_x: texto, ley_oculta: texto, n: int}
  terminos_en_biblioteca: int
  terminos_tras_reducir: int
  pasos: [{paso: int, indice: int, termino: texto, costo: int, error: num}] × 2
  goloso: {indices: [int] × 2, error: num, formula: texto, coeficientes: [num] × 2}
  exacto: {indices: [int] × 2, terminos: [texto] × 2, error: num}
  razon_error: num
  goloso_es_optimo: bool
  curva: Serie × 200
  residuos: Residuos × 8
  puntos: Serie × 8
  garantia: texto
  aviso: texto
}
```

**Ejemplo real** (recortado: listas a 1-2 elementos, números a 5 cifras)

```json
{
  "conjunto": {"nombre": "Kepler (8 planetas)", "nombre_x": "a", "ley_oculta": "a * sqrt(a)", "n": 8},
  "terminos_en_biblioteca": 64,
  "terminos_tras_reducir": 23,
  "pasos": [{"paso": 1, "indice": 35, "termino": "a * sqrt(a)", "costo": 4, "error": 7.6358e-05}, "…"],
  "goloso": {
    "indices": [35, 3],
    "error": 6.6097e-05,
    "formula": "(0.999318 * (a * sqrt(a))) + (0.00256281 * sqrt(a))",
    "coeficientes": [0.99932, 0.0025628]
  },
  "exacto": {"indices": [3, 35], "terminos": ["sqrt(a)", "a * sqrt(a)"], "error": 6.6097e-05},
  "razon_error": 1.0,
  "goloso_es_optimo": true,
  "curva": [{"x": 0.387, "y": 0.24218}, "…"],
  "residuos": [{"x": 0.387, "y": -0.0011802, "observado": 0.241, "predicho": 0.24218}, "…"],
  "puntos": [{"x": 0.387, "y": 0.241}, "…"],
  "garantia": "sin_garantia",
  "aviso": "Heurística sin garantía: puede no encontrar la fórmula correcta ni …"
}
```

**Visualización sugerida:** Lista de `pasos` con el error decreciente; comparación goloso/exacto; curva sobre puntos.

**Notas:** `exacto` es `null` (con advertencia) cuando la búsqueda exacta superaría ~3 s de trabajo estimado.

**Costo típico con los parámetros por defecto:** 1.868 operaciones (nodo: 880. op_vectorial: 768. construccion: 110); ≈ 11.4 ms de cálculo.

<a id="t2_dp_tamano"></a>

#### `t2_dp_tamano` — Programación dinámica por tamaño

*Tema 2 · Técnicas · Programación dinámica y selección de modelo* · `POST /api/t2_dp_tamano` · cuenta operaciones: **sí** · heurístico sin garantía: **no**

Construye la mejor expresión por tamaño guardando un representante por firma (vector de valores en los datos): mismas funciones que la fuerza bruta con muchas menos operaciones. Con 'ancho' se poda y se puede perder el óptimo.

**Parámetros**

- Grupo **Conjunto de datos** (sección 1.10): `conjunto`, `n`, `ruido`, `semilla`.
- Grupo **Gramática** (sección 1.10): `constantes`, `unarios`, `binarios`.
- Grupo **Métrica** (sección 1.10): `metrica`.

| Parámetro | Tipo | Defecto | Rango / opciones | Ayuda |
|---|---|---|---|---|
| `max_tam` | int | `6` | 1 … 10 | Tamaño máximo |
| `cifras` | int | `null` (opcional) | 1 … 15 | Opcional: firmas que coinciden en estas cifras se consideran la misma función. |
| `ancho` | int | `null` (opcional) | 1 … 100000 | Opcional: conserva solo los 'ancho' representantes de menor error por tamaño (rompe la garantía). |
| `verificar_cobertura` | bool | `true` | `true` / `false` | Comprueba que el PD cubre exactamente las firmas de la fuerza bruta (solo hasta tamaño 6). |
| `vigilar` | bool | `false` | `true` / `false` | Vigilar invariantes |
| `presupuesto` | int | `2000000` | 1 … 4000000 | Tope de operaciones del solver (1.9). |
| `max_eventos` | int | `100` | 1 … 5000 | Eventos de traza devueltos (1.8). |

**Forma de `datos`** (tomada de la respuesta real con los parámetros por defecto)

```text
{
  conjunto: {nombre: texto, nombre_x: texto, ley_oculta: texto, n: int}
  gramatica: {
    variables: [texto] × 1
    constantes: [num] × 2
    unarios: [texto] × 1
    binarios: [texto] × 4
    terminales: int
  }
  metrica: texto
  agotado: bool
  niveles: [
    {
      tamano: int
      generadas: int
      representantes: int
      descartadas: int
      podadas_por_ancho: int
      operaciones: int
      mejor_error: num
      mejor_formula: texto
    }
  ] × 6
  mejor: {
    error: num
    formula: texto
    tamano: int
    arbol: ArbolFormula
    curva: Serie × 200
    residuos: Residuos × 8
  }
  mejor_por_tamano: [{tamano: int, formula: texto, error: num}] × 6
  frente_pareto: [{tamano: int, formula: texto, error: num, curva: Serie × 200}] × 3
  costo: {real: int, predicho: int, coincide: bool, fuerza_bruta: int, ahorro: num}
  traza: Traza
  puntos: Serie × 8
  cobertura: {ok: bool, formulas: int, firmas_distintas: int, representantes: int}
  sin_poda: null
}
```

**Traza en `datos.traza`** — eventos observados: `mejora` {formula, tamano, error}; `nivel` {tamano, generadas, representantes, descartadas, mejor_error}. `truncada=false`, `total=9`.

**Ejemplo real** (recortado: listas a 1-2 elementos, números a 5 cifras)

```json
{
  "conjunto": {"nombre": "Kepler (8 planetas)", "nombre_x": "a", "ley_oculta": "a * sqrt(a)", "n": 8},
  "gramatica": {
    "variables": ["a"],
    "constantes": [1.0, 2.0],
    "unarios": ["sqrt"],
    "binarios": ["+", "-", "…"],
    "terminales": 3
  },
  "metrica": "ecm",
  "agotado": false,
  "niveles": [
    {
      "tamano": 1,
      "generadas": 3,
      "representantes": 3,
      "descartadas": 0,
      "podadas_por_ancho": 0,
      "operaciones": 30,
      "mejor_error": 2849.1,
      "mejor_formula": "a"
    },
…
```

**Visualización sugerida:** Barras por nivel (generadas, representantes, descartadas); frente de Pareto con la curva de cada punto; animación de `traza`.

**Notas:** `costo.coincide` compara el costo real con `costo_predicho`. Con `ancho` se poda y aparece `sin_poda` para ver si se perdió el óptimo. `presupuesto` ≤ 4 M (la tabla guarda una firma de n valores por representante).

**Costo típico con los parámetros por defecto:** 20.630 operaciones (nodo: 16.504. construccion: 2.063. acceso_hash: 2.063); ≈ 215 ms de cálculo.

<a id="t2_biblioteca"></a>

#### `t2_biblioteca` — Biblioteca de términos y reducciones

*Tema 2 · Técnicas · Programación dinámica y selección de modelo* · `POST /api/t2_biblioteca` · cuenta operaciones: **sí** · heurístico sin garantía: **no**

Construye la biblioteca de términos con el PD y la reduce de tres maneras: ninguna, quitando columnas paralelas, o quedándose con una base lineal de costo mínimo (matroide).

**Parámetros**

- Grupo **Conjunto de datos** (sección 1.10): `conjunto`, `n`, `ruido`, `semilla`.
- Grupo **Gramática** (sección 1.10): `constantes`, `unarios`, `binarios`.

| Parámetro | Tipo | Defecto | Rango / opciones | Ayuda |
|---|---|---|---|---|
| `max_tam` | int | `4` | 1 … 5 | Tamaño máximo de los términos |
| `cifras` | int | `null` (opcional) | 1 … 15 | Cifras significativas de la firma |
| `presupuesto` | int | `2000000` | 1 … 4000000 | Tope de operaciones del solver (1.9). |

**Forma de `datos`** (tomada de la respuesta real con los parámetros por defecto)

```text
{
  conjunto: {nombre: texto, nombre_x: texto, ley_oculta: texto, n: int}
  n_terminos: int
  rango: int
  terminos: [{indice: int, formula: texto, costo: int, en_paralelas: bool, en_base: bool}] × 64
  reducciones: [{modo: texto, cantidad: int, indices: [int] × 64}] × 3
  clases_paralelas: [[int] × 5] × 11
  niveles: [
    {
      tamano: int
      generadas: int
      representantes: int
      descartadas: int
      podadas_por_ancho: int
      operaciones: int
      mejor_error: num
      mejor_formula: texto
    }
  ] × 4
}
```

**Ejemplo real** (recortado: listas a 1-2 elementos, números a 5 cifras)

```json
{
  "conjunto": {"nombre": "Kepler (8 planetas)", "nombre_x": "a", "ley_oculta": "a * sqrt(a)", "n": 8},
  "n_terminos": 64,
  "rango": 8,
  "terminos": [{"indice": 0, "formula": "a", "costo": 1, "en_paralelas": true, "en_base": true}, "…"],
  "reducciones": [{"modo": "ninguna", "cantidad": 64, "indices": [0, 1, "…"]}, "…"],
  "clases_paralelas": [[0, 7, "…"], "…"],
  "niveles": [
    {
      "tamano": 1,
      "generadas": 3,
      "representantes": 3,
      "descartadas": 0,
      "podadas_por_ancho": 0,
      "operaciones": 30,
      "mejor_error": 2849.1,
      "mejor_formula": "a"
    },
    "…"
  ]
}
```

**Visualización sugerida:** Tabla de términos con marcas por reducción; grupos de columnas paralelas; embudo ninguna → paralelas → base.

**Notas:** `reducciones[].indices` apuntan a `terminos[].indice`. La reducción `base` tiene tantos términos como el rango.

**Costo típico con los parámetros por defecto:** 27.788 operaciones (op_vectorial: 26.688. nodo: 880. construccion: 110); ≈ 8.81 ms de cálculo.

<a id="t2_seleccion_modelo"></a>

#### `t2_seleccion_modelo` — Selección de modelo: BIC hacia adelante y eliminación hacia atrás

*Tema 2 · Técnicas · Programación dinámica y selección de modelo* · `POST /api/t2_seleccion_modelo` · cuenta operaciones: **sí** · heurístico sin garantía: **SÍ**

Añade términos uno a uno (goloso), elige cuántos con el criterio BIC (opcionalmente penalizando el tamaño de la biblioteca) y poda hacia atrás los términos que no compensan.

**Parámetros**

- Grupo **Conjunto de datos** (sección 1.10): `conjunto`, `n`, `ruido`, `semilla`.
- Grupo **Gramática** (sección 1.10): `constantes`, `unarios`, `binarios`.

| Parámetro | Tipo | Defecto | Rango / opciones | Ayuda |
|---|---|---|---|---|
| `max_tam` | int | `4` | 1 … 4 | Tamaño máximo de los términos |
| `reduccion` | enum | `"paralelas"` | `ninguna`, `paralelas`, `base` | Reducción de la biblioteca |
| `k_max` | int | `5` | 1 … 8 | Términos máximos a probar |
| `penalizar_biblioteca` | bool | `false` | `true` / `false` | Suma 2·γ·log C(m, k): penaliza haber buscado entre m términos. |
| `gamma` | float | `1.0` | 0 … 5 | γ del BIC extendido |
| `presupuesto` | int | `2000000` | 1 … 4000000 | Tope de operaciones del solver (1.9). |

**Forma de `datos`** (tomada de la respuesta real con los parámetros por defecto)

```text
{
  conjunto: {nombre: texto, nombre_x: texto, ley_oculta: texto, n: int}
  terminos_en_biblioteca: int
  terminos_tras_reducir: int
  piso_de_error: num
  pasos: [{k: int, termino: texto, error: num, bic: num, elegido: bool}] × 5
  k_elegido: int
  hacia_atras: {terminos: [texto] × 1, error: num, quito_terminos: bool}
  modelo: {
    error: num
    coeficientes: [num] × 1
    bic: num
    formula: texto
    tamano: int
    arbol: ArbolFormula
    curva: Serie × 200
    residuos: Residuos × 8
  }
  puntos: Serie × 8
  garantia: texto
  aviso: texto
}
```

**Ejemplo real** (recortado: listas a 1-2 elementos, números a 5 cifras)

```json
{
  "conjunto": {"nombre": "Kepler (8 planetas)", "nombre_x": "a", "ley_oculta": "a * sqrt(a)", "n": 8},
  "terminos_en_biblioteca": 64,
  "terminos_tras_reducir": 23,
  "piso_de_error": 3.0541e-09,
  "pasos": [{"k": 1, "termino": "a * sqrt(a)", "error": 7.6358e-05, "bic": -73.761, "elegido": true}, "…"],
  "k_elegido": 1,
  "hacia_atras": {"terminos": ["a * sqrt(a)"], "error": 7.6358e-05, "quito_terminos": false},
  "modelo": {
    "error": 7.6358e-05,
    "coeficientes": [0.99942],
    "bic": -73.761,
    "formula": "0.999419 * (a * sqrt(a))",
    "tamano": 6,
    "arbol": {"tipo": "op", "op": "*", "hijos": [{"tipo": "const", "op": "0.999419", "hijos": []}, "…"]},
    "curva": [{"x": 0.387, "y": 0.24061}, "…"],
    "residuos": [{"x": 0.387, "y": 0.00038969, "observado": 0.241, "predicho": 0.24061}, "…"]
  },
  "puntos": [{"x": 0.387, "y": 0.241}, "…"],
  "garantia": "sin_garantia",
  "aviso": "Heurística sin garantía: puede no encontrar la fórmula correcta ni …"
}
```

**Visualización sugerida:** Curva BIC frente a k con el elegido marcado; fórmula final sobre los puntos.

**Notas:** `pasos[].elegido` marca el k elegido por BIC; `hacia_atras` es el resultado tras la eliminación hacia atrás.

**Costo típico con los parámetros por defecto:** 7.820 operaciones (op_vectorial: 6.720. nodo: 880. construccion: 110); ≈ 4.36 ms de cálculo.

<a id="t2_ajuste_lineal"></a>

#### `t2_ajuste_lineal` — Ajuste lineal por mínimos cuadrados (QR)

*Tema 2 · Técnicas · Programación dinámica y selección de modelo* · `POST /api/t2_ajuste_lineal` · cuenta operaciones: **sí** · heurístico sin garantía: **no**

Ajusta y = Σ cᵢ·fᵢ(x) para términos fᵢ dados por el usuario (fórmulas con la gramática segura) y devuelve coeficientes, error, curva y residuos. Sin términos usa 1, x y x·sqrt(x).

**Parámetros**

- Grupo **Conjunto de datos** (sección 1.10): `conjunto`, `n`, `ruido`, `semilla`.

| Parámetro | Tipo | Defecto | Rango / opciones | Ayuda |
|---|---|---|---|---|
| `terminos` | lista<str> | `null` (opcional) | 1–8 elementos | Fórmulas en la variable del conjunto, por ejemplo: 1, a, a * sqrt(a). Vacío = términos por defecto. |
| `presupuesto` | int | `1000000` | 1 … 10000000 | Tope de operaciones del solver (1.9). |

**Forma de `datos`** (tomada de la respuesta real con los parámetros por defecto)

```text
{
  conjunto: {nombre: texto, nombre_x: texto, ley_oculta: texto, n: int}
  terminos: [{formula: texto, coeficiente: num}] × 3
  error: num
  varianza_y: num
  r2: num
  formula: texto
  tamano: int
  arbol: ArbolFormula
  curva: Serie × 200
  residuos: Residuos × 8
  puntos: Serie × 8
}
```

**Ejemplo real** (recortado: listas a 1-2 elementos, números a 5 cifras)

```json
{
  "conjunto": {"nombre": "Kepler (8 planetas)", "nombre_x": "a", "ley_oculta": "a * sqrt(a)", "n": 8},
  "terminos": [{"formula": "1", "coeficiente": 0.00054372}, "…"],
  "error": 6.7139e-05,
  "varianza_y": 3054.1,
  "r2": 1.0,
  "formula": "((0.000543725 * 1) + (0.00125253 * a)) + (0.999169 * (a * sqrt(a)))",
  "tamano": 14,
  "arbol": {"tipo": "op", "op": "+", "hijos": [{"tipo": "op", "op": "+", "hijos": ["{…}", "…"]}, "…"]},
  "curva": [{"x": 0.387, "y": 0.24158}, "…"],
  "residuos": [{"x": 0.387, "y": -0.00057852, "observado": 0.241, "predicho": 0.24158}, "…"],
  "puntos": [{"x": 0.387, "y": 0.241}, "…"]
}
```

**Visualización sugerida:** Curva ajustada + puntos + residuos; tabla de coeficientes por término.

**Notas:** Si no se envía `terminos` se usan `1`, `x` y `x * sqrt(x)` (con la variable del conjunto). Términos linealmente dependientes → 422.

**Costo típico con los parámetros por defecto:** 96 operaciones (op_vectorial: 96); ≈ 1.69 ms de cálculo.

<a id="t2_mochila"></a>

#### `t2_mochila` — Mochila 0/1: DP, branch and bound, goloso y FPTAS

*Tema 2 · Técnicas · Mochila y selección con presupuesto* · `POST /api/t2_mochila` · cuenta operaciones: **sí** · heurístico sin garantía: **no**

Resuelve la misma instancia con programación dinámica (pseudopolinomial), branch and bound, el goloso por razón valor/peso y el FPTAS, y compara valor, operaciones, nodos y la razón obtenida con la garantizada.

**Parámetros**

| Parámetro | Tipo | Defecto | Rango / opciones | Ayuda |
|---|---|---|---|---|
| `pesos` | lista<int> | `[25, 13, 37, 8, 34, 40, 30, 30]` | 1–30 elementos; cada uno 1 … 1000 | Pesos |
| `valores` | lista<float> | `[61.0, 60.0, 23.0, 71.0, 91.0, 61.0, 17.0, 34.0]` | 1–30 elementos; cada uno 0 … 100000 | Valores |
| `capacidad` | int | `72` | 0 … 100000 | Capacidad W |
| `metodos` | lista<str> | `["dp", "bb", "fptas", "golosa"]` | 1–4 elementos; opciones: `dp`, `bb`, `fptas`, `golosa` | Métodos |
| `eps` | float | `0.2` | 0.01 … 0.99 | Razón garantizada 1/(1−ε); más pequeño = más preciso y más lento. |
| `ordenar` | bool | `true` | `true` / `false` | BB: ordenar por valor/peso |
| `podar` | bool | `true` | `true` / `false` | BB: podar con la cota |
| `presupuesto` | int | `5000000` | 1 … 10000000 | Tope de operaciones del solver (1.9). |

**Forma de `datos`** (tomada de la respuesta real con los parámetros por defecto)

```text
{
  n: int
  capacidad: int
  optimo_dp: num
  optimo_fuerza_bruta: num
  dp_coincide_con_fuerza_bruta: bool
  filas: [
    {
      metodo: texto
      valor: num
      objetos: [int] × 3
      peso: int
      operaciones: int
      nodos: int
      garantia: texto
      razon_garantizada: num
      razon_obtenida: num
      cumple_la_garantia: bool
      es_optimo: bool
    }
  ] × 4
  bb_variantes: [{ordenar: bool, podar: bool, nodos: int, valor: num, operaciones: int}] × 4
  celdas_del_dp: int
  bits_de_la_capacidad: int
}
```

**Ejemplo real** (recortado: listas a 1-2 elementos, números a 5 cifras)

```json
{
  "n": 8,
  "capacidad": 72,
  "optimo_dp": 223.0,
  "optimo_fuerza_bruta": 223.0,
  "dp_coincide_con_fuerza_bruta": true,
  "filas": [
    {
      "metodo": "dp",
      "valor": 223.0,
      "objetos": [0, 3, "…"],
      "peso": 67,
      "operaciones": 584,
      "nodos": null,
      "garantia": "exacto",
      "razon_garantizada": 1.0,
      "razon_obtenida": 1.0,
      "cumple_la_garantia": true,
      "es_optimo": true
    },
    "…"
  ],
…
```

**Visualización sugerida:** Barras de valor y de operaciones por método; razón obtenida frente a garantizada; nodos del BB por variante.

**Notas:** El BB con poda pero SIN ordenar por valor/peso puede devolver un valor subóptimo: en ese caso la fila sale con `garantia: sin_garantia`. `bb_variantes` muestra los nodos de las cuatro combinaciones ordenar/podar.

**Costo típico con los parámetros por defecto:** 3.106 operaciones (celda: 2.608. nodo: 395. cota: 95); ≈ 1.22 ms de cálculo.

<a id="t2_mochila_terminos"></a>

#### `t2_mochila_terminos` — Elegir términos con presupuesto: ortogonalidad y mochila

*Tema 2 · Técnicas · Mochila y selección con presupuesto* · `POST /api/t2_mochila_terminos` · cuenta operaciones: **sí** · heurístico sin garantía: **no**

Con columnas ortogonales (armónicos) elegir términos con un presupuesto de complejidad ES una mochila: el error predicho por las ganancias coincide con el real. Con columnas correlacionadas (contraejemplo) deja de serlo y el método pierde su garantía.

**Parámetros**

| Parámetro | Tipo | Defecto | Rango / opciones | Ayuda |
|---|---|---|---|---|
| `fuente` | enum | `"armonica"` | `armonica`, `contraejemplo` | armonica: serie de senos y cosenos ortogonales. contraejemplo: tres columnas, dos casi iguales. |
| `n` | int | `64` | 8 … 256 | Puntos (armonica) |
| `K` | int | `6` | 1 … 16 | Armónicos K (armonica) |
| `constante` | float | `0.0` | -100 … 100 | Constante verdadera |
| `senos` | lista<float> | `[1.5, 0.0, 0.8]` | 0–16 elementos; cada uno -100 … 100 | Amplitudes de sin(kx), k=1,2,… |
| `cosenos` | lista<float> | `[0.0, 1.0]` | 0–16 elementos; cada uno -100 … 100 | Amplitudes de cos(kx), k=1,2,… |
| `ruido` | float | `0.05` | 0 … 5 | Ruido (desviación absoluta) |
| `semilla` | int | `3` | 0 … 2147483647 | Semilla reproducible (1.9). |
| `W` | int | `8` | 1 … 200 | Suma máxima de tamaños de los términos elegidos. |
| `metodo` | enum | `"dp"` | `dp`, `bb`, `fptas`, `golosa` | Método de mochila |
| `eps` | float | `0.2` | 0.01 … 0.99 | ε del FPTAS |
| `exigir_ortogonal` | bool | `false` | `true` / `false` | Si es true, columnas no ortogonales dan error 422. |
| `comparar_exacto` | bool | `true` | `true` / `false` | Comparar con el exacto (fuerza bruta) |

**Forma de `datos`** (tomada de la respuesta real con los parámetros por defecto)

```text
{
  fuente: texto
  ortogonal: bool
  defecto_de_ortogonalidad: num
  columnas: [{indice: int, termino: texto, peso: int, ganancia: num, elegida: bool}] × 13
  resultado: {
    indices: [int] × 3
    valor: num
    peso: int
    error_vacio: num
    error_predicho: num
    error: num
    metodo: texto
    operaciones: int
    garantia: texto
    razon: num
    predicho_coincide: bool
    descripcion_garantia: texto
  }
  exacto: {indices: [int] × 3, error: num}
  razon_error: num
  perdida_relativa: num
  es_el_exacto: bool
  formula: texto
  coeficientes: [num] × 3
  error_ajuste: num
  curva: Serie × 300
  puntos: Serie × 64
  conjunto: {nombre: texto, nombre_x: texto, ley_oculta: null, n: int}
}
```

**Ejemplo real** (recortado: listas a 1-2 elementos, números a 5 cifras)

```json
{
  "fuente": "armonica",
  "ortogonal": true,
  "defecto_de_ortogonalidad": 6.7436e-16,
  "columnas": [{"indice": 0, "termino": "1", "peso": 1, "ganancia": 0.00020818, "elegida": true}, "…"],
  "resultado": {
    "indices": [0, 1, "…"],
    "valor": 1.6402,
    "peso": 7,
    "error_vacio": 1.963,
    "error_predicho": 0.32283,
    "error": 0.32283,
    "metodo": "dp",
    "operaciones": 117,
    "garantia": "exacto",
    "razon": 1.0,
    "predicho_coincide": true,
    "descripcion_garantia": "devuelve el óptimo en toda entrada (puede tardar tiempo exponencial)"
  },
  "exacto": {"indices": [0, 1, "…"], "error": 0.32283},
  "razon_error": 1.0,
  "perdida_relativa": 0.0,
…
```

**Visualización sugerida:** Barras de `ganancia` por columna con las elegidas resaltadas; error predicho frente a error real; curva ajustada.

**Notas:** `garantia` es `exacto`, `aproximacion` o `sin_garantia` (columnas no ortogonales). `perdida_relativa` mide cuánto del error inicial se pierde frente al exacto. `exacto` es `null` si la fuerza bruta superaría ~3 s.

**Costo típico con los parámetros por defecto:** 885 operaciones (op_vectorial: 768. celda: 117); ≈ 33.7 ms de cálculo.

<a id="t2_flujo"></a>

#### `t2_flujo` — Flujo máximo, corte mínimo y subexpresiones compartidas

*Tema 2 · Técnicas · Flujo máximo y corte mínimo* · `POST /api/t2_flujo` · cuenta operaciones: **sí** · heurístico sin garantía: **no**

Edmonds-Karp paso a paso. En modo 'subexpresiones' elige qué fórmulas calcular cuando cada subexpresión distinta se paga una sola vez: la ganancia óptima es la suma de beneficios menos el corte mínimo. En modo 'red' resuelve la red dada.

**Parámetros**

| Parámetro | Tipo | Defecto | Rango / opciones | Ayuda |
|---|---|---|---|---|
| `modo` | enum | `"subexpresiones"` | `subexpresiones`, `red` | Modo |
| `formulas` | lista<str> | `["x * sqrt(x)", "sqrt(x) + 1", "x * sqrt(x) + sqrt(x)", "…` | 1–20 elementos | Solo en modo 'subexpresiones'. |
| `beneficios` | lista<int> | `[3, 1, 4, 1]` | 1–20 elementos; cada uno 0 … 100000 | Solo en modo 'subexpresiones'; mismo orden que 'formulas'. |
| `costo_operador` | int | `2` | 0 … 10000 | Se paga una vez por subexpresión distinta (nodo operador); las hojas son gratis. |
| `variable` | enum | `"x"` | `x`, `t`, `a`, `n` | Nombre de la variable independiente de la gramática. |
| `n_nodos` | int | `6` | 2 … 60 | Solo en modo 'red'; numerados desde 0. |
| `origenes` | lista<int> | `[0, 0, 1, 2, 2, 3, 3, 4, 4]` | 1–300 elementos; cada uno 0 … 59 | Origen de cada arista (red) |
| `destinos` | lista<int> | `[1, 2, 3, 1, 4, 2, 5, 3, 5]` | 1–300 elementos; cada uno 0 … 59 | Destino de cada arista (red) |
| `capacidades` | lista<int> | `[16, 13, 12, 4, 14, 9, 20, 7, 4]` | 1–300 elementos; cada uno 0 … 1000000 | Capacidad de cada arista (red) |
| `origen` | int | `0` | 0 … 59 | Nodo fuente (red) |
| `sumidero` | int | `5` | 0 … 59 | Nodo sumidero (red) |
| `presupuesto` | int | `1000000` | 1 … 10000000 | Tope de operaciones del solver (1.9). |
| `max_eventos` | int | `200` | 1 … 5000 | Eventos de traza devueltos (1.8). |

**Forma de `datos`** (tomada de la respuesta real con los parámetros por defecto)

```text
{
  modo: texto
  garantia: texto
  flujo_maximo: int
  caminos: int
  corte: {lado_fuente: [int] × 6, lado_sumidero: [int] × 6, aristas: [int] × 5, capacidad: int}
  flujo_valido: bool
  fuerza_bruta: {metodo: texto, valor: int, coincide: bool}
  seleccion: {
    formulas: [
      {indice: int, nodo: int, formula: texto, beneficio: int, elegida: bool, subexpresiones: [int] × 2}
    ] × 4
    subexpresiones: [
      {
        indice: int
        nodo: int
        formula: texto
        costo: int
        usos: [int] × 3
        usos_elegidos: [int] × 2
        compartida: bool
        elegida: bool
      }
    ] × 6
    beneficio_total: int
    costo_total: int
    ganancia: int
    costo_sin_compartir: int
    ahorro_por_compartir: int
  }
  nodos: [{id: int, tipo: texto, etiqueta: texto}] × 12
  aristas: [{indice: int, de: int, a: int, capacidad: int, flujo: int, en_el_corte: bool}] × 19
  traza: Traza
}
```

**Traza en `datos.traza`** — eventos observados: `camino` {numero, nodos, arcos, cuello, flujo_total}; `sin_camino` {alcanzables, flujo_total}; `corte` {aristas, capacidad}. `truncada=false`, `total=8`.

**Ejemplo real** (recortado: listas a 1-2 elementos, números a 5 cifras)

```json
{
  "modo": "subexpresiones",
  "garantia": "exacto",
  "flujo_maximo": 8,
  "caminos": 6,
  "corte": {"lado_fuente": [0, 2, "…"], "lado_sumidero": [1, 3, "…"], "aristas": [2, 6, "…"], "capacidad": 8},
  "flujo_valido": true,
  "fuerza_bruta": {"metodo": "subconjuntos_de_formulas", "valor": 1, "coincide": true},
  "seleccion": {
    "formulas": [
      {
        "indice": 0,
        "nodo": 2,
        "formula": "x * sqrt(x)",
        "beneficio": 3,
        "elegida": true,
        "subexpresiones": [0, 1]
      },
      "…"
    ],
    "subexpresiones": [
      {
…
```

**Visualización sugerida:** Grafo dirigido con `nodos` y `aristas` (flujo/capacidad; `capacidad: null` = infinita); animar cada evento `camino` de la traza y colorear al final los dos lados del corte; en modo subexpresiones, resaltar las compartidas.

**Notas:** `modo: subexpresiones` usa `formulas`, `beneficios`, `costo_operador` y `variable`; `modo: red` usa `n_nodos`, `origenes`, `destinos`, `capacidades`, `origen` y `sumidero` (los parámetros del otro modo se ignoran). Dos subexpresiones son la misma solo si son sintácticamente iguales (`x + 1` y `1 + x` son distintas). Si varias selecciones empatan se devuelve la más pequeña. `seleccion` es `null` en modo red.

**Costo típico con los parámetros por defecto:** 145 operaciones (arco: 125. aumento: 20); ≈ 0.67 ms de cálculo.

### Tema 3 · Intratabilidad

<a id="t3_afirmaciones"></a>

#### `t3_afirmaciones` — Afirmaciones y su estado de verificación

*Tema 3 · Intratabilidad · Afirmaciones, garantías y baterías* · `POST /api/t3_afirmaciones` · cuenta operaciones: **no** · heurístico sin garantía: **no**

Lista cada afirmación que el proyecto usa (NP-dureza de la regresión simbólica, etc.) con su fuente, su Estado (publicada, preprint o manuscrito) y cuándo se consultó: solo las publicadas se presentan como hecho.

**Parámetros**

| Parámetro | Tipo | Defecto | Rango / opciones | Ayuda |
|---|---|---|---|---|
| `estado` | enum | `"todas"` | `todas`, `publicada`, `manuscrito`, `preprint` | Filtrar por estado |

**Forma de `datos`** (tomada de la respuesta real con los parámetros por defecto)

```text
{
  afirmaciones: [
    {
      id: texto
      enunciado: texto
      fuente: texto
      estado: texto
      es_hecho: bool
      url: texto
      consultada: texto
      notas: texto
      etiqueta: texto
    }
  ] × 4
  resumen_por_estado: {publicada: int, manuscrito: int, preprint: int}
}
```

**Ejemplo real** (recortado: listas a 1-2 elementos, números a 5 cifras)

```json
{
  "afirmaciones": [
    {
      "id": "rs_np_dura",
      "enunciado": "La regresión simbólica es NP-difícil: la versión de decisión de la …",
      "fuente": "M. Virgolin y S. P. Pissis, «Symbolic Regression is NP-hard», Trans…",
      "estado": "publicada",
      "es_hecho": true,
      "url": "https://arxiv.org/abs/2207.01018",
      "consultada": "2026-11-30",
      "notas": "Contrastado con el texto del artículo el 2026-11-30. Teorema 1: pri…",
      "etiqueta": "M. Virgolin y S. P. Pissis, «Symbolic Regression is NP-hard», Trans…"
    },
    "…"
  ],
  "resumen_por_estado": {"publicada": 2, "manuscrito": 1, "preprint": 1}
}
```

**Visualización sugerida:** Tarjetas con insignia por `estado` (publicada, preprint, manuscrito); solo `es_hecho` se presenta como hecho.

**Notas:** `estado` ∈ publicada, preprint, manuscrito. `etiqueta` es el texto listo para mostrar.

**Costo típico con los parámetros por defecto:** no cuenta operaciones; ≈ 0.04 ms de cálculo.

<a id="t3_mapa"></a>

#### `t3_mapa` — Mapa de garantías de los métodos

*Tema 3 · Intratabilidad · Afirmaciones, garantías y baterías* · `POST /api/t3_mapa` · cuenta operaciones: **no** · heurístico sin garantía: **no**

Para cada método del catálogo: qué garantía da (exacto, aproximación, certificado o ninguna), qué pasa si se agota el presupuesto, su razón de aproximación, alcance, costo y fuente; y para cada problema, lo logrado frente a lo posible si P ≠ NP.

**Parámetros**

| Parámetro | Tipo | Defecto | Rango / opciones | Ayuda |
|---|---|---|---|---|
| `garantia` | enum | `"todas"` | `todas`, `exacto`, `aproximacion`, `certificado`, `sin_garantia` | Filtrar por garantía |

**Forma de `datos`** (tomada de la respuesta real con los parámetros por defecto)

```text
{
  metodos: [
    {
      id: texto
      metodo: texto
      problema: texto
      garantia: texto
      si_se_agota: texto
      razon: texto
      alcance: texto
      costo: texto
      fuente: texto
      en_catalogo: bool
      certificable: bool
      afirmaciones: []
    }
  ] × 14
  problemas: [
    {problema: texto, lograda: texto, posible: texto, justa: bool, fuente: texto, afirmaciones: []}
  ] × 4
  garantias: {exacto: texto, aproximacion: texto, certificado: texto, sin_garantia: texto}
  clases_presentes: [texto] × 4
  heuristicos: [texto] × 6
}
```

**Ejemplo real** (recortado: listas a 1-2 elementos, números a 5 cifras)

```json
{
  "metodos": [
    {
      "id": "media",
      "metodo": "Media de las etiquetas (línea base)",
      "problema": "Regresión simbólica restringida a constantes",
      "garantia": "exacto",
      "si_se_agota": "sin_garantia",
      "razon": "1",
      "alcance": "la mejor función constante: la media minimiza el ECM",
      "costo": "O(N)",
      "fuente": "Tema 1 (línea base)",
      "en_catalogo": true,
      "certificable": false,
      "afirmaciones": []
    },
    "…"
  ],
  "problemas": [
    {
      "problema": "Mochila 0-1",
      "lograda": "FPTAS",
…
```

**Visualización sugerida:** Tabla de métodos con color por garantía; tabla de problemas (lograda, posible, justa).

**Notas:** `metodos[].si_se_agota` es la garantía que queda si el presupuesto se agota. `heuristicos` lista los métodos del catálogo sin garantía.

**Costo típico con los parámetros por defecto:** no cuenta operaciones; ≈ 0.09 ms de cálculo.

<a id="t3_baterias"></a>

#### `t3_baterias` — Baterías: pruebas que delatan variantes defectuosas

*Tema 3 · Intratabilidad · Afirmaciones, garantías y baterías* · `POST /api/t3_baterias` · cuenta operaciones: **no** · heurístico sin garantía: **no**

Cada batería ejecuta una variante CORRECTA y otra con un error plantado contra un oráculo: la correcta debe quedar en verde y la rota en rojo. Es la prueba de que las pruebas detectan el error.

**Parámetros**

| Parámetro | Tipo | Defecto | Rango / opciones | Ayuda |
|---|---|---|---|---|
| `ids` | lista<str> | `["binaria_sin_centinela", "binaria_descarta_el_medio", "v…` | 1–22 elementos; opciones: `binaria_sin_centinela`, `binaria_descarta_el_medio`, `verificador_sin_tamano`, `mitm_sin_vacio`, `reduccion_sin_segunda_observacion`, `reduccion_ancla_desplazada`, `rs_cada_variable_una_vez`, `cota_error_parcial`, `cota_olvida_los_elegidos`, `cota_golosa`, `fptas_sin_filtro`, `fptas_paso_fijo`, `mochila_bb_sin_ordenar`, `golosa_sin_objeto_solo`, `golosa_por_valor`, `cota_primeras_columnas`, `certificar_sin_comprobar`, `recocido_devuelve_el_ultimo`, `recocido_sin_limite_de_tamano`, `genetica_cruce_sin_limite`, `recocido_aceptacion_invertida`, `genetica_torneo_al_reves` | Baterías a ejecutar |

**Forma de `datos`** (tomada de la respuesta real con los parámetros por defecto)

```text
{
  filas: [
    {
      id: texto
      variante: texto
      error_plantado: texto
      se_delata_con: texto
      entradas: int
      fallos_correcta: int
      fallos_rota: int
      correcta_en_verde: bool
      rota_en_rojo: bool
      ok: bool
      primer_contraejemplo: [int] × 2
    }
  ] × 22
  total: int
  ok: int
  todas_ok: bool
}
```

**Ejemplo real** (recortado: listas a 1-2 elementos, números a 5 cifras)

```json
{
  "filas": [
    {
      "id": "binaria_sin_centinela",
      "variante": "variantes_defectuosas.busqueda_binaria_sin_centinela",
      "error_plantado": "olvida que puede no haber respuesta y devuelve s_max",
      "se_delata_con": "instancias sin respuesta ('no')",
      "entradas": 90,
      "fallos_correcta": 0,
      "fallos_rota": 12,
      "correcta_en_verde": true,
      "rota_en_rojo": true,
      "ok": true,
      "primer_contraejemplo": [1, 2]
    },
    "…"
  ],
  "total": 22,
  "ok": 22,
  "todas_ok": true
}
```

**Visualización sugerida:** Semáforo por batería: verde si la variante correcta pasa, rojo si la rota se detecta; contraejemplo desplegable.

**Notas:** `primer_contraejemplo` se recorta si ocupa más de 2000 caracteres (`{truncado}`). Con los valores por defecto ejecuta las 22 baterías (~3 s).

**Costo típico con los parámetros por defecto:** no cuenta operaciones; ≈ 5.07e+03 ms de cálculo.

<a id="t3_aproximacion"></a>

#### `t3_aproximacion` — Mochila: razón obtenida frente a razón garantizada

*Tema 3 · Intratabilidad · Aproximación* · `POST /api/t3_aproximacion` · cuenta operaciones: **sí** · heurístico sin garantía: **no**

Sobre varias instancias aleatorias de la mochila 0-1 compara el óptimo (DP) con el goloso (garantía 2) y el FPTAS (garantía 1/(1−ε)) y comprueba que la razón obtenida nunca supera la garantizada. Incluye la instancia clásica donde el goloso pierde.

**Parámetros**

| Parámetro | Tipo | Defecto | Rango / opciones | Ayuda |
|---|---|---|---|---|
| `n_instancias` | int | `12` | 1 … 30 | Instancias aleatorias |
| `n` | int | `10` | 3 … 16 | Objetos por instancia |
| `capacidad_relativa` | float | `0.4` | 0.05 … 0.95 | Capacidad / suma de pesos |
| `epsilons` | lista<float> | `[0.5, 0.25, 0.1]` | 1–4 elementos; cada uno 0.05 … 0.9 | ε del FPTAS |
| `semilla` | int | `0` | 0 … 2147483647 | Semilla reproducible (1.9). |
| `presupuesto` | int | `5000000` | 1 … 10000000 | Tope de operaciones del solver (1.9). |

**Forma de `datos`** (tomada de la respuesta real con los parámetros por defecto)

```text
{
  filas: [
    {
      instancia: texto
      n: int
      capacidad: int
      optimo: num
      golosa: {valor: num, razon_obtenida: num, razon_garantizada: num}
      fptas: [{eps: num, valor: num, razon_obtenida: num, razon_garantizada: num}] × 3
    }
  ] × 13
  resumen: {
    golosa: {
      garantia: texto
      razon_garantizada: num
      peor_razon_obtenida: num
      veces_optima: int
      cumple: bool
    }
    fptas: [
      {
        eps: num
        garantia: texto
        razon_garantizada: num
        peor_razon_obtenida: num
        veces_optima: int
        cumple: bool
      }
    ] × 3
  }
  todas_cumplen: bool
  mapa: [
    {
      id: texto
      metodo: texto
      problema: texto
      garantia: texto
      si_se_agota: null
      razon: texto
      alcance: texto
      costo: texto
      fuente: texto
      en_catalogo: bool
      certificable: bool
      afirmaciones: []
    }
  ] × 4
}
```

**Ejemplo real** (recortado: listas a 1-2 elementos, números a 5 cifras)

```json
{
  "filas": [
    {
      "instancia": "clasica",
      "n": 3,
      "capacidad": 50,
      "optimo": 220.0,
      "golosa": {"valor": 160.0, "razon_obtenida": 1.375, "razon_garantizada": 2.0},
      "fptas": [{"eps": 0.5, "valor": 220.0, "razon_obtenida": 1.0, "razon_garantizada": 2.0}, "…"]
    },
    "…"
  ],
  "resumen": {
    "golosa": {
      "garantia": "aproximacion",
      "razon_garantizada": 2.0,
      "peor_razon_obtenida": 1.375,
      "veces_optima": 9,
      "cumple": true
    },
    "fptas": [
      {
…
```

**Visualización sugerida:** Dispersión de la razón obtenida por instancia con líneas de las garantías 2 y 1/(1−ε).

**Notas:** La primera fila (`clasica`) es la instancia donde el goloso queda en 160 frente al óptimo 220. `todas_cumplen` resume si ninguna razón obtenida superó la garantizada.

**Costo típico con los parámetros por defecto:** 115.422 operaciones (celda: 115.299. objeto: 123); ≈ 17.6 ms de cálculo.

<a id="t3_certificado"></a>

#### `t3_certificado` — Certificado a posteriori: cuán lejos del óptimo puede estar

*Tema 3 · Intratabilidad · Aproximación* · `POST /api/t3_certificado` · cuenta operaciones: **sí** · heurístico sin garantía: **no**

Sin razón demostrada para toda entrada, un solver puede certificar su resultado en ESTA entrada con una cota inferior del error (el ajuste con la biblioteca completa o la cota del branch and bound): error, cota, brecha y razón certificada.

**Parámetros**

- Grupo **Conjunto de datos** (sección 1.10): `conjunto`, `n`, `ruido`, `semilla`. Defectos distintos de los del grupo: `conjunto`=`"kepler_sintetico"`, `ruido`=`0.1`.
- Grupo **Gramática** (sección 1.10): `constantes`, `unarios`, `binarios`.

| Parámetro | Tipo | Defecto | Rango / opciones | Ayuda |
|---|---|---|---|---|
| `solver` | enum | `"greedy"` | `greedy`, `bb`, `combinado` | Solver a certificar |
| `k` | int | `2` | 1 … 5 | Términos k (o k_max) |
| `max_tam` | int | `4` | 1 … 4 | Tamaño máximo de los términos |
| `presupuesto` | int | `2000000` | 1 … 4000000 | Tope de operaciones del solver (1.9). |

**Forma de `datos`** (tomada de la respuesta real con los parámetros por defecto)

```text
{
  conjunto: {nombre: texto, nombre_x: texto, ley_oculta: texto, n: int}
  solver: texto
  resultado: {
    formula: texto
    tamano: int
    error: num
    operaciones: int
    agotado: bool
    detalle: {
      k: int
      max_tam: int
      reduccion: texto
      terminos_de_la_biblioteca: int
      terminos_tras_reducir: int
      terminos: [texto] × 2
      coeficientes: [num] × 2
      error_por_paso: [num] × 2
      garantia: texto
      cota_inferior: num
      brecha: num
      brecha_relativa: num
      razon_certificada: num
      fuente_de_la_cota: texto
    }
    arbol: ArbolFormula
    curva: Serie × 200
    residuos: Residuos × 30
  }
  certificado: {
    error: num
    cota_inferior: num
    brecha: num
    brecha_relativa: num
    razon: num
    informativo: bool
    fuente: texto
    en_el_piso: bool
  }
  garantia_del_solver: texto
  garantia_con_certificado: texto
  descripcion: texto
}
```

**Ejemplo real** (recortado: listas a 1-2 elementos, números a 5 cifras)

```json
{
  "conjunto": {
    "nombre": "Kepler sintético ( n=30, ruido=0.1, semilla = 0)",
    "nombre_x": "a",
    "ley_oculta": "a * sqrt(a)",
    "n": 30
  },
  "solver": "greedy",
  "resultado": {
    "formula": "(1.3185 * (a * sqrt(a))) + (-0.0659853 * (a * a))",
    "tamano": 12,
    "error": 50.523,
    "operaciones": 6400,
    "agotado": false,
    "detalle": {
      "k": 2,
      "max_tam": 4,
      "reduccion": "paralelas",
      "terminos_de_la_biblioteca": 64,
      "terminos_tras_reducir": 23,
      "terminos": ["a * sqrt(a)", "a * a"],
      "coeficientes": [1.3185, -0.065985],
…
```

**Visualización sugerida:** Barra del error con la cota inferior y la brecha sombreada; etiqueta de garantía antes y después del certificado.

**Notas:** `garantia_del_solver` es la del método y `garantia_con_certificado` la que queda tras aplicar el certificado (`certificado` si es informativo). `razon` puede ser muy grande si la cota es floja.

**Costo típico con los parámetros por defecto:** 29.240 operaciones (op_vectorial: 22.200. nodo: 6.600. construccion: 220); ≈ 12.3 ms de cálculo.

<a id="t3_aleatorios"></a>

#### `t3_aleatorios` — Recocido, genético y muestreo aleatorio con varias semillas

*Tema 3 · Intratabilidad · Algoritmos aleatorios* · `POST /api/t3_aleatorios` · cuenta operaciones: **sí** · heurístico sin garantía: **SÍ**

Repite una heurística con varias semillas, mide la tasa de éxito frente al óptimo exacto (con intervalo de Wilson) y devuelve la curva de convergencia de cada corrida. Son heurísticas SIN garantía: la tasa se estima, no se demuestra, y puede ser 0.

**Parámetros**

- Grupo **Conjunto de datos** (sección 1.10): `conjunto`, `n`, `ruido`, `semilla`. Defectos distintos de los del grupo: `conjunto`=`"kepler_sintetico"`, `semilla`=`1`.
- Grupo **Hiperparámetros de heurísticas aleatorias** (sección 1.10): `solver`, `max_tam`, `pasos`, `T0`, `Tf`, `p_puntual`, `poblacion`, `generaciones`, `torneo`, `p_cruce`, `p_mutacion`, `elitismo`, `parsimonia`, `reinicios`.
- Grupo **Gramática** (sección 1.10): `constantes`, `unarios`, `binarios`.
- Grupo **Métrica** (sección 1.10): `metrica`.

| Parámetro | Tipo | Defecto | Rango / opciones | Ayuda |
|---|---|---|---|---|
| `n_semillas` | int | `10` | 1 … 30 | Número de semillas |
| `semilla_busqueda` | int | `0` | 0 … 2147483647 | Primera semilla de las corridas; las demás son consecutivas. La semilla del conjunto de datos es 'semilla'. |
| `presupuesto` | int | `20000` | 1 … 2000000 | Tope de operaciones del solver (1.9). |

**Forma de `datos`** (tomada de la respuesta real con los parámetros por defecto)

```text
{
  conjunto: {nombre: texto, nombre_x: texto, ley_oculta: texto, n: int}
  solver: texto
  metrica: texto
  garantia: texto
  aviso: texto
  optimo: {formula: texto, error: num, piso_de_ruido: num}
  corridas: [
    {
      semilla: int
      error: num
      tamano: int
      operaciones: int
      exito: bool
      ops_hasta_exito: int
      agotado: bool
    }
  ] × 10
  resumen: {
    n: int
    exitos: int
    tasa: num
    intervalo_wilson: [num] × 2
    error_mediano: num
    mejor_error: num
    peor_error: num
    ops_medianas: num
    ops_hasta_exito_medianas: num
  }
  convergencia: [[[int, num]] × 6] × 10
  semillas: [int] × 10
  mejor: {formula: texto, error: num}
  puntos: Serie × 30
}
```

**Ejemplo real** (recortado: listas a 1-2 elementos, números a 5 cifras)

```json
{
  "conjunto": {
    "nombre": "Kepler sintético ( n=30, ruido=0.02, semilla = 1)",
    "nombre_x": "a",
    "ley_oculta": "a * sqrt(a)",
    "n": 30
  },
  "solver": "recocido",
  "metrica": "ecm",
  "garantia": "sin_garantia",
  "aviso": "Heurística aleatoria: ninguna afirmación sobre su distancia al ópti…",
  "optimo": {"formula": "a * sqrt(a)", "error": 0.65286, "piso_de_ruido": 2.2009e-09},
  "corridas": [
    {
      "semilla": 0,
      "error": 577.7,
      "tamano": 6,
      "operaciones": 20001,
      "exito": false,
      "ops_hasta_exito": null,
      "agotado": true
    },
…
```

**Visualización sugerida:** Curvas de convergencia (una por semilla, eje y logarítmico); tasa de éxito con su intervalo de Wilson; AVISO de heurística siempre visible.

**Notas:** HEURÍSTICA SIN GARANTÍA. `convergencia` es una lista (una por semilla) de pares `[operaciones, error]`. `semilla` es la del conjunto de datos y `semilla_busqueda` la de las corridas. Se rechaza con 422 si `n_semillas × presupuesto` pasa de 12 M o si calcular el óptimo de referencia pasa de 6 M operaciones.

**Costo típico con los parámetros por defecto:** 1.228.422 operaciones (nodo: 1.219.229. construccion: 5.922. paso: 3.271); ≈ 1.15e+03 ms de cálculo.

<a id="t3_curva_exito"></a>

#### `t3_curva_exito` — Tasa de éxito frente al presupuesto y reinicios

*Tema 3 · Intratabilidad · Algoritmos aleatorios* · `POST /api/t3_curva_exito` · cuenta operaciones: **sí** · heurístico sin garantía: **SÍ**

Estima cuánto sube la tasa de éxito al aumentar el presupuesto por corrida y cuántos reinicios independientes hacen falta para alcanzar una confianza dada: 1 − (1 − p)^k. Heurística sin garantía: p se estima con corridas, no se demuestra.

**Parámetros**

- Grupo **Conjunto de datos** (sección 1.10): `conjunto`, `n`, `ruido`, `semilla`. Defectos distintos de los del grupo: `conjunto`=`"kepler_sintetico"`, `semilla`=`1`.
- Grupo **Hiperparámetros de heurísticas aleatorias** (sección 1.10): `solver`, `max_tam`, `pasos`, `T0`, `Tf`, `p_puntual`, `poblacion`, `generaciones`, `torneo`, `p_cruce`, `p_mutacion`, `elitismo`, `parsimonia`, `reinicios`.
- Grupo **Gramática** (sección 1.10): `constantes`, `unarios`, `binarios`.
- Grupo **Métrica** (sección 1.10): `metrica`.

| Parámetro | Tipo | Defecto | Rango / opciones | Ayuda |
|---|---|---|---|---|
| `presupuestos` | lista<int> | `[5000, 10000, 20000, 50000]` | 2–6 elementos; cada uno 1000 … 2000000 | Presupuestos por corrida |
| `n_semillas` | int | `8` | 2 … 30 | Semillas por presupuesto |
| `semilla_busqueda` | int | `0` | 0 … 2147483647 | Primera semilla de las corridas; las demás son consecutivas. La semilla del conjunto de datos es 'semilla'. |
| `delta` | float | `0.05` | 0.0001 … 0.5 | Fallo tolerado δ |
| `ks` | lista<int> | `[1, 2, 4, 8]` | 1–6 elementos; cada uno 1 … 64 | Reinicios k a evaluar |

**Forma de `datos`** (tomada de la respuesta real con los parámetros por defecto)

```text
{
  conjunto: {nombre: texto, nombre_x: texto, ley_oculta: texto, n: int}
  solver: texto
  garantia: texto
  aviso: texto
  optimo: {formula: texto, error: num}
  curva: [
    {
      presupuesto: int
      n: int
      exitos: int
      tasa: num
      intervalo_wilson: [num] × 2
      error_mediano: num
      mejor_error: num
      peor_error: num
      ops_medianas: num
      ops_hasta_exito_medianas: int
    }
  ] × 4
  reinicios: {
    p_estimada: num
    p_cota_inferior_wilson: num
    delta: num
    corridas_esperadas: num
    reinicios_necesarios: int
    reinicios_con_confianza: int
    prob_exito_con_k: [{k: int, probabilidad: num}] × 4
    exito_predicho_repartiendo_el_presupuesto: [{k: int, probabilidad: num}] × 4
    presupuesto_total: int
  }
}
```

**Ejemplo real** (recortado: listas a 1-2 elementos, números a 5 cifras)

```json
{
  "conjunto": {
    "nombre": "Kepler sintético ( n=30, ruido=0.02, semilla = 1)",
    "nombre_x": "a",
    "ley_oculta": "a * sqrt(a)",
    "n": 30
  },
  "solver": "recocido",
  "garantia": "sin_garantia",
  "aviso": "Heurística aleatoria: ninguna afirmación sobre su distancia al ópti…",
  "optimo": {"formula": "a * sqrt(a)", "error": 0.65286},
  "curva": [
    {
      "presupuesto": 5000,
      "n": 8,
      "exitos": 1,
      "tasa": 0.125,
      "intervalo_wilson": [0.022417, 0.47089],
      "error_mediano": 1289.7,
      "mejor_error": 0.65286,
      "peor_error": 2483.6,
      "ops_medianas": 5001.0,
…
```

**Visualización sugerida:** Curva de la tasa frente al presupuesto con banda de Wilson; tabla de 1 − (1 − p)^k por número de reinicios; AVISO visible.

**Notas:** HEURÍSTICA SIN GARANTÍA. `reinicios.reinicios_necesarios` es `null` si p = 0. Las probabilidades salen de tasas estimadas con pocas corridas: léelas con su intervalo.

**Costo típico con los parámetros por defecto:** 1.708.444 operaciones (nodo: 1.687.501. paso: 15.021. construccion: 5.922); ≈ 1.83e+03 ms de cálculo.

<a id="t3_arboles"></a>

#### `t3_arboles` — Muestreo uniforme de árboles de expresión

*Tema 3 · Intratabilidad · Algoritmos aleatorios* · `POST /api/t3_arboles` · cuenta operaciones: **no** · heurístico sin garantía: **no**

Genera árboles de s nodos con muestrear_arbol (uniforme sobre todo el espacio, contando por tamaño) y contrasta la frecuencia observada de cada fórmula con la esperada N/n_s mediante χ².

**Parámetros**

- Grupo **Gramática** (sección 1.10): `constantes`, `unarios`, `binarios`.

| Parámetro | Tipo | Defecto | Rango / opciones | Ayuda |
|---|---|---|---|---|
| `variable` | enum | `"x"` | `x`, `t`, `a`, `n` | Nombre de la variable independiente de la gramática. |
| `s` | int | `3` | 1 … 8 | Tamaño s del árbol |
| `muestras` | int | `3000` | 10 … 50000 | Muestras N |
| `max_filas` | int | `50` | 1 … 200 | Filas de la tabla de frecuencias |
| `semilla` | int | `0` | 0 … 2147483647 | Semilla reproducible (1.9). |

**Forma de `datos`** (tomada de la respuesta real con los parámetros por defecto)

```text
{
  gramatica: {
    variables: [texto] × 1
    constantes: [num] × 2
    unarios: [texto] × 1
    binarios: [texto] × 4
    terminales: int
  }
  s: int
  tamano_del_espacio: int
  muestras: int
  distintas: int
  esperada_por_formula: num
  todas_bien_formadas_y_de_tamano_s: bool
  cubre_el_espacio: bool
  chi2: num
  grados_de_libertad: int
  chi2_por_grado: num
  tabla: [{formula: texto, frecuencia: int, esperada: num}] × 39
  ejemplos: [texto] × 5
}
```

**Ejemplo real** (recortado: listas a 1-2 elementos, números a 5 cifras)

```json
{
  "gramatica": {
    "variables": ["x"],
    "constantes": [1.0, 2.0],
    "unarios": ["sqrt"],
    "binarios": ["+", "-", "…"],
    "terminales": 3
  },
  "s": 3,
  "tamano_del_espacio": 39,
  "muestras": 3000,
  "distintas": 39,
  "esperada_por_formula": 76.923,
  "todas_bien_formadas_y_de_tamano_s": true,
  "cubre_el_espacio": true,
  "chi2": 35.916,
  "grados_de_libertad": 38,
  "chi2_por_grado": 0.94516,
  "tabla": [{"formula": "x * 1", "frecuencia": 98, "esperada": 76.923}, "…"],
  "ejemplos": ["1 * x", "2 - 1", "…"]
}
```

**Visualización sugerida:** Histograma de frecuencias observadas frente a la esperada; indicador χ²/gl ≈ 1.

**Notas:** El χ² solo se calcula con n_s ≤ 2000 y al menos 5 muestras esperadas por fórmula; si no, `chi2` es `null` y hay `aviso_chi2`.

**Costo típico con los parámetros por defecto:** no cuenta operaciones; ≈ 38.5 ms de cálculo.

<a id="t3_monte_carlo"></a>

#### `t3_monte_carlo` — Equivalencia de fórmulas por Monte Carlo (Schwartz-Zippel)

*Tema 3 · Intratabilidad · Algoritmos aleatorios* · `POST /api/t3_monte_carlo` · cuenta operaciones: **sí** · heurístico sin garantía: **no**

Decide si dos fórmulas polinomiales son equivalentes evaluándolas módulo un primo en puntos aleatorios. Error de un lado: dos fórmulas equivalentes siempre coinciden; si difieren, se confunden con probabilidad ≤ (d/p)^k. Se contrasta la tasa empírica con la cota y con la forma canónica exacta.

**Parámetros**

| Parámetro | Tipo | Defecto | Rango / opciones | Ayuda |
|---|---|---|---|---|
| `e1` | expr | `"(x * x) * x"` | ≤ 200 caracteres; variable: `x` | Solo +, −, ·, neg en la variable x (fragmento polinomial). |
| `e2` | expr | `"x * x"` | ≤ 200 caracteres; variable: `x` | Fórmula 2 |
| `p` | enum | `"101"` | `101`, `1009`, `10007`, `2147483647` | Primo p |
| `rondas` | int | `1` | 1 … 20 | Puntos aleatorios k |
| `ensayos` | int | `500` | 1 … 2000 | Ensayos para estimar la tasa de error |
| `delta` | float | `1e-06` | 1e-12 … 0.5 | Fallo tolerado δ |
| `semilla` | int | `0` | 0 … 2147483647 | Semilla reproducible (1.9). |
| `presupuesto` | int | `2000000` | 1 … 10000000 | Tope de operaciones del solver (1.9). |

**Forma de `datos`** (tomada de la respuesta real con los parámetros por defecto)

```text
{
  grado: int
  primo: int
  rondas: int
  polinomio_1: [Fraccion] × 4
  polinomio_2: [Fraccion] × 3
  veredicto: {equivalentes: bool, testigo: int, rondas_usadas: int}
  equivalentes_de_verdad: bool
  error_de_un_lado: {
    ensayos: int
    dicen_equivalentes: int
    tasa_dicen_equivalentes: num
    cota_teorica_de_error: num
    tolerancia_estadistica: num
    dentro_de_la_cota: bool
    nunca_falla_si_son_equivalentes: null
  }
  rondas_necesarias_para_delta: int
}
```

**Ejemplo real** (recortado: listas a 1-2 elementos, números a 5 cifras)

```json
{
  "grado": 3,
  "primo": 101,
  "rondas": 1,
  "polinomio_1": [{"texto": "0", "valor": 0.0}, "…"],
  "polinomio_2": [{"texto": "0", "valor": 0.0}, "…"],
  "veredicto": {"equivalentes": false, "testigo": 49, "rondas_usadas": 1},
  "equivalentes_de_verdad": false,
  "error_de_un_lado": {
    "ensayos": 500,
    "dicen_equivalentes": 5,
    "tasa_dicen_equivalentes": 0.01,
    "cota_teorica_de_error": 0.029703,
    "tolerancia_estadistica": 0.022777,
    "dentro_de_la_cota": true,
    "nunca_falla_si_son_equivalentes": null
  },
  "rondas_necesarias_para_delta": 4
}
```

**Visualización sugerida:** Barra de la tasa de falsa equivalencia junto a la cota teórica; veredicto con su testigo.

**Notas:** Solo fórmulas polinomiales (+, −, ·, neg) en la variable `x`; otras dan 422 con `parametro: "e1"` o `"e2"`. `p` es un texto con el primo.

**Costo típico con los parámetros por defecto:** 4.008 operaciones (nodo_mod: 4.008); ≈ 15.9 ms de cálculo.

<a id="t3_bb"></a>

#### `t3_bb` — Branch and bound para el mejor subconjunto de k términos

*Tema 3 · Intratabilidad · Algoritmos exactos* · `POST /api/t3_bb` · cuenta operaciones: **sí** · heurístico sin garantía: **no**

Busca el subconjunto de k términos de la biblioteca con menor error podando con una cota de relajación, y lo compara con la fuerza bruta. Exacto si termina; si se agota el presupuesto devuelve lo hallado con una cota inferior (certificado).

**Parámetros**

- Grupo **Conjunto de datos** (sección 1.10): `conjunto`, `n`, `ruido`, `semilla`. Defectos distintos de los del grupo: `conjunto`=`"kepler_sintetico"`.
- Grupo **Gramática** (sección 1.10): `constantes`, `unarios`, `binarios`.

| Parámetro | Tipo | Defecto | Rango / opciones | Ayuda |
|---|---|---|---|---|
| `max_tam` | int | `3` | 1 … 4 | Tamaño máximo de los términos |
| `k` | int | `3` | 1 … 5 | Términos k |
| `reduccion` | enum | `"paralelas"` | `ninguna`, `paralelas`, `base` | Reducción de la biblioteca |
| `arranque` | enum | `"goloso"` | `goloso`, `ninguno` | goloso: empieza con la selección hacia adelante como cota superior. |
| `comparar_fuerza_bruta` | bool | `true` | `true` / `false` | Comparar con la fuerza bruta |
| `presupuesto` | int | `2000000` | 1 … 4000000 | Tope de operaciones del solver (1.9). |

**Forma de `datos`** (tomada de la respuesta real con los parámetros por defecto)

```text
{
  conjunto: {nombre: texto, nombre_x: texto, ley_oculta: texto, n: int}
  biblioteca: {terminos: int, tras_reducir: int, reduccion: texto}
  combinaciones: int
  bb: {
    indices: [int] × 3
    terminos: [texto] × 3
    error: num
    cota_inferior: num
    brecha: num
    nodos: int
    podados: int
    hojas: int
    operaciones: int
    agotado: bool
    optimo_probado: bool
    error_inicial: num
    garantia: texto
    descripcion_garantia: texto
  }
  ahorro_de_hojas: num
  fuerza_bruta: {indices: [int] × 3, error: num, operaciones: int}
  mismo_error: bool
  ahorro_de_operaciones: num
  formula: texto
  coeficientes: [num] × 3
  curva: Serie × 200
  residuos: Residuos × 30
  puntos: Serie × 30
}
```

**Ejemplo real** (recortado: listas a 1-2 elementos, números a 5 cifras)

```json
{
  "conjunto": {
    "nombre": "Kepler sintético ( n=30, ruido=0.02, semilla = 0)",
    "nombre_x": "a",
    "ley_oculta": "a * sqrt(a)",
    "n": 30
  },
  "biblioteca": {"terminos": 23, "tras_reducir": 10, "reduccion": "paralelas"},
  "combinaciones": 120,
  "bb": {
    "indices": [3, 9, "…"],
    "terminos": ["sqrt(a)", "a * a", "…"],
    "error": 2.2342,
    "cota_inferior": 2.2342,
    "brecha": 0.0,
    "nodos": 63,
    "podados": 13,
    "hojas": 19,
    "operaciones": 30663,
    "agotado": false,
    "optimo_probado": true,
    "error_inicial": 3.1463,
…
```

**Visualización sugerida:** Barras de nodos, podados y hojas frente a combinaciones; cota inferior frente a error (brecha); curva ajustada.

**Notas:** `bb.garantia` es `exacto` si terminó y `certificado` si se agotó el presupuesto (entonces `cota_inferior` y `brecha` certifican cuánto podría mejorar). Con pocos puntos frente a términos el BB evalúa menos hojas pero puede gastar más operaciones que la fuerza bruta.

**Costo típico con los parámetros por defecto:** 78.991 operaciones (op_vectorial: 77.520. nodo: 1.383. construccion: 44); ≈ 24.2 ms de cálculo.

<a id="t3_mitm"></a>

#### `t3_mitm` — Suma de subconjuntos: fuerza bruta, meet-in-the-middle y DP

*Tema 3 · Intratabilidad · Algoritmos exactos* · `POST /api/t3_mitm` · cuenta operaciones: **sí** · heurístico sin garantía: **no**

Resuelve la suma de subconjuntos con tres algoritmos y cuenta sus operaciones: 2^n subconjuntos, 2·2^(n/2) sumas más una ordenación (meet-in-the-middle) y n·(t+1) celdas (pseudopolinomial). Las tres respuestas deben coincidir.

**Parámetros**

| Parámetro | Tipo | Defecto | Rango / opciones | Ayuda |
|---|---|---|---|---|
| `fuente` | enum | `"lista"` | `lista`, `aleatoria` | Fuente de la instancia |
| `numeros` | lista<int> | `[34, 4, 12, 5, 2, 71, 43, 19, 88, 27]` | 1–40 elementos; cada uno 0 … 1000000 | Números (lista) |
| `objetivo` | int | `306` | 0 … 1000000000000 | Por defecto 306 = suma total + 1: instancia imposible, donde la fuerza bruta recorre los 2^n subconjuntos. |
| `n` | int | `24` | 1 … 40 | Cuántos números (aleatoria) |
| `bits` | int | `12` | 1 … 30 | Bits de cada número (aleatoria) |
| `instancia` | enum | `"si"` | `si`, `no` | si: el objetivo es la suma de un subconjunto elegido al azar. no: la suma total + 1 (imposible). |
| `semilla` | int | `0` | 0 … 2147483647 | Semilla reproducible (1.9). |
| `presupuesto` | int | `5000000` | 1 … 60000000 | Tope de operaciones del solver (1.9). |

**Forma de `datos`** (tomada de la respuesta real con los parámetros por defecto)

```text
{
  n: int
  numeros: [int] × 10
  objetivo: int
  bits_de_la_entrada: int
  filas: [{metodo: texto, respuesta: bool, operaciones: int, por_categoria: {subconjunto: int}}] × 3
  predicho: {subconjuntos_fuerza_bruta: int, sumas_mitm: int, celdas_dp: int}
  consistente: bool
  mitm_sobre_fuerza_bruta: num
}
```

**Ejemplo real** (recortado: listas a 1-2 elementos, números a 5 cifras)

```json
{
  "n": 10,
  "numeros": [34, 4, "…"],
  "objetivo": 306,
  "bits_de_la_entrada": 57,
  "filas": [
    {
      "metodo": "fuerza_bruta",
      "respuesta": false,
      "operaciones": 1024,
      "por_categoria": {"subconjunto": 1024}
    },
    "…"
  ],
  "predicho": {"subconjuntos_fuerza_bruta": 1024, "sumas_mitm": 64, "celdas_dp": 3070},
  "consistente": true,
  "mitm_sobre_fuerza_bruta": 2.1423
}
```

**Visualización sugerida:** Barras (log) de operaciones por método; indicador de consistencia de las respuestas.

**Notas:** Los métodos que no caben se omiten con una advertencia: fuerza bruta con n > 18 y DP con objetivo > 200 000. Por defecto el objetivo 306 es una instancia imposible (el peor caso de la fuerza bruta).

**Costo típico con los parámetros por defecto:** 4.572 operaciones (celda: 3.070. subconjunto: 1.024. orden: 384); ≈ 2.23 ms de cálculo.

<a id="t3_pseudopolinomial"></a>

#### `t3_pseudopolinomial` — Pseudopolinomial: polinomial en el valor, exponencial en los bits

*Tema 3 · Intratabilidad · Algoritmos exactos* · `POST /api/t3_pseudopolinomial` · cuenta operaciones: **no** · heurístico sin garantía: **no**

El DP de la suma de subconjuntos cuesta n·(t+1) celdas: cada bit más en t duplica el costo, aunque el tamaño de la entrada crece solo linealmente.

**Parámetros**

| Parámetro | Tipo | Defecto | Rango / opciones | Ayuda |
|---|---|---|---|---|
| `n` | int | `8` | 1 … 20 | Cantidad de números |
| `bits` | lista<int> | `[4, 8, 12, 16]` | 2–8 elementos; cada uno 1 … 18 | Bits del objetivo |
| `semilla` | int | `0` | 0 … 2147483647 | Semilla reproducible (1.9). |

**Forma de `datos`** (tomada de la respuesta real con los parámetros por defecto)

```text
{
  n: int
  filas: [
    {
      bits: int
      objetivo: int
      bits_de_la_entrada: int
      operaciones: int
      celdas_predichas: int
      log2_operaciones_por_bit: num
    }
  ] × 4
}
```

**Ejemplo real** (recortado: listas a 1-2 elementos, números a 5 cifras)

```json
{
  "n": 8,
  "filas": [
    {
      "bits": 4,
      "objetivo": 15,
      "bits_de_la_entrada": 30,
      "operaciones": 128,
      "celdas_predichas": 128,
      "log2_operaciones_por_bit": null
    },
    "…"
  ]
}
```

**Visualización sugerida:** Línea log de operaciones frente a bits con pendiente 1 por bit.

**Notas:** `log2_operaciones_por_bit` ≈ 1: cada bit extra del objetivo duplica el costo.

**Costo típico con los parámetros por defecto:** no cuenta operaciones; ≈ 14.3 ms de cálculo.

<a id="t3_reduccion"></a>

#### `t3_reduccion` — Reducción: suma de subconjuntos no acotada → regresión simbólica

*Tema 3 · Intratabilidad · P, NP y reducciones* · `POST /api/t3_reduccion` · cuenta operaciones: **sí** · heurístico sin garantía: **no**

Convierte una instancia de USSP (pesos y objetivo) en una instancia de regresión simbólica lineal (una observación x_j = w_j, y = t), la resuelve con el decisor de RS y comprueba que ambas respuestas coinciden y que el certificado de RS decodifica a una solución de USSP. El árbol del certificado mide 2·Σm−1 nodos: exponencial en los bits de t.

**Parámetros**

| Parámetro | Tipo | Defecto | Rango / opciones | Ayuda |
|---|---|---|---|---|
| `pesos` | lista<int> | `[3, 5]` | 1–5 elementos; cada uno 1 … 1000 | Pesos w |
| `objetivo` | int | `11` | 1 … 500 | Objetivo t |
| `con_constante` | bool | `false` | `true` / `false` | Añade una segunda observación con todo en 0 que fuerza c = 0 (Corolario 1 de Virgolin y Pissis). |
| `presupuesto` | int | `1000000` | 1 … 10000000 | Tope de operaciones del solver (1.9). |

**Forma de `datos`** (tomada de la respuesta real con los parámetros por defecto)

```text
{
  ussp: {
    respuesta: bool
    multiplicidades_fuerza_bruta: [int] × 2
    multiplicidades_dp: [int] × 2
    nodos_fuerza_bruta: int
    celdas_dp: int
    coinciden: bool
  }
  reduccion: {
    filas: [[int] × 2] × 1
    ys: [int] × 1
    observaciones: int
    variables: int
    con_constante: bool
    hojas_maximas: int
  }
  rs: {
    respuesta: bool
    candidatos: int
    operaciones: int
    funcion: {m: [int] × 2, c: Fraccion, hojas: int, tamano_arbol: int, bits_certificado: int}
    formula: texto
    arbol: ArbolFormula
  }
  equivalentes: bool
  certificado_decodificado: [int] × 2
  certificado_valido: bool
  bits_del_objetivo: int
  crecimiento_del_arbol: [{bits: int, objetivo: int, hojas_maximas: int, tamano_arbol_maximo: int}] × 10
}
```

**Ejemplo real** (recortado: listas a 1-2 elementos, números a 5 cifras)

```json
{
  "ussp": {
    "respuesta": true,
    "multiplicidades_fuerza_bruta": [2, 1],
    "multiplicidades_dp": [2, 1],
    "nodos_fuerza_bruta": 11,
    "celdas_dp": 24,
    "coinciden": true
  },
  "reduccion": {
    "filas": [[3, 5]],
    "ys": [11],
    "observaciones": 1,
    "variables": 2,
    "con_constante": false,
    "hojas_maximas": 3
  },
  "rs": {
    "respuesta": true,
    "candidatos": 8,
    "operaciones": 24,
    "funcion": {
…
```

**Visualización sugerida:** Matriz de la instancia de regresión simbólica; árbol del certificado; gráfico log del tamaño del árbol frente a bits del objetivo.

**Notas:** `rs.arbol` y `rs.formula` solo aparecen si el certificado tiene ≤ 30 hojas. `crecimiento_del_arbol` muestra el tamaño máximo del árbol para objetivos 2^b.

**Costo típico con los parámetros por defecto:** 59 operaciones (celda: 24. mul: 16. nodo: 11); ≈ 0.6 ms de cálculo.

<a id="t3_decision"></a>

#### `t3_decision` — Decisión, certificado y verificación

*Tema 3 · Intratabilidad · P, NP y reducciones* · `POST /api/t3_decision` · cuenta operaciones: **sí** · heurístico sin garantía: **no**

¿Existe una fórmula de a lo sumo s nodos con error ≤ ε? Buscarla cuesta enumerar (el problema está en NP); verificar un certificado cuesta solo tam·(1+n). También halla el tamaño mínimo con búsqueda binaria (≤ ⌈log₂ s_max⌉ llamadas) y lineal.

**Parámetros**

- Grupo **Conjunto de datos** (sección 1.10): `conjunto`, `n`, `ruido`, `semilla`.
- Grupo **Gramática** (sección 1.10): `constantes`, `unarios`, `binarios`.
- Grupo **Métrica** (sección 1.10): `metrica`.

| Parámetro | Tipo | Defecto | Rango / opciones | Ayuda |
|---|---|---|---|---|
| `s` | int | `4` | 1 … 7 | Tamaño máximo s |
| `epsilon` | float | `0.01` | 0 … 1e+09 | Error tolerado ε |
| `s_max` | int | `6` | 1 … 7 | Tamaño máximo para el tamaño mínimo |
| `certificado` | expr | `null` (opcional) | ≤ 200 caracteres | Opcional: una fórmula a comprobar. Vacío = se verifica el certificado que halló la búsqueda. |
| `presupuesto` | int | `2000000` | 1 … 10000000 | Tope de operaciones del solver (1.9). |

**Forma de `datos`** (tomada de la respuesta real con los parámetros por defecto)

```text
{
  conjunto: {nombre: texto, nombre_x: texto, ley_oculta: texto, n: int}
  metrica: texto
  existe: {respuesta: bool, s: int, epsilon: num, evaluadas: int, operaciones: int, certificado: texto}
  verificacion: {
    formula: texto
    tamano: int
    acepta: bool
    motivo: texto
    error: num
    operaciones: int
    costo_predicho: int
    arbol: ArbolFormula
  }
  tamano_minimo: {
    binaria: {
      tamano: int
      certificado: texto
      llamadas: int
      operaciones: int
      consultas: [{s: int, existe: bool}] × 3
    }
    lineal: {
      tamano: int
      certificado: texto
      llamadas: int
      operaciones: int
      consultas: [{s: int, existe: bool}] × 4
    }
  }
  cota_de_llamadas: int
  buscar_vs_verificar: num
}
```

**Ejemplo real** (recortado: listas a 1-2 elementos, números a 5 cifras)

```json
{
  "conjunto": {"nombre": "Kepler (8 planetas)", "nombre_x": "a", "ley_oculta": "a * sqrt(a)", "n": 8},
  "metrica": "ecm",
  "existe": {
    "respuesta": true,
    "s": 4,
    "epsilon": 0.01,
    "evaluadas": 87,
    "operaciones": 2439,
    "certificado": "a * sqrt(a)"
  },
  "verificacion": {
    "formula": "a * sqrt(a)",
    "tamano": 4,
    "acepta": true,
    "motivo": "ok",
    "error": 0.0015623,
    "operaciones": 36,
    "costo_predicho": 36,
    "arbol": {"tipo": "op", "op": "*", "hijos": [{"tipo": "var", "op": "a", "hijos": []}, "…"]}
  },
  "tamano_minimo": {
…
```

**Visualización sugerida:** Líneas de las consultas de la búsqueda binaria frente a la lineal; comparación buscar frente a verificar; árbol del certificado.

**Notas:** `verificacion.motivo` ∈ ok, mal_formada, demasiado_grande, error_alto. `certificado` (parámetro) permite probar una fórmula propia.

**Costo típico con los parámetros por defecto:** 14.520 operaciones (nodo: 13.976. construccion: 540. forma: 4); ≈ 13.6 ms de cálculo.

<a id="t3_parametro"></a>

#### `t3_parametro` — Parámetro fijo: polinomial en N, exponencial en s

*Tema 3 · Intratabilidad · P, NP y reducciones* · `POST /api/t3_parametro` · cuenta operaciones: **no** · heurístico sin garantía: **no**

Con el tamaño s fijo, la fuerza bruta es lineal en el número de puntos N pero crece como ρ^s: cuenta fórmulas por tamaño, la razón entre niveles (→ ρ = u + 2√(b·t)), la descomposición del costo y el costo medido frente al predicho.

**Parámetros**

- Grupo **Gramática** (sección 1.10): `constantes`, `unarios`, `binarios`.

| Parámetro | Tipo | Defecto | Rango / opciones | Ayuda |
|---|---|---|---|---|
| `variable` | enum | `"x"` | `x`, `t`, `a`, `n` | Nombre de la variable independiente de la gramática. |
| `s_max` | int | `12` | 2 … 30 | Tamaño máximo para el crecimiento |
| `s_lista` | lista<int> | `[2, 3, 4, 5]` | 1–6 elementos; cada uno 1 … 30 | Tamaños s del perfil |
| `n_lista` | lista<int> | `[10, 100]` | 1–4 elementos; cada uno 1 … 200 | Números de puntos N del perfil |
| `medir_hasta` | int | `5` | 0 … 5 | Hasta qué tamaño se ejecuta realmente la fuerza bruta para medir el costo. |

**Forma de `datos`** (tomada de la respuesta real con los parámetros por defecto)

```text
{
  gramatica: {
    variables: [texto] × 1
    constantes: [num] × 2
    unarios: [texto] × 1
    binarios: [texto] × 4
    terminales: int
  }
  rho: num
  crecimiento: [{s: int, cuantas: int, razon: num, acumulado: int}] × 12
  descomposicion: {
    s_max: int
    n_puntos: int
    fija: int
    por_punto: int
    total: int
    con_puntos: [{n_puntos: int, costo: int}] × 2
  }
  perfil: [{s: int, n_puntos: int, espacio: int, predicho: int, medido: int, coincide: bool}] × 8
}
```

**Ejemplo real** (recortado: listas a 1-2 elementos, números a 5 cifras)

```json
{
  "gramatica": {
    "variables": ["x"],
    "constantes": [1.0, 2.0],
    "unarios": ["sqrt"],
    "binarios": ["+", "-", "…"],
    "terminales": 3
  },
  "rho": 7.9282,
  "crecimiento": [{"s": 1, "cuantas": 3, "razon": null, "acumulado": 3}, "…"],
  "descomposicion": {
    "s_max": 12,
    "n_puntos": 100,
    "fija": 589055508,
    "por_punto": 6966186318,
    "total": 697207687308,
    "con_puntos": [{"n_puntos": 10, "costo": 70250918688}, "…"]
  },
  "perfil": [{"s": 2, "n_puntos": 10, "espacio": 6, "predicho": 96, "medido": 96, "coincide": true}, "…"]
}
```

**Visualización sugerida:** Gráfico log de fórmulas por tamaño con ρ; líneas costo frente a N y s; predicho frente a medido.

**Notas:** `rho` es la razón asintótica del crecimiento del espacio. `perfil[].medido` es `null` para tamaños mayores que `medir_hasta`.

**Costo típico con los parámetros por defecto:** no cuenta operaciones; ≈ 613 ms de cálculo.

### Laboratorio libre

<a id="libre_resolver"></a>

#### `libre_resolver` — Resolver tu propio conjunto de datos con el solver que elijas

*Laboratorio libre · Laboratorio libre* · `POST /api/libre_resolver` · cuenta operaciones: **sí** · heurístico sin garantía: **no**

Acepta un conjunto por (a) CSV o lista de pares x,y (conjunto 'personalizado') o (b) una ley + ruido + n + semilla (conjunto 'ley_construida'), lo resuelve con cualquier solver del catálogo y devuelve fórmula, error, operaciones, garantía, curva predicha y residuos; opcionalmente reserva el final de los datos para medir el error fuera de muestra.

**Parámetros**

- Grupo **Conjunto de datos (completo)** (sección 1.10): `conjunto`, `n`, `ruido`, `semilla`, `amplitud`, `frecuencia`, `paso`, `amortiguamiento`, `expresion`, `variable`, `x_min`, `x_max`, `puntos`, `nombre_x`. Defectos distintos de los del grupo: `conjunto`=`"ley_construida"`.
- Grupo **Solvers** (sección 1.10): `max_tam`, `k`, `m_frecuencias`, `k_max`, `pasos`, `poblacion`, `generaciones`, `semilla_busqueda`.
- Grupo **Gramática** (sección 1.10): `constantes`, `unarios`, `binarios`.

| Parámetro | Tipo | Defecto | Rango / opciones | Ayuda |
|---|---|---|---|---|
| `solver` | enum | `"combinado"` | `media`, `fuerza_bruta`, `dp`, `greedy`, `espectral`, `combinado`, `bb`, `recocido`, `genetico`, `aleatorio` | Cualquiera del catálogo de solvers; el resultado trae la garantía que le corresponde. |
| `reservar` | float | `0.0` | 0 … 0.5 | Los últimos puntos (en el orden dado) no se usan para ajustar: miden el error fuera de muestra. |
| `extrapolar` | float | `0.0` | 0 … 1 | Prolonga la curva más allá del último x, como fracción del rango, para ver cómo extrapola. |
| `presupuesto` | int | `1000000` | 1 … 4000000 | Tope de operaciones del solver (1.9). |

**Forma de `datos`** (tomada de la respuesta real con los parámetros por defecto)

```text
{
  conjunto: {
    nombre: texto
    nombre_x: texto
    ley_oculta: texto
    n: int
    puntos_ajuste: int
    puntos_prueba: int
  }
  solver: texto
  garantia: texto
  heuristico: bool
  resultado: {
    formula: texto
    tamano: int
    error: num
    operaciones: int
    agotado: bool
    detalle: {
      max_tam: int
      k_max: int
      criterio: texto
      reduccion: texto
      terminos_de_la_gramatica: int
      terminos_espectrales: int
      frecuencias: [num] × 2
      terminos_tras_reducir: int
      bic: [num] × 5
      k_antes_de_eliminar: int
      k: int
      terminos: [texto] × 2
      coeficientes: [num] × 2
      error_por_paso: [num] × 5
    }
    arbol: ArbolFormula
  }
  error_relativo: num
  puntos: Serie × 30
  puntos_prueba: []
  error_prueba: null
  error_prueba_relativo: null
  ley: {texto: texto, curva: Serie × 200, error_relativo_vs_ley: num, recupera_la_ley: bool, umbral: num}
  aviso: texto
  curva: Serie × 200
  residuos: Residuos × 30
}
```

**Ejemplo real** (recortado: listas a 1-2 elementos, números a 5 cifras)

```json
{
  "conjunto": {
    "nombre": "Ley construida: (2 * x) + sqrt(x) (ruido=0.02, semilla=0)",
    "nombre_x": "x",
    "ley_oculta": "(2 * x) + sqrt(x)",
    "n": 30,
    "puntos_ajuste": 30,
    "puntos_prueba": 0
  },
  "solver": "combinado",
  "garantia": "sin_garantia",
  "heuristico": true,
  "resultado": {
    "formula": "(0.963571 * (x + sqrt(x))) + (1.05025 * x)",
    "tamano": 10,
    "error": 0.1327,
    "operaciones": 65440,
    "agotado": false,
    "detalle": {
      "max_tam": 4,
      "k_max": 5,
      "criterio": "ebic",
…
```

**Visualización sugerida:** Puntos de ajuste + curva (con prolongación) + ley oculta si existe + residuos; `puntos_prueba` en otro color; panel con la garantía y el aviso si es heurístico.

**Notas:** `semilla` es la del ruido del conjunto y `semilla_busqueda` la de los solvers aleatorios. El espectral sin rejilla uniforme no falla: devuelve `resultado.formula: null` y el motivo en `advertencias`. `heuristico` indica si el solver elegido no tiene garantía (y entonces hay `aviso`).

**Costo típico con los parámetros por defecto:** 65.440 operaciones (op_vectorial: 61.680. nodo: 3.300. suma: 160); ≈ 23.7 ms de cálculo.

### Capstone

<a id="capstone_comparar"></a>

#### `capstone_comparar` — Comparar solvers en los benchmarks

*Capstone · Comparación de solvers* · `POST /api/capstone_comparar` · cuenta operaciones: **sí** · heurístico sin garantía: **no**

Ejecuta los solvers elegidos sobre los benchmarks elegidos (cada uno con datos de ajuste y, si los tiene, datos de prueba posteriores) y devuelve error dentro y fuera de muestra, operaciones, garantía por solver y los ganadores (menor error; a igual error, menos operaciones).

**Parámetros**

| Parámetro | Tipo | Defecto | Rango / opciones | Ayuda |
|---|---|---|---|---|
| `benchmarks` | lista<str> | `["kepler_real", "kepler_sintetico", "contraejemplo_poda",…` | 1–7 elementos; opciones: `kepler_real`, `kepler_sintetico`, `contraejemplo_poda`, `dos_terminos`, `oscilador`, `dos_tonos`, `oscilador_amortiguado` | Benchmarks |
| `solvers` | lista<str> | `["media", "fuerza_bruta", "dp", "greedy", "espectral", "c…` | 1–10 elementos; opciones: `media`, `fuerza_bruta`, `dp`, `greedy`, `espectral`, `combinado`, `bb`, `recocido`, `genetico`, `aleatorio` | Solvers |
| `max_tam` | int | `4` | 1 … 6 | Tamaño máximo de la fórmula |
| `k` | int | `2` | 1 … 5 | Términos k (goloso y branch and bound) |
| `m_frecuencias` | int | `2` | 1 … 4 | Frecuencias (espectral y combinado) |
| `k_max` | int | `5` | 1 … 6 | Términos máximos del combinado |
| `pasos` | int | `2000` | 1 … 20000 | Pasos (recocido y aleatorio) |
| `poblacion` | int | `30` | 2 … 100 | Población (genético) |
| `generaciones` | int | `30` | 1 … 100 | Generaciones (genético) |
| `semilla` | int | `0` | 0 … 2147483647 | Semilla del recocido, el genético y el aleatorio. |
| `presupuesto` | int | `1000000` | 1 … 4000000 | Tope de operaciones del solver (1.9). |
| `presupuesto_total` | int | `12000000` | 1000 … 24000000 | Tope de operaciones de TODOS los solvers y benchmarks juntos; al alcanzarlo la petición falla con 422. |
| `tolerancia` | float | `1e-06` | 0 … 1 | Errores a esta distancia relativa empatan y decide el menor costo. |
| `curvas_de` | enum | `"ninguno"` | `ninguno`, `kepler_real`, `kepler_sintetico`, `contraejemplo_poda`, `dos_terminos`, `oscilador`, `dos_tonos`, `oscilador_amortiguado` | Si eliges uno, la respuesta incluye la curva de cada solver sobre datos de ajuste y prueba (ver cómo extrapolan). |

**Forma de `datos`** (tomada de la respuesta real con los parámetros por defecto)

```text
{
  benchmarks: [
    {
      nombre: texto
      descripcion: texto
      nombre_x: texto
      ley_oculta: texto
      n_ajuste: int
      n_prueba: int
      puntos: Serie × 8
      puntos_prueba: Serie × 30
    }
  ] × 7
  solvers: [{id: texto, garantia: texto, heuristico: bool}] × 10
  filas: [
    {
      benchmark: texto
      solver: texto
      formula: texto
      tamano: int
      error: num
      error_relativo: num
      error_prueba: num
      error_prueba_relativo: num
      operaciones: int
      agotado: bool
      garantia: texto
      nodos: int
      cota_inferior: num
    }
  ] × 70
  matriz: {
    benchmarks: [texto] × 7
    solvers: [texto] × 10
    error_relativo: [[num] × 10] × 7
    error_prueba_relativo: [[num] × 10] × 7
    operaciones: [[int] × 10] × 7
  }
  ganadores: {
    fuera_de_muestra: {
      kepler_real: texto
      kepler_sintetico: texto
      contraejemplo_poda: texto
      dos_terminos: texto
      oscilador: texto
      dos_tonos: texto
      oscilador_amortiguado: texto
    }
    en_muestra: {
      kepler_real: texto
      kepler_sintetico: texto
      contraejemplo_poda: texto
      dos_terminos: texto
      oscilador: texto
      dos_tonos: texto
      oscilador_amortiguado: texto
    }
  }
  resumen_por_solver: { <clave>: ... }   // 10 claves: media, fuerza_bruta, dp, greedy, espectral, combinado, bb, recocido, genetico, aleatorio
    <clave>: {
      garantia: texto
      victorias_fuera_de_muestra: int
      victorias_en_muestra: int
      operaciones_totales: int
      benchmarks_agotados: int
      error_relativo_mediano: num
      benchmarks_sin_formula: int
    }
  curvas: null
}
```

**Ejemplo real** (recortado: listas a 1-2 elementos, números a 5 cifras)

```json
{
  "benchmarks": [
    {
      "nombre": "kepler_real",
      "descripcion": "Ocho planetas: a * sqrt(a)",
      "nombre_x": "a",
      "ley_oculta": "a * sqrt(a)",
      "n_ajuste": 8,
      "n_prueba": null,
      "puntos": [{"x": 0.387, "y": 0.241}, "…"],
      "puntos_prueba": null
    },
    "…"
  ],
  "solvers": [{"id": "media", "garantia": "exacto", "heuristico": false}, "…"],
  "filas": [
    {
      "benchmark": "kepler_real",
      "solver": "media",
      "formula": "36.7321",
      "tamano": 1,
      "error": 3054.1,
…
```

**Visualización sugerida:** Mapa de calor benchmark × solver con `matriz.error_prueba_relativo` (escala log) y los ganadores marcados; tabla de `resumen_por_solver`; con `curvas_de`, curvas de cada solver sobre ajuste y prueba.

**Notas:** `filas` tiene una fila por (benchmark, solver); `matriz` trae las mismas cifras como matrices benchmark × solver listas para un mapa de calor (`null` donde no hay prueba o fórmula). `presupuesto_total` corta la petición con 422 `presupuesto_agotado`. Los ganadores son un diccionario benchmark → solver. `curvas` es `null` salvo que se pida `curvas_de`; entonces es `{benchmark, dominio: [a, b], limite_ajuste, ley: Serie | null, por_solver: {solver: Serie | null}}` con las curvas sobre ajuste y prueba (`null` si el solver no halló fórmula).

**Costo típico con los parámetros por defecto:** 4.551.073 operaciones (op_vectorial: 3.199.256. nodo: 1.301.858. paso: 24.233); ≈ 2.26e+03 ms de cálculo.

### Auxiliares

<a id="datasets"></a>

#### `datasets` — Conjuntos de datos disponibles

*Auxiliares · Conjuntos de datos* · `POST /api/datasets` · cuenta operaciones: **no** · heurístico sin garantía: **no**

Lista los conjuntos (kepler_real, kepler_sintetico, oscilador, contraejemplo_poda, ley_construida) con sus puntos y la curva de su ley oculta.

**Parámetros**

- Grupo **Conjunto de datos** (sección 1.10): `n`, `ruido`, `semilla`. Defectos distintos de los del grupo: `n`=`null`, `ruido`=`null`.

| Parámetro | Tipo | Defecto | Rango / opciones | Ayuda |
|---|---|---|---|---|
| `conjunto` | enum | `"todos"` | `todos`, `kepler_real`, `kepler_sintetico`, `oscilador`, `contraejemplo_poda`, `ley_construida` | 'todos' devuelve los cinco conjuntos con sus parámetros típicos. |
| `amplitud` | float | `null` (opcional) | 0.01 … 1000 | Amplitud (oscilador) |
| `frecuencia` | float | `null` (opcional) | 0.001 … 100 | Frecuencia (oscilador) |
| `paso` | float | `null` (opcional) | 0.0001 … 10 | Paso (oscilador) |
| `amortiguamiento` | float | `null` (opcional) | 0 … 10 | Amortiguamiento (oscilador) |
| `expresion` | expr | `"(2 * x) + sqrt(x)"` | ≤ 200 caracteres | Ley (ley_construida) |
| `variable` | str | `"x"` | ≤ 8 caracteres | Variable (ley_construida) |
| `x_min` | float | `1.0` | -1e+06 … 1e+06 | x mínimo (ley_construida) |
| `x_max` | float | `10.0` | -1e+06 … 1e+06 | x máximo (ley_construida) |

**Forma de `datos`** (tomada de la respuesta real con los parámetros por defecto)

```text
{
  conjuntos: [
    {
      id: texto
      titulo: texto
      descripcion: texto
      nombre: texto
      nombre_x: texto
      ley_oculta: texto
      n: int
      parametros_usados: {}
      puntos: Serie × 8
      curva_ley: Serie × 200
    }
  ] × 5
}
```

**Ejemplo real** (recortado: listas a 1-2 elementos, números a 5 cifras)

```json
{
  "conjuntos": [
    {
      "id": "kepler_real",
      "titulo": "Kepler real",
      "descripcion": "Semieje mayor (UA) y periodo (años) de los 8 planetas: T = a^1.5.",
      "nombre": "Kepler (8 planetas)",
      "nombre_x": "a",
      "ley_oculta": "a * sqrt(a)",
      "n": 8,
      "parametros_usados": {},
      "puntos": [{"x": 0.387, "y": 0.241}, "…"],
      "curva_ley": [{"x": 0.387, "y": 0.24075}, "…"]
    },
    "…"
  ]
}
```

**Visualización sugerida:** Dispersión de `puntos` + línea de `curva_ley` por conjunto; selector de conjunto.

**Notas:** `n` y `ruido` en `null` significan «el valor típico de cada conjunto» (el real usado está en `parametros_usados`). `curva_ley` es `null` si la ley no se puede evaluar.

**Costo típico con los parámetros por defecto:** no cuenta operaciones; ≈ 3.66 ms de cálculo.

## 7. Estáticos y rutas

`GET` de cualquier archivo dentro de `static/` con el tipo MIME correcto (`.js`/`.mjs` como `application/javascript`, y `charset=utf-8` en texto, JS y JSON). `/` y toda ruta sin extensión devuelven `static/index.html`. Un archivo con extensión que no existe da 404. Se bloquea cualquier intento de salirse de `static/` (`..`, rutas absolutas, `\`, `:`, archivos que empiezan por `.` y enlaces simbólicos que apunten fuera) con 404.

