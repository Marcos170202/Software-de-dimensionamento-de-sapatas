"""Solo em blocos: tensões, malha, afundamento e quadros da animação.

Casos e tolerâncias de REQ-BLOCOS-01 a 09 do `ruleset.yaml` v22 e de REQ-BLOCOS-10. Os valores de
referência são do a2, por cargas pontuais somadas (0,001 kPa) e, no
afundamento, por conta escrita à parte (0,001 mm).
"""
import ast
import copy
import dataclasses
import inspect
import math
import random
import sys
import time
from itertools import pairwise
from types import SimpleNamespace

import pytest

from calc_core.sapata_isolada import solo_blocos as sb
from calc_core.sapata_isolada.acoes import (
    CasoCarga,
    Combinacao,
    Esforcos,
    Pilar,
    TipoCombinacao,
    gerar_combinacoes,
)
from calc_core.sapata_isolada.geotecnia import (
    Camada,
    PerfilGeotecnico,
    Solo,
    TipoSubstrato,
    acrescimo_tensao_centro,
    largura_equivalente,
)
from calc_core.sapata_isolada.materiais import Aco, Concreto
from calc_core.sapata_isolada.recalques import AnaliseRecalque
from calc_core.sapata_isolada.sapata import GeometriaImposta, OpcoesProjeto, Sapata

RARA, QP, ELU = TipoCombinacao.ELS_RARA, TipoCombinacao.ELS_QP, TipoCombinacao.ELU
KPA = MM = 1e-3

# a, b, N, Mx, My
U = (2.0, 2.0, 800, 0, 0)
C2 = (3.0, 2.0, 1500, 100, 300)
C3 = (3.0, 2.0, 1000, 0, 750)
C4 = (2.2, 2.0, 1144, 209, 308)


# --------------------------------------------------------------------------- #
#  Apoio
# --------------------------------------------------------------------------- #
def pressao(caso, alivio=0.0):
    a, b, N, Mx, My = caso
    p, motivo = sb._pressao_da_carga(sb.CargaServico("c", QP, N, Mx, My), a, b, alivio)
    assert motivo == ""
    return p


def perfil_s(OCR=1.0, **argila):
    dados = {"Cc": 0.30, "Cs": 0.05, "e0": 1.0, "OCR": OCR, **argila}
    return PerfilGeotecnico([
        Camada("Aterro", 1.5, TipoSubstrato.ATERRO, 17, 19, nspt=6),
        Camada("Areia média", 1.0, TipoSubstrato.GRANULAR, 18, 20, Es=30000),
        Camada("Argila mole", 2.0, TipoSubstrato.COESIVO, 16, 17, **dados),
        Camada("Areia compacta", 4.0, TipoSubstrato.GRANULAR, 19, 21, Es=80000),
    ], nivel_agua=3.0)


def analise(cargas, a=3.0, b=2.0, perfil=None, hf=1.5, gamma=18.0, **op):
    """Análise com os esforços (N, Mx, My[, tipo]) já na base."""
    combs = [Combinacao(f"S{i}", c[3] if len(c) > 3 else QP,
                        Esforcos(N=c[0], Mx=c[1], My=c[2]))
             for i, c in enumerate(cargas)]
    solo = Solo(sigma_adm=300.0, gamma_solo=gamma, hf=hf, perfil=perfil)
    return sb.AnaliseBlocos(SimpleNamespace(solo=solo, combinacoes=combs),
                            SimpleNamespace(a=a, b=b, h=0.6, peso_proprio=0.0), **op)


def no_vertice(an, valores, x, y, z):
    m = an.malha
    i, j, k = (min(range(len(s)), key=lambda n: abs(s[n] - v))
               for s, v in ((m.xs, x), (m.ys, y), (m.zs, z)))
    assert (m.xs[i], m.ys[j], m.zs[k]) == pytest.approx((x, y, z), abs=1e-9)
    return valores[(k * len(m.ys) + j) * len(m.xs) + i]


def perfil_com_interface(z):
    """γ 18, sem N.A., base a 1,50 m e uma interface a z da base."""
    return PerfilGeotecnico([Camada("Cima", 1.5 + z, Es=30000),
                             Camada("Baixo", 10.0, Es=30000)])


def sapata_real():
    casos = [
        CasoCarga("G", Esforcos(N=800, Mx=30, My=60)),
        CasoCarga.acidental("Q", Esforcos(N=250, Mx=10)),
        CasoCarga.vento("W", Esforcos(My=120, Hx=40, Hy=15)),
    ]
    solo = Solo(sigma_adm=300.0, hf=1.5, perfil=perfil_s())
    s = Sapata(Pilar(0.4, 0.3), solo, Concreto(25.0), Aco(500.0),
               gerar_combinacoes(casos), 0.045,
               OpcoesProjeto(geometria_imposta=GeometriaImposta(3.0, 2.0, 0.6)))
    return s, s.dimensionar()


@pytest.fixture(scope="module")
def c2c3():
    return analise([C2[2:], C3[2:]], perfil=perfil_s())


# --------------------------------------------------------------------------- #
#  Campo contínuo
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("caso, plano, fracao, pico", [
    (U, (200, 0, 0), 1.0, 200),
    (C2, (250, 66.6667, 50), 1.0, 400),
    (C3, (148.1481, 197.5309, 0), 0.75, 444.444),
    (C4, (259.2935, 175.2862, 144.3338), 0.97277, 596.442),
])
def test_plano_de_pressoes(caso, plano, fracao, pico):
    p = pressao(caso)
    assert (p.q0, p.kx, p.ky) == pytest.approx(plano, abs=1e-3)
    assert p.fracao_comprimida == pytest.approx(fracao, abs=1e-5)
    assert max(p.q0 + p.kx * x + p.ky * y for x, y in p.poligono
               ) == pytest.approx(pico, abs=KPA)


REFERENCIA = {
    "U": (U, (185.9730, 140.1772, 67.2215, 21.6166, 49.4581, 46.4933, 79.9764,
              79.9764, 11.2736)),
    "C2": (C2, (237.8201, 193.6434, 107.0729, 38.2989, 90.4683, 79.9317, 128.0185,
                75.3871, 18.2915)),
    "C3": (C3, (142.2258, 118.9786, 68.5881, 25.2001, 95.3111, 79.4494, 138.4774,
                8.8231, 19.9474)),
    "C4": (C4, (243.0465, 187.5454, 93.1256, 30.5965, 123.9003, 100.1571, 146.1178,
                62.9175, 20.9853)),
}


@pytest.mark.parametrize("nome", REFERENCIA)
def test_tensoes_contra_cargas_pontuais(nome):
    caso, esperado = REFERENCIA[nome]
    a, b = caso[:2]
    pontos = [(0, 0, 0.5), (0, 0, 1), (0, 0, 2), (0, 0, 4), (a / 2, b / 2, 0.5),
              (a / 2, b / 2, 1), (a / 2, 0, 1), (-a / 2, 0, 1), (a / 2 + 1, 0, 1)]
    p = pressao(caso)
    assert [sb.acrescimo_tensao_ponto(p, *q) for q in pontos
            ] == pytest.approx(esperado, abs=KPA)


def holl(lx, ly, z):
    """Fator de canto de Holl, retângulo lx x ly; ímpar em lx e em ly."""
    r1, r2 = lx * lx + z * z, ly * ly + z * z
    r3 = math.sqrt(lx * lx + ly * ly + z * z)
    return (math.atan(lx * ly / (z * r3))
            + lx * ly * z / r3 * (1 / r1 + 1 / r2)) / (2 * math.pi)


def test_formula_de_holl_por_superposicao():
    rng = random.Random(7)
    for _ in range(500):
        a, b, z = rng.uniform(0.6, 6), rng.uniform(0.6, 6), rng.uniform(0.05, 12)
        x, y = rng.uniform(-1.5 * a, 1.5 * a), rng.uniform(-1.5 * b, 1.5 * b)
        soma = sum(holl(lx, ly, z) for lx in (a / 2 - x, a / 2 + x)
                   for ly in (b / 2 - y, b / 2 + y))
        base = sb._retangulo(-a / 2, a / 2, -b / 2, b / 2)
        assert sb.influencia_poligono(base, x, y, z)[0] == pytest.approx(soma, abs=1e-10)


def test_centro_igual_ao_nucleo():
    rng = random.Random(3)
    for _ in range(200):
        a, b, z = rng.uniform(0.6, 6), rng.uniform(0.6, 6), rng.uniform(0.05, 12)
        base = sb._retangulo(-a / 2, a / 2, -b / 2, b / 2)
        assert 150 * sb.influencia_poligono(base, 0, 0, z)[0] == pytest.approx(
            acrescimo_tensao_centro(150, a, b, z), rel=1e-10)


@pytest.mark.parametrize("caso", [C2, C3, C4])
@pytest.mark.parametrize("z", [0.5, 2.0])
def test_equilibrio_em_plano_horizontal(caso, z):
    a, b, N, Mx, My = caso
    q_a = 25.5
    p = pressao(caso, q_a)
    # x = senh(u): trapézio em malha que vai a 200 m, fina junto da base
    us = [-6 + 0.1 * i for i in range(121)]
    eixo = [(math.sinh(u), 0.1 * math.cosh(u)) for u in us]
    F = Fx = Fy = 0.0
    for x, px in eixo:
        for y, py in eixo:
            f = sb.acrescimo_tensao_ponto(p, x, y, z) * px * py
            F, Fx, Fy = F + f, Fx + f * x, Fy + f * y
    assert F == pytest.approx(N - q_a * a * b, rel=1e-4)
    assert Fx == pytest.approx(My, rel=1e-4)
    assert Fy == pytest.approx(Mx, rel=1e-4, abs=1e-4 * N)


