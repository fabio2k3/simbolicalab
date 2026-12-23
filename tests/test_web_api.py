from __future__ import annotations

import http.client
import json
import os
import threading
import time
from pathlib import Path

import pytest

os.environ["SIMBOLICALAB_PRUEBAS"] = "1"  

from simbolicalab.conjuntos import kepler_real  
from simbolicalab.rs import Gramatica  
from simbolicalab.solvers import SolverFuerzaBruta  
from simbolicalab.web import endpoints, expresiones, nucleo_api as api
from simbolicalab.web.endpoints import _prueba  
from simbolicalab.web.servidor import crear_servidor  

TIPOS_VALIDOS = {"int", "float", "str", "bool", "enum", "lista", "csv", "expr"}



def _arrancar(**kw):
    srv = crear_servidor("127.0.0.1", 0, **kw)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def http_(srv, metodo: str, ruta: str, cuerpo=None, cabeceras=None):
    c = http.client.HTTPConnection("127.0.0.1", srv.server_address[1], timeout=60)
    datos = cuerpo if isinstance(cuerpo, bytes) else (None if cuerpo is None else json.dumps(cuerpo).encode())
    c.request(metodo, ruta, body=datos, headers=cabeceras or {})
    r = c.getresponse()
    crudo = r.read()
    c.close()
    return r.status, r, crudo


def post(srv, nombre: str, cuerpo=None):
    estado, r, crudo = http_(srv, "POST", f"/api/{nombre}", cuerpo)
    return estado, json.loads(crudo)


@pytest.fixture(scope="module")
def srv():
    s = _arrancar(limite_s=20.0, trabajadores=2)
    yield s
    s.cerrar()


@pytest.fixture(scope="module")
def srv_corto():
    s = _arrancar(limite_s=1.5, trabajadores=1)
    yield s
    s.cerrar()


@pytest.fixture(scope="module")
def srv_estatico(tmp_path_factory):
    raiz = tmp_path_factory.mktemp("web")
    est = raiz / "static"
    est.mkdir()
    (est / "index.html").write_text("<h1>indice</h1>", encoding="utf-8")
    for nombre, contenido in {"app.js": "1;", "m.mjs": "1;", "estilo.css": "a{}", "datos.json": "{}",
                              "logo.svg": "<svg/>", "fuente.woff2": "x", "nota.txt": "hola"}.items():
        (est / nombre).write_text(contenido)
    (est / ".oculto").write_text("no")
    (raiz / "secreto.txt").write_text("SECRETO")
    try:
        (est / "enlace.txt").symlink_to(raiz / "secreto.txt")
    except (OSError, NotImplementedError):
        pass
    s = _arrancar(limite_s=5.0, trabajadores=1, estatico=est)
    yield s
    s.cerrar()



def test_catalogo_coherente(srv):
    estado, r, crudo = http_(srv, "GET", "/api/_catalogo")
    cat = json.loads(crudo)
    assert estado == 200 and r.getheader("Content-Type").startswith("application/json")
    nombres = [e["nombre"] for e in cat["endpoints"]]
    assert nombres == [e.nombre for e in api.visibles()] and "datasets" in nombres
    assert not any(n.startswith("_") for n in nombres)  
    assert {t["id"] for t in cat["temas"]} >= {"tema1", "tema2", "tema3", "libre", "capstone", "auxiliar"}
    assert cat["limites"]["max_cuerpo_bytes"] == 1_048_576 and cat["limites"]["tiempo_limite_s"] == 20.0
    for e in cat["endpoints"]:
        assert e["metodo"] == "POST" and e["ruta"] == f"/api/{e['nombre']}" and e["titulo"] and e["descripcion"]
        for p in e["parametros"]:
            assert p["tipo"] in TIPOS_VALIDOS and p["etiqueta"] and "ayuda" in p
            if p["tipo"] == "enum":
                assert p["opciones"] and (p["defecto"] in p["opciones"] or p["defecto"] is None)
            if not p["obligatorio"] and p["defecto"] is not None:
                real = api.ENDPOINTS[e["nombre"]]
                prm = next(q for q in real.parametros if q.nombre == p["nombre"])
                assert prm.normalizar(None) is not None  
            if p["minimo"] is not None and p["maximo"] is not None:
                assert p["minimo"] <= p["maximo"]


def test_presets_son_validos_contra_los_parametros_de_datos():
    from simbolicalab.web.endpoints.comunes import params_conjunto
    definidos = {p.nombre: p for p in params_conjunto(completo=True)}
    assert len(api.PRESETS) >= 3
    etiquetas = {p["etiqueta"] for p in api.PRESETS}
    assert {"Kepler real", "Kepler con mucho ruido", "Oscilador"} <= etiquetas
    for pre in api.PRESETS:
        for k, v in pre["parametros"].items():
            assert definidos[k].normalizar(v) is not None


def test_salud(srv):
    estado, _, crudo = http_(srv, "GET", "/api/_salud")
    s = json.loads(crudo)
    assert estado == 200 and s["ok"] and s["version"] and s["hora"] and s["endpoints"] == len(api.visibles())



def test_envoltura_exito_con_costo_y_traza(srv):
    estado, r = post(srv, "_prueba_ejemplo", {"n": 4, "max_eventos": 2})
    assert estado == 200 and r["ok"] is True and r["endpoint"] == "_prueba_ejemplo"
    assert set(r) == {"ok", "endpoint", "parametros", "datos", "costo", "tiempo_ms", "advertencias"}
    assert r["parametros"]["n"] == 4 and r["parametros"]["modo"] == "a" and r["parametros"]["f"] == "x + 1"
    assert r["parametros"]["valores"] == [1, 2] and r["parametros"]["presupuesto"] == 1000
    assert r["costo"] == {"operaciones": 8, "por_categoria": {"suma": 8}}
    assert r["datos"]["suma"] == 6
    assert r["datos"]["traza"]["truncada"] is True and len(r["datos"]["traza"]["eventos"]) == 2


def test_cuerpo_vacio_usa_valores_por_defecto(srv):
    estado, r = post(srv, "_prueba_ejemplo")
    assert estado == 200 and r["parametros"]["n"] == 3 and r["costo"]["operaciones"] == 6


def test_endpoint_sin_contador_da_costo_null(srv):
    _, r = post(srv, "datasets")
    assert r["costo"] is None


def test_presupuesto_agotado_es_422(srv):
    estado, r = post(srv, "_prueba_ejemplo", {"presupuesto": 3})
    assert estado == 422 and r["error"]["tipo"] == "presupuesto_agotado"


