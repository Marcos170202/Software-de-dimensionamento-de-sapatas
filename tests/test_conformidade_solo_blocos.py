"""GATE 3 (a7) de `solo_blocos.py`, e conferência de V37 e V38.

Oráculos que não usam o módulo: a carga pontual de Boussinesq integrada por
Gauss (numpy), o plano de contato sem tração resolvido à parte, fórmulas
fechadas e valores de tabela de livro-texto (Newmark/Fadum, citados de memória
do a7 e conferidos pela quadratura) e a apostila de Cintra, Aoki e Albiero
(2011), lida por imagem: Tab. 3.1 (p. 66) e exercício 2 (p. 96).
"""
import math
import random
from types import SimpleNamespace

import numpy as np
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
)
from calc_core.sapata_isolada.materiais import Aco, Concreto
from calc_core.sapata_isolada.momentos import momento_unitario
from calc_core.sapata_isolada.recalques import AnaliseRecalque
from calc_core.sapata_isolada.sapata import GeometriaImposta, OpcoesProjeto, Sapata

QP = TipoCombinacao.ELS_QP


# --------------------------------------------------------------------------- #
#  Oráculo: carga pontual 3·z³/(2·π·R⁵) integrada no polígono
# --------------------------------------------------------------------------- #
def gauss(n, a, b):
    t, w = np.polynomial.legendre.leggauss(n)
    return (a + b) / 2 + (b - a) / 2 * t, (b - a) / 2 * w


def pontos_do_poligono(poligono, n=120):
    """Pontos e pesos de Gauss em um polígono convexo (triângulos, Duffy)."""
    u, wu = gauss(n, 0, 1)
    U, V = np.meshgrid(u, u)
    W = np.outer(wu, wu)
    P0 = np.array(poligono[0])
    xs, ys, ws = [], [], []
    for p1, p2 in zip(poligono[1:], poligono[2:]):
        e1, e2 = np.array(p1) - P0, np.array(p2) - P0
        jac = abs(e1[0] * e2[1] - e1[1] * e2[0])
        xs.append((P0[0] + U * e1[0] + U * V * (e2[0] - e1[0])).ravel())
        ys.append((P0[1] + U * e1[1] + U * V * (e2[1] - e1[1])).ravel())
        ws.append((W * U * jac).ravel())
    return tuple(np.concatenate(v) for v in (xs, ys, ws))


def retangulo(a, b):
    return [(-a / 2, -b / 2), (a / 2, -b / 2), (a / 2, b / 2), (-a / 2, b / 2)]


def boussinesq(contorno, pressao, x, y, z):
    X, Y, W = contorno
    R2 = (X - x) ** 2 + (Y - y) ** 2 + z * z
    return float(np.sum(W * pressao(X, Y) * 3 * z ** 3 / (2 * math.pi * R2 ** 2.5)))


def recortar(poligono, c):
    saida = []
    for p, q in zip(poligono, poligono[1:] + poligono[:1]):
        vp, vq = (c[0] + c[1] * r[0] + c[2] * r[1] for r in (p, q))
        if vp >= 0:
            saida.append(p)
        if vp * vq < 0:
            t = vp / (vp - vq)
            saida.append((p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])))
    return saida


def contato(N, Mx, My, a, b):
    """(q0, kx, ky) e região comprimida, por Newton sobre N, My e Mx."""
    alvo = np.array([N, My, Mx])
    c = np.array([N / (a * b), 12 * My / (a ** 3 * b), 12 * Mx / (a * b ** 3)])
    for _ in range(60):
        regiao = recortar(retangulo(a, b), c)
        X, Y, W = pontos_do_poligono(regiao, 4)          # exato até grau 7
        base = np.array([np.ones_like(X), X, Y])
        J = (base * W) @ base.T
        novo = np.linalg.solve(J, alvo)
        if np.allclose(novo, c, rtol=1e-13, atol=1e-10):
            return novo, regiao
        c = novo
    raise AssertionError("oráculo não convergiu")


def analise(cargas, a=3.0, b=2.0, perfil=None, hf=1.5, gamma=18.0):
    combs = [Combinacao(f"S{i}", QP, Esforcos(N=c[0], Mx=c[1], My=c[2]))
             for i, c in enumerate(cargas)]
    solo = Solo(sigma_adm=300.0, gamma_solo=gamma, hf=hf, perfil=perfil)
    return sb.AnaliseBlocos(SimpleNamespace(solo=solo, combinacoes=combs),
                            SimpleNamespace(a=a, b=b, h=0.6, peso_proprio=0.0))


