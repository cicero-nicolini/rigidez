"""Validação de cargas parciais e trapezoidais."""
import numpy as np
import pytest
from types import SimpleNamespace
from src.carregamento_distribuido import Carregamento_distribuido
from src.cargas import normalizar_cargas
from src.modelo_furos import ModeloFuros
from src.furo import Furo
from src.diagramas_esforcos import calcular_diagramas_barra


@pytest.mark.parametrize('a,lw,w1,w2', [(20,50,.1,.3),(0,100,.1,.3),(10,70,0,.3),(10,70,.3,0),(20,50,.2,.2),(20,50,-.1,.3)])
def test_integracao_hermite(a,lw,w1,w2):
    """Compara forças equivalentes com integração independente de Gauss."""
    barra = SimpleNamespace(L=100., fepl=np.zeros(6))
    Carregamento_distribuido(a,lw,w1,w2,barra).calcula_fepl()
    t,g = np.polynomial.legendre.leggauss(4)
    x = a+lw*(t+1)/2
    r = x/barra.L
    q = w1+(w2-w1)*(x-a)/lw
    H = np.array([1-3*r*r+2*r**3,100*(r-2*r*r+r**3),3*r*r-2*r**3,100*(-r*r+r**3)])
    np.testing.assert_allclose(barra.fepl[[1,2,4,5]], H@(g*q*lw/2), atol=1e-10)


@pytest.mark.parametrize('dados', [dict(a=-1,lw=20,w1=1,w2=2),dict(a=90,lw=20,w1=1,w2=2),dict(a=0,lw=0,w1=1,w2=2),dict(a=0,lw=20,w1=1),dict(a=0,lw=20,w1=1,w2=2,w=1)])
def test_intervalo_invalido(dados):
    with pytest.raises(ValueError):
        normalizar_cargas([dict(dados,gamaf=1.4)], comprimento=100)


def test_distribuicao_e_equilibrio():
    """Verifica resultantes, momentos e continuidade dos esforços nodais."""
    m = ModeloFuros(bw=30.,h=80.,l=600.,ap1=40.,ap2=40.,fck=35.,fyk=500.,fywk=500.,furos=[Furo(lf=250.,b=100.,a=30.,c=25.)],espacamento_maximo=30.,cargas=[dict(w=.1,gamaf=1.4),dict(a=123.,lw=310.,w1=.05,w2=.15,gamaf=1.5)])
    for tipo,f1,f2 in [('caracteristicos',1.,1.),('calculo',1.4,1.5)]:
        m.selecionar_esforcos(tipo)
        total = momento = 0.
        for c in m.carregamentos:
            assert c.barra.carregada
            r = c.lw*(c.w1+c.w2)/2
            total += r
            momento += (c.barra.noi.x+c.a)*r+c.lw**2*(c.w1+2*c.w2)/6
        esperado = 640*.1*f1+310*.1*f2
        esperado_m = 640*.1*f1*320+310*.1*f2*143+310**2*(.05+2*.15)*f2/6
        assert total == pytest.approx(esperado)
        assert momento == pytest.approx(esperado_m)
        for b in m.barras:
            d = calcular_diagramas_barra(b,m.carregamentos)
            np.testing.assert_allclose([d[k][-1] for k in ('N','V','M')],b.fl[3:],atol=1e-6)
