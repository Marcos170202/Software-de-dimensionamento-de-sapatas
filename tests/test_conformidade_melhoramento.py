"""
GATE 3 do módulo Melhoramento (REQ-MELHORA-01 a 08, ruleset v28.2).

Os casos C1 a C21 são refeitos aqui por outro caminho e só depois comparados com o
núcleo e com o número escrito no ruleset:

  * plano de pressões: Newton sobre N, My e Mx, com a região comprimida recortada e
    integrada por Gauss (test_conformidade_solo_blocos.contato);
  * cunha: volume e centro do prisma por quadratura no triângulo da seção;
  * tombamento: soma de momentos em cada aresta, força por força.

Comparação externa: só a propagação 1H:2V com carga centrada (Cintra, Aoki e
Albiero, 2011). Excentricidade, peso das camadas e cunha não têm exemplo no acervo
(kb/exemplos.yaml, BUSCA-NEG-exemplo-melhoramento-e-cunha).
"""
import ast
import copy
import math
import random
from dataclasses import replace
from pathlib import Path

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
)
from calc_core.sapata_isolada import melhoramento as mel
from calc_core.sapata_isolada.acoes import Combinacao, TipoCombinacao
from tests.test_conformidade_solo_blocos import (
    boussinesq,
    contato,
    pontos_do_poligono,
    retangulo,
)

H = 0.5                 # base e aba: com hf = 1,5 sobra 1,0 m de terra
GAMA = 18.0
TOL = 0.1001            # REQ-MELHORA-08: 0,1 kPa
TODAS = frozenset(mel.DECLARACOES_DA_CUNHA)


# --------------------------------------------------------------------------- #
#  Oráculo
# --------------------------------------------------------------------------- #
def plano(N, Mx, My, a, b):
    """(pico, fração comprimida, coeficientes, região). None sem equilíbrio."""
    if N <= 0.0 or abs(My) >= N * a / 2 or abs(Mx) >= N * b / 2:
        return None
    try:
        c, regiao = contato(N, Mx, My, a, b)
    except (AssertionError, np.linalg.LinAlgError):
        return None
    pico = max(c[0] + c[1] * x + c[2] * y for x, y in retangulo(a, b))
    x, y = zip(*regiao)
    area = 0.5 * abs(sum(x[i] * y[i - 1] - x[i - 1] * y[i] for i in range(len(x))))
    return float(pico), area / (a * b), c, regiao


def no_plano(carga, camadas, a=2.0, b=3.0, hf=1.5, gamma=GAMA):
    """σ_z e parcelas sob as `camadas` [(h, γ, tanθ)]; carga = (N, Mx, My, Hx, Hy)."""
    N, Mx, My, Hx, Hy = (*carga, *[0.0] * (5 - len(carga)))
    z = sum(c[0] for c in camadas)
    avanco = sum(c[0] * c[2] for c in camadas)
    az, bz = a + 2 * avanco, b + 2 * avanco
    terra = gamma * hf * (1 - a * b / (az * bz))
    peso = sum(c[0] * c[1] for c in camadas)
    p = plano(N, Mx + Hy * z, My + Hx * z, az, bz)
    pico, parte = (p[0], p[1]) if p else (math.inf, 0.0)
    return dict(z=z, a=az, b=bz, pico=pico, terra=terra, peso=peso,
                sigma=pico + terra + peso, parte=parte)


def pilha(*h, gama_brita=20.0, t=0.5):
    """Lastro de 0,05 m a 24 e britas."""
    return [(0.05, 24.0, t), *((x, gama_brita, t) for x in h)]


def cunha(lado, alfa=60.0, a=2.0, b=3.0, hs=1.0, gamma=GAMA):
    """(W, x, y) do prisma de um lado, por quadratura no triângulo da seção."""
    em_x, sinal = lado[1] == "x", 1 if lado[0] == "+" else -1
    dim, face = (a, b) if em_x else (b, a)
    p = hs / math.tan(math.radians(alfa))
    S, Z, P = pontos_do_poligono(
        [(dim / 2, 0.0), (dim / 2 + p, hs), (dim / 2, hs)], 8)
    W = gamma * face * float(P.sum())
    d = float((S * P).sum() / P.sum())
    return W, sinal * d if em_x else 0.0, 0.0 if em_x else sinal * d


def com_cunha(carga, lados, **kw):
    N, Mx, My, Hx, Hy = (*carga, *[0.0] * (5 - len(carga)))
    for lado in lados:
        W, x, y = cunha(lado, **kw)
        N, Mx, My = N + W, Mx + W * y, My + W * x
    return (N, Mx, My, Hx, Hy)


def tombamento(N, M, L, pesos, divisor=1.2):
    """pesos = [(W, x)]. Momentos em torno de cada aresta, x = ±L/2."""
    if N <= 0:
        return 0.0
    fator = math.inf
    for aresta in (+L / 2, -L / 2):
        fora = math.copysign(1.0, aresta)
        momentos = [abs(aresta) * N, -max(0.0, fora * M)]       # + resiste, − tomba
        for W, x in pesos:
            braco = fora * (aresta - x)
            momentos.append(W * braco / divisor if braco > 0 else W * braco)
        tomba = -sum(m for m in momentos if m < 0)
        if tomba > 1e-6:
            fator = min(fator, sum(m for m in momentos if m > 0) / tomba)
    return fator


