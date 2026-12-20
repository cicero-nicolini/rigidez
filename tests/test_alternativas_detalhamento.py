"""Testes das alternativas de pré-detalhamento fornecidas pelo usuário."""
import pytest
from src.modelo_furos import ModeloFuros
from src.furo import Furo
from src.detalhamento import Detalhamento
from src.parametros_detalhamento import validar_alternativas
from src.armaduras_longitudinais import propor_longitudinais
from src.armaduras_transversais import propor_transversais


def test_alternativas_personalizadas():
    m = ModeloFuros(bw=30., h=80., l=600.,
                    furos=[Furo(lf=250., b=100., a=30., c=25.)],
                    ap1=40., ap2=40., fck=35., fyk=500., fywk=500.,
                    w=.25, bitolas_longitudinais=[16., 20., 16.],
                    bitolas_transversais=[8.], espacamentos_estribos=[10.])
    assert m.bitolas_longitudinais == (16., 20.)
    d = Detalhamento(m)
    d.calcula_longitudinais()
    d.calcula_transversais()
    assert d.armaduras_banzos
    assert d.armaduras_estribos_banzos
    for a in d.armaduras_longitudinais + d.armaduras_banzos:
        if a.as_necessaria_cm2 > 1e-10:
            assert a.bitola_mm in m.bitolas_longitudinais
            assert a.as_fornecida_cm2 >= a.as_necessaria_cm2 - 1e-9
    for a in d.armaduras_transversais + d.armaduras_estribos_banzos:
        assert a.bitola_mm == 8.
        assert a.espacamento_cm == 10.
        assert a.asw_fornecida_cm2_m >= a.asw_necessaria_cm2_m - 1e-9


@pytest.mark.parametrize('valores', [[], [0], [-1], [float('nan')], [float('inf')], '8', [True]])
def test_alternativas_invalidas(valores):
    with pytest.raises(ValueError):
        validar_alternativas(valores, 'bitolas')


def test_sem_alternativa_viavel(modelo):
    with pytest.raises(ValueError):
        propor_transversais(modelo, espacamentos=(30.,))
    with pytest.raises(ValueError):
        propor_longitudinais(modelo, bitolas=(.1,))