def test_presupuesto_registrado_cuenta_las_operaciones_reales_del_solver():
    ctx = api.Contexto()
    d = kepler_real()
    res = SolverFuerzaBruta(4).resolver(d, Gramatica(variables=("a",)), ctx.presupuesto(100_000))
    costo = ctx.costo()
    assert costo["operaciones"] == res.operaciones > 0
    assert sum(costo["por_categoria"].values()) == costo["operaciones"]



@pytest.mark.parametrize("cuerpo,parametro", [
    ({"n": 99}, "n"), ({"n": 0}, "n"), ({"n": "abc"}, "n"), ({"n": 2.5}, "n"), ({"n": True}, "n"),
    ({"x": 1e9}, "x"), ({"x": "no"}, "x"), ({"modo": "z"}, "modo"), ({"activo": "si"}, "activo"),
    ({"valores": [1, 999]}, "valores"), ({"valores": [1] * 6}, "valores"), ({"valores": 5}, "valores"),
    ({"puntos": "1,2"}, "puntos"), ({"puntos": [[1, 2, 3], [4, 5]]}, "puntos"), ({"texto": "x" * 21}, "texto"),
    ({"presupuesto": 10**9}, "presupuesto"), ({"max_eventos": 10**6}, "max_eventos"),
    ({"f": "y + 1"}, "f"), ({"inexistente": 1}, "inexistente"),
])
def test_validacion_fuera_de_rango_da_422_con_el_parametro(srv, cuerpo, parametro):
    estado, r = post(srv, "_prueba_ejemplo", cuerpo)
    assert estado == 422 and r["ok"] is False
    assert r["error"]["parametro"] == parametro and parametro in r["error"]["mensaje"]
    assert r["error"]["tipo"] == "parametro_invalido"


def test_mensaje_de_rango_incluye_el_rango_valido(srv):
    _, r = post(srv, "_prueba_ejemplo", {"n": 99})
    assert "entre 1 y 10" in r["error"]["mensaje"] and "99" in r["error"]["mensaje"]


def test_conversiones_de_tipo_aceptadas(srv):
    _, r = post(srv, "_prueba_ejemplo", {"n": 3.0, "x": 2, "valores": "3, 4", "puntos": "x,y\n1,2\n3,4"})
    assert r["ok"] and r["parametros"]["n"] == 3 and r["parametros"]["x"] == 2.0
    assert r["parametros"]["valores"] == [3, 4] and r["parametros"]["puntos"] == [[1.0, 2.0], [3.0, 4.0]]


def test_csv_acepta_lista_de_objetos_y_respeta_el_maximo_de_puntos():
    p = api.Param("p", "csv")
    assert p.normalizar([{"x": 1, "y": 2}, [3, 4]]) == ((1.0, 2.0), (3.0, 4.0))
    with pytest.raises(api.ParametroInvalido, match="5000"):
        p.normalizar([[i, i] for i in range(5001)])
    with pytest.raises(api.ParametroInvalido, match="5000"):
        p.normalizar("\n".join(f"{i},{i}" for i in range(5001)))
    with pytest.raises(api.ParametroInvalido):
        p.normalizar("1,nan\n2,3")


def test_param_rechaza_definiciones_invalidas():
    with pytest.raises(ValueError):
        api.Param("a", "inventado")
    with pytest.raises(ValueError):
        api.Param("a", "enum", "x")  
    with pytest.raises(ValueError):
        api.Param("a", "int", 50, 1, 10)  


def test_parametro_obligatorio():
    p = api.Param("a", "int")
    with pytest.raises(api.ParametroInvalido, match="obligatorio"):
        p.normalizar(None)



def test_json_invalido_y_no_objeto_dan_400(srv):
    for crudo in (b"{no es json", b"[1,2]", b"3", b'{"n": NaN}', b'{"n": Infinity}', b"\xff\xfe"):
        estado, r, c = http_(srv, "POST", "/api/_prueba_ejemplo", crudo)
        assert estado == 400 and json.loads(c)["error"]["tipo"] == "cuerpo_invalido", crudo


def test_cuerpo_demasiado_grande_da_413(srv):
    estado, _, c = http_(srv, "POST", "/api/_prueba_ejemplo", b" " * (api.LIMITES["max_cuerpo_bytes"] + 1))
    assert estado == 413 and json.loads(c)["error"]["tipo"] == "cuerpo_demasiado_grande"


def test_json_muy_anidado_no_tumba_el_servidor(srv):
    estado, _, _ = http_(srv, "POST", "/api/_prueba_ejemplo", b"[" * 200_000 + b"]" * 200_000)
    assert estado in (400, 413)
    assert post(srv, "_prueba_ejemplo")[0] == 200



def test_404_y_405_en_json(srv):
    estado, r = post(srv, "no_existe")
    assert estado == 404 and r["ok"] is False and r["error"]["tipo"] == "no_encontrado"
    estado, rr, c = http_(srv, "GET", "/api/_prueba_ejemplo")
    assert estado == 405 and rr.getheader("Allow") == "POST" and json.loads(c)["error"]["tipo"] == "metodo_no_permitido"
    estado, rr, c = http_(srv, "POST", "/api/_catalogo", {})
    assert estado == 405 and "GET" in rr.getheader("Allow")
    estado, rr, c = http_(srv, "DELETE", "/api/_prueba_ejemplo")
    assert estado == 405
    estado, _, c = http_(srv, "GET", "/api/inventado")
    assert estado == 404 and json.loads(c)["ok"] is False
    estado, _, _ = http_(srv, "POST", "/index.html", {})
    assert estado == 405



def test_marcador_index_en_raiz_y_rutas_sin_extension(srv):
    for ruta in ("/", "/index.html", "/capitulo/3", "/#/tema1", "/ruta?x=1"):
        estado, r, c = http_(srv, "GET", ruta)
        assert estado == 200 and r.getheader("Content-Type").startswith("text/html; charset=utf-8"), ruta
        assert b"API" in c and b"/api/_catalogo" in c


@pytest.mark.parametrize("ruta,mime", [
    ("/app.js", "application/javascript; charset=utf-8"), ("/m.mjs", "application/javascript; charset=utf-8"),
    ("/estilo.css", "text/css; charset=utf-8"), ("/datos.json", "application/json; charset=utf-8"),
    ("/logo.svg", "image/svg+xml"), ("/fuente.woff2", "font/woff2"), ("/nota.txt", "text/plain; charset=utf-8"),
])
def test_mime_correcto(srv_estatico, ruta, mime):
    estado, r, _ = http_(srv_estatico, "GET", ruta)
    assert estado == 200 and r.getheader("Content-Type").startswith(mime)


