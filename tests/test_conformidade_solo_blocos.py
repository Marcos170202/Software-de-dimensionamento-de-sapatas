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


# =========================================================================== #
#  v23, REQ-BLOCOS-10: tronco 2V:1H, isóbaras, trechos e descoladas
# =========================================================================== #
# Segundo oráculo: integral em y analítica e em x por Gauss com x = X + z·senh t.
_T, _WT = np.polynomial.legendre.leggauss(128)


def campo_por_faixas(poligono, q0, kx, ky, X, Y, Z):
    """σz de pressão q0 + kx·x + ky·y num polígono convexo, em vetores."""
    X, Y, Z = (np.asarray(v, float).ravel() for v in np.broadcast_arrays(X, Y, Z))
    lados = list(zip(poligono, poligono[1:] + poligono[:1]))
    cortes = sorted({p[0] for p in poligono})
    soma = np.zeros_like(X)
    for xa, xb in zip(cortes, cortes[1:]):
        if xb - xa < 1e-12:
            continue
        cruzam = [(p, q) for p, q in lados
                  if min(p[0], q[0]) <= xa + 1e-12 and max(p[0], q[0]) >= xb - 1e-12
                  and abs(q[0] - p[0]) > 1e-12]
        meio = (xa + xb) / 2

        def reta(lado, x):
            (x1, y1), (x2, y2) = lado
            return y1 + (y2 - y1) * (x - x1) / (x2 - x1)

        cruzam.sort(key=lambda lado: reta(lado, meio))
        t0, t1 = np.arcsinh((xa - X) / Z), np.arcsinh((xb - X) / Z)
        t = (t0 + t1)[:, None] / 2 + (t1 - t0)[:, None] / 2 * _T
        x = X[:, None] + Z[:, None] * np.sinh(t)
        c2 = (Z[:, None] * np.cosh(t)) ** 2
        dx = Z[:, None] * np.cosh(t) * _WT * (t1 - t0)[:, None] / 2

        def primitivas(y):
            v = y - Y[:, None]
            R3 = (c2 + v * v) ** 1.5
            return v * (2 * v * v + 3 * c2) / (3 * c2 * c2 * R3), -1 / (3 * R3)

        F0a, F1a = primitivas(reta(cruzam[0], x))
        F0b, F1b = primitivas(reta(cruzam[-1], x))
        f = (q0 + kx * x + ky * Y[:, None]) * (F0b - F0a) + ky * (F1b - F1a)
        soma += np.sum(f * dx, axis=1)
    return 3 * Z ** 3 / (2 * math.pi) * soma


def liquido(N, Mx, My, a, b, alivio):
    """Δσz(x, y, z) da pressão sem tração menos o alívio, sem o módulo."""
    (q0, kx, ky), regiao = contato(N, Mx, My, a, b)

    def f(x, y, z):
        return (campo_por_faixas(regiao, q0, kx, ky, x, y, z)
                - campo_por_faixas(retangulo(a, b), alivio, 0, 0, x, y, z))

    area = 0.5 * abs(sum(p[0] * q[1] - q[0] * p[1]
                         for p, q in zip(regiao, regiao[1:] + regiao[:1])))
    return f, area / (a * b)


def plano_de(f, eixo, plano):
    if eixo == "y":
        return lambda h, z: f(h, plano, z)
    return lambda h, z: f(plano, h, z)


def desvio_ate_a_curva(g, h, z, t, B):
    """Distância ao longo do gradiente até Δσz = t, em B (inf se > 0,5 B)."""
    d = 1e-4 * B
    v = g([h, h + d, h - d, h, h], [z, z, z, z + d, z - d])
    grad = np.array([v[1] - v[2], v[3] - v[4]]) / (2 * d)
    grad /= np.linalg.norm(grad)
    sentido = 1 if t > v[0] else -1
    s = np.linspace(0, 0.5 * B, 501)[1:]
    zs = z + sentido * grad[1] * s
    ok = zs > 0
    valores = g(h + sentido * grad[0] * s[ok], zs[ok])
    passou = np.nonzero((valores - t) * (v[0] - t) <= 0)[0]
    return s[passou[0]] / B if len(passou) else math.inf


