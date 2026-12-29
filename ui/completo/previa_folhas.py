"""
previa_folhas.py
----------------
Mostra na tela as folhas de `Folhas`, uma embaixo da outra: é o mesmo desenho
que o PDF leva, só que traçado num `Canvas`.
"""
from __future__ import annotations

import math
import struct
import tkinter as tk
import zlib
from tkinter import font as tkfont
from tkinter import ttk

from . import tema
from .folhas import (
    ITALICO,
    MONO,
    MONO_NEGRITO,
    NEGRITO,
    NORMAL,
    SERIFA,
    SIMBOLO,
    Area,
    Circulo,
    Folha,
    Folhas,
    Imagem,
    Linha,
    Texto,
    png,
)

MARGEM = 14                 # entre as folhas [px]
LARGURA_MAXIMA = 900        # de uma folha A4 [px]
_FAMILIAS = {NORMAL: ("Arial", "normal", "roman"),
             NEGRITO: ("Arial", "bold", "roman"),
             ITALICO: ("Arial", "normal", "italic"),
             SERIFA: ("Times New Roman", "bold", "roman"),
             MONO: ("Courier New", "normal", "roman"),
             MONO_NEGRITO: ("Courier New", "bold", "roman"),
             SIMBOLO: ("Arial", "normal", "roman")}


def _hex(cor) -> str:
    return "" if cor is None else "#" + "".join(
        f"{round(min(max(c, 0), 1) * 255):02x}" for c in cor)