def test_estaticos_inexistentes_y_bloqueo_de_escapes(srv_estatico):
    assert http_(srv_estatico, "GET", "/no_existe.js")[0] == 404
    assert http_(srv_estatico, "GET", "/sub/no_existe.css")[0] == 404
    ataques = ["/../secreto.txt", "/%2e%2e/secreto.txt", "/..%2fsecreto.txt", "/a/../../secreto.txt",
               "/..\\secreto.txt", "/%5c..%5csecreto.txt", "//etc/passwd.txt", "/C:/Windows/win.ini",
               "/.oculto", "/%00.js", "/enlace.txt"]
    for ruta in ataques:
        estado, _, c = http_(srv_estatico, "GET", ruta)
        assert b"SECRETO" not in c, ruta
        assert estado in (404, 200) and (estado == 404 or b"indice" in c), ruta
    assert http_(srv_estatico, "GET", "/../secreto.txt")[0] == 404
    assert http_(srv_estatico, "GET", "/enlace.txt")[0] in (404,)



@pytest.mark.parametrize("malicioso", [
    "__import__('os').system('touch {marca}')", "exec('open(\"{marca}\",\"w\")')", "x.__class__.__mro__",
    "eval('1')", "(lambda: 1)()", "x ** 2", "[x for x in range(3)]", "open('{marca}','w')",
    "x; import os", "sqrt(x, x)", "pi", "x if x else 1",
])
def test_expresion_maliciosa_se_rechaza_sin_ejecutarse(srv, tmp_path, malicioso):
    marca = tmp_path / "pwned"
    estado, r = post(srv, "_prueba_ejemplo", {"f": malicioso.format(marca=str(marca).replace("\\", "/"))})
    assert estado == 422 and r["error"]["parametro"] == "f"
    assert not marca.exists()


def test_parser_seguro_acepta_la_gramatica_y_reproduce_a_cadena():
    from simbolicalab.rs import a_cadena, evaluar
    for s in ("a * sqrt(a)", "(x + 1) / (x - 1)", "-2 * x + 3", "2 * exp(-0.2 * t) * sin(6.28 * t)", "neg(x)"):
        e = expresiones.parsear(s)
        assert a_cadena(expresiones.parsear(a_cadena(e))) == a_cadena(e)
    assert evaluar(expresiones.parsear("a * sqrt(a)"), {"a": 4.0}) == 8.0
    assert expresiones.arbol_de(expresiones.parsear("x + 1"))["hijos"][1] == {"tipo": "const", "op": "1", "hijos": []}


def test_parser_respeta_limites_de_tamano():
    with pytest.raises(expresiones.ErrorSintaxis):
        expresiones.parsear("x" + " + x" * 100)  
    with pytest.raises(expresiones.ErrorSintaxis):
        expresiones.parsear("(" * 500 + "x" + ")" * 500, max_nodos=10_000, max_largo=10_000)  
    with pytest.raises(expresiones.ErrorSintaxis):
        expresiones.parsear("1e999")



def test_limpiar_tipos_exoticos():
    _, r = 200, api.llamar("_prueba_serializacion")["datos"]
    assert r["entero_enorme"] == str(2**80) and r["entero_seguro"] == 2**40
    assert r["nan"] is None and r["inf"] is None
    assert r["fraccion"] == {"texto": "1/3", "valor": 1 / 3}
    assert r["conjunto"] == [1, 2, 3] and r["tupla"] == [1, 2] and r["enum"] == "rojo"
    assert r["dataclass"] == {"x": 1.0, "y": 2.0} and r["expr"] == "x + 1"
    assert r["claves"] == {"1": "a", "[1,2]": "b", "x + 1": "c"}
    assert r["frozenset"] == ["a", "b"] and r["complejo"] == {"re": 1.0, "im": 2.0}
    json.dumps(r, allow_nan=False)


def test_limpiar_entero_gigante_y_profundidad():
    assert api.limpiar(10**5000).startswith("≈2^")
    anidado: list = []
    for _ in range(200):
        anidado = [anidado]
    with pytest.raises(ValueError):
        api.limpiar(anidado)


def test_serializacion_por_http_es_json_estricto(srv):
    estado, _, c = http_(srv, "POST", "/api/_prueba_serializacion", {})
    assert estado == 200
    json.loads(c, parse_constant=lambda s: (_ for _ in ()).throw(AssertionError(s)))




def test_error_interno_no_filtra_detalles_y_el_servidor_sigue_vivo(srv):
    estado, r = post(srv, "_prueba_error")
    assert estado == 500 and r["error"]["tipo"] == "error_interno"
    assert "secreto" not in json.dumps(r) and "Traceback" not in json.dumps(r) and "ref." in r["error"]["mensaje"]
    assert post(srv, "_prueba_ejemplo")[0] == 200


def test_valueerror_del_paquete_es_422(srv):
    estado, r = post(srv, "_prueba_valor")
    assert estado == 422 and r["error"]["tipo"] == "entrada_invalida" and "vacío" in r["error"]["mensaje"]


def test_tiempo_limite_da_504_y_el_servidor_sigue_vivo(srv_corto):
    t0 = time.perf_counter()
    estado, r = post(srv_corto, "_prueba_lento", {"segundos": 60})
    dt = time.perf_counter() - t0
    assert estado == 504 and r["error"]["tipo"] == "tiempo_agotado" and "1.5" in r["error"]["mensaje"]
    assert dt < 10
    estado, r = post(srv_corto, "_prueba_lento", {"segundos": 0.05})  
    assert estado == 200 and r["datos"]["dormido"] == 0.05


def test_peticiones_concurrentes(srv):
    resultados = []

    def llamar():
        resultados.append(post(srv, "_prueba_lento", {"segundos": 0.3})[0])

    hilos = [threading.Thread(target=llamar) for _ in range(5)]
    [h.start() for h in hilos]
    [h.join() for h in hilos]
    assert resultados == [200] * 5



def test_azar_es_determinista_con_la_misma_semilla(srv):
    a = post(srv, "_prueba_azar", {"semilla": 7})[1]
    b = post(srv, "_prueba_azar", {"semilla": 7})[1]
    c = post(srv, "_prueba_azar", {"semilla": 8})[1]
    assert a["datos"] == b["datos"] and a["datos"] != c["datos"] and a["parametros"]["semilla"] == 7



def test_datasets_usa_las_funciones_reales(srv):
    _, r = post(srv, "datasets")
    ids = [c["id"] for c in r["datos"]["conjuntos"]]
    assert ids == ["kepler_real", "kepler_sintetico", "oscilador", "contraejemplo_poda", "ley_construida"]
    k = r["datos"]["conjuntos"][0]
    assert k["n"] == 8 and k["nombre_x"] == "a" and k["ley_oculta"] == "a * sqrt(a)"
    real = kepler_real()
    assert [(q["x"], q["y"]) for q in k["puntos"]] == list(zip(real.xs, real.ys))
    assert len(k["curva_ley"]) == 200


