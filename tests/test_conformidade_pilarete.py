"""GATE 3 do pilarete (ruleset v27.4): validação por outro caminho.

As referências daqui não usam as fórmulas de `calc_core`: fibras com o plano de
deformações dos domínios (17.2.2) e expressões de 9.4, 9.5, 17.4, 17.5, 18.3 e
18.4 reescritas em kN e cm.

Exemplos de terceiros só há dois, de Bastos (kb/exemplos.yaml): cortante pelo
Modelo I de uma viga alavanca e ancoragem de um arranque. NÃO HÁ no acervo
exemplo resolvido de torção com cortante nem de fendilhamento, nem de pilarete.
"""
import itertools
import math
import random
from dataclasses import replace
from functools import lru_cache

import numpy as np
import pytest

from calc_core.estrutural.dominio import RecusaForaDeDominio
from calc_core.estrutural.pilarete import cortante as ct
from calc_core.estrutural.pilarete.elemento import DadosDoPilarete, verificar_pilarete
from calc_core.estrutural.pilarete.escolha import CriteriosDaBusca, escolher_armaduras
from calc_core.estrutural.pilarete.ligacao import (
    comprimento_de_traspasse,
    ell_b_basico,
    ell_b_nec_na_ancoragem,
)
from calc_core.estrutural.pilarete.secao import (
    BarraLongitudinal,
    SecaoRetangular,
    momento_resistente_normal,
)
from calc_core.sapata_isolada.materiais import Aco, Concreto


# =========================================================================== #
#  Referências
# =========================================================================== #
def area(phi):                       # cm²
    return math.pi * (phi / 10.0) ** 2 / 4.0


def fctm(fck):                       # MPa, até C50
    return 0.3 * fck ** (2.0 / 3.0)


def recuo(phi, phi_t):               # mm, dobra de 3·phi_t (até 10 mm)
    return max(0.0, (3.0 * phi_t - phi) / 2.0 * (1.0 - math.sqrt(0.5)))


def posicoes(h, b, c1, nh, nb):
    """Barras nas quatro faces; nh barras nas faces paralelas a h."""
    xs, ys = np.linspace(c1, h - c1, nh), np.linspace(c1, b - c1, nb)
    return [(x, y) for i, x in enumerate(xs) for j, y in enumerate(ys)
            if i in (0, nh - 1) or j in (0, nb - 1)]


class Fibras:
    """Seção em fibras, C até 50 e aço com patamar; kN, m. x ao longo de h."""

    def __init__(self, h, b, barras, areas_m2, fck=25.0, fyk=500.0, n=140):
        x = (np.arange(n) + 0.5) / n * h - h / 2
        y = (np.arange(n) + 0.5) / n * b - b / 2
        self.X, self.Y = (v.ravel() for v in np.meshgrid(x, y))
        self.dA = h * b / n ** 2
        self.h, self.b = h, b
        self.bx = np.array([p[0] - h / 2 for p in barras])
        self.by = np.array([p[1] - b / 2 for p in barras])
        self.As = np.array(areas_m2)
        eta = 1.0 if fck <= 40 else (40.0 / fck) ** (1 / 3)     # 8.2.10.1
        self.fc = 0.85 * eta * fck / 1.4 * 1000.0
        self.fyd = fyk / 1.15 * 1000.0

    def esforcos(self, ang, t):
        """(N, Mx, My) com a linha neutra a xi = H·t/(1−t) da fibra extrema."""
        c, s = math.cos(ang), math.sin(ang)
        topo = self.h / 2 * abs(c) + self.b / 2 * abs(s)
        H = 2 * topo
        uc = topo - (self.X * c + self.Y * s)          # profundidade
        ub = topo - (self.bx * c + self.by * s)
        d = ub.max()
        xi = H * t / (1 - t)
        if xi <= d * 3.5 / 13.5:                       # pivô A, aço a 10 ‰
            e0 = 0.010 * xi / (d - xi)
        elif xi <= H:                                  # pivô B, 3,5 ‰
            e0 = 0.0035
        else:                                          # pivô C, 2 ‰ a 3H/7
            e0 = 0.002 * xi / (xi - 3 * H / 7)
        ec = e0 * (xi - uc) / xi
        es = e0 * (xi - ub) / xi
        r = np.clip(ec / 0.002, 0.0, 1.0)
        sc = self.fc * (1 - (1 - r) ** 2) * self.dA
        ss = np.clip(es * 210e6, -self.fyd, self.fyd) * self.As
        return (sc.sum() + ss.sum(), (sc * self.X).sum() + (ss * self.bx).sum(),
                (sc * self.Y).sum() + (ss * self.by).sum())

    def resistente(self, N, ang):
        lo, hi = 1e-7, 1 - 1e-9
        assert self.esforcos(ang, lo)[0] <= N <= self.esforcos(ang, hi)[0]
        for _ in range(45):
            meio = (lo + hi) / 2
            if self.esforcos(ang, meio)[0] < N:
                lo = meio
            else:
                hi = meio
        return self.esforcos(ang, (lo + hi) / 2)[1:]

    def contorno(self, N, passos=61):
        """Polígono (|Mx|, |My|) do 1º quadrante, com a origem."""
        pts = [self.resistente(N, a) for a in np.linspace(0, math.pi / 2, passos)]
        return np.array(pts)

    @staticmethod
    def dentro(contorno, mx, my, folga=1.0):
        """Fator radial demanda/capacidade; <= folga é dentro."""
        mx, my = abs(mx), abs(my)
        if mx == 0 and my == 0:
            return True
        ang = math.atan2(my, mx)
        angs = np.arctan2(np.clip(contorno[:, 1], 0, None),
                          np.clip(contorno[:, 0], 0, None))
        raios = np.hypot(contorno[:, 0], contorno[:, 1])
        ordem = np.argsort(angs)
        return math.hypot(mx, my) / np.interp(ang, angs[ordem], raios[ordem]) <= folga