class PreviaFolhas(ttk.Frame):
    """As folhas na largura da tela, desenhadas só quando aparecem."""

    def __init__(self, master: tk.Misc) -> None:
        super().__init__(master, style="Painel.TFrame")
        self.canvas = c = tk.Canvas(self, bg="#D9D5CB", highlightthickness=0)
        self.barra = ttk.Scrollbar(self, orient="vertical", command=self._rolar)
        c.configure(yscrollcommand=self._ao_rolar)
        self.barra.pack(side="right", fill="y")
        c.pack(side="left", fill="both", expand=True)
        self.folhas: Folhas | None = None
        self.mensagem = ""
        self.ao_mudar_pagina = lambda _atual, _total: None
        self._posicoes: list[tuple[float, float, float]] = []
        self._altura_da_folha = 1.0
        self._prontas: set[int] = set()
        self._fontes: dict[tuple[str, int], tuple[tkfont.Font, int]] = {}
        self._imagens: dict[tuple[str, int, int], tk.PhotoImage] = {}
        c.bind("<Configure>", lambda _e: self._dispor())
        for evento, passo in (("<Button-4>", -3), ("<Button-5>", 3)):
            c.bind(evento, lambda _e, p=passo: self.canvas.yview_scroll(p, "units"))
        c.bind("<MouseWheel>", lambda e: self.canvas.yview_scroll(
            -3 if e.delta > 0 else 3, "units"))
        for tecla, args in (("<Prior>", (-1, "pages")), ("<Next>", (1, "pages")),
                            ("<Up>", (-3, "units")), ("<Down>", (3, "units"))):
            c.bind(tecla, lambda _e, a=args: self.canvas.yview_scroll(*a))
        c.bind("<Button-1>", lambda _e: c.focus_set())

    # --------------------------------------------------------------- conteúdo
    def mostrar(self, folhas: Folhas) -> None:
        """Troca as folhas sem sair do lugar em que o usuário está lendo; se nada
        mudou, nem redesenha."""
        if self.folhas is not None and self.folhas.paginas == folhas.paginas:
            return
        self.folhas = folhas
        self._dispor()

    def esvaziar(self, mensagem: str) -> None:
        self.folhas, self.mensagem = None, mensagem
        self._dispor()

    def _dispor(self) -> None:
        c = self.canvas
        lugar = self._lugar()
        c.delete("all")
        self._prontas.clear()
        self._posicoes = []
        larg = c.winfo_width()
        if self.folhas is None:
            c.configure(scrollregion=(0, 0, larg, c.winfo_height()))
            c.create_text(larg / 2, 60, text=self.mensagem, fill=tema.TEXTO_FRACO,
                          font=tema.FONTE, width=max(larg - 60, 200))
            self.ao_mudar_pagina(0, 0)
            return
        if larg < 60:
            return
        y = MARGEM
        for folha in self.folhas.paginas:
            # A prancha A3 deitada também cabe na largura.
            px = min(larg - 2 * MARGEM,
                     LARGURA_MAXIMA if folha.largura < 300 else 10_000)
            escala = px / folha.largura
            x = (larg - px) / 2
            c.create_rectangle(x + 2, y + 2, x + px + 2, y + folha.altura * escala
                               + 2, fill="#B9B4A8", outline="")
            c.create_rectangle(x, y, x + px, y + folha.altura * escala,
                               fill="#ffffff", outline="#B9B4A8")
            self._posicoes.append((x, y, escala))
            y += folha.altura * escala + MARGEM
        c.configure(scrollregion=(0, 0, larg, y), yscrollincrement=20)
        self._voltar(lugar, y)
        self._pintar_visiveis()

    def _lugar(self) -> tuple[int, float]:
        """Folha no alto da tela e quanto dela já passou, de 0 a 1."""
        if not self._posicoes:
            return 0, 0.0
        alto = self.canvas.canvasy(0)
        n = max((i for i, p in enumerate(self._posicoes) if p[1] - MARGEM <= alto),
                default=0)
        passo = self._altura_da_folha
        return n, (alto - self._posicoes[n][1] + MARGEM) / passo

    def _voltar(self, lugar: tuple[int, float], total: float) -> None:
        n, parte = lugar
        _, y, escala = self._posicoes[min(n, len(self._posicoes) - 1)]
        self._altura_da_folha = 297.0 * escala
        self.canvas.yview_moveto(
            max(y - MARGEM + parte * self._altura_da_folha, 0) / total)

    # ---------------------------------------------------------------- rolagem
    def _rolar(self, *args) -> None:
        self.canvas.yview(*args)

    def _ao_rolar(self, a: str, b: str) -> None:
        self.barra.set(a, b)
        self._pintar_visiveis()

    def ir_para(self, pagina: int) -> None:
        """`pagina` a partir de 1."""
        if self._posicoes:
            total = float(self.canvas.cget("scrollregion").split()[3])
            y = self._posicoes[min(pagina, len(self._posicoes)) - 1][1]
            self.canvas.yview_moveto((y - MARGEM) / total)

    def _pintar_visiveis(self) -> None:
        if not self._posicoes or self.folhas is None:
            return
        c = self.canvas
        alto = c.canvasy(0)
        baixo = alto + c.winfo_height()
        atual = 1
        for i, (x, y, escala) in enumerate(self._posicoes):
            folha = self.folhas.paginas[i]
            fim = y + folha.altura * escala
            if y <= (alto + baixo) / 2:
                atual = i + 1
            if fim >= alto and y <= baixo and i not in self._prontas:
                self._prontas.add(i)
                self._pintar(folha, x, y, escala)
        self.ao_mudar_pagina(atual, len(self._posicoes))

    # ---------------------------------------------------------------- desenho
    def _fonte(self, letra: str, pt: float, escala: float
               ) -> tuple[tkfont.Font, int]:
        px = max(round(pt * 25.4 / 72 * escala), 1)
        if (letra, px) not in self._fontes:
            familia, peso, forma = _FAMILIAS[letra]
            f = tkfont.Font(self, family=familia, size=-px, weight=peso,
                            slant=forma)
            self._fontes[letra, px] = f, f.metrics("descent")
        return self._fontes[letra, px]

    def _pintar(self, folha: Folha, x0: float, y0: float, s: float) -> None:
        c, pe = self.canvas, y0 + folha.altura * s

        def pontos(pts) -> list[float]:
            return [v for px, py in pts for v in (x0 + px * s, pe - py * s)]
        for i in folha.itens:
            if isinstance(i, Texto):
                r = math.radians(i.rotacao)
                co, si = math.cos(r), math.sin(r)
                for t in i.trechos:
                    fonte, desce = self._fonte(t.fonte, t.tamanho, s)
                    # Linha de base do trecho; o Tk ancora pelo pé da fonte.
                    bx = x0 + (i.x + t.dx * co - t.dy * si) * s
                    by = pe - (i.y + t.dx * si + t.dy * co) * s
                    c.create_text(bx + desce * si, by + desce * co, text=t.texto,
                                  anchor="sw", fill=_hex(i.cor), font=fonte,
                                  angle=i.rotacao)
            elif isinstance(i, Linha):
                c.create_line(pontos(i.pontos), fill=_hex(i.cor),
                              width=max(i.espessura * s, 1),
                              dash=(8, 3, 2, 3) if i.tracejado else ())
            elif isinstance(i, Area):
                c.create_polygon(pontos(i.pontos), fill=_hex(i.preenchimento),
                                 outline=_hex(i.contorno),
                                 width=max(i.espessura * s, 1)
                                 if i.contorno else 0)
            elif isinstance(i, Circulo):
                c.create_oval(pontos(((i.x - i.raio, i.y + i.raio),
                                      (i.x + i.raio, i.y - i.raio))),
                              fill=_hex(i.preenchimento), outline=_hex(i.contorno),
                              width=max(i.espessura * s, 1) if i.contorno else 0)
            elif isinstance(i, Imagem):
                c.create_image(x0 + i.x * s, pe - i.y * s, anchor="sw",
                               image=self._imagem(i.nome, round(i.largura * s),
                                                  round(i.altura * s)))

    def _imagem(self, nome: str, larg: int, alt: int) -> tk.PhotoImage:
        if (nome, larg, alt) not in self._imagens:
            for chave in [k for k in self._imagens if k[0] == nome]:
                del self._imagens[chave]        # a tela mudou de largura
            self._imagens[nome, larg, alt] = tk.PhotoImage(
                master=self, data=_reduzir(png(nome), larg, alt), format="PPM")
        return self._imagens[nome, larg, alt]


