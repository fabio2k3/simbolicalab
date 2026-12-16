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


def _llamador_local() -> Callable[[str, dict], dict]:
    return lambda nombre, params: api.llamar(nombre, params)


def _llamador_http(base: str) -> Callable[[str, dict], dict]:
    def llamar(nombre: str, params: dict) -> dict:
        req = urllib.request.Request(f"{base}/api/{nombre}", data=json.dumps(params).encode(),
                                     headers={"Content-Type": "application/json"}, method="POST")
        
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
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
    if costo is not None and not (isinstance(costo.get("operaciones"), int) and isinstance(costo.get("por_categoria"), dict)):
        return "costo mal formado"
    if (costo is not None) != bool(ep["cuenta_operaciones"]):
        return f"cuenta_operaciones={ep['cuenta_operaciones']} pero costo={'presente' if costo else 'null'}"
    return None


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    servidor = None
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
    fallos, tiempos = 0, []

    def linea(ok: bool, nombre: str, texto: str) -> None:
        nonlocal fallos
        fallos += 0 if ok else 1
        print(f"{'OK   ' if ok else 'FALLA'}  {nombre:<26} {texto}")

    try:
        for ep in catalogo["endpoints"]:
            nombre = ep["nombre"]
            t0 = time.perf_counter()
            resp = llamar(nombre, {})
            dt = time.perf_counter() - t0
            tiempos.append((nombre, dt))
            motivo = verificar_envoltura(ep, resp)
            linea(motivo is None, nombre, f"envoltura uniforme{'' if motivo is None else ': ' + motivo}  [{dt:.2f} s]")
            
            if motivo is not None:
                continue

            if any(p["nombre"] in ("semilla", "semilla_busqueda") for p in ep["parametros"]):
                otra = llamar(nombre, {})
                igual = otra["datos"] == resp["datos"] and otra["costo"] == resp["costo"]
                linea(igual, nombre, "determinista con la misma semilla")
                
            for c in (c for c in api.COMPROBACIONES if c.endpoint == nombre):
                try:
                    r: Any = c.funcion(resp)
                    ok, extra = (r is not False), ""
                except Exception as e:  
                    ok, extra = False, f" ({type(e).__name__}: {e})"
                linea(ok, nombre, c.descripcion + extra)

        huerfanos = {c.endpoint for c in api.COMPROBACIONES} - {e["nombre"] for e in catalogo["endpoints"]}
        linea(not huerfanos, "(catálogo)", f"comprobaciones sin endpoint: {sorted(huerfanos) or 'ninguna'}")
    finally:
        if servidor is not None:
            servidor.cerrar()

    print("\nTiempo por endpoint con parámetros por defecto:")
    for nombre, dt in sorted(tiempos, key=lambda t: -t[1])[:12]:
        print(f"  {nombre:<26} {dt:6.2f} s{'   <-- LENTO (> 5 s)' if dt > LENTO_S else ''}")
    lentos = [n for n, dt in tiempos if dt > LENTO_S]
    
    if lentos:
        print(f"Endpoints que pasan de {LENTO_S:g} s: {', '.join(lentos)}")
    print(f"\n{len(catalogo['endpoints'])} endpoints, {fallos} fallos.")
    print("TODO CORRECTO" if fallos == 0 else f"{fallos} FALLOS")
    return 0 if fallos == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
