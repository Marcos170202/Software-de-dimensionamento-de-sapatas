"""GATE 3 (a7): momentos segundo Bastos contra a apostila e contra a física.

Entradas e valores impressos lidos das páginas de `Sapatas.pdf` (BASTOS, UNESP
Bauru, out. 2023). Os esforços entram CARACTERÍSTICOS, como no enunciado, e são
majorados por 1,4; a sapata passa por `Sapata.dimensionar` com a altura do
livro. O oráculo físico é uma integração por fibras independente do módulo.
"""
import random

import numpy as np
import pytest

from calc_core.sapata_isolada import momentos_bastos as mb
from calc_core.sapata_isolada.acoes import (
    Combinacao,
    Esforcos,
    Pilar,
    TipoCombinacao,
)
from calc_core.sapata_isolada.geotecnia import Solo
from calc_core.sapata_isolada.materiais import Aco, Concreto
from calc_core.sapata_isolada.sapata import GeometriaImposta, OpcoesProjeto, Sapata

FYD = 43.48  # kN/cm², valor da apostila

# N_k, Mx_k, My_k, a, b, h, a_p, b_p, fck, cobrimento, sigma_adm
EXEMPLOS = {
    1: (1250, 0, 0, 2.65, 2.05, 0.70, 0.80, 0.20, 25, 0.040, 260),  # p. 31-34
    3: (1600, 0, 100, 3.00, 2.20, 0.80, 1.00, 0.20, 25, 0.040, 300),  # p. 48-52
    # Ex. 4: o "Mx = 280" do livro dá e_x, ao longo de A: é o My do software.
    4: (1040, 190, 280, 2.20, 2.00, 0.75, 0.60, 0.40, 20, 0.045, 500),  # p. 53-56
    5: (1600, 0, 100, 3.00, 2.20, 0.60, 1.00, 0.20, 25, 0.040, 300),  # p. 61-64
}


def resolver(n, metodo, h=None, horizontais=(0.0, 0.0), esforcos=None):
    N, Mx, My, a, b, h_livro, ap, bp, fck, cob, sig = EXEMPLOS[n]
    h = h or h_livro
    k = esforcos or Esforcos(N=N, Mx=Mx, My=My, Hx=horizontais[0],
                             Hy=horizontais[1])
    combs = [Combinacao("ELU", TipoCombinacao.ELU, k * 1.4),
             Combinacao("ELS", TipoCombinacao.ELS_RARA, k)]
    op = OpcoesProjeto(metodo_momento=metodo, verificar_recalque=False,
                       modelo_armadura_rigida="flexao",
                       geometria_imposta=GeometriaImposta(a, b, h))
    return Sapata(Pilar(ap, bp), Solo(sigma_adm=sig, hf=1.5), Concreto(fck),
                  Aco(500), combs, cob, op).dimensionar()


def direcoes(res):
    assert res.momento_bastos.aplicado, res.momento_bastos.motivos
    return res.momento_bastos.direcoes["X"], res.momento_bastos.direcoes["Y"]


# --------------------------------------------------------------------------- #
#  Apostila
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("n, metodo, impresso, tol", [
    # p. 33: p_d arredondado para 0,03221 kN/cm²
    (1, "bastos_ceb70", (360.53, 389.24), (2e-4, 2e-4)),
    # p. 50-51: P1 = 4,02 e P2 = 0,19 arredondados antes do produto (X)
    (3, "bastos_ceb70", (540.59, 540.10), (2e-3, 2e-4)),
    # p. 63: áreas trapezoidais
    (5, "bastos_trapezios", (451.11, 345.33), (1e-4, 1e-4)),
], ids=["ex1-ALTA", "ex3-ALTA", "ex5-ALTA"])
def test_momento_do_metodo_contra_o_impresso(n, metodo, impresso, tol):
    for m, valor, rel in zip(direcoes(resolver(n, metodo)), impresso, tol):
        assert m.M_metodo == pytest.approx(valor, rel=rel)