def estado_na_base(carga, a=2.0, b=3.0, adm=300.0):
    """(σmáx, limite, % comprimida pelo critério da sapata)."""
    N, Mx, My = carga[:3]
    ex, ey = abs(My) / N, abs(Mx) / N
    if 6 * ex / a + 6 * ey / b <= 1 + 1e-9:
        return N / (a * b) * (1 + 6 * ex / a + 6 * ey / b), adm, 100.0
    if 6 * ey / b < 1e-6:
        area = 3 * (a / 2 - ex) * b
    elif 6 * ex / a < 1e-6:
        area = 3 * (b / 2 - ey) * a
    else:
        area = (a - 2 * ex) * (b - 2 * ey)
    p = plano(N, Mx, My, a, b)
    return (p[0] if p else math.inf), 1.2 * adm, 100 * area / (a * b)


def minima(carga, natural, ate=4.0, sigma_v0=lambda z: 0.0):
    """Primeira espessura da brita, a 1 cm, e a arredondada a 5 cm conferida."""
    def ok(cm):
        r = no_plano(carga, pilha(cm / 100))
        return (r["sigma"] - sigma_v0(r["z"]) <= natural * (1 + 1e-9)
                and r["parte"] >= 2 / 3)
    ultimo = round((ate - 0.05) * 100)
    for cm in range(ultimo + 1):
        if ok(cm) and 5 * math.ceil(cm / 5) <= ultimo and ok(5 * math.ceil(cm / 5)):
            return cm / 100, 5 * math.ceil(cm / 5) / 100
    return None, None


# --------------------------------------------------------------------------- #
#  Montagem da sapata e da entrada
# --------------------------------------------------------------------------- #
_PRONTAS = {}


def sapata(*na_base, a=2.0, b=3.0, adm=300.0, peso_zero=True, **solo):
    """Cada carga (N, Mx, My, Hx, Hy) é a total na base."""
    chave = (na_base, a, b, adm, peso_zero, tuple(sorted(solo.items())))
    if chave not in _PRONTAS:
        combs = [Combinacao("ELU", TipoCombinacao.ELU, Esforcos(N=900.0))]
        for i, c in enumerate(na_base, 1):
            N, Mx, My, Hx, Hy = (*c, *[0.0] * (5 - len(c)))
            combs.append(Combinacao(f"S{i}", TipoCombinacao.ELS_RARA, Esforcos(
                N, Mx - Hy * H, My - Hx * H, Hx, Hy)))
        s = Sapata(Pilar(a - 1.2, b - 1.2), Solo(sigma_adm=adm, hf=1.5, **solo),
                   Concreto(30.0), Aco(500.0), combs, 0.05, OpcoesProjeto(
                       geometria_imposta=GeometriaImposta(a, b, H, H),
                       verificar_recalque=False))
        if peso_zero:
            s._peso_proprio = lambda *_: 0.0
        _PRONTAS[chave] = (s, s.dimensionar())
    return _PRONTAS[chave]


def entrada(*h, natural=400.0, camada=400.0, **outros):
    lastro = replace(mel.LASTRO_PADRAO, sigma_adm=outros.pop("lastro", 2000.0))
    britas = tuple(mel.CamadaMelhoramento("brita", x, 20.0, camada) for x in h)
    return mel.EntradaMelhoramento(**{
        "usar_camadas": True, "camadas": (lastro, *britas),
        "sigma_adm_natural": natural, "tipo_da_sigma": "TOTAL", "espaco_livre": True,
        "sigma_considera_agua": True, **outros})


def so_cunha(lado, alfa=60.0, **outros):
    return mel.EntradaMelhoramento(cunha=lado, angulo_da_cunha=alfa, **outros)


def calc(carga, ent, **kw):
    return mel.calcular(*sapata(carga, **kw), ent)


def sigmas(r):
    return [t.pior.sigma for t in r.topos]


def tres(carga, h, t=0.5):
    """σ_z do oráculo no topo do lastro, da brita e do solo natural."""
    p = pilha(*h, t=t)
    return [no_plano(carga, p[:i])["sigma"] for i in (0, 1, len(p))]


def confere(obtido, oraculo, escrito):
    assert oraculo == pytest.approx(escrito, abs=TOL), "ruleset contra o oráculo"
    assert obtido == pytest.approx(oraculo, abs=1e-6), "núcleo contra o oráculo"


C1, C2 = (900.0,), (600.0, 0.0, 150.0, 60.0)
C3 = (600.0, 120.0, 240.0, 30.0, -20.0)
C4 = (600.0, 240.0, 120.0, -20.0, 30.0)
C8 = (600.0, 0.0, 150.0)


# --------------------------------------------------------------------------- #
#  C1 a C5: tensões
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("carga, h, escrito", [
    (C1, 0.85, (150.0, 146.2, 110.5)),
    (C2, 0.95, (175.0, 169.9, 118.7)),
    (C3, 0.95, (270.8, 257.7, 141.3))], ids=["C1", "C2", "C3"])
