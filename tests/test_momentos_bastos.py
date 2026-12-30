"""Método opcional de momento fletor segundo Bastos (2023).

Casos e tolerâncias de REQ-BASTOS-01 a 08 do `ruleset.yaml`. Os valores dos
exemplos são da apostila "Sapatas de fundação" (UNESP Bauru, out. 2023).
"""
import inspect
import itertools
import random

import pytest

from calc_core.sapata_isolada import momentos_bastos as mb
from calc_core.sapata_isolada.acoes import (
    CasoCarga,
    Combinacao,
    Esforcos,
    Pilar,
    TipoCombinacao,
    gerar_combinacoes,
)
from calc_core.sapata_isolada.geotecnia import Solo
from calc_core.sapata_isolada.materiais import Aco, Concreto
from calc_core.sapata_isolada.momentos import (
    campo_momentos,
    momento_unitario,
    plano_tensoes,
)
from calc_core.sapata_isolada.pdf import PDF, largura_texto
from calc_core.sapata_isolada.pranchas import (
    _como_ler,
    paginas_memorial,
    prancha_formas,
    prancha_momentos,
)
from calc_core.sapata_isolada.relatorio import memorial
from calc_core.sapata_isolada.sapata import (
    GeometriaImposta,
    OpcoesProjeto,
    Sapata,
)

METODOS = ("bastos_ceb70", "bastos_retangulos", "bastos_trapezios")
REL = 1e-4

# N, Mx, My, a, b, ap, bp
EX1 = (1750, 0, 0, 2.65, 2.05, 0.80, 0.20)
EX3 = (2240, 0, 140, 3.00, 2.20, 1.00, 0.20)
EX4 = (1144, 209, 308, 2.20, 2.00, 0.60, 0.40)
TRACAO = (1000, 0, 750, 3.00, 2.00, 0.40, 0.30)
ESTREITA = (1000, 0, 900, 2.80, 1.00, 0.40, 0.40)
UM_QUINTO = (1000, 0, 500, 2.80, 1.00, 0.40, 0.40)
CENTRADA = (2240, 0, 0, 3.00, 2.20, 1.00, 0.20)
MY_448 = (2240, 0, 448, 3.00, 2.20, 1.00, 0.20)


def combinacoes(*esforcos):
    elu = [Combinacao(f"ELU {i}", TipoCombinacao.ELU, e)
           for i, e in enumerate(esforcos, 1)]
    return [*elu, Combinacao("ELS", TipoCombinacao.ELS_RARA, esforcos[0] * (1 / 1.4))]


def sapata(caso, h, metodo=None, combs=None, **op):
    """Sapata com a geometria imposta e o vetor do ruleset como ELU."""
    N, Mx, My, a, b, ap, bp = caso
    op = {"modelo_armadura_rigida": "flexao", "verificar_recalque": False,
          "geometria_imposta": GeometriaImposta(a, b, h), **op}
    if metodo:
        op["metodo_momento"] = metodo
    return Sapata(Pilar(ap, bp), Solo(sigma_adm=300.0, hf=1.5), Concreto(25.0),
                  Aco(500.0), combs or combinacoes(Esforcos(N=N, Mx=Mx, My=My)),
                  0.045, OpcoesProjeto(**op))


def por_direcao(res):
    d = res.momento_bastos.direcoes
    return d["X"], d["Y"]


def ceb70(caso):
    return tuple(mb.momento_ceb70(*caso, d) for d in "XY")


def face(caso):
    a, b = caso[3:5]
    return (momento_unitario(*caso, "X") * b, momento_unitario(*caso, "Y") * a)


def areas(metodo, caso):
    N, Mx, My, a, b, ap, bp = caso
    N_eq, _ = mb.carga_uniformizada(N, Mx, My, a, b)
    if metodo == "bastos_retangulos":
        return (mb.momento_retangulos(N_eq, a, ap), mb.momento_retangulos(N_eq, b, bp))
    return (mb.momento_trapezios(N_eq, a, ap, b, bp),
            mb.momento_trapezios(N_eq, b, bp, a, ap))


def girar(caso):
    N, Mx, My, a, b, ap, bp = caso
    return N, My, Mx, b, a, bp, ap


def sortear(rng, limite):
    """Caso ao acaso; `limite` é a excentricidade máxima, em fração de lado/2."""
    a, b = rng.uniform(0.8, 5.0), rng.uniform(0.8, 5.0)
    N = rng.uniform(50.0, 5000.0)
    return (N, rng.uniform(-limite, limite) * N * b / 2.0,
            rng.uniform(-limite, limite) * N * a / 2.0, a, b,
            a * rng.uniform(0.1, 0.6), b * rng.uniform(0.1, 0.6))