def conferir_isobaras(an, i, eixo, plano, f, fracao, B, conferir_fundo=True):
    """Pior erro (fração de q_m), pior desvio onde erro > 2 % e falhas."""
    g = plano_de(f, eixo, plano)
    q_m = an.q_liquida_media(i)
    pior = desvio = 0.0
    falhas = []
    curvas = an.isobaras(i, eixo, plano)
    for iso in curvas:
        assert iso.tensao == pytest.approx(iso.nivel * q_m, rel=1e-12)
        pontos = []
        for c in iso.curvas:
            v = np.array(c)
            pontos += [v, (v[1:] + v[:-1]) / 2]
        P = np.concatenate(pontos)
        P = P[P[:, 1] >= 0.05 * B]
        if len(P):
            erro = np.abs(g(P[:, 0], P[:, 1]) - iso.tensao) / q_m
            pior = max(pior, erro.max())
            for k in np.nonzero(erro > 0.02)[0]:
                dv = desvio_ate_a_curva(g, P[k, 0], P[k, 1], iso.tensao, B)
                desvio = max(desvio, dv)
                if fracao >= 0.75 or dv > 0.03:
                    falhas.append(("tolerancia", iso.nivel, erro[k], dv, fracao))
        if conferir_fundo and not iso.aberta and iso.fundo[1] >= 0.07 * B:
            meia = (an.malha.xs if eixo == "y" else an.malha.ys)[-1]
            h = np.linspace(-meia, meia, 1201)
            for dz, dentro in ((-0.02 * B, True), (0.02 * B, False)):
                if (g(h, np.full_like(h, iso.fundo[1] + dz)).max()
                        >= iso.tensao) != dentro:
                    falhas.append(("fundo", iso.nivel, iso.fundo[1], dz, fracao))
    return pior, desvio, falhas, curvas


def sorteio_de_plano(rng, contato_minimo=0.35):
    """Sapata, carga, alívio e plano de corte ao acaso."""
    while True:
        a, b = rng.uniform(1, 4), rng.uniform(1, 4)
        N = rng.uniform(300, 4000)
        e = rng.choice([0.0, 0.15, 0.3, 0.45])
        My, Mx = rng.uniform(-e, e) * N * a, rng.uniform(-e, e) * N * b
        if abs(My) / N >= .47 * a or abs(Mx) / N >= .47 * b:
            continue
        alivio = rng.choice([0.0, rng.uniform(0, 0.6) * N / (a * b)])
        an = analise([(N, Mx, My)], a, b, gamma=alivio / 1.5)
        p = an.campo(0).pressao
        if p is None or p.fracao_comprimida < contato_minimo:
            continue
        eixo = rng.choice("xy")
        meia = (an.malha.xs if eixo == "x" else an.malha.ys)[-1]
        lado = a if eixo == "x" else b
        plano = rng.choice([0.0, rng.uniform(-lado / 2, lado / 2),
                            rng.uniform(-meia, meia)])
        f, fracao = liquido(N, Mx, My, a, b, alivio)
        return an, eixo, plano, f, fracao, min(a, b)


def test_oraculo_por_faixas():
    """O segundo oráculo contra a quadratura 2D e a fórmula de Holl."""
    (q0, kx, ky), regiao = contato(1000, 500, 750, 3.0, 2.0)
    nos = pontos_do_poligono(regiao, 200)
    for x, y, z in PONTOS:
        assert campo_por_faixas(regiao, q0, kx, ky, x, y, z)[0] == pytest.approx(
            boussinesq(nos, lambda X, Y: q0 + kx * X + ky * Y, x, y, z), abs=1e-4)
    canto = [(0, 0), (1, 0), (1, 1), (0, 1)]
    for z in (0.02, 0.3, 1.0, 5.0):
        i = sb.influencia_poligono(canto, 0.3, 0.7, z)[0]
        assert campo_por_faixas(canto, 1, 0, 0, 0.3, 0.7, z)[0] == pytest.approx(
            i, abs=1e-9)


# --- ALTA: tronco ----------------------------------------------------------- #
def perfil_s():
    return PerfilGeotecnico([
        Camada("Aterro", 1.5, TipoSubstrato.ATERRO, 17, 19, nspt=6),
        Camada("Areia media", 1.0, TipoSubstrato.GRANULAR, 18, 20, Es=30000),
        Camada("Argila", 2.0, TipoSubstrato.COESIVO, 16, 17, Cc=.3, e0=1.0),
        Camada("Compacta", 4.0, TipoSubstrato.GRANULAR, 19, 21, Es=80000)],
        nivel_agua=3.0)