def test_simetrias():
    rng = random.Random(11)
    for caso in (C2, C3, C4):
        a, b, N, Mx, My = caso
        p = pressao(caso, 20)
        trocado = pressao((b, a, N, My, Mx), 20)
        espelho_x = pressao((a, b, N, Mx, -My), 20)
        espelho_y = pressao((a, b, N, -Mx, My), 20)
        for _ in range(20):
            x, y, z = rng.uniform(-3, 3), rng.uniform(-3, 3), rng.uniform(0.1, 5)
            v = pytest.approx(sb.acrescimo_tensao_ponto(p, x, y, z), abs=1e-8)
            assert sb.acrescimo_tensao_ponto(trocado, y, x, z) == v
            assert sb.acrescimo_tensao_ponto(espelho_x, -x, y, z) == v
            assert sb.acrescimo_tensao_ponto(espelho_y, x, -y, z) == v


def test_continuidade_na_base():
    p = pressao(C2)
    for x, y in ((0, 0), (1.2, -0.7), (-1.4, 0.9)):
        assert sb.acrescimo_tensao_ponto(p, x, y, 1e-6) == pytest.approx(
            sb.acrescimo_tensao_ponto(p, x, y, 0), rel=1e-3)
    # borda e vértice: o limite z -> 0 é a metade e a quarta parte
    assert sb.acrescimo_tensao_ponto(p, 1.5, 0, 1e-6) == pytest.approx(350 / 2, rel=1e-3)
    assert sb.acrescimo_tensao_ponto(p, 1.5, 1, 1e-6) == pytest.approx(400 / 4, rel=1e-3)
    assert sb.acrescimo_tensao_ponto(p, 1.5, 1, 0) == pytest.approx(400)
    assert sb.acrescimo_tensao_ponto(p, 1.6, 0, 0) == 0
    # arredondamento da coordenada não tira da base um ponto da borda
    assert sb.acrescimo_tensao_ponto(p, 1.5 + 1e-12, 0, 0) == pytest.approx(350)


def test_onde_a_base_descola_so_resta_o_alivio():
    p = pressao(C3, 25.5)
    assert sb.acrescimo_tensao_ponto(p, -1.5, 1, 0) == -25.5
    assert sb.acrescimo_tensao_ponto(p, -1.5, -1, 0) == -25.5


def test_dominio_do_ponto():
    p = pressao(C2)
    for ruim in (p._replace(a=0), p._replace(b=-1), p._replace(alivio=-1)):
        with pytest.raises(ValueError):
            sb.acrescimo_tensao_ponto(ruim, 0, 0, 1)
    for z in (-1e-9, -1, math.nan):
        with pytest.raises(ValueError):
            sb.acrescimo_tensao_ponto(p, 0, 0, z)
        with pytest.raises(ValueError):
            sb.influencia_poligono(p.poligono, 0, 0, z)
    with pytest.raises(ValueError, match="anti-horário"):
        sb.influencia_poligono(p.poligono[::-1], 0, 0, 1)
    with pytest.raises(ValueError, match="anti-horário"):
        sb.influencia_poligono(p.poligono[:2], 0, 0, 1)


# --------------------------------------------------------------------------- #
#  Malha
# --------------------------------------------------------------------------- #
def forma(m):
    return tuple(len(s) - 1 for s in (m.xs, m.ys, m.zs))


def test_malha_com_interfaces():
    m = sb.montar_malha(3, 2, 1.5, perfil_s())
    assert forma(m) == (20, 16, 7)
    assert m.zs == pytest.approx((0, 0.2599, 0.5874, 1, 1.5198, 2.1748, 3, 4), abs=5e-5)
    assert m.xs[10:] == pytest.approx(
        (0, 0.25, 0.5, 0.75, 1, 1.25, 1.5, 1.8133, 2.3229, 3.1518, 4.5), abs=5e-5)
    assert m.xs == tuple(-x for x in reversed(m.xs))
    assert m.camadas == (1, 1, 1, 2, 2, 2, 3)


def test_malha_sem_interface():
    m = sb.montar_malha(2.2, 2, 1.5)
    assert forma(m) == (18, 16, 7)
    assert m.zs == pytest.approx(
        (0, 0.2585, 0.5838, 0.9932, 1.5085, 2.1569, 2.9730, 4), abs=5e-5)
    assert m.camadas == (None,) * 7
    assert forma(sb.montar_malha(20, 1, 1.5)) == (32, 16, 7)


def test_malha_com_muitas_camadas_respeita_o_teto():
    perfil = PerfilGeotecnico([Camada("Topo", 1.5, Es=1e4)] + [
        Camada(f"c{i}", 0.10, Es=1e4) for i in range(39)] + [Camada("Fundo", 5, Es=1e4)])
    m = sb.montar_malha(2, 2, 1.5, perfil)
    assert forma(m) == (12, 12, 40)
    assert m.camadas == tuple(range(1, 41))


def test_malha_nao_passa_do_fim_da_sondagem():
    for camadas in ((4.5,), (2.0, 2.5)):
        perfil = PerfilGeotecnico([Camada("A", e, Es=1e4) for e in camadas])
        for profundidade in (None, 6.0, 8.0):
            m = sb.montar_malha(3, 2, 1.5, perfil, profundidade)
            assert m.zs[-1] == 3.0
    assert sb.montar_malha(3, 2, 1.5, perfil_s(), 8.0).zs[-1] == 7.0


def test_divisoes_da_base_e_teto():
    # blocos de B/2: 2 divisões no lado menor, elevadas ao mínimo de 4
    m = sb.montar_malha(3, 2, 1.5, divisoes=2)
    assert [y for y in m.ys if abs(y) <= 1] == [-1, -0.5, 0, 0.5, 1]
    # o teto é aceito quando a malha tem exatamente aquele número de blocos
    m = sb.montar_malha(2.2, 2, 1.5)
    assert sb.montar_malha(2.2, 2, 1.5, teto_blocos=2016) == m
    assert sb.montar_malha(2.2, 2, 1.5, teto_blocos=2015) != m


def test_nenhum_bloco_atravessa_interface():
    rng = random.Random(5)
    for _ in range(100):
        hf = rng.uniform(0.5, 3)
        perfil = PerfilGeotecnico([Camada(str(i), rng.uniform(0.2, 3), Es=1e4)
                                   for i in range(rng.randint(3, 8))])
        if perfil.profundidade_total - hf < 0.1:
            continue
        a, b = rng.uniform(0.6, 5), rng.uniform(0.6, 5)
        B = min(a, b)
        m = sb.montar_malha(a, b, hf, perfil, rng.uniform(2, 4) * B)
        assert all(u < v for s in m[:3] for u, v in pairwise(s))
        for _, fundo, _ in perfil.limites():
            assert not any(z0 + 1e-6 < fundo - hf < z1 - 1e-6
                           for z0, z1 in pairwise(m.zs))
        assert {0.0, a / 2, -a / 2} <= set(m.xs)
        assert {0.0, b / 2, -b / 2} <= set(m.ys)
        assert m.xs[-1] == pytest.approx(a / 2 + 1.5 * B)


def test_recusas_da_malha():
    for p in (3.99, 8.01):
        with pytest.raises(ValueError, match="2B a 4B"):
            sb.montar_malha(3, 2, 1.5, profundidade=p)
    assert sb.montar_malha(3, 2, 1.5, profundidade=8.0).zs[-1] == 8.0
    with pytest.raises(ValueError):
        sb.montar_malha(0, 2, 1.5)
    with pytest.raises(ValueError):
        sb.montar_malha(3, 2, 1.5, divisoes=1)
    with pytest.raises(ValueError, match="teto"):
        sb.montar_malha(3, 2, 1.5, teto_blocos=50)
    with pytest.raises(ValueError, match="termina acima"):
        sb.montar_malha(3, 2, 8.5, perfil_s())


def test_interface_colada_na_base_ou_repetida_nao_vira_bloco():
    perfil = PerfilGeotecnico([
        Camada("A", 1.5 + 5e-7, Es=1e4), Camada("B", 1.0, Es=1e4),
        Camada("nula", 0.0, Es=1e4), Camada("C", 9.0, Es=1e4)])
    m = sb.montar_malha(3, 2, 1.5, perfil)
    assert min(v - u for u, v in pairwise(m.zs)) > 0.1
    assert set(m.camadas) == {1, 3}


# --------------------------------------------------------------------------- #
#  Combinações
# --------------------------------------------------------------------------- #
def test_cargas_na_base_iguais_as_do_nucleo():
    s, res = sapata_real()
    cargas = sb.cargas_de_servico(s, res)
    assert [c.nome for c in cargas] == [
        c.nome for c in s.combinacoes if c.tipo is not ELU]
    raras = [c for c in cargas if c.tipo is RARA]
    assert [(c.nome, c.N, c.Mx, c.My) for c in raras] == [
        (t.combinacao, t.N_total, t.Mx_base, t.My_base) for t in res.tensoes]


def test_combinacao_ultima_e_recusada():
    an = analise([C2[2:]])
    an.cargas[0] = an.cargas[0]._replace(tipo=ELU)
    with pytest.raises(ValueError, match="combinações de serviço"):
        an.campo(0)
    assert analise([(*C2[2:], ELU), C2[2:]]).cargas[0].tipo is QP


