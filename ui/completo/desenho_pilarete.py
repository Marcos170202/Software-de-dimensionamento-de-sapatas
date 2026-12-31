"""
desenho_pilarete.py
-------------------
A elevação e a seção do pilarete, com a armadura que o núcleo posicionou
(REQ-UI-PILARETE-13). Só desenha: cada barra, estribo e gancho está onde
`ResultadoPilarete.armadura_posicionada` diz.
"""
from __future__ import annotations

import math
import tkinter as tk

from calc_core.estrutural.pilarete.elemento import DadosDoPilarete, ResultadoPilarete
from calc_core.estrutural.pilarete.fendilhamento import (
    FENDILHAMENTO_ATENDE,
    FENDILHAMENTO_NAO_ATENDE,
)
from calc_core.estrutural.pilarete.posicionamento import ESPERA
from calc_core.estrutural.pilarete.trechos import BASE, CORRENTE, TOPO

from . import tema
from .peca import COR_CONCRETO, COR_CONTORNO, misturar
from .pilarete import NOMES_DOS_TRECHOS as NOMES
from .pilarete import bitola, espacamento
from .texto_numeros import n

FONTE = ("Segoe UI", 8)
FONTE_COTA = ("Segoe UI Semibold", 9)
COR_BARRA, COR_ESPERA = "#B5472A", "#8A6A1F"
CORES_TRECHO = {BASE: "#1F6F8B", CORRENTE: "#4F8A73", TOPO: "#7A4E8C"}
COR_FIO = "#B9C4C3"
ESTREITO = 620
"""Abaixo desta largura a seção vai para baixo da elevação."""


def legenda(d: DadosDoPilarete, r: ResultadoPilarete) -> list[tuple[str, str]]:
    a = r.armadura_posicionada
    itens = [(COR_BARRA, f"{len(d.barras)} barras {bitola(d.phi_longitudinal_mm)}")]
    esperas = sum(b.papel == ESPERA for b in a.barras)
    if esperas:
        itens.append((COR_ESPERA, f"{esperas} esperas {bitola(d.phi_longitudinal_mm)}"))
    for e in a.estribos:
        if e.z_fim > e.z_inicio:
            fend = (" (fendilhamento)" if e.trecho == TOPO and r.fendilhamento.situacao
                    in (FENDILHAMENTO_ATENDE, FENDILHAMENTO_NAO_ATENDE) else "")
            itens.append((CORES_TRECHO[e.trecho],
                          (f"{NOMES[e.trecho]}{fend}: {e.quantidade} estribos {"duplos " if e.interno else ""}"
                           f"{bitola(e.phi_t_mm)} {espacamento(e.s_mm)}")))
    return itens


def desenhar(c: tk.Canvas, d: DadosDoPilarete, r: ResultadoPilarete) -> None:
    c.delete("all")
    W, H = max(c.winfo_width(), 200), max(c.winfo_height(), 200)
    if ESTREITO > W:
        _elevacao(c, d, r, 0, 0, W, H * 0.58)
        _secao(c, d, r, 0, H * 0.58, W, H)
    else:
        _elevacao(c, d, r, 0, 0, W * 0.52, H)
        _secao(c, d, r, W * 0.52, 0, W, H)


def _titulo(c: tk.Canvas, x: float, y: float, texto: str) -> None:
    c.create_text(x + 14, y + 16, text=texto, anchor="w", fill=tema.DESTAQUE,
                  font=tema.FONTE_SECAO)


def _tique(c: tk.Canvas, x: float, y: float) -> None:
    c.create_line(x - 4, y + 4, x + 4, y - 4, fill=tema.PETROLEO, width=2)


def _cota_v(c: tk.Canvas, ya: float, yb: float, x: float, lado: int,
            texto: str) -> None:
    for y in (ya, yb):
        c.create_line(x - lado * 9, y, x + lado * 4, y, fill=COR_FIO)
        _tique(c, x, y)
    c.create_line(x, ya, x, yb, fill=tema.PETROLEO)
    c.create_text(x + lado * 8, (ya + yb) / 2, text=texto, fill=tema.PETROLEO,
                  anchor="w" if lado > 0 else "e", font=FONTE_COTA, justify="left")


def _cota_h(c: tk.Canvas, xa: float, xb: float, y: float, y_peca: float, texto: str,
            fora: bool = False) -> None:
    """`fora`: medida curta, com o número depois dela."""
    for x in (xa, xb):
        c.create_line(x, y_peca, x, y + 4, fill=COR_FIO)
        _tique(c, x, y)
    c.create_line(xa, y, xb, y, fill=tema.PETROLEO)
    c.create_text(xb + 8 if fora else (xa + xb) / 2, y if fora else y + 11, text=texto,
                  fill=tema.PETROLEO, font=FONTE_COTA, anchor="w" if fora else "center")