BASE = dict(
    vinculacao="ENGASTADO_BASE_LIVRE_TOPO", secao_constante=True,
    armadura_constante=True, f_ck_MPa=25.0, gamma_c_base=1.4,
    condicoes_desfavoraveis_de_execucao=False, f_yk_longitudinal_MPa=500.0,
    f_yk_estribo_MPa=500.0, gamma_s=1.15, idade_maior_ou_igual_28_dias=True,
    classe_de_agressividade="II", d_agregado_mm=19.0,
    cobrimento_declarado_mm=45.0, M_Sd_y=0.0, H_y=0.0,
    tipo_de_junta="MONOLITICO", boa_aderencia=True,
    armadura_tracionada_em_alguma_combinacao=False,
    modelo_de_calculo="MODELO_I", alpha_estribo_graus=90.0)


def dados(h=0.4, b=0.4, ell=1.3, nh=2, nb=4, phi=12.5, phi_t=6.3, s=125.0,
          com_recuo=True, **extra):
    d = {**BASE, "N_d": 500.0, "M_Sd_x": 60.0, "H_x": 40.0, **extra}
    c1 = (d["cobrimento_declarado_mm"] + phi_t + phi / 2
          + (recuo(phi, phi_t) if com_recuo else 0.0)) / 1000.0
    pos = posicoes(h, b, c1, nh, nb)
    barras = tuple(BarraLongitudinal(float(x), float(y), area(phi) * 1e-4)
                   for x, y in pos)
    passo = min((h - 2 * c1) / (nh - 1), (b - 2 * c1) / (nb - 1)) * 1000
    return DadosDoPilarete(
        h_secao=h, b_secao=b, ell=ell, phi_longitudinal_mm=phi, phi_t_mm=phi_t,
        s_estribo_mm=s, barras=barras, numero_de_barras=len(barras),
        espacamento_entre_eixos_mm=passo, **d)


def fibras_de(d, barras=None):
    barras = d.barras if barras is None else barras
    return Fibras(d.h_secao, d.b_secao, [(q.pos_h, q.pos_b) for q in barras],
                  [q.area for q in barras], d.f_ck_MPa)


# =========================================================================== #
#  1. Exemplos de terceiros (Bastos)
# =========================================================================== #
def test_bastos_1_13_cortante_modelo_I():
    """Viga alavanca, C20, bw 35, d 70, V_Sd 574,4. Fonte com 0,35 e 2,55
    arredondados: V_Rd2 857,5; A_sw 14,97 cm²/m; mínima 3,09."""
    c = Concreto(fck=20.0, gamma_c=1.4)
    V_Rd2 = ct.V_Rd2(modelo_de_calculo="MODELO_I", f_ck_MPa=20.0,
                     f_cd_MPa=c.fcd, b_w_no_plano_do_cortante=0.35,
                     d_util_no_plano_do_cortante=0.70, alpha_estribo_graus=90.0,
                     theta_biela_graus=None)
    assert V_Rd2 == pytest.approx(857.5, rel=0.02)
    V_c = ct.V_c0(concreto=c, b_w_no_plano_do_cortante=0.35,
                  d_util_no_plano_do_cortante=0.70)
    V_1 = ct.V_sw(modelo_de_calculo="MODELO_I", A_sw_por_s=1e-4,
                  d_util_no_plano_do_cortante=0.70, f_ywd_MPa=500 / 1.15,
                  alpha_estribo_graus=90.0, theta_biela_graus=None)
    assert (574.4 - V_c) / V_1 == pytest.approx(14.97, rel=0.02)
    assert ct.rho_sw_min(concreto=c, f_ywk_MPa=500.0) * 35 * 100 == pytest.approx(
        3.09, rel=0.005)


def test_bastos_ex1_ancoragem():
    """phi 16, C25, CA-50, boa aderência, com gancho: 42 cm (tabela A-7)."""
    lb = ell_b_basico(concreto=Concreto(25.0), aco=Aco(500.0), phi_mm=16.0,
                      boa_aderencia=True)
    assert 0.7 * lb == pytest.approx(0.42, rel=0.01)
    assert lb / 0.016 == pytest.approx(37.7, abs=0.1)


# =========================================================================== #
#  2. Flexocompressão contra fibras
# =========================================================================== #
def test_req_13_momentos_resistentes():
    def secao(h, b):
        d1 = 0.058
        return SecaoRetangular(h_secao=h, b_secao=b, concreto=Concreto(25.0),
                               aco=Aco(500.0), barras=tuple(
                                   BarraLongitudinal(x, y, area(16) * 1e-4)
                                   for x in (d1, h - d1) for y in (d1, b - d1)))

    s30 = secao(0.3, 0.3)
    f30 = Fibras(0.3, 0.3, [(q.pos_h, q.pos_b) for q in s30.barras],
                 [q.area for q in s30.barras], n=300)
    for N, ref in zip((0, 500, 1000, 1400), (39.05, 78.70, 63.95, 32.21)):
        m = momento_resistente_normal(s30, N, plano="xx").M_Rd_normal
        assert m == pytest.approx(ref, rel=1e-3)
        assert f30.resistente(N, 0.0)[0] == pytest.approx(m, rel=1e-3)
    s24 = secao(0.4, 0.2)
    xx = momento_resistente_normal(s24, 800, plano="xx").M_Rd_normal
    yy = momento_resistente_normal(s24, 800, plano="yy").M_Rd_normal
    assert (xx, yy) == pytest.approx((91.41, 37.05), rel=2e-3)
    assert math.hypot(21.6 / xx, 16.8 / yy) == pytest.approx(0.5114, rel=2e-3)