def _reduzir(dados: bytes, larg: int, alt: int) -> bytes:
    """PNG de paleta em PPM do tamanho pedido, com a média dos pontos (o Tk só
    reduz por números inteiros, e o brasão ficaria serrilhado)."""
    w, h, bits = struct.unpack(">IIB", dados[16:25])
    paleta, fluxo, i = b"", b"", 8
    while i < len(dados):
        tam, tipo = struct.unpack(">I4s", dados[i:i + 8])
        corpo = dados[i + 8:i + 8 + tam]
        if tipo == b"PLTE":
            paleta = corpo
        elif tipo == b"IDAT":
            fluxo += corpo
        i += 12 + tam
    cru, passo = zlib.decompress(fluxo), (w * bits + 7) // 8
    linhas, anterior = [], bytearray(passo)
    for y in range(h):
        filtro = cru[y * (passo + 1)]
        linha = bytearray(cru[y * (passo + 1) + 1:(y + 1) * (passo + 1)])
        for x in range(passo if filtro else 0):
            esq = linha[x - 1] if x else 0
            cima, canto = anterior[x], anterior[x - 1] if x else 0
            if filtro == 1:
                soma = esq
            elif filtro == 2:
                soma = cima
            elif filtro == 3:
                soma = (esq + cima) // 2
            else:
                p = esq + cima - canto
                soma = min((esq, cima, canto), key=lambda v: abs(p - v))
            linha[x] = (linha[x] + soma) & 255
        anterior = linha
        mascara = (1 << bits) - 1
        linhas.append([(linha[x * bits // 8] >> (8 - bits - x * bits % 8)) & mascara
                       for x in range(w)])
    cores = [tuple(paleta[k:k + 3]) for k in range(0, len(paleta), 3)]
    # Dois pontos de amostra por lado bastam para a média.
    xs = [[min(int((x + d) * w / larg), w - 1) for d in (0.25, 0.75)]
          for x in range(larg)]
    saida = bytearray()
    for y in range(alt):
        a, b = (linhas[min(int((y + d) * h / alt), h - 1)] for d in (0.25, 0.75))
        for e, d in xs:
            quatro = cores[a[e]], cores[a[d]], cores[b[e]], cores[b[d]]
            saida += bytes(sum(k) // 4 for k in zip(*quatro))
    return f"P6 {larg} {alt} 255\n".encode() + bytes(saida)
