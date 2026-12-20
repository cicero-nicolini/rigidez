"""Validação de ações uniformemente distribuídas e combinações simples."""
import math


def normalizar_cargas(cargas=None, w=None, comprimento=None):
    """Valida cargas uniformes antigas e cargas parciais lineares.

    Args:

        cargas: lista de dicionários de carregamento
        w: intensidade uniforme para compatibilidade
        comprimento: vão livre da viga (cm)

    Returns:

        Lista de carregamentos normalizados.

    Raises:

        ValueError: dados inválidos ou carga fora do vão livre.
    """
    if cargas is None:
        if w is None:
            raise ValueError("Informe cargas ou w (compatibilidade).")
        cargas = [{"nome": "Carga distribuída", "w": w, "gamaf": 1.4}]
    if not isinstance(cargas, (list, tuple)) or not cargas:
        raise ValueError("cargas deve ser uma lista não vazia.")

    resultado = []
    for i, item in enumerate(cargas, 1):
        if not isinstance(item, dict):
            raise TypeError(f"Carga {i}: esperado dicionário.")
        concentrada = any(k in item for k in ('Fx', 'Fy', 'Mz'))
        if concentrada:
            if any(k in item for k in ('w', 'lw', 'w1', 'w2')):
                raise ValueError(f'Carga {i}: não misture cargas distribuídas e concentradas.')
            try:
                dados = {k: float(item[k]) for k in ('a', 'gamaf')}
                dados.update({k: float(item.get(k, 0.0)) for k in ('Fx', 'Fy', 'Mz')})
            except (KeyError, TypeError, ValueError, OverflowError) as exc:
                raise ValueError(f'Carga {i}: dados concentrados inválidos.') from exc
            if (not all(math.isfinite(v) for v in dados.values()) or dados['gamaf'] < 0
                    or dados['a'] < 0 or (comprimento is not None and dados['a'] > comprimento)):
                raise ValueError(f'Carga {i}: posição ou intensidade inválida.')
            resultado.append({'nome': str(item.get('nome', f'Carga {i}')), **dados})
            continue
        parcial = any(k in item for k in ('a', 'lw', 'w1', 'w2'))
        if parcial and 'w' in item:
            raise ValueError(f"Carga {i}: use w ou a, lw, w1 e w2, sem misturar.")
        campos = ('a', 'lw', 'w1', 'w2', 'gamaf') if parcial else ('w', 'gamaf')
        try:
            dados = {k: float(item[k]) for k in campos}
        except (KeyError, ValueError, TypeError, OverflowError) as exc:
            raise ValueError(f"Carga {i}: informe {', '.join(campos)} numéricos.") from exc
        if not all(math.isfinite(v) for v in dados.values()) or dados['gamaf'] < 0:
            raise ValueError(f"Carga {i}: valores finitos e gamaf >= 0 são necessários.")
        if parcial:
            a, lw = dados['a'], dados['lw']
            if a < 0 or lw <= 0 or not math.isfinite(a + lw) or (comprimento is not None and a + lw > comprimento + 1e-9):
                raise ValueError(f"Carga {i}: intervalo deve estar dentro do vão livre e lw > 0.")
        resultado.append({'nome': str(item.get('nome', f'Carga {i}')), **dados})
    return resultado