def pressao(N, Mx, My, a, b, gamma=0.0, hf=1.5):
    return analise([(N, Mx, My)], a, b, gamma=gamma, hf=hf).campo(0).pressao


def ds(p, x, y, z):
    return sb.acrescimo_tensao_ponto(p, x, y, z)


# --------------------------------------------------------------------------- #
#  ALTA — tabelas e fórmulas fechadas
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("m, n, tabela", [
    (0.1, 0.1, 0.0047), (0.5, 0.5, 0.0840), (0.5, 1.0, 0.1202),
    (1.0, 1.0, 0.1752), (1.0, 2.0, 0.1999), (2.0, 2.0, 0.2325),
    (3.0, 3.0, 0.2439),
])
def test_newmark_no_canto(m, n, tabela):
    canto = [(0, 0), (m, 0), (m, n), (0, n)]
    assert sb.influencia_poligono(canto, 0, 0, 1.0)[0] == pytest.approx(
        tabela, abs=1e-4)


@pytest.mark.parametrize("z_B, tabela", [(0.5, 0.701), (1.0, 0.336),
                                         (2.0, 0.108)])
def test_centro_da_quadrada(z_B, tabela):
    p = pressao(400.0, 0, 0, 2.0, 2.0)
    assert ds(p, 0, 0, 2.0 * z_B) / 100.0 == pytest.approx(tabela, abs=1e-3)


@pytest.mark.parametrize("z_B", [0.25, 0.5, 1.0, 2.0, 4.0])
def test_faixa_como_limite(z_B):
    """Sapata 2000 x 2: no centro, (α + sen α)/π."""
    B = 2.0
    p = pressao(100.0 * 2000 * B, 0, 0, 2000.0, B)
    alfa = 2 * math.atan(0.5 / z_B)
    assert ds(p, 0, 0, z_B * B) / 100 == pytest.approx(
        (alfa + math.sin(alfa)) / math.pi, rel=1e-6)


def test_carga_triangular():
    """p de 0 (x = 0) a 1 (x = 1) num quadrado unitário, z = 1: cantos."""
    quadrado = [(0, 0), (1, 0), (1, 1), (0, 1)]

    def canto(x):
        i, jx, _ = sb.influencia_poligono(quadrado, x, 0, 1.0)
        return x * i + jx              # q0 = 0, kx = 1

    assert canto(0.0) == pytest.approx(0.0666, abs=1e-4)
    assert canto(1.0) == pytest.approx(0.1086, abs=1e-4)


# --------------------------------------------------------------------------- #
#  ALTA — contra a quadratura, com alívio e base descolada
# --------------------------------------------------------------------------- #
CASOS = {
    "centrada": (1200, 0, 0, 3.0, 2.0),
    "biaxial": (1500, 100, 300, 3.0, 2.0),
    "nucleo_limite": (1000, 0, 500, 3.0, 2.0),
    "tracao_1d": (1000, 0, 750, 3.0, 2.0),
    "tracao_2d": (1144, 209, 308, 2.2, 2.0),
    "tracao_forte": (1000, 500, 750, 3.0, 2.0),
}
PONTOS = [(0, 0, 0.5), (0, 0, 2.0), (1.5, 1.0, 1.0), (-1.5, 0, 0.5),
          (0.7, -0.4, 0.3), (3.0, 2.0, 1.5)]


@pytest.mark.parametrize("caso", CASOS.values(), ids=CASOS)
def test_contra_quadratura(caso):
    N, Mx, My, a, b = caso
    p = pressao(N, Mx, My, a, b, gamma=18.0)
    (q0, kx, ky), regiao = contato(N, Mx, My, a, b)
    assert (p.q0, p.kx, p.ky) == pytest.approx((q0, kx, ky), rel=1e-7, abs=1e-6)
    comprimida = pontos_do_poligono(regiao, 160)
    base = pontos_do_poligono(retangulo(a, b), 160)
    for x, y, z in PONTOS:
        ref = (boussinesq(comprimida, lambda X, Y: q0 + kx * X + ky * Y, x, y, z)
               - boussinesq(base, lambda X, Y: p.alivio + 0 * X, x, y, z))
        assert ds(p, x, y, z) == pytest.approx(ref, abs=1e-3)


