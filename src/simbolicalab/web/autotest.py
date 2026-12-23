from __future__ import annotations

import time
import json
import sys
import urllib.request
from typing import Any, Callable

from . import endpoints  
from . import nucleo_api as api

LENTO_S = 5.0
CLAVES_OK = {"ok", "endpoint", "parametros", "datos", "costo", "tiempo_ms", "advertencias"}


@api.comprobacion("t2_flujo", "modo red: la red clásica da flujo 23 y una fuente igual al sumidero responde 422")
def _c_flujo_red(r: dict) -> bool:
    d = api.llamar("t2_flujo", {"modo": "red"})["datos"]
    mala = api.llamar("t2_flujo", {"modo": "red", "sumidero": 0})
    return (d["flujo_maximo"] == d["corte"]["capacidad"] == 23 and d["fuerza_bruta"]["coincide"]
            and mala["ok"] is False and mala["error"]["parametro"] == "sumidero")


def _llamador_local() -> Callable[[str, dict], dict]:
    return lambda nombre, params: api.llamar(nombre, params)


def _llamador_http(base: str) -> Callable[[str, dict], dict]:
    def llamar(nombre: str, params: dict) -> dict:
        req = urllib.request.Request(f"{base}/api/{nombre}", data=json.dumps(params).encode(),
                                     headers={"Content-Type": "application/json"}, method="POST")
        
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            return json.loads(e.read())
    return llamar


def verificar_envoltura(ep: dict, resp: dict) -> str | None:
    if not resp.get("ok"):
        e = resp.get("error", {})
        return f"respondió error {e.get('tipo')}: {e.get('mensaje')}"
    
    if set(resp) != CLAVES_OK:
        return f"claves {sorted(resp)} != {sorted(CLAVES_OK)}"
    
    if resp["endpoint"] != ep["nombre"] or not isinstance(resp["datos"], dict):
        return "endpoint/datos incorrectos"
    
    if not isinstance(resp["parametros"], dict) or set(resp["parametros"]) != {p["nombre"] for p in ep["parametros"]}:
        return "parametros no coincide con el catálogo"
    
    if not isinstance(resp["advertencias"], list) or not isinstance(resp["tiempo_ms"], (int, float)):
        return "advertencias/tiempo_ms con tipo incorrecto"
    
    costo = resp["costo"]
    if costo is not None and not (isinstance(costo.get("operaciones"), int) and isinstance(costo.get("por_categoria"), dict)
                                  and sum(costo["por_categoria"].values()) == costo["operaciones"]):
        return "costo mal formado"
    if (costo is not None) != bool(ep["cuenta_operaciones"]):
        return f"cuenta_operaciones={ep['cuenta_operaciones']} pero costo={'presente' if costo else 'null'}"
    return None