def test_c1_c2_c3_tensao_nos_tres_planos(carga, h, escrito):
    r = calc(carga, entrada(h))
    confere(sigmas(r), tres(carga, [h]), escrito)
    for i, t in enumerate(r.topos):
        o = no_plano(carga, pilha(h)[:(0, 1, 2)[i]])
        assert (t.a_z, t.b_z, t.pior.parte_comprimida) == pytest.approx(
            (o["a"], o["b"], o["parte"]), abs=1e-7)


def test_c1_parcelas_e_c2_variantes():
    o = no_plano(C1, pilha(0.85))
    assert (o["pico"], o["terra"], o["peso"]) == pytest.approx((79.6, 12.7, 18.2),
                                                               abs=TOL)
    o = no_plano(C2, pilha(0.95))
    assert (o["pico"], o["terra"], o["peso"]) == pytest.approx((85.0, 13.5, 20.2),
                                                               abs=TOL)
    # "Brita a 1H:1V": só a brita; o lastro segue em 1H:2V, como manda o "salvo
    # indicação". Com o lastro também a 1H:1V o número seria 84,85.
    ent = entrada(0.95, espalhamento=mel.ESPALHA_POR_CAMADA)
    lastro, brita = ent.camadas
    ent = replace(ent, camadas=(replace(lastro, angulo=math.degrees(math.atan(0.5))),
                                replace(brita, angulo=45.0)))
    mista = [(0.05, 24.0, 0.5), (0.95, 20.0, 1.0)]
    confere(sigmas(calc(C2, ent))[-1], no_plano(C2, mista)["sigma"], 85.9)
    r = calc(C2, entrada(0.95, espalhamento=mel.ESPALHA_1H_1V))
    assert sigmas(r)[-1] == pytest.approx(
        no_plano(C2, pilha(0.95, t=1.0))["sigma"], abs=1e-6)
    r = calc(C2, entrada(0.50, 0.45))
    confere(sigmas(r)[-1], no_plano(C2, pilha(0.50, 0.45))["sigma"], 118.7)


def test_c3_parte_comprimida_area_efetiva_e_veredito():
    r = calc(C3, entrada(0.95))
    assert [t.pior.parte_comprimida for t in r.topos] == pytest.approx(
        [0.872, 0.883, 0.987], abs=6e-4)
    assert estado_na_base(C3)[2] == pytest.approx(52.0, abs=0.6)
    assert r.veredito == mel.NAO_ATENDE
    assert [f.chave for f in r.falhas] == ["sapata"]


def test_c4_troca_de_eixos():
    r = calc(C4, entrada(0.95), a=3.0, b=2.0)
    oraculo = [no_plano(C4, pilha(0.95)[:i], a=3.0, b=2.0)["sigma"] for i in (0, 1, 2)]
    confere(sigmas(r), oraculo, (270.8, 257.7, 141.3))


def test_c5_solo_no_lugar_da_sapata():
    o = no_plano((162.0,), pilha(0.95))
    assert o["pico"] + o["terra"] == pytest.approx(GAMA * 1.5)
    confere(sigmas(calc((162.0,), entrada(0.95)))[-1], o["sigma"], 47.2)


# --------------------------------------------------------------------------- #
#  C6, C7 e C17: espessura mínima e volumes
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("carga, natural, escrito", [
    (C1, 110.0, (0.88, 0.90)), (C1, 120.0, (0.50, 0.50)), (C1, 100.0, (None, None)),
    (C2, 110.0, (1.63, 1.65))], ids=["110", "120", "100", "C2-110"])
def test_c6_espessura_minima(carga, natural, escrito):
    s, res = sapata(carga)
    e = mel.espessura_minima(s, res, entrada(None, natural=natural))
    assert minima(carga, natural) == escrito
    assert (e.bruta, e.arredondada, e.ate) == (*escrito, 4.0)
    if escrito[1]:
        assert e.sigma == pytest.approx(
            no_plano(carga, pilha(escrito[1]))["sigma"], abs=1e-6)
    if (carga, natural) == (C1, 110.0):
        assert e.sigma == pytest.approx(109.5, abs=TOL)


@pytest.mark.parametrize("retirado, natural, escrito", [
    (18.0, 80.0, (0.56, 0.60)), (18.0, 100.0, (0.23, 0.25)),
    (15.0, 80.0, (None, 0.60)), (15.0, 100.0, (0.24, 0.25))])
def test_c17_espessura_minima_em_acrescimo(retirado, natural, escrito):
    def v0(z):
        return GAMA * 1.5 + retirado * z
    s, res = sapata(C1)
    e = mel.espessura_minima(s, res, entrada(
        None, natural=natural, tipo_da_sigma="ACRESCIMO", gamma_retirado=retirado))
    bruta, redonda = minima(C1, natural, sigma_v0=v0)
    assert (e.bruta, e.arredondada) == (bruta, redonda)
    assert redonda == escrito[1] and escrito[0] in (None, bruta)
    o = no_plano(C1, pilha(redonda))
    assert e.sigma == pytest.approx(o["sigma"] - v0(o["z"]), abs=1e-6)
    if retirado == 18.0:
        assert e.sigma == pytest.approx(77.8 if natural == 80.0 else 98.0, abs=TOL)