def test_tronco_equilibrio_e_geometria():
    """Alívio de mão: 1,5 m x 17 kN/m³ = 25,5 kPa; carga = N − 25,5·6."""
    an = analise([(1500, 100, 300)], perfil=perfil_s())
    assert an.q_liquida_media(0) == pytest.approx(224.5)
    assert an.motivo_sem_espalhamento(0) == ""
    assert an.profundidade_do_tronco == pytest.approx(4.0)
    for z in np.linspace(0, 4, 41):
        e = an.espalhamento(0, float(z))
        assert (e.a_eq, e.b_eq) == pytest.approx((3 + z, 2 + z))
        assert e.dsigma_area * (3 + z) * (2 + z) == pytest.approx(1347.0)
        assert e.carga == pytest.approx(1347.0)
    for z, s in ((0, 224.5), (1, 112.25), (1.5, 85.5238), (2, 67.35),
                 (4, 32.0714)):
        assert an.espalhamento(0, z).dsigma_area == pytest.approx(s, abs=1e-4)


def test_tronco_cortes():
    """Todo ponto do contorno está numa face do tronco: meia largura (L + z)/2."""
    an = analise([(1500, 100, 300)], perfil=perfil_s())
    for eixo, no_plano, normal in (("y", 3.0, 2.0), ("x", 2.0, 3.0)):
        for plano in (0.0, 0.6, -0.9, 1.2, -1.7, 2.6, 3.4):
            for z in (0.5, 2.0, 4.0):
                pts = an.contorno_do_tronco(0, eixo, plano, z)
                entra = max(0.0, 2 * abs(plano) - normal)
                if entra >= z:
                    assert pts == ()
                    continue
                assert [p[1] for p in pts] == pytest.approx([entra, z, z, entra])
                for (h, zi), sinal in zip(pts, (-1, -1, 1, 1)):
                    assert h == pytest.approx(sinal * (no_plano + zi) / 2)
    assert an.contorno_do_tronco(0, "y", 1.5, 4.0) == (
        (-2.0, 1.0), (-3.5, 4.0), (3.5, 4.0), (2.0, 1.0))


@pytest.mark.parametrize("carga, motivo, q_m", [
    ((120, 0, 0), sb.SEM_CARGA_LIQUIDA, None),          # só alívio
    ((153.2, 0, 0), sb.SEM_CARGA_LIQUIDA, None),        # q_m = 0,033 kPa
    ((153.6, 0, 0), "", 0.1),
    ((1000, 0, 750), sb.BASE_DESCOLADA, 1000 / 6 - 25.5),
    ((150, 0, 100), sb.SEM_CARGA_LIQUIDA, None),        # descolada e sem carga
    ((-10, 0, 0), sb.SEM_COMPRESSAO, None),
    ((1000, 0, 1500), sb.RESULTANTE_FORA, None),
], ids=["so_alivio", "no_limite", "acima", "descolada", "ordem", "sem_N", "fora"])
def test_quando_nao_ha_tronco(carga, motivo, q_m):
    an = analise([carga], perfil=perfil_s())
    assert an.motivo_sem_espalhamento(0) == motivo
    obtido = an.q_liquida_media(0)
    assert obtido is None if q_m is None else obtido == pytest.approx(q_m)
    assert (an.espalhamento(0, 1.0) is None) == bool(motivo)
    assert (an.contorno_do_tronco(0, "y", 0.0, 1.0) == ()) == bool(motivo)
    # nível com nivel·q_m <= 0,05 kPa fica fora
    assert [c.nivel for c in an.isobaras(0)] == [
        n for n in sb.NIVEIS_ISOBARAS if q_m is not None and n * q_m > 0.05
    ][:len(an.isobaras(0))]
    assert bool(an.isobaras(0)) == (q_m is not None)
    for ruim in ((0, -0.1), (0, 4.1), (0, math.nan)):
        with pytest.raises(ValueError):
            an.espalhamento(*ruim)
    with pytest.raises(IndexError):
        an.q_liquida_media(1)
    for args in (("z", 0.0), ("y", 9.0), ("y", 0.0, (0.0,)), ("y", 0.0, (1.1,))):
        with pytest.raises(ValueError):
            an.isobaras(0, *args)


# --- ALTA: bulbo contra valores publicados ---------------------------------- #
def fundos(an, eixo="y"):
    return {c.nivel: c for c in an.isobaras(0, eixo)}