def test_momento_uniaxial_sorteado_contra_fibras():
    rng = random.Random(1)
    for _ in range(60):
        h, b = rng.uniform(0.2, 0.8), rng.uniform(0.2, 0.8)
        phi = rng.choice([10, 12.5, 16, 20, 25])
        fck = rng.choice([20, 25, 30, 40, 50])
        pos = posicoes(h, b, rng.uniform(0.04, 0.07), rng.randint(2, 4), rng.randint(2, 4))
        s = SecaoRetangular(h_secao=h, b_secao=b, concreto=Concreto(fck), aco=Aco(500.0),
                            barras=tuple(BarraLongitudinal(float(x), float(y),
                                                           area(phi) * 1e-4) for x, y in pos))
        f = Fibras(h, b, pos, [area(phi) * 1e-4] * len(pos), fck, n=260)
        Nmax = 0.85 * fck / 1.4 * 1000 * h * b + len(pos) * area(phi) * 0.042e4 * 1e-4 * 1000
        N = rng.uniform(0.0, 0.93) * Nmax
        assert momento_resistente_normal(s, N, plano="xx").M_Rd_normal == pytest.approx(
            f.resistente(N, 0.0)[0], rel=2e-3, abs=0.05)
        assert momento_resistente_normal(s, N, plano="yy").M_Rd_normal == pytest.approx(
            f.resistente(N, math.pi / 2)[1], rel=2e-3, abs=0.05)


def test_quem_atende_esta_dentro_da_superficie_obliqua():
    """Sem torção e com torção: nenhum veredito ATENDIDO fora da superfície
    biaxial, nem a elipse mínima fora dela."""
    rng = random.Random(2)
    atendidos = reprovados = com_T = 0
    while atendidos < 60 or com_T < 20:
        h, b = rng.choice([0.2, 0.3, 0.4, 0.5, 0.6]), rng.choice([0.2, 0.3, 0.4, 0.5, 0.6])
        T = rng.choice([None, None, rng.uniform(2, 15)])
        d = dados(h=h, b=b, ell=3.0 * max(h, b), nh=rng.randint(2, 4), nb=rng.randint(2, 4),
                  phi=rng.choice([12.5, 16.0, 20.0]), s=75.0,
                  N_d=rng.uniform(100, 2500), M_Sd_x=rng.uniform(-150, 150),
                  M_Sd_y=rng.uniform(-150, 150), H_x=rng.uniform(0, 30), T_d=T)
        try:
            r = verificar_pilarete(d)
        except RecusaForaDeDominio:
            continue
        if not r.elu_normal.atendido:
            reprovados += 1
            continue
        atendidos += 1
        barras = d.barras
        if r.torcao is not None:
            com_T += 1
            barras = r.torcao.barras_que_sobram
        C = fibras_de(d, barras).contorno(r.N_d_majorado, 31)
        assert Fibras.dentro(C, r.M_Sd_x_majorado, r.M_Sd_y_majorado, 1.002)
        for a in np.linspace(0, math.pi / 2, 25):
            assert Fibras.dentro(C, r.M_1d_min_xx * math.cos(a),
                                 r.M_1d_min_yy * math.sin(a), 1.002)
    assert reprovados > 10


def test_momento_minimo_gama_n_e_esbeltez():
    r = verificar_pilarete(dados(h=0.4, b=0.16, ell=0.75, nb=2, H_x=0.0, N_d=200.0,
                                 M_Sd_x=10.0))
    gn = 1.95 - 0.05 * 16
    assert r.gamma_n == pytest.approx(gn)
    assert r.N_d_majorado == pytest.approx(200 * gn)
    assert r.M_1d_min_xx == pytest.approx(200 * gn * (0.015 + 0.03 * 0.4))
    assert r.M_1d_min_yy == pytest.approx(200 * gn * (0.015 + 0.03 * 0.16))


# =========================================================================== #
#  3. Cortante, torção, interação, ancoragem, emenda, fendilhamento
# =========================================================================== #
def cortante_ref(d, r, A_sw_s_cm2_m, d_util_cm, bw_cm, V):
    """(V_Rd2, V_c, V_sw) em kN, unidades cm."""
    fck = d.f_ck_MPa
    fcd, fctd = fck / 1.4 / 10, 0.7 * fctm(fck) / 1.4 / 10      # kN/cm²
    av = 1 - fck / 250
    fywd = min(d.f_yk_estribo_MPa / 1.15, 435) / 10
    th = math.radians(45 if d.modelo_de_calculo == "MODELO_I" else d.theta_biela_graus)
    V_Rd2 = 0.54 * av * fcd * bw_cm * d_util_cm * math.sin(th) ** 2 / math.tan(th)
    V_c0 = 0.6 * fctd * bw_cm * d_util_cm
    V_sw = A_sw_s_cm2_m / 100 * 0.9 * d_util_cm * fywd / math.tan(th)
    V_c = V_c0
    if d.modelo_de_calculo == "MODELO_II" and V > V_c0:
        V_c = max(0.0, V_c0 * (V_Rd2 - V) / (V_Rd2 - V_c0))
    N1 = d.N_gamma_f_1
    if N1 is not None and N1 <= d.N_d + 1e-6:
        h, b = d.h_secao, d.b_secao
        razoes = [N1 * dim / 6 / M for dim, M in
                  ((h, r.M_Sd_max_x), (b, r.M_Sd_max_y))]
        V_c = min(V_c * (1 + min(razoes)), 2 * V_c)
    return V_Rd2, V_c, V_sw


@pytest.mark.parametrize("modelo, theta", [("MODELO_I", None), ("MODELO_II", 30.0),
                                           ("MODELO_II", 38.0), ("MODELO_II", 45.0)])