@pytest.mark.parametrize("natural", [80.0, 100.0])
def test_c17_em_total_nao_ha_solucao(natural):
    s, res = sapata(C1)
    e = mel.espessura_minima(s, res, entrada(None, natural=natural))
    assert minima(C1, natural) == (None, None) and e.motivo == "nenhuma"


def test_c7_folga_e_volumes_por_soma_de_prismas():
    r = calc(C1, entrada(0.90))
    x = r.escavacao
    folga = 0.05 * 0.5 + 0.90 * 0.5
    proposta = math.ceil(folga / 0.05 - 1e-9) * 0.05
    area = (2 + 2 * proposta) * (3 + 2 * proposta)
    assert (x.folga_minima, x.folga_proposta) == pytest.approx((folga, proposta))
    assert (x.lado_x, x.lado_y) == pytest.approx((3.0, 4.0))
    assert x.abaixo_da_base == pytest.approx(area * 0.95) == pytest.approx(11.40)
    assert x.acima_da_base == pytest.approx(area * 1.5) == pytest.approx(18.00)
    assert [c.volume for c in r.camadas] == pytest.approx([area * 0.05, area * 0.90])


# --------------------------------------------------------------------------- #
#  C8 a C12, C20 e C21: cunha
# --------------------------------------------------------------------------- #
def test_prisma_da_cunha():
    lado, = calc(C8, so_cunha("+x")).cunha.lados
    W, d, _ = cunha("+x")
    assert (W / GAMA, W, d, W * d) == pytest.approx((0.866, 15.59, 1.192, 18.59),
                                                    abs=6e-3)
    assert lado.p == pytest.approx(0.577, abs=6e-4)
    assert (lado.W, lado.d, lado.dMy, lado.dMx) == pytest.approx((W, d, W * d, 0.0))


@pytest.mark.parametrize("opcao, lados, com, vale", [
    ("+x", ["+x"], 186.9, 186.9), ("-x", ["-x"], 168.3, 175.0),
    ("x", ["+x", "-x"], 180.2, 180.2)], ids=["+x", "-x", "x"])
def test_c8_pressao_na_base(opcao, lados, com, vale):
    b = calc(C8, so_cunha(opcao)).cunha.pior_pico
    sem_o = estado_na_base(C8)[0]
    com_o = estado_na_base(com_cunha(C8, lados))[0]
    confere((b.valor_sem, b.valor_com), (sem_o, com_o), (175.0, com))
    assert b.valor == pytest.approx(vale, abs=TOL)


@pytest.mark.parametrize("opcao, lados, com, decide", [
    ("+x", ["+x"], 3.92, 3.92), ("-x", ["-x"], 4.19, 4.00),
    ("x", ["+x", "-x"], 4.11, 4.00)], ids=["+x", "-x", "x"])
def test_c9_tombamento(opcao, lados, com, decide):
    f = calc(C8, so_cunha(opcao)).cunha.piores_fatores[0]
    pesos = [cunha(x)[:2] for x in lados]
    o = tombamento(600.0, 150.0, 2.0, pesos)
    assert (tombamento(600.0, 150.0, 2.0, []), o) == pytest.approx((4.0, com), abs=5e-3)
    assert (f.sem, f.com) == pytest.approx((4.0, o))
    assert f.valor == pytest.approx(decide, abs=5e-3)


def test_c10_quase_minimo_nao_arredonda():
    f = calc((600.0, 0.0, 420.0), so_cunha("-x")).cunha.piores_fatores[0]
    o = tombamento(600.0, 420.0, 2.0, [cunha("-x")[:2]])
    assert o == pytest.approx(1.496, abs=5e-4) and f.sem == pytest.approx(600 / 420)
    assert f.com == pytest.approx(o) and f.valor < 1.5 and not f.ok


@pytest.mark.parametrize("opcao, n, escrito", [("+x", 1, 1.487), ("x", 2, 1.519)])
def test_c11_deslizamento(opcao, n, escrito):
    carga = (600.0, 0.0, 0.0, 150.0, 0.0)
    f = calc(carga, so_cunha(opcao), phi=30.0).cunha.piores_fatores[2]
    sem = 600 * math.tan(math.radians(20)) / 150
    com = (600 + n * cunha("+x")[0] / 1.2) * math.tan(math.radians(20)) / 150
    assert (f.sem, f.com) == pytest.approx((sem, com))
    assert (sem, com) == pytest.approx((1.456, escrito), abs=5e-4)
    assert not f.ok                                     # por padrão decide o menor
    r = calc(carga, so_cunha(opcao, contar_cunha=True, declaracoes_da_cunha=TODAS),
             phi=30.0)
    assert r.cunha.piores_fatores[2].ok == (n == 2)


def test_deslizamento_com_coesao():
    carga = (600.0, 0.0, 0.0, 90.0, 120.0)
    f = calc(carga, so_cunha("y"), phi=30.0, coesao=5.0).cunha.piores_fatores[2]
    t = math.tan(math.radians(20))
    W = cunha("+y")[0]
    assert (f.sem, f.com) == pytest.approx(
        ((600 * t + 5 * 6) / 150, ((600 + 2 * W / 1.2) * t + 30) / 150))