def test_datasets_n_y_ruido_se_propagan_y_son_deterministas(srv):
    a = post(srv, "datasets", {"conjunto": "kepler_sintetico", "n": 12, "ruido": 0.1, "semilla": 3})[1]
    b = post(srv, "datasets", {"conjunto": "kepler_sintetico", "n": 12, "ruido": 0.1, "semilla": 3})[1]
    assert a["datos"] == b["datos"] and a["datos"]["conjuntos"][0]["n"] == 12
    assert a["datos"]["conjuntos"][0]["parametros_usados"]["ruido"] == 0.1


def test_datasets_ley_construida_con_expresion_del_usuario(srv):
    _, r = post(srv, "datasets", {"conjunto": "ley_construida", "expresion": "x * x", "n": 5, "x_min": 1, "x_max": 5})
    pts = r["datos"]["conjuntos"][0]["puntos"]
    assert [p["y"] for p in pts] == [1.0, 4.0, 9.0, 16.0, 25.0]
    estado, r = post(srv, "datasets", {"conjunto": "ley_construida", "expresion": "z + 1"})
    assert estado == 422 and r["error"]["parametro"] == "expresion"
    estado, r = post(srv, "datasets", {"conjunto": "ley_construida", "x_min": 5, "x_max": 1})
    assert estado == 422 and r["error"]["parametro"] == "x_max"



def _catalogo_publico():
    return [e.a_dict() for e in api.visibles()]


def _fuera(prm: dict, lado: str):
    """Un valor claramente fuera del rango (en flotantes, +1 podría no cambiar nada, p. ej. 1e18)."""
    ref = prm["maximo"] if lado == "max" else prm["minimo"]
    paso = 1 if prm["tipo"] == "int" or prm.get("elemento") == "int" else max(1.0, abs(ref))
    return ref + paso if lado == "max" else ref - paso


def _casos_fuera_de_rango():
    casos = []
    for e in _catalogo_publico():
        for prm in e["parametros"]:
            numerico = prm["tipo"] in ("int", "float") or (prm["tipo"] == "lista" and prm["elemento"] != "str")
            if not numerico:
                continue
            for lado in ("max", "min"):
                if prm["maximo" if lado == "max" else "minimo"] is None:
                    continue
                v = _fuera(prm, lado)
                casos.append((e["nombre"], prm["nombre"], [v] if prm["tipo"] == "lista" else v))
    return casos


@pytest.mark.parametrize("nombre,parametro,valor", _casos_fuera_de_rango())
def test_todo_parametro_numerico_rechaza_valores_fuera_de_rango(nombre, parametro, valor):
    codigo, r = api.despachar(nombre, {parametro: valor})
    assert codigo == 422 and r["error"]["parametro"] == parametro and parametro in r["error"]["mensaje"]


@pytest.mark.parametrize("nombre", [e["nombre"] for e in _catalogo_publico()])
def test_todo_endpoint_responde_por_http_con_la_envoltura_uniforme(srv, nombre):
    estado, r = post(srv, nombre)
    assert estado == 200 and r["ok"] is True and r["endpoint"] == nombre
    assert set(r) == {"ok", "endpoint", "parametros", "datos", "costo", "tiempo_ms", "advertencias"}
    declarado = api.ENDPOINTS[nombre].cuenta_operaciones
    assert (r["costo"] is not None) == declarado
    if declarado:
        assert isinstance(r["costo"]["operaciones"], int) and sum(r["costo"]["por_categoria"].values()) == r["costo"]["operaciones"]



def test_t1_validaciones_especificas():
    assert api.despachar("t1_oraculo", {"max_tam": 9})[0] == 422
    codigo, r = api.despachar("t1_oraculo", {"unarios": ["sqrt", "tan"]})
    assert codigo == 422 and r["error"]["parametro"] == "unarios"
    codigo, r = api.despachar("t1_turing", {"entrada": "01a"})
    assert codigo == 422 and r["error"]["parametro"] == "entrada"
    codigo, r = api.despachar("t1_mochila_bits", {"pesos": [1, 2], "valores": [1]})
    assert codigo == 422 and r["error"]["parametro"] == "valores"
    codigo, r = api.despachar("t1_asintotica", {"f": "m * 2"})
    assert codigo == 422 and r["error"]["parametro"] == "f"
    codigo, r = api.despachar("t1_oraculo", {"conjunto": "oscilador", "metrica": "relativo"})
    assert codigo == 422 or r["ok"]  


def test_t1_oraculo_costo_incluye_solver_y_referencia():
    r = api.llamar("t1_oraculo")
    d = r["datos"]
    assert d["espacio"]["costo_real"] == d["resultado"]["operaciones"] == d["espacio"]["costo_teorico"]
    assert r["costo"]["operaciones"] >= d["resultado"]["operaciones"] + d["referencia_media"]["operaciones"]
    assert d["resultado"]["formula"] == "a * sqrt(a)" and d["mejora_sobre_media"] > 1000


def test_t1_oraculo_presupuesto_agotado_es_un_resultado_parcial_con_advertencia():
    r = api.llamar("t1_oraculo", {"max_tam": 8, "presupuesto": 20_000})
    assert r["ok"] and r["datos"]["resultado"]["agotado"] and r["advertencias"]
    assert r["datos"]["espacio"]["coincide"] is None and r["costo"]["operaciones"] <= 20_100 + 100


def test_t1_oraculo_con_ruido_es_determinista_y_cambia_con_la_semilla():
    base = {"conjunto": "kepler_sintetico", "ruido": 0.1, "n": 20}
    a = api.llamar("t1_oraculo", {**base, "semilla": 1})["datos"]["resultado"]["error"]
    b = api.llamar("t1_oraculo", {**base, "semilla": 1})["datos"]["resultado"]["error"]
    c = api.llamar("t1_oraculo", {**base, "semilla": 2})["datos"]["resultado"]["error"]
    assert a == b != c


def test_t1_traza_se_acota_y_marca_truncada():
    r = api.llamar("t1_turing", {"entrada": "0" * 20, "max_eventos": 10})["datos"]["traza"]
    assert len(r["eventos"]) == 10 and r["truncada"] is True and r["eventos"][0]["tipo"] == "paso"
    r = api.llamar("t1_turing", {"entrada": "01", "max_eventos": 500})["datos"]["traza"]
    assert r["truncada"] is False and r["total"] == len(r["eventos"])


