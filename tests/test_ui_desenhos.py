"""Modelo 3D, cortes e fundo branco dos desenhos (`ui.completo`)."""
from __future__ import annotations

import math
import tkinter as tk

import pytest

pytest.importorskip("tkinter")

from ui.completo import peca as geo
from ui.completo.papel import fundo_branco

MODELO = {
    "a": 2.0, "b": 1.6, "h": 0.6, "h0": 0.25, "at": 0.4, "bt": 0.5,
    "ap": 0.3, "bp": 0.4, "hf": 1.5, "cobrimento": 0.05, "nivel_agua": 2.0,
    "phi_arranque_mm": 16.0,
    "camadas": [
        {"nome": "Areia 1", "tipo": "granular", "z_topo": 0.0, "z_base": 1.0},
        {"nome": "Areia 2", "tipo": "granular", "z_topo": 1.0, "z_base": 9.0}],
    "armaduras": [
        {"direcao": "X", "n": 9, "phi_mm": 12.5, "gancho": 0.16,
         "espacamento": 0.18},
        {"direcao": "Y", "n": 11, "phi_mm": 10.0, "gancho": 0.12,
         "espacamento": 0.19}]}


@pytest.fixture
def app():
    from ui.completo.app import AppSapataCompleto
    try:
        janela = AppSapataCompleto()
    except tk.TclError:
        pytest.skip("sem display")
    janela._carregar_exemplo()
    janela._calcular()
    janela.update()
    yield janela
    janela.destroy()


def _area(pol, u, v) -> float:
    return abs(sum(p[u] * q[v] - q[u] * p[v]
                   for p, q in zip(pol, (*pol[1:], pol[0])))) / 2


# ------------------------------------------------------------------- geometria
def test_secoes_tem_a_area_do_solido():
    p = geo.Peca(MODELO)
    aba, tronco = p.concreto
    assert _area(geo.secao(aba, 1, 0.3), 0, 2) == pytest.approx(2.0 * 0.25)
    # No eixo, a seção do tronco é o trapézio a -> at, com altura h - h0.
    assert _area(geo.secao(tronco, 1, 0.0), 0, 2) == pytest.approx(
        (2.0 + 0.4) / 2 * 0.35)
    assert geo.secao(p.pilar, 1, 0.3) == []      # o plano passa fora do pilar


def test_corte_separa_o_solido_em_dois_pedacos_fechados():
    bloco = geo.tronco(2.0, 1.6, -1.5, 2.0, 1.6, -1.25, "#cccccc")

    def volume(s) -> float:
        c = s.centro
        return sum(abs(sum(geo.normal(f, c)[i] * (f[0][i] - c[i])
                           for i in range(3))) * _area3(f) / 3 for f in s.faces)

    def _area3(f) -> float:
        n = geo.normal(f, bloco.centro)
        e = max(range(3), key=lambda i: abs(n[i]))
        return _area(f, *(i for i in range(3) if i != e)) / abs(n[e])

    a, b = (geo.cortar(bloco, 0, 0.4, lado) for lado in (-1, 1))
    assert volume(bloco) == pytest.approx(2.0 * 1.6 * 0.25)
    assert volume(a) == pytest.approx(1.4 * 1.6 * 0.25)
    assert volume(b) == pytest.approx(0.6 * 1.6 * 0.25)


def test_barras_sao_as_do_calculo_com_dobra_e_cobrimento():
    p = geo.Peca(MODELO)
    x = [b for b in p.barras if b.grupo == "X"]
    y = [b for b in p.barras if b.grupo == "Y"]
    assert (len(x), len(y)) == (9, 11)
    for b in x:
        (xa, _, topo), (_, _, pe), _, (xb, _, _) = b.pontos
        assert (xa, xb) == pytest.approx((-0.95, 0.95))
        assert topo - pe == pytest.approx(0.16)
        assert pe - 0.0125 / 2 == pytest.approx(p.z_base + 0.05)
    # A camada Y apoia na X, sem se atravessarem.
    assert y[0].pontos[1][2] - x[0].pontos[1][2] == pytest.approx(
        (0.0125 + 0.010) / 2)
    assert {b.pontos[0][1] for b in x} >= {-0.75, 0.75}


def test_cada_camada_tem_a_sua_cor_e_o_nivel_dagua_muda_o_tom():
    p = geo.Peca(MODELO)
    a, b = p.camadas
    assert a["cor"] != b["cor"]
    faixas = p.faixas(-3.0)
    assert [(round(z0, 2), round(z1, 2)) for z0, z1, _ in faixas] == [
        (-3.0, -2.0), (-2.0, -1.0), (-1.0, 0.0)]
    assert len({cor for *_, cor in faixas}) == 3