@pytest.mark.parametrize("carga, lado, a, b", [
    ((600.0, 0.0, -150.0), "-x", 2.0, 3.0), ((600.0, 150.0, 0.0), "+y", 3.0, 2.0),
    ((600.0, -150.0, 0.0), "-y", 3.0, 2.0)], ids=["-x", "+y", "-y"])
def test_c12_espelho(carga, lado, a, b):
    ref = calc(C8, so_cunha("+x")).cunha
    c = calc(carga, so_cunha(lado), a=a, b=b).cunha
    assert c.pior_pico.valor == pytest.approx(ref.pior_pico.valor)
    i = 0 if lado[1] == "x" else 1
    assert c.piores_fatores[i].com == pytest.approx(ref.piores_fatores[0].com)


@pytest.mark.parametrize("opcao, M, escrito", [
    ("+x", 0.0, 6.67), ("+x", 1e-5, 6.67), ("+x", -1e-5, 6.67), ("+x", 5.0, 4.29),
    ("+x", -5.0, 6.67), ("+x", -12.0, 6.67), ("x", 0.0, 12.5)])
def test_c20_duas_arestas(opcao, M, escrito):
    f = calc((60.0, 0.0, M), so_cunha(opcao, 45.0)).cunha.piores_fatores[0]
    lados = ["+x", "-x"] if opcao == "x" else [opcao]
    o = tombamento(60.0, M, 2.0, [cunha(x, 45.0)[:2] for x in lados])
    assert o == pytest.approx(escrito, abs=2e-2 if escrito == 12.5 else 5e-3)
    assert f.com == pytest.approx(o, rel=1e-6)


def test_c20_geometria_e_sem_momento():
    W, x, _ = cunha("+x", 45.0)
    assert (W, 1.0 - x) == pytest.approx((27.0, -1.0 / 3.0))
    assert math.isinf(calc((60.0,), so_cunha("+x", 45.0)).cunha.piores_fatores[0].sem)
    assert tombamento(60.0, -5.0, 2.0, []) == pytest.approx(12.0)


def test_c21_cunha_perpendicular_ao_giro():
    f = calc((600.0, 150.0, 0.0), so_cunha("+x")).cunha.piores_fatores[1]
    o = tombamento(600.0, 150.0, 3.0, [(cunha("+x")[0], 0.0)])
    assert o == pytest.approx(6.13, abs=5e-3)
    assert (f.sem, f.com) == pytest.approx((6.0, o))


# --------------------------------------------------------------------------- #
#  C13 a C16, C18 e C19: veredito
# --------------------------------------------------------------------------- #
def test_c13_a_sapata_nao_muda():
    s, res = sapata(C3, peso_zero=False)
    antes = copy.deepcopy(res)
    combs = copy.deepcopy(s.combs_els)
    ent = entrada(0.95, cunha="x", angulo_da_cunha=60.0, contar_cunha=True,
                  declaracoes_da_cunha=TODAS)
    mel.calcular(s, res, ent)
    mel.espessura_minima(s, res, ent)
    assert res == antes and s.combs_els == combs
    assert (s.a, s.b, s.h, s.h0) == (2.0, 3.0, H, H)


def test_c13_nenhum_modulo_do_calculo_importa_o_melhoramento():
    nucleo = Path(mel.__file__).parent
    for arquivo in nucleo.parent.rglob("*.py"):
        if arquivo.name in ("melhoramento.py", "__init__.py"):
            continue
        for no in ast.walk(ast.parse(arquivo.read_text(encoding="utf-8"))):
            if isinstance(no, (ast.Import, ast.ImportFrom)):
                nomes = [getattr(no, "module", "") or "", *(a.name for a in no.names)]
                assert not any("melhoramento" in n for n in nomes), arquivo


@pytest.mark.parametrize("contar", [False, True])
def test_c14_sapata_reprovada_continua_reprovada(contar):
    r = calc(C3, entrada(0.95, cunha="x", angulo_da_cunha=60.0, contar_cunha=contar,
                         declaracoes_da_cunha=TODAS))
    assert not r.base.aprovada and r.veredito == mel.NAO_ATENDE
    assert r.falhas[0].chave == "sapata"


def test_c15_camada_sem_sigma():
    r = calc(C1, entrada(0.85, camada=None))
    assert r.veredito == mel.NAO_VERIFICADO
    r = calc(C1, entrada(0.85, camada=None, natural=100.0))
    assert r.veredito == mel.NAO_ATENDE


@pytest.mark.parametrize("retirado, escrito", [
    (18.0, (123.0, 118.3, 67.3)), (15.0, (None, None, 70.0))])
def test_c16_acrescimo(retirado, escrito):
    r = calc(C1, entrada(0.85, tipo_da_sigma="ACRESCIMO", gamma_retirado=retirado))
    oraculo = [s - (GAMA * 1.5 + retirado * z)
               for s, z in zip(tres(C1, [0.85]), (0.0, 0.05, 0.90))]
    obtido = [t.pior.comparada for t in r.topos]
    assert obtido == pytest.approx(oraculo, abs=1e-6)
    for o, certo in zip(oraculo, escrito):
        assert certo is None or o == pytest.approx(certo, abs=TOL)