def bisseccao(f, lo=0.01, hi=60.0):
    for _ in range(60):
        meio = (lo + hi) / 2
        lo, hi = (meio, hi) if f(meio) > 0 else (lo, meio)
    return lo


def profundo(cargas, a, b):
    combs = [Combinacao("S", QP, Esforcos(N=cargas))]
    solo = Solo(sigma_adm=300.0, gamma_solo=0.0, hf=1.5)
    return sb.AnaliseBlocos(SimpleNamespace(solo=solo, combinacoes=combs),
                            SimpleNamespace(a=a, b=b, h=0.6, peso_proprio=0.0),
                            profundidade=4 * min(a, b))


def test_bulbo_da_quadrada():
    """No eixo, por Newmark; 10 % em cerca de 2B e 20 % em 1,4B a 1,5B."""
    canto = [(0, 0), (1, 0), (1, 1), (0, 1)]
    c = fundos(profundo(800.0, 2.0, 2.0))
    for nivel, iso in c.items():
        exato = bisseccao(lambda z: 4 * sb.influencia_poligono(
            canto, 0, 0, z)[0] - nivel)
        assert iso.fundo[1] == pytest.approx(exato, abs=0.04)
        assert iso.fundo[0] == pytest.approx(0.0, abs=0.02) and not iso.aberta
    assert c[0.1].fundo[1] / 2 == pytest.approx(2.0, abs=0.15)
    assert c[0.2].fundo[1] / 2 == pytest.approx(1.45, abs=0.1)


def test_bulbo_da_corrida():
    """Faixa, fórmula fechada (α + sen α)/π; 20 % em cerca de 3B, 10 % além de 4B."""
    c = fundos(profundo(100.0 * 200 * 2.0, 200.0, 2.0), eixo="x")
    for nivel in (0.8, 0.5, 0.2):
        alfa = bisseccao(lambda t: nivel - (t + math.sin(t)) / math.pi,
                         1e-6, math.pi)
        assert c[nivel].fundo[1] == pytest.approx(
            2.0 * 0.5 / math.tan(alfa / 2), abs=0.04)
    assert c[0.2].fundo[1] / 2 == pytest.approx(3.1, abs=0.1)
    # 10 %: o fundo exato é 12,7 m; a curva sai antes, pela LATERAL da malha, e
    # o `fundo` informado é o ponto do corte, não a profundidade do bulbo.
    assert c[0.1].aberta and abs(c[0.1].fundo[0]) == pytest.approx(4.0)
    assert c[0.1].fundo[1] == pytest.approx(5.44, abs=0.05)


@pytest.mark.parametrize("carga, eixo, esperado", [
    ((1500, 100, 300), "y", (1.085, 1.801, 3.431, 5.107)),
    ((1500, 100, 300), "x", (0.963, 1.751, 3.412, 5.095)),
    ((1000, 0, 750), "y", (1.521, 2.121, 3.630, 5.249)),
    ((1000, 0, 750), "x", (0.668, 1.645, 3.366, 5.065)),
])
def test_casos_de_aceite_do_bulbo(carga, eixo, esperado):
    """Fundo [m] de 80, 50, 20 e 10 %, 3 x 2, q_a = 25,5, profundidade 4B."""
    an = analise([carga], perfil=perfil_s())
    an = sb.AnaliseBlocos(
        SimpleNamespace(solo=Solo(sigma_adm=300, gamma_solo=17.0, hf=1.5),
                        combinacoes=[Combinacao("S", QP, Esforcos(*carga))]),
        SimpleNamespace(a=3.0, b=2.0, h=0.6, peso_proprio=0.0), profundidade=8.0)
    f, _ = liquido(*carga, 3.0, 2.0, 25.5)
    g = plano_de(f, eixo, 0.0)
    h = np.linspace(-4.5, 4.5, 901)
    q_m = carga[0] / 6 - 25.5
    obtido = fundos(an, eixo)
    for nivel, z in zip(sb.NIVEIS_ISOBARAS, esperado):
        exato = bisseccao(lambda zz: g(h, np.full_like(h, zz)).max()
                          - nivel * q_m, 0.05, 9.0)
        assert exato == pytest.approx(z, abs=0.003)
        assert obtido[nivel].fundo[1] == pytest.approx(exato, abs=0.04)


