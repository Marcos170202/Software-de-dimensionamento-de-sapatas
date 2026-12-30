"""Base que levanta, cortante como laje e piso das molas (REQ-BASE-01 a 07)."""
import ast
import inspect
import itertools
import math
import random

import numpy as np
import pytest

from calc_core.sapata_isolada import (
    Aco,
    Concreto,
    Esforcos,
    GeometriaImposta,
    OpcoesProjeto,
    Pilar,
    Sapata,
    Solo,
    memorial,
    momentos_bastos,
    pressoes,
)
from calc_core.sapata_isolada.acoes import Combinacao, TipoCombinacao
from calc_core.sapata_isolada.bielas import bielas_sapata
from calc_core.sapata_isolada.momentos import (
    campo_momentos,
    momento_da_direcao,
    momento_unitario,
)
from calc_core.sapata_isolada.pressoes import (
    SemEquilibrioError,
    esforcos_do_lado,
    esforcos_no_balanco,
    plano_sem_tracao,
    reacao_do_lado,
)
from calc_core.sapata_isolada.rigidez import reacao_base_elastica

REL = 1e-3
SEM_EQUILIBRIO = (
    "{}: sem contar o peso próprio, a carga cai fora da base ou quase toda ela "
    "levanta. Momento, bielas e cortante não foram calculados nesta combinação.")

# Mx, My, a_p, d, fração, (q0, kx, ky), m, v
CASOS = {
    "A": (0, 300, 0.4, 0.55, 1.0, (166.667, 66.667, 0), 200.922, 181.250),
    "B": (0, 750, 0.4, 0.55, 0.75, (148.148, 197.531, 0), 303.226, 277.778),
    "C": (0, 1000, 0.4, 0.55, 0.5, (0, 444.444, 0), 400.593, 375.0),
    "C'": (0, -1000, 0.4, 0.55, 0.5, (0, -444.444, 0), 400.593, 375.0),
    "D": (0, 1000, 1.2, 0.45, 0.5, (0, 444.444, 0), 216.0, 255.0),
    "D2": (0, 1250, 0.4, 0.55, 0.25, (-1333.33, 1777.78, 0), 525.0, 500.0),
    "E": (300, 600, 0.4, 0.55, 0.7706, (144.105, 165.010, 191.633), 432.427, 391.030),
}


def cargas(*esforcos, tipo=TipoCombinacao.ELU):
    return [Combinacao(f"{tipo.name} {i}", tipo, e)
            for i, e in enumerate(esforcos, 1)]


def sapata(combs, a, b, h, ap=0.4, bp=0.3, sigma_adm=2000.0, hf=1.5, **op):
    op.setdefault("geometria_imposta", GeometriaImposta(a, b, h))
    op.setdefault("verificar_recalque", False)
    if all(c.tipo is TipoCombinacao.ELU for c in combs):
        combs = [*combs, *cargas(Esforcos(N=700), tipo=TipoCombinacao.ELS_RARA)]
    return Sapata(Pilar(ap, bp), Solo(sigma_adm=sigma_adm, hf=hf), Concreto(30.0),
                  Aco(500.0), combs, 0.05, OpcoesProjeto(**op))


def v_do_nucleo(N, Mx, My, a, b, ap, d, direcao="X"):
    """V_Sd de `_verificar_cisalhamento` com a altura útil d."""
    s = sapata(cargas(Esforcos(N=N, Mx=Mx, My=My)), a, b, 1.0, ap=ap)
    return max(p.tau_sd for p in s._verificar_cisalhamento(a, b, 1.0, d, 0.002)
               if f"dir. {direcao}" in p.contorno)


def sortear(rng, limite):
    a, b, N = rng.uniform(1, 5), rng.uniform(1, 5), rng.uniform(50, 5000)
    return (N, rng.uniform(-limite, limite) * N * b / 2,
            rng.uniform(-limite, limite) * N * a / 2, a, b,
            a * rng.uniform(0.1, 0.5), b * rng.uniform(0.1, 0.5))


