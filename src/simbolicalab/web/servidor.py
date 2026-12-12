from __future__ import annotations

import json
import logging
import queue
import time
import multiprocessing
import signal
import threading
from pathlib import Path
from urllib.parse import unquote, urlsplit
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import nucleo_api as api

log = logging.getLogger("simbolicalab.web")

ESTATICO = Path(__file__).resolve().parent / "static"
LIMITE_TIEMPO_DEFECTO = 20.0
TRABAJADORES_DEFECTO = 2

MIMES = {
    ".html": "text/html; charset=utf-8", ".htm": "text/html; charset=utf-8",
    ".js": "application/javascript; charset=utf-8", ".mjs": "application/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8", ".json": "application/json; charset=utf-8",
    ".map": "application/json; charset=utf-8", ".txt": "text/plain; charset=utf-8",
    ".csv": "text/csv; charset=utf-8", ".md": "text/markdown; charset=utf-8",
    ".svg": "image/svg+xml; charset=utf-8", ".png": "image/png", ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg", ".gif": "image/gif", ".webp": "image/webp", ".ico": "image/x-icon",
    ".woff": "font/woff", ".woff2": "font/woff2", ".ttf": "font/ttf", ".otf": "font/otf",
    ".wasm": "application/wasm", ".xml": "application/xml; charset=utf-8",
}


def tipo_mime(ruta: Path) -> str:
    return MIMES.get(ruta.suffix.lower(), "application/octet-stream")


def _bucle_worker(conn) -> None:  
    try:
        signal.signal(signal.SIGINT, signal.SIG_IGN)  
    except (ValueError, OSError):
        pass
    from . import endpoints  
    conn.send_bytes(b"listo")
    while True:
        try:
            msg = conn.recv_bytes()
        except (EOFError, OSError):
            return
        peticion = json.loads(msg)
        codigo, cuerpo = api.despachar_bytes(peticion["nombre"], peticion["cuerpo"])
        conn.send_bytes(str(codigo).encode("ascii") + b"\n" + cuerpo)



class _Worker:
    __slots__ = ("proceso", "conn")

    def __init__(self, proceso, conn) -> None:
        self.proceso, self.conn = proceso, conn



class Pool:
    def __init__(self, tamano: int = TRABAJADORES_DEFECTO, limite_s: float = LIMITE_TIEMPO_DEFECTO) -> None:
        self.tamano, self.limite_s = max(1, tamano), limite_s
        self._ctx = multiprocessing.get_context("spawn")
        self._libres: queue.Queue[_Worker] = queue.Queue()
        self._todos: set[_Worker] = set()
        self._cerrado = False
        self._lock = threading.Lock()

    def iniciar(self) -> None:
        for _ in range(self.tamano):
            self._reponer_async()

    def _crear(self) -> _Worker | None:
        padre, hijo = self._ctx.Pipe()
        proc = self._ctx.Process(target=_bucle_worker, args=(hijo,), daemon=True)
        proc.start()
        hijo.close()
        try:
            if padre.poll(60) and padre.recv_bytes() == b"listo":
                return _Worker(proc, padre)
        except (EOFError, OSError):
            pass
        proc.terminate()
        padre.close()
        return None

    def _reponer(self) -> None:
        while not self._cerrado:
            try:
                w = self._crear()
            except Exception:
                log.exception("no se pudo crear un proceso de cálculo; reintento en 1 s")
                w = None
            if w is not None:
                with self._lock:
                    if self._cerrado:
                        self._matar(w)
                        return
                    self._todos.add(w)
                self._libres.put(w)
                return
            time.sleep(1.0)

    def _reponer_async(self) -> None:
        threading.Thread(target=self._reponer, daemon=True).start()

    def _matar(self, w: _Worker) -> None:
        with self._lock:
            self._todos.discard(w)
        try:
            w.proceso.terminate()
            w.proceso.join(2)
            if w.proceso.is_alive():
                w.proceso.kill()
                w.proceso.join(2)
        except Exception:
            pass
        try:
            w.conn.close()
        except Exception:
            pass

    def ejecutar(self, nombre: str, cuerpo: dict) -> tuple[int, bytes]:
        try:
            w = self._libres.get(timeout=self.limite_s)
        except queue.Empty:
            raise api.ServidorOcupado("El servidor está ocupado con otros cálculos; reintenta en unos segundos.") from None
        devolver = True
        try:
            w.conn.send_bytes(json.dumps({"nombre": nombre, "cuerpo": cuerpo}).encode("utf-8"))
            if not w.conn.poll(self.limite_s):
                devolver = False
                self._matar(w)
                raise api.TiempoAgotado(
                    f"El cálculo superó el límite de {self.limite_s:g} s y fue cancelado. "
                    "Reduce 'presupuesto', el tamaño máximo o el número de semillas/repeticiones.")
            crudo = w.conn.recv_bytes()
        except (EOFError, OSError):
            devolver = False
            self._matar(w)
            raise api.ErrorApi("El proceso de cálculo terminó inesperadamente; reintenta.",
                               tipo="worker_caido", http=500) from None
        finally:
            if devolver:
                self._libres.put(w)
            elif not self._cerrado:
                self._reponer_async()
        codigo, _, cuerpo_json = crudo.partition(b"\n")
        return int(codigo), cuerpo_json

    def cerrar(self) -> None:
        self._cerrado = True
        with self._lock:
            workers = list(self._todos)
        for w in workers:
            self._matar(w)