# --------------------------------------------------------------------------- #
#  ALTA — equilíbrio, 1/z², simetria, superposição, continuidade
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("caso", CASOS.values(), ids=CASOS)
@pytest.mark.parametrize("z", [3.0, 8.0])
def test_equilibrio_no_plano_infinito(caso, z):
    """x = z·tan u, até 200·z de cada lado: N − q_a·a·b, My e Mx."""
    N, Mx, My, a, b = caso
    p = pressao(N, Mx, My, a, b, gamma=18.0)
    fim = math.atan(200.0)        # |x| até 200·z; além disso, só ruído numérico
    u, wu = gauss(90, -fim, fim)
    s, ws = z * np.tan(u), wu * z / np.cos(u) ** 2
    pontos = [(x, y, z) for y in s for x in s]
    base = [sb._influencia(sb._lados_da_base(a, b), *q) for q in pontos]
    sigma = np.array(sb._acrescimos(p, pontos, base)).reshape(90, 90)
    F = sigma * np.outer(ws, ws)
    assert F.sum() == pytest.approx(N - p.alivio * a * b, rel=1e-4)
    assert (F * s).sum() == pytest.approx(My, abs=1e-4 * N * a)
    assert (F.T * s).sum() == pytest.approx(Mx, abs=1e-4 * N * b)


def test_decaimento_com_o_quadrado_da_profundidade():
    p = pressao(1500, 100, 300, 3.0, 2.0, gamma=18.0)
    P = 1500 - p.alivio * 6.0
    for z, tol in ((30.0, 1e-2), (300.0, 1e-4)):
        assert ds(p, 0, 0, z) * z * z == pytest.approx(
            3 * P / (2 * math.pi), rel=tol)


def test_simetria_superposicao_e_limite_centrado():
    rng = random.Random(11)
    for _ in range(150):
        a, b = rng.uniform(1, 4), rng.uniform(1, 4)
        N = rng.uniform(200, 3000)
        Mx = rng.uniform(-.2, .2) * N * b
        My = rng.uniform(-.2, .2) * N * a
        x, y, z = rng.uniform(-a, a), rng.uniform(-b, b), rng.uniform(.05, 6)
        v = ds(pressao(N, Mx, My, a, b), x, y, z)
        assert ds(pressao(N, My, Mx, b, a), y, x, z) == pytest.approx(v)
        assert ds(pressao(N, Mx, -My, a, b), -x, y, z) == pytest.approx(v)
        assert ds(pressao(N, -Mx, My, a, b), x, -y, z) == pytest.approx(v)
        centrada = ds(pressao(N, 0, 0, a, b), x, y, z)
        assert ds(pressao(N, 1e-9 * N, 1e-9 * N, a, b), x, y, z
                  ) == pytest.approx(centrada, rel=1e-7)
    # com a base toda comprimida o campo é linear nos esforços
    um, dois = (600, 30, 90), (900, -40, 150)
    soma = tuple(i + j for i, j in zip(um, dois))
    for x, y, z in PONTOS:
        assert ds(pressao(*soma, 3, 2), x, y, z) == pytest.approx(
            ds(pressao(*um, 3, 2), x, y, z) + ds(pressao(*dois, 3, 2), x, y, z))


def test_continuidade():
    """Na passagem para base descolada (6e/a = 1) e em z → 0."""
    for x, y, z in PONTOS:
        antes, depois = (ds(pressao(1000, 0, 500 * f, 3, 2), x, y, z)
                         for f in (1 - 1e-7, 1 + 1e-7))
        assert depois == pytest.approx(antes, abs=1e-3)
    p = pressao(1000, 0, 750, 3.0, 2.0)
    for x in (-1.2, -0.2, 0.9):
        assert ds(p, x, 0.3, 1e-7) == pytest.approx(
            max(0.0, p.q0 + p.kx * x), abs=1e-3)