def test_c18_sem_dizer_o_que_a_sigma_inclui():
    r = calc(C1, entrada(0.85, natural=10.0, camada=10.0, lastro=10.0,
                         tipo_da_sigma=""))
    assert r.veredito == mel.NAO_VERIFICADO and r.falhas == ()
    assert sigmas(r) == pytest.approx(tres(C1, [0.85]))


def test_c19_espaco_livre_e_agua():
    assert calc(C1, entrada(0.85, espaco_livre=False)).veredito == mel.NAO_ATENDE
    for resposta in (False, None):
        r = calc(C1, entrada(0.85, sigma_considera_agua=resposta))
        assert r.veredito == mel.NAO_VERIFICADO


# --------------------------------------------------------------------------- #
#  Comparação externa: Cintra, Aoki e Albiero (2011), propagação 1:2, centrada
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("B, z, sigma, livro", [
    (3.0, 4.0, 2220.0, 410.0), (3.0, 4.0, 1970.0, 360.0),
    (2.0, 2.0, 960.0, 240.0), (3.0, 2.0, 920.0, 330.0)],
    ids=["ex6a-p59", "ex6b-p60", "cap4-B2-p124", "cap4-B3-p125"])
def test_cintra_propagacao(B, z, sigma, livro):
    base = mel.DadosDaBase(B, B, 0.5, 0.5, 1.5, GAMA, 300.0, 1.2, True, ())
    pico = mel.tensao_sob_as_camadas(
        base, (sigma * B * B, 0.0, 0.0, 0.0, 0.0), [(z, 20.0, 0.5)])[0]
    assert pico == pytest.approx(sigma * B * B / (B + z) ** 2)
    assert pico == pytest.approx(livro, abs=5.0)      # o livro fecha em 0,01 MPa


# --------------------------------------------------------------------------- #
#  Por outro caminho, em casos sorteados
# --------------------------------------------------------------------------- #
def sorteio(semente, n):
    g = random.Random(semente)
    for _ in range(n):
        N = g.uniform(300, 1500)
        a, b = g.choice([1.8, 2.0, 2.4, 3.0]), g.choice([2.0, 2.5, 3.0])
        yield g, a, b, (N, g.uniform(-0.3, 0.3) * N * b / 2,
                        g.uniform(-0.3, 0.3) * N * a / 2,
                        g.uniform(-80, 80), g.uniform(-80, 80))


def test_tensao_contra_o_oraculo_e_equilibrio():
    partidos = 0
    for g, a, b, carga in sorteio(1, 150):
        camadas = [(g.uniform(0.05, 1.0), g.uniform(10, 30), g.uniform(0.0, 1.0))
                   for _ in range(g.randint(0, 3))]
        base = mel.DadosDaBase(a, b, 0.5, 0.5, 1.5, GAMA, 300.0, 1.2, True, ())
        pico, terra, peso, sigma, parte = mel.tensao_sob_as_camadas(base, carga, camadas)
        o = no_plano(carga, camadas, a=a, b=b)
        if math.isinf(o["pico"]):
            assert math.isinf(sigma)
            continue
        assert (pico, terra, peso, sigma, parte) == pytest.approx(
            tuple(o[k] for k in ("pico", "terra", "peso", "sigma", "parte")), rel=1e-6)
        N, Mx, My, Hx, Hy = carga
        Mxz, Myz = Mx + Hy * o["z"], My + Hx * o["z"]
        _, fr, c, regiao = plano(N, Mxz, Myz, o["a"], o["b"])
        partidos += fr < 0.999
        X, Y, W = pontos_do_poligono(regiao, 6)
        p = c[0] + c[1] * X + c[2] * Y
        assert p.min() >= -1e-6 * pico
        assert ((p * W).sum(), (p * Y * W).sum(), (p * X * W).sum()) == pytest.approx(
            (N, Mxz, Myz), rel=1e-7, abs=1e-6)
    assert partidos > 20, "o sorteio tem de passar pela base parcialmente comprimida"


