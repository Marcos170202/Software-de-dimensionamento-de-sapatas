"""O resumo de uma sapata reprovada nunca sai todo "Atende": o motivo tem linha na
tela e na tabela do memorial."""
from dataclasses import replace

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


def motivos(s, res):
    """As linhas que reprovam, na tela e no memorial."""
    return ([f"{x.grupo}: {x.nome}" for x in linhas_do_resumo(res, False) if x.ok is False],
            [x[0] for x in tabela_de_utilizacao(s, res).linhas if x[-1] == "NÃO ATENDE"])


def test_sapata_flexivel_tem_linha_de_rigidez():
    s = exemplo([G(300)], 4, 4, 0.9)
    res = s.dimensionar()
    assert not res.aprovado and not res.rigida
    assert motivos(s, res) == (["Rigidez: Classificação"], ["Rigidez: altura da sapata"])


def test_arranque_sem_ancoragem_tem_linha():
    s = exemplo([G(300)], 1.4, 1.4, 0.45)
    s.pilar = replace(s.pilar, phi_arranque_mm=25.0)
    res = s.dimensionar()
    assert not res.ancoragem_arranque["ok"]
    assert motivos(s, res) == (["Ancoragem das barras: Arranques do pilar"],
                               ["Ancoragem das barras: arranques do pilar"])


def test_motivo_sem_linha_propria_aparece_por_extenso():
    s = exemplo([G(300)], 2, 2, 0.8)
    res = s.dimensionar()
    assert res.aprovado and motivos(s, res) == ([], [])
    texto = "Um motivo novo do núcleo."
    res = replace(res, reprovacoes=[texto])
    assert motivos(s, res) == (["Dimensionamento: Reprovado"], [texto])


def test_base_levantada_aparece_mesmo_com_outra_reprovacao():
    """GATE 2 do pilarete, D11: o motivo sumia quando a tensão também reprovava."""
    s = exemplo([G(400, 260)], 1.6, 1.6, 0.6)
    res = s.dimensionar()
    assert any(r.startswith("Base comprimida") for r in res.reprovacoes)
    tela, memorial = motivos(s, res)
    assert "Tensão no solo: Pior combinação" in tela
    assert "Outros motivos: Base comprimida, mínimo" in tela
    assert "Base comprimida, mínimo" in memorial


def test_nao_convergiu_tem_linha():
    s = exemplo([G(300)], 2, 2, 0.8)
    res = replace(s.dimensionar(), convergiu=False)
    assert motivos(s, res) == (["Outros motivos: Dimensionamento automático"],
                               ["Dimensionamento automático: não convergiu"])


def test_ductilidade_tem_linha_mesmo_com_outros_motivos():
    s = exemplo([G(1500)], 2, 3, 0.3)
    res = s.dimensionar()
    acima = {r.split(":")[0] for r in res.reprovacoes if ": x/d" in r}
    assert acima and len(res.reprovacoes) > len(acima)
    linhas = [x[0] for x in tabela_de_utilizacao(s, res).linhas if "x/d" in x[0]]
    assert len(linhas) == len(acima)
    assert all("linha neutra x/d = 0," in x for x in linhas)
