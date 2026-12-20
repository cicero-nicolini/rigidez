"""Verifica a transmissão dos parâmetros aos materiais e às barras."""
import pytest

from src.concreto import Concreto
from src.furo import Furo
from src.modelo import Modelo
from src.modelo_furos import ModeloFuros


@pytest.mark.parametrize('classe', [Modelo, ModeloFuros])
@pytest.mark.parametrize('alpha_e, modelo, alpha, theta', [
    (1.0, 1, 90.0, 30.0),
    (0.7, 2, 60.0, 40.0),
    (1.2, 2, 90.0, 35.0),
])
def test_transmissao_parametros(classe, alpha_e, modelo, alpha, theta):
    """Preserva o coeficiente de segurança e transmite os parâmetros."""
    parametros = dict(bw=30., h=80., l=600., ap1=40., ap2=40.,
                      w=.15, fck=35., fyk=500., fywk=500.,
                      αE=alpha_e, modelo=modelo, α=alpha, θ=theta,
                      espacamento_maximo=30.)
    if classe is Modelo:
        parametros.update(lf=250., b=100., a=30., c=25.)
    else:
        parametros['furos'] = [Furo(lf=250., b=100., a=30., c=25.)]
    viga = classe(**parametros)
    referencia = Concreto(35., αE=alpha_e)
    for barra in viga.barras:
        assert barra.concreto.γc == pytest.approx(1.4)
        assert barra.concreto.αE == pytest.approx(alpha_e)
        assert barra.concreto.fcd == pytest.approx(35./14.)
        assert barra.modelo == modelo
        assert barra.α == alpha
        assert barra.θ == theta
        if not barra.ficticia:
            assert barra.secao.E == pytest.approx(referencia.Ecs)