@pytest.mark.parametrize("n, metodo, d, momentos, as_impresso", [
    (1, "bastos_ceb70", 65, (360.53, 389.24), (15.01, 16.20)),   # p. 34
    (3, "bastos_ceb70", 75, (540.59, 540.10), (19.50, 19.49)),   # p. 51
    (5, "bastos_trapezios", 55, (451.11, 345.33), (22.18, 16.98)),  # p. 63-64
], ids=["ex1", "ex3", "ex5"])
def test_as_impresso_sai_da_formula_do_livro(n, metodo, d, momentos, as_impresso):
    """A_s = M/(0,85·d·f_yd) não foi implementada (REQ-BASTOS-07). Serve para
    mostrar que a diferença de A_s está na fórmula, não no momento."""
    res = resolver(n, metodo)
    for m, M, As in zip(direcoes(res), momentos, as_impresso):
        assert m.M_metodo * 100 / (0.85 * d * FYD) == pytest.approx(
            As * m.M_metodo / M, rel=2e-3)
    # o software usa o bloco retangular (NBR 6118, 17.2.2), C25: z > 0,85·d
    for ar, m, larg in zip(res.armaduras, direcoes(res),
                           (EXEMPLOS[n][4], EXEMPLOS[n][3])):
        sigma = 0.85 * 25e3 / 1.4
        z_2 = ar.d ** 2 - 2 * m.M_d / (sigma * larg)
        exato = sigma * larg * (ar.d - z_2 ** 0.5) / (500e3 / 1.15)
        assert ar.As_flexao == pytest.approx(exato, rel=1e-6)


@pytest.mark.parametrize("n, metodo, adotado, governa", [
    (1, "bastos_ceb70", (360.574, 389.279), ("metodo", "metodo")),
    (3, "bastos_ceb70", (539.678, 572.727), ("metodo", "face")),
    (5, "bastos_trapezios", (451.111, 572.727), ("metodo", "face")),
], ids=["ex1", "ex3", "ex5"])
def test_momento_adotado(n, metodo, adotado, governa):
    res = resolver(n, metodo)
    for m, ar, M, g in zip(direcoes(res), res.armaduras, adotado, governa):
        assert ar.Md == pytest.approx(M, rel=1e-4)
        assert m.governa == g


def test_ex5_trapezios_do_livro_fica_abaixo_do_equilibrio():
    """ERRO_NA_FONTE: N/4 para um trapézio que tem 2,0 de 6,6 m² da base."""
    _, y = direcoes(resolver(5, "bastos_trapezios"))
    equilibrio_na_face = 2240 / (3.0 * 2.2) * 1.0 ** 2 / 2 * 3.0
    assert equilibrio_na_face == pytest.approx(509.09, abs=0.01)
    assert y.M_metodo == pytest.approx(345.33, abs=0.01)
    assert y.M_metodo < equilibrio_na_face
    assert y.M_d >= equilibrio_na_face


def test_ex5_retangulos_pela_eq_151():
    """A apostila não calcula o Ex. 5 por retângulos: valor das eqs. 1.51/1.52."""
    for m in direcoes(resolver(5, "bastos_retangulos")):
        assert m.M_metodo == pytest.approx(2240 * 2.0 / 8, rel=1e-4)


@pytest.mark.parametrize("p, x, larg, impresso", [
    (454.0, 0.89, 2.0, 359.61), (403.0, 0.86, 2.2, 327.86),
], ids=["S1A", "S1B"])
def test_ex4_com_a_hipotese_do_autor(p, x, larg, impresso):
    """HIPOTESE_DIVERGENTE: o autor usa pressão uniforme de referência (p. 56).
    Forçada a hipótese (carga centrada p·A·B), o software devolve o impresso."""
    ap, a = (0.60, 2.20) if larg == 2.0 else (0.40, 2.00)
    s1 = mb.momento_ceb70(p * a * larg, 0, 0, a, larg, ap, 0.4, "X")
    assert s1.x_S1 == pytest.approx(x)
    assert s1.M == pytest.approx(impresso, rel=5e-4)


def test_ex4_tensoes_contra_o_abaco():
    """p. 55: 591, 317, 215 e -59 kPa, lidos no ábaco. A tensão fictícia do
    vértice tracionado não se compara: o software devolve o plano sem tração."""
    N, Mx, My = 1.1 * 1040, 1.1 * 190, 1.1 * 280
    plano = mb.plano_sem_tracao(N, Mx, My, 2.2, 2.0)
    for sx, sy, abaco, tol in ((1, 1, 591, 0.01), (1, -1, 317, 0.05),
                               (-1, 1, 215, 0.05)):
        s = plano.q0 + sx * plano.kx * 1.1 + sy * plano.ky * 1.0
        assert s == pytest.approx(abaco, rel=tol)


def test_horizontais_entram_na_base_com_h():
    """Mx + Hy·h e My + Hx·h, como no momento da face."""
    com_h = direcoes(resolver(3, "bastos_ceb70", horizontais=(50.0, 0.0)))
    no_momento = direcoes(resolver(
        3, "bastos_ceb70", esforcos=Esforcos(N=1600, My=100 + 50 * 0.80)))
    for p, q in zip(com_h, no_momento):
        assert p.M_metodo == pytest.approx(q.M_metodo, rel=1e-12)