class ServidorApi(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, direccion, manejador, *, pool: Pool, estatico: Path, limite_s: float) -> None:
        super().__init__(direccion, manejador)
        self.pool, self.estatico, self.limite_s = pool, estatico.resolve(), limite_s

    def cerrar(self) -> None:
        self.shutdown()
        self.server_close()
        self.pool.cerrar()


def _json_error(e: api.ErrorApi) -> bytes:
    return api.a_json(e.a_dict())


class Manejador(BaseHTTPRequestHandler):
    server_version = "SimbolicaLab"
    protocol_version = "HTTP/1.1"
    timeout = 30  

    def log_message(self, *args) -> None:  
        pass

    def _enviar(self, codigo: int, cuerpo: bytes, tipo: str, extra: dict[str, str] | None = None, cache: str = "no-store") -> None:
        self._codigo = codigo
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(cuerpo)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", cache)
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        if self.close_connection:
            self.send_header("Connection", "close")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(cuerpo)

    def _enviar_error(self, e: api.ErrorApi, extra: dict[str, str] | None = None) -> None:
        self._enviar(e.http, _json_error(e), "application/json; charset=utf-8", extra)

    def _atender(self, fn) -> None:
        t0 = time.perf_counter()
        self._codigo = 0
        try:
            fn()
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            self.close_connection = True
        except api.ErrorApi as e:
            self.close_connection = True
            self._enviar_error(e)
        except Exception:
            log.exception("error no controlado en %s %s", self.command, self.path)
            self.close_connection = True
            try:
                self._enviar_error(api.ErrorApi("Error interno del servidor."))
            except Exception:
                pass
        finally:
            log.info("%s %s %d %.0f ms", self.command, self.path, self._codigo, (time.perf_counter() - t0) * 1000)


    def do_GET(self) -> None:
        self._atender(self._get)

    def do_HEAD(self) -> None:
        self._atender(self._get)

    def do_POST(self) -> None:
        self._atender(self._post)

    def do_PUT(self) -> None:
        self._atender(self._otro)

    do_DELETE = do_PATCH = do_OPTIONS = do_PUT

    def _ruta(self) -> str:
        return urlsplit(self.path).path

    def _permitidos(self, ruta: str) -> str:
        if ruta in ("/api/_catalogo", "/api/_salud"):
            return "GET, HEAD"
        if ruta.startswith("/api/") and ruta[5:] in api.ENDPOINTS:
            return "POST"
        return "GET, HEAD"

    def _otro(self) -> None:
        self.close_connection = True
        ruta = self._ruta()
        if ruta.startswith("/api/") and ruta[5:] not in api.ENDPOINTS and ruta not in ("/api/_catalogo", "/api/_salud"):
            raise api.NoEncontrado(f"No existe la ruta '{ruta}'.")
        permitidos = self._permitidos(ruta)
        self._enviar_error(api.MetodoNoPermitido(f"Método {self.command} no permitido; use {permitidos}."),
                           {"Allow": permitidos})


    def _get(self) -> None:
        ruta = self._ruta()
        if ruta == "/api/_catalogo":
            return self._enviar(200, api.a_json(api.catalogo({"tiempo_limite_s": self.server.limite_s})),
                                "application/json; charset=utf-8")
        if ruta == "/api/_salud":
            return self._enviar(200, api.a_json(api.salud()), "application/json; charset=utf-8")
        if ruta == "/api" or ruta.startswith("/api/"):
            nombre = ruta[5:]
            if nombre in api.ENDPOINTS:
                return self._enviar_error(api.MetodoNoPermitido(f"El endpoint '{nombre}' solo acepta POST."),
                                          {"Allow": "POST"})
            raise api.NoEncontrado(f"No existe la ruta '{ruta}'.")
        self._estatico(ruta)


    def _post(self) -> None:
        ruta = self._ruta()
        if not (ruta.startswith("/api/")):
            self.close_connection = True
            return self._enviar_error(api.MetodoNoPermitido("Solo se acepta POST bajo /api/<endpoint>."),
                                      {"Allow": "GET, HEAD"})
        nombre = ruta[5:]
        if nombre in ("_catalogo", "_salud"):
            self.close_connection = True
            return self._enviar_error(api.MetodoNoPermitido(f"/api/{nombre} solo acepta GET."), {"Allow": "GET, HEAD"})
        if nombre not in api.ENDPOINTS:
            self.close_connection = True
            raise api.NoEncontrado(f"No existe el endpoint '{nombre}'. Consulta GET /api/_catalogo.")
        cuerpo = self._leer_json()
        try:
            codigo, datos = self.server.pool.ejecutar(nombre, cuerpo)
        except api.ErrorApi as e:
            return self._enviar_error(e)
        self._enviar(codigo, datos, "application/json; charset=utf-8")


    def _drenar(self, n: int, tope: int = 8_000_000) -> None:
        """Descarta (sin guardar) hasta `tope` bytes del cuerpo pendiente."""
        restante = min(n, tope)
        while restante > 0:
            trozo = self.rfile.read(min(65536, restante))
            if not trozo:
                break
            restante -= len(trozo)


    def _leer_json(self):
        if "chunked" in self.headers.get("Transfer-Encoding", "").lower():
            self.close_connection = True
            raise api.CuerpoInvalido("No se admite Transfer-Encoding: chunked; envía Content-Length.")
        bruto = self.headers.get("Content-Length")
        try:
            n = int(bruto) if bruto not in (None, "") else 0
        except ValueError:
            self.close_connection = True
            raise api.CuerpoInvalido("Content-Length inválido.") from None
        if n < 0:
            self.close_connection = True
            raise api.CuerpoInvalido("Content-Length inválido.")
        maximo = api.LIMITES["max_cuerpo_bytes"]
        if n > maximo:
            self.close_connection = True
            self._drenar(n)  
            raise api.CuerpoGrande(f"El cuerpo excede el máximo de {maximo // 1024} KB.")
        datos = self.rfile.read(n) if n else b""
        if not datos.strip():
            return {}


        def rechazar(c: str):
            raise ValueError(f"constante no permitida en JSON: {c}")

        try:
            cuerpo = json.loads(datos.decode("utf-8"), parse_constant=rechazar)
        except (ValueError, RecursionError):  
            raise api.CuerpoInvalido("El cuerpo no es JSON válido (UTF-8, sin NaN/Infinity).") from None
        if not isinstance(cuerpo, dict):
            raise api.CuerpoInvalido("El cuerpo debe ser un objeto JSON.")
        return cuerpo


    def _estatico(self, ruta: str) -> None:
        raiz: Path = self.server.estatico
        rel = unquote(ruta)
        if "\x00" in rel or "\\" in rel:
            raise api.NoEncontrado("Ruta no encontrada.")
        segmentos = [s for s in rel.split("/") if s]
        if any(s == ".." or s.startswith(".") or ":" in s for s in segmentos):
            raise api.NoEncontrado("Ruta no encontrada.")
        if not segmentos or not Path(segmentos[-1]).suffix:
            destino = raiz / "index.html"  
        else:
            destino = raiz.joinpath(*segmentos)
        try:
            real = destino.resolve()
        except (OSError, RuntimeError):
            raise api.NoEncontrado("Ruta no encontrada.") from None
        if not real.is_relative_to(raiz) or not real.is_file():  
            raise api.NoEncontrado("Ruta no encontrada.")
        self._enviar(200, real.read_bytes(), tipo_mime(real), cache="no-cache")



