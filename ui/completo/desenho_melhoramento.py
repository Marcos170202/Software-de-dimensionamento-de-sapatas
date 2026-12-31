"""
desenho_melhoramento.py
-----------------------
O corte em x ou em y com a sapata, as camadas, o tronco do espalhamento, a cava e a
cunha (REQ-UI-MELHORA-01). Só desenha: as posições vêm de `ResultadoMelhoramento.cortes`.
"""
from __future__ import annotations

import math
import tkinter as tk

from calc_core.sapata_isolada import melhoramento as nucleo
from calc_core.sapata_isolada.melhoramento import Corte, ResultadoMelhoramento, Topo

from . import tema
from .peca import COR_CONCRETO, COR_CONTORNO, misturar
from .texto_numeros import n

FONTE = ("Segoe UI", 8)
FONTE_COTA = ("Segoe UI Semibold", 9)
COR_FIO = "#B9C4C3"
COR_TERRENO, COR_NATURAL = "#E9DFCB", "#DCCDB0"
COR_CUNHA, COR_TRONCO = "#C58B3B", "#1F6F8B"
CORES = {"lastro": "#AEB6B5", "rachao": "#A89A86", "brita": "#C2BBAE",
         "cascalho": "#C9AE84", "areia": "#E6CE8F", "solo_cimento": "#B9A9A0",
         "solo_compactado": "#C49A6C", "outro": "#BFC5A8"}
BLOCO = 60
"""Altura do nome, da tensão e da σ_adm de um topo."""
ESTREITO = 560
"""Abaixo desta largura as tensões vão para baixo do desenho."""


def legenda(r: ResultadoMelhoramento) -> list[tuple[str, str]]:
    itens = [(COR_CONCRETO, "Sapata")]
    itens += [(CORES[c.tipo], f"{c.nome}: {n(c.espessura)} m") for c in r.camadas]
    if r.camadas:
        itens += [(COR_TRONCO, "Espalhamento da carga"), (COR_TERRENO, "Solo escavado")]
    if r.cunha:
        itens.append((COR_CUNHA, "Cunha de solo"))
    return [*itens, (COR_NATURAL, nucleo.SOLO_NATURAL)]


def _tique(c: tk.Canvas, x: float, y: float) -> None:
    c.create_line(x - 4, y + 4, x + 4, y - 4, fill=tema.PETROLEO, width=2)


def _cota_h(c: tk.Canvas, xa: float, xb: float, y: float, de: float, texto: str) -> None:
    for x in (xa, xb):
        c.create_line(x, de, x, y + 4 * (1 if y > de else -1), fill=COR_FIO)
        _tique(c, x, y)
    c.create_line(xa, y, xb, y, fill=tema.PETROLEO)
    curta = abs(xb - xa) < 8 * len(texto)
    c.create_text(min(xa, xb) - 8 if curta else (xa + xb) / 2,
                  y if curta else y + (11 if y > de else -11), text=texto,
                  anchor="e" if curta else "center", fill=tema.PETROLEO, font=FONTE_COTA)


def _cotas_v(c: tk.Canvas, x: float, trechos: list[tuple[float, float, str]]) -> None:
    """Uma coluna de cotas; o número de um trecho baixo desce até não encostar no de
    cima."""
    livre = -math.inf
    for ya, yb, texto in trechos:
        for y in (ya, yb):
            c.create_line(x - 4, y, x + 9, y, fill=COR_FIO)
            _tique(c, x, y)
        c.create_line(x, ya, x, yb, fill=tema.PETROLEO)
        meio = max((ya + yb) / 2, livre + 15)
        c.create_text(x - 9, meio, text=texto, anchor="e", fill=tema.PETROLEO,
                      font=FONTE_COTA)
        livre = meio


def _das_tensoes(r: ResultadoMelhoramento, t: Topo) -> tuple[str, str]:
    """O texto do topo e a cor: verde só com σ_adm comparada."""
    p = t.pior
    simbolo = "Δσ" if r.entrada.tipo_da_sigma == nucleo.ACRESCIMO else "σ_z"
    valor = "sem equilíbrio" if math.isinf(p.comparada) else (
        f"{simbolo} = {n(p.comparada, 1)} kPa")
    limite = "não verificada" if t.limite is None or p.situacao == nucleo.NAO_VERIFICADO \
        else f"σ_adm = {n(t.limite, 1)} kPa"
    cor = {nucleo.ATENDE: tema.VERDE, nucleo.NAO_ATENDE: tema.VERMELHO}.get(
        p.situacao, tema.AMARELO)
    return f"{valor}\n{limite}", cor