# --------------------------------------------------------------------------- #
#  Casos do ruleset
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("caso", CASOS.values(), ids=CASOS)
def test_casos_da_regra(caso):
    Mx, My, ap, d, fracao, plano, m, v = caso
    p = plano_sem_tracao(1000, Mx, My, 3.0, 2.0)
    assert p.fracao_comprimida == pytest.approx(fracao, abs=5e-5)
    assert p[:3] == pytest.approx(plano, rel=1e-4, abs=1e-6)
    assert momento_unitario(1000, Mx, My, 3.0, 2.0, ap, 0.3, "X") == pytest.approx(
        m, rel=REL)
    assert v_do_nucleo(1000, Mx, My, 3.0, 2.0, ap, d) == pytest.approx(v, rel=REL)


@pytest.mark.parametrize("My, m, v", [
    (-750, (50.070, 97.597), (35.556, 64.444)),
    (-450, (144.400, 71.867), (113.625, 46.375)),
])
def test_balancos_diferentes(My, m, v):
    p = plano_sem_tracao(1000, 0, My, 3.0, 2.0)
    for lado, c, m_lado, v_lado in zip((1, -1), (1.90, 0.70), m, v):
        assert esforcos_do_lado(p, 3, 2, "X", lado, c)[0] == pytest.approx(m_lado, rel=REL)
        assert esforcos_do_lado(p, 3, 2, "X", lado, c - 0.55)[1] == pytest.approx(
            v_lado, rel=REL)


@pytest.mark.parametrize("caso, T", [("A", 836.364), ("B", 1252.525),
                                     ("C", 1636.364), ("E", 1118.425)])
def test_bielas(caso, T):
    Mx, My, ap = CASOS[caso][:3]
    r = bielas_sapata(1000, Mx, My, 3, 2, ap, 0.3, 0.55, 0.55, Concreto(30), Aco(500))
    assert r["X"].T == pytest.approx(T, rel=REL)


def test_bielas_reacoes_do_caso_b():
    p = plano_sem_tracao(1000, 0, 750, 3, 2)
    assert [reacao_do_lado(p, 3, 2, "X", lado)[0] for lado in (1, -1)
            ] == pytest.approx([888.889, 111.111], rel=1e-5)


def tensao(N, Mx, My, a, b, sigma_adm):
    s = sapata([*cargas(Esforcos(N=N)),
                *cargas(Esforcos(N=N, Mx=Mx, My=My), tipo=TipoCombinacao.ELS_RARA)],
               a, b, 0.6, sigma_adm=sigma_adm)
    s._peso_proprio = lambda *_: 0.0
    return s._estado_tensao(s.combs_els[0], a, b, 0.6, 0.3)


def test_tensao_maxima():
    t = tensao(1000, 0, 750, 3, 2, 2000)
    assert t.sigma_max == pytest.approx(444.444, rel=REL)
    t = tensao(1000, 300, 600, 3, 2, 2000)
    assert t.sigma_max == pytest.approx(583.25, rel=REL)
    assert t.fracao_comprimida == pytest.approx(0.7706, abs=5e-5)
    assert t.area_comprimida == pytest.approx(1.8 * 1.4)     # Meyerhof, critério 2/3
    assert t.metodo == "parcialmente comprimida, pressão refeita sem tração"
    t = tensao(400, 72, 72, 2, 2, 150)
    assert (t.sigma_max, t.limite) == pytest.approx((208.04, 180), rel=REL)
    assert t.fracao_comprimida == pytest.approx(0.9972, abs=5e-5)
    assert not t.ok
    t = tensao(1000, 0, 1500, 3, 2, 2000)
    assert (t.sigma_max, t.metodo, t.ok) == (math.inf, "resultante fora da base", False)


def test_molas_nao_reduzem():
    s = sapata(cargas(Esforcos(N=3247, My=912)), 2.20, 3.30, 1.05,
               modelo_reacao="elastico", modelo_armadura_rigida="flexao")
    res = s.dimensionar()
    y = res.armaduras[1]
    assert y.Md == y.Md_linear == pytest.approx(1954.9, rel=REL)
    assert y.Md_modelo < 0.7 * y.Md
    assert (y.modelo_do_momento, y.modelo_comparado) == ("rigido", "elastico")
    assert res.combinacao_do_modelo == "ELU 1"