def crear_servidor(host: str = "127.0.0.1", puerto: int = 8000, *, limite_s: float = LIMITE_TIEMPO_DEFECTO, trabajadores: int = TRABAJADORES_DEFECTO, estatico: Path | None = None) -> ServidorApi:
    from . import endpoints  
    pool = Pool(trabajadores, limite_s)
    servidor = ServidorApi((host, puerto), Manejador, pool=pool, estatico=estatico or ESTATICO, limite_s=limite_s)
    pool.iniciar()
    return servidor


def servir(host: str = "127.0.0.1", puerto: int = 8000, *, limite_s: float = LIMITE_TIEMPO_DEFECTO, trabajadores: int = TRABAJADORES_DEFECTO) -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")
    servidor = crear_servidor(host, puerto, limite_s=limite_s, trabajadores=trabajadores)
    if host not in ("127.0.0.1", "localhost", "::1"):
        log.warning("ATENCIÓN: escuchando en %s; la API queda expuesta a la red local.", host)

    log.info("SimbólicaLab en http://%s:%d/  (catálogo: /api/_catalogo, límite %g s, %d workers)",
             host, servidor.server_address[1], limite_s, trabajadores)
    
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        log.info("Deteniendo…")
    finally:
        servidor.server_close()
        servidor.pool.cerrar()
