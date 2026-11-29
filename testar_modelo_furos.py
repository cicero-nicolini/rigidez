import matplotlib.pyplot as plt
from src.furo import Furo
from src.modelo_furos import ModeloFuros
from src.visualizacao import Visualizacao

furos = [
    Furo(lf=200, b=100, a=30, c=25, beta_t = 0.1),
    Furo(lf=500, b=120, a=25, c=30, beta_t = 0.1),
    Furo(lf=800, b=80, a=35, c=20, beta_t = 0.1),
]

cargas = [
    # Peso próprio
    {
        "nome": "Peso próprio",
        "w": 0.20,
        "gamaf": 1.40
    },

    # Sobrecarga uniforme parcial
    {
        "nome": "Sobrecarga",
        "a": 100.0,
        "lw": 300.0,
        "w1": 0.15,
        "w2": 0.15,
        "gamaf": 1.50
    },

    # Carregamento trapezoidal
    {
        "nome": "Carga trapezoidal",
        "a": 450.0,
        "lw": 400.0,
        "w1": 0.10,
        "w2": 0.25,
        "gamaf": 1.40
    }

]

modelo = ModeloFuros(
    
    # Parametros geométricos
    bw=30.0,
    h=80.0,
    l=1100.0,
    ap1=40.0,
    ap2=40.0,
    
    # Discretização estrutural
    espacamento_maximo=20.0,
    
    # Aberturas
    furos=furos,
    
    # Propriedades dos materiais
    fck=35.0,
    fyk=500.0,
    fywk=500.0,
    
    # Carregamentos
    cargas=cargas,
    
    # Dimensionamento
    modelo=1,
    α=90.0,
    θ=30.0,
    cob=3.5,
    
    # Alternativas para o detalhamento
    bitolas_longitudinais=(10.0, 12.5, 16.0, 20.0),
    bitolas_transversais=(5.0, 6.3, 8.0, 10.0),
    espacamentos_estribos=(5.0, 10.0, 15.0, 20.0),
    
    # Vinculação
    vinculacao_esquerda=1,
    vinculacao_direita=3
)

visualizacao = Visualizacao(modelo)

visualizacao.desenhar_geometria(
    mostrar_geometria=True,
    mostrar_modelo=False,
    mostrar_pontos_nos=False,
    mostrar_numeros_nos=False,
    mostrar_numeros_barras=False,
    mostrar_apoios=True,
    mostrar_cargas_distribuidas=True,
    mostrar_forcas_nodais=False,
    mostrar_momentos_nodais=False,
    mostrar_deformada=False,
    mostrar_momento=True,
    mostrar_diagrama_decalado=True,
    decalagem_automatica=True,
    ancoragem_automatica=True,
    boa_aderencia=True,
    
    mostrar_normal=False,
    mostrar_cortante=False,
    mostrar_diagrama_as_longitudinal=False,
    mostrar_diagrama_as_transversal=False,
    mostrar_armadura_longitudinal=True,
    mostrar_armadura_transversal=True,
    mostrar_valores=True,
    mostrar_escalas=True,
    controles=True
    
)

plt.show()