def test_t1_formas_de_datos_para_graficar():
    o = api.llamar("t1_oraculo")["datos"]
    assert set(o["puntos"][0]) == {"x", "y"} and len(o["resultado"]["curva"]) == 200
    assert set(o["resultado"]["residuos"][0]) == {"x", "y", "observado", "predicho"}
    assert o["resultado"]["arbol"]["op"] == "*" and len(o["resultado"]["arbol"]["hijos"]) == 2
    s = api.llamar("t1_splay")["datos"]["heuristicas"][0]["arbol_final"]
    assert set(s) == {"raiz", "nodos"} and set(s["nodos"][0]) == {"clave", "izq", "der"}
    a = api.llamar("t1_cotas_orden")["datos"]["arbol_de_decision"]["arbol"]
    assert "pregunta" in a and "si" in a and "no" in a


def test_t1_numeros_enormes_llegan_como_texto():
    e = api.llamar("t1_espacio", {"max_tam": 30})["datos"]["filas"][-1]
    assert isinstance(e["formulas"], str) and isinstance(e["costo_operaciones"], str)
    assert isinstance(api.llamar("t1_espacio")["datos"]["filas"][0]["formulas"], int)


def test_t1_peor_caso_de_los_endpoints_mas_caros_cabe_en_el_limite():
    t0 = time.perf_counter()
    r = api.llamar("t1_union_find", {"n": 2000, "consultas": 2000})
    assert r["ok"] and time.perf_counter() - t0 < 10



def test_t2_validaciones_especificas():
    codigo, r = api.despachar("t2_espectro", {"conjunto": "kepler_real"})
    assert codigo == 422 and r["error"]["parametro"] == "conjunto" and "rejilla" in r["error"]["mensaje"]
    codigo, r = api.despachar("t2_alias", {"frecuencia": 5.0, "paso": 0.1})  
    assert codigo == 422 and r["error"]["parametro"] == "frecuencia"
    codigo, r = api.despachar("t2_alias", {"n": 16, "cada": 40})
    assert codigo == 422 and r["error"]["parametro"] == "cada"
    codigo, r = api.despachar("t2_dp_tamano", {"presupuesto": 5_000_000})  
    assert codigo == 422 and r["error"]["parametro"] == "presupuesto"
    codigo, r = api.despachar("t2_mochila", {"pesos": [1, 2], "valores": [1.0]})
    assert codigo == 422 and r["error"]["parametro"] == "valores"
    codigo, r = api.despachar("t2_mochila", {"pesos": [1] * 19, "valores": [1.0] * 19, "podar": False})
    assert codigo == 422 and r["error"]["parametro"] == "podar"
    codigo, r = api.despachar("t2_mochila_terminos", {"K": 40, "n": 64})
    assert codigo == 422 and r["error"]["parametro"] == "K"
    codigo, r = api.despachar("t2_mochila_terminos", {"fuente": "contraejemplo", "W": 4, "exigir_ortogonal": True})
    assert codigo == 422 and r["error"]["parametro"] == "exigir_ortogonal"
    codigo, r = api.despachar("t2_maestro", {"a": 0})
    assert codigo == 422 and r["error"]["parametro"] == "a"


@pytest.mark.parametrize("malicioso", ["__import__('os').system('x')", "a.__class__", "a ** 2", "exec('1')", "b + 1", "sqrt a"])
def test_t2_ajuste_lineal_rechaza_terminos_peligrosos(malicioso):
    codigo, r = api.despachar("t2_ajuste_lineal", {"terminos": ["a", malicioso]})
    assert codigo == 422 and r["error"]["parametro"] == "terminos"


def test_t2_formas_de_datos_para_graficar():
    e = api.llamar("t2_espectro")["datos"]
    assert set(e["espectro"][0]) == {"frecuencia", "amplitud"} and len(e["espectro"]) == e["N"] // 2 + 1
    assert set(e["picos"][0]) >= {"indice", "frecuencia", "magnitud", "frecuencia_refinada", "periodo"}
    assert len(e["terminos_propuestos"]) == 2 and e["terminos_propuestos"][0].startswith("sin(")
    dp = api.llamar("t2_dp_tamano")["datos"]
    assert set(dp["niveles"][0]) >= {"tamano", "generadas", "representantes", "descartadas", "operaciones", "mejor_error"}
    assert set(dp["frente_pareto"][0]) == {"tamano", "formula", "error", "curva"} and len(dp["frente_pareto"][0]["curva"]) == 200
    assert {ev["tipo"] for ev in dp["traza"]["eventos"]} == {"nivel", "mejora"}
    m = api.llamar("t2_matroides")["datos"]
    assert set(m["goloso"]["pasos"][0]) == {"paso", "elemento", "costo", "aceptado"}
    ma = api.llamar("t2_maestro")["datos"]
    assert set(ma["niveles"][0]) == {"nivel", "trabajo", "subproblemas", "tamano"} and len(ma["niveles"]) == 11


def test_t2_dp_costo_real_es_igual_al_predicho_incluso_con_poda():
    for ancho in (None, 5):
        d = api.llamar("t2_dp_tamano", {"ancho": ancho, "verificar_cobertura": False})["datos"]
        assert d["costo"]["coincide"] is True and d["costo"]["real"] == d["costo"]["predicho"]
    assert api.llamar("t2_dp_tamano")["datos"]["costo"]["ahorro"] > 10


def test_t2_busquedas_exactas_costosas_se_omiten_con_advertencia_y_rapido():
    t0 = time.perf_counter()
    r = api.llamar("t2_goloso", {"conjunto": "kepler_sintetico", "n": 200, "k": 6, "max_tam": 4, "presupuesto": 4_000_000})
    assert r["ok"] and r["datos"]["exacto"] is None and any("exacto" in a for a in r["advertencias"])
    r = api.llamar("t2_mochila_terminos", {"K": 6, "n": 256, "W": 200})
    assert r["ok"] and r["datos"]["exacto"] is None and any("exacta" in a for a in r["advertencias"])
    assert time.perf_counter() - t0 < 5


def test_t2_espectro_distingue_presupuesto_agotado_de_otros_fallos():
    r = api.llamar("t2_espectro", {"n": 2000, "cuantos": 2})
    assert r["ok"] and r["datos"]["resultado"]["agotado"] and any("presupuesto" in a for a in r["advertencias"])
    ok = api.llamar("t2_espectro", {"n": 2000, "cuantos": 2, "presupuesto": 10_000_000})
    assert ok["datos"]["resultado"]["agotado"] is False and ok["datos"]["error_relativo_frecuencia"] < 0.01