# --------------------------------------------------------------------------- #
#  Casos de aceitação
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("caso, h, metodo, da_face, adotado, governa", [
    (EX1, 0.65, (360.574, 389.279), (282.518, 365.206), (360.574, 389.279),
     ("metodo", "metodo")),
    (EX3, 0.70, (539.678, 540.095), (409.630, 572.727), (539.678, 572.727),
     ("metodo", "face")),
    (EX4, 0.55, (316.924, 294.713), (351.807, 392.799), (351.807, 392.799),
     ("face", "face")),
    (TRACAO, 0.90, (656.418, 200.256), (606.453, 481.667), (656.418, 481.667),
     ("metodo", "face")),
    (ESTREITA, 0.60, (762.048, 64.800), (704.000, 168.000), (762.048, 168.000),
     ("metodo", "face")),
    (UM_QUINTO, 0.60, (496.533, 64.800), (454.321, 93.333), (496.533, 99.307),
     ("metodo", "um_quinto")),
], ids=["exemplo1", "exemplo3", "exemplo4", "tracao", "estreita", "um_quinto"])
def test_ceb70(caso, h, metodo, da_face, adotado, governa):
    res = sapata(caso, h, "bastos_ceb70").dimensionar()
    direcoes = por_direcao(res)
    assert res.momento_bastos.aplicado
    for m, ar, *esperado in zip(direcoes, res.armaduras, metodo, da_face,
                                adotado, governa):
        assert m.M_metodo == pytest.approx(esperado[0], rel=REL)
        assert m.M_padrao == pytest.approx(esperado[1], rel=REL)
        assert m.M_d == pytest.approx(esperado[2], rel=REL)
        assert m.governa == esperado[3]
        assert ar.Md == m.M_d
        assert m.combinacao == "ELU 1"


def test_ceb70_contra_os_valores_impressos():
    x, y = ceb70(EX1)
    assert x.M == pytest.approx(360.53, rel=5e-4)
    assert y.M == pytest.approx(389.24, rel=5e-4)
    assert (x.x_S1, y.x_S1) == pytest.approx((1.045, 0.955))
    x, y = ceb70(EX3)
    assert x.M == pytest.approx(540.59, rel=2e-3)
    assert y.M == pytest.approx(540.10, rel=5e-4)
    assert x.p_borda == pytest.approx(381.818, rel=REL)
    assert y.p_borda == y.p_S1 == pytest.approx(2240 / 6.6)


def test_exemplo_4_pressoes_e_valores_em_elu():
    N, Mx, My, a, b, *_ = EX4
    q0, kx, ky, _ = mb.plano_sem_tracao(N, Mx, My, a, b)
    vertices = [q0 + sx * kx * a / 2 + sy * ky * b / 2
                for sx in (1, -1) for sy in (1, -1)]
    assert vertices == pytest.approx([596.44, 307.77, 210.81, -77.85], abs=0.01)
    assert ceb70(EX4)[0].fracao_comprimida == pytest.approx(0.9728, abs=5e-5)
    k = 1.4 / 1.1
    elu = tuple(v * k for v in EX4[:3]) + EX4[3:]
    assert [m.M for m in ceb70(elu)] == pytest.approx([403.358, 375.090], rel=REL)


def test_tracao_em_uma_direcao_segue_a_eq_1_41():
    x, _ = ceb70(TRACAO)
    assert x.p_borda == pytest.approx(444.444, rel=REL)
    assert x.fracao_comprimida == pytest.approx(0.75)


@pytest.mark.parametrize("caso, metodo, esperado, adotado", [
    (CENTRADA, "bastos_retangulos", (560.000, 560.000), (560.000, 560.000)),
    (CENTRADA, "bastos_trapezios", (451.111, 345.333), (451.111, 509.091)),
    (EX3, "bastos_retangulos", (560.000, 560.000), (560.000, 572.727)),
    (EX3, "bastos_trapezios", (451.111, 345.333), (451.111, 572.727)),
    (MY_448, "bastos_retangulos", (627.200, 627.200), (627.200, 712.727)),
    (MY_448, "bastos_trapezios", (505.244, 386.773), (505.244, 712.727)),
])
def test_areas(caso, metodo, esperado, adotado):
    res = sapata(caso, 0.60, metodo).dimensionar()
    direcoes = por_direcao(res)
    assert [m.M_metodo for m in direcoes] == pytest.approx(esperado, rel=REL)
    assert [m.M_d for m in direcoes] == pytest.approx(adotado, rel=REL)
    assert [ar.Md for ar in res.armaduras] == [m.M_d for m in direcoes]
    for m in direcoes:
        assert m.governa == ("metodo" if m.M_metodo >= m.M_padrao else "face")
        assert m.N_eq == pytest.approx(2508.8 if caso is MY_448 else 2240.0)
        assert m.p_d == pytest.approx(m.N_eq / 6.6)


def test_limite_da_altura_util():
    caso = (1500, 0, 0, 1.60, 1.60, 0.60, 0.60)
    res = sapata(caso, 0.90, "bastos_ceb70").dimensionar()
    padrao = sapata(caso, 0.90).dimensionar()
    for m, ar, ar0 in zip(por_direcao(res), res.armaduras, padrao.armaduras):
        assert m.d_limite == ar.d_flexao == m.d_flexao == pytest.approx(0.75)
        assert (ar.d, ar.As_min, ar.lb_disponivel) == (
            ar0.d, ar0.As_min, ar0.lb_disponivel)
        assert ar.d > 0.75
        assert any(f"Direção {ar.direcao}: a altura útil" in av
                   and "1,5c = 0.750 m" in av for av in res.alertas)
    s = sapata(caso, 0.90, "bastos_ceb70")
    ar = res.armaduras[0]
    assert ar.As_calc == s._armadura_flexao_simples(ar.Md, 1.60, 0.75)[0]


# --------------------------------------------------------------------------- #
#  Recusas
# --------------------------------------------------------------------------- #
def conferir_recusa(caso, h, metodo, trecho, combs=None, **op):
    res = sapata(caso, h, metodo, combs, **op).dimensionar()
    padrao = sapata(caso, h, None, combs, **op).dimensionar()
    reg = res.momento_bastos
    assert not reg.aplicado and not res.aprovado
    assert any(trecho in m for m in reg.motivos), reg.motivos
    assert reg.avisos == [] and res.alertas == padrao.alertas
    assert res.reprovacoes == [*padrao.reprovacoes, reg.reprovacao]
    assert (res.a, res.b, res.h) == (padrao.a, padrao.b, padrao.h)
    assert res.armaduras == padrao.armaduras
    return res