def test_maximo_por_camada_contra_varredura():
    rng = random.Random(5)
    for _ in range(12):
        a, b = rng.uniform(1, 3), rng.uniform(1, 3)
        N = rng.uniform(500, 3000)
        an = analise([(N, rng.uniform(-.3, .3) * N * b,
                       rng.uniform(-.3, .3) * N * a)], a, b,
                     perfil=PerfilGeotecnico([
                         Camada("c", 1.5 + rng.uniform(.1, 1.5), Es=3e4),
                         Camada("d", 10.0, Es=3e4)]))
        campo = an.campo(0)
        if not campo.dsigma:
            continue
        for m in campo.maximos:
            if not m.z_topo or m.dsigma is None:
                continue
            cx, cy, vao = 0.0, 0.0, max(a, b)
            for _ in range(4):
                v, cx, cy = max(
                    (ds(campo.pressao, x, y, m.z_topo), x, y)
                    for x in np.linspace(cx - vao, cx + vao, 41)
                    for y in np.linspace(cy - vao, cy + vao, 41))
                vao /= 10
            assert -max(.2, .005 * v) <= m.dsigma - v <= 1e-3


# --------------------------------------------------------------------------- #
#  ALTA — fechamento com o recalque do memorial
# --------------------------------------------------------------------------- #
def no_centro(an, campo):
    m = an.malha
    return campo.afundamento[m.ys.index(0.0) * len(m.xs) + m.xs.index(0.0)]


@pytest.mark.parametrize("OCR, nivel", [(1.0, 3.0), (2.5, 3.0), (1.0, None),
                                        (1.0, 0.5)])
def test_fecha_com_o_memorial(OCR, nivel):
    """Projeto completo por `Sapata`: w no centro = imediato + adensamento."""
    perfil = PerfilGeotecnico([
        Camada("Aterro", 1.5, TipoSubstrato.ATERRO, 17, 19, nspt=6),
        Camada("Areia", 1.0, TipoSubstrato.GRANULAR, 18, 20, Es=30000),
        Camada("Argila", 2.0, TipoSubstrato.COESIVO, 16, 17, Cc=0.3, Cs=0.05,
               e0=1.0, OCR=OCR),
        Camada("Compacta", 4.0, TipoSubstrato.GRANULAR, 19, 21, Es=80000),
    ], nivel_agua=nivel)
    combs = gerar_combinacoes([
        CasoCarga("G", Esforcos(N=800, Mx=30, My=60)),
        CasoCarga.acidental("Q", Esforcos(N=250, Mx=10))])
    s = Sapata(Pilar(0.4, 0.3), Solo(sigma_adm=300.0, hf=1.5, perfil=perfil),
               Concreto(25.0), Aco(500.0), combs, 0.045,
               OpcoesProjeto(geometria_imposta=GeometriaImposta(3.0, 2.0, 0.6)))
    res = s.dimensionar()
    an = sb.AnaliseBlocos(s, res)
    qp = [i for i, c in enumerate(an.cargas) if c.tipo is QP]
    i = max(qp, key=lambda i: an.cargas[i].N)
    assert an.cargas[i].N / 6.0 == pytest.approx(res.q_servico)
    r = res.recalques
    assert no_centro(an, an.campo(i)) * 1000 == pytest.approx(
        r.recalque_imediato_mm + r.recalque_adensamento_mm, rel=1e-9)


# --------------------------------------------------------------------------- #
#  MÉDIA — exercício resolvido: Cintra et al., ex. 2, p. 96
# --------------------------------------------------------------------------- #
def test_exercicio_2_de_cintra():
    """Sapata 3 x 3, 200 kPa, Es = 16 MPa, rocha a 6 m da base.

    Livro: μ0·μ1·σ·B/Es = 0,86·0,56·200·3000/16000 = 18,1 mm (recalque MÉDIO
    de sapata flexível, ν = 0,5). O módulo soma Δσz/Es, sem efeito lateral nem
    embutimento: HIPOTESE_DIVERGENTE. Sem o μ0 o livro dá 21,0 mm.
    """
    perfil = PerfilGeotecnico([
        Camada("Argila rija", 7.5, TipoSubstrato.GRANULAR, 0.0, 0.0, Es=16000),
        Camada("Rocha", 2.0, TipoSubstrato.ROCHA, 0.0, 0.0)], nivel_agua=None)
    an = analise([(1800.0, 0, 0)], 3.0, 3.0, perfil=perfil)
    campo = an.campo(0)
    medio, centro = campo.plano_sapata[0] * 1000, no_centro(an, campo) * 1000
    base = pontos_do_poligono(retangulo(3, 3), 60)
    z, wz = gauss(24, 0.0, 6.0)
    u, wu = gauss(12, 0.0, 1.5)              # média em um quadrante
    ref = sum(wx * wy * wk * boussinesq(base, lambda X, Y: 200 + 0 * X, x, y, k)
              for x, wx in zip(u, wu) for y, wy in zip(u, wu)
              for k, wk in zip(z, wz)) / 2.25 / 16000 * 1000
    assert medio == pytest.approx(ref, rel=0.03)
    assert ref == pytest.approx(27.4, abs=0.2)
    assert centro == pytest.approx(33.6, abs=0.3)