def test_t2_semilla_cambia_el_resultado_y_es_reproducible():
    base = {"fuente": "armonica", "ruido": 0.3}
    a = api.llamar("t2_mochila_terminos", {**base, "semilla": 1})["datos"]["resultado"]["error"]
    b = api.llamar("t2_mochila_terminos", {**base, "semilla": 1})["datos"]["resultado"]["error"]
    c = api.llamar("t2_mochila_terminos", {**base, "semilla": 2})["datos"]["resultado"]["error"]
    assert a == b != c
    assert api.llamar("t2_multiplicar_fft", {"semilla": 3})["datos"] == api.llamar("t2_multiplicar_fft", {"semilla": 3})["datos"]


def test_t2_garantias_se_etiquetan_con_el_enum_del_paquete(srv):
    estado, r = post(srv, "t2_mochila_terminos", {"metodo": "golosa"})
    res = r["datos"]["resultado"]
    assert estado == 200 and res["garantia"] == "aproximacion" and res["razon"] == 2.0
    estado, r = post(srv, "t2_mochila_terminos", {"metodo": "fptas", "eps": 0.25})
    assert abs(r["datos"]["resultado"]["razon"] - 1 / 0.75) < 1e-12


def test_t2_peores_casos_por_http_caben_en_el_limite(srv):
    t0 = time.perf_counter()
    estado, r = post(srv, "t2_dp_tamano", {"max_tam": 10, "presupuesto": 4_000_000, "conjunto": "kepler_sintetico", "n": 2000, "ancho": 50,
                                           "verificar_cobertura": False})
    assert estado == 200 and r["ok"] and time.perf_counter() - t0 < 15
    estado, r = post(srv, "t2_multiplicar_fft", {"tamanos": [2, 8, 32, 128, 256, 512, 768, 1024], "n_redondeo": 4096})
    assert estado == 200 and time.perf_counter() - t0 < 25



def test_t3_validaciones_especificas():
    casos = [
        ("t3_mitm", {"n": 41, "fuente": "aleatoria"}, "n"), ("t3_mitm", {"p": "x"}, None),
        ("t3_aleatorios", {"p_cruce": 0.8, "p_mutacion": 0.5}, "p_mutacion"), ("t3_aleatorios", {"elitismo": 5, "poblacion": 5}, "elitismo"),
        ("t3_aleatorios", {"T0": 0.1, "Tf": 1.0}, "Tf"), ("t3_aleatorios", {"n_semillas": 30, "presupuesto": 2_000_000}, "presupuesto"),
        ("t3_aleatorios", {"conjunto": "kepler_sintetico", "n": 2000, "max_tam": 6}, "max_tam"),
        ("t3_curva_exito", {"presupuestos": [100_000, 2_000_000], "n_semillas": 30}, "presupuestos"),
        ("t3_monte_carlo", {"e1": "sqrt(x)", "e2": "x"}, "e1"), ("t3_monte_carlo", {"p": "7"}, "p"),
        ("t3_bb", {"k": 5, "max_tam": 1}, "k"), ("t3_baterias", {"ids": ["no_existe"]}, "ids"),
        ("t3_reduccion", {"objetivo": 0}, "objetivo"), ("t3_reduccion", {"pesos": [0, 2]}, "pesos"),
        ("t3_afirmaciones", {"estado": "inventado"}, "estado"), ("t3_mapa", {"garantia": "magica"}, "garantia"),
    ]
    for nombre, cuerpo, parametro in casos:
        codigo, r = api.despachar(nombre, cuerpo)
        assert codigo == 422, (nombre, cuerpo, r)
        if parametro:
            assert r["error"]["parametro"] == parametro and parametro in r["error"]["mensaje"], (nombre, cuerpo, r)


def test_endpoints_heuristicos_estan_marcados_y_rotulados_sin_garantia():
    marcados = sorted(e["nombre"] for e in _catalogo_publico() if e["heuristico"])
    assert marcados == ["t2_espectro", "t2_goloso", "t2_seleccion_modelo", "t3_aleatorios", "t3_curva_exito"]
    for nombre in marcados:
        d = api.llamar(nombre)["datos"]
        assert d["garantia"] == "sin_garantia" and d["aviso"].lower().startswith("heurística"), nombre
    assert all(e["aviso"] for e in _catalogo_publico() if e["heuristico"])
    assert all(e["aviso"] is None for e in _catalogo_publico() if not e["heuristico"])
    assert "aviso" not in api.llamar("t2_dp_tamano")["datos"] and "aviso" not in api.llamar("t3_bb")["datos"]


def test_el_mapa_de_garantias_coincide_con_los_endpoints_heuristicos():
    sin = set(api.llamar("t3_mapa")["datos"]["heuristicos"])
    assert {"greedy", "espectral", "recocido", "genetico", "aleatorio"} <= sin
    assert not ({"bb", "dp", "fuerza_bruta", "mochila_dp", "mochila_fptas", "mochila_golosa"} & sin)


def test_t3_afirmaciones_filtra_por_estado():
    pub = api.llamar("t3_afirmaciones", {"estado": "publicada"})["datos"]["afirmaciones"]
    assert len(pub) == 2 and all(a["es_hecho"] and a["estado"] == "publicada" for a in pub)
    man = api.llamar("t3_afirmaciones", {"estado": "manuscrito"})["datos"]["afirmaciones"]
    assert len(man) == 1 and not man[0]["es_hecho"] and man[0]["etiqueta"]


def test_t3_formas_de_datos_para_graficar():
    a = api.llamar("t3_aleatorios")["datos"]
    assert len(a["convergencia"]) == 10 and all(len(p) == 2 for p in a["convergencia"][0]) and len(a["semillas"]) == 10
    assert set(a["corridas"][0]) == {"semilla", "error", "tamano", "operaciones", "exito", "ops_hasta_exito", "agotado"}
    c = api.llamar("t3_curva_exito")["datos"]
    assert [q["presupuesto"] for q in c["curva"]] == [5000, 10000, 20000, 50000] and len(c["curva"][0]["intervalo_wilson"]) == 2
    r = api.llamar("t3_reduccion")["datos"]
    assert r["rs"]["formula"] == "(x1 + x1) + x2" and r["rs"]["arbol"]["op"] == "+" and len(r["rs"]["arbol"]["hijos"]) == 2
    assert r["rs"]["funcion"]["m"] == [2, 1] and r["rs"]["funcion"]["c"] == {"texto": "0", "valor": 0.0}
    dcs = api.llamar("t3_decision")["datos"]
    assert set(dcs["tamano_minimo"]["binaria"]["consultas"][0]) == {"s", "existe"} and dcs["verificacion"]["arbol"]["hijos"]
    m = api.llamar("t3_mapa")["datos"]
    assert set(m["metodos"][0]) >= {"id", "garantia", "si_se_agota", "razon"} and set(m["problemas"][0]) >= {"problema", "lograda", "posible", "justa"}