def _barra(c: tk.Canvas, pontos: list[float], largura: float, cor: str) -> None:
    c.create_line(*pontos, fill=misturar(cor, "#10191A", 0.45), width=largura + 1.4,
                  capstyle="round", joinstyle="round")
    c.create_line(*pontos, fill=cor, width=largura, capstyle="round",
                  joinstyle="round")


def _elevacao(c: tk.Canvas, d: DadosDoPilarete, r: ResultadoPilarete, x0: float,
              y0: float, x1: float, y1: float) -> None:
    """Vista na direção de b: a largura no papel é o lado h."""
    a, h, ell = r.armadura_posicionada, d.h_secao, r.ell
    _titulo(c, x0, y0, "Elevação")
    fundo = min(b.z_inicio for b in a.barras)
    fundo = min(fundo, *(e.cota_dentro_da_sapata or 0.0 for e in a.estribos)) - 0.06 * ell
    cima, baixo, esq, dir_ = 34, 44, 92, 168
    esc = min((y1 - y0 - cima - baixo) / (ell - fundo),
              (x1 - x0 - esq - dir_) / (h * 1.5))
    esc = max(esc, 5.0)
    meio = x0 + esq + (x1 - x0 - esq - dir_) / 2
    topo = y0 + cima + ((y1 - y0 - cima - baixo) - esc * (ell - fundo)) / 2

    def px(v: float) -> float:
        return meio + (v - h / 2) * esc

    def pz(z: float) -> float:
        return topo + (ell - z) * esc

    beira = 0.25 * h
    sapata = misturar(COR_CONCRETO, "#ffffff", 0.35)
    c.create_rectangle(px(-beira), pz(0), px(h + beira), pz(fundo), fill=sapata,
                       outline="")
    c.create_line(px(-beira), pz(0), px(h + beira), pz(0), fill=COR_CONTORNO, width=1.4)
    # A sapata continua: a borda de baixo não é dela.
    c.create_line(px(-beira), pz(fundo), px(h + beira), pz(fundo), fill=COR_CONTORNO,
                  dash=(5, 4))
    c.create_text(meio, pz(fundo) + 12, text="Sapata", fill=tema.TEXTO_FRACO, font=FONTE)
    c.create_rectangle(px(0), pz(ell), px(h), pz(0), fill=COR_CONCRETO,
                       outline=COR_CONTORNO, width=1.4)

    fio = max(1.4, a.estribos[0].phi_t_mm / 1000 * esc)
    for e in a.estribos:
        lados = [p[0] for p in e.contorno]
        cor = CORES_TRECHO[e.trecho]
        cotas = [*e.cotas, *[e.cota_dentro_da_sapata][:e.cota_dentro_da_sapata is not
                                                      None]]
        for z in cotas:
            c.create_line(px(min(lados)), pz(z), px(max(lados)), pz(z), fill=cor,
                          width=fio, capstyle="round")
    vistas = {}
    for b in a.barras:
        vistas.setdefault((b.papel, round(b.pos_h, 4)), b)
    # As barras do pilarete por cima: as esperas aparecem ao lado delas.
    for b in sorted(vistas.values(), key=lambda q: q.papel != ESPERA):
        _barra(c, [px(b.pos_h), pz(b.z_inicio), px(b.pos_h), pz(b.z_fim)],
               max(2.0, b.phi_mm / 1000 * esc),
               COR_ESPERA if b.papel == ESPERA else COR_BARRA)

    direita, esquerda = px(h + beira) + 14, px(-beira) - 14
    for e in a.estribos:
        if e.z_fim > e.z_inicio:
            _cota_v(c, pz(e.z_fim), pz(e.z_inicio), direita, 1,
                    f"{NOMES[e.trecho]}: {n((e.z_fim - e.z_inicio) * 100, 0)} cm\n"
                    f"{bitola(e.phi_t_mm)} {espacamento(e.s_mm)}")
    _cota_v(c, pz(ell), pz(0), esquerda, -1, f"ℓ = {n(ell)} m")
    na_sapata = -min(b.z_inicio for b in a.barras)
    if na_sapata > 0:
        _cota_v(c, pz(0), pz(-na_sapata), direita, 1,
                f"Ancoragem reta:\n{n(math.ceil(na_sapata * 1000) / 10, 1)} cm")
    _cota_h(c, px(0), px(h), pz(ell) - 14, pz(ell) - 2, "")
    c.create_text(meio, pz(ell) - 25, text=f"h = {n(h * 100, 1)} cm",
                  fill=tema.PETROLEO, font=FONTE_COTA)


