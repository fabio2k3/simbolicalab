from __future__ import annotations

from importlib import metadata as _metadata

try:
    VERSION = _metadata.version("simbolicalab")
except Exception:  
    VERSION = "0.0.1"
