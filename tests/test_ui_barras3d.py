"""As barras como tubos: luz presa à peça, ordem de pintura, pontas e nervuras."""
from __future__ import annotations

import json
import math
import random
import shutil
import subprocess
import tkinter as tk
from itertools import pairwise
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import pytest

from ui.completo import barras3d
from ui.completo.barras3d import LUZ, PERTO, Pintor, camadas, formas, tom
from ui.completo.cena3d import Cena3D, CenaArmacao
from ui.completo.peca import CORES_ARMADURA

MODELO = {
    "a": 2.0, "b": 1.6, "h": 0.6, "h0": 0.3, "hf": 1.5, "ap": 0.4, "bp": 0.3,
    "at": 0.5, "bt": 0.4, "cobrimento": 0.05, "phi_arranque_mm": 16.0,
    "pe_arranque": 0.15,
    "armaduras": [
        {"direcao": d, "n": 9, "phi_mm": phi, "espacamento": 0.2, "gancho": 0.15,
         "comprimento": 2.1, "reto": 1.9, "peso": 10.0}
        for d, phi in (("X", 12.5), ("Y", 10.0))]}


@pytest.fixture
def cena():
    try:
        raiz = tk.Tk()
    except tk.TclError:
        pytest.skip("sem display")
    canvas = tk.Canvas(raiz, width=900, height=520, background="#ffffff",
                       highlightthickness=0)
    canvas.pack()
    raiz.update()
    c = CenaArmacao(canvas)
    c.definir_modelo(MODELO)
    yield c
    raiz.destroy()


def _tubos(cena) -> list:
    return [f[1] for f in cena.pool._formas if f[0] == "b"]


def _claridade(cor: str) -> int:
    return sum(int(cor[i:i + 2], 16) for i in (1, 3, 5))


def test_a_luz_e_da_peca_e_nao_da_tela():
    cor, olho = "#B5472A", (0.0, -0.6, 0.8)
    na_luz = tom(cor, (-0.45, -0.62, 0.64), olho)
    na_sombra = tom(cor, (0.45, 0.62, -0.64), olho)
    assert _claridade(na_luz) > _claridade(cor) > _claridade(na_sombra)


def test_o_brilho_muda_quando_a_peca_gira(cena):
    def faixas(yaw: float) -> list[list[str]]:
        cena.yaw = yaw
        cena.desenhar()
        return max(_tubos(cena), key=lambda t: len(t.tons)).tons
    assert faixas(-0.72) != faixas(0.4) != faixas(2.4)


