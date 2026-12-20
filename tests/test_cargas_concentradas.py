"""Verificação das cargas nodais e da adaptação da malha."""
import pytest
from src.cargas import normalizar_cargas
from src.modelo_furos import ModeloFuros
from src.furo import Furo

@pytest.mark.parametrize('a', [0., 123., 250., 600.])
def test_carga_nodal(a):
    m = ModeloFuros(bw=30., h=80., l=600., ap1=40., ap2=40., fck=35., fyk=500., fywk=500., furos=[Furo(lf=250., b=100., a=30., c=25.)], espacamento_maximo=30., cargas=[dict(a=a,Fy=-50.,gamaf=1.4),dict(a=a,Mz=100.,gamaf=1.5)])
    for tipo, fy, mz in [('caracteristicos',-50.,100.),('calculo',-70.,150.)]:
        m.selecionar_esforcos(tipo)
        nos = [n for n in m.nos if n.Fy or n.Mz]
        assert len(nos)==1
        n=nos[0]
        assert n.x == pytest.approx(a+20.)
        assert n.Fy == pytest.approx(fy)
        assert n.Mz == pytest.approx(mz)
        assert sum(m.portico.R[1::3]) == pytest.approx(-fy)
        if a==250.: assert n.y>0
    assert all(b.L<=30.+1e-8 for b in m.barras if not b.ficticia)

@pytest.mark.parametrize('carga',[dict(a=1,Fy=1,w=1),dict(Fy=1),dict(a=-1,Fy=1),dict(a=601,Mz=1)])
def test_invalida(carga):
    with pytest.raises(ValueError):
        normalizar_cargas([dict(carga,gamaf=1.4)],comprimento=600.)