# --------------------------------------------------------------------- cena 3D
def test_cena_e_vista_de_cima(app):
    app._mostrar_desenho("modelo3d")
    app.update()
    cena = app.visualizacao.aba_3d.visualizador
    for nome in ("iso", "frente", "lado"):
        cena.vista(nome)
        assert cena.projetar((0, 0, 0))[1] < cena.projetar((0, 0, -1))[1]
    cena.vista("iso")
    sx, sy = cena._frente()
    perto, longe = cena.projetar((sx, sy, 0)), cena.projetar((-sx, -sy, 0))
    assert perto[2] < longe[2] and perto[1] > longe[1]
    cena.pitch = -1.0       # arrastar demais não leva a câmera para baixo
    assert cena.pitch == 0.0


@pytest.mark.parametrize("tamanho", ["1240x700", "1360x860"])
def test_cotas_do_3d_cabem_e_nao_se_encostam(app, tamanho):
    app.geometry(tamanho)
    app._mostrar_desenho("modelo3d")
    app.update()
    cena = app.visualizacao.aba_3d.visualizador
    c = cena.canvas
    for yaw in [k * math.pi / 8 + 0.05 for k in range(16)]:
        cena.vista("iso")
        cena.yaw = yaw
        cena.enquadrar()
        cena.desenhar()
        caixas = [c.bbox(i) for i in cena.pool._textos[:cena.pool._i_txt]
                  if " = " in c.itemcget(i, "text")]
        assert 3 <= len(caixas) <= 4
        for i, k in enumerate(caixas):
            assert k[0] >= 0 and k[1] >= 0
            assert k[2] <= c.winfo_width() and k[3] <= c.winfo_height()
            for o in caixas[:i]:
                assert k[2] <= o[0] or o[2] <= k[0] or k[3] <= o[1] or o[3] <= k[1]


def test_plano_de_corte_e_o_mesmo_no_3d_e_nos_dois_paineis(app):
    v = app.visualizacao
    app._mostrar_desenho("cortes")
    app.update()

    def tracejado() -> bool:      # pilar em vista = plano fora do pilar
        c = v.aba_cortes.desenhos["X"].canvas
        return any(c.itemcget(i, "dash") for i in c.find_all()
                   if c.type(i) in ("line", "polygon", "rectangle"))

    assert not tracejado()
    v.planos.y.set(0.6)
    app.update()
    assert tracejado()
    assert v.aba_3d.visualizador.corte == [0.0, 0.6]
    for painel in (v.aba_cortes, v.aba_3d.cortes):
        assert painel._valores["X"].cget("text") == "0.60 m"
    # Uma sapata menor traz o plano para dentro dela.
    v.planos.ajustar(1.0, 0.8)
    assert v.planos.y.get() == pytest.approx(0.4)


def test_corte_desenha_todas_as_barras_da_outra_direcao(app):
    app._mostrar_desenho("cortes")
    app.update()
    res = app._resultado
    n = {ar.direcao: ar.n_barras for ar in res.armaduras}
    for corte, outra in (("X", "Y"), ("Y", "X")):
        c = app.visualizacao.aba_cortes.desenhos[corte].canvas
        assert sum(c.type(i) == "oval" for i in c.find_all()) == n[outra]


def test_cortes_nao_voltam_depois_de_limpar(app):
    app._mostrar_desenho("cortes")
    app._carregar_exemplo()
    app.visualizacao.planos.x.set(0.2)
    app.geometry("1300x760")
    app.update()
    for c in app.visualizacao.aba_cortes.canvases():
        assert not [i for i in c.find_all() if c.type(i) == "polygon"]


# ---------------------------------------------------------------- fundo branco
def test_nenhum_desenho_fica_com_area_escura(app):
    def claro(cor: str) -> bool:
        return sum(v / 65535 for v in app.winfo_rgb(cor)) / 3 > 0.35

    v = app.visualizacao
    for nome in v.ORDEM:
        app._mostrar_desenho(nome)
        app.update()
    for c in (v.aba_perfil.painel.canvas, v.aba_reacao.painel.canvas,
              *v.aba_cortes.canvases()):
        assert c.cget("background") == "#ffffff"
        for i in c.find_all():
            if c.type(i) == "rectangle" and c.itemcget(i, "fill"):
                x0, y0, x1, y1 = c.coords(i)
                if (x1 - x0) * (y1 - y0) > 400:
                    assert claro(c.itemcget(i, "fill")), c.itemcget(i, "fill")


def test_perfil_usa_um_tom_por_camada_a_cada_desenho():
    from calc_core.sapata_isolada.visual2d import CORES_SUBSTRATO
    try:
        raiz = tk.Tk()
    except tk.TclError:
        pytest.skip("sem display")
    try:
        c = fundo_branco(tk.Canvas(raiz))
        cor = CORES_SUBSTRATO["granular"]
        for _ in range(2):
            c.delete("all")
            itens = [c.create_rectangle(0, 0, 9, 9, fill=cor) for _ in range(2)]
            assert [c.itemcget(i, "fill") for i in itens] == list(
                geo.CORES_SOLO["granular"][:2])
    finally:
        raiz.destroy()