@pytest.mark.parametrize("h, trecho", [
    (0.46, "direção X, balanço de 0.925 m maior que 2h = 0.920 m"),
    (1.86, "direção X, balanço de 0.925 m menor que h/2 = 0.930 m"),
])
def test_ceb70_fora_da_eq_1_25(h, trecho):
    conferir_recusa(EX1, h, "bastos_ceb70", trecho)


@pytest.mark.parametrize("h", [0.47, 1.85])
def test_ceb70_na_fronteira_da_eq_1_25(h):
    assert sapata(EX1, h, "bastos_ceb70").dimensionar().momento_bastos.aplicado


@pytest.mark.parametrize("h, placa_ou_bloco", [(0.46, "placa"), (1.86, "bloco")])
@pytest.mark.parametrize("direcao", ["X", "Y"])
def test_ceb70_confere_cada_direcao(h, placa_ou_bloco, direcao):
    # só uma direção sai do campo; a outra tem c = 0,925 -/+ 0,02
    c = {"X": 0.915, "Y": 0.915} if h < 1 else {"X": 0.935, "Y": 0.935}
    c[direcao] = 0.925
    caso = (1750, 0, 0, 0.80 + 2 * c["X"], 0.20 + 2 * c["Y"], 0.80, 0.20)
    res = conferir_recusa(caso, h, "bastos_ceb70", placa_ou_bloco)
    assert len(res.momento_bastos.motivos) == 1
    assert f"direção {direcao}" in res.momento_bastos.motivos[0]


@pytest.mark.parametrize("metodo", METODOS[1:])
@pytest.mark.parametrize("caso, h, op, trecho", [
    (EX1, 0.65, {}, "a sapata é rígida"),
    (CENTRADA, 0.70, {}, "a sapata é rígida (h = 0.700 m, limite de 0.667 m"),
    ((2240, 50, 50, *EX3[3:]), 0.60, {}, "excentricidade nas duas direções"),
    ((2240, 0, 2240 * 3 / 6 * 1.01, *EX3[3:]), 0.60, {}, "tração na base"),
    (EX3, 0.60, {"modelo_reacao": "elastico"}, "a reação do solo “elastico”"),
])
def test_areas_fora_do_campo(metodo, caso, h, op, trecho):
    conferir_recusa(caso, h, metodo, trecho, **op)


@pytest.mark.parametrize("metodo", METODOS[1:])
def test_areas_na_fronteira(metodo):
    # 0,65 ainda é flexível; 6e/L = 1 ainda não tem tração
    no_limite = (2240, 0, 2240 * 3 / 6, *EX3[3:])
    for caso, h in ((CENTRADA, 0.65), (no_limite, 0.60)):
        assert sapata(caso, h, metodo).dimensionar().momento_bastos.aplicado
    duas = combinacoes(Esforcos(N=2240, Mx=60), Esforcos(N=2240, My=60))
    assert sapata(EX3, 0.60, metodo, duas).dimensionar().momento_bastos.aplicado


@pytest.mark.parametrize("caso, op, trecho", [
    (EX1, {"modelo_reacao": "grelha"}, "a reação do solo “grelha”"),
    ((1750, 0, 1750 * 2.65 / 2, *EX1[3:]), {}, "a resultante sai da base"),
    ((1750, 1750 * 2.05, 0, *EX1[3:]), {}, "a resultante sai da base"),
])
def test_ceb70_outras_recusas(caso, op, trecho):
    conferir_recusa(caso, 0.65, "bastos_ceb70", trecho, **op)


@pytest.mark.parametrize("metodo", METODOS)
def test_recusa_sem_calculo(metodo):
    conferir_recusa(EX1, 0.08, metodo, "não houve cálculo de flexão")
    conferir_recusa(EX1, 0.65, metodo, "não houve cálculo de flexão",
                    combinacoes(Esforcos(N=-100)))


FORA = ("combinação {}, a resultante sai da base: não há equilíbrio com o solo só "
        "comprimido")
DESCOLA = ("combinação {}, quase toda a base descola: não foi possível equilibrar a "
           "pressão no solo só comprimido")


def quase_no_vertice(fx, fy):
    """Exemplo 1 com 2e/L igual a `fx` na direção X e a `fy` na Y."""
    N, _, _, a, b, *pilar = EX1
    return (N, fy * N * b / 2, fx * N * a / 2, a, b, *pilar)


@pytest.mark.parametrize("caso, motivo", [
    (quase_no_vertice(0.99, 0.99), DESCOLA),
    ((1000, 995, 960, 2.00, 2.00, 0.40, 0.40), DESCOLA),
    (quase_no_vertice(1.0, 0.0), FORA),
    (quase_no_vertice(0.0, 1.0), FORA),
])
def test_ceb70_separa_resultante_fora_de_base_descolada(caso, motivo):
    res = conferir_recusa(caso, 0.65, "bastos_ceb70", "")
    assert res.momento_bastos.motivos == [motivo.format("ELU 1")]


