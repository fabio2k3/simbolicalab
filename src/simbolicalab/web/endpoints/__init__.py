import os

from . import comunes
from . import datasets  

if os.environ.get("SIMBOLICALAB_PRUEBAS") == "1":  
    from . import _prueba  