def distribuir_cargas(modelo, majoradas:bool = False) -> list:
    """Distribui a resultante das ações lineares sobre as barras carregadas.

    Args:

        modelo: modelo de viga com cargas normalizadas
        majoradas: aplica os coeficientes de ponderação quando verdadeiro

    Returns:

        Lista de carregamentos locais, sem sobreposição de intervalos.
    """
    from .carregamento_distribuido import Carregamento_distribuido

    resultado = []
    for barra in modelo.barras:
        if not barra.carregada:
            continue
        xi = barra.noi.x
        segmentos = []
        for carga in modelo.cargas:
            if 'Fx' in carga:
                continue
            fator = carga['gamaf'] if majoradas else 1.0
            if 'w' in carga:
                segmentos.append((0.0, barra.L, carga['w']*fator, carga['w']*fator))
                continue

            # Transforma a origem na face interna para o eixo do apoio.
            origem = modelo.ap1/2.0 + carga['a'] - xi
            a = max(0.0, origem)
            b = min(barra.L, origem + carga['lw'])
            if b - a <= 1e-9:
                continue
            k = (carga['w2'] - carga['w1'])/carga['lw']
            segmentos.append((a, b, fator*(carga['w1'] + k*(a-origem)),
                                     fator*(carga['w1'] + k*(b-origem))))

        # Divide nos limites de cada ação e soma apenas ações concomitantes.
        pontos = sorted({x for a, b, _, _ in segmentos for x in (a, b)})
        for a, b in zip(pontos, pontos[1:]):
            if b-a <= 1e-9:
                continue
            meio = (a+b)/2.0
            w1 = w2 = 0.0
            for c, d, q1, q2 in segmentos:
                if c <= meio <= d:
                    k = (q2-q1)/(d-c)
                    w1 += q1+k*(a-c)
                    w2 += q1+k*(b-c)
            if w1 == 0.0 and w2 == 0.0:
                continue
            lw = min(b-a, barra.L-a)
            if a+lw > barra.L:
                lw = math.nextafter(lw, 0.0)
            resultado.append(Carregamento_distribuido(a, lw, w1, w2, barra))
    return resultado


def pontos_discretizacao(modelo, ni, nj, quantidade:int, carregado:bool) -> list:
    """Retorna frações internas da barra, incluindo posições de cargas nodais."""
    pontos = [k / quantidade for k in range(1, quantidade)]
    if carregado:
        for carga in modelo.cargas:
            if 'Fx' not in carga:
                continue
            x = modelo.ap1 / 2.0 + carga['a']
            if ni.x + 1e-9 < x < nj.x - 1e-9:
                t = (x - ni.x) / (nj.x - ni.x)
                pontos = [p for p in pontos if abs(p-t)*(nj.x-ni.x) > 1e-9]
                pontos.append(t)
    return sorted(pontos)


def aplicar_cargas_nodais(modelo, majoradas:bool = False) -> None:
    """Aplica forças globais nos nós carregados, priorizando o banzo superior."""
    for no in modelo.nos:
        no.Fx = no.Fy = no.Mz = 0.0
    candidatos = {n.num: n for b in modelo.barras if b.carregada for n in (b.noi, b.noj)}
    for carga in modelo.cargas:
        if 'Fx' not in carga:
            continue
        x = modelo.ap1 / 2.0 + carga['a']
        nos = [n for n in candidatos.values() if abs(n.x-x) <= 1e-8]
        if not nos:
            raise ValueError(f'Não existe nó carregado na posição {x:.6f} cm.')
        no = max(nos, key=lambda n: n.y)
        fator = carga['gamaf'] if majoradas else 1.0
        no.Fx += fator * carga['Fx']
        no.Fy += fator * carga['Fy']
        no.Mz += fator * carga['Mz']


def analisar_rigidez_banzos(modelo, max_iter:int = 30, tolerancia:float = 1e-8) -> int:
    """
    Atualiza iterativamente a rigidez dos banzos pelo esforço normal médio.

    Args:

        modelo: modelo com carregamentos da combinação atual
        max_iter: número máximo de análises
        tolerancia: tolerância absoluta do esforço normal (kN)

    Returns:

        Número de análises realizadas até estabilizar os modificadores.

    Raises:

        RuntimeError: ciclo de estados ou ausência de convergência.
    """
    p = modelo.portico
    grupos = getattr(modelo, 'banzos_furos', ())
    for barra in modelo.barras:
        barra.beta_flexao = 1.0

    visitados = set()
    for iteracao in range(1, max_iter + 1):
        atual = tuple(b.beta_flexao for b in modelo.barras)
        if atual in visitados:
            raise RuntimeError('Oscilação na identificação dos banzos tracionados.')
        visitados.add(atual)

        p.monta_k()
        p.monta_k01()
        p.monta_fnos()
        p.aplica_cc_fnos()
        p.calcula_deslocamentos()
        p.calcula_solicitacoes_internas_nodais()

        # Normal positivo em tração: N inicial = -fl[0], N final = fl[3].
        novos = {b.num: 1.0 for b in modelo.barras}
        for furo, inferior, superior in grupos:
            for banzo in (inferior, superior):
                normal = sum(b.L*(b.fl[3]-b.fl[0])/2 for b in banzo)/sum(b.L for b in banzo)
                if normal > tolerancia:
                    for b in banzo:
                        novos[b.num] = furo.beta_t

        if atual == tuple(novos[b.num] for b in modelo.barras):
            p.calcula_reacoes()
            return iteracao

        for barra in modelo.barras:
            barra.beta_flexao = novos[barra.num]

    raise RuntimeError('Rigidez dos banzos não convergiu no limite de iterações.')