def test_combinacoes_recusadas_ficam_na_lista():
    an = analise([(0, 0, 0), (-10, 0, 0), (100, 0, 150), (100, -100, 0),
                  C2[2:]], perfil=perfil_s())
    assert [an.campo(i).motivo for i in range(5)] == [
        "sem compressão na base", "sem compressão na base",
        "a resultante sai da base", "a resultante sai da base", ""]
    for i in range(4):
        c = an.campo(i)
        assert (c.pressao, c.dsigma, c.afundamento, c.maximos) == (None, [], None, [])
        with pytest.raises(ValueError, match="Sem tensões"):
            an.bloco(c, 0, 0, 0)
    final = list(an.envoltoria())[-1]
    assert final.excluidas == [(f"S{i}", an.campo(i).motivo) for i in range(4)]
    assert set(final.governante) == {4}


def test_sem_equilibrio_calculavel(monkeypatch):
    monkeypatch.setattr(sb, "plano_sem_tracao", lambda *_: None)
    an = analise([C2[2:]])
    assert an.campo(0).motivo == (
        "quase toda a base descola; não há equilíbrio calculável")
    (unico,) = an.envoltoria()
    assert (unico.total, unico.calculadas, unico.dsigma) == (0, 0, [])
    assert unico.excluidas == [("S0", an.campo(0).motivo)]


def test_esforcos_iguais_sao_calculados_uma_vez(monkeypatch):
    chamadas = []
    original = sb._acrescimos
    monkeypatch.setattr(sb, "_acrescimos",
                        lambda *a: chamadas.append(1) or original(*a))
    an = analise([(*C2[2:], RARA), (*C2[2:], QP)], perfil=perfil_s())
    c0 = an.campo(0)
    chamadas_do_primeiro = len(chamadas)
    c1 = an.campo(1)
    assert len(chamadas) == chamadas_do_primeiro
    assert len(an.cargas) == 2 and c0.dsigma == c1.dsigma
    assert {m.combinacao for m in c1.maximos} == {"S1"}
    assert c0.notas == [("Na argila, o afundamento supõe esta carga agindo por "
                          "muitos anos, o que não vale para o vento.")]
    assert c0.avisos == c1.avisos == c1.notas == []
    assert an.campo(0) is c0


def test_avisos_da_combinacao():
    an = analise([C3[2:], (120, 0, 0)], perfil=perfil_s())
    assert an.campo(0).avisos == [
        ("Só 75.0 % da base encosta no solo. A pressão foi refeita sem tração; o "
         "pico é de 444.4 kPa.")]
    assert an.campo(1).avisos == [
        "A pressão média não passa do alívio da escavação (25.5 kPa)."]
    # pressão média igual ao alívio também avisa
    assert analise([(27.0 * 6, 0, 0)]).campo(0).avisos == [
        "A pressão média não passa do alívio da escavação (27.0 kPa)."]


MEYERHOF = ("A verificação de tensão na base usa a área efetiva de Meyerhof e "
            "mostra outro valor.")


def test_nota_de_meyerhof():
    so_97 = ("Só 97.3 % da base encosta no solo. A pressão foi refeita sem tração; "
             "o pico é de 596.4 kPa.")
    an = analise([(*C4[2:], RARA), (*C4[2:], QP)], 2.2, 2.0)
    assert an.campo(0).avisos == an.campo(1).avisos == [so_97]
    assert (an.campo(0).notas, an.campo(1).notas) == ([MEYERHOF], [])
    # abaixo de 6e/L = 0,02 o núcleo trata como flexão numa direção só
    an = analise([(1000, 6.6, 750, RARA), (1000, 6.7, 750, RARA)])
    assert [an.campo(i).notas for i in (0, 1)] == [[], [MEYERHOF]]


def test_fracao_menor_que_um_nunca_sai_como_100():
    an = analise([(1000, 0, 500.2)])
    assert 0.999 < an.campo(0).pressao.fracao_comprimida < 1.0
    assert an.campo(0).avisos[0].startswith("Só 99.9 % da base")


# --------------------------------------------------------------------------- #
#  Blocos e camadas
# --------------------------------------------------------------------------- #
BLOCOS = [
    ((10, 8, 0), 27.839, (238.781, 266.620), (147.172, 175.011)),
    ((15, 11, 1), 33.126, (157.622, 190.748), (167.290, 200.416)),
    ((4, 4, 0), 27.839, (75.289, 103.128), (-20.936, 6.904)),
    ((10, 8, 3), 47.659, (155.327, 202.986), (97.800, 145.459)),
    ((15, 11, 6), 67.880, (33.432, 101.312), (25.466, 93.346)),
]


@pytest.mark.parametrize("ijk, s_v0, c2, c3", BLOCOS)
def test_blocos(c2c3, ijk, s_v0, c2, c3):
    for n, esperado in enumerate((c2, c3)):
        lido = c2c3.bloco(c2c3.campo(n), *ijk)
        assert (lido["dsigma"], lido["sigma_v"]) == pytest.approx(esperado, abs=KPA)
        assert lido["sigma_v0"] == pytest.approx(s_v0, abs=KPA)
        assert lido["sob_a_base"] and lido["afundamento"] is not None


def test_leitura_do_bloco(c2c3):
    lido = c2c3.bloco(c2c3.campo(0), 15, 11, 1)
    assert set(lido) == {"x0", "x1", "y0", "y1", "z0", "z1", "camada", "dsigma",
                         "sigma_v0", "sigma_v", "sob_a_base", "afundamento",
                         "resultado"}
    assert lido["resultado"] is True
    assert (lido["x0"], lido["x1"], lido["y0"], lido["y1"]) == (1.25, 1.5, 0.75, 1.0)
    assert lido["camada"] == "Areia média"
    fora = c2c3.bloco(c2c3.campo(0), 16, 8, 0)
    assert fora["sob_a_base"] is False and fora["afundamento"] is None
    for ijk in ((20, 0, 0), (0, 16, 0), (0, 0, 7), (-1, 0, 0)):
        with pytest.raises(IndexError):
            c2c3.bloco(c2c3.campo(0), *ijk)
    with pytest.raises(IndexError):
        c2c3.campo(2)
    with pytest.raises(IndexError):
        c2c3.campo(-1)


def test_campo_de_outra_malha(c2c3):
    outro = analise([C4[2:]], 2.2, 2.0)
    for campo in (outro.campo(0), sb.quadro(None, outro.campo(0), 0.5),
                  next(outro.envoltoria())):
        with pytest.raises(ValueError, match=r"^O campo é de outra malha\.$"):
            c2c3.bloco(campo, 0, 0, 0)


# --- maior acréscimo por camada
def no_aceite(valor, referencia):
    """Até 0,5 % ou 0,2 kPa abaixo da varredura fina e nunca acima dela."""
    return (referencia - max(0.005 * abs(referencia), 0.2) <= valor
            <= referencia + 1e-3)


@pytest.mark.parametrize("n, esperado", [
    (0, [("Areia média", 0, 374.500), ("Argila mole", 1, 191.523),
         ("Areia compacta", 3, 55.800)]),
    (1, [("Areia média", 0, 418.944), ("Argila mole", 1, 177.218),
         ("Areia compacta", 3, 39.736)]),
])
def test_maximo_por_camada(c2c3, n, esperado):
    campo = c2c3.campo(n)
    perfil = perfil_s()
    assert [(m.camada, m.combinacao) for m in campo.maximos] == [
        (nome, f"S{n}") for nome, _, _ in esperado]
    for m, (_, z, ds) in zip(campo.maximos, esperado):
        assert m.z_topo == pytest.approx(z)
        assert no_aceite(m.dsigma, ds)
        assert m.dsigma == pytest.approx(
            sb.acrescimo_tensao_ponto(campo.pressao, m.x, m.y, m.z_topo), abs=1e-9)
        assert m.sigma_v0 == pytest.approx(perfil.tensao_vertical_efetiva(1.5 + z))
        assert m.sigma_v == m.sigma_v0 + m.dsigma
    na_base = campo.maximos[0]
    assert (na_base.x, na_base.y) == ((1.5, 1), (1.5, 0))[n]
    assert na_base.dsigma == pytest.approx(esperado[0][2], abs=KPA)


@pytest.mark.parametrize("My, Mx, z, fracao, ds, x, y", [
    (750, 500, 0.50, 0.50, 435.028, 1.066, 0.631),
    (1200, 0, 0.10, 0.30, 859.512, 1.380, 0),
    (1200, 0, 0.05, 0.30, 945.726, 1.422, 0),
])
def test_maximo_fora_dos_vertices(My, Mx, z, fracao, ds, x, y):
    campo = analise([(1000, Mx, My)], perfil=perfil_com_interface(z)).campo(0)
    assert campo.pressao.fracao_comprimida == pytest.approx(fracao, abs=5e-3)
    m = campo.maximos[1]
    assert no_aceite(m.dsigma, ds)
    assert (m.x, m.y) == pytest.approx((x, y), abs=0.03)