# --------------------------------------------------------------------------- #
#  Física: oráculo por fibras
# --------------------------------------------------------------------------- #
def fibras(plano, a, b, n=800):
    x = ((np.arange(n) + 0.5) / n - 0.5) * a
    y = ((np.arange(n) + 0.5) / n - 0.5) * b
    X, Y = np.meshgrid(x, y)
    p = np.clip(plano.q0 + plano.kx * X + plano.ky * Y, 0.0, None)
    return X, Y, p * (a / n) * (b / n)


def casos(semente, quantos, limite):
    rng = random.Random(semente)
    while quantos:
        a, b = rng.uniform(1.0, 4.0), rng.uniform(1.0, 4.0)
        N = rng.uniform(100.0, 4000.0)
        ex, ey = (rng.uniform(-limite, limite) for _ in "xy")
        q = (N, ey * N * b, ex * N * a, a, b,
             a * rng.uniform(0.1, 0.5), b * rng.uniform(0.1, 0.5))
        if mb.plano_sem_tracao(*q[:5]) is not None:
            quantos -= 1
            yield q


@pytest.mark.parametrize("N, Mx, My, a, b, ap, bp", list(casos(1, 40, 0.35)))
def test_equilibrio_e_momento_em_s1(N, Mx, My, a, b, ap, bp):
    plano = mb.plano_sem_tracao(N, Mx, My, a, b)
    X, Y, F = fibras(plano, a, b)
    assert F.sum() == pytest.approx(N, rel=1e-4)
    assert (F * X).sum() == pytest.approx(My, abs=2e-4 * N * a)
    assert (F * Y).sum() == pytest.approx(Mx, abs=2e-4 * N * b)
    x0 = a / 2 - ((a - ap) / 2 + 0.15 * ap)
    s = 1.0 if plano.kx >= 0 else -1.0
    M = (F * np.clip(s * X - x0, 0.0, None)).sum()
    lado = max(M, (F * np.clip(-s * X - x0, 0.0, None)).sum())
    assert mb.momento_ceb70(N, Mx, My, a, b, ap, bp, "X").M == pytest.approx(
        lado, rel=2e-3)


# --------------------------------------------------------------------------- #
#  Simetria, invariância, monotonia e limite de carga centrada
# --------------------------------------------------------------------------- #
def momento(metodo, q, direcao="X"):
    N, Mx, My, a, b, ap, bp = q
    if metodo == "bastos_ceb70":
        return mb.momento_ceb70(N, Mx, My, a, b, ap, bp, direcao).M
    N_eq, _ = mb.carga_uniformizada(N, Mx, My, a, b)
    dim, dim_p, larg, larg_p = ((a, ap, b, bp) if direcao == "X"
                                else (b, bp, a, ap))
    if metodo == "bastos_retangulos":
        return mb.momento_retangulos(N_eq, dim, dim_p)
    return mb.momento_trapezios(N_eq, dim, dim_p, larg, larg_p)


METODOS = ("bastos_ceb70", "bastos_retangulos", "bastos_trapezios")


@pytest.mark.parametrize("metodo", METODOS)
def test_simetria_e_linearidade(metodo):
    for q in casos(2, 100, 0.30):
        N, Mx, My, a, b, ap, bp = q
        M = momento(metodo, q)
        assert momento(metodo, (N, My, Mx, b, a, bp, ap), "Y") == pytest.approx(M)
        assert momento(metodo, (N, -Mx, -My, a, b, ap, bp)) == pytest.approx(M)
        assert momento(metodo, (2 * N, 2 * Mx, 2 * My, a, b, ap, bp)
                       ) == pytest.approx(2 * M, rel=1e-8)


@pytest.mark.parametrize("metodo", METODOS)
def test_monotonia(metodo):
    """M cresce com |My| e com o lado, e diminui com o lado do pilar."""
    for q in casos(3, 100, 0.25):
        N, Mx, My, a, b, ap, bp = q
        M = momento(metodo, q)
        piso = M * (1 - 1e-8)
        assert momento(metodo, (N, Mx, My * 1.1, a, b, ap, bp)) >= piso
        assert momento(metodo, (N, Mx, My, a, b, ap * 0.9, bp)) >= piso
        centrada = (N, 0, 0, a, b, ap, bp)
        assert momento(metodo, (N, 0, 0, a * 1.1, b, ap, bp)) >= momento(
            metodo, centrada)


@pytest.mark.parametrize("metodo", METODOS)
def test_limite_de_carga_centrada(metodo):
    for q in casos(4, 50, 0.0):
        N, _, _, a, b, ap, bp = q
        quase = (N, 1e-9 * N * b, 1e-9 * N * a, a, b, ap, bp)
        for d in "XY":
            assert momento(metodo, quase, d) == pytest.approx(
                momento(metodo, q, d), rel=1e-6)