def test_cortante(modelo, theta):
    rng = random.Random(3)
    n = 0
    for _ in range(120):
        h, b = rng.choice([0.25, 0.4, 0.6]), rng.choice([0.25, 0.4, 0.6])
        eixo = rng.choice("xy")
        H = rng.uniform(5, 400)
        phi, phi_t, s = rng.choice([12.5, 16.0]), rng.choice([5.0, 6.3, 8.0]), rng.choice([75.0, 150.0])
        N_d = rng.uniform(100, 1500)
        d = dados(h=h, b=b, ell=3.2 * max(h, b), nh=3, nb=3, phi=phi, phi_t=phi_t, s=s,
                  N_d=N_d, M_Sd_x=rng.uniform(0, 120), M_Sd_y=rng.uniform(0, 80),
                  H_x=H if eixo == "x" else 0.0, H_y=H if eixo == "y" else 0.0,
                  modelo_de_calculo=modelo, theta_biela_graus=theta,
                  N_gamma_f_1=rng.choice([None, N_d / 1.4]), f_ck_MPa=rng.choice([20.0, 30.0, 45.0]))
        try:
            r = verificar_pilarete(d)
        except RecusaForaDeDominio:
            continue
        c = r.elu_cortante
        c1 = (45 + phi_t + phi / 2 + recuo(phi, phi_t)) / 10
        dim, larg = (h, b) if eixo == "x" else (b, h)
        du, bw, V = dim * 100 - c1, larg * 100, H * r.gamma_n
        asw = 2 * area(phi_t) * 1000 / s
        if V > c.V_Rd2_valor:
            assert not c.atendido
            continue
        VRd2, Vc, Vsw = cortante_ref(d, r, asw, du, bw, V)
        assert (c.V_Rd2_valor, c.V_c_valor, c.V_sw_valor) == pytest.approx(
            (VRd2, Vc, Vsw), rel=1e-6)
        assert c.V_Rd3_valor == pytest.approx(Vc + Vsw, rel=1e-6)
        assert c.atendido == (V <= VRd2 and V <= Vc + Vsw)
        e = r.estribos
        assert e.teto_s.valor_adotado == pytest.approx(min(
            200, min(h, b) * 1000, 12 * phi,
            min(0.6 * du * 10, 300) if V <= 0.67 * VRd2 else min(0.3 * du * 10, 200)))
        assert e.teto_s_transversal.valor_adotado == pytest.approx(
            min(du * 10, 800) if V <= 0.2 * VRd2 else min(0.6 * du * 10, 350))
        n += 1
    assert n > 40


def torcao_ref(d, T, c1_cm, theta):
    h, b = d.h_secao * 100, d.b_secao * 100
    fck = d.f_ck_MPa
    fcd, av = fck / 1.4 / 10, 1 - fck / 250
    fywd = min(d.f_yk_estribo_MPa / 1.15, 435) / 10
    th = math.radians(theta)
    A_u = h * b / (2 * (h + b))
    he = min(2 * c1_cm, A_u)
    Ae, ue = (b - 2 * c1_cm) * (h - 2 * c1_cm), 2 * (b + h - 4 * c1_cm)

    def trd2(he, Ae):
        return 0.5 * av * fcd * Ae * he * math.sin(2 * th) / 100          # kN·m

    return he, Ae, ue, trd2, fywd, th, A_u


@pytest.mark.parametrize("modelo, theta", [("MODELO_I", None), ("MODELO_II", 30.0),
                                           ("MODELO_II", 40.0)])
def test_torcao_interacao_e_ramos(modelo, theta):
    rng = random.Random(4)
    n = segunda = quatro = 0
    for _ in range(500):
        h, b = rng.choice([0.3, 0.4, 0.5, 0.7]), rng.choice([0.3, 0.4, 0.5, 0.7])
        T = rng.uniform(1, rng.choice([60, 500])) * rng.choice([-1, 1])
        H = rng.choice([0.0, rng.uniform(5, 200)])
        ramos = rng.choice([2, 4])
        phi, phi_t, s = 16.0, rng.choice([6.3, 8.0, 10.0]), rng.choice([75.0, 100.0, 150.0])
        d = dados(h=h, b=b, ell=3.0 * max(h, b), nh=4, nb=4, phi=phi, phi_t=phi_t, s=s,
                  N_d=rng.uniform(100, 1500), H_x=H, T_d=T, numero_de_ramos=ramos,
                  modelo_de_calculo=modelo, theta_biela_graus=theta)
        try:
            r = verificar_pilarete(d)
        except RecusaForaDeDominio:
            continue
        t, c = r.torcao, r.elu_cortante
        c1 = (45 + phi_t + phi / 2 + recuo(phi, phi_t)) / 10
        Tm = abs(T) * r.gamma_n
        he, Ae, ue, trd2, fywd, th, A_u = torcao_ref(d, Tm, c1, theta or 45.0)
        soma = c.plano.V_Sd / c.V_Rd2_valor
        if soma + Tm / trd2(he, Ae) > 1 and A_u > 2 * c1:
            he = A_u
            Ae, ue = (b * 100 - he) * (h * 100 - he), 2 * (b * 100 + h * 100 - 2 * he)
            segunda += 1
        T_Rd2 = trd2(he, Ae)
        A90 = Tm * 100 / (2 * Ae * fywd / math.tan(th)) * 100          # cm²/m
        Asl = Tm * 100 * ue / (2 * Ae * fywd * math.tan(th))           # cm²
        Asl_min = 0.2 * fctm(d.f_ck_MPa) / 500 * he * ue
        assert t.T_Rd2_valor == pytest.approx(T_Rd2, rel=1e-6)
        assert t.A90_por_s * 1e4 == pytest.approx(A90, rel=1e-6)
        assert t.A_sl * 1e4 == pytest.approx(max(Asl, Asl_min), rel=1e-6)
        assert t.soma == pytest.approx(soma + Tm / T_Rd2, rel=1e-6)
        if soma + Tm / T_Rd2 > 1:
            assert not r.atendido
        # A_sl sai das barras na proporção do contorno e a soma fecha
        # na 2ª tentativa de he, u_e encolhe e as barras perdem um pouco mais
        # que A_sl (a favor da segurança)
        if he <= 2 * c1:
            assert sum(t.delta_A_sl) == pytest.approx(t.A_sl, rel=1e-9)
        else:
            assert t.A_sl * (1 - 1e-9) <= sum(t.delta_A_sl) <= 1.2 * t.A_sl
        # ramo externo: A90 inteiro em cada um, mais a parte do cortante
        du = d.h_secao * 100 - c1 if H else None
        if du and c.plano.V_Sd <= c.V_Rd2_valor:
            V = c.plano.V_Sd
            asw_v = max(V - c.V_c_valor, 0) / (0.9 * du * fywd / math.tan(th)) * 100
            n_r = r.numero_de_ramos
            quatro += n_r == 4
            pedido = asw_v / n_r + A90
            linha = [e for e in r.trecho("CORRENTE").exigencias
                     if e.nome.startswith("Ramo do estribo")]
            linha = linha or [e for tr in r.trechos for e in tr.exigencias
                              if e.nome.startswith("Ramo do estribo")]
            assert linha[0].exigido == pytest.approx(pedido, rel=1e-6)
            assert linha[0].adotado == pytest.approx(area(phi_t) * 1000 / s, rel=1e-6)
        n += 1
    assert n > 80 and segunda > 3 and quatro > 10