def varredura(p, z, malha):
    """Maior Δσz no plano z: malha fina, ampliada nos 3 melhores máximos locais."""
    def grade(xs, ys):
        return {(i, j): (sb.acrescimo_tensao_ponto(p, x, y, z), x, y)
                for i, x in enumerate(xs) for j, y in enumerate(ys)}

    def linha(u, v, n):
        return [u + (v - u) * k / n for k in range(n + 1)]
    n = 40
    x0, x1, y0, y1 = malha.xs[0], malha.xs[-1], malha.ys[0], malha.ys[-1]
    g = grade(linha(x0, x1, n), linha(y0, y1, n))
    locais = sorted((v for (i, j), v in g.items() if all(
        v[0] >= g.get((i + di, j + dj), v)[0]
        for di in (-1, 0, 1) for dj in (-1, 0, 1))), reverse=True)[:3]
    maior = locais[0][0]
    for v in locais:
        dx, dy = (x1 - x0) / n, (y1 - y0) / n
        while max(dx, dy) > z / 200:
            _, x, y = v
            v = max(grade(linha(max(x0, x - dx), min(x1, x + dx), 8),
                          linha(max(y0, y - dy), min(y1, y + dy), 8)).values())
            dx, dy = dx / 4, dy / 4
        maior = max(maior, v[0])
    return maior


def test_maximo_contra_varredura_fina():
    rng = random.Random(29)
    conferidos = 0
    while conferidos < 12:
        a, b, z = rng.uniform(1, 4), rng.uniform(1, 4), rng.uniform(0.05, 2)
        N = rng.uniform(60, 400) * a * b
        carga = (N, N * b * rng.uniform(-0.45, 0.45), N * a * rng.uniform(-0.45, 0.45))
        an = analise([carga], a, b, perfil_com_interface(z))
        if an.campo(0).motivo:
            continue
        m = an.campo(0).maximos[-1]
        ref = varredura(an.campo(0).pressao, m.z_topo, an.malha)
        assert ref <= 0.2 if m.dsigma is None else no_aceite(m.dsigma, ref)
        conferidos += 1


def test_empate_fica_com_o_ponto_perto_do_eixo():
    an = analise([(1200, 0, 0)], perfil=perfil_s())
    assert all((m.x, m.y) == (0, 0) for m in an.campo(0).maximos)


def test_camada_sem_acrescimo():
    an = analise([(120, 0, 0), (40, 20, 0)], perfil=perfil_s())
    perfil = perfil_s()
    for i in range(2):
        for m in an.campo(i).maximos:
            assert (m.x, m.y, m.dsigma, m.sigma_v, m.combinacao) == (
                None, None, None, None, "")
            assert m.sigma_v0 == pytest.approx(
                perfil.tensao_vertical_efetiva(1.5 + m.z_topo))
    assert [p.maximos for p in an.envoltoria()] == [an.campo(0).maximos] * 2


def test_acrescimo_de_ate_0_05_kpa_conta_como_nenhum():
    # base a 1,5 m, γ 18: alívio de 27 kPa e pressão uniforme pouco acima dele
    for excesso, sem in ((0.0499, True), (0.0501, False)):
        (m,) = analise([((27 + excesso) * 6, 0, 0)]).campo(0).maximos
        assert (m.dsigma is None) is sem


@pytest.mark.parametrize("ordem", [(0, 1), (1, 0)])
def test_na_envoltoria_camada_com_valor_ganha_de_camada_sem(ordem):
    casos = [(120, 0, 0), C2[2:]]
    an = analise([casos[i] for i in ordem], perfil=perfil_s())
    final = list(an.envoltoria())[-1]
    com_valor = ordem.index(1)
    assert final.maximos == an.campo(com_valor).maximos
    assert {m.combinacao for m in final.maximos} == {f"S{com_valor}"}


def test_sem_perfil():
    an = analise([C4[2:]], 2.2, 2.0)
    c = an.campo(0)
    assert forma(an.malha) == (18, 16, 7)
    assert c.pressao.alivio == 27
    for ijk, ds in (((8, 8, 0), 230.694), ((12, 11, 0), 438.897),
                    ((4, 4, 0), -20.591), ((8, 8, 6), 34.696)):
        lido = an.bloco(c, *ijk)
        assert lido["dsigma"] == pytest.approx(ds, abs=KPA)
        assert lido["sigma_v0"] is lido["sigma_v"] is lido["afundamento"] is None
        assert lido["camada"] == "Solo sem perfil"
    (m,) = c.maximos
    assert (m.camada, m.sigma_v0, m.sigma_v) == ("Solo sem perfil", None, None)
    assert an.sigma_v0 is None and c.afundamento is None and c.plano_sapata is None
    assert an.motivo_sem_deformacao == (
        "Sem perfil do solo não há deformação a mostrar. As tensões continuam válidas.")


def test_tensao_final_nunca_negativa():
    rng = random.Random(23)
    for _ in range(15):
        N = rng.uniform(30, 900)
        casos = [(N, N * rng.uniform(-0.9, 0.9), N * rng.uniform(-1.3, 1.3))
                 for _ in range(3)]
        an = analise(casos, perfil=perfil_s())
        for i in range(3):
            c = an.campo(i)
            if not c.motivo:
                assert min(s + d for s, d in zip(an.sigma_v0, c.dsigma)) >= -1e-9
                assert all(m.sigma_v is None or m.sigma_v >= -1e-9
                           for m in c.maximos)


def test_envoltoria(c2c3):
    passos = list(c2c3.envoltoria())
    assert [(p.calculadas, p.total) for p in passos] == [(1, 2), (2, 2)]
    assert passos[0].dsigma == c2c3.campo(0).dsigma
    final = passos[-1]
    m = c2c3.malha
    nx, ny = len(m.xs) - 1, len(m.ys) - 1
    assert [final.governante[(k * ny + j) * nx + i] for (i, j, k), *_ in BLOCOS
            ] == [0, 1, 0, 0, 0]
    assert [x.combinacao for x in final.maximos] == ["S1", "S0", "S0"]
    assert final.excluidas == []
    # cada passo é um retrato: o consumidor não altera os seguintes
    assert passos[0].excluidas is not final.excluidas
    assert passos[0].governante == [0] * len(final.governante)
    lido = c2c3.bloco(final, 15, 11, 1)
    assert lido["dsigma"] == pytest.approx(167.290, abs=KPA)
    assert lido["afundamento"] is None


def test_no_empate_a_envoltoria_fica_com_a_primeira():
    an = analise([(*C2[2:], RARA), (*C2[2:], QP)], perfil=perfil_s())
    final = list(an.envoltoria())[-1]
    assert set(final.governante) == {0}
    assert {m.combinacao for m in final.maximos} == {"S0"}


def test_envoltoria_e_o_maior_dos_campos():
    casos = [C2[2:], (0, 0, 0), C3[2:], (900, -300, 200), (1100, 50, -400)]
    an = analise(casos, perfil=perfil_s())
    final = list(an.envoltoria())[-1]
    assert an._base_nas_colunas is None            # a envoltória não afunda
    validos = {i: an.campo(i) for i in (0, 2, 3, 4)}
    for n, (v, g) in enumerate(zip(final.dsigma, final.governante)):
        assert v == max(c.dsigma[n] for c in validos.values())
        assert validos[g].dsigma[n] == v
    for n, m in enumerate(final.maximos):
        assert m.dsigma == pytest.approx(
            max(c.maximos[n].dsigma for c in validos.values()), rel=1e-9)
    assert (final.calculadas, final.total) == (4, 4)
    assert final.excluidas == [("S1", "sem compressão na base")]


# --------------------------------------------------------------------------- #
#  Afundamento
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("OCR, c2, c3", [
    (1, (143.4450, 93.1720, 62.8664, 136.4650, 0.5430),
     (101.1937, 86.1075, 17.0121, 97.3290, 0.3346)),
    (2, (68.1875, 24.8153, 11.4830, 61.2075, 0.5430),
     (33.1065, 21.8938, 2.9505, 29.2418, 0.3346)),
])
def test_afundamento(OCR, c2, c3):
    an = analise([C2[2:], C3[2:]], perfil=perfil_s(OCR))
    pontos = [(0, 0, 0), (1.5, 1, 0), (-1.5, -1, 0), (0, 0, 1), (0, 0, 3)]
    for n, esperado in enumerate((c2, c3)):
        w = an.campo(n).afundamento
        for ponto, valor in zip(pontos, esperado):
            assert 1000 * no_vertice(an, w, *ponto) == pytest.approx(valor, abs=MM)


@pytest.mark.parametrize("OCR, esperado", [(1, (50.8680, 50.4765)),
                                           (2, (8.8688, 8.7886))])
def test_afundamento_fora_da_base(monkeypatch, OCR, esperado):
    # (2,5; 0; 0) não é vértice da malha: a coluna é calculada à parte
    an = analise([C2[2:], C3[2:]], perfil=perfil_s(OCR))
    for n in range(2):
        an.campo(n)
    an._planta, an._base_nas_colunas = [(2.5, 0.0)], None
    monkeypatch.setattr(an, "_plano_da_sapata", lambda w: None)
    for n, valor in enumerate(esperado):
        w, _, _ = an._colunas(an.malha, an.campo(n).pressao)
        assert 1000 * w[0] == pytest.approx(valor, abs=MM)


def test_plano_da_sapata_e_fator(c2c3):
    c = c2c3.campo(0)
    assert [1000 * v for v in c.plano_sapata] == pytest.approx(
        (120.5775, 11.4561, 5.6824), abs=MM)
    assert 1000 * max(c.afundamento) == pytest.approx(147.165, abs=MM)
    assert max(c.afundamento) == no_vertice(c2c3, c.afundamento, 0.5, 0, 0)
    assert sb.fator_de_desenho([c], 2.0) == 2