def test_ceb70_converge_com_quase_toda_a_base_descolada():
    res = sapata(quase_no_vertice(0.95, 0.95), 0.65, "bastos_ceb70").dimensionar()
    assert res.momento_bastos.aplicado
    assert por_direcao(res)[0].fracao_comprimida == pytest.approx(0.005, abs=5e-4)


def test_ceb70_cita_a_pior_combinacao_de_cada_motivo():
    casos = [quase_no_vertice(f, g) for f, g in
             ((0.99, 0.99), (0.995, 0.99), (1.1, 0.0), (0.0, 1.3), (0.0, 0.0))]
    combs = combinacoes(*(Esforcos(N=N, Mx=Mx, My=My) for N, Mx, My, *_ in casos))
    motivos = sapata(EX1, 0.65, "bastos_ceb70", combs
                     ).dimensionar().momento_bastos.motivos
    assert motivos == [FORA.format("ELU 4"), DESCOLA.format("ELU 2")]


def test_recusa_cita_a_combinacao_mais_desfavoravel():
    combs = combinacoes(Esforcos(N=2240, Mx=10, My=10), Esforcos(N=2240, Mx=90, My=90),
                        Esforcos(N=2240))
    motivos = sapata(EX3, 0.60, "bastos_trapezios", combs
                     ).dimensionar().momento_bastos.motivos
    assert motivos == [("combinação ELU 2, excentricidade nas duas direções: a "
                        "fonte não trata esse caso")]


@pytest.mark.parametrize("metodo", METODOS[1:])
def test_dimensionamento_automatico_sempre_recusa_areas(metodo):
    for N in (400, 1500, 3000):
        caso = (N, 0, 0, 0, 0, 0.40, 0.30)
        conferir_recusa(caso, 0, metodo, "a sapata é rígida", geometria_imposta=None)


def test_geometria_intermediaria_fora_do_campo_nao_deixa_rastro():
    s = Sapata(Pilar(0.20, 0.20), Solo(sigma_adm=150.0, hf=1.5), Concreto(25.0),
               Aco(500.0), combinacoes(Esforcos(N=60)), 0.10,
               OpcoesProjeto(h_minima=0.10, h0_minima=0.10, verificar_recalque=False,
                             metodo_momento="bastos_ceb70"))
    historico, avaliar = [], s._avaliar

    def espiar(*args):
        saida = avaliar(*args)
        historico.append(s.momento_bastos.aplicado)
        return saida

    s._avaliar = espiar
    res = s.dimensionar()
    assert historico == [False, True]
    assert res.momento_bastos.aplicado and res.momento_bastos.motivos == []
    assert not any("não aplicado" in t for t in res.alertas + res.reprovacoes)


# --------------------------------------------------------------------------- #
#  Avisos e combinação com os outros modelos
# --------------------------------------------------------------------------- #
def test_avisos_do_metodo_aplicado():
    res = sapata(MY_448, 0.60, "bastos_trapezios").dimensionar()
    avisos = res.momento_bastos.avisos
    assert len(avisos) == 3
    assert ("dá 386.8 kN·m, menos que os 712.7 kN·m da face do pilar" in avisos[0]
            and "nenhum método opcional reduz o momento do critério padrão" in avisos[0]
            and "equilíbrio" not in avisos[0])
    assert "22.6.2.3-a)" in avisos[1]
    assert avisos[2] == ("Combinação ELU 1: a pressão foi uniformizada em 380.1 kPa, "
                         "critério do Exemplo 5 de Bastos (2023).")
    assert all(res.alertas.count(av) == 1 for av in avisos)
    centrada = sapata(CENTRADA, 0.60, "bastos_trapezios").dimensionar()
    assert not any("uniformizada" in av for av in centrada.alertas)


def test_aviso_de_um_quinto():
    avisos = sapata(UM_QUINTO, 0.60, "bastos_ceb70").dimensionar().momento_bastos.avisos
    assert ("Direção Y: o momento subiu para 99.3 kN·m, 1/5 do da outra direção "
            "(Bastos, 1.6.5.1).") in avisos
    assert not any("Foi adotado o da face" in av for av in avisos)


def test_com_bielas_o_metodo_e_so_comparacao():
    res = sapata(EX1, 0.65, "bastos_ceb70", modelo_armadura_rigida="bielas"
                 ).dimensionar()
    padrao = sapata(EX1, 0.65, modelo_armadura_rigida="bielas").dimensionar()
    assert res.momento_bastos.aplicado
    assert res.reprovacoes == padrao.reprovacoes
    assert res.aprovado == padrao.aprovado
    assert any("é só comparação" in al for al in res.alertas)
    for ar, ar0 in zip(res.armaduras, padrao.armaduras):
        assert ar.modelo == "bielas"
        assert (ar.As_calc, ar.As_adot, ar.n_barras) == (
            ar0.As_calc, ar0.As_adot, ar0.n_barras)
        assert ar.Md > ar0.Md


def test_com_bielas_a_ductilidade_do_metodo_nao_reprova(monkeypatch):
    s = sapata(EX1, 0.65, "bastos_ceb70", modelo_armadura_rigida="bielas")
    original = s._armadura_flexao_simples

    def limitada(Md, bw, d):
        As, xd, _ = original(Md, bw, d)
        return As, xd, Md < (370.0 if bw == 2.65 else 300.0)

    monkeypatch.setattr(s, "_armadura_flexao_simples", limitada)
    res = s.dimensionar()
    assert res.armaduras[0].Md > 300.0 and res.armaduras[1].Md > 370.0
    assert all(ar.dominio_ok for ar in res.armaduras)