def _contorno(cantos, raio: float, px, py) -> list[float]:
    """O eixo do estribo, com os quatro cantos dobrados."""
    xs, ys = [p[0] for p in cantos], [p[1] for p in cantos]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    pontos = []
    for cx, cy, inicio in ((x0 + raio, y0 + raio, 180), (x1 - raio, y0 + raio, 270),
                           (x1 - raio, y1 - raio, 0), (x0 + raio, y1 - raio, 90)):
        for passo in range(7):
            t = math.radians(inicio + 15 * passo)
            pontos += [px(cx + raio * math.cos(t)), py(cy + raio * math.sin(t))]
    return [*pontos, *pontos[:2]]


def _secao(c: tk.Canvas, d: DadosDoPilarete, r: ResultadoPilarete, x0: float, y0: float,
           x1: float, y1: float) -> None:
    """A seção no trecho da base, onde estão as esperas. h corre para a direita e b
    para cima."""
    a, h, b = r.armadura_posicionada, d.h_secao, d.b_secao
    # O trecho que existe; a base primeiro, por causa das esperas.
    e = next((t for t in a.estribos if t.z_fim > t.z_inicio), a.estribos[0])
    _titulo(c, x0, y0, f"Seção ({NOMES[e.trecho].lower()})")
    esq, dir_, cima, baixo = 104, 30, 40, 78
    esc = max(min((x1 - x0 - esq - dir_) / h, (y1 - y0 - cima - baixo) / b), 20.0)
    ox = x0 + esq + ((x1 - x0 - esq - dir_) - esc * h) / 2
    oy = y0 + cima + ((y1 - y0 - cima - baixo) + esc * b) / 2

    def px(v: float) -> float:
        return ox + v * esc

    def py(v: float) -> float:
        return oy - v * esc

    c.create_rectangle(px(0), py(b), px(h), py(0), fill=COR_CONCRETO,
                       outline=COR_CONTORNO, width=1.4)
    fio, cor = max(2.0, e.phi_t_mm / 1000 * esc), CORES_TRECHO[e.trecho]
    raio_do_eixo = (e.raio_de_dobra_mm + e.phi_t_mm / 2) / 1000
    linhas = []
    for estribo in (e, e.interno):
        if estribo is not None:
            linhas.append(_contorno(estribo.contorno, raio_do_eixo, px, py))
            linhas += [[v for p in ponta for v in (px(p[0]), py(p[1]))]
                       for ponta in estribo.pontas]
    for g in e.grampos:
        (a0, a1), (b0, b1) = g.pontas
        linhas.append([v for p in (a1, a0, *g.eixo, b0, b1) for v in (px(p[0]), py(p[1]))])
    for pontos in linhas:
        _barra(c, pontos, fio, cor)
    for barra in sorted(a.barras, key=lambda q: q.papel != ESPERA):
        if barra.papel == ESPERA and e.trecho != BASE:
            continue
        raio = max(3.0, barra.phi_mm / 2000 * esc)
        x, y = px(barra.pos_h), py(barra.pos_b)
        tom = COR_ESPERA if barra.papel == ESPERA else COR_BARRA
        c.create_oval(x - raio, y - raio, x + raio, y + raio, fill=tom,
                      outline=misturar(tom, "#000000", 0.45))

    # O eixo da barra até a face, nas duas direções: é por aqui que se confere.
    canto = min(d.barras, key=lambda q: q.pos_h + q.pos_b)
    _cota_h(c, px(0), px(canto.pos_h), py(0) + 18, py(0) + 2,
            f"{n(canto.pos_h * 100, 1)} cm", fora=True)
    _cota_h(c, px(0), px(h), py(0) + 44, py(0) + 2, f"h = {n(h * 100, 1)} cm")
    _cota_v(c, py(canto.pos_b), py(0), px(0) - 14, -1, f"{n(canto.pos_b * 100, 1)} cm")
    _cota_v(c, py(b), py(canto.pos_b), px(0) - 14, -1, "")
    c.create_text(px(0) - 22, (py(b) + py(canto.pos_b)) / 2, anchor="e",
                  text=f"b = {n(b * 100, 1)} cm", fill=tema.PETROLEO, font=FONTE_COTA)