# Mx, My, contato, e por direção: faixa, equilíbrio na largura toda e M_d da rígida
TETO = [
    (600, 900, 0.3200, (2163.845, 1393.494), (726.478, 469.312), (1300, 850)),
    (700, 1050, 0.1800, (3564.300, 2299.624), (852.679, 552.171), (1300, 850)),
    (300, 600, 0.7706, (864.854, 573.256), (540.995, 305.226), (864.854, 573.256)),
]


def equilibrio(N, Mx, My, a, b, ap, bp, direcao):
    """∫p·braço dA além da face, em toda a largura: o pior lado, sem teto e sem
    faixa. Sai da reação do lado, cortada na face em vez de no eixo."""
    p = plano_sem_tracao(N, Mx, My, a, b)
    face = (ap if direcao == "X" else bp) / 2
    return max(R * x for R, x in (reacao_do_lado(p, a, b, direcao, s, s * face)
                                  for s in (1, -1)))


@pytest.mark.parametrize("Mx, My, contato, faixa_xy, equil, rigida", TETO)
def test_teto_na_sapata_rigida(Mx, My, contato, faixa_xy, equil, rigida):
    caso = (1000, Mx, My, 3, 2, 0.4, 0.3)
    assert plano_sem_tracao(*caso[:5]).fracao_comprimida == pytest.approx(
        contato, abs=5e-5)
    assert [equilibrio(*caso, d) for d in "XY"] == pytest.approx(equil, rel=REL)
    for h, esperado in ((0.90, rigida), (0.60, faixa_xy)):
        res = sapata(cargas(Esforcos(N=1000, Mx=Mx, My=My)), 3, 2, h).dimensionar()
        assert res.rigida == (h == 0.90)
        assert [ar.Md for ar in res.armaduras] == pytest.approx(esperado, rel=REL)
        assert [ar.Md_faixa for ar in res.armaduras] == pytest.approx(faixa_xy, rel=REL)
        for ar, maximo in zip(res.armaduras, (1300, 850)):
            avisos = [al for al in res.alertas
                      if al.startswith(f"Direção {ar.direcao}: em ")]
            inicio = (f"Direção {ar.direcao}: em ELU 1, só {contato * 100:.1f} % da base "
                      "encosta no solo. ")
            if contato > 0.7:
                assert avisos == []
            elif res.rigida:
                assert avisos == [inicio + f"O momento foi limitado a {maximo:.1f} kN·m, "
                                  "a carga toda na borda da sapata."]
            else:
                assert avisos == [inicio + f"O momento de {ar.Md:.1f} kN·m passa do "
                                  f"máximo possível, {maximo:.1f} kN·m. É conservador e, "
                                  "por ser sapata flexível, não foi limitado."]


def test_teto_fica_entre_o_equilibrio_e_a_carga_na_borda():
    rng, limitados = random.Random(15), 0
    for _ in range(3000):
        caso = N, _, _, a, b, ap, bp = sortear(rng, 0.85)
        if plano_sem_tracao(*caso[:5]) is None:
            continue
        girado = (N, caso[2], caso[1], b, a, bp, ap)
        for direcao, outra, L, larg in (("X", "Y", a - ap, b), ("Y", "X", b - bp, a)):
            m = momento_da_direcao(*caso, direcao, True)
            solto = momento_da_direcao(*caso, direcao, False)
            assert m.maximo == N * L / 2
            assert solto.total == m.da_faixa == momento_unitario(*caso, direcao) * larg
            assert m.total == min(m.da_faixa, m.maximo)
            assert m.total >= equilibrio(*caso, direcao) * (1 - 1e-9)
            assert momento_da_direcao(*girado, outra, True) == pytest.approx(m)
            limitados += m.total < m.da_faixa
    assert limitados > 300