# --------------------------------------------------------------------------- #
#  V38: recalque do núcleo contra o elástico completo (centro, flexível)
# --------------------------------------------------------------------------- #
def iw_centro(m):
    r = math.hypot(1.0, m)
    return 2 / math.pi * (math.log(m + r) + m * math.log((1 + r) / m))


@pytest.mark.parametrize("m, tabela_3_1", [(1, 1.12), (2, 1.52), (3, 1.78),
                                           (5, 2.10), (10, 2.53)])
def test_iw_fechado_confere_com_a_tabela_3_1(m, tabela_3_1):
    assert iw_centro(m) == pytest.approx(tabela_3_1, abs=0.015)


@pytest.mark.parametrize("m, razao", [(1, 0.87), (2, 0.78), (4, 0.66)])
def test_v38(m, razao):
    B, q, Es = 2.0, 100.0, 30000.0
    perfil = PerfilGeotecnico([Camada("Areia", 50.0, gamma_nat=0.0, Es=Es)])
    r = AnaliseRecalque(perfil, m * B, B, 0.0, q, espessura_fatia=0.5).executar()
    completo = q * B * (1 - 0.3 ** 2) * iw_centro(m) / Es * 1000
    assert r.recalque_imediato_mm / completo == pytest.approx(razao, abs=0.006)


@pytest.mark.parametrize("m, ate_2B", [(1, 0.795), (2, 0.712), (4, 0.605)])
def test_v38_o_que_falta_e_a_profundidade(m, ate_2B):
    """Com ν = 0, ε = σz/E é exato: parar em 2B perde o resto. Com ν > 0,
    ignorar σx e σy AUMENTA o resultado (1/(1 − ν²) no total)."""
    B, q, Es = 2.0, 100.0, 30000.0
    perfil = PerfilGeotecnico([Camada("Areia", 50.0, gamma_nat=0.0, Es=Es)])

    def razao(nu, **op):
        r = AnaliseRecalque(perfil, m * B, B, 0.0, q, **op).executar()
        return r.recalque_imediato_mm / (q * B * (1 - nu ** 2) * iw_centro(m)
                                         / Es * 1000)

    assert razao(0.0) == pytest.approx(ate_2B, abs=0.003)
    assert razao(0.0, profundidade_influencia=50.0) > 0.96
    assert razao(0.3, profundidade_influencia=50.0) > 1.05


# --------------------------------------------------------------------------- #
#  V37: momento na face com tração na base (uma direção)
# --------------------------------------------------------------------------- #
def face_exata(N, e, a, b, ap):
    """Base descolada: triângulo de comprimento 3·(a/2 − e)."""
    Lc = 3 * (a / 2 - e)
    pmax = 2 * N / (b * Lc)
    c = (a - ap) / 2
    x = np.linspace(0, c, 200001)            # distância à borda comprimida
    f = np.clip(pmax * (1 - x / Lc), 0, None) * (c - x) * b
    return float(np.sum((f[1:] + f[:-1]) / 2) * (x[1] - x[0]))


@pytest.mark.parametrize("fracao, ap_a, falta", [
    (0.75, 0.001, 0.036), (0.75, 0.2, 0.042), (0.75, 0.4, 0.048),
    (0.75, 0.8, 0.058), (0.50, 0.001, 0.125), (0.50, 0.2, 0.159),
    (0.50, 0.4, 0.1875), (0.50, 0.8, 0.232),
])
def test_v37(fracao, ap_a, falta):
    N, a, b = 1000.0, 3.0, 2.0
    e = a / 2 - fracao * a / 3
    nucleo = momento_unitario(N, 0, N * e, a, b, ap_a * a, 0.4, "X") * b
    assert 1 - nucleo / face_exata(N, e, a, b, ap_a * a) == pytest.approx(
        falta, abs=0.001)