def perfil_aleatorio(rng):
    camadas = []
    for i in range(rng.randint(2, 6)):
        tipo = rng.choice(list(TipoSubstrato))
        camada = Camada(str(i), rng.choice((0.5, 1.0, rng.uniform(0.3, 4))), tipo,
                        rng.uniform(15, 20), rng.uniform(17, 22),
                        Es=rng.uniform(3e3, 1e5))
        if tipo is TipoSubstrato.COESIVO and rng.random() < 0.8:
            camada.Cc, camada.e0 = rng.uniform(0.05, 0.8), rng.uniform(0.5, 2)
            camada.OCR = rng.choice((1.0, rng.uniform(1, 5)))
        camadas.append(camada)
    na = rng.choice((None, rng.uniform(0, 6)))
    return PerfilGeotecnico(camadas, na)


def test_centro_fecha_com_o_recalque_do_nucleo():
    rng = random.Random(41)
    conferidos = 0
    while conferidos < 150:
        perfil, hf = perfil_aleatorio(rng), rng.choice((0.5, 1.0, 1.5, 2.0))
        if perfil.profundidade_total - hf < 0.05:
            continue
        a, b = rng.choice((1.0, 1.5, 2.0, 2.5)), rng.uniform(0.6, 3)
        N = rng.uniform(20, 500) * a * b
        fx, fy = rng.uniform(-0.49, 0.49), rng.uniform(-0.49, 0.49)
        momento = (N * fy * b / 6, N * fx * a / 6)
        an = analise([(N, 0, 0), (N, *momento)], a, b, perfil, hf)
        nucleo = AnaliseRecalque(perfil, a, b, hf, N / (a * b)).executar()
        esperado = nucleo.recalque_imediato_mm + nucleo.recalque_adensamento_mm
        for i in range(2):
            assert an.campo(i).pressao.fracao_comprimida == 1.0
            # direto das colunas: aqui há casos com ε > 0,5, que não se desenham
            w0 = no_vertice(an, an._colunas(an.malha, an.campo(i).pressao)[0], 0, 0, 0)
            assert 1000 * w0 == pytest.approx(esperado, rel=1e-9, abs=1e-12)
        conferidos += 1


def test_afundamento_nao_aumenta_com_a_profundidade(c2c3):
    n = len(c2c3.malha.xs) * len(c2c3.malha.ys)
    for i in range(2):
        w = c2c3.campo(i).afundamento
        assert all(u >= v for u, v in zip(w, w[n:]))
        assert set(w[-n:]) == {0.0}
        assert min(w) >= 0.0


def test_afundamento_nulo_abaixo_de_2b():
    an = analise([C2[2:]], perfil=PerfilGeotecnico([Camada("Areia", 20, Es=3e4)]),
                 profundidade=8.0)
    n = len(an.malha.xs) * len(an.malha.ys)
    w = an.campo(0).afundamento
    for k, z in enumerate(an.malha.zs):
        nivel = w[k * n:(k + 1) * n]
        assert (max(nivel) > 0.0) if z < 4.0 else (max(nivel) == 0.0)


def test_rocha_nao_deforma():
    perfil = PerfilGeotecnico([Camada("Rocha", 10, TipoSubstrato.ROCHA)])
    an = analise([C2[2:]], perfil=perfil)
    c = an.campo(0)
    assert an.motivo_sem_deformacao == ""
    assert set(c.afundamento) == {0.0} and c.deformacao_max == 0.0
    assert sb.fator_de_desenho([c], 2.0) == 1


def test_deformacao_recusada_sem_dado():
    perfil = perfil_s(Cc=None)
    perfil.camadas[1].Es = 0.0
    an = analise([(*C2[2:], RARA)], perfil=perfil)
    assert an.motivo_sem_deformacao == (
        "Faltam dados de deformação em: Areia média, Argila mole. Informe Es ou "
        "N_SPT; na argila, Cc e e0.")
    c = an.campo(0)
    assert c.afundamento is None and c.plano_sapata is None
    assert c.dsigma == analise([C2[2:]], perfil=perfil_s()).campo(0).dsigma
    assert c.avisos == []


def test_avisos_da_deformacao():
    an = analise([C2[2:]], perfil=perfil_s(Cc=None, Es=5000))
    assert an.motivo_sem_deformacao == ""
    assert an.avisos_deformacao == [
        "Camada Argila mole: sem Cc e e0, tratada como elástica."]
    assert an.avisos == []

    perfil = perfil_s(C_alpha=0.01)
    perfil.camadas.pop()
    perfil.nivel_agua = 0.5
    an = analise([C2[2:]], perfil=perfil)
    assert an.avisos == [
        "A sondagem termina a 3.00 m da base, antes de 2B = 4.00 m.",
        ("N.A. acima da base: o alívio usa só a tensão efetiva, e o acréscimo fica "
         "até 9.8 kPa maior.")]
    assert an.avisos_deformacao == ["A compressão secundária não entra no desenho."]

    # sem dado de deformação ficam só os avisos das tensões
    perfil.camadas[1].Es = None
    sem_dado = analise([C2[2:]], perfil=perfil)
    assert sem_dado.motivo_sem_deformacao
    assert (sem_dado.avisos, sem_dado.avisos_deformacao) == (an.avisos, [])

    for perfil in (perfil_s(), None):
        an = analise([C2[2:]], perfil=perfil)
        assert (an.avisos, an.avisos_deformacao) == ([], [])


def test_aviso_de_compressao_secundaria_so_na_argila_que_adensa():
    perfil = perfil_s()
    perfil.camadas[1].C_alpha = 0.01                  # areia
    assert analise([C2[2:]], perfil=perfil).avisos_deformacao == []


def test_deformacao_grande_demais_nao_e_desenhada():
    perfil = PerfilGeotecnico([Camada("Mole", 12.0, Es=2000)])
    an = analise([(1000, 0, 1350), (1000, 0, 1440, RARA)], perfil=perfil)
    desenha, nao = an.campo(0), an.campo(1)
    assert desenha.deformacao_max == pytest.approx(0.3933, abs=1e-4)
    assert desenha.afundamento and desenha.plano_sapata
    assert nao.deformacao_max == pytest.approx(0.5442, abs=1e-4)
    assert (nao.afundamento, nao.plano_sapata, nao.motivo) == (None, None, "")
    assert nao.avisos[-1] == (
        "Deformação não desenhada: uma fatia do solo encurtaria 54 %, fora do que "
        "este cálculo representa.")
    assert not any("encurtaria" in a for a in desenha.avisos)
    assert an.motivo_sem_deformacao == ""
    assert nao.dsigma and nao.maximos[0].dsigma > 0
    # fora do fator, e nas passagens só mudam as cores
    leve = analise([(300, 0, 0)], perfil=perfil).campo(0)
    assert sb.fator_de_desenho([desenha, nao], 2.0) == 1
    assert sb.fator_de_desenho([leve, nao], 2.0) == sb.fator_de_desenho([leve], 2.0) > 1
    for de, para in ((desenha, nao), (nao, desenha), (None, nao)):
        q = sb.quadro(de, para, 0.5)
        assert (q.afundamento, q.plano_sapata) == (None, None) and any(q.dsigma)
    assert an.bloco(nao, 8, 8, 0)["afundamento"] is None


def test_deformacao_grande_na_argila_nao_fala_do_afundamento():
    an = analise([(*C2[2:], RARA)], perfil=perfil_s(Cc=5.0))
    (aviso,) = an.campo(0).avisos
    assert aviso.startswith("Deformação não desenhada")
    assert an.campo(0).notas == []


def test_perfil_com_camadas_demais():
    perfil = PerfilGeotecnico(
        [Camada("Topo", 1.5, Es=1e4)]
        + [Camada(f"c{i}", 2 / 27, Es=1e4) for i in range(27)]
        + [Camada("Fundo", 5, Es=1e4)])
    an = analise([(2000, 0, 0)], 20, 1, perfil)
    assert an.malha is None
    assert an.motivo_sem_malha == an.motivo_sem_deformacao == (
        "O perfil tem camadas demais sob a base para dividir o solo em "
        "blocos. Junte camadas finas parecidas.")
    with pytest.raises(ValueError, match="camadas demais"):
        an.campo(0)
    # profundidade fora da faixa continua sendo erro de quem chama
    with pytest.raises(ValueError, match="2B a 4B"):
        analise([(2000, 0, 0)], 20, 1, perfil, profundidade=1.0)


def test_sem_malha():
    for perfil in (PerfilGeotecnico([Camada("A", 1.5, Es=1e4)]), PerfilGeotecnico([])):
        an = analise([C2[2:]], perfil=perfil)
        assert an.malha is None
        assert (an.trechos, an.profundidade_do_tronco) == ([], 0.0)
        for consulta, *args in ((an.motivo_sem_espalhamento,), (an.isobaras,),
                                (an.q_liquida_media,), (an.espalhamento, 0.0),
                                (an.contorno_do_tronco, "y", 0.0, 0.0)):
            with pytest.raises(ValueError, match="termina acima"):
                consulta(0, *args)
        assert (an.avisos, an.avisos_deformacao) == ([], [])
        assert an.motivo_sem_malha == "O perfil do solo termina acima da base da sapata."
        with pytest.raises(ValueError, match="termina acima"):
            an.campo(0)
        with pytest.raises(ValueError, match="termina acima"):
            an.envoltoria()
    an = analise([(*C2[2:], ELU)])
    assert (an.malha, an.cargas) == (None, [])
    assert an.motivo_sem_malha == "Nenhuma combinação de serviço."