def test_teto_nao_alcanca_cortante_nem_bielas():
    caso = (1000, 700, 1050)
    p = plano_sem_tracao(*caso, 3, 2)
    s = sapata(cargas(Esforcos(N=1000, Mx=700, My=1050)), 3, 2, 0.9)
    res = s.dimensionar()
    d = res.d
    esperado = max(faixa(p, 3, 2, "X", lado, 1.3 - d)[1] for lado in (1, -1))
    assert max(q.tau_sd for q in res.puncao if "dir. X" in q.contorno
               ) == pytest.approx(esperado, rel=1e-4)
    R, x = reacao_do_lado(p, 3, 2, "X", 1)
    b = res.bielas["X"]
    assert b.T == pytest.approx(R * (x - 0.1) / b.z)
    assert campo_momentos(s, res).mx_max * 2 == pytest.approx(3564.300, rel=REL)


@pytest.mark.parametrize("reacao", ["elastico", "grelha"])
def test_campo_e_molas_dao_o_mesmo_nome(reacao):
    # sem teto governaria a primeira (3564 kN·m contra 1300); com ele, a segunda
    combs = cargas(Esforcos(N=1000, Mx=700, My=1050), Esforcos(N=3500, My=900))
    for h, nome in ((0.90, "ELU 2"), (0.60, "ELU 1")):
        s = sapata(combs, 3, 2, h, modelo_reacao=reacao)
        res = s.dimensionar()
        assert res.combinacao_do_modelo == campo_momentos(s, res).combinacao == nome


def test_aviso_do_teto_so_quando_governa():
    pior = Esforcos(N=1000, Mx=700, My=1050)
    res = sapata(cargas(pior, Esforcos(N=5000)), 3, 2, 0.9).dimensionar()
    assert not any("limitado" in al for al in res.alertas)
    s = sapata(cargas(pior), 3, 2, 0.9)
    for _ in range(2):      # não acumula entre chamadas
        assert sum("limitado" in al for al in s.dimensionar().alertas) == 2


def celulas(N, Mx, My, a, b, ap, z):
    """T da v23, com a base toda comprimida: 60 células por metade."""
    x = (np.arange(60) + 0.5) * a / 120
    q = N / (a * b) + 12 * abs(My) / (b * a ** 3) * x
    R = q.sum() * a / 120 * b
    return R * ((q * x).sum() / q.sum() - ap / 4) / z


def test_bielas_com_a_base_comprimida_iguais_as_da_v23():
    rng = random.Random(16)
    for _ in range(300):
        N, Mx, My, a, b, *_ = sortear(rng, 0.16)
        ap = a * rng.uniform(0.1, 0.9)
        T = bielas_sapata(N, Mx, My, a, b, ap, b / 4, 0.5, 0.5, Concreto(30),
                          Aco(500))["X"].T
        assert T == pytest.approx(celulas(N, Mx, My, a, b, ap, 0.5), rel=2e-4)


def reprovacoes_da_tensao(sigma_adm, *esforcos):
    combs = [*cargas(Esforcos(N=100)), *cargas(*esforcos, tipo=TipoCombinacao.ELS_RARA)]
    s = sapata(combs, 3, 2, 0.6, sigma_adm=sigma_adm)
    s._peso_proprio = lambda *_: 0.0
    res = s.dimensionar()
    assert all(t.ok == (t.pico_ok and t.media_ok and t.area_ok) for t in res.tensoes)
    return [r for r in res.reprovacoes
            if "Estabilidade" not in r and "Sapata flexível" not in r]


@pytest.mark.parametrize("sigma_adm, esforcos, linhas", [
    (600, [(1000, 300, 600)],
     [("Base comprimida: 42,0 % pela área efetiva de Meyerhof, contra 66,7 % exigidos "
       "(ELS_RARA 1). O contato real é de 77,1 %.")]),
    (600, [(1000, 0, 900), (1000, 0, 1050)],
     ["Tensão no solo: σ_máx = 741 kPa contra 720 kPa admitidos (ELS_RARA 2).",
      "Base comprimida: 45,0 % contra 66,7 % exigidos (ELS_RARA 2)."]),
    (150, [(900, 0, 0), (1000, 0, 0), (1000, 0, 750)],
     ["Tensão no solo: σ_máx = 444 kPa contra 180 kPa admitidos (ELS_RARA 3).",
      "Tensão média no solo: 167 kPa contra 150 kPa admitidos (ELS_RARA 2)."]),
    (600, [(1000, 0, 1500), (1000, 0, 0), (1000, 1200, 0)],
     ["ELS_RARA 3: a carga cai fora da base."]),
    (600, [(-10, 0, 0)],
     ["ELS_RARA 1: a carga total arranca a sapata, sem compressão no solo."]),
    (600, [(1000, 0, 500)], []),
])
def test_uma_linha_por_criterio_de_tensao(sigma_adm, esforcos, linhas):
    combs = [Esforcos(N=N, Mx=Mx, My=My) for N, Mx, My in esforcos]
    assert reprovacoes_da_tensao(sigma_adm, *combs) == linhas