def test_t3_bb_distingue_exacto_y_certificado_con_el_enum_del_paquete():
    d = api.llamar("t3_bb")["datos"]["bb"]
    assert d["garantia"] == "exacto" and d["optimo_probado"] and d["descripcion_garantia"].startswith("devuelve el óptimo")
    corto = api.llamar("t3_bb", {"max_tam": 4, "arranque": "ninguno", "comparar_fuerza_bruta": False, "presupuesto": 200_000})
    assert corto["ok"] and corto["datos"]["bb"]["garantia"] == "certificado" and corto["datos"]["formula"] is not None


def test_t3_aleatorios_respeta_el_tope_de_trabajo_y_el_optimo_de_referencia_se_mide():
    r = api.llamar("t3_aleatorios", {"n_semillas": 2, "presupuesto": 5000})
    assert r["ok"] and r["costo"]["operaciones"] > r["datos"]["resumen"]["ops_medianas"] * 2  
    assert r["datos"]["optimo"]["formula"] == "a * sqrt(a)"


def test_t3_peores_casos_por_http_caben_en_el_limite(srv):
    t0 = time.perf_counter()
    estado, r = post(srv, "t3_aleatorios", {"solver": "genetico", "poblacion": 200, "generaciones": 200, "n_semillas": 6, "presupuesto": 2_000_000})
    assert estado == 200 and r["ok"] and time.perf_counter() - t0 < 12
    estado, r = post(srv, "t3_mitm", {"fuente": "aleatoria", "n": 40, "bits": 30, "presupuesto": 60_000_000, "instancia": "no"})
    assert estado == 200 and r["datos"]["consistente"] and time.perf_counter() - t0 < 20
    estado, r = post(srv, "t3_reduccion", {"pesos": [1, 1, 1, 1, 1], "objetivo": 500, "presupuesto": 1_000_000})
    assert estado == 422 and r["error"]["tipo"] == "presupuesto_agotado"



def test_libre_validaciones_especificas():
    casos = [
        ({"solver": "inventado"}, "solver"), ({"conjunto": "personalizado"}, "puntos"), ({"conjunto": "personalizado", "puntos": "1,2"}, "puntos"),
        ({"conjunto": "personalizado", "puntos": [[i, i] for i in range(5001)]}, "puntos"),
        ({"conjunto": "personalizado", "puntos": "x,y\n1,2\n3,abc\n4,5"}, "puntos"),
        ({"conjunto": "personalizado", "puntos": [[0, 1], [1, 2], [2, 3], [3, 4]], "reservar": 0.5}, "reservar"),
        ({"expresion": "z + 1"}, "expresion"), ({"expresion": "__import__('os').system('x')"}, "expresion"), ({"x_min": 5, "x_max": 1}, "x_max"),
        ({"reservar": 0.9}, "reservar"), ({"extrapolar": 3}, "extrapolar"), ({"presupuesto": 10**9}, "presupuesto"),
    ]
    for cuerpo, parametro in casos:
        codigo, r = api.despachar("libre_resolver", cuerpo)
        assert codigo == 422 and r["error"]["parametro"] == parametro, (cuerpo, r)


def test_libre_formas_de_datos_y_costo_consistente():
    r = api.llamar("libre_resolver", {"reservar": 0.2, "extrapolar": 0.5})
    d = r["datos"]
    assert set(d["puntos"][0]) == {"x", "y"} and len(d["puntos"]) == 24 and len(d["puntos_prueba"]) == 6 and d["conjunto"]["puntos_ajuste"] == 24
    assert d["curva"][-1]["x"] > max(p["x"] for p in d["puntos_prueba"]) and len(d["ley"]["curva"]) == 200
    assert set(d["residuos"][0]) == {"x", "y", "observado", "predicho"} and d["resultado"]["arbol"]["op"] in "+-*/"
    assert r["costo"]["operaciones"] == d["resultado"]["operaciones"]  


def test_libre_cualquier_solver_del_catalogo_responde_y_etiqueta_su_garantia():
    mapa = {m["id"]: m["garantia"] for m in api.llamar("t3_mapa")["datos"]["metodos"]}
    for s in ("media", "fuerza_bruta", "dp", "greedy", "combinado", "bb", "recocido", "genetico", "aleatorio"):
        r = api.llamar("libre_resolver", {"solver": s})
        assert r["ok"] and r["datos"]["garantia"] == mapa[s] and r["datos"]["heuristico"] == (mapa[s] == "sin_garantia"), s
        assert ("aviso" in r["datos"]) == r["datos"]["heuristico"]


def test_libre_semillas_dataset_y_busqueda_son_independientes_y_reproducibles():
    base = {"solver": "recocido", "max_tam": 6, "pasos": 300, "presupuesto": 30_000}
    a = api.llamar("libre_resolver", {**base, "semilla_busqueda": 1})["datos"]["resultado"]
    b = api.llamar("libre_resolver", {**base, "semilla_busqueda": 1})["datos"]["resultado"]
    d1 = api.llamar("libre_resolver", {**base, "semilla": 1})["datos"]["puntos"]
    d2 = api.llamar("libre_resolver", {**base, "semilla": 2})["datos"]["puntos"]
    assert a == b and d1 != d2
    assert api.llamar("libre_resolver", {**base, "semilla": 5})["parametros"]["semilla"] == 5


def test_capstone_validaciones_y_forma():
    for cuerpo, parametro in [({"benchmarks": ["inexistente"]}, "benchmarks"), ({"solvers": ["magia"]}, "solvers"), ({"presupuesto_total": 10**9}, "presupuesto_total"),
                              ({"curvas_de": "kepler_real", "benchmarks": ["oscilador"]}, "curvas_de"), ({"tolerancia": 2}, "tolerancia")]:
        codigo, r = api.despachar("capstone_comparar", cuerpo)
        assert codigo == 422 and r["error"]["parametro"] == parametro, (cuerpo, r)
    r = api.llamar("capstone_comparar", {"benchmarks": ["oscilador", "kepler_real"], "solvers": ["media", "dp", "espectral"]})
    d = r["datos"]
    assert [b["nombre"] for b in d["benchmarks"]] == ["oscilador", "kepler_real"] and d["matriz"]["solvers"] == ["media", "dp", "espectral"]
    assert len(d["filas"]) == 6 and set(d["filas"][0]) >= {"benchmark", "solver", "formula", "error_relativo", "error_prueba_relativo", "operaciones", "garantia"}
    assert d["benchmarks"][1]["n_prueba"] is None and d["benchmarks"][0]["n_prueba"] == 128 and len(d["benchmarks"][0]["puntos_prueba"]) == 128