def test_sapata_flexivel_nao_avisa_sobre_bielas():
    res = sapata(EX1, 0.55, "bastos_ceb70", modelo_armadura_rigida="bielas"
                 ).dimensionar()
    assert not res.rigida and res.momento_bastos.aplicado
    assert [ar.modelo for ar in res.armaduras] == ["flexao", "flexao"]
    assert not any("só comparação" in t
                   for t in res.momento_bastos.avisos + res.alertas)


@pytest.mark.parametrize("modelo", ["flexao", "envoltoria"])
def test_com_flexao_ou_envoltoria_o_momento_entra_na_armadura(modelo):
    res = sapata(EX1, 0.65, "bastos_ceb70", modelo_armadura_rigida=modelo).dimensionar()
    assert not any("só comparação" in al for al in res.alertas)
    s = sapata(EX1, 0.65)
    for ar, largura in zip(res.armaduras, (2.05, 2.65)):
        As = s._armadura_flexao_simples(ar.Md, largura, ar.d_flexao)[0]
        assert ar.As_flexao == As
        assert ar.As_calc == (As if modelo == "flexao" else max(As, ar.As_bielas))


def test_envoltoria_da_reacao_do_solo_entra_no_piso():
    padrao = sapata(EX1, 0.65, modelo_reacao="envoltoria").dimensionar()
    res = sapata(EX1, 0.65, "bastos_ceb70", modelo_reacao="envoltoria").dimensionar()
    for m, ar in zip(por_direcao(res), padrao.armaduras):
        assert m.M_padrao == ar.Md
        assert m.M_d == max(m.M_metodo, m.M_padrao)


def test_forcas_horizontais_sao_levadas_a_base():
    com_h = combinacoes(Esforcos(N=2240, Hx=200))
    res = sapata(EX3, 0.70, "bastos_ceb70", com_h).dimensionar()
    assert por_direcao(res)[0].M_metodo == pytest.approx(539.678, rel=REL)

    # Mx na base = 30 + 100·0,70 = 100 kN·m
    com_h = combinacoes(Esforcos(N=2240, Mx=30, Hy=100))
    x, y = por_direcao(sapata(EX3, 0.70, "bastos_ceb70", com_h).dimensionar())
    assert (x.M_metodo, y.M_metodo) == pytest.approx((493.733, 585.328), rel=REL)
    assert (x.M_padrao, y.M_padrao) == pytest.approx((418.788, 552.292), rel=REL)


def test_governa_a_pior_combinacao_e_ignora_tracao_do_pilar():
    combs = combinacoes(Esforcos(N=1000), Esforcos(N=1750), Esforcos(N=-500))
    x, y = por_direcao(sapata(EX1, 0.65, "bastos_ceb70", combs).dimensionar())
    assert x.combinacao == y.combinacao == "ELU 2"
    assert x.M_metodo == pytest.approx(360.574, rel=REL)


# --------------------------------------------------------------------------- #
#  Propriedades
# --------------------------------------------------------------------------- #
def test_plano_sem_tracao_equilibra_a_carga():
    rng = random.Random(1)
    com_tracao = 0
    for _ in range(2000):
        N, Mx, My, a, b, *_ = sortear(rng, 0.9)
        p = mb.plano_sem_tracao(N, Mx, My, a, b)
        base = mb._retangulo(-a / 2, a / 2, -b / 2, b / 2)
        A, Sx, Sy, Ixx, Iyy, Ixy = mb._integrais(mb._recortar(base, *p[:3]))
        assert p.q0 * A + p.kx * Sx + p.ky * Sy == pytest.approx(N, rel=1e-8)
        assert p.q0 * Sx + p.kx * Ixx + p.ky * Ixy == pytest.approx(My, abs=1e-8 * N * a)
        assert p.q0 * Sy + p.kx * Ixy + p.ky * Iyy == pytest.approx(Mx, abs=1e-8 * N * b)
        if p.fracao_comprimida == 1.0:
            assert p[:3] == plano_tensoes(N, Mx, My, a, b)
        com_tracao += p.fracao_comprimida < 1.0
    assert 500 < com_tracao < 2000


def test_plano_sem_tracao_igual_a_eq_1_41():
    for e in (0.51, 0.75, 1.2, 1.45):
        p = mb.plano_sem_tracao(1000, 0, 1000 * e, 3.0, 2.0)
        assert p.q0 + p.kx * 1.5 == pytest.approx(2 * 1000 / (3 * 2.0 * (1.5 - e)))
        assert p.ky == pytest.approx(0.0, abs=1e-9)


def test_ceb70_forma_fechada_igual_a_integral():
    rng = random.Random(2)
    for _ in range(300):
        caso = sortear(rng, 0.16)
        N, Mx, My, a, b, *_ = caso
        x, _ = ceb70(caso)
        plano = mb.plano_sem_tracao(N, Mx, My, a, b)
        assert plano.fracao_comprimida == 1.0
        assert mb._momento_na_area(plano, a, b, x.x_S1) == pytest.approx(x.M)