# --------------------------------------------------------------------------- #
#  Sem equilíbrio
# --------------------------------------------------------------------------- #
def test_sem_equilibrio_nunca_e_zero():
    fora = (1000, 0, 1500, 3, 2, 0.4, 0.3)
    assert plano_sem_tracao(*fora[:5]) is None
    with pytest.raises(SemEquilibrioError):
        momento_unitario(*fora, "X")
    with pytest.raises(SemEquilibrioError):
        bielas_sapata(*fora, 0.55, 0.55, Concreto(30), Aco(500))
    with pytest.raises(SemEquilibrioError):
        reacao_base_elastica(1000, 1500, 3, 2, 0.4, 0.6, 0.3, 26000, 30000)
    assert momento_unitario(-1000, 0, 1500, 3, 2, 0.4, 0.3, "X") == 0.0


@pytest.mark.parametrize("reacao", ["rigido", "elastico", "grelha", "envoltoria"])
def test_combinacao_sem_equilibrio_reprova(reacao):
    boa, ruim = Esforcos(N=1000, My=300), Esforcos(N=1000, My=1500)
    s = sapata(cargas(boa, ruim), 3, 2, 0.6, modelo_reacao=reacao)
    res = s.dimensionar()
    so_boa = sapata(cargas(boa), 3, 2, 0.6, modelo_reacao=reacao).dimensionar()
    assert res.sem_equilibrio == ["ELU 2"] and not res.aprovado
    assert res.reprovacoes == [SEM_EQUILIBRIO.format("ELU 2"), *so_boa.reprovacoes]
    assert [ar.Md for ar in res.armaduras] == [ar.Md for ar in so_boa.armaduras]
    assert campo_momentos(s, res).combinacao == "ELU 1"
    assert SEM_EQUILIBRIO.format("ELU 2") in memorial(res, s)


@pytest.mark.parametrize("metodo", ["face_pilar", "bastos_ceb70"])
def test_nenhuma_combinacao_com_equilibrio(metodo):
    s = sapata(cargas(Esforcos(N=1000, My=1500), Esforcos(N=-10)), 3, 2, 0.6,
               metodo_momento=metodo, modelo_reacao="rigido")
    res = s.dimensionar()
    # antes dela, só a do pilar que traciona (REQ-BASE-08)
    assert res.pilar_sem_compressao == ["ELU 2"]
    assert res.reprovacoes[1] == SEM_EQUILIBRIO.format("ELU 1")
    assert res.armaduras == [] and res.bielas == {} and not res.aprovado
    assert res.combinacao_do_modelo == ""
    assert not any("Altura útil nula" in al for al in res.alertas)
    with pytest.raises(SemEquilibrioError):
        campo_momentos(s, res)
    memorial(res, s)


def test_sem_equilibrio_basta_para_reprovar():
    res = sapata(cargas(Esforcos(N=1000, My=300)), 3, 2, 0.9).dimensionar()
    assert res.aprovado
    res.sem_equilibrio = ["ELU 2"]
    assert not res.aprovado


def test_automatico_cresce_a_base_ate_haver_equilibrio():
    combs = [*cargas(Esforcos(N=400, My=400)),
             *cargas(Esforcos(N=400), tipo=TipoCombinacao.ELS_RARA)]
    res = sapata(combs, 0, 0, 0, geometria_imposta=None).dimensionar()
    assert res.convergiu and res.sem_equilibrio == [] and res.a > 2.0
    travada = sapata(combs, 0, 0, 0, geometria_imposta=None, travar_a=1.0).dimensionar()
    assert travada.a == 1.0 and not travada.convergiu and not travada.aprovado
    assert travada.reprovacoes[0] == SEM_EQUILIBRIO.format("ELU 1")