def desenhar(c: tk.Canvas, r: ResultadoMelhoramento, eixo: str) -> None:
    """O corte pedido, `x` ou `y`."""
    corte = next(x for x in r.cortes if x.eixo == eixo)
    c.delete("all")
    W, H = max(c.winfo_width(), 240), max(c.winfo_height(), 240)
    estreito = ESTREITO > W
    lateral = 0 if estreito or not r.topos else 172
    baixo = 74 + (36 * len(r.topos) if estreito else 0)
    esq, cima = 74, 58
    xs = [s for forma in _formas(corte) for s, _ in forma]
    fundo = max(z for forma in _formas(corte) for _, z in forma)
    meia = max(abs(min(xs)), max(xs)) * 1.12
    folga = max(0.25 * (fundo - corte.terreno), 0.25)
    topo_z = min(z for _, z in corte.pilar)
    esc = min((W - esq - lateral - 20) / (2 * meia),
              (H - cima - baixo) / (fundo + folga - topo_z))
    ox = esq + (W - esq - lateral - 20) / 2
    sobra = (H - cima - baixo) - esc * (fundo + folga - topo_z)
    oy = cima + sobra / 2 - topo_z * esc

    def px(s: float) -> float:
        return ox + s * esc

    def pz(z: float) -> float:
        return oy + z * esc

    def forma(pontos: tuple, cor: str, borda: str = "", **outros: object) -> None:
        c.create_polygon(*[v for s, z in pontos for v in (px(s), pz(z))], fill=cor,
                         outline=borda, **outros)
    c.create_text(14, 18, text=f"Corte em {eixo}", anchor="w", fill=tema.DESTAQUE,
                  font=tema.FONTE_SECAO)
    c.create_rectangle(px(-meia), pz(corte.terreno), px(meia), pz(fundo + folga),
                       fill=COR_NATURAL, outline="")
    if corte.cava:
        forma(corte.cava, COR_TERRENO)
    for (_, pontos), camada in zip(corte.camadas, r.camadas, strict=True):
        forma(pontos, CORES[camada.tipo], misturar(CORES[camada.tipo], "#000000", 0.25))
    for _, pontos in corte.cunhas:
        forma(pontos, COR_CUNHA, misturar(COR_CUNHA, "#000000", 0.3))
    forma(corte.sapata, COR_CONCRETO, COR_CONTORNO, width=1.4)
    forma(corte.pilar, COR_CONCRETO, COR_CONTORNO, width=1.4)
    if corte.tronco:
        c.create_line(*[v for s, z in (*corte.tronco, corte.tronco[0])
                        for v in (px(s), pz(z))], fill=COR_TRONCO, width=2, dash=(6, 4))
    c.create_line(px(-meia), pz(corte.terreno), px(meia), pz(corte.terreno),
                  fill=COR_CONTORNO, width=1.4)
    _cotar(c, r, corte, px, pz, px(-meia))
    # O sentido do eixo, ao lado do título e longe das cotas.
    c.create_line(140, 18, 174, 18, fill=tema.PETROLEO, width=2, arrow="last")
    c.create_text(134, 18, text=f"+{eixo}", anchor="e", fill=tema.PETROLEO,
                  font=FONTE_COTA)

    ys: list[float] = []
    for t in r.topos:
        ys.append(max(pz(t.z), ys[-1] + BLOCO if ys else -math.inf))
    sobe = max(ys[-1] + BLOCO / 2 - H, 0.0) if ys else 0.0
    for i, t in enumerate(r.topos):
        texto, cor = _das_tensoes(r, t)
        if estreito:
            y = H - 36 * (len(r.topos) - i)
            c.create_text(14, y, text=f"{t.nome}: " + texto.replace("\n", ", "),
                          anchor="nw", fill=cor, font=FONTE_COTA, width=W - 24)
            continue
        y = ys[i] - sobe
        c.create_line(px(meia), pz(t.z), px(meia) + 10, y, px(meia) + 18, y, fill=cor)
        c.create_text(px(meia) + 22, y, text=f"{t.nome}\n{texto}", anchor="w", fill=cor,
                      font=FONTE_COTA, justify="left")


def _formas(corte: Corte) -> list[tuple[nucleo.Ponto, ...]]:
    return [f for f in (corte.sapata, corte.pilar, corte.cava, corte.tronco,
                        *(p for _, p in corte.camadas), *(p for _, p in corte.cunhas))
            if f]


def _cotar(c: tk.Canvas, r: ResultadoMelhoramento, corte: Corte, px, pz,
           esquerda: float) -> None:
    lado = max(s for s, _ in corte.sapata)
    em_x = corte.eixo == "x"
    trechos = [(pz(corte.terreno), pz(0.0), f"{n(-corte.terreno)} m")]
    z = 0.0
    for camada in r.camadas:
        trechos.append((pz(z), pz(z + camada.espessura), f"{n(camada.espessura)} m"))
        z += camada.espessura
    _cotas_v(c, esquerda - 12, trechos)
    if r.topos:
        solo = r.topos[-1]
        meio = (solo.a_z if em_x else solo.b_z) / 2
        _cota_h(c, px(-meio), px(meio), pz(z) + 20, pz(z) + 2,
                f"{'a' if em_x else 'b'}_z = {n(2 * meio)} m")
    if corte.cava and r.escavacao:
        fora = max(s for s, _ in corte.cava)
        _cota_h(c, px(lado), px(fora), pz(z) + 48, pz(z) + 2,
                f"folga {n(r.escavacao.folga_usada)} m")
    for x in r.cunha.lados if r.cunha else ():
        if x.lado[1] != corte.eixo:
            continue
        s = 1 if x.lado[0] == "+" else -1
        a, b = sorted((px(s * lado), px(s * (lado + x.p))))
        _cota_h(c, a, b, pz(corte.terreno) - 16, pz(corte.terreno) - 2, f"p {n(x.p)} m")
        # Do lado de dentro, sobre a aba, onde nada mais é escrito.
        c.create_text(px(s * lado) - s * 8, pz(corte.terreno + x.hs / 2),
                      text=f"hs {n(x.hs)} m", anchor="e" if s > 0 else "w",
                      fill=tema.PETROLEO, font=FONTE_COTA)
