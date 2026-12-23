import os

from . import comunes
from . import datasets  
from . import t1_oraculo
from . import t1_costo  
from . import t1_modelos  
from . import t1_correctitud 
from . import t1_amortizado  
from . import t1_cotas  
from . import t2_espectral  
from . import t2_golosos  
from . import t2_dp  
from . import t2_mochila  
from . import t3_afirmaciones  
from . import t3_aproximacion  
from . import t3_aleatorios  
from . import t3_exactos
from . import t3_reducciones
from . import capstone
from . import libre
from . import t2_flujo

if os.environ.get("SIMBOLICALAB_PRUEBAS") == "1":  
    from . import _prueba  