# --------------------------------------------------------------------------- #
#  Propriedades
# --------------------------------------------------------------------------- #
def faixa(p, a, b, direcao, lado, c, n=4001):
    """m e v por integração numérica da pressão cortada em zero, na borda mais
    comprimida. Não usa as fórmulas do núcleo."""
    if direcao == "Y":
        a, b, p = b, a, p._replace(kx=p.ky, ky=p.kx)
    x = lado * np.linspace(a / 2 - c, a / 2, n)
    q = np.maximum(0, p.q0 + p.kx * x + abs(p.ky) * b / 2)
    braco = np.abs(x) - (a / 2 - c)
    return np.trapezoid(q * braco, np.abs(x)), np.trapezoid(q, np.abs(x))


def test_esforcos_iguais_a_integral_em_sorteio():
    rng, levantadas = random.Random(11), 0
    for _ in range(400):
        N, Mx, My, a, b, ap, bp = sortear(rng, 0.7)
        p = plano_sem_tracao(N, Mx, My, a, b)
        if p is None:
            continue
        levantadas += p.fracao_comprimida < 1
        d = rng.uniform(0.02, 0.15) * min(a, b)
        for direcao, c in (("X", (a - ap) / 2), ("Y", (b - bp) / 2)):
            lados = [faixa(p, a, b, direcao, s, c) for s in (1, -1)]
            assert momento_unitario(N, Mx, My, a, b, ap, bp, direcao) == pytest.approx(
                max(m for m, _ in lados), rel=1e-5)
            if direcao == "X" and c > d:
                v = max(faixa(p, a, b, "X", s, c - d)[1] for s in (1, -1))
                assert v_do_nucleo(N, Mx, My, a, b, ap, d) == pytest.approx(v, rel=1e-5)
    assert 150 < levantadas < 390


def test_reacoes_somam_a_carga_e_o_momento():
    rng = random.Random(12)
    for _ in range(500):
        N, Mx, My, a, b, *_ = sortear(rng, 0.8)
        p = plano_sem_tracao(N, Mx, My, a, b)
        if p is None:
            continue
        for direcao, M, L in (("X", My, a), ("Y", Mx, b)):
            eixo = rng.uniform(-0.3, 0.3) * L      # pilar fora do centro
            (R1, x1), (R2, x2) = (reacao_do_lado(p, a, b, direcao, lado, eixo)
                                  for lado in (1, -1))
            assert R1 + R2 == pytest.approx(N, rel=1e-7)
            assert R1 * x1 - R2 * x2 == pytest.approx(M - N * eixo, abs=1e-7 * N * L)


def test_simetrias():
    rng = random.Random(13)

    def tudo(N, Mx, My, a, b, ap, bp):
        T = bielas_sapata(N, Mx, My, a, b, ap, bp, 0.5, 0.5, Concreto(30), Aco(500))
        return [(momento_unitario(N, Mx, My, a, b, ap, bp, d), T[d].T,
                 v_do_nucleo(N, Mx, My, a, b, ap, 0.05, d) if ap == bp else 0,
                 plano_sem_tracao(N, Mx, My, a, b).pico(a, b)) for d in "XY"]

    for _ in range(100):
        N, Mx, My, a, b, ap, _ = sortear(rng, 0.6)
        bp = ap = min(ap, b / 3)
        if plano_sem_tracao(N, Mx, My, a, b) is None:
            continue
        # v_do_nucleo usa b_p = 0,30 na direção Y
        ap = bp = 0.30
        x, y = tudo(N, Mx, My, a, b, ap, bp)
        gx, gy = tudo(N, My, Mx, b, a, bp, ap)
        assert gy == pytest.approx(x, rel=1e-7) and gx == pytest.approx(y, rel=1e-7)
        for sx, sy in itertools.product((1, -1), repeat=2):
            ex, ey = tudo(N, sx * Mx, sy * My, a, b, ap, bp)
            assert ex == pytest.approx(x, rel=1e-7) and ey == pytest.approx(y, rel=1e-7)