# --------------------------------------------------------------------------- #
#  Quadros da animação
# --------------------------------------------------------------------------- #
def test_quadros_nos_extremos_e_no_meio(c2c3):
    A, B = c2c3.campo(0), c2c3.campo(1)
    for t, campo in ((0.0, A), (1.0, B)):
        q = sb.quadro(A, B, t)
        assert (q.dsigma, q.afundamento, q.plano_sapata, q.resultado) == (
            campo.dsigma, campo.afundamento, campo.plano_sapata, True)
    meio = sb.quadro(A, B, 0.5)
    assert meio.resultado is False
    for nome in ("dsigma", "afundamento", "plano_sapata"):
        assert getattr(meio, nome) == pytest.approx(
            [(u + v) / 2 for u, v in zip(getattr(A, nome), getattr(B, nome))])
    lido = c2c3.bloco(meio, 10, 8, 0)
    assert lido["afundamento"] is None and lido["resultado"] is False
    assert c2c3.bloco(sb.quadro(A, B, 1.0), 10, 8, 0) == c2c3.bloco(B, 10, 8, 0)


def test_quadro_do_carregamento(c2c3):
    A = c2c3.campo(0)
    zero, meio, fim = (sb.quadro(None, A, t) for t in (0, 0.5, 1))
    assert set(zero.dsigma) == {0.0} and zero.resultado is False
    assert meio.dsigma == [0.5 * v for v in A.dsigma] and meio.resultado is False
    assert fim == sb.Quadro(A.dsigma, A.afundamento, A.plano_sapata, True)


def test_recusas_do_quadro(c2c3):
    A = c2c3.campo(0)
    for t in (-0.01, 1.01, math.nan):
        with pytest.raises(ValueError):
            sb.quadro(None, A, t)
    recusada = analise([(0, 0, 0)]).campo(0)
    for de, para in ((None, recusada), (recusada, A), (A, recusada)):
        with pytest.raises(ValueError, match="sem compressão"):
            sb.quadro(de, para, 0.5)
    with pytest.raises(ValueError, match="malhas diferentes"):
        sb.quadro(analise([C4[2:]], 2.2, 2.0).campo(0), A, 0.5)
    sem = dataclasses.replace(A, afundamento=None, plano_sapata=None)
    for de, para in ((sem, A), (A, sem)):
        q = sb.quadro(de, para, 0.5)
        assert q.afundamento is None and q.plano_sapata is None


def test_quadro_igual_a_esforcos_interpolados_com_base_comprimida():
    e1, e2, t = (1500, 100, 300), (1200, -80, 150), 0.3
    meio = tuple((1 - t) * u + t * v for u, v in zip(e1, e2))
    an = analise([e1, e2, meio], perfil=perfil_s())
    assert sb.quadro(an.campo(0), an.campo(1), t).dsigma == pytest.approx(
        an.campo(2).dsigma, rel=1e-9, abs=1e-9)


def campo_de_desenho(w, eps=0.0):
    return sb.CampoCombinacao(sb.CargaServico("c", QP, 1, 0, 0), dsigma=[1.0],
                              afundamento=[0.0, w], deformacao_max=eps)


@pytest.mark.parametrize("w, eps, fator", [
    (0.0, 0.0, 1), (0.5, 0.0, 1), (10.0, 0.0, 1), (0.25, 0.0, 2), (0.11, 0.0, 2),
    (0.09, 0.0, 5), (0.04, 0.0, 10), (0.009, 0.0, 50), (0.0004, 0.0, 1000),
    (0.0004, 0.02, 20), (0.0004, 0.9, 1)])
def test_serie_do_fator(w, eps, fator):
    f = sb.fator_de_desenho([campo_de_desenho(w, eps)], 2.0)
    assert f == fator and isinstance(f, int)


def test_fator_usa_todas_as_combinacoes():
    recusada = analise([(0, 0, 0)]).campo(0)
    campos = [campo_de_desenho(0.001), campo_de_desenho(0.09), recusada]
    assert sb.fator_de_desenho(campos, 2.0) == 5
    assert sb.fator_de_desenho([recusada], 2.0) == sb.fator_de_desenho([], 2.0) == 1
    with pytest.raises(ValueError):
        sb.fator_de_desenho(campos, 0.0)


def test_fator_nao_vira_bloco_do_avesso(c2c3):
    m = c2c3.malha
    campos = [c2c3.campo(0), c2c3.campo(1)]
    F = sb.fator_de_desenho(campos, 2.0)
    n = len(m.xs) * len(m.ys)
    for c in campos:
        for k, (z0, z1) in enumerate(pairwise(m.zs)):
            for p in range(n):
                topo, fundo = c.afundamento[k * n + p], c.afundamento[(k + 1) * n + p]
                assert z0 + F * topo < z1 + F * fundo


# --------------------------------------------------------------------------- #
#  Espalhamento da carga (REQ-BLOCOS-10)
# --------------------------------------------------------------------------- #
def solo_uniforme(alivio):
    """Uma camada funda, com o alívio pedido na base [kPa]."""
    perfil = PerfilGeotecnico([Camada("Areia", 60.0, gamma_nat=17, Es=1e4)])
    return {"perfil": perfil, "hf": alivio / 17}


def bulbo(caso, alivio, vezes_b=4, **op):
    a, b = caso[:2]
    return analise([caso[2:]], a, b, **solo_uniforme(alivio),
                   profundidade=vezes_b * min(a, b), **op)


@pytest.mark.parametrize("z, a_eq, b_eq, ds", [
    (0, 3.0, 2.0, 224.5), (1, 4.0, 3.0, 112.25), (1.5, 4.5, 3.5, 85.5238),
    (2, 5.0, 4.0, 67.35), (4, 7.0, 6.0, 32.0714)])
def test_tronco(c2c3, z, a_eq, b_eq, ds):
    e = c2c3.espalhamento(0, z)
    assert (e.z, e.a_eq, e.b_eq) == pytest.approx((z, a_eq, b_eq), rel=1e-9)
    assert e.dsigma_area == pytest.approx(ds, abs=1e-4)
    assert e.carga == pytest.approx(1500 - 25.5 * 6, rel=1e-9)
    assert (e.a_eq, e.b_eq) == pytest.approx(
        largura_equivalente(224.5, 3, 2, e.dsigma_area), rel=1e-9)


def test_tronco_sem_perfil_usa_o_mesmo_alivio():
    e = analise([(1500, 0, 0)]).espalhamento(0, 0.0)
    assert e == sb.Espalhamento(0.0, 3.0, 2.0, 250 - 27, (250 - 27) * 6)


SEM_CARGA = "Sem carga líquida na base: não há espalhamento a mostrar."
DESCOLADA = ("A base encosta só em parte: o tronco 2V:1H não se aplica. O bulbo "
             "continua válido.")


def test_quando_nao_ha_tronco():
    an = analise([(0, 0, 0), (120, 0, 0), (120, 0, 100), C3[2:], C2[2:]],
                 perfil=perfil_s())
    motivos = [an.motivo_sem_espalhamento(i) for i in range(5)]
    # sem carga líquida vem antes da base descolada
    assert motivos == [an.campo(0).motivo, SEM_CARGA, SEM_CARGA, DESCOLADA, ""]
    for i in range(4):
        assert an.espalhamento(i, 1.0) is None
        assert an.contorno_do_tronco(i, "y", 0.0, 1.0) == ()
    assert [bool(an.isobaras(i)) for i in range(5)] == [False] * 3 + [True] * 2
    c4 = analise([C4[2:]], 2.2, 2.0, perfil_s())
    assert c4.motivo_sem_espalhamento(0) == DESCOLADA


def test_q_liquida_media():
    an = analise([(0, 0, 0), (120, 0, 0), C3[2:], C2[2:]], perfil=perfil_s())
    assert [an.q_liquida_media(i) for i in (0, 1)] == [None, None]
    # com a base descolada não há tronco, mas há q_m, a referência do bulbo
    assert an.espalhamento(2, 0.0) is None
    assert an.q_liquida_media(2) == pytest.approx(1000 / 6 - 25.5, rel=1e-12)
    assert an.isobaras(2)[0].tensao == 0.8 * an.q_liquida_media(2)
    assert an.q_liquida_media(3) == an.espalhamento(3, 0.0).dsigma_area == 224.5


def test_carga_liquida_de_ate_0_05_kpa_conta_como_nenhuma():
    for excesso, motivo in ((0.0499, SEM_CARGA), (0.0501, "")):
        an = analise([((27 + excesso) * 6, 0, 0)])
        assert an.motivo_sem_espalhamento(0) == motivo


def test_contorno_do_tronco(c2c3):
    assert c2c3.contorno_do_tronco(0, "y", 1.5, 4) == (
        (-2.0, 1.0), (-3.5, 4), (3.5, 4), (2.0, 1.0))
    assert c2c3.contorno_do_tronco(0, "y", -1.5, 4) == (
        c2c3.contorno_do_tronco(0, "y", 1.5, 4))
    # pelo centro, começa na borda da base; no eixo "x", o lado é b
    assert c2c3.contorno_do_tronco(0, "y", 0.0, 2) == (
        (-1.5, 0.0), (-2.5, 2), (2.5, 2), (1.5, 0.0))
    assert c2c3.contorno_do_tronco(0, "x", 0.0, 2) == (
        (-1.0, 0.0), (-2.0, 2), (2.0, 2), (1.0, 0.0))
    assert c2c3.contorno_do_tronco(0, "x", 2.0, 2)[0] == (-1.5, 1.0)
    # o tronco ainda não chegou ao plano
    assert c2c3.contorno_do_tronco(0, "y", 1.5, 1.0) == ()
    assert c2c3.contorno_do_tronco(0, "y", 0.0, 0.0) == ()