def test_calculo_completo_com_varias_combinacoes_e_cunha():
    for g, a, b, carga in sorteio(2, 12):
        outra = (carga[0] * 0.7, -carga[1], carga[2] * 0.5, -carga[3], carga[4])
        h = (g.uniform(0.2, 0.8), g.uniform(0.2, 0.8))
        opcao = g.choice(["NENHUMA", "+x", "-x", "+y", "-y", "x", "y"])
        lados = {"NENHUMA": [], "x": ["+x", "-x"], "y": ["+y", "-y"]}.get(opcao, [opcao])
        ent = entrada(*h, cunha=opcao, angulo_da_cunha=60.0)
        r = mel.calcular(*sapata(carga, outra, a=a, b=b, adm=2000.0), ent)
        casos = [c for base in (carga, outra)
                 for c in ([base, com_cunha(base, lados, a=a, b=b)] if lados
                           else [base])]
        p = pilha(*h)
        for i, topo in enumerate(r.topos):
            os_ = [no_plano(c, p[:i], a=a, b=b)["sigma"] for c in casos]
            assert [t.sigma for t in topo.tensoes] == pytest.approx(os_, rel=1e-6)
            reprovadas = [t for t in topo.tensoes if t.situacao == mel.NAO_ATENDE]
            alvo = (max(t.sigma for t in reprovadas) if reprovadas else max(os_))
            assert topo.pior.sigma == pytest.approx(alvo, rel=1e-6)
        if lados:
            for chave, i, L in (("tombamento_x", 2, a), ("tombamento_y", 1, b)):
                for base, f in zip((carga, outra), [f for f in r.cunha.fatores
                                                    if f.verificacao == chave]):
                    pesos = [(W, x if i == 2 else y) for W, x, y in
                             (cunha(s, a=a, b=b) for s in lados)]
                    assert f.com == pytest.approx(tombamento(base[0], base[i], L, pesos))
        if not r.base.aprovada:
            assert r.veredito == mel.NAO_ATENDE


def test_fator_um_com_a_cunha_implica_resultante_dentro_da_base():
    g = random.Random(3)
    for _ in range(3000):
        L, N = g.uniform(1, 4), g.uniform(5, 500)
        M = g.uniform(-1, 1) * N * L
        pesos = [(g.uniform(1, 80), g.uniform(-1, 1) * L) for _ in range(2)]
        f = mel.tombamento_com_cunha(N, M, L, pesos, 1.0)
        assert f == pytest.approx(tombamento(N, M, L, pesos, 1.0))
        if f >= 1.0:
            total = N + sum(W for W, _ in pesos)
            assert abs(M + sum(W * x for W, x in pesos)) <= total * L / 2 * (1 + 1e-9)


def test_boussinesq_de_comparacao():
    r = calc(C1, entrada(0.85))
    q = 900 / 6 - GAMA * 1.5
    X, Y, W = pontos_do_poligono(retangulo(2.0, 3.0), 60)
    ds = boussinesq((X, Y, W), lambda x, y: q + 0 * x, 0.0, 0.0, 0.90)
    peso = 0.05 * 24 + 0.85 * 20
    assert r.comparacoes.boussinesq == pytest.approx(ds + GAMA * 1.5 + peso, rel=1e-5)
    assert r.comparacoes.boussinesq == pytest.approx(145.4, abs=TOL)
    assert r.comparacoes.carga_centrada == pytest.approx(sigmas(r)[-1])


# --------------------------------------------------------------------------- #
#  Física
# --------------------------------------------------------------------------- #
BASE = mel.DadosDaBase(2.0, 3.0, 0.5, 0.5, 1.5, GAMA, 300.0, 1.2, True, ())


def sob(carga, camadas, base=BASE):
    return mel.tensao_sob_as_camadas(base, carga, camadas)


def test_espelho_e_giro():
    for g, a, b, (N, Mx, My, Hx, Hy) in sorteio(4, 100):
        cam = [(g.uniform(0.05, 1.0), 20.0, g.uniform(0, 1))]
        base = BASE._replace(a=a, b=b)
        ref = sob((N, Mx, My, Hx, Hy), cam, base)
        for carga, outra in (((N, Mx, -My, -Hx, Hy), base),
                             ((N, -Mx, My, Hx, -Hy), base),
                             ((N, My, Mx, Hy, Hx), base._replace(a=b, b=a)),
                             ((N, My, -Mx, -Hy, Hx), base._replace(a=b, b=a))):
            assert sob(carga, cam, outra) == pytest.approx(ref, rel=1e-6)


@pytest.mark.parametrize("carga", [C1, C8, (600.0, 0.0, 300.0), C3],
                         ids=["centrada", "nucleo", "levantada", "duas"])
def test_espessura_zero_devolve_a_sapata(carga):
    s, res = sapata(carga)
    cheia = (*carga, *[0.0] * (5 - len(carga)))
    pico, terra, peso, sigma, _ = sob(cheia, [(1e-9, 20.0, 0.5)])
    assert sigma == pytest.approx(res.tensoes[0].sigma_max, rel=1e-6)
    assert (terra, peso) == pytest.approx((0.0, 0.0), abs=1e-6)


def test_monotonia():
    ant = math.inf
    for i in range(0, 301):                         # sem H o pico só cai com h
        pico = sob((600.0, 90.0, 240.0, 0.0, 0.0), [(i / 100, 20.0, 0.5)])[0]
        assert pico <= ant * (1 + 1e-12)
        ant = pico
    for carga in ((600.0, 90.0, 240.0, 30.0, -20.0), C3):     # linear na carga
        p1 = sob(carga, [(0.8, 20.0, 0.5)])[0]
        p2 = sob(tuple(1.7 * x for x in carga), [(0.8, 20.0, 0.5)])[0]
        assert p2 == pytest.approx(1.7 * p1, rel=1e-9)
    s, res = sapata(C1)
    minimas = [mel.espessura_minima(s, res, entrada(None, natural=n)).bruta
               for n in (108.0, 115.0, 125.0, 140.0)]
    assert minimas == sorted(minimas, reverse=True)