@pytest.mark.parametrize("metodo", METODOS)
def test_simetria_linearidade_e_sinal(metodo):
    def calc(caso):
        if metodo == "bastos_ceb70":
            return [m.M for m in ceb70(caso)]
        return list(areas(metodo, caso))

    rng = random.Random(3)
    for _ in range(200):
        caso = sortear(rng, 0.8 if metodo == "bastos_ceb70" else 0.3)
        if metodo != "bastos_ceb70":
            caso = (caso[0], 0.0, *caso[2:])
        N, Mx, My, *geo = caso
        x, y = calc(caso)
        assert calc(girar(caso)) == pytest.approx([y, x])
        assert calc((3 * N, 3 * Mx, 3 * My, *geo)) == pytest.approx([3 * x, 3 * y])
        for sx, sy in itertools.product((1, -1), repeat=2):
            assert calc((N, sx * Mx, sy * My, *geo)) == pytest.approx([x, y])


def test_simetria_na_sapata_inteira():
    for metodo, h in zip(METODOS, (0.70, 0.60, 0.60)):
        x, y = por_direcao(sapata(EX3, h, metodo).dimensionar())
        x2, y2 = por_direcao(sapata(girar(EX3), h, metodo).dimensionar())
        for m, m2 in ((x, y2), (y, x2)):
            assert m.M_metodo == pytest.approx(m2.M_metodo)
            assert m.M_d == pytest.approx(m2.M_d)
            assert m.governa == m2.governa


def test_carga_centrada_retangulos_e_ceb70_contra_a_face():
    rng = random.Random(4)
    for _ in range(300):
        N, _, _, a, b, ap, bp = sortear(rng, 0.0)
        caso = (N, 0, 0, a, b, ap, bp)
        for M_ret, s1, m_face in zip(areas("bastos_retangulos", caso), ceb70(caso),
                                     face(caso)):
            assert M_ret >= m_face
            assert s1.M >= m_face
    fino = (1000, 0, 0, 2.0, 2.0, 1e-6, 1e-6)
    assert [m.M for m in ceb70(fino)] == pytest.approx(face(fino), rel=1e-5)


def test_ceb70_nunca_fica_abaixo_do_equilibrio_na_face():
    rng = random.Random(5)
    for _ in range(500):
        N, Mx, My, a, b, ap, _ = caso = sortear(rng, 0.85)
        plano = mb.plano_sem_tracao(N, Mx, My, a, b)
        equilibrio = mb._momento_na_area(plano, a, b, (a - ap) / 2.0)
        assert ceb70(caso)[0].M >= equilibrio * (1.0 - 1e-9)


def test_momento_adotado_nunca_abaixo_do_padrao():
    rng = random.Random(6)
    aplicados = 0
    for _ in range(300):
        N, Mx, My, a, b, ap, bp = sortear(rng, 0.7)
        h = rng.uniform(0.2, 1.2)
        for metodo in METODOS:
            mx = Mx if metodo == "bastos_ceb70" else 0.0
            caso = (N, mx, My, a, b, ap, bp)
            m_face = dict(zip("XY", face(caso)))
            reg = mb.avaliar_metodo(metodo, [mb.CargaBase("c", N, mx, My)], a, b, h,
                                    ap, bp, m_face, {"X": h, "Y": h},
                                    rigida=False, h_necessario=0.0)
            aplicados += reg.aplicado
            for d, m in reg.direcoes.items():
                assert m.M_d >= m_face[d]
                if reg.aplicado:
                    assert m.M_d >= m.M_metodo
    assert aplicados > 200


# --------------------------------------------------------------------------- #
#  Padrão intacto e limites do escopo
# --------------------------------------------------------------------------- #
def test_metodo_desconhecido():
    with pytest.raises(ValueError, match="Método de momento desconhecido"):
        sapata(EX1, 0.65, "bastos")


@pytest.mark.parametrize("geometria", [None, GeometriaImposta(3.0, 2.2, 0.55)])
@pytest.mark.parametrize("reacao", ["rigido", "elastico", "grelha", "envoltoria"])
@pytest.mark.parametrize("armadura", ["bielas", "flexao", "envoltoria"])
def test_padrao_omitido_igual_ao_explicito(geometria, reacao, armadura):
    op = {"geometria_imposta": geometria, "modelo_reacao": reacao,
          "modelo_armadura_rigida": armadura}
    omitido = sapata(EX3, 0, **op)
    explicito = sapata(EX3, 0, "face_pilar", **op)
    r1, r2 = omitido.dimensionar(), explicito.dimensionar()
    assert repr(r1.para_dicionario()) == repr(r2.para_dicionario())
    assert memorial(r1, omitido) == memorial(r2, explicito)
    assert r1.metodo_momento == "face_pilar" and r1.momento_bastos is None
    assert all(ar.d_flexao == ar.d for ar in r1.armaduras)
    assert "Bastos" not in memorial(r1, omitido)


@pytest.mark.parametrize("casos, op, geometria, armaduras", [
    ([CasoCarga("G", Esforcos(N=600, Mx=15, My=8)),
      CasoCarga.acidental("Q", Esforcos(N=180, Mx=6)),
      CasoCarga.vento("W", Esforcos(My=45, Hx=18))], {}, (2.15, 2.0, 0.65),
     [(258.1367516350761, 0.0010711980268971208, 16),
      (186.98363372093021, 0.0008501417910447761, 18)]),
    ([CasoCarga("G", Esforcos(N=500, Mx=60, My=260, Hx=20))],
     {"geometria_imposta": GeometriaImposta(3.0, 2.2, 0.55),
      "modelo_reacao": "envoltoria", "modelo_armadura_rigida": "flexao"},
     (3.0, 2.2, 0.55),
     [(450.5675064491201, 0.0021270164907379466, 18),
      (271.65362624184826, 0.0012987431295824572, 21)]),
])
def test_padrao_igual_ao_de_antes_da_opcao(casos, op, geometria, armaduras):
    """Números da versão anterior a `metodo_momento`, com as correções da v24:
    bielas integradas sem células e base levantada em equilíbrio."""
    res = Sapata(Pilar(0.30, 0.50), Solo(250.0, 18.0, 1.5, 30.0), Concreto(30),
                 Aco(500), gerar_combinacoes(casos), 0.045,
                 OpcoesProjeto(**op)).dimensionar()
    assert (res.a, res.b, res.h) == geometria
    for ar, (Md, As, n) in zip(res.armaduras, armaduras):
        assert ar.Md == pytest.approx(Md, rel=1e-12)
        assert ar.As_calc == pytest.approx(As, rel=1e-12)
        assert ar.n_barras == n