def test_dominio_do_espalhamento(c2c3):
    for i in (-1, 2):
        for consulta, *args in ((c2c3.motivo_sem_espalhamento,), (c2c3.isobaras,),
                                (c2c3.q_liquida_media,), (c2c3.espalhamento, 1),
                                (c2c3.contorno_do_tronco, "y", 0, 1)):
            with pytest.raises(IndexError):
                consulta(i, *args)
    # a recusa não depende de haver tronco: a combinação 1 tem a base descolada
    for i in (0, 1):
        for z in (-0.01, 4.01, math.nan):
            with pytest.raises(ValueError, match="a partir da base"):
                c2c3.espalhamento(i, z)
            with pytest.raises(ValueError, match="a partir da base"):
                c2c3.contorno_do_tronco(i, "y", 0, z)
        for eixo, plano in (("z", 0), ("X", 0), ("x", 4.6), ("y", -4.1),
                            ("y", math.nan)):
            with pytest.raises(ValueError):
                c2c3.contorno_do_tronco(i, eixo, plano, 1)
            with pytest.raises(ValueError):
                c2c3.isobaras(i, eixo, plano)
        for nivel in (0, -0.1, 1.01, math.nan):
            with pytest.raises(ValueError, match="até 1"):
                c2c3.isobaras(i, niveis=(0.5, nivel))
    assert c2c3.espalhamento(0, 4.0 + 1e-10) is not None


def test_profundidade_do_tronco():
    assert bulbo(C2, 25.5).profundidade_do_tronco == 4.0
    raso = PerfilGeotecnico([Camada("A", 4.5, Es=1e4)])
    assert analise([C2[2:]], perfil=raso).profundidade_do_tronco == 3.0


BULBOS = [
    (U, 0, "y", (0.799, 1.457, 2.806, 4.175)), (U, 0, "x", (0.799, 1.457, 2.806, 4.175)),
    (C2, 25.5, "y", (1.085, 1.801, 3.431, 5.107)),
    (C2, 25.5, "x", (0.963, 1.751, 3.412, 5.095)),
    (C3, 25.5, "y", (1.521, 2.121, 3.630, 5.249)),
    (C3, 25.5, "x", (0.668, 1.645, 3.366, 5.065)),
    (C4, 25.5, "y", (1.040, 1.619, 2.983, 4.403)),
]


@pytest.mark.parametrize("caso, alivio, eixo, fundos", BULBOS)
def test_fundo_das_isobaras(caso, alivio, eixo, fundos):
    a, b, N = caso[:3]
    curvas = bulbo(caso, alivio).isobaras(0, eixo)
    assert [c.nivel for c in curvas] == [0.8, 0.5, 0.2, 0.1]
    assert [c.tensao for c in curvas] == pytest.approx(
        [n * (N / (a * b) - alivio) for n in (0.8, 0.5, 0.2, 0.1)])
    assert [c.fundo[1] for c in curvas] == pytest.approx(fundos, abs=0.02 * min(a, b))
    assert not any(c.aberta for c in curvas)
    for c in curvas:
        assert c.fundo in [p for curva in c.curvas for p in curva]
        assert c.fundo[1] == max(z for curva in c.curvas for _, z in curva)


def desvio_da_curva(tensao_em, tensao, h, z, B):
    """Distância à curva exata ao longo do gradiente, em B; inf acima de 0,04."""
    k = 1e-5 * B
    gh = tensao_em(h + k, z) - tensao_em(h - k, z)
    gz = tensao_em(h, z + k) - tensao_em(h, z - k)
    sentido = math.copysign(1 / math.hypot(gh, gz), tensao - tensao_em(h, z))

    def falta(s):
        d = s * B * sentido
        return (tensao - tensao_em(h + d * gh, z + d * gz)) * sentido
    perto, longe = 0.0, 0.04
    if falta(perto) * falta(longe) > 0:
        return math.inf
    for _ in range(30):
        meio = (perto + longe) / 2
        if falta(meio) * falta(perto) > 0:
            perto = meio
        else:
            longe = meio
    return longe


def precisao_das_isobaras(an, eixo, plano):
    """
    Maior |Δσz − tensão|/q_m nos vértices e no meio dos segmentos, e o maior
    desvio [B] entre os pontos em que esse erro passa de 2 %.
    """
    p, q_m = an.campo(0).pressao, an.q_liquida_media(0)
    B = min(p.a, p.b)

    def tensao_em(h, z):
        x, y = (h, plano) if eixo == "y" else (plano, h)
        return sb.acrescimo_tensao_ponto(p, x, y, z)
    erro = desvio = 0.0
    for iso in an.isobaras(0, eixo, plano):
        for curva in iso.curvas:
            meios = [((h0 + h1) / 2, (z0 + z1) / 2)
                     for (h0, z0), (h1, z1) in pairwise(curva)]
            for h, z in (*curva, *meios):
                if z >= 0.05 * B:
                    e = abs(tensao_em(h, z) - iso.tensao) / q_m
                    erro = max(erro, e)
                    if e > 0.02:
                        desvio = max(desvio, desvio_da_curva(
                            tensao_em, iso.tensao, h, z, B))
    return erro, desvio


def isobaras_no_aceite(fracao, erro, desvio):
    """REQ-BLOCOS-10 (v23): o desvio só vale com menos de 75 % de contato."""
    return erro <= 0.02 or (fracao < 0.75 and desvio <= 0.03)


@pytest.mark.parametrize("caso", [C2, C3, C4, (1.0, 4.0, 600, 300, 60)])
def test_tensao_ao_longo_das_isobaras(caso):
    a, b = caso[:2]
    for vezes_b in (2, 4):
        an = bulbo(caso, 25.5, vezes_b)
        fracao = an.campo(0).pressao.fracao_comprimida
        for eixo, lado in (("y", b), ("x", a)):
            for plano in (0.0, 0.3 * lado, -lado / 2, 0.7 * lado):
                assert isobaras_no_aceite(
                    fracao, *precisao_das_isobaras(an, eixo, plano))


@pytest.mark.parametrize("a, b_a, alivio, p_media, ex_a, ey_b, plano, contato, erro", [
    (1.016, 3.770, 2.234, 605.985, 0.083, 0.318, -0.313, (0.50, 0.75), 0.035),
    (1.201, 3.931, 30.765, 177.854, 0.213, -0.451, 0.497, (0.0, 0.50), 0.157),
])
def test_isobaras_com_a_base_muito_descolada(a, b_a, alivio, p_media, ex_a, ey_b,
                                             plano, contato, erro):
    """O pior caso achado em cada faixa: passa pelo desvio, não pela tensão."""
    b = b_a * a
    N = p_media * a * b
    an = bulbo((a, b, N, ey_b * b * N, ex_a * a * N), alivio)
    fracao = an.campo(0).pressao.fracao_comprimida
    assert contato[0] < fracao < contato[1]
    medido, desvio = precisao_das_isobaras(an, "x", plano * a / 2)
    assert medido == pytest.approx(erro, abs=0.003)
    assert isobaras_no_aceite(fracao, medido, desvio)
    # com 75 % de contato ou mais, o mesmo erro seria recusado
    assert not isobaras_no_aceite(0.75, medido, desvio)


def test_isobara_que_sai_da_malha_fica_aberta():
    curvas = bulbo(C2, 25.5, 2).isobaras(0)
    assert [c.aberta for c in curvas] == [False, False, False, True]
    assert curvas[-1].fundo[1] == 4.0
    # sapata estreita e comprida, corte ao longo de b: sai pela lateral
    largo = analise([(100 * 6 * 1, 0, 0)], 6.0, 1.0, profundidade=4.0, hf=0.0,
                    gamma=0.0)
    (iso,) = largo.isobaras(0, "x", 0.0, niveis=(0.02,))
    assert iso.aberta
    assert max(abs(h) for c in iso.curvas for h, _ in c) == largo.malha.ys[-1]


def test_isobaras_comecam_logo_abaixo_da_base():
    # 0,001·B, e não z = 0, onde a tensão salta na borda
    for iso in bulbo(C2, 25.5).isobaras(0):
        assert min(z for c in iso.curvas for _, z in c) == pytest.approx(0.002)


def test_niveis_sem_curva_ficam_de_fora():
    an = bulbo(C2, 25.5)
    # a 1 m da borda, o plano só alcança o nível mais baixo
    p = an.campo(0).pressao
    maior = max(sb.acrescimo_tensao_ponto(p, x / 10, 2.0, z / 10)
                for x in range(-20, 21) for z in range(1, 60))
    assert 0.1 < maior / 224.5 < 0.2
    assert [c.nivel for c in an.isobaras(0, "y", 2.0)] == [0.1]
    # nível · q_m de até 0,05 kPa
    pouco = analise([((27 + 0.3) * 6, 0, 0)])
    assert [c.nivel for c in pouco.isobaras(0)] == [0.8, 0.5, 0.2]
    assert an.isobaras(0, niveis=()) == []


def test_isobaras_simetricas_com_carga_centrada():
    an = bulbo((3.0, 2.0, 1500, 0, 0), 25.5)
    for eixo in "xy":
        for iso in an.isobaras(0, eixo):
            (curva,) = iso.curvas
            pontos = sorted((round(h, 9) + 0.0, round(z, 9)) for h, z in curva)
            assert pontos == sorted((-h + 0.0, z) for h, z in pontos)
            assert iso.fundo[0] == 0.0


