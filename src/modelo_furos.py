"""Modelo de viga com múltiplas aberturas retangulares.

Mantém a formulação de pórtico plano, os banzos e as ligações rígidas
fictícias do modelo de abertura única.
"""
import math
from typing import Iterable, Sequence

from .parametros_detalhamento import (BITOLAS_LONGITUDINAIS, BITOLAS_TRANSVERSAIS,
                                      ESPACAMENTOS_ESTRIBOS, validar_alternativas)
from .furo import Furo
from .vinculacoes import aplicar_vinculacao, validar_vinculacao
from .no import No
from .concreto import Concreto
from .aco import Aco
from .secao import Secao
from .barra import Barra
from .carregamento_distribuido import Carregamento_distribuido
from .estrutura import Estrutura
from .utilidades import print_vetor
from .cargas import normalizar_cargas, analisar_combinacoes, selecionar_esforcos


class ModeloFuros:
    """Representa uma viga com zero, uma ou várias aberturas retangulares."""

    def __init__(self, bw:float, h:float, l:float, furos:Iterable[Furo] | None,
                 ap1:float, ap2:float, w:float | None = None,
                 fck:float | None = None, fyk:float | None = None,
                 fywk:float | None = None, modelo:int = 1, α:float = 90.0,
                 θ:float = 30.0, αE:float = 1.0, cob:float = 3.5,
                 espacamento_maximo:float | None = 20.0,
                 imprimir_resultados:bool = False,
                 vinculacao_esquerda:int = 1, vinculacao_direita:int = 2,
                 cargas:Sequence[dict] | None = None,
                 bitolas_longitudinais:tuple[float, ...] = BITOLAS_LONGITUDINAIS,
                 bitolas_transversais:tuple[float, ...] = BITOLAS_TRANSVERSAIS,
                 espacamentos_estribos:tuple[float, ...] = ESPACAMENTOS_ESTRIBOS) -> None:
        """
        Instancia o modelo estrutural e realiza a análise e o dimensionamento.

        Args:

            bitolas_longitudinais: diâmetros disponíveis para armadura resistente (mm)
            bitolas_transversais: diâmetros disponíveis para estribos (mm)
            espacamentos_estribos: espaçamentos nominais disponíveis (cm)
            bw: largura da viga (cm)
            h: altura da viga (cm)
            l: comprimento entre faces internas dos apoios (cm)
            furos: aberturas da viga; None representa uma viga sem aberturas
            ap1: largura do apoio esquerdo (cm)
            ap2: largura do apoio direito (cm)
            w: intensidade característica da carga distribuída (kN/cm)
            fck: resistência característica do concreto (MPa)
            fyk: resistência característica do aço longitudinal (MPa)
            fywk: resistência característica do aço transversal (MPa)
            modelo: modelo de cálculo ao cisalhamento
            α: inclinação da armadura transversal (graus)
            θ: inclinação das bielas comprimidas (graus)
            αE: coeficiente associado ao agregado do concreto
            cob: cobrimento adotado no modelo (cm)
            espacamento_maximo: comprimento máximo dos elementos (cm);
                None utiliza oito elementos por trecho não fictício
            imprimir_resultados: indica se os resultados são impressos
            vinculacao_esquerda: código da vinculação esquerda
            vinculacao_direita: código da vinculação direita
            cargas: ações distribuídas com intensidades e fatores de ponderação

        Raises:

            ValueError: parâmetros geométricos ou mecânicos inválidos
            TypeError: elementos de furos incompatíveis
            RuntimeError: ausência de convergência da análise iterativa
        """

        # Parâmetros de entrada e validação
        # Alternativas para o pré-detalhamento das armaduras
        self.bitolas_longitudinais = validar_alternativas(bitolas_longitudinais, 'bitolas_longitudinais')
        self.bitolas_transversais = validar_alternativas(bitolas_transversais, 'bitolas_transversais')
        self.espacamentos_estribos = validar_alternativas(espacamentos_estribos, 'espacamentos_estribos')

        if any(v is None for v in (fck, fyk, fywk)):
            raise ValueError("Informe fck, fyk e fywk.")
        self.vinculacao_esquerda = validar_vinculacao(vinculacao_esquerda)
        self.vinculacao_direita = validar_vinculacao(vinculacao_direita)
        self.bw, self.h, self.l = float(bw), float(h), float(l)
        self.ap1, self.ap2 = float(ap1), float(ap2)
        self.cargas = normalizar_cargas(cargas, w)
        self.wk = sum(c["w"] for c in self.cargas)
        self.wd = sum(c["w"] * c["gamaf"] for c in self.cargas)
        self.w = self.wk  # intensidade característica para visualização
        self.fck, self.fyk, self.fywk = fck, fyk, fywk
        self.modelo, self.α, self.θ, self.αE = modelo, α, θ, αE
        self.cob = float(cob)
        self.espacamento_maximo = espacamento_maximo
        self.furos = list(furos) if furos is not None else []

        self._validar_parametros()
        self._validar_furos()

        # Listas de objetos e dados de visualização
        self.nos, self.barras, self.carregamentos = [], [], []
        self.banzos_furos = []
        self.cord_x, self.cord_y, self.linhas = [], [], []
        self.x_asl, self.y_asl, self.linhas_asl = [], [], []
        self.x_asw_s, self.y_asw_s, self.linhas_asw_s = [], [], []

        # Geração do modelo e análise estrutural
        self._gerar_modelo()
        self._analisar_estrutura()

        if imprimir_resultados:
            self._imprimir_resultados()

    def _validar_parametros(self) -> None:
        """Valida as dimensões, o cobrimento e a discretização da viga."""

        if not math.isfinite(self.cob) or self.cob <= 0:
            raise ValueError("cob deve ser positivo e finito.")
        if min(self.bw, self.h, self.l, self.ap1, self.ap2) <= 0:
            raise ValueError('As dimensões da viga e dos pilares devem ser positivas.')
        if self.espacamento_maximo is not None and (
                not math.isfinite(self.espacamento_maximo) or self.espacamento_maximo <= 0):
            raise ValueError('espacamento_maximo deve ser positivo e finito.')

    def _validar_furos(self) -> None:
        """Valida os tipos, as dimensões e a posição das aberturas."""

        if any(not isinstance(f, Furo) for f in self.furos):
            raise TypeError('Todos os elementos de furos devem ser instâncias de Furo.')
        self.furos.sort(key=lambda f: f.lf)
        for f in self.furos:
            f.validar_na_viga(self.l, self.h, self.bw)
        for anterior, seguinte in zip(self.furos, self.furos[1:]):
            if anterior.sobrepoe(seguinte, folga=self.bw):
                raise ValueError('As zonas de transição dos furos se sobrepõem.')

    def _criar_secao(self, altura:float, concreto:Concreto) -> Secao:
        """
        Cria uma seção retangular de concreto.

        Args:

            altura: altura da seção (cm)
            concreto: material da seção

        Returns:

            Seção transversal retangular.

        Raises:

            ValueError: cobrimento incompatível com a altura da seção.
        """

        if 2 * self.cob >= altura:
            raise ValueError(f"cob={self.cob} cm incompatível com seção de altura {altura} cm.")
        return Secao('retangular', self.bw, altura, concreto.Ecs,
                     altura - self.cob, self.cob)

    def _criar_no(self, x:float, y:float) -> No:
        """
        Cria, numera e armazena um nó.

        Args:

            x: coordenada horizontal (cm)
            y: coordenada vertical (cm)

        Returns:

            Nó criado.
        """

        n = No(len(self.nos) + 1, float(x), float(y))
        self.nos.append(n)
        return n

    def _criar_trecho(self, ni:No, nj:No, sec:Secao, concreto:Concreto,
                      aco:Aco, carregado:bool = False,
                      ficticia:bool = False) -> None:
        """
        Discretiza um trecho e cria suas barras e carregamentos.

        Args:

            ni: nó inicial
            nj: nó final
            sec: seção transversal
            concreto: material concreto
            aco: material aço
            carregado: indica a aplicação de carga distribuída
            ficticia: indica uma ligação rígida não discretizada

        Raises:

            ValueError: trecho de comprimento nulo.
        """

        # Determinação do número de elementos do trecho
        L = math.hypot(nj.x - ni.x, nj.y - ni.y)
        if L <= 1e-10:
            raise ValueError('Trecho de comprimento nulo.')
        if ficticia:
            quantidade = 1
        elif self.espacamento_maximo is None:
            quantidade = 8
        else:
            quantidade = max(1, math.ceil(L / self.espacamento_maximo))

        # Criação dos nós intermediários
        nos_trecho = [ni]
        for k in range(1, quantidade):
            t = k / quantidade
            nos_trecho.append(self._criar_no(ni.x + t * (nj.x - ni.x),
                                 ni.y + t * (nj.y - ni.y)))
        nos_trecho.append(nj)

        # Criação das barras e aplicação das cargas
        for inicio, fim in zip(nos_trecho, nos_trecho[1:]):
            barra = Barra(len(self.barras) + 1, inicio, fim, sec, concreto, aco,
                          modelo=self.modelo, α=self.α, θ=self.θ)
            barra.ficticia = ficticia
            self.barras.append(barra)
            barra.carregada = bool(carregado)
            if carregado:
                carga = Carregamento_distribuido(0.0, barra.L,
                                                 self.w, self.w, barra)
                self.carregamentos.append(carga)
                carga.calcula_fepl()
                carga.calcula_fep()

    def _criar_banzos(self, f:Furo, atual:No, secao_cheia:Secao,
                      secao_rigida:Secao, concreto:Concreto, aco:Aco) -> No:
        """
        Cria a região de uma abertura, incluindo suas ligações rígidas.

        Args:

            f: abertura considerada
            atual: nó final do trecho anterior
            secao_cheia: seção da viga sem abertura
            secao_rigida: seção das ligações fictícias
            concreto: material concreto
            aco: material aço

        Returns:

            Nó do eixo da viga à direita da abertura.
        """

        # Coordenadas dos eixos e limites da região da abertura
        xesq = self.ap1 / 2.0 + f.inicio - self.bw / 2.0
        xdir = self.ap1 / 2.0 + f.fim + self.bw / 2.0
        # Eixos dos banzos: mesma convenção do modelo original.
        yinf = -(self.h - f.c) / 2.0
        ysup = (f.a + f.c) / 2.0

        # Nós das extremidades dos banzos e do eixo da viga
        esquerda = self._criar_no(xesq, 0.0)
        inferior_esq = self._criar_no(xesq, yinf)
        superior_esq = self._criar_no(xesq, ysup)
        direita = self._criar_no(xdir, 0.0)
        inferior_dir = self._criar_no(xdir, yinf)
        superior_dir = self._criar_no(xdir, ysup)

        # Trecho de seção cheia anterior à abertura
        self._criar_trecho(atual, esquerda, secao_cheia, concreto, aco, carregado=True)

        # Banzo inferior e referências às suas barras
        inicio = len(self.barras)
        secao_inferior = self._criar_secao(f.c, concreto)
        self._criar_trecho(inferior_esq, inferior_dir, secao_inferior,
                           concreto, aco)
        inferior = tuple(self.barras[inicio:])

        # Banzo superior e referências às suas barras
        inicio = len(self.barras)
        secao_superior = self._criar_secao(self.h - f.a - f.c, concreto)
        self._criar_trecho(superior_esq, superior_dir, secao_superior,
                           concreto, aco, carregado=True)
        superior = tuple(self.barras[inicio:])

        # Associação utilizada na atualização iterativa das rigidezes
        self.banzos_furos.append((f, inferior, superior))

        # Ligações rígidas: nunca discretizadas e sem dimensionamento.
        self._criar_trecho(inferior_esq, esquerda, secao_rigida, concreto, aco, ficticia=True)
        self._criar_trecho(esquerda, superior_esq, secao_rigida, concreto, aco, ficticia=True)
        self._criar_trecho(inferior_dir, direita, secao_rigida, concreto, aco, ficticia=True)
        self._criar_trecho(direita, superior_dir, secao_rigida, concreto, aco, ficticia=True)

        return direita

    def _gerar_modelo(self) -> None:
        """Gera os materiais, as seções, os nós e as barras da viga."""

        # Materiais e seções transversais
        concreto = Concreto(self.fck, αE=self.αE)
        aco = Aco(self.fyk, self.fywk)
        secao_cheia = self._criar_secao(self.h, concreto)
        secao_rigida = Secao('retangular', 100.0, 100.0,
                             100.0 * concreto.Ecs, 0.0, 0.0)

        # Apoio esquerdo e início do vão
        apoio_esq = self._criar_no(0.0, 0.0)
        aplicar_vinculacao(apoio_esq, self.vinculacao_esquerda)
        inicio_viga = self._criar_no(self.ap1 / 2.0, 0.0)
        self._criar_trecho(apoio_esq, inicio_viga, secao_cheia, concreto, aco, carregado=True)
        atual = inicio_viga

        # Regiões das aberturas, em ordem crescente de posição
        for f in self.furos:
            atual = self._criar_banzos(f, atual, secao_cheia, secao_rigida,
                                       concreto, aco)

        # Final do vão e apoio direito
        fim_viga = self._criar_no(self.ap1 / 2.0 + self.l, 0.0)
        apoio_dir = self._criar_no(self.ap1 / 2.0 + self.l + self.ap2 / 2.0, 0.0)
        aplicar_vinculacao(apoio_dir, self.vinculacao_direita)
        self._criar_trecho(atual, fim_viga, secao_cheia, concreto, aco, carregado=True)
        self._criar_trecho(fim_viga, apoio_dir, secao_cheia, concreto, aco, carregado=True)

    def _analisar_estrutura(self) -> None:
        """Monta a estrutura, analisa as combinações e dimensiona as barras."""

        self.portico = Estrutura(self.nos, self.barras)
        self.portico.monta_k()
        self.portico.monta_k01()
        analisar_combinacoes(self)

    def _imprimir_resultados(self) -> None:
        """Imprime os deslocamentos e as reações da combinação de cálculo."""

        print("Deslocamentos (combinação de cálculo):")
        print_vetor(self.portico.u)
        print("Reações (cálculo):")
        print_vetor(self.portico.R)

    def selecionar_esforcos(self, tipo:str = "calculo") -> None:
        """
        Seleciona os resultados característicos ou majorados.

        Args:

            tipo: combinação de carregamento selecionada

        Raises:

            ValueError: combinação inválida.
        """

        selecionar_esforcos(self, tipo)

    def visualizar(self, **kwargs):
        """Encaminha os parâmetros de visualização ao módulo gráfico."""

        from .visualizacao import Visualizacao
        return Visualizacao(self).desenhar_geometria(**kwargs)