# --- ALTA: isóbaras, base descolada, simetria e escala ---------------------- #
@pytest.mark.parametrize("semente", range(16))
def test_isobaras_contra_boussinesq(semente):
    an, eixo, plano, f, fracao, B = sorteio_de_plano(random.Random(100 + semente))
    assert an.campo(0).pressao.fracao_comprimida == pytest.approx(fracao)
    _, _, falhas, _ = conferir_isobaras(an, 0, eixo, plano, f, fracao, B)
    assert not falhas


@pytest.mark.parametrize("carga", [(1000, 0, 750), (1000, 500, 750),
                                   (1000, 0, 1100)])
@pytest.mark.parametrize("eixo", ["x", "y"])
def test_base_descolada(carga, eixo):
    an = analise([carga], gamma=18.0)
    f, fracao = liquido(*carga, 3.0, 2.0, 27.0)
    assert fracao < 1
    _, _, falhas, curvas = conferir_isobaras(an, 0, eixo, 0.0, f, fracao, 2.0)
    assert curvas and not falhas


def pontos_das_curvas(an, eixo, plano, i=0):
    return {c.nivel: np.array(sorted((round(h, 9), round(z, 9))
                                     for l in c.curvas for h, z in l))
            for c in an.isobaras(i, eixo, plano)}


def iguais(um, dois, rel=1e-6):
    assert um.keys() == dois.keys()
    for n in um:
        assert um[n].shape == dois[n].shape
        assert np.allclose(um[n], dois[n], atol=rel, rtol=rel)


def test_simetria_do_espalhamento():
    base = analise([(1500, 100, 300)], 3.0, 2.0)
    troca = analise([(1500, 300, 100)], 2.0, 3.0)
    for eixo, outro in (("y", "x"), ("x", "y")):
        iguais(pontos_das_curvas(base, eixo, 0.4),
               pontos_das_curvas(troca, outro, 0.4))
    a1, a2 = base.espalhamento(0, 1.3), troca.espalhamento(0, 1.3)
    assert (a1.a_eq, a1.b_eq, a1.dsigma_area) == pytest.approx(
        (a2.b_eq, a2.a_eq, a2.dsigma_area))
    espelho = analise([(1500, 100, -300)], 3.0, 2.0)
    u = pontos_das_curvas(base, "y", 0.0)
    for n, v in pontos_das_curvas(espelho, "y", 0.0).items():
        assert np.allclose(sorted(-v[:, 0]), sorted(u[n][:, 0]), atol=1e-6)
    centrada = analise([(1500, 0, 0)], 3.0, 2.0)
    for v in pontos_das_curvas(centrada, "y", 0.0).values():
        assert np.allclose(sorted(-v[:, 0]), sorted(v[:, 0]), atol=1e-6)


@pytest.mark.parametrize("k", [0.5, 3.0])
def test_escala(k):
    """Comprimentos x k, N x k² e M x k³: mesmas tensões, curvas x k."""
    um = analise([(1000, 500, 750)], 3.0, 2.0, gamma=18.0)
    dois = analise([(1000 * k ** 2, 500 * k ** 3, 750 * k ** 3)], 3 * k, 2 * k,
                   gamma=18.0, hf=1.5)
    assert dois.q_liquida_media(0) == pytest.approx(um.q_liquida_media(0))
    iguais(pontos_das_curvas(dois, "y", 0.3 * k),
           {n: v * k for n, v in pontos_das_curvas(um, "y", 0.3).items()})
    # forças x k na mesma geometria, sem alívio: tensões x k, mesmas curvas
    um = analise([(900, 50, 80)], gamma=0.0)
    dois = analise([(900 * k, 50 * k, 80 * k)], gamma=0.0)
    iguais(pontos_das_curvas(dois, "x", 0.0), pontos_das_curvas(um, "x", 0.0))
    assert dois.espalhamento(0, 1.0).dsigma_area == pytest.approx(
        k * um.espalhamento(0, 1.0).dsigma_area)


# --- ALTA: trechos, descoladas, fronteira ----------------------------------- #
def test_trechos():
    an = analise([(1500, 0, 0)], perfil=perfil_s())     # base a 1,5; malha até 4 m
    assert [tuple(t) for t in an.trechos] == [
        ("Areia media", 0.0, pytest.approx(1.0), True),
        ("Argila", pytest.approx(1.0), pytest.approx(3.0), True),
        ("Compacta", pytest.approx(3.0), pytest.approx(4.0), False)]
    an = analise([(1500, 0, 0)], perfil=perfil_s(), hf=2.0)
    assert (an.trechos[0].z0, an.trechos[0].inteira) == (0.0, False)
    assert [tuple(t) for t in analise([(1500, 0, 0)]).trechos] == [
        ("Solo sem perfil", 0.0, pytest.approx(4.0), False)]


