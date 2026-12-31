"""O resumo de uma sapata reprovada por carga que o núcleo não calcula: a linha
aparece na tela e na tabela do memorial (GATE 2, ciclo 3)."""
import pytest

from ui.completo.envio_memorial import tabela_de_utilizacao
from ui.completo.leitura import linhas_do_resumo

from .test_nucleo_robustez import G, W, exemplo

CASOS = [
    ([G(200), W(-400, 30)], (), ("Carga do pilar, ELU-est W: traciona a sapata com "
                                "360,0 kN")),
    ([G(140), W(-100, 30)], (2, 2, 0.6), ("Carga do pilar, ELU-est W: momento sem "
                                         "compressão")),
    ([G(120, 200)], (1.4, 1.4, 0.6), "Carga do pilar, ELU-G: cai fora da base"),
]


@pytest.mark.parametrize("casos, geometria, texto", CASOS,
                         ids=["tracao", "momento", "fora"])
def test_a_carga_sem_calculo_reprova_no_resumo(casos, geometria, texto):
    s = exemplo(casos, *geometria)
    res = s.dimensionar()
    assert not res.aprovado
    da_tela = [x for x in linhas_do_resumo(res, False) if x.grupo == "Carga do pilar"]
    assert da_tela and all(x.ok is False for x in da_tela)
    for todas in (False, True):
        linhas = tabela_de_utilizacao(s, res, todas).linhas
        assert (texto, "–", "–", "–", "NÃO ATENDE") in linhas
        assert linhas[0][0].startswith("Carga do pilar")


def test_sapata_aprovada_nao_ganha_linha():
    s = exemplo([G(140), W(-100)], 2, 2, 0.6)
    linhas = tabela_de_utilizacao(s, s.dimensionar()).linhas
    assert not any(x[0].startswith("Carga do pilar") for x in linhas)