@pytest.mark.parametrize("fck, phi, boa", list(itertools.product(
    (20, 25, 30, 50), (10, 12.5, 16, 20, 25), (True, False))))
def test_ancoragem_e_emenda(fck, phi, boa):
    fbd = 2.25 * (1.0 if boa else 0.7) * 0.7 * fctm(fck) / 1.4
    lb = max(phi / 4 * (500 / 1.15) / fbd, 25 * phi)          # mm
    c, a = Concreto(fck), Aco(500.0)
    assert ell_b_basico(concreto=c, aco=a, phi_mm=phi, boa_aderencia=boa) * 1000 == pytest.approx(lb)
    for razao in (0.05, 0.5, 1.0):
        nec = ell_b_nec_na_ancoragem(concreto=c, aco=a, phi_mm=phi, boa_aderencia=boa,
                                     A_s_calculada=razao, A_s_efetiva=1.0) * 1000
        assert nec == pytest.approx(max(lb * razao, 0.3 * lb, 10 * phi, 100))
        comp = comprimento_de_traspasse(
            concreto=c, aco=a, phi_mm=phi, boa_aderencia=boa, A_s_calculada=razao,
            A_s_efetiva=1.0, armadura_tracionada_em_alguma_combinacao=False)
        assert comp.ell_0 * 1000 == pytest.approx(max(lb * razao, 0.6 * lb, 15 * phi, 200))
        trac = comprimento_de_traspasse(
            concreto=c, aco=a, phi_mm=phi, boa_aderencia=boa, A_s_calculada=razao,
            A_s_efetiva=1.0, armadura_tracionada_em_alguma_combinacao=True)
        assert trac.ell_0 * 1000 == pytest.approx(
            max(2.0 * lb * razao, 0.6 * lb, 15 * phi, 200))


@pytest.mark.parametrize("F, hf, s", [(100, 0.40, 100), (100, 0.40, 75), (300, 0.3, 75),
                                      (20, 0.6, 200)])
def test_fendilhamento(F, hf, s):
    r = verificar_pilarete(dados(phi_t=8.0, s=s, T_d=15.0, tipo_de_topo="PLACA_METALICA",
                                 F_fend_x_d=F, F_fend_y_d=F / 2, h_fend=hf,
                                 fonte_fend="teste"))
    ex = r.exigencias_dos_estribos
    for conta, forca, e in zip(r.fendilhamento.direcoes, (F, F / 2),
                               (ex.por_ramo, ex.A90_por_s)):
        ref = forca / (500 / 1.15 / 10) + 2 * e * 1e4 * hf          # cm²
        assert conta.area_exigida * 1e4 == pytest.approx(ref, rel=1e-6)
        n = math.floor(conta.area_existente * 1e4 / (2 * area(8)) + 1e-6)
        assert conta.area_existente * 1e4 == pytest.approx(n * 2 * area(8))
        assert n <= hf * 1000 / s + 1
        assert conta.atende == (conta.area_existente >= conta.area_exigida - 1e-12)


def test_casos_de_REQ_PILARETE_29():
    """Números do ruleset, refeitos pelas referências daqui."""
    casos = [(60, 40, 15, 2, 4, 12.5, 125, 0.4852, 65.224, 0.2973, 2.1252, 2.4219),
             (120, 120, 20, 2, 3, 16.0, 75, 0.9130, 63.632, 0.5172, 2.9046, 3.2694)]
    for M, H, T, nh, nb, phi, s, ind, trd2_r, soma, a90, asl in casos:
        d = dados(nh=nh, nb=nb, phi=phi, s=s, com_recuo=False, M_Sd_x=M, H_x=H, T_d=T,
                  emenda_na_base="SEM_EMENDA" if phi == 16.0 else "COM_EMENDA")
        r = verificar_pilarete(d)
        t = r.torcao
        assert (t.T_Rd2_valor, t.soma) == pytest.approx((trd2_r, soma), rel=5e-3)
        assert (t.A90_por_s * 1e4, t.A_sl * 1e4) == pytest.approx((a90, asl), rel=5e-3)
        indice = max(r.elu_normal.indice_A_par_solicitante,
                     r.elu_normal.indice_B_envoltoria_minima)
        assert r.elu_normal.indice_A_par_solicitante == pytest.approx(ind, rel=5e-3), indice
        C = fibras_de(d, t.barras_que_sobram).contorno(500.0, 3)
        assert M / C[0, 0] == pytest.approx(ind, rel=5e-3)


@pytest.mark.parametrize("N1, Vc, aviso", [
    (None, 55.86, ""), (357, 72.48, ""), (400, 74.49, "passa de"),
    (500, 79.14, "passa de"), (501, 55.86, "maior que"), (5000, 55.86, "maior que"),
])
def test_req_18_normal_com_gama_f_1(N1, Vc, aviso):
    """30x30, N_d 500, M_x 60, M_y 10, H_x 110; dados do teste do memorial."""
    from tests import test_pilarete_elemento_memorial as m
    d = m.dados()
    d = replace(d, N_d=500.0, M_Sd_x=60.0, M_Sd_y=10.0, H_x=110.0, N_gamma_f_1=N1)
    r = verificar_pilarete(d)
    c = r.elu_cortante
    assert (c.V_c_valor, c.V_sw_valor) == pytest.approx((Vc, 29.75), rel=5e-3)
    assert aviso in r.normal_com_gama_f_1.aviso
    if N1 and N1 <= 500:
        M0 = N1 * 0.30 / 6
        assert c.V_c_valor == pytest.approx(55.86 * min(1 + M0 / 60, 2), rel=5e-3)