def antigo(N, Mx, My, a, b, ap, bp, direcao):
    """momento_unitario da v23: lado pelo sinal de k e pressão cortada na face."""
    q0, kx, ky = N / (a * b), 12 * My / (b * a ** 3), 12 * Mx / (a * b ** 3)
    if direcao == "Y":
        a, ap, b, kx, ky = b, bp, a, ky, kx
    q0 += abs(ky) * b / 2
    c = (a - ap) / 2
    p_f, p_b = (max(0.0, q0 + abs(kx) * x) for x in (ap / 2, a / 2))
    return p_f * c ** 2 / 2 + (p_b - p_f) * c ** 2 / 3


def test_contra_a_versao_anterior():
    rng, inteiras = random.Random(14), 0
    for _ in range(3000):
        caso = sortear(rng, rng.choice((0.15, 0.7)))
        p = plano_sem_tracao(*caso[:5])
        if p is None:
            continue
        for direcao in "XY":
            novo, velho = momento_unitario(*caso, direcao), antigo(*caso, direcao)
            if p.fracao_comprimida == 1:
                inteiras += 1
                assert novo == pytest.approx(velho, rel=1e-12)
            else:
                assert novo >= velho * (1 - 1e-9)
    assert inteiras > 1000


def test_carga_centrada_nao_muda():
    assert v_do_nucleo(1000, 0, 0, 3, 2, 0.4, 0.55) == pytest.approx(
        1000 / 6 * 0.75, rel=1e-14)
    assert tensao(1000, 0, 0, 3, 2, 200).sigma_max == 1000 / 6


def test_esforcos_continuos_quando_a_borda_descola():
    for p_f, p_b in ((0, 100), (100, 0)):
        exato = esforcos_no_balanco(p_f, p_b, 1.3)
        for d in (1e-7, -1e-7):
            perto = esforcos_no_balanco(p_f + d * (not p_f), p_b + d * (not p_b), 1.3)
            assert perto == pytest.approx(exato, rel=1e-6)
    assert esforcos_no_balanco(-5, -1, 1) == esforcos_no_balanco(5, 1, -0.1) == (0, 0)


def test_horizontal_entra_com_a_altura():
    """Hx positivo comprime +x e Hy positivo, +y: H·h soma ao momento."""
    for reto, com_h in ((Esforcos(N=1000, My=750), Esforcos(N=1000, My=690, Hx=100)),
                        (Esforcos(N=1000, Mx=400), Esforcos(N=1000, Mx=340, Hy=100))):
        r1, r2 = (sapata(cargas(e), 3, 2, 0.6).dimensionar() for e in (reto, com_h))
        assert [x.Md for x in r1.armaduras] == pytest.approx([x.Md for x in r2.armaduras])
        assert [p.tau_sd for p in r1.puncao] == pytest.approx(
            [p.tau_sd for p in r2.puncao])


# --------------------------------------------------------------------------- #
#  Campo, molas e o que é publicado
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("Mx, My", [(0, 750), (0, -1000), (300, 600), (-300, 600)])
def test_campo_na_face_igual_ao_calculo(Mx, My):
    s = sapata(cargas(Esforcos(N=1000, Mx=Mx, My=My)), 3, 2, 0.6)
    res = s.dimensionar()
    campo = campo_momentos(s, res)
    x, y = res.armaduras
    assert campo.mx_max * 2 == pytest.approx(x.Md, rel=1e-9)
    assert campo.my_max * 3 == pytest.approx(y.Md, rel=1e-9)
    parte = 100 * plano_sem_tracao(1000, Mx, My, 3, 2).fracao_comprimida
    alerta, = campo.alertas
    assert alerta == (f"Só {parte:.1f} % da base encosta no solo. A pressão foi "
                      "refeita sem tração.")


def test_momento_linear_das_molas():
    r = reacao_base_elastica(1000, 1000, 3, 2, 0.4, 0.6, 0.3, 26000, 30000)
    assert r.momento_face_linear == pytest.approx(400.593, rel=REL)
    assert r.p_max_linear == pytest.approx(666.667, rel=0.03)    # no centro do trecho


