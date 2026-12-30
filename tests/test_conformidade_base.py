"""GATE 3, ruleset v26.1: base que levanta, pilar sem compressão e recalque.

Os oráculos daqui não usam o `calc_core`: plano sem tração por Newton
(`contato`), integrais de Gauss sobre a região comprimida e carga pontual de
Boussinesq integrada sobre a base.
"""
import math
import random
import sys
from pathlib import Path

import numpy as np
import pytest

from calc_core.sapata_isolada import (
    Aco,
    CasoCarga,
    Concreto,
    Esforcos,
    GeometriaImposta,
    OpcoesProjeto,
    Pilar,
    Sapata,
    Solo,
    gerar_combinacoes,
    memorial,
    momentos_bastos,
)
from calc_core.sapata_isolada.acoes import Combinacao, TipoCombinacao
from calc_core.sapata_isolada.bielas import bielas_sapata
from calc_core.sapata_isolada.geotecnia import (
    Camada,
    PerfilGeotecnico,
    TipoSubstrato,
)
from calc_core.sapata_isolada.momentos import momento_da_direcao, momento_unitario
from calc_core.sapata_isolada.pressoes import SemEquilibrioError, plano_sem_tracao
from calc_core.sapata_isolada.recalques import (
    AnaliseRecalque,
    profundidade_fim_adensamento,
)
sys.path.insert(0, str(Path(__file__).parent))
from test_conformidade_solo_blocos import (  # noqa: E402
    contato,
    gauss,
    pontos_do_poligono,
    recortar,
)

ELU, RARA = TipoCombinacao.ELU, TipoCombinacao.ELS_RARA