def verificar_catalogo(catalogo: dict) -> str | None:
    nombres = [e["nombre"] for e in catalogo["endpoints"]]
    if len(set(nombres)) != len(nombres):
        return "nombres de endpoint repetidos"
    for e in catalogo["endpoints"]:
        real = api.ENDPOINTS[e["nombre"]]
        for q in real.parametros:
            if q.tipo not in api.TIPOS:
                return f"{e['nombre']}.{q.nombre}: tipo {q.tipo!r} inválido"
            if q.defecto is not None or q.opcional:
                try:
                    q.normalizar(None)
                except api.ParametroInvalido as err:
                    return f"{e['nombre']}.{q.nombre}: defecto inválido ({err.mensaje})"
            if q.minimo is not None and q.maximo is not None and q.minimo > q.maximo:
                return f"{e['nombre']}.{q.nombre}: rango vacío"
    
    definiciones = {q.nombre: q for q in api.ENDPOINTS["libre_resolver"].parametros}
    for pre in catalogo["presets"]:
        for k, v in pre["parametros"].items():
            if k not in definiciones:
                return f"preset {pre['id']}: parámetro desconocido {k}"
            try:
                definiciones[k].normalizar(v)
            except api.ParametroInvalido as err:
                return f"preset {pre['id']}: {err.mensaje}"
    return None


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    lento = LENTO_S
    solo: list[str] = []
    if "--lento" in argv:
        i = argv.index("--lento")
        lento = float(argv[i + 1])
        del argv[i:i + 2]
    
    while "--solo" in argv:
        i = argv.index("--solo")
        solo.append(argv[i + 1])
        del argv[i:i + 2]
    
    servidor = None
    t_total = time.perf_counter()
    if "--http" in argv:
        import threading

        from .servidor import crear_servidor
        servidor = crear_servidor("127.0.0.1", 0, limite_s=60.0, trabajadores=2)
        threading.Thread(target=servidor.serve_forever, daemon=True).start()
        llamar = _llamador_http(f"http://127.0.0.1:{servidor.server_address[1]}")
        print(f"(modo HTTP: servidor real en el puerto {servidor.server_address[1]})")
    else:
        llamar = _llamador_local()

    catalogo = api.catalogo()
    seleccion = [e for e in catalogo["endpoints"] if not solo or e["nombre"] in solo]
    fallos, comprobaciones, tiempos = 0, 0, []

    def linea(ok: bool, nombre: str, texto: str) -> None:
        nonlocal fallos
        fallos += 0 if ok else 1
        print(f"{'OK   ' if ok else 'FALLA'}  {nombre:<24} {texto}", flush=True)

    try:
        motivo = verificar_catalogo(catalogo)
        linea(motivo is None, "(catálogo)", f"{len(catalogo['endpoints'])} endpoints, {len(catalogo['presets'])} presets; tipos, defectos, rangos y presets válidos"
              + ("" if motivo is None else f": {motivo}"))
        for ep in seleccion:
            nombre = ep["nombre"]
            t0 = time.perf_counter()
            resp = llamar(nombre, {})
            dt = time.perf_counter() - t0
            tiempos.append((nombre, dt))
            marca = f"  <-- LENTO (> {lento:g} s)" if dt > lento else ""
            motivo = verificar_envoltura(ep, resp)
            linea(motivo is None, nombre, f"envoltura uniforme{'' if motivo is None else ': ' + motivo}  [{dt:.2f} s]{marca}")            
            if motivo is not None:
                continue
            
            if ep["heuristico"]:
                d = resp["datos"]
                linea(d.get("garantia") == "sin_garantia" and bool(d.get("aviso")), nombre, "heurístico: declara garantia=sin_garantia y aviso")
            
            if any(p["nombre"] in ("semilla", "semilla_busqueda") for p in ep["parametros"]):
                otra = llamar(nombre, {})
                igual = otra["datos"] == resp["datos"] and otra["costo"] == resp["costo"]
                linea(igual, nombre, "determinista con la misma semilla")
            propias = [c for c in api.COMPROBACIONES if c.endpoint == nombre]
            linea(bool(propias), nombre, f"tiene {len(propias)} propiedad(es) esencial(es) declarada(s)")
            for c in propias:
                comprobaciones += 1
                t1 = time.perf_counter()
                try:
                    ok, extra = (c.funcion(resp) is not False), ""
                except Exception as e:  # noqa: BLE001
                    ok, extra = False, f" ({type(e).__name__}: {e})"
                linea(ok, nombre, f"{c.descripcion}{extra}  [{time.perf_counter() - t1:.2f} s]")
        
        if not solo:
            huerfanos = {c.endpoint for c in api.COMPROBACIONES} - {e["nombre"] for e in catalogo["endpoints"]}
            linea(not huerfanos, "(catálogo)", f"comprobaciones sin endpoint: {sorted(huerfanos) or 'ninguna'}")
    
    finally:
        if servidor is not None:
            servidor.cerrar()

    print(f"\nTiempo por endpoint con parámetros por defecto (de mayor a menor; límite de marca: {lento:g} s):")
    for nombre, dt in sorted(tiempos, key=lambda t: -t[1]):
        print(f"  {nombre:<24} {dt:7.2f} s{'   <-- LENTO' if dt > lento else ''}")
    
    lentos = [n for n, dt in tiempos if dt > lento]
    print(f"Endpoints que pasan de {lento:g} s: {', '.join(lentos) if lentos else 'ninguno'}")
    print(f"\n{len(seleccion)} endpoints, {comprobaciones} propiedades esenciales, {fallos} fallos, {time.perf_counter() - t_total:.1f} s en total.")
    print("TODO CORRECTO" if fallos == 0 else f"{fallos} FALLOS")
    return 0 if fallos == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
