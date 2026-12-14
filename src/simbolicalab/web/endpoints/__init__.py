import os

from . import comunes
from . import datasets  
from . import t1_oraculo
from . import t1_costo  
from . import t1_modelos  
from . import t1_correctitud 
from . import t1_amortizado  
from . import t1_cotas  

if os.environ.get("SIMBOLICALAB_PRUEBAS") == "1":  
    from . import _prueba  
