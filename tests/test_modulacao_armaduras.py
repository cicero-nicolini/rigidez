"""Testes da modulação dos comprimentos das armaduras."""

import pytest
from src.modulacao_armaduras import comprimento_modulado


def test_modulacao_sem_espaco():
    with pytest.warns(UserWarning, match='Comprimento original mantido'):
        assert comprimento_modulado(0, 1013, 0, 1013) == (0, 1013)


def test_modulacao_com_espaco():
    assert comprimento_modulado(0, 1013, 0, 1015) == (0, 1015)


def test_modulacao_distribuida():
    assert comprimento_modulado(1, 1014, 0, 1015) == (0, 1015)


def test_comprimento_original_fora_dos_limites():
    with pytest.raises(ValueError, match='fora dos limites'):
        comprimento_modulado(0, 1013, 1, 1015)
