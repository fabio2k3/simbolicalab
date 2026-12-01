import json
import pytest
from simbolicalab.nucleo import Garantia, Resultado, etiquetar, garantia_de


def _resultado() -> Resultado:
    return Resultado(None, float("inf"), 0, {"k": 1})


def test_las_cuatro_garantias_tienen_valor_unico_y_descripcion():
    valores = [g.value for g in Garantia]
    assert len(valores) == len(set(valores)) == 4
    assert all(g.descripcion for g in Garantia)


def test_resultado_sin_etiquetar_no_declara_garantia():
    assert garantia_de(_resultado()) is None


@pytest.mark.parametrize("g", [Garantia.EXACTO, Garantia.CERTIFICADO, Garantia.SIN_GARANTIA])
def test_etiquetar_y_leer_son_inversos(g):
    r = etiquetar(_resultado(), g)
    assert garantia_de(r) is g
    assert r.detalle["k"] == 1                      


def test_una_aproximacion_debe_declarar_su_razon():
    with pytest.raises(ValueError):
        etiquetar(_resultado(), Garantia.APROXIMACION)
    r = etiquetar(_resultado(), Garantia.APROXIMACION, razon=2.0)
    assert garantia_de(r) is Garantia.APROXIMACION and r.detalle["razon"] == 2.0


def test_el_detalle_etiquetado_sigue_siendo_serializable():
    r = etiquetar(_resultado(), Garantia.CERTIFICADO, cota_inferior=0.25)
    assert json.loads(json.dumps(r.detalle))["garantia"] == "certificado"


def test_una_etiqueta_desconocida_en_el_detalle_falla_en_voz_alta():
    r = _resultado()
    r.detalle["garantia"] = "magica"
    with pytest.raises(ValueError):
        garantia_de(r)