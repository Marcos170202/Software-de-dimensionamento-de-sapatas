"""
pintura_suave.py
----------------
Pintor dos desenhos com bordas suaves e transparência. O canvas do Tk pinta
serrilhado e sem transparência; aqui as formas vão para uma imagem maior que a
tela, reduzida no fim, e só os textos continuam sendo itens do canvas.

Tem a mesma interface do `PoolCanvas` do núcleo, que é o que se usa se a
biblioteca Pillow não estiver instalada.
"""
from __future__ import annotations

import math
import tkinter as tk
from collections.abc import Sequence
from itertools import pairwise

from calc_core.sapata_isolada.pintura import PoolCanvas

from .barras3d import Tubo, formas

try:
    from PIL import Image, ImageDraw
except ImportError:             # sem Pillow: o desenho sai como antes
    Image = None  # type: ignore[assignment]

FINO, RAPIDO = 3, 2
"""Ampliação da imagem parada e durante o giro."""
ESPERA_MS = 140


class PoolSimples(PoolCanvas):
    """Sem Pillow. O que seria transparente fica só no contorno."""

    suave = False

    def poligono(self, pontos, preenchimento, contorno="", largura=1,
                 alfa: float = 1.0) -> None:
        if alfa >= 1.0:
            super().poligono(pontos, preenchimento, contorno, largura)
        elif contorno:
            self.polilinha([*pontos, *pontos[:2]], contorno, largura)

    def tubo(self, t: Tubo) -> None:
        c = self.canvas
        for f in formas(t, c.winfo_width(), c.winfo_height()):
            if f[0] == "p":
                super().poligono(f[1], f[2])
            else:
                self.polilinha(*f[1:])


class PoolSuave(PoolCanvas):
    suave = True

    def __init__(self, canvas) -> None:
        super().__init__(canvas)
        self._formas: list[tuple] = []
        self._item: int | None = None
        self._foto = None
        self._espera: str | None = None
        self._traduzir = getattr(canvas, "traduzir", lambda _tipo, kw: kw)

    def iniciar(self) -> None:
        super().iniciar()
        self._formas = []

    def poligono(self, pontos: Sequence[float], preenchimento: str,
                 contorno: str = "", largura: float = 1,
                 alfa: float = 1.0) -> None:
        cor = self._traduzir("polygon", {"fill": preenchimento,
                                         "outline": contorno})
        self._formas.append(("p", list(pontos), cor["fill"], cor["outline"],
                             largura, alfa))

    def polilinha(self, pontos: Sequence[float], cor: str, largura: float = 1,
                  tracejado=None) -> None:
        if len(pontos) >= 4:
            cor = self._traduzir("line", {"fill": cor})["fill"]
            self._formas.append(("l", list(pontos), cor, largura, tracejado))

    def tubo(self, t: Tubo) -> None:
        self._formas.append(("b", t))

    def finalizar(self) -> None:
        super().finalizar()
        # Enquanto se gira, qualidade menor; parou, a imagem fina.
        if self._espera is None:
            self._pintar(FINO)
        else:
            self.canvas.after_cancel(self._espera)
            self._pintar(RAPIDO)
        self._espera = self.canvas.after(ESPERA_MS, self._afinar)
        self._fino = self._escala == FINO

    def _afinar(self) -> None:
        self._espera = None
        if not self._fino and self._item is not None:
            self._pintar(FINO)

    def limpar(self) -> None:
        super().limpar()
        self._formas = []
        self._item = self._foto = None

    # -------------------------------------------------------------- imagem
    def _abertas(self, largura: int, altura: int, leve: bool):
        """As formas, com cada tubo aberto nas faixas e nervuras dele."""
        for forma in self._formas:
            if forma[0] != "b":
                yield forma
                continue
            for tipo, pontos, cor, *larg in formas(forma[1], largura, altura, leve):
                yield (tipo, pontos, cor, "", 1, 1.0) if tipo == "p" else (
                    tipo, pontos, cor, larg[0], None)

    def imagem(self, largura: int, altura: int, s: int):
        """As formas do quadro numa imagem do Pillow."""
        im = Image.new("RGB", (largura * s, altura * s),
                       _rgb(str(self.canvas.cget("background"))))
        d = ImageDraw.Draw(im, "RGBA")
        for forma in self._abertas(largura, altura, s < FINO):
            pts = [(x * s, y * s) for x, y in zip(forma[1][::2], forma[1][1::2],
                                                  strict=False)]
            if forma[0] == "p":
                _, _, cheio, contorno, larg, alfa = forma
                if cheio:
                    d.polygon(pts, fill=(*_rgb(cheio), round(255 * alfa)))
                if contorno and contorno != cheio:
                    d.line([*pts, pts[0]], fill=_rgb(contorno),
                           width=max(round(larg * s), 1), joint="curve")
            else:
                _, _, cor, larg, tracejado = forma
                w = max(round(larg * s), 1)
                for trecho in _tracos(pts, tracejado, s) if tracejado else (pts,):
                    d.line(trecho, fill=_rgb(cor), width=w, joint="curve")
        return im.reduce(s) if s > 1 else im

    def _pintar(self, s: int) -> None:
        c = self.canvas
        self._escala = s
        largura, altura = max(c.winfo_width(), 2), max(c.winfo_height(), 2)
        im = self.imagem(largura, altura, s)
        # PPM: o Tk lê direto, sem o módulo ImageTk (que nem toda instalação tem).
        self._foto = tk.PhotoImage(master=c, format="ppm", data=(
            b"P6 %d %d 255 " % (largura, altura)) + im.tobytes())
        if self._item is None:
            self._item = c.create_image(0, 0, anchor="nw")
        c.itemconfigure(self._item, image=self._foto)
        c.tag_lower(self._item)