@pytest.mark.parametrize("semente", range(12))
def test_descoladas(semente):
    rng = random.Random(semente)
    cargas = [(rng.uniform(100, 2500), 0.0, 0.0) for _ in range(5)]
    cargas = [(N, rng.uniform(-.35, .35) * N * 2, rng.uniform(-.35, .35) * N * 3)
              for N, _, _ in cargas]
    an = analise(cargas, perfil=perfil_s())
    *_, env = an.envoltoria()
    donos = set()
    for k in range(len(env.maximos)):
        valores = [(an.campo(i).maximos[k].dsigma or -1, -i)
                   for i in range(len(cargas)) if an.campo(i).dsigma]
        maior, i = max(valores)
        if maior > 0:
            donos.add(-i)
    esperado = []
    for i in sorted(donos):
        _, fracao = liquido(*cargas[i], 3.0, 2.0, 25.5)
        if fracao < 1:
            esperado.append((an.cargas[i].nome, pytest.approx(fracao)))
    assert env.descoladas == esperado


def test_descoladas_do_aceite_e_nome_repetido():
    for nomes in (("C2", "C3"), ("S", "S")):
        combs = [Combinacao(n, QP, Esforcos(*c)) for n, c in
                 zip(nomes, ((1500, 100, 300), (1000, 0, 750)))]
        solo = Solo(sigma_adm=300, hf=1.5, perfil=perfil_s())
        res = SimpleNamespace(a=3.0, b=2.0, h=0.6, peso_proprio=0.0)
        an = sb.AnaliseBlocos(SimpleNamespace(solo=solo, combinacoes=combs), res)
        *_, env = an.envoltoria()
        assert env.maximos[0].dsigma == pytest.approx(418.944, abs=0.5)
        assert env.descoladas == [(nomes[1], pytest.approx(0.75))]
    *_, env = analise([(1500, 100, 300)], perfil=perfil_s()).envoltoria()
    assert env.descoladas == []


def test_nada_muda_e_sem_veredito():
    """Chamar o espalhamento não altera o campo; nenhum campo dá parecer."""
    an = analise([(1000, 0, 750)], perfil=perfil_s())
    campo = an.campo(0)
    antes = repr(campo)
    an.isobaras(0), an.espalhamento(0, 1.0), an.motivo_sem_espalhamento(0)
    assert repr(campo) == antes and an.campo(0) is campo
    proibidos = {"ok", "aprovado", "limite", "razao", "sigma_adm"}
    for tipo in (sb.Espalhamento, sb.Isobara, sb.Trecho):
        assert not proibidos & set(tipo._fields)
    assert "[rule:" not in open(sb.__file__, encoding="utf-8").read()


def test_elu_fora_e_avisos_separados():
    """REQ-BLOCOS-01/02: ELU não entra; Meyerhof e argila vão para `notas`."""
    casos = [CasoCarga("G", Esforcos(N=500, Mx=250, My=350))]
    s = Sapata(Pilar(0.4, 0.3), Solo(sigma_adm=300.0, hf=1.5, perfil=perfil_s()),
               Concreto(25.0), Aco(500.0), gerar_combinacoes(casos), 0.045,
               OpcoesProjeto(geometria_imposta=GeometriaImposta(3.0, 2.0, 0.6),
                             verificar_recalque=False))
    res = s.dimensionar()
    an = sb.AnaliseBlocos(s, res)
    assert [c.tipo for c in an.cargas] == [
        c.tipo for c in s.combinacoes if c.tipo is not TipoCombinacao.ELU]
    i = next(i for i, c in enumerate(an.cargas)
             if c.tipo is TipoCombinacao.ELS_RARA)
    campo = an.campo(i)
    assert any("encosta no solo" in t for t in campo.avisos)
    assert not any("Meyerhof" in t or "argila" in t for t in campo.avisos)
    assert [t.split()[0:3] for t in campo.notas] == [
        ["A", "verificação", "de"], ["Na", "argila,", "o"]]