@pytest.mark.parametrize("yaw", [0.05 + k * math.pi / 4 for k in range(8)])
def test_barra_de_cima_cobre_a_de_baixo_em_todos_os_angulos(cena, yaw):
    """No cruzamento, visto de cima, aparece a barra Y, que está por cima."""
    pytest.importorskip("PIL")
    cena.opcoes.update(concreto=False, chamadas=False, arranque=False)
    cena.yaw, cena.pitch = yaw, 0.9
    cena.enquadrar()
    cena.dist *= 0.5
    cena.alvo = [0.0, 0.0, cena.peca.z_base]
    cena.desenhar()
    im = cena.pool.imagem(900, 520, 1)
    x, y = (next(b for b in cena.peca.barras if b.grupo == g
                 and abs(b.pontos[len(b.pontos) // 2][k]) < 0.01)
            for g, k in (("X", 1), ("Y", 0)))
    alto = max(q[2] for q in y.pontos if q[2] < min(p[2] for p in y.pontos) + 1e-9)
    sx, sy, _ = cena.projetar((0.0, 0.0, alto + y.phi / 2))
    r, _, b = im.getpixel((round(sx), round(sy)))
    assert b > r and x.phi > 0          # azul da Y, e não o vermelho da X


def test_ordem_das_partes_do_fundo_para_a_frente(cena):
    olho = cena._olho()
    ordem = []
    for barra, pts, ini, fim in camadas(
            ((b, list(b.pontos)) for b in cena.peca.barras), olho):
        if barra.grupo == "arranque":
            ordem.append(3)
        elif len(pts) == 2:
            ordem.append(1 if barra.grupo == "X" else 2)
            assert not ini and not fim
        else:
            k = 0 if barra.grupo == "X" else 1
            c = max((p[k] for p in pts), key=abs)
            ordem.append(4 if olho[k] * math.copysign(1, c) > abs(c) else 0)
            assert ini != fim           # cada dobra tem uma ponta cortada só
    assert ordem == sorted(ordem) and set(ordem) == {0, 1, 2, 3, 4}


def test_o_que_esta_perto_e_mais_grosso(cena):
    cena.opcoes.update(arranque=False)
    cena.desenhar()
    reta = max(_tubos(cena), key=lambda t: math.dist(t.pontos[:2], t.pontos[-2:]))
    assert abs(reta.raios[0] - reta.raios[-1]) > 0.1


def test_nervuras_so_de_perto_e_dentro_da_barra(cena):
    assert not any(any(t.nervuras) for t in _tubos(cena)
                   if max(t.raios) < 3.0)
    cena.dist *= 0.2
    cena.desenhar()
    com = [t for t in _tubos(cena) if any(t.nervuras)]
    assert com
    for t in com:
        for nerv in filter(None, t.nervuras):
            assert 0 <= nerv.t0 and nerv.t0 + (nerv.n - 1) * nerv.dt < 1 + 1e-9
            assert all(-1 <= u <= 1 for r in nerv.riscos for u, _ in r)


def test_nervuras_ficam_a_mesma_distancia_na_barra(cena):
    """Na tela elas apertam ao longe, na proporção da largura da barra."""
    cena.opcoes.update(concreto=False, chamadas=False)
    cena.dist *= 0.25
    cena.desenhar()
    t = next(t for t in _tubos(cena) if len(t.raios) == 2 and t.nervuras[0]
             and t.nervuras[0].n > 40 and 1.4 < max(t.raios) / min(t.raios) < 2.2)
    escuras = [f[1] for f in formas(t, 1e6, 1e6, leve=True)
               if f[0] == "l" and f[2] == t.nervuras[0].escura][1:]
    escuras = escuras[::len(t.nervuras[0].riscos)]
    passos = [math.dist(a[:2], b[:2]) for a, b in pairwise(escuras)]
    r0, r1 = t.raios
    assert passos[-1] / passos[0] == pytest.approx((r1 / r0) ** 2, rel=0.12)


def test_nervuras_param_antes_da_ponta_cortada():
    phi, comp = 0.02, 1.0

    def faixa(pontas):
        nerv = barras3d._nervuras("#B5472A", phi, comp, 0.0, 20.0, 0.0, 1.0, pontas)
        return nerv.t0 * comp, comp - (nerv.t0 + (nerv.n - 1) * nerv.dt) * comp
    assert min(faixa((True, True))) >= 0.8 * phi - 1e-9
    assert max(faixa((False, False))) < 0.8 * phi


def test_ponta_cortada_so_aparece_virada_para_quem_olha(cena):
    pintadas = []
    cena.pool = SimpleNamespace(poligono=lambda p, *_a, **_k: pintadas.append(p))
    p = Pintor(cena)
    p._ponta("#B5472A", (0.0, 0.0, 0.0), (0.0, 0.0, 1.0), 9.0)
    assert len(pintadas) == 1 and len(pintadas[0]) == 28
    p._ponta("#B5472A", (0.0, 0.0, 0.0), (0.0, 0.0, -1.0), 9.0)
    assert len(pintadas) == 1


def test_de_muito_perto_nada_estoura(cena):
    for k in range(12):
        cena.dist = 0.4
        cena.yaw = k * 0.5
        cena.desenhar()
        for t in _tubos(cena):
            assert all(math.isfinite(v) and abs(v) < 1e5 for v in t.pontos)


def test_cada_posicao_com_a_cor_dela():
    assert len(set(CORES_ARMADURA.values())) == 3


# ------------------------------------------------- posição, espessura e ordem
def test_grossura_na_tela_e_a_bitola_na_escala_do_desenho(cena):
    cena.opcoes.update(chamadas=False)
    cena.dist *= 0.3
    cena.desenhar()
    x, y, z = cena.alvo
    barra = SimpleNamespace(grupo="Y", phi=0.02)
    cena.pool = SimpleNamespace(tubo=lambda t: tubos.append(t),
                                poligono=lambda *_a, **_k: None)
    tubos: list = []
    Pintor(cena)._barra(barra, [(x, y - 0.1, z), (x, y + 0.1, z)], False, False)
    (t,) = tubos
    # A mesma medida, projetada na horizontal da tela à profundidade do alvo.
    cy, sy, _, _ = cena._eixos()
    a, b = (cena.projetar((x + k * 0.01 * cy, y - k * 0.01 * sy, z)) for k in (-1, 1))
    assert sum(t.raios) == pytest.approx(math.dist(a[:2], b[:2]), rel=0.01)


def test_corte_do_modelo_3d_so_mostra_as_barras_do_canto_aberto(cena):
    c = Cena3D(cena.canvas)
    c.definir_modelo(MODELO)
    c.corte = [0.1, -0.05]
    c.yaw = -0.72
    vistas: list = []
    with mock.patch.object(barras3d, "camadas",
                           side_effect=lambda b, o: vistas.extend(camadas(b, o)) or []):
        c.desenhar()
    pontos = [p for _, pts, _, _ in vistas for p in pts]
    sx, sy = c._frente()
    folga = 0.02
    assert pontos
    assert all(sx * (p[0] - 0.1) > -folga and sy * (p[1] + 0.05) > -folga
               for p in pontos)


def test_dobra_so_passa_a_frente_se_esta_entre_o_olho_e_a_malha(cena):
    def lugar(olho):
        """Os lados cujas dobras são pintadas depois das barras retas."""
        saida = camadas(((b, list(b.pontos)) for b in cena.peca.barras
                         if b.grupo in "XY"), olho)
        retas = [i for i, s in enumerate(saida) if not s[2] and not s[3]]
        lados = set()
        for s in saida[retas[-1] + 1:]:
            k = 0 if s[0].grupo == "X" else 1
            lados.add((s[0].grupo, max((p[k] for p in s[1]), key=abs) > 0))
        return lados
    assert lugar((0.3, -0.2, 4.0)) == set()         # olho por cima da sapata
    assert lugar((5.0, 0.0, 2.0)) == {("X", True)}
    assert lugar((-5.0, 5.0, 2.0)) == {("X", False), ("Y", True)}


def test_em_cada_camada_a_mais_longe_vem_antes(cena):
    for yaw in (0.3, 1.9, -2.4):
        cena.yaw = yaw
        olho = cena._olho()
        saida = camadas(((b, list(b.pontos)) for b in cena.peca.barras), olho)
        longe = [math.dist(s[0].pontos[-1][:2], olho[:2]) for s in saida
                 if s[0].grupo == "arranque"]
        assert len(longe) == 4 and longe == sorted(longe, reverse=True)
        retas = [math.dist(s[1][1], olho) for s in saida
                 if s[0].grupo == "X" and not s[2] and not s[3]]
        assert retas == sorted(retas, reverse=True)


def _cruzam(p, q, u, v):
    d = (q[0] - p[0]) * (v[1] - u[1]) - (q[1] - p[1]) * (v[0] - u[0])
    if abs(d) < 1e-6:
        return None
    t = ((u[0] - p[0]) * (v[1] - u[1]) - (u[1] - p[1]) * (v[0] - u[0])) / d
    w = ((u[0] - p[0]) * (q[1] - p[1]) - (u[1] - p[1]) * (q[0] - p[0])) / d
    return (t, w) if 0 <= t <= 1 and 0 <= w <= 1 else None


def _fundo_em(a, b, t):
    return 1 / ((1 - t) / a[2] + t / b[2])


@pytest.mark.parametrize("semente", range(4))
def test_nenhuma_barra_mais_longe_e_pintada_por_cima(cena, semente):
    """Vistas sorteadas, com as camadas separadas e com o corte aberto: em cada
    cruzamento na tela, a barra pintada por último é a que está mais perto."""
    sorteio, total = random.Random(semente), 0
    modelo = Cena3D(cena.canvas)
    modelo.definir_modelo(MODELO)
    for c in [cena, modelo] * 5:
        c.yaw = sorteio.uniform(-math.pi, math.pi)
        c.pitch = sorteio.choice([0.1, 0.3, 0.6, 1.0, 1.3])
        if c is cena:
            c.separacao = sorteio.choice([0.0, 0.4, 1.0])
        else:
            c.corte = [sorteio.uniform(-0.9, 0.9), sorteio.uniform(-0.7, 0.7)]
        c.enquadrar()
        c.dist *= sorteio.choice([1.0, 0.6])
        ordem: list = []
        with mock.patch.object(barras3d, "camadas", side_effect=lambda b, o, g=ordem: (
                g.extend(camadas(b, o)) or g)):
            c.desenhar()
        trechos = []
        for i, (barra, pts, _, _) in enumerate(ordem):
            pr = [c.projetar(p) for p in pts]
            trechos += [(i, barra, p, q) for p, q in pairwise(pr)
                        if min(p[2], q[2]) > PERTO]
        for k, (i, a, p, q) in enumerate(trechos):
            for j, b, u, v in trechos[k + 1:]:
                if i == j or max(p[0], q[0]) < min(u[0], v[0]) or (
                        max(u[0], v[0]) < min(p[0], q[0])):
                    continue
                x = _cruzam(p, q, u, v)
                if x:
                    total += 1
                    atras = _fundo_em(u, v, x[1]) - _fundo_em(p, q, x[0])
                    assert atras <= 0.6 * (a.phi + b.phi), (a.grupo, b.grupo, c.yaw)
    assert total > 200


@pytest.mark.parametrize("yaw", [-0.72, 0.8, 2.3, -1.9])
def test_lado_claro_da_barra_e_o_lado_da_luz(cena, yaw):
    cena.yaw = yaw
    cena.opcoes.update(chamadas=False)
    cena.desenhar()
    x, y, z = cena.alvo
    cena.pool = SimpleNamespace(tubo=lambda t: tubos.append(t),
                                poligono=lambda *_a, **_k: None)
    tubos: list = []
    p = Pintor(cena)
    for a, b in (((x, y, z), (x, y, z + 0.3)), ((x, y, z + 0.3), (x, y, z))):
        p._barra(SimpleNamespace(grupo="arranque", phi=0.016), [a, b], False, False)
    luz = sum(a * b for a, b in zip(LUZ, p.direita, strict=True))
    assert abs(luz) > 0.1
    for t in tubos:
        claro = _claridade(t.tons[0][-1]) - _claridade(t.tons[0][0])
        assert claro * t.normais[0] * luz > 0


@pytest.mark.parametrize("yaw", [-0.72, 0.8, 2.3, -2.4])
def test_disco_na_ponta_de_verdade_e_nao_na_dobra(cena, yaw):
    cena.yaw = yaw
    cena.enquadrar()
    discos: list = []
    cena.pool = SimpleNamespace(tubo=lambda _t: None,
                                poligono=lambda p, *_a, **_k: discos.append(p))
    barras = cena.peca.barras
    Pintor(cena).pintar((b, list(b.pontos)) for b in barras)
    centros = sorted((round(sum(d[::2]) / 14, 1), round(sum(d[1::2]) / 14, 1))
                     for d in discos)
    olho, esperados = cena._olho(), []
    for b in barras:
        for p, q in ((b.pontos[0], b.pontos[1]), (b.pontos[-1], b.pontos[-2])):
            if sum((p[i] - q[i]) * (olho[i] - p[i]) for i in range(3)) > 0:
                esperados.append(tuple(round(v, 1) for v in cena.projetar(p)[:2]))
    assert len(centros) == len(esperados) > 20
    for a, b in zip(centros, sorted(esperados), strict=True):
        assert math.dist(a, b) < 0.4


def test_barra_que_passa_pelo_olho_e_aparada(cena):
    p = Pintor(cena)
    o, f = p.olho, p.frente
    longe, atras = (tuple(o[i] + k * f[i] for i in range(3)) for k in (2.0, -1.0))
    for linha in ([longe, atras], [atras, longe]):
        aparada = p._a_frente(linha)
        assert len(aparada) == 2 and longe in aparada
        assert min(p._fundo(q) for q in aparada) == pytest.approx(PERTO)
    assert p._a_frente([atras, atras]) == []
    assert p._a_frente([longe, atras, longe]) == []     # dobra colada no olho


# ------------------------------------------------------------- página da web
ROTEIRO_JS = """
const fs = require('fs');
globalThis.window = {devicePixelRatio: 1};
const PINTA = new Function(fs.readFileSync(process.argv[1], 'utf8') + ';return PINTA;')();
const saida = JSON.parse(fs.readFileSync(0, 'utf8')).map(t => {
  const out = []; let s = [];
  const g = {beginPath() { s = []; }, moveTo(x, y) { s.push([x, y]); },
    lineTo(x, y) { s[s.length - 1].push(x, y); }, closePath() {}, setLineDash() {},
    fill() { for (const p of s) out.push(['p', p, this.fillStyle]); },
    stroke() { for (const p of s) out.push(['l', p, this.strokeStyle, this.lineWidth]); }};
  PINTA.b(g, ['b', ...t], 900, 520);
  return out;
});
console.log(JSON.stringify(saida));
"""


def test_a_pagina_da_web_pinta_o_mesmo_tubo(cena):
    """`pintor.js` repete `formas`: mesmos pontos, cores, larguras e ordem."""
    if not shutil.which("node"):
        pytest.skip("sem node")
    tubos = []
    cena.opcoes.update(chamadas=False)
    for yaw, zoom in ((-0.72, 1.0), (1.3, 0.3), (2.7, 0.2)):
        cena.yaw = yaw
        cena.enquadrar()
        cena.dist *= zoom
        cena.desenhar()
        tubos += _tubos(cena)
    pintor = Path(__file__).parents[1] / "ui/web/pagina/pintor.js"
    r = subprocess.run(["node", "-e", ROTEIRO_JS, str(pintor)],
                       input=json.dumps(tubos), capture_output=True, text=True,
                       timeout=60, check=False)
    assert r.returncode == 0, r.stderr[-1500:]
    assert any(any(t.nervuras) for t in tubos)

    def por_cor(lista):
        """Só as nervuras claras e escuras se intercalam de outro jeito."""
        grupos: dict = {}
        for f in lista:
            grupos.setdefault("p" if f[0] == "p" else f[2], []).append(f)
        return grupos
    for t, js in zip(tubos, json.loads(r.stdout), strict=True):
        a, b = por_cor(formas(t, 900, 520)), por_cor(js)
        assert a.keys() == b.keys()
        for chave, lista in a.items():
            for x, y in zip(lista, b[chave], strict=True):
                assert x[2] == y[2] and x[1] == pytest.approx(y[1], abs=1e-6)
                assert x[3:] == pytest.approx(tuple(y[3:]))
