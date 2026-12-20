"""Alternativas disponíveis para a seleção discreta das armaduras."""

from math import isfinite
from typing import Iterable

BITOLAS_LONGITUDINAIS = (8., 10., 12.5, 16., 20., 25., 32.)
BITOLAS_TRANSVERSAIS = (5., 6.3, 8., 10., 12.5)
ESPACAMENTOS_ESTRIBOS = (5., 7.5, 10., 12.5, 15., 17.5, 20., 22.5, 25., 30.)


def validar_alternativas(valores:Iterable[float], nome:str) -> tuple[float, ...]:
    """Normaliza as alternativas de detalhamento.

    Args:

        valores: alternativas fornecidas pelo usuário
        nome: nome do parâmetro

    Returns:

        Tupla ordenada de valores positivos, finitos e distintos.

    Raises:

        ValueError: alternativas vazias ou inválidas
    """

    try:
        if isinstance(valores, (str, bytes)):
            raise ValueError
        itens = tuple(valores)
        if any(isinstance(v, (bool, str, bytes)) for v in itens):
            raise ValueError
        alternativas = tuple(sorted(set(float(v) for v in itens)))
    except (TypeError, ValueError, OverflowError) as erro:
        raise ValueError(f'{nome}: informe uma sequência de números positivos.') from erro

    if not alternativas or any(not isfinite(v) or v <= 0 for v in alternativas):
        raise ValueError(f'{nome}: informe valores positivos e finitos.')

    return alternativas