def _rgb(cor: str) -> tuple[int, int, int]:
    if len(cor) == 4:
        cor = "#" + "".join(2 * x for x in cor[1:])
    return int(cor[1:3], 16), int(cor[3:5], 16), int(cor[5:7], 16)


def _tracos(pts, padrao, s: int):
    """Divide a linha nos traços de `padrao` (cheio, vazio, ...), em pixels."""
    padrao = [max(v, 1) * s for v in padrao]
    padrao = padrao if len(padrao) > 1 else padrao * 2
    i, resta, atual, saida = 0, padrao[0], [pts[0]], []
    for (x0, y0), (x1, y1) in pairwise(pts):
        comp = math.hypot(x1 - x0, y1 - y0)
        pos = 0.0
        while comp - pos > 1e-6:
            passo = min(resta, comp - pos)
            pos, resta = pos + passo, resta - passo
            p = (x0 + (x1 - x0) * pos / comp, y0 + (y1 - y0) * pos / comp)
            atual.append(p)
            if resta <= 1e-6:
                if i % 2 == 0:
                    saida.append(atual)
                i, atual = i + 1, [p]
                resta = padrao[i % len(padrao)]
    if i % 2 == 0 and len(atual) > 1:
        saida.append(atual)
    return saida


def pool_de(canvas) -> PoolCanvas:
    return PoolSimples(canvas) if Image is None else PoolSuave(canvas)


def suavizar(pintor):
    """Troca o pintor de um desenho do núcleo pelo suave."""
    pintor.pool = pool_de(pintor.canvas)
    return pintor


def suavizar_canvas(c: tk.Canvas) -> tk.Canvas:
    """Para os desenhos feitos item a item: o que se desenha em `c` continua
    sendo item do canvas, mas as formas saem de cena e dão lugar à imagem suave
    delas. Os textos ficam por cima, como estavam."""
    if Image is None:
        return c
    pool = PoolSuave(c)
    pool._traduzir = lambda _tipo, kw: kw       # a cor já vem traduzida
    escondidos: set[int] = set()
    pedido: list[str] = []

    def pedir() -> None:
        if not pedido:
            pedido.append(c.after_idle(pintar))

    def pintar() -> None:
        pedido.clear()
        pool.iniciar()
        for i in c.find_all():
            tipo = c.type(i)
            if tipo in ("text", "image", "window") or (
                    i not in escondidos and c.itemcget(i, "state") == "hidden"):
                continue
            _registrar(pool, c, i, tipo)
            escondidos.add(i)
            alterar(i, state="hidden")
        pool._pintar(FINO)

    criar = {t: getattr(c, f"create_{t}")
             for t in ("line", "polygon", "rectangle", "oval")}
    apagar, alterar = c.delete, c.itemconfigure

    def delete(*itens) -> None:
        pedir()     # antes do Tk marcar a tela: evita mostrar a versão serrilhada
        apagar(*itens)
        if "all" in itens:
            escondidos.clear()
            pool._item = None

    for tipo, original in criar.items():
        def novo(*a, _f=original, **kw):
            pedir()
            return _f(*a, **kw)
        setattr(c, f"create_{tipo}", novo)
    c.delete = delete
    return c


def _registrar(pool: PoolSuave, c: tk.Canvas, i: int, tipo: str) -> None:
    pts = c.coords(i)
    larg = float(c.itemcget(i, "width") or 1)
    traco = tuple(int(v) for v in c.itemcget(i, "dash").split()) or None
    cor = _hex(c, c.itemcget(i, "fill"))
    if tipo == "line":
        if cor:
            pool.polilinha(pts, cor, larg, traco)
            _setas(pool, c, i, pts, cor)
        return
    if tipo == "rectangle":
        x0, y0, x1, y1 = pts
        pts = [x0, y0, x1, y0, x1, y1, x0, y1]
    elif tipo == "oval":
        x0, y0, x1, y1 = pts
        pts = [v for k in range(24) for v in (
            (x0 + x1) / 2 + (x1 - x0) / 2 * math.cos(k * math.pi / 12),
            (y0 + y1) / 2 + (y1 - y0) / 2 * math.sin(k * math.pi / 12))]
    contorno = _hex(c, c.itemcget(i, "outline"))
    if cor:
        pool.poligono(pts, cor, "" if traco else contorno, larg)
    if contorno and (traco or not cor):
        pool.polilinha([*pts, *pts[:2]], contorno, larg, traco)


def _setas(pool: PoolSuave, c: tk.Canvas, i: int, pts, cor: str) -> None:
    onde = c.itemcget(i, "arrow")
    pontas = [((pts[2], pts[3]), (pts[0], pts[1]))] if onde in ("first", "both") else []
    if onde in ("last", "both"):
        pontas.append(((pts[-4], pts[-3]), (pts[-2], pts[-1])))
    if not pontas:
        return
    a, b, asa = (float(v) for v in str(c.itemcget(i, "arrowshape")).split())
    for (x0, y0), (x1, y1) in pontas:
        m = math.hypot(x1 - x0, y1 - y0) or 1.0
        ux, uy = (x1 - x0) / m, (y1 - y0) / m
        pool.poligono([x1, y1, x1 - ux * b - uy * asa, y1 - uy * b + ux * asa,
                       x1 - ux * a, y1 - uy * a,
                       x1 - ux * b + uy * asa, y1 - uy * b - ux * asa], cor)


def _hex(c: tk.Canvas, cor: str) -> str:
    if not cor or cor.startswith("#"):
        return cor
    return "#" + "".join(f"{v >> 8:02x}" for v in c.winfo_rgb(cor))