# =========================================================================== #
#  4. Física: giro de 90 graus, espelho, monotonia
# =========================================================================== #
def resumo(r):
    t, c = r.torcao, r.elu_cortante
    v = [r.elu_normal.indice_B_envoltoria_minima, r.elu_normal.indice_A_par_solicitante,
         r.A_sw_por_s]
    if c:
        v += [c.V_Rd2_valor, c.V_c_valor, c.V_sw_valor]
    if t:
        v += [t.soma, t.A90_por_s, t.A_sl, t.sigma_1_MPa or 0.0]
    for trecho in r.trechos:
        v += [e.razao for e in trecho.exigencias if math.isfinite(e.razao)]
    return v


def sorteio(rng):
    h, b = rng.choice([0.25, 0.3, 0.4, 0.6]), rng.choice([0.25, 0.3, 0.4, 0.6])
    return dict(h=h, b=b, ell=3.1 * max(h, b), nh=rng.randint(2, 3), nb=rng.randint(2, 3),
                phi=rng.choice([12.5, 16.0]), s=rng.choice([75.0, 150.0]),
                N_d=rng.uniform(100, 1200), M_Sd_x=rng.uniform(-80, 80),
                M_Sd_y=rng.uniform(-80, 80), H_x=rng.uniform(-80, 80), H_y=0.0,
                T_d=rng.choice([None, rng.uniform(-10, 10)]))


def test_giro_e_espelho():
    rng = random.Random(5)
    n = 0
    for _ in range(150):
        k = sorteio(rng)
        try:
            r = verificar_pilarete(dados(**k))
        except RecusaForaDeDominio:
            continue
        g = {**k, "h": k["b"], "b": k["h"], "nh": k["nb"], "nb": k["nh"],
             "M_Sd_x": k["M_Sd_y"], "M_Sd_y": k["M_Sd_x"], "H_x": k["H_y"], "H_y": k["H_x"]}
        assert resumo(verificar_pilarete(dados(**g))) == pytest.approx(resumo(r), rel=1e-5)
        for sinais in itertools.product((1, -1), repeat=4):
            e = {**k, "M_Sd_x": sinais[0] * k["M_Sd_x"], "M_Sd_y": sinais[1] * k["M_Sd_y"],
                 "H_x": sinais[2] * k["H_x"],
                 "T_d": None if k["T_d"] is None else sinais[3] * k["T_d"]}
            assert resumo(verificar_pilarete(dados(**e))) == pytest.approx(resumo(r), rel=1e-6)
        n += 1
    assert n > 60


@pytest.mark.parametrize("campo", ["M_Sd_x", "M_Sd_y", "H_x", "T_d"])
def test_monotonia_na_carga(campo):
    anterior = None
    atendeu = True
    for v in np.linspace(1, 220, 45):
        try:
            r = verificar_pilarete(dados(nh=3, nb=3, phi=16.0, s=75.0,
                                         **{"T_d": 5.0, campo: float(v)}))
        except RecusaForaDeDominio:
            break
        assert atendeu or not r.atendido
        atendeu = r.atendido
        atual = [r.elu_normal.indice_A_par_solicitante, r.torcao.soma, r.torcao.A_sl,
                 r.torcao.A90_por_s, r.exigencias_dos_estribos.por_ramo]
        if anterior:
            assert all(a >= p - 1e-9 for a, p in zip(atual, anterior))
        anterior = atual
    assert anterior


def test_monotonia_na_secao_e_no_aco():
    base = dict(nh=3, nb=3, ell=1.6, M_Sd_x=60.0, H_x=60.0, T_d=8.0, s=100.0, N_d=600.0)

    def r(**k):
        return verificar_pilarete(dados(**{**base, "phi": 16.0, **k}))

    for chave, valores in (("phi", (12.5, 16.0, 20.0, 25.0)),
                           ("h", (0.35, 0.4, 0.5)), ("b", (0.35, 0.4, 0.5))):
        saidas = [r(**{chave: v}) for v in valores]
        indices = [s.elu_normal.indice_A_par_solicitante for s in saidas]
        assert indices == sorted(indices, reverse=True), (chave, indices)
        if chave != "phi":
            assert [s.torcao.soma for s in saidas] == sorted(
                (s.torcao.soma for s in saidas), reverse=True)
    areas = [r(s=v).A_sw_por_s for v in (200.0, 150.0, 100.0, 75.0)]
    assert areas == sorted(areas)
    assert r(s=200.0).A_sw_por_s == pytest.approx(2 * area(6.3) / 20 / 100)   # m²/m


def test_unidades_da_ligacao_e_da_area():
    r = verificar_pilarete(dados(T_d=None))
    assert sum(q.area for q in dados().barras) * 1e4 == pytest.approx(8 * area(12.5))
    assert r.traspasse.ell_0 == pytest.approx(
        max(0.6, 1.0) * 37.7 * 0.0125, rel=1e-2)          # m
    assert r.armadura_longitudinal.A_s_minima_valor * 1e4 == pytest.approx(
        max(0.15 * 500 / (50 / 1.15), 0.004 * 1600))      # cm²


# =========================================================================== #
#  5. Escolha automática
# =========================================================================== #
def entrada(**k):
    d = {**BASE, **k}
    return d