@pytest.mark.parametrize("reacao", ["rigido", "elastico", "grelha", "envoltoria"])
@pytest.mark.parametrize("geometria", [(3, 2, 0.35), (3, 2, 0.9)])
def test_momento_adotado(reacao, geometria):
    res = sapata(cargas(Esforcos(N=1000, My=300), Esforcos(N=900, Mx=250)), *geometria,
                 modelo_reacao=reacao, modelo_armadura_rigida="flexao").dimensionar()
    for ar in res.armaduras:
        if reacao == "rigido":
            assert (ar.Md_modelo, ar.modelo_comparado) == (None, "")
        assert ar.Md == max(ar.Md_linear, ar.Md_modelo or 0)
        assert ar.modelo_do_momento == ("rigido" if ar.Md == ar.Md_linear
                                        else ar.modelo_comparado)


def test_modelo_nao_resolvido_fica_com_o_linear(monkeypatch):
    def falha(*_, **__):
        raise ValueError("sem solução")
    monkeypatch.setattr("calc_core.sapata_isolada.sapata.resolver_grelha", falha)
    res = sapata(cargas(Esforcos(N=1000, My=300)), 3, 2, 0.6,
                 modelo_reacao="grelha").dimensionar()
    assert "Grelha não pôde ser resolvida: sem solução" in res.alertas
    assert all(ar.Md == ar.Md_linear and ar.Md_modelo is None for ar in res.armaduras)


def test_ultima_passada_conta_para_convergiu(monkeypatch):
    s = sapata(cargas(Esforcos(N=1000)), 0, 0, 0, geometria_imposta=None,
               modelo_reacao="elastico")
    assert s.dimensionar().convergiu
    avaliar = s._avaliar

    def reprova_com_molas(*args):
        armaduras, _, *resto = avaliar(*args)
        return armaduras, not s.reacoes, *resto
    monkeypatch.setattr(s, "_avaliar", reprova_com_molas)
    res = s.dimensionar()
    assert not res.convergiu and not res.aprovado


def test_memorial_diz_qual_momento_foi_adotado():
    linear = sapata(cargas(Esforcos(N=3247, My=912)), 2.20, 3.30, 1.05,
                    modelo_reacao="elastico")
    texto = " ".join(memorial(linear.dimensionar(), linear).split())
    assert ("O modelo de molas de Winkler foi resolvido só na combinação ELU 1."
            in texto)
    assert "Foi adotado o maior: o modelo não reduz a armadura." in texto
    assert "Só comparação: a armadura vem das bielas." in texto
    res = linear.dimensionar()
    x = res.armaduras[0]
    x.modelo_do_momento, x.Md_modelo = "elastico", 2000.0
    texto = " ".join(memorial(res, linear).split())
    assert "O modelo de molas de Winkler dá 2000.0 kN.m, mais que os" in texto


def test_cortante_publica_de_onde_vem():
    res = sapata(cargas(Esforcos(N=1000, Mx=300, My=600)), 3, 2, 0.60).dimensionar()
    cortes = [p for p in res.puncao if p.trecho is not None]
    assert {p.contorno.split()[2] for p in cortes} == {"X", "Y"}
    for p in cortes:
        assert p.tau_sd == esforcos_no_balanco(p.p_secao, p.p_borda, p.trecho)[1]


def test_nomes_antigos_e_plano_unico():
    for nome in ("plano_sem_tracao", "PlanoPressoes", "_recortar", "_retangulo",
                 "_integrais", "_resultante_fora"):
        assert getattr(momentos_bastos, nome) is getattr(pressoes, nome)
    # o plano comum só é usado para montar o plano em equilíbrio
    from calc_core.sapata_isolada import bielas, momentos, rigidez
    from calc_core.sapata_isolada import sapata as modulo
    for m in (bielas, momentos, rigidez, modulo):
        chamadas = {no.func.id for no in ast.walk(ast.parse(inspect.getsource(m)))
                    if isinstance(no, ast.Call) and isinstance(no.func, ast.Name)}
        assert "plano_tensoes" not in chamadas