def analisar_combinacoes(modelo, imprimir=False):
    """Calcula dois estados de carregamento, deixando o estado de cálculo ativo.

    O estado característico é armazenado em resultados_caracteristicos;
    o de cálculo em resultados_calculo. Dimensionamento usa gamaf=1.
    """
    import numpy as np
    p = modelo.portico
    modelo.resultados_caracteristicos = {}
    modelo.resultados_calculo = {}
    for chave in ("caracteristicos", "calculo"):
        for barra in modelo.barras:
            barra.fepl[:] = 0
            barra.fep[:] = 0
        modelo.carregamentos = distribuir_cargas(modelo, chave == "calculo")
        for carga in modelo.carregamentos:
            carga.calcula_fepl()
            carga.calcula_fep()
        aplicar_cargas_nodais(modelo, chave == "calculo")
        iteracoes = analisar_rigidez_banzos(modelo)
        resultado = {
            "iteracoes": iteracoes,
            "cargas_nodais": {n.num: (n.Fx, n.Fy, n.Mz) for n in modelo.nos},
            "beta_flexao": {b.num: b.beta_flexao for b in modelo.barras},
            "carregamentos": tuple(modelo.carregamentos),
            "u": np.array(p.u, copy=True),
            "R": np.array(p.R, copy=True),
            "fnos": p.fnos.copy(),
            "f_global": p.f.copy(),
            "u_barras": {barra.num: barra.u.copy() for barra in modelo.barras},
            "fepl": {barra.num: barra.fepl.copy() for barra in modelo.barras},
            "fl": {barra.num: barra.fl.copy() for barra in modelo.barras},
            "f": {barra.num: barra.f.copy() for barra in modelo.barras},
            "fep": {barra.num: barra.fep.copy() for barra in modelo.barras},
        }
        setattr(modelo, "resultados_" + chave, resultado)
    modelo.tipo_esforcos = "calculo"
    for barra in modelo.barras:
        if not barra.ficticia:
            barra.gamaf = 1.0  # fl já contém os esforços majorados
            barra.calcula_vetor_ASL()
            barra.calcula_vetor_ASW_S()


def selecionar_esforcos(modelo, tipo="calculo"):
    """
    Restaura os resultados da combinação selecionada sem recalcular armaduras.

    Args:

        modelo: objeto modelo previamente analisado
        tipo: combinação de cálculo ou característica

    Raises:

        ValueError: tipo de combinação inválido.
    """
    if tipo not in ("calculo", "caracteristicos"):
        raise ValueError("tipo deve ser 'calculo' ou 'caracteristicos'.")
    estado = getattr(modelo, "resultados_" + tipo)
    modelo.carregamentos = list(estado["carregamentos"])
    for no in modelo.nos:
        no.Fx, no.Fy, no.Mz = estado["cargas_nodais"][no.num]
    modelo.portico.u = estado["u"].copy()
    modelo.portico.R = estado["R"].copy()
    modelo.portico.fnos = estado["fnos"].copy()
    modelo.portico.f = estado["f_global"].copy()

    # Restaura os vetores de cada barra no estado selecionado
    for barra in modelo.barras:
        barra.fl = estado["fl"][barra.num].copy()
        barra.f = estado["f"][barra.num].copy()
        barra.u = estado["u_barras"][barra.num].copy()
        barra.fep = estado["fep"][barra.num].copy()
        barra.fepl = estado["fepl"][barra.num].copy()
    # Restaura também as matrizes associadas à rigidez da combinação
    for barra in modelo.barras:
        barra.beta_flexao = estado["beta_flexao"][barra.num]
    modelo.portico.monta_k()
    modelo.portico.monta_k01()
    modelo.tipo_esforcos = tipo