def test_modulo_nao_trata_de_cortante():
    fonte = inspect.getsource(mb)
    assert "cortante" not in fonte.lower()
    assert not [n for n in dir(mb) if n.lower().startswith(("v_", "cort"))]
    assert "[rule:" not in fonte


# --------------------------------------------------------------------------- #
#  Memorial em texto
# --------------------------------------------------------------------------- #
def test_memorial_mostra_os_dois_numeros_e_quem_governa():
    s = sapata(EX3, 0.70, "bastos_ceb70")
    texto = memorial(s.dimensionar(), s)
    assert "Momento fletor: Seção S1 do CEB-70, segundo Bastos (2023)" in texto
    assert "BASTOS, P. S. Sapatas de fundação." in texto
    x, y = texto.split("6. ARMADURAS")[1].split("Direção Y:")[:2]
    assert "539.7 kN.m   (Bastos, eq. 1.27)" in x and "409.6 kN.m" in x
    assert "Governa ............. o método" in x
    assert "540.1 kN.m" in y and "572.7 kN.m   (critério do software)" in y
    assert "a face do pilar, piso do software" in y


def test_memorial_da_recusa():
    s = sapata(EX1, 0.65, "bastos_trapezios")
    texto = memorial(s.dimensionar(), s)
    assert texto.count("Calculado na face do pilar: o método escolhido não foi "
                       "aplicado.") == 2
    assert "Momento fletor:" not in texto
    assert "não aplicado: a sapata é rígida" in texto


def test_memorial_mostra_a_altura_util_limitada():
    s = sapata((1500, 0, 0, 1.60, 1.60, 0.60, 0.60), 0.90, "bastos_ceb70")
    linha = ("    d usado na flexão ... 0.750 m   (limite de 1,5c; o x/d acima usa "
             "este valor)")
    assert memorial(s.dimensionar(), s).split("\n").count(linha) == 2
    s = sapata(EX3, 0.70, "bastos_ceb70")
    assert "d usado na flexão" not in memorial(s.dimensionar(), s)


def test_memorial_mostra_que_um_quinto_governa():
    s = sapata(UM_QUINTO, 0.60, "bastos_ceb70")
    y = memorial(s.dimensionar(), s).split("6. ARMADURAS")[1].split("Direção Y:")[1]
    assert ("Governa ............. 1/5 do momento da outra direção "
            "(Bastos, 1.6.5.1)") in y
    assert "M_d ................. 99.3 kN.m" in y


# --------------------------------------------------------------------------- #
#  Pranchas em PDF
# --------------------------------------------------------------------------- #
class Espia(PDF):
    """PDF que guarda os textos escritos: (x, y, texto, tamanho)."""

    def __init__(self):
        super().__init__()
        self.textos = []

    def texto(self, x, y, txt, tamanho=8.0, *args, **kwargs):
        self.textos.append((x, y, txt, tamanho))
        super().texto(x, y, txt, tamanho, *args, **kwargs)


def folha_1(s):
    res = s.dimensionar()
    geo = s._geometria_volumes(res.a, res.b, res.h, res.h0)
    pdf = Espia()
    prancha_formas(pdf, res, {"at": geo["at"], "bt": geo["bt"], "ap": s.pilar.ap,
                              "bp": s.pilar.bp, "hf": 1.5, "cobrimento": 0.045},
                   "Obra", "-", "1/1")
    return res, pdf


def test_folha_1_traz_a_recusa_inteira_na_faixa_livre():
    combs = combinacoes(Esforcos(N=1750, Mx=1750 * 2.05))
    combs[0].nome = "1,4·(G1 + G2) + 1,4·(Q + 0,6·W) + 0,84·T"
    s = sapata(EX1, 1.95, "bastos_ceb70", combs, modelo_reacao="elastico")
    res, pdf = folha_1(s)
    assert len(res.momento_bastos.motivos) == 4
    # faixa entre a linha do cabeçalho (y = 270) e os títulos das vistas (y = 252)
    avisos = [t for t in pdf.textos if 256.0 < t[1] < 269.0]
    assert " ".join(t[2] for t in avisos) == " ".join(
        f"*** NÃO ATENDE: {m}" for m in (res.reprovacoes[0], res.reprovacoes[-1]))
    for x, _, txt, tam in avisos:
        assert x + 1.08 * largura_texto(txt, tam) <= pdf.largura - 10.0
    alturas = [y for _, y, *_ in avisos]
    assert all(cima - baixo >= 2.7 for cima, baixo in itertools.pairwise(alturas))


def test_folha_1_nao_repete_a_recusa_quando_ela_e_a_unica():
    s = sapata((1000, 0, 0, *EX1[3:]), 0.65, "bastos_trapezios")
    res, pdf = folha_1(s)
    assert res.reprovacoes == [res.momento_bastos.reprovacao]
    texto = " ".join(t[2] for t in pdf.textos)
    assert texto.count("NÃO ATENDE") == 1 and res.reprovacoes[0] in texto