ESCOLHAS = {
    "caso1": entrada(h_secao=0.4, b_secao=0.4, ell=1.3, N_d=500.0, M_Sd_x=60.0, H_x=40.0, T_d=15.0),
    "caso2A": entrada(h_secao=0.4, b_secao=0.4, ell=1.3, N_d=500.0, M_Sd_x=120.0, H_x=115.0,
                      T_d=20.0, emenda_na_base="SEM_EMENDA"),
    "caso3": entrada(h_secao=0.3, b_secao=0.3, ell=0.95, N_d=400.0, M_Sd_x=20.0, H_x=20.0,
                     T_d=5.0, emenda_na_base="SEM_EMENDA"),
    "obliquo": entrada(h_secao=0.3, b_secao=0.5, ell=1.5, N_d=900.0, M_Sd_x=50.0, H_x=0.0,
                       H_y=50.0) | {"M_Sd_y": 70.0},
    "leve": entrada(h_secao=0.25, b_secao=0.25, ell=0.9, N_d=150.0, M_Sd_x=8.0, H_x=0.0),
    "pesado": entrada(h_secao=0.5, b_secao=0.5, ell=1.6, N_d=2500.0, M_Sd_x=250.0, H_x=60.0),
}


@lru_cache(maxsize=None)
def escolha(nome):
    return escolher_armaduras(ESCOLHAS[nome])


@pytest.mark.parametrize("nome", ESCOLHAS)
def test_opcoes_atendem_do_zero_e_cabem(nome):
    opcoes = escolha(nome).opcoes
    assert opcoes
    areas = [o.A_s for o in opcoes]
    assert areas == sorted(areas)
    e = ESCOLHAS[nome]
    emenda = e.get("emenda_na_base", "COM_EMENDA") == "COM_EMENDA"
    for o in opcoes:
        d = o.dados
        r = verificar_pilarete(replace(d))
        assert r.atendido and not r.exigencias_nao_atendidas
        phi, phi_t = d.phi_longitudinal_mm, d.phi_t_mm
        c = d.cobrimento_declarado_mm
        for q in d.barras:
            for pos, lado in ((q.pos_h, d.h_secao), (q.pos_b, d.b_secao)):
                folga = min(pos, lado - pos) * 1000 - phi / 2 - phi_t
                assert folga >= c + recuo(phi, phi_t) - 1e-6
        livre = max(20.0, phi, 1.2 * 19.0)
        for p, q in itertools.combinations(d.barras, 2):
            dist = math.hypot(p.pos_h - q.pos_h, p.pos_b - q.pos_b) * 1000
            assert dist - phi * (2 if emenda else 1) >= livre - 1e-6
        # flexocompressão por fibras, com o aço que sobra da torção
        barras = d.barras if r.torcao is None else r.torcao.barras_que_sobram
        C = fibras_de(d, barras).contorno(r.N_d_majorado, 31)
        assert Fibras.dentro(C, r.M_Sd_x_majorado, r.M_Sd_y_majorado, 1.002)
        As = sum(q.area for q in d.barras) * 1e4
        Ac = d.h_secao * d.b_secao * 1e4
        assert max(0.15 * r.N_d_majorado / (50 / 1.15), 0.004 * Ac) <= As <= (
            0.04 if emenda else 0.08) * Ac
        assert d.s_estribo_mm <= min(200, 12 * phi, min(d.h_secao, d.b_secao) * 1000)
        assert max(5, phi / 4) <= phi_t <= phi


@pytest.mark.parametrize("nome", list(ESCOLHAS))
def test_a_primeira_e_a_de_menor_area(nome):
    """Varredura própria de tudo que tem MENOS aço que a primeira opção."""
    e = ESCOLHAS[nome]
    primeira = escolha(nome).opcoes[0]
    crit = CriteriosDaBusca()
    tentadas = 0
    for phi in crit.bitolas_das_barras_mm:
        for nh, nb in itertools.product(range(2, 9), repeat=2):
            n = 2 * (nh + nb) - 4
            if n * area(phi) * 1e-4 >= primeira.A_s - 1e-9:
                continue
            for phi_t, s, ramos in itertools.product((5.0, 6.3, 8.0, 10.0), (75.0, 125.0), (2, 4)):
                c1 = (45 + phi_t + phi / 2 + recuo(phi, phi_t)) / 1000
                if min(e["h_secao"], e["b_secao"]) <= 2 * c1:
                    continue
                k = {x: v for x, v in e.items() if x not in ("h_secao", "b_secao", "ell")}
                try:
                    r = verificar_pilarete(dados(
                        h=e["h_secao"], b=e["b_secao"], ell=e["ell"], nh=nh, nb=nb, phi=phi,
                        phi_t=phi_t, s=s, numero_de_ramos=ramos, **k))
                except (RecusaForaDeDominio, ValueError):
                    continue
                tentadas += 1
                severo = r.torcao is not None and r.torcao.soma > 0.67
                interno = (r.ramos.interno is not None and r.traspasse is not None
                           and r.ramos.interno.folga_na_emenda_mm < 0)
                assert not r.atendido or severo or interno, (phi, nh, nb, phi_t, s, ramos)
    assert tentadas > 0 or primeira.A_s <= 4 * area(10) * 1e-4 + 1e-9


def test_casos_3_4_6_8_de_REQ_PILARETE_29():
    r = verificar_pilarete(dados(h=0.3, b=0.3, ell=0.95, nh=2, nb=2, phi=16.0, com_recuo=False,
                                 N_d=400.0, M_Sd_x=20.0, H_x=20.0, T_d=5.0,
                                 emenda_na_base="SEM_EMENDA"))
    t = r.torcao
    assert (t.T_Rd2_valor, t.A90_por_s * 1e4, t.A_sl * 1e4, t.soma,
            r.elu_normal.indice_A_par_solicitante) == pytest.approx(
        (19.832, 1.7474, 1.2679, 0.3160, 0.2951), rel=5e-3)
    for theta, ref in ((30.0, (55.107, 1.2577, 4.2470)), (45.0, (63.632, 2.1784, 2.4520))):
        r = verificar_pilarete(dados(nh=2, nb=3, phi=16.0, s=75.0, com_recuo=False,
                                     M_Sd_x=120.0, H_x=115.0, T_d=15.0,
                                     emenda_na_base="SEM_EMENDA",
                                     modelo_de_calculo="MODELO_II", theta_biela_graus=theta))
        t = r.torcao
        assert (t.T_Rd2_valor, t.A90_por_s * 1e4, t.A_sl * 1e4) == pytest.approx(ref, rel=5e-3)
    for N, s1 in ((1700.0, 8.69), (2300.0, 11.46)):
        r = verificar_pilarete(dados(nh=3, nb=3, phi=20.0, s=75.0, com_recuo=False, N_d=N,
                                     M_Sd_x=30.0, T_d=15.0))
        assert r.torcao.sigma_1_MPa == pytest.approx(s1, rel=0.02)