# --------------------------------------------------------------------------- #
#  Oráculo da base
# --------------------------------------------------------------------------- #
def caixa(x0, x1, y0, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def volume(c, poligono):
    """(resultante, momento em x, momento em y) de max(0, p) no retângulo."""
    regiao = recortar(poligono, c)
    if len(regiao) < 3:
        return 0.0, 0.0, 0.0
    X, Y, W = pontos_do_poligono(regiao, 4)
    p = c[0] + c[1] * X + c[2] * Y
    return float(np.sum(W * p)), float(np.sum(W * p * X)), float(np.sum(W * p * Y))


class Base:
    """Esforços por integração direta; `d` = 0 é X, 1 é Y."""

    def __init__(self, N, Mx, My, a, b):
        self.c, _ = contato(N, Mx, My, a, b)
        self.N, self.a, self.b = N, a, b

    def virado(self, d):
        q0, kx, ky = self.c
        return ((q0, kx, ky), self.a, self.b) if d == 0 else ((q0, ky, kx), self.b, self.a)

    def faixa(self, d, s0, lado):
        """(força, momento em relação a s0) por metro, na borda mais comprimida."""
        (q0, k, kt), dim, larg = self.virado(d)
        q = q0 + abs(kt) * larg / 2.0
        k = lado * k
        s0_, s1 = s0, dim / 2.0
        if k > 0:
            s0_ = max(s0, min(s1, -q / k))
        elif k < 0:
            s1 = max(s0, min(s1, -q / k))
        elif q <= 0:
            return 0.0, 0.0
        s, w = gauss(4, s0_, s1)
        p = np.maximum(q + k * s, 0.0)
        return float(np.sum(w * p)), float(np.sum(w * p * (s - s0)))

    def m(self, d, ap):
        return max(self.faixa(d, ap / 2.0, lado)[1] for lado in (1, -1))

    def v(self, d, ap, h_util):
        return max(self.faixa(d, ap / 2.0 + h_util, lado)[0] for lado in (1, -1))

    def metade(self, d, s0, lado):
        """(força, momento em relação a s0) na largura toda, além de s0."""
        (q0, k, kt), dim, larg = self.virado(d)
        R, Mx, _ = volume((q0, lado * k, kt),
                          caixa(s0, dim / 2.0, -larg / 2.0, larg / 2.0))
        return R, Mx - s0 * R

    def T(self, d, ap, z):
        valores = []
        for lado in (1, -1):
            R, M = self.metade(d, 0.0, lado)
            if R > 1e-9:
                valores.append(R * (M / R - ap / 4.0) / z)
        return max(valores)

    def pico(self):
        q0, kx, ky = self.c
        return q0 + abs(kx) * self.a / 2.0 + abs(ky) * self.b / 2.0


def cargas(*esforcos, tipo=ELU):
    return [Combinacao(f"{tipo.name} {i}", tipo, e) for i, e in enumerate(esforcos, 1)]


def sapata(combs, a, b, h, ap=0.4, bp=0.3, sigma_adm=2000.0, hf=1.5, **op):
    if h is not None:
        op.setdefault("geometria_imposta", GeometriaImposta(a, b, h))
    op.setdefault("verificar_recalque", False)
    if all(c.tipo is ELU for c in combs):
        combs = [*combs, *cargas(Esforcos(N=700), tipo=RARA)]
    return Sapata(Pilar(ap, bp), Solo(sigma_adm=sigma_adm, hf=hf), Concreto(30.0),
                  Aco(500.0), combs, 0.05, OpcoesProjeto(**op))


def sortear(rng, limite):
    a, b, N = rng.uniform(1, 5), rng.uniform(1, 5), rng.uniform(100, 5000)
    while True:
        ex, ey = rng.uniform(-limite, limite), rng.uniform(-limite, limite)
        if 2 * abs(ex) + 2 * abs(ey) < 0.9 or max(abs(ex), abs(ey)) < 0.2:
            break
    return (N, ey * N * b, ex * N * a, a, b,
            a * rng.uniform(0.1, 0.5), b * rng.uniform(0.1, 0.5))


# =========================================================================== #
#  ALTA: casos de aceite do ruleset
# =========================================================================== #
# Mx, My, a_p, d, fração, m, v
CASOS = {
    "A": (0, 300, 0.4, 0.55, 1.0, 200.922, 181.250),
    "B": (0, 750, 0.4, 0.55, 0.75, 303.226, 277.778),
    "C": (0, 1000, 0.4, 0.55, 0.5, 400.593, 375.0),
    "C'": (0, -1000, 0.4, 0.55, 0.5, 400.593, 375.0),
    "D": (0, 1000, 1.2, 0.45, 0.5, 216.0, 255.0),
    "D2": (0, 1250, 0.4, 0.55, 0.25, 525.0, 500.0),
    "E": (300, 600, 0.4, 0.55, 0.7706, 432.427, 391.030),
}


@pytest.mark.parametrize("caso", CASOS.values(), ids=CASOS)
def test_aceite_m_e_v(caso):
    """REQ-BASE-07 (0,1 %). O cortante sai do resultado público, com o d dele."""
    Mx, My, ap, d, fracao, m, v = caso
    base = Base(1000, Mx, My, 3.0, 2.0)
    assert (base.m(0, ap), base.v(0, ap, d)) == pytest.approx((m, v), rel=1e-3)
    p = plano_sem_tracao(1000, Mx, My, 3.0, 2.0)
    assert p[:3] == pytest.approx(tuple(base.c), rel=1e-6, abs=1e-6)
    assert p.fracao_comprimida == pytest.approx(fracao, abs=5e-5)
    assert momento_unitario(1000, Mx, My, 3, 2, ap, 0.3, "X") == pytest.approx(m, rel=1e-3)
    r = sapata(cargas(Esforcos(N=1000, Mx=Mx, My=My)), 3.0, 2.0, 0.9, ap=ap).dimensionar()
    cort = [c for c in r.puncao if "cisalhamento dir. X" in c.contorno]
    assert max(c.tau_sd for c in cort) == pytest.approx(base.v(0, ap, r.d), rel=1e-6)


def test_aceite_sem_equilibrio_recusa():
    """Caso Z: nunca zero."""
    assert plano_sem_tracao(1000, 0, 1500, 3, 2) is None
    with pytest.raises(SemEquilibrioError):
        momento_unitario(1000, 0, 1500, 3, 2, 0.4, 0.3, "X")
    r = sapata(cargas(Esforcos(N=1000, My=1500)), 3, 2, 0.9).dimensionar()
    assert not r.aprovado and not r.armaduras
    assert any("a carga cai fora da base ou quase toda ela levanta" in t
               for t in r.reprovacoes)


@pytest.mark.parametrize("My, m, v", [
    (-750, (50.070, 97.597), (35.556, 64.444)),
    (-450, (144.400, 71.867), (113.625, 46.375)),
])
def test_aceite_balancos_diferentes(My, m, v):
    """Pilar centrado em x = -0,60: balanços de 1,90 m e 0,70 m."""
    base = Base(1000, 0, My, 3.0, 2.0)
    obtido = [base.faixa(0, 1.5 - c, lado)[1] for c, lado in ((1.9, 1), (0.7, -1))]
    cort = [base.faixa(0, 1.5 - c + 0.55, lado)[0] for c, lado in ((1.9, 1), (0.7, -1))]
    assert obtido == pytest.approx(m, rel=1e-3)
    assert cort == pytest.approx(v, rel=1e-3)
    from calc_core.sapata_isolada.pressoes import esforcos_do_lado
    p = plano_sem_tracao(1000, 0, My, 3.0, 2.0)
    for c, lado, mm, vv in zip((1.9, 0.7), (1, -1), m, v):
        assert esforcos_do_lado(p, 3, 2, "X", lado, c)[0] == pytest.approx(mm, rel=1e-3)
        assert esforcos_do_lado(p, 3, 2, "X", lado, c - 0.55)[1] == pytest.approx(vv, rel=1e-3)


@pytest.mark.parametrize("caso, T", [("A", 836.364), ("B", 1252.525),
                                     ("C", 1636.364), ("E", 1118.425)])
def test_aceite_bielas(caso, T):
    Mx, My, ap = CASOS[caso][:3]
    assert Base(1000, Mx, My, 3, 2).T(0, ap, 0.55) == pytest.approx(T, rel=1e-3)
    r = bielas_sapata(1000, Mx, My, 3, 2, ap, 0.3, 0.55, 0.55, Concreto(30), Aco(500))
    assert r["X"].T == pytest.approx(T, rel=1e-3)


# Mx, My, contato, (faixa, equilíbrio, N·c, rígida) em X e em Y
TETO = [
    (600, 900, 0.3200, (2163.845, 726.478, 1300, 1300), (1393.494, 469.312, 850, 850)),
    (700, 1050, 0.1800, (3564.300, 852.679, 1300, 1300), (2299.624, 552.171, 850, 850)),
    (300, 600, 0.7706, (864.854, 540.995, 1300, 864.854), (573.256, 305.226, 850, 573.256)),
]


@pytest.mark.parametrize("Mx, My, fracao, x, y", TETO, ids=["32", "18", "77"])
def test_aceite_teto(Mx, My, fracao, x, y):
    base = Base(1000, Mx, My, 3.0, 2.0)
    assert plano_sem_tracao(1000, Mx, My, 3, 2).fracao_comprimida == pytest.approx(fracao, abs=5e-5)
    for d, (faixa, equil, carga, rigida), dim_p, larg, c in (
            (0, x, 0.4, 2.0, 1.3), (1, y, 0.3, 3.0, 0.85)):
        nome = "XY"[d]
        assert base.m(d, dim_p) * larg == pytest.approx(faixa, rel=1e-3)
        assert max(base.metade(d, dim_p / 2, lado)[1] for lado in (1, -1)
                   ) == pytest.approx(equil, rel=1e-3)
        assert 1000 * c == pytest.approx(carga)
        for eh_rigida, valor in ((True, rigida), (False, faixa)):
            m = momento_da_direcao(1000, Mx, My, 3, 2, 0.4, 0.3, nome, eh_rigida)
            assert m.total == pytest.approx(valor, rel=1e-3)


@pytest.mark.parametrize("Mx, My, fracao, x, y", TETO, ids=["32", "18", "77"])
@pytest.mark.parametrize("h", [0.9, 0.6], ids=["rigida", "flexivel"])
def test_teto_no_resultado(Mx, My, fracao, x, y, h):
    r = sapata(cargas(Esforcos(N=1000, Mx=Mx, My=My)), 3, 2, h).dimensionar()
    for ar, (faixa, _, _, rigida) in zip(r.armaduras, (x, y)):
        assert ar.Md == pytest.approx(rigida if h == 0.9 else faixa, rel=1e-3)
        assert ar.Md_faixa == pytest.approx(faixa, rel=1e-3)


def estado(N, Mx, My, a, b, sigma_adm):
    s = sapata([*cargas(Esforcos(N=N)), *cargas(Esforcos(N=N, Mx=Mx, My=My), tipo=RARA)],
               a, b, 0.6, sigma_adm=sigma_adm)
    s._peso_proprio = lambda *_: 0.0        # o aceite dá N total
    return s.dimensionar()


@pytest.mark.parametrize("N, Mx, My, a, b, pico, fracao", [
    (1000, 0, 750, 3, 2, 444.444, 0.75),
    (1000, 300, 600, 3, 2, 583.25, 0.7706),
    (400, 72, 72, 2, 2, 208.04, 0.9972),
])
def test_aceite_tensao_maxima(N, Mx, My, a, b, pico, fracao):
    assert Base(N, Mx, My, a, b).pico() == pytest.approx(pico, rel=1e-3)
    t = estado(N, Mx, My, a, b, 2000.0).tensoes[0]
    assert (t.sigma_max, t.fracao_comprimida) == pytest.approx((pico, fracao), rel=1e-3)


def test_aceite_canto_reprova_com_150():
    r = estado(400, 72, 72, 2, 2, 150.0)
    assert not r.tensoes[0].pico_ok and r.tensoes[0].limite == pytest.approx(180)
    assert any("σ_máx = 208 kPa contra 180 kPa" in t for t in r.reprovacoes)


def test_aceite_uma_linha_so_a_da_area():
    r = estado(1000, 300, 600, 3, 2, 600.0)
    linhas = [t for t in r.reprovacoes if "Tensão" in t or "Base comprimida" in t]
    assert len(linhas) == 1
    assert "42,0 %" in linhas[0] and "66,7 %" in linhas[0] and "77,1 %" in linhas[0]


def test_aceite_molas_nao_reduzem_o_momento():
    r = sapata(cargas(Esforcos(N=3247, My=912)), 2.2, 3.3, 1.05, ap=0.6, bp=0.3,
               modelo_reacao="elastico").dimensionar()
    y = r.armaduras[1]
    assert y.Md == pytest.approx(1954.9, rel=1e-3) and y.modelo_do_momento == "rigido"
    assert y.Md == pytest.approx(Base(3247, 0, 912, 2.2, 3.3).m(1, 0.3) * 2.2, rel=1e-6)
    for ar in r.armaduras:
        assert ar.Md >= ar.Md_linear - 1e-9


# --------------------------------------------------------------------------- #
#  ALTA: pilar sem compressão (REQ-BASE-08) e estabilidade (REQ-BASE-09)
# --------------------------------------------------------------------------- #
def vento(G, W, a=None, b=None, h=None, W_My=0.0, V=None, sigma_adm=250.0, h0=None):
    casos = [CasoCarga("G", Esforcos(N=G))]
    if W is not None:
        casos.append(CasoCarga.vento("W", Esforcos(N=W, My=W_My)))
    if V is not None:
        casos.append(V)
    op = {}
    if h is not None:
        op["geometria_imposta"] = GeometriaImposta(a, b, h, h0)
    solo = Solo(sigma_adm, 18.0, 1.5, 32.0, perfil=PerfilGeotecnico([
        Camada("Areia", 11.0, TipoSubstrato.GRANULAR, Es=60e3)]))
    return Sapata(Pilar(0.20, 0.50, phi_arranque_mm=16.0), solo, Concreto(30.0),
                  Aco(500.0), gerar_combinacoes(casos), 0.045, OpcoesProjeto(**op)
                  ).dimensionar()


def linha_do_pilar(r):
    linhas = [t for t in r.reprovacoes if ": o pilar " in t]
    assert len(linhas) <= 1
    return linhas[0] if linhas else ""


@pytest.mark.parametrize("args, texto", [
    ((200, -400, None, None, None, 30), "360,0 kN"),
    ((60, -150, 3, 3, 1.0), "150,0 kN"),
    ((200, -150, 2, 2, 0.6), "10,0 kN"),
    ((140, -100, 2, 2, 0.6), ""),
    ((140, -100, 2, 2, 0.6, 30), "o pilar passa momento à sapata sem comprimi-la"),
], ids=["1", "2", "3", "4", "5"])
def test_aceite_pilar(args, texto):
    r = vento(*args[:5], W_My=args[5] if len(args) > 5 else 0.0)
    linha = linha_do_pilar(r)
    if texto:
        assert texto in linha and not r.aprovado and r.pilar_sem_compressao
    else:
        assert not linha and not r.pilar_sem_compressao and r.aprovado


def test_aceite_pilar_1_dimensoes():
    r = vento(200, -400, W_My=30)
    assert (r.a, r.b, r.h) == pytest.approx((3.85, 1.85, 1.25))
    assert not any("convergiu" in t for t in r.reprovacoes + r.alertas)


def test_aceite_pilar_6_so_tracao_permanente():
    r = vento(-300, None, 1.4, 1.4, 0.6)
    assert not r.armaduras and not r.puncao
    assert len(r.reprovacoes) == 2
    assert "420,0 kN" in r.reprovacoes[0] and "ELU-G" in r.reprovacoes[0]
    assert "ELS-G: a carga total arranca a sapata" in r.reprovacoes[1]
    assert not any("convergiu" in t for t in r.reprovacoes + r.alertas)


def fatores(r):
    return {e.combinacao: (e.fs_deslizamento, e.fs_tombamento_x, e.fs_tombamento_y, e.ok)
            for e in r.estabilidade}


def test_aceite_sem_compressao_no_solo_fatores_zero():
    """1,40 x 1,40 x 0,60: peso próprio com o solo 59,5 kN, bloco reto (h0 = h)."""
    r = vento(-300, None, 1.4, 1.4, 0.6, h0=0.6)
    assert r.peso_proprio == pytest.approx(59.5, abs=0.5)
    assert r.tensoes[0].N_total == pytest.approx(-240.5, abs=0.5)
    assert fatores(r)["ELS-G"] == (0.0, 0.0, 0.0, False)
    assert "a carga total arranca a" in memorial(r)
    r = vento(60, -150, 1.4, 1.4, 0.6, h0=0.6)
    f = fatores(r)
    zeradas = [t for t in r.tensoes if t.N_total <= 0]
    assert any(t.N_total == pytest.approx(-30.5, abs=0.5) for t in zeradas)
    for t in r.tensoes:
        if t.N_total <= 0:
            assert f[t.combinacao] == (0.0, 0.0, 0.0, False)
        else:
            assert f[t.combinacao] == (math.inf, math.inf, math.inf, True)


def test_aceite_sem_FS_negativo_com_segundo_vento():
    V = CasoCarga.vento("V", Esforcos(My=10))
    r = vento(200, -150, 2, 2, 0.6, V=V)
    for G, W in ((60, -150), (-300, None)):
        r = vento(G, W, 1.4, 1.4, 0.6, V=V)
        assert all(min(f[:3]) >= 0 for f in fatores(r).values())
        assert not any("FS -" in t for t in r.reprovacoes)


# =========================================================================== #
#  ALTA: física, com a base levantada nas duas direções
# =========================================================================== #
def test_equilibrio_e_esforcos_contra_a_integral():
    rng = random.Random(26)
    levantadas = duas = 0
    for _ in range(1500):
        N, Mx, My, a, b, ap, bp = sortear(rng, 0.45)
        p = plano_sem_tracao(N, Mx, My, a, b)
        if p is None:
            continue
        levantadas += p.fracao_comprimida < 1
        duas += p.fracao_comprimida < 1 and abs(Mx) > 0.02 * N * b and abs(My) > 0.02 * N * a
        R, Rx, Ry = volume(tuple(p[:3]), caixa(-a / 2, a / 2, -b / 2, b / 2))
        assert R == pytest.approx(N, rel=1e-6)
        assert Rx == pytest.approx(My, abs=1e-6 * N * a)
        assert Ry == pytest.approx(Mx, abs=1e-6 * N * b)
        base = Base(N, Mx, My, a, b)
        r = bielas_sapata(N, Mx, My, a, b, ap, bp, 0.5, 0.5, Concreto(30), Aco(500))
        for d, dim_p, dim, larg in ((0, ap, a, b), (1, bp, b, a)):
            m = momento_unitario(N, Mx, My, a, b, ap, bp, "XY"[d])
            assert m == pytest.approx(base.m(d, dim_p), rel=1e-6, abs=1e-6)
            assert r["XY"[d]].T == pytest.approx(base.T(d, dim_p, 0.5), rel=1e-6)
            assert sum(base.metade(d, 0.0, lado)[0] for lado in (1, -1)
                       ) == pytest.approx(N, rel=1e-6)
            c = (dim - dim_p) / 2
            equil = max(base.metade(d, dim_p / 2, lado)[1] for lado in (1, -1))
            rig = momento_da_direcao(N, Mx, My, a, b, ap, bp, "XY"[d], True).total
            flex = momento_da_direcao(N, Mx, My, a, b, ap, bp, "XY"[d], False).total
            assert equil - 1e-6 * N <= rig <= N * c + 1e-6
            assert rig <= flex + 1e-9 and flex == pytest.approx(m * larg)
    assert levantadas > 500 and duas > 300


def test_troca_de_x_por_y_sinais_e_escala():
    rng = random.Random(27)
    for _ in range(600):
        N, Mx, My, a, b, ap, bp = sortear(rng, 0.45)
        if plano_sem_tracao(N, Mx, My, a, b) is None:
            continue

        def tudo(N, Mx, My, a, b, ap, bp):
            r = bielas_sapata(N, Mx, My, a, b, ap, bp, 0.5, 0.5, Concreto(30), Aco(500))
            s = sapata(cargas(Esforcos(N=N, Mx=Mx, My=My)), a, b, 1.0, ap=ap, bp=bp)
            v = {t.contorno.split("dir. ")[1][0]: t.tau_sd
                 for t in s._verificar_cisalhamento(a, b, 1.0, 0.1, 0.002)}
            return [np.array([momento_unitario(N, Mx, My, a, b, ap, bp, d),
                              r[d].T, v.get(d, 0.0),
                              momento_da_direcao(N, Mx, My, a, b, ap, bp, d, True).total])
                    for d in "XY"], plano_sem_tracao(N, Mx, My, a, b).pico(a, b)

        (x, y), pico = tudo(N, Mx, My, a, b, ap, bp)
        (x2, y2), pico2 = tudo(N, My, Mx, b, a, bp, ap)
        assert x2 == pytest.approx(y, rel=1e-6) and y2 == pytest.approx(x, rel=1e-6)
        assert pico2 == pytest.approx(pico, rel=1e-6)
        for sx, sy in ((-1, 1), (1, -1), (-1, -1)):
            (x3, y3), pico3 = tudo(N, sx * Mx, sy * My, a, b, ap, bp)
            assert x3 == pytest.approx(x, rel=1e-6) and y3 == pytest.approx(y, rel=1e-6)
            assert pico3 == pytest.approx(pico, rel=1e-6)
        k = rng.uniform(0.2, 5)
        (x4, y4), pico4 = tudo(k * N, k * Mx, k * My, a, b, ap, bp)
        assert x4 == pytest.approx(k * x, rel=1e-6) and y4 == pytest.approx(k * y, rel=1e-6)
        assert pico4 == pytest.approx(k * pico, rel=1e-6)


@pytest.mark.parametrize("Mx", [0.0, 150.0, 400.0])
def test_monotonia_no_momento(Mx):
    """N fixo: mais My nunca reduz m, V, T, o pico nem aumenta o contato."""
    anterior = None
    for My in np.linspace(0, 1400, 141):
        p = plano_sem_tracao(1000, Mx, My, 3, 2)
        if p is None:
            break
        base = Base(1000, Mx, My, 3, 2)
        atual = np.array([momento_unitario(1000, Mx, My, 3, 2, 0.4, 0.3, "X"),
                          base.v(0, 0.4, 0.55),
                          bielas_sapata(1000, Mx, My, 3, 2, 0.4, 0.3, .55, .55,
                                        Concreto(30), Aco(500))["X"].T,
                          p.pico(3, 2), -p.fracao_comprimida,
                          momento_da_direcao(1000, Mx, My, 3, 2, .4, .3, "X", True).total])
        if anterior is not None:
            assert np.all(atual >= anterior - 1e-6 * np.abs(anterior))
        anterior = atual
    assert anterior[4] > -0.5


def test_continuidade_quando_a_borda_descola():
    for Mx in (0.0, 100.0):
        lim = (1 - 6 * Mx / (1000 * 2)) * 1000 * 3 / 6
        for f in (momento_unitario,):
            antes = f(1000, Mx, lim * (1 - 1e-7), 3, 2, 0.4, 0.3, "X")
            depois = f(1000, Mx, lim * (1 + 1e-7), 3, 2, 0.4, 0.3, "X")
            assert depois == pytest.approx(antes, rel=1e-5)


def test_automatico_com_base_levantada_fecha():
    """Dimensionamento completo, excentricidade nas duas direções, e a mesma
    sapata virada 90 graus."""
    def roda(Mx, My, ap, bp):
        casos = [CasoCarga("G", Esforcos(N=800, Mx=Mx, My=My))]
        return Sapata(Pilar(ap, bp), Solo(sigma_adm=250.0, hf=1.5), Concreto(30.0),
                      Aco(500.0), gerar_combinacoes(casos), 0.045,
                      OpcoesProjeto(verificar_recalque=False)).dimensionar()

    r = roda(250, 420, 0.4, 0.4)
    s = roda(420, 250, 0.4, 0.4)
    assert (s.a, s.b, s.h) == pytest.approx((r.b, r.a, r.h))
    assert min(t.fracao_comprimida for t in r.tensoes) < 1
    assert [a.Md for a in s.armaduras] == pytest.approx([a.Md for a in r.armaduras][::-1])
    assert all(t.ok for t in r.tensoes) and all(e.ok for e in r.estabilidade)
    for a_, c, dim_p, lado in ((r.armaduras[0], 0, .4, r.a), (r.armaduras[1], 1, .4, r.b)):
        base = Base(1.4 * 800, 1.4 * 250, 1.4 * 420, r.a, r.b)
        equil = max(base.metade(c, dim_p / 2, s_)[1] for s_ in (1, -1))
        assert equil * (1 - 1e-6) <= a_.Md <= 1120 * (lado - dim_p) / 2 + 1e-6


@pytest.mark.parametrize("travas", [dict(travar_a=2.0), dict(travar_b=1.6, max_iteracoes=120),
                                    dict(travar_a=2.0, travar_b=1.6)],
                         ids=["a", "b", "ambos"])
def test_lados_travados_nao_crescem(travas):
    casos = [CasoCarga("G", Esforcos(N=900, Mx=200, My=300))]
    r = Sapata(Pilar(0.4, 0.3), Solo(sigma_adm=200.0, hf=1.5), Concreto(30.0),
               Aco(500.0), gerar_combinacoes(casos), 0.045,
               OpcoesProjeto(verificar_recalque=False, **travas)).dimensionar()
    for nome, valor in travas.items():
        if nome.startswith("travar"):
            assert getattr(r, nome[-1]) == valor
    if "travar_a" in travas and "travar_b" in travas:
        assert not r.aprovado and any("lados estão travados" in t for t in r.reprovacoes)
    else:
        assert all(t.ok for t in r.tensoes)


def test_lado_travado_com_o_limite_de_iteracoes():
    """BAIXA (a favor da segurança): com b = 1,60 m o pico do plano só cabe com
    a = 7,30 m, no núcleo; as 80 passadas param em 7,25 m e reprovam."""
    casos = [CasoCarga("G", Esforcos(N=900, Mx=200, My=300))]
    r = Sapata(Pilar(0.4, 0.3), Solo(sigma_adm=200.0, hf=1.5), Concreto(30.0),
               Aco(500.0), gerar_combinacoes(casos), 0.045,
               OpcoesProjeto(verificar_recalque=False, travar_b=1.6)).dimensionar()
    assert (r.a, r.b) == (7.25, 1.6) and not r.aprovado
    assert any("convergência" in t for t in r.alertas)


# =========================================================================== #
#  ALTA/MÉDIA: recalque no centro (REQ-RECALQUE-01 e 02)
# =========================================================================== #
def quadrante(a, b, n=200):
    """Pontos de um quarto da base, com o vértice singular no centro."""
    return pontos_do_poligono([(0, 0), (a / 2, 0), (a / 2, b / 2), (0, b / 2)], n)


def w_oraculo(Q, z, nu):
    """Deslocamento sob o centro, q = E = 1: carga pontual de Boussinesq."""
    X, Y, W = Q
    R = np.sqrt(X * X + Y * Y + z * z)
    return 4 * float(np.sum(W * (1 + nu) / (2 * math.pi)
                            * (2 * (1 - nu) / R + z * z / R ** 3)))


def sz_oraculo(Q, z):
    X, Y, W = Q
    R = np.sqrt(X * X + Y * Y + z * z)
    return 4 * float(np.sum(W * 3 * z ** 3 / (2 * math.pi * R ** 5)))


def areia(*camadas):
    return PerfilGeotecnico([Camada(n, h, gamma_nat=0.0, Es=E, nu=nu)
                             for n, h, E, nu in camadas])


def analisa(perfil, a, b, z_base=0.0, q=200.0):
    return AnaliseRecalque(perfil, a, b, z_base, q).executar()


@pytest.mark.parametrize("a, b, nu, hoje, total", [
    (2, 2, .30, 11.890, 13.616), (4, 2, .30, 14.539, 18.585),
    (8, 2, .30, 15.844, 23.826), (4, 2, .45, 14.539, 16.288),
    (2, 2, .50, 11.890, 11.890),
])
def test_aceite_recalque_homogeneo(a, b, nu, hoje, total):
    r = analisa(areia(("Areia", 60.0, 30000.0, nu)), a, b)
    ref = 200 * w_oraculo(quadrante(a, b), 0.0, nu) / 30000 * 1000
    assert r.recalque_imediato_mm == pytest.approx(hoje, rel=1e-3)
    assert r.recalque_total_mm == pytest.approx(max(ref, hoje), rel=1e-3)
    assert r.recalque_total_mm == pytest.approx(total, rel=1e-3)


@pytest.mark.parametrize("camadas, rho_el, total", [
    ((("s1", 2, 20000, .3), ("s2", 3, 40000, .3), ("s3", 30, 60000, .3)), 17.620, 17.777),
    ((("s1", 3, 30000, .3), ("Rocha", 5, None, .3)), 9.472, 10.965),
])
def test_aceite_recalque_camadas_e_rocha(camadas, rho_el, total):
    a, b = (3, 2) if len(camadas) == 3 else (2, 2)
    perfil = areia(*camadas)
    if camadas[-1][0] == "Rocha":
        perfil.camadas[-1].tipo = TipoSubstrato.ROCHA
    r = analisa(perfil, a, b)
    Q, ref, z = quadrante(a, b), 0.0, 0.0
    elasticas = [c for c in camadas if c[2]]
    for i, (_, h, E, nu) in enumerate(elasticas):
        fim = i == len(elasticas) - 1 and len(elasticas) == len(camadas)
        ref += 200 * (w_oraculo(Q, z, nu) - (0 if fim else w_oraculo(Q, z + h, nu))) / E * 1000
        z += h
    assert ref == pytest.approx(rho_el, rel=1e-3)
    assert r.recalque_total_mm == pytest.approx(total, rel=1e-3)
    assert r.recalque_complemento_elastico_mm == pytest.approx(
        max(0.0, ref - r.recalque_imediato_mm), abs=0.01)


@pytest.mark.parametrize("L_B, razao", [(1, 2.09), (1.5, 2.55), (2, 2.92), (3, 3.51),
                                        (4, 3.96), (5, 4.33), (10, 5.44)])
def test_aceite_profundidade_z10(L_B, razao):
    a, b = 2.0 * L_B, 2.0
    z = profundidade_fim_adensamento(a, b)
    assert z / 2.0 == pytest.approx(razao, abs=0.006)
    assert sz_oraculo(quadrante(a, b), z) == pytest.approx(0.10, abs=1e-5)


@pytest.mark.parametrize("L, z10, ate_2B, abaixo, fatias", [
    (2, 4.175, 153.47, 1.12, 1), (4, 5.837, 177.40, 13.73, 4),
    (8, 7.925, 188.37, 31.32, 8),
])
def test_aceite_recalque_argila(L, z10, ate_2B, abaixo, fatias):
    """B = 2, q_líq 100, base 1,50, γ 18 sem N.A., Cc 0,30, e0 1, OCR 1."""
    perfil = PerfilGeotecnico([Camada("Argila", 40.0, TipoSubstrato.COESIVO,
                                      18.0, 18.0, Cc=0.30, e0=1.0, OCR=1.0)])
    r = analisa(perfil, L, 2.0, 1.5, 127.0)
    Q = quadrante(L, 2.0)

    def soma(z0, z1, n):
        dz = (z1 - z0) / n
        return sum(0.30 / 2 * dz * math.log10(1 + 100 * sz_oraculo(Q, z) / (18 * (1.5 + z)))
                   for z in z0 + dz * (np.arange(n) + 0.5)) * 1000

    assert profundidade_fim_adensamento(L, 2.0) == pytest.approx(z10, abs=1e-3)
    ref = (soma(0, 4.0, 8), soma(4.0, z10, fatias))
    assert ref == pytest.approx((ate_2B, abaixo), rel=1e-3)
    assert r.recalque_adensamento_mm == pytest.approx(ate_2B, rel=1e-3)
    assert r.recalque_adensamento_profundo_mm == pytest.approx(abaixo, rel=3e-3)
    assert len(r.parcelas_profundas) == fatias
    assert r.recalque_total_mm == pytest.approx(ate_2B + abaixo, rel=1e-3)


def test_aceite_argila_funda_e_alertas():
    perfil = PerfilGeotecnico([
        Camada("Areia", 5.60, gamma_nat=18.0, Es=30000),
        Camada("Argila", 4.0, TipoSubstrato.COESIVO, 18.0, 18.0, Cc=0.30, e0=1.0, cv=2.0)])
    r = AnaliseRecalque(perfil, 4.0, 2.0, 1.5, 127.0).executar()
    assert r.recalque_adensamento_profundo_mm == pytest.approx(12.621, rel=3e-3)
    assert r.tempos == [("Argila", pytest.approx(0.393, abs=1e-3), pytest.approx(1.696, abs=1e-3))]
    mole = PerfilGeotecnico([Camada("Areia", 9.0, gamma_nat=18.0, Es=30000),
                             Camada("Mole", 3.0, gamma_nat=16.0)])
    r = AnaliseRecalque(mole, 2.0, 2.0, 1.5, 127.0).executar()
    assert any("Sem E_s nem N_SPT: Mole" in t for t in r.alertas)
    with pytest.raises(ValueError):
        AnaliseRecalque(PerfilGeotecnico([Camada("Areia", 9.0)]), 2, 2, 1.5, 127).executar()
    with pytest.raises(ValueError, match="coeficiente de Poisson 0.6 fora de 0 a 0,50"):
        analisa(areia(("Areia", 60.0, 30000.0, .6)), 2, 2)
    assert analisa(areia(("Areia", 60.0, 30000.0, .5)), 2, 2).recalque_total_mm > 0


def test_recalque_invariancia_e_monotonia():
    rng = random.Random(28)
    for _ in range(60):
        a, b = rng.uniform(1, 5), rng.uniform(1, 5)
        E, nu, z = rng.uniform(8e3, 8e4), rng.uniform(0, .45), rng.uniform(0, 3)
        p = areia(("Areia", 80.0, E, nu))
        r = analisa(p, a, b, z)
        assert analisa(p, b, a, z).recalque_total_mm == pytest.approx(r.recalque_total_mm)
        assert analisa(p, a, b, z, 400.0).recalque_total_mm == pytest.approx(
            2 * r.recalque_total_mm)
        assert analisa(areia(("Areia", 80.0, 2 * E, nu)), a, b, z
                       ).recalque_total_mm == pytest.approx(r.recalque_total_mm / 2)
        assert analisa(p, 1.1 * a, b, z).recalque_total_mm >= r.recalque_total_mm
        ref = 200 * w_oraculo(quadrante(a, b, 60), 0.0, nu) / E * 1000
        assert r.recalque_total_mm >= ref * (1 - 1e-3)
        assert r.recalque_total_mm >= r.recalque_imediato_mm
