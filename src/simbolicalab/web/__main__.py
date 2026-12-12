from __future__ import annotations

import argparse


def main() -> None:
    from .servidor import LIMITE_TIEMPO_DEFECTO, TRABAJADORES_DEFECTO, servir

    ap = argparse.ArgumentParser(prog="python -m simbolicalab.web", description="API de SimbólicaLab")
    ap.add_argument("puerto", nargs="?", type=int, default=8000, help="puerto (por defecto 8000)")
    ap.add_argument("--host", default="127.0.0.1", help="dirección de escucha (por defecto solo localhost)")
    ap.add_argument("--limite", type=float, default=LIMITE_TIEMPO_DEFECTO, help="tiempo límite por petición, en segundos")
    ap.add_argument("--trabajadores", type=int, default=TRABAJADORES_DEFECTO, help="procesos de cálculo en el pool")
    a = ap.parse_args()
    servir(a.host, a.puerto, limite_s=a.limite, trabajadores=a.trabajadores)

if __name__ == "__main__":
    main()