def test_caso_8_a_ordem_da_escolha():
    opcoes = escolher_armaduras({**BASE, "h_secao": 0.4, "b_secao": 0.4, "ell": 1.3,
                                 "N_d": 500.0, "M_Sd_x": 60.0, "H_x": 40.0, "T_d": 15.0}).opcoes
    assert [(o.dados.numero_de_barras, o.dados.phi_longitudinal_mm, o.dados.phi_t_mm,
             o.dados.s_estribo_mm) for o in opcoes] == [
        (12, 10.0, 6.3, 100.0), (8, 12.5, 6.3, 125.0), (6, 16.0, 6.3, 125.0)]


def sigma_cmd_ref(d, barras, N, Mx, My):
    """Plano de deformações que equilibra N, Mx e My; concreto sem tração."""
    f = fibras_de(d, barras)

    def esforcos(v):
        ec = v[0] + v[1] * f.X + v[2] * f.Y
        es = v[0] + v[1] * f.bx + v[2] * f.by
        rr = np.clip(ec / 0.002, 0.0, 1.0)
        sc = f.fc * (1 - (1 - rr) ** 2) * f.dA
        ss = np.clip(es * 210e6, -f.fyd, f.fyd) * f.As
        return np.array([sc.sum() + ss.sum(), (sc * f.X).sum() + (ss * f.bx).sum(),
                         (sc * f.Y).sum() + (ss * f.by).sum()]), ec, sc

    alvo = np.array([N, abs(Mx), abs(My)])
    v = np.array([3e-4, 1e-4, 1e-4])
    for _ in range(80):
        r = esforcos(v)[0] - alvo
        if np.max(np.abs(r)) < 1e-6 * N:
            break
        J = np.column_stack([(esforcos(v + dv)[0] - esforcos(v - dv)[0]) / (2e-8)
                             for dv in np.eye(3) * 1e-8])
        passo = np.linalg.solve(J, -r)
        k = 1.0
        while k > 1e-4 and np.linalg.norm(esforcos(v + k * passo)[0] - alvo) > np.linalg.norm(r):
            k /= 2
        v = v + k * passo
    F, ec, sc = esforcos(v)
    assert np.allclose(F, alvo, rtol=1e-4, atol=1e-2)
    return sc.sum() / (ec > 0).sum() / f.dA / 1000.0


def test_compressao_com_torcao_por_outro_caminho():
    rng = random.Random(6)
    n = 0
    while n < 40:
        h, b = rng.choice([0.3, 0.4, 0.6]), rng.choice([0.3, 0.4, 0.6])
        d = dados(h=h, b=b, ell=3.0 * max(h, b), nh=3, nb=3, phi=20.0, s=75.0,
                  N_d=rng.uniform(300, 2500), M_Sd_x=rng.uniform(0, 80),
                  M_Sd_y=rng.uniform(0, 80), H_x=0.0, T_d=rng.uniform(2, 25))
        try:
            r = verificar_pilarete(d)
        except RecusaForaDeDominio:
            continue
        t = r.torcao
        if t.sigma_1_MPa is None:
            continue
        sc = sigma_cmd_ref(d, t.barras_que_sobram, r.N_d_majorado, r.M_Sd_x_majorado,
                           r.M_Sd_y_majorado)
        tau = abs(r.T_d_majorado) / (2 * t.secao.Ae * t.secao.he) / 1000
        s1 = sc / 2 + math.hypot(sc / 2, tau)
        assert t.sigma_1_MPa == pytest.approx(s1, rel=0.015)
        fck = 25.0
        av = 1 - fck / 250
        assert (t.f_cd1_MPa, t.f_cd2_MPa) == pytest.approx(
            (0.85 * av * fck / 1.4, 0.60 * av * fck / 1.4))
        if s1 > 1.02 * t.f_cd1_MPa:
            assert not r.atendido
        n += 1


def test_equilibrio_da_linha_neutra():
    r = verificar_pilarete(dados(N_d=800.0, M_Sd_y=30.0, H_x=10.0))
    for m in (r.elu_normal.resultado_xx, r.elu_normal.resultado_yy):
        assert m.residuo_de_N <= 1e-6 * 800


def test_casos_11_e_12_de_REQ_PILARETE_29():
    def grampos(**k):
        return len(verificar_pilarete(dados(**k)).grampos)

    c = dict(nh=2, nb=7, phi=10.0, M_Sd_x=120.0, H_x=115.0, T_d=20.0, s=100.0,
             emenda_na_base="SEM_EMENDA")
    assert grampos(numero_de_ramos=4, **c) == 0
    assert grampos(numero_de_ramos=2, **c) == 1
    assert grampos(**{**c, "nb": 5, "phi": 12.5, "phi_t": 8.0}) == 1
    base = dict(nh=2, nb=2, phi=16.0, H_x=0.0, M_Sd_x=20.0, N_d=300.0, s=125.0)
    for h, b, ell in ((0.35, 0.55, 1.7), (0.55, 0.35, 1.7), (0.3, 0.3, 1.0), (0.3, 0.3, 0.8)):
        r = verificar_pilarete(dados(h=h, b=b, ell=ell, **base))
        assert r.exigencias_dos_estribos.s_max_mm == pytest.approx(192.0)
    for h, b in ((0.35, 0.55), (0.55, 0.35)):
        r = verificar_pilarete(dados(h=h, b=b, ell=1.7, T_d=5.0, **base))
        assert r.exigencias_dos_estribos.s_max_mm == pytest.approx(174.2, abs=0.1)