def test_capstone_costo_de_la_envoltura_es_la_suma_de_las_operaciones_de_cada_solver():
    r = api.llamar("capstone_comparar")
    assert r["costo"]["operaciones"] == sum(f["operaciones"] for f in r["datos"]["filas"])
    assert sum(r["costo"]["por_categoria"].values()) == r["costo"]["operaciones"]


def test_capstone_semilla_solo_cambia_a_los_solvers_aleatorios():
    a = api.llamar("capstone_comparar", {"semilla": 1})["datos"]["filas"]
    b = api.llamar("capstone_comparar", {"semilla": 2})["datos"]["filas"]
    distintos = {x["solver"] for x, y in zip(a, b) if x != y}
    assert distintos and distintos <= {"recocido", "genetico", "aleatorio"}
    assert api.llamar("capstone_comparar", {"semilla": 1})["datos"]["filas"] == a


def test_capstone_peor_caso_por_http_corta_con_422_dentro_del_limite(srv):
    t0 = time.perf_counter()
    estado, r = post(srv, "capstone_comparar", {"max_tam": 6, "presupuesto": 4_000_000, "presupuesto_total": 24_000_000, "pasos": 20000,
                                                "poblacion": 100, "generaciones": 100})
    assert estado == 422 and r["error"]["tipo"] == "presupuesto_agotado" and time.perf_counter() - t0 < 19
    estado, r = post(srv, "capstone_comparar")
    assert estado == 200 and r["datos"]["ganadores"]["fuera_de_muestra"]["dos_terminos"] == "bb"



def _api_md() -> str:
    from pathlib import Path
    import simbolicalab.web as w
    return (Path(w.__file__).parent / "API.md").read_text(encoding="utf-8")


def test_api_md_cubre_todo_el_catalogo():
    texto = _api_md()
    visibles = api.visibles()
    assert f"los {len(visibles)} endpoints" in texto  
    from simbolicalab.web.generar_api import GRUPOS
    en_grupos = {q.nombre for _, g in GRUPOS for q in g}
    for e in visibles:
        assert f'<a id="{e.nombre}"></a>' in texto and f"`POST /api/{e.nombre}`" in texto, e.nombre
        seccion = texto[texto.index(f'<a id="{e.nombre}"></a>'):]
        seccion = seccion[:seccion.find('<a id="', 10) if seccion.find('<a id="', 10) > 0 else len(seccion)]
        for q in e.parametros:
            assert f"`{q.nombre}`" in seccion or q.nombre in en_grupos, (e.nombre, q.nombre)
        assert "**Forma de `datos`**" in seccion and "**Ejemplo real**" in seccion and "**Visualización sugerida:**" in seccion
        assert "**Costo típico con los parámetros por defecto:**" in seccion and "**Parámetros**" in seccion
    for pre in api.PRESETS:
        assert f"`{pre['id']}`" in texto
    for n in (e.nombre for e in visibles if e.heuristico):
        assert n in texto[texto.index("## 5. Endpoints heurísticos"):texto.index("## 6. Referencia por endpoint")]


def test_api_md_no_contiene_numeros_a_mano_en_la_envoltura_ni_trazas_de_error():
    texto = _api_md()
    assert "Traceback" not in texto and "{ejemplo_" not in texto and "{limites}" not in texto and "{tabla_presets}" not in texto
    assert "El parámetro 'n' debe estar entre 2 y 2000 (se recibió 99999)." in texto 
    for codigo in ("400", "404", "405", "413", "422", "500", "503", "504"):
        assert f"| {codigo} |" in texto


def test_generador_esquema_y_formas_con_nombre():
    from simbolicalab.web.generar_api import esquema
    assert esquema({"x": 1, "y": 2.5, "ok": True, "n": None, "t": "a"}) == ["{x: int, y: num, ok: bool, n: null, t: texto}"]
    assert esquema([{"x": 1.0, "y": 2.0}] * 5) == ["Serie × 5"]
    assert esquema({"tipo": "op", "op": "+", "hijos": []}) == ["ArbolFormula"]
    assert esquema({"eventos": [], "truncada": False, "total": 0}) == ["Traza"]
    assert esquema([[1, 2.5]] * 4) == ["[[int, num]] × 4"]
    fusion = esquema([{"a": None, "b": 1}, {"a": 3, "b": 2}])  
    assert "a: int" in " ".join(fusion)
    mapa = esquema({"uno": {"v": 1}, "dos": {"v": 2}, "tres": {"v": 3}})
    assert mapa[0].startswith("{ <clave>: ... }") and "3 claves: uno, dos, tres" in mapa[0]


def test_generador_exige_sugerencia_de_visualizacion_para_cada_endpoint():
    from simbolicalab.web.generar_api import NOTAS, VISUALIZACION
    nombres = {e.nombre for e in api.visibles()}
    assert nombres == set(VISUALIZACION) and set(NOTAS) <= nombres



def test_autotest_marca_falla_y_devuelve_codigo_distinto_de_cero(capsys):
    from simbolicalab.web import autotest
    api.COMPROBACIONES.append(api.Comprobacion("datasets", "propiedad que falla a propósito", lambda resp: False))
    api.COMPROBACIONES.append(api.Comprobacion("datasets", "propiedad que lanza una excepción", lambda resp: 1 / 0))
    try:
        codigo = autotest.main(["--solo", "datasets"])
    finally:
        api.COMPROBACIONES[:] = [c for c in api.COMPROBACIONES if "a propósito" not in c.descripcion and "lanza una excepción" not in c.descripcion]
    salida = capsys.readouterr().out
    assert codigo == 1 and salida.count("FALLA") == 2 and "ZeroDivisionError" in salida and "2 FALLOS" in salida and "TODO CORRECTO" not in salida


def test_autotest_marca_los_endpoints_lentos_y_pasa_con_todo_en_orden(capsys):
    from simbolicalab.web import autotest
    codigo = autotest.main(["--solo", "t1_hardware", "--solo", "t3_mapa", "--lento", "0"])
    salida = capsys.readouterr().out
    resumen = next(l for l in salida.splitlines() if l.startswith("Endpoints que pasan de 0 s:"))
    assert codigo == 0 and "TODO CORRECTO" in salida and "t1_hardware" in resumen and "t3_mapa" in resumen and salida.count("<-- LENTO") >= 4


def test_autotest_exige_al_menos_una_propiedad_por_endpoint():
    sin = [e.nombre for e in api.visibles() if not [c for c in api.COMPROBACIONES if c.endpoint == e.nombre]]
    assert sin == []


def test_autotest_en_proceso_pasa():
    from simbolicalab.web import autotest
    assert autotest.main([]) == 0
    