def test_pico_com_momento_fixo_pode_cair_quando_N_sobe():
    """Propriedade da base levantada (e > L/4), e não defeito: documenta por que a
    monotonia na carga se cobra com N, M e H juntos."""
    cam = [(0.0, 20.0, 0.5)]
    assert sob((500.0, 0.0, 300.0, 0.0, 0.0), cam)[0] > \
        sob((600.0, 0.0, 300.0, 0.0, 0.0), cam)[0]


def test_semelhanca_dimensional():
    k = 2.5                     # comprimentos ×k, forças ×k³, momentos ×k⁴, γ igual
    for g, a, b, (N, Mx, My, Hx, Hy) in sorteio(5, 40):
        cam = [(g.uniform(0.05, 1.0), 20.0, 0.5)]
        base = BASE._replace(a=a, b=b)
        r1 = sob((N, Mx, My, Hx, Hy), cam, base)
        r2 = sob((N * k**3, Mx * k**4, My * k**4, Hx * k**3, Hy * k**3),
                 [(cam[0][0] * k, 20.0, 0.5)],
                 base._replace(a=a * k, b=b * k, hf=1.5 * k))
        assert r2[:4] == pytest.approx(tuple(k * x for x in r1[:4]), rel=1e-6)
        assert r2[4] == pytest.approx(r1[4], rel=1e-6)


def test_com_peso_proprio_real_as_camadas_usam_o_N_da_sapata():
    s, res = sapata(C1, peso_zero=False)
    N = res.tensoes[0].N_total
    assert N > 900.0
    r = mel.calcular(s, res, entrada(0.85))
    confere_n = [no_plano((N,), pilha(0.85)[:i])["sigma"] for i in (0, 1, 2)]
    assert sigmas(r) == pytest.approx(confere_n)


# --------------------------------------------------------------------------- #
#  Contorno, recusas e memorial
# --------------------------------------------------------------------------- #
def test_nenhum_um_e_dois_lados():
    carga = (600.0, 90.0, 150.0, 30.0, -20.0)
    base = estado_na_base(carga)
    um = calc(carga, so_cunha("+y")).cunha
    dois = calc(carga, so_cunha("y")).cunha
    W = cunha("+y")[0]
    assert (um.W, dois.W, dois.dMx, dois.dMy) == pytest.approx((W, 2 * W, 0.0, 0.0),
                                                               abs=1e-9)
    for c, lados in ((um, ["+y"]), (dois, ["+y", "-y"])):
        assert c.pior_pico.valor_sem == pytest.approx(base[0])
        o = estado_na_base(com_cunha(carga, lados))
        assert c.pior_pico.valor_com == pytest.approx(o[0])
        assert c.pior_area.valor_com == pytest.approx(o[2])
    with pytest.raises(mel.EntradaInvalida):
        calc(carga, mel.EntradaMelhoramento())


@pytest.mark.parametrize("N", [-200.0, 0.0])
def test_sem_compressao_reprova_e_a_cunha_nao_segura(N):
    r = calc((N,), entrada(0.85, cunha="x", angulo_da_cunha=60.0, contar_cunha=True,
                           declaracoes_da_cunha=TODAS))
    assert r.veredito == mel.NAO_ATENDE
    assert all(f.com == 0.0 for f in r.cunha.fatores
               if f.verificacao.startswith("tombamento"))


def test_folga_menor_que_a_minima():
    assert calc(C1, entrada(0.90, folga=0.474)).veredito == mel.NAO_ATENDE
    assert calc(C1, entrada(0.90, folga=0.475)).veredito == mel.ATENDE_COM_ESCOLHAS


def test_contar_a_cunha_exige_as_cinco_declaracoes():
    for falta in TODAS:
        c = calc(C8, so_cunha("-x", contar_cunha=True,
                              declaracoes_da_cunha=TODAS - {falta})).cunha
        assert not c.conta and c.declaracoes_que_faltam == (falta,)
        assert c.piores_fatores[0].valor == pytest.approx(4.0)


@pytest.mark.parametrize("ent", [
    entrada(0.0), entrada(-0.1), entrada(math.nan), entrada(None),
    entrada(0.5, natural=0.0), entrada(0.5, camada=math.inf),
    entrada(0.5, folga=-0.01), entrada(0.5, tipo_da_sigma="ACRESCIMO"),
    entrada(0.5, espalhamento="ANGULO", angulo=45.01),
    so_cunha("+x", 44.99), so_cunha("+x", 90.0), so_cunha("+x", None)])
def test_recusas(ent):
    with pytest.raises(mel.EntradaInvalida):
        calc(C1, ent)


def test_memorial_repete_as_contas():
    r = calc(C1, entrada(0.85, cunha="+x", angulo_da_cunha=60.0))
    texto = mel.memorial(r)
    o = no_plano(com_cunha(C1, ["+x"]), pilha(0.85))
    assert f"{o['sigma']:.1f}".replace(".", ",") + " kPa" in texto
    for trecho in ("0,866 m³", "15,59 kN", "1,192 m", "18,59 kN·m", mel.FAIXA,
                   "recalque, ruptura do conjunto"):
        assert trecho in texto