def test_trocar_os_eixos_troca_os_planos():
    a, b, N, Mx, My = C4
    an, trocada = bulbo(C4, 25.5), bulbo((b, a, N, My, Mx), 25.5)
    for eixo, outro in ("xy", "yx"):
        for u, v in zip(an.isobaras(0, eixo, 0.4), trocada.isobaras(0, outro, 0.4)):
            assert (u.nivel, u.aberta) == (v.nivel, v.aberta)
            assert u.fundo == pytest.approx(v.fundo, abs=1e-6)
            assert [len(c) for c in u.curvas] == [len(c) for c in v.curvas]


def test_niveis_maiores_ficam_por_dentro():
    for caso in (C2, C3, C4):
        fundos = [c.fundo[1] for c in bulbo(caso, 25.5).isobaras(0)]
        assert fundos == sorted(set(fundos))


def test_espalhamento_nao_muda_o_campo_e_guarda_as_isobaras(monkeypatch):
    an = analise([C2[2:], C3[2:]], perfil=perfil_s())
    antes = copy.deepcopy([an.campo(i) for i in range(2)])
    primeira = an.isobaras(0, "x", 0.5)
    chamadas = []
    original = sb._acrescimos
    monkeypatch.setattr(sb, "_acrescimos",
                        lambda *a: chamadas.append(1) or original(*a))
    primeira.clear()                       # a lista devolvida é de quem pediu
    assert an.isobaras(0, "x", 0.5) and not chamadas
    an.isobaras(1, "x", 0.5)
    an.isobaras(0, "y", 0.5)
    an.isobaras(0, "x", 0.6)
    an.isobaras(0, "x", 0.5, (0.5,))
    assert len(chamadas) == 4
    an.espalhamento(0, 1.0)
    assert [an.campo(i) for i in range(2)] == antes


def test_abrir_a_analise_nao_calcula_isobaras():
    an = analise([C2[2:], C3[2:]], perfil=perfil_s())
    an.campo(0)
    list(an.envoltoria())
    assert an._isobaras == {}


def test_trechos():
    an = analise([C2[2:]], perfil=perfil_s())
    assert an.trechos == [
        ("Areia média", 0.0, 1.0, True), ("Argila mole", 1.0, 3.0, True),
        ("Areia compacta", 3.0, 4.0, False)]
    # base no meio da areia: a primeira camada também sai cortada
    an = analise([C2[2:]], perfil=perfil_s(), hf=2.0)
    assert [(t.camada, t.inteira) for t in an.trechos] == [
        ("Areia média", False), ("Argila mole", True), ("Areia compacta", False)]
    # até o fim da sondagem a última camada é inteira
    an = analise([C2[2:]], perfil=perfil_s(), profundidade=8.0)
    assert an.trechos[-1] == ("Areia compacta", 3.0, 7.0, True)
    assert analise([C2[2:]]).trechos == [("Solo sem perfil", 0.0, 4.0, False)]


def test_trechos_de_camadas_com_o_mesmo_nome_nao_se_juntam():
    perfil = PerfilGeotecnico([Camada("Areia", 2.5, Es=1e4), Camada("Areia", 9, Es=2e4)])
    assert [t[:3] for t in analise([C2[2:]], perfil=perfil).trechos] == [
        ("Areia", 0.0, 1.0), ("Areia", 1.0, 4.0)]


def test_descoladas(c2c3):
    passos = list(c2c3.envoltoria())
    assert passos[0].descoladas == []
    ((nome, fracao),) = passos[1].descoladas
    assert (nome, fracao) == ("S1", pytest.approx(0.75))


def test_descoladas_pelo_indice_e_so_quando_governam():
    an = analise([C2[2:], C3[2:], (40, 20, 0), (900, 0, 700)], perfil=perfil_s())
    for c in range(4):
        an.cargas[c] = an.cargas[c]._replace(nome="mesma")
    # a 2 não tem acréscimo e a 3, também descolada, perde da 1
    ((nome, fracao),) = list(an.envoltoria())[-1].descoladas
    assert (nome, fracao) == ("mesma", an.campo(1).pressao.fracao_comprimida)
    # sozinha e sem acréscimo em camada nenhuma, não governa
    (unico,) = analise([(40, 20, 0)], perfil=perfil_s()).envoltoria()
    assert unico.maximos[0].dsigma is None and unico.descoladas == []


def test_descoladas_na_ordem_das_cargas():
    # a segunda ganha na base e a primeira, mais funda
    casos = [(2000, 0, 1200), (900, 0, 1000)]
    an = analise(casos, perfil=perfil_s())
    final = list(an.envoltoria())[-1]
    assert [m.combinacao for m in final.maximos] == ["S1", "S0", "S0"]
    assert [n for n, _ in final.descoladas] == ["S0", "S1"]


def test_tempo_das_isobaras():
    """REQ-BLOCOS-10: até 60 ms por plano. Tempo de processador: a máquina ocupada
    com outras suítes não conta."""
    an = bulbo(C3, 25.5)
    melhor = math.inf
    for k in range(5):
        inicio = time.process_time()
        an.isobaras(0, "x", 0.01 * k)
        melhor = min(melhor, time.process_time() - inicio)
    assert melhor < 0.060


# --------------------------------------------------------------------------- #
#  Fronteira, determinismo e tempo
# --------------------------------------------------------------------------- #
def test_resultado_da_sapata_nao_muda():
    s, res = sapata_real()
    antes = copy.deepcopy(res)
    alertas = list(s.alertas)
    an = sb.AnaliseBlocos(s, res)
    for i in range(len(an.cargas)):
        an.campo(i)
    list(an.envoltoria())
    assert res == antes and s.alertas == alertas


def test_determinismo():
    def rodar():
        an = analise([C2[2:], C3[2:]], perfil=perfil_s())
        return [an.campo(0), an.campo(1)], list(an.envoltoria()), an.malha
    assert rodar() == rodar()
    # a ordem das consultas não muda os números
    an = analise([C2[2:], C3[2:]], perfil=perfil_s())
    list(an.envoltoria())
    assert [an.campo(1), an.campo(0)] == rodar()[0][::-1]


def test_sem_veredito():
    proibidos = ("ok", "aprovad", "limite", "razao", "reprov", "sigma_adm", "seguranc")
    classes = (sb.CargaServico, sb.PressaoLiquida, sb.MalhaBlocos, sb.MaximoCamada,
               sb.Quadro, sb.Espalhamento, sb.Isobara, sb.Trecho)
    campos = [f for c in classes for f in c._fields] + [
        f.name for c in (sb.CampoCombinacao, sb.EnvoltoriaBlocos)
        for f in dataclasses.fields(c)] + list(vars(analise([C2[2:]])))
    assert not [c for c in campos if c == "ok" or any(p in c for p in proibidos[1:])]
    nomes = {n.attr for n in ast.walk(ast.parse(inspect.getsource(sb)))
             if isinstance(n, ast.Attribute)}
    assert not nomes & {"sigma_adm", "alertas", "reprovacoes"}


def test_so_biblioteca_padrao_e_modulos_autorizados():
    externos, internos = set(), set()
    for n in ast.walk(ast.parse(inspect.getsource(sb))):
        if isinstance(n, ast.Import):
            externos |= {a.name.split(".")[0] for a in n.names}
        elif isinstance(n, ast.ImportFrom):
            (internos if n.level else externos).add(n.module.split(".")[0])
    assert externos <= set(sys.stdlib_module_names)
    assert internos == {"acoes", "geotecnia", "momentos", "momentos_bastos",
                        "pintura", "recalques"}


def test_docstrings_citam_a_pratica_e_nunca_regra():
    assert "[rule:" not in inspect.getsource(sb)
    publicas = [f for n, f in vars(sb).items() if inspect.isfunction(f)
                and f.__module__ == sb.__name__ and not n.startswith("_")]
    publicas += [sb.AnaliseBlocos, sb.AnaliseBlocos.campo, sb.AnaliseBlocos.envoltoria,
                 sb.AnaliseBlocos.bloco, sb.AnaliseBlocos.motivo_sem_espalhamento,
                 sb.AnaliseBlocos.espalhamento, sb.AnaliseBlocos.contorno_do_tronco,
                 sb.AnaliseBlocos.isobaras, sb.AnaliseBlocos.q_liquida_media]
    assert len(publicas) == 15
    for f, req in ((sb.montar_malha, "03-malha"),
                   (sb.quadro, "06-quadros-da-animacao"),
                   (sb.fator_de_desenho, "06-quadros-da-animacao"),
                   (sb.AnaliseBlocos.espalhamento, "10-espalhamento-da-carga"),
                   (sb.AnaliseBlocos.q_liquida_media, "10-espalhamento-da-carga"),
                   (sb.AnaliseBlocos.isobaras, "10-espalhamento-da-carga")):
        assert f"[req: REQ-BLOCOS-{req}]" in f.__doc__
    assert not [f.__name__ for f in publicas if "[pratica: PC-" not in (f.__doc__ or "")]


def test_tempo_por_combinacao():
    """REQ-BLOCOS-08: até 0,25 s por combinação no computador."""
    melhor = math.inf
    for _ in range(3):
        an = analise([C3[2:]], perfil=perfil_s())
        inicio = time.process_time()
        an.campo(0)
        melhor = min(melhor, time.process_time() - inicio)
    assert melhor < 0.25