COMO_LER_PADRAO = [
    "Momento por unidade de largura do balanço, com a pressão do solo",
    "da combinação última governante. A seção de referência é a face do",
    "pilar (prática de engenharia, não item normativo): sob o pilar o",
    "valor é mantido no patamar da face, e não cresce. A armadura é",
    "dimensionada pela faixa de borda mais solicitada. O mapa é de uma só",
    "combinação, e o M_d adotado é o maior entre todas as últimas."]
TETO = ("parte da base levanta, e o momento da face foi limitado à carga toda na "
        "borda. O M_d adotado não é o pico do mapa.")
MODELO = "o M_d adotado vem do modelo de reação do solo, e não do mapa."


def como_ler(s):
    res = s.dimensionar()
    pdf = Espia()
    prancha_momentos(pdf, res, campo_momentos(s, res, nx=5, ny=5), "Obra", "-", "1/1")
    linhas = [t for t in pdf.textos if t[0] == 218 and t[1] < 85.0]
    # tudo dentro do quadro, de x = 215 a 387 e y = 50 a 94
    assert all(t[1] > 51.0 and t[0] + largura_texto(t[2], t[3]) < 387.0 for t in linhas)
    return [t[2] for t in linhas]


def test_folha_de_momentos_explica_o_momento_adotado():
    assert como_ler(sapata(EX3, 0.70)) == COMO_LER_PADRAO
    texto = " ".join(como_ler(sapata(EX3, 0.70, "bastos_ceb70")))
    assert "pico do mapa" not in texto
    assert "Seção S1 do CEB-70, segundo Bastos (2023)." in texto
    assert "Governa: direção X, o método; direção Y, a face do pilar." in texto
    assert "direção Y, 1/5 da outra direção." in " ".join(
        como_ler(sapata(UM_QUINTO, 0.60, "bastos_ceb70")))
    levanta = como_ler(sapata((1000, 700, 1050, 3.0, 2.0, 0.4, 0.3), 0.90))
    assert levanta == [*COMO_LER_PADRAO, f"Exceção nas direções X e Y: {TETO}"]
    assert como_ler(sapata(EX1, 0.65, "bastos_trapezios")) == [
        *COMO_LER_PADRAO,
        "Calculado na face do pilar: o método escolhido não foi aplicado."]


def test_folha_de_momentos_sem_excecao_com_o_mapa_de_outra_combinacao():
    """Mapa na combinação de X; o M_d de Y vem de outra, sem ser exceção."""
    casos = [CasoCarga("G", Esforcos(N=1000)),
             CasoCarga.vento("WX", Esforcos(My=250)),
             CasoCarga.vento("WY", Esforcos(Mx=150))]
    s = sapata((0, 0, 0, 3.0, 2.0, 0.2, 0.5), 0.90, combs=gerar_combinacoes(casos))
    assert como_ler(s) == COMO_LER_PADRAO
    res = s.dimensionar()
    assert res.armaduras[1].Md == pytest.approx(335.2, abs=0.05)
    assert campo_momentos(s, res).my_max * 3.0 == pytest.approx(322.4, abs=0.05)


@pytest.mark.parametrize("reacao, metodo, excecoes", [
    ("grelha", "face_pilar", [f"Exceção na direção Y: {TETO}",
                              f"Exceção na direção X: {MODELO}"]),
    ("grelha", "bastos_ceb70", [      # as nove linhas que o quadro tem de caber
        f"Exceção na direção Y: {TETO}", f"Exceção na direção X: {MODELO}",
        "Calculado na face do pilar: o método escolhido não foi aplicado."]),
    ("rigido", "face_pilar", [f"Exceção nas direções X e Y: {TETO}"]),
])
def test_cada_direcao_cai_em_no_maximo_uma_excecao(reacao, metodo, excecoes):
    casos = [CasoCarga("G", Esforcos(N=1000, Mx=428.7, My=939.1))]
    s = sapata((0, 0, 0, 3.0, 1.0, 0.4, 0.3), 1.10, metodo, gerar_combinacoes(casos),
               modelo_reacao=reacao, modelo_armadura_rigida="flexao")
    assert como_ler(s) == [*COMO_LER_PADRAO, *excecoes]


def test_excecao_do_modelo_vale_para_as_duas_direcoes():
    res = sapata(EX3, 0.70).dimensionar()
    for ar in res.armaduras:
        ar.modelo_do_momento = "elastico"
    assert _como_ler(res)[6:] == [f"Exceção nas direções X e Y: {MODELO}"]
    # com o método aplicado o texto já diz de onde vem o M_d
    res = sapata(EX3, 0.70, "bastos_ceb70").dimensionar()
    for ar in res.armaduras:
        ar.modelo_do_momento = "elastico"
    assert "Exceção" not in " ".join(_como_ler(res))


def test_memorial_em_pdf_nao_corta_linhas():
    s = sapata(EX1, 0.65, "bastos_trapezios")
    res = s.dimensionar()
    pdf = Espia()
    paginas_memorial(pdf, memorial(res, s), "Obra", "-", 1, 1)
    linhas = [t[2] for t in pdf.textos if t[3] == 6.2]
    assert max(map(len, linhas)) <= 118
    assert res.momento_bastos.reprovacao in " ".join(" ".join(linhas).split())
