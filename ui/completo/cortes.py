"""
cortes.py
---------
Os cortes X e Y da sapata, separados da vista 3D: fôrma, camadas, barras e
cotas. A posição de cada plano é a mesma do corte aberto no modelo 3D
(`Planos`), e mover um move o outro. Só desenha; as medidas vêm do núcleo.
"""
from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from tkinter import font as tkfont
from tkinter import ttk

from . import tema
from .peca import (
    COR_AGUA,
    COR_CONTORNO,
    CORES_ARMADURA,
    SOBRA_ARRANQUE,
    Peca,
    legenda_no_rodape,
    misturar,
    secao,
)
from .simbolos import com_simbolos, rotular

FONTE = ("Segoe UI", 8)
FONTE_COTA = ("Segoe UI Semibold", 9)
# corte -> (eixo do plano, eixo que corre no papel)
EIXOS = {"X": (1, 0), "Y": (0, 1)}


class Planos:
    """Posição dos dois planos de corte, comum ao 3D e aos cortes."""

    def __init__(self, master: tk.Misc) -> None:
        self.x = tk.DoubleVar(master, 0.0)      # plano do corte Y
        self.y = tk.DoubleVar(master, 0.0)      # plano do corte X
        self.limites = (0.5, 0.5)
        self._ouvintes: list[Callable[[], None]] = []
        for var in (self.x, self.y):
            var.trace_add("write", lambda *_: self._avisar())

    def ouvir(self, aviso: Callable[[], None]) -> None:
        self._ouvintes.append(aviso)

    def _avisar(self) -> None:
        for aviso in self._ouvintes:
            aviso()

    def var(self, corte: str) -> tk.DoubleVar:
        return self.y if corte == "X" else self.x

    def ajustar(self, a: float, b: float) -> None:
        """Nova sapata: mantém os planos, dentro das dimensões dela."""
        self.limites = (a / 2, b / 2)
        for var, lim in ((self.x, a / 2), (self.y, b / 2)):
            novo = max(-lim, min(lim, var.get()))
            if novo != var.get():
                var.set(novo)


class DesenhoCorte:
    """Um corte num canvas; redesenha ao mudar de tamanho."""

    def __init__(self, canvas: tk.Canvas, corte: str, planos: Planos,
                 com_legenda: bool) -> None:
        self.canvas, self.corte, self.planos = canvas, corte, planos
        self.com_legenda = com_legenda
        self.peca: Peca | None = None
        self._medidor = tkfont.Font(root=canvas, font=FONTE)
        canvas.bind("<Configure>", lambda e: self.desenhar())
        planos.ouvir(self.desenhar)

    def definir(self, peca: Peca) -> None:
        self.peca = peca
        self.desenhar()

    def desenhar(self) -> None:
        c, p = self.canvas, self.peca
        if p is None:
            return
        c.delete("all")
        W, H = max(c.winfo_width(), 120), max(c.winfo_height(), 120)
        normal, corre = EIXOS[self.corte]
        pos = self.planos.var(self.corte).get()
        comp = (p.a, p.b)[corre]

        rodape = legenda_no_rodape(
            p.legenda_barras(), W, H,
            lambda x, y, t: c.create_text(x, y, text=t, anchor="w",
                                          fill=tema.TEXTO, font=FONTE),
            lambda x0, y0, x1, y1, cor: c.create_rectangle(
                x0, y0, x1, y1, fill=cor, outline=COR_CONTORNO),
            self._medidor.measure) if self.com_legenda else 0

        # Escala única nas duas direções, com lugar reservado para as cotas.
        folga = 0.14 * comp
        z_fundo, z_cima = p.z_base - 0.16 * p.m["hf"], p.z_pilar + SOBRA_ARRANQUE
        esq, dir_, cima, baixo = 78, 104, 8, 34 + rodape
        esc = max(min((W - esq - dir_) / (comp + 2 * folga),
                      (H - cima - baixo) / (z_cima - z_fundo)), 5.0)
        x_meio = esq + (W - esq - dir_) / 2
        y_cima = cima + ((H - cima - baixo) - esc * (z_cima - z_fundo)) / 2

        def px(s: float) -> float:
            return x_meio + s * esc

        def pz(z: float) -> float:
            return y_cima + (z_cima - z) * esc

        x0, x1 = px(-comp / 2 - folga), px(comp / 2 + folga)
        for z0, z1, cor in p.faixas(z_fundo):
            c.create_rectangle(x0, pz(z1), x1, pz(z0), fill=cor, outline="")
        c.create_line(x0, pz(0), x1, pz(0), fill=tema.TEXTO, width=2)
        na = p.m.get("nivel_agua")
        if na is not None and -na > z_fundo:
            c.create_line(x0, pz(-na), x1, pz(-na), fill=COR_AGUA, width=2,
                          dash=(6, 3))
            c.create_text(x0 + 4, pz(-na) - 7, text="N.A.", anchor="w",
                          fill=misturar(COR_AGUA, "#000000", 0.3), font=FONTE)

        no_pilar = False
        for s in (*p.concreto, p.pilar):
            f = secao(s, normal, pos)
            if f:
                no_pilar = no_pilar or s is p.pilar
                c.create_polygon([v for q in f for v in (px(q[corre]), pz(q[2]))],
                                 fill=s.cor, outline=COR_CONTORNO, width=1.4)
        self._em_vista(px, pz, normal, corre, no_pilar)
        self._barras(px, pz, esc, normal, corre, pos, no_pilar)
        self._cotas(px, pz, esc, comp, x0, x1, z_fundo)

    def _em_vista(self, px, pz, normal, corre, no_pilar: bool) -> None:
        """O pilar que ficou fora do plano, em tracejado."""
        if no_pilar:
            return
        p = self.peca
        meio = (p.m["ap"], p.m["bp"])[corre] / 2
        self.canvas.create_rectangle(px(-meio), pz(p.z_pilar), px(meio),
                                     pz(p.z_topo), outline="#7D8886", dash=(4, 3))

    def _barras(self, px, pz, esc, normal, corre, pos, no_pilar: bool) -> None:
        c = self.canvas
        ao_longo, secoes, arranques = [], [], []
        for b in self.peca.barras:
            if b.grupo == "arranque":
                arranques.append(b)
            elif b.pontos[0][normal] == b.pontos[-1][normal]:
                ao_longo.append(b)
            else:
                secoes.append(b)
        # As barras de canto do pilar só existem no corte que passa por ele.
        vistas = {round(b.pontos[0][corre], 6): b for b in arranques}
        for b in vistas.values() if no_pilar else ():
            self._barra(b, px, pz, esc, corre)
        if ao_longo:        # a barra mais próxima do plano
            self._barra(min(ao_longo, key=lambda b: abs(b.pontos[0][normal] - pos)),
                        px, pz, esc, corre)
        for b in secoes:
            r = max(2.6, b.phi * esc / 2)
            x, y = px(b.pontos[0][corre]), pz(min(q[2] for q in b.pontos))
            cor = CORES_ARMADURA[b.grupo]
            c.create_oval(x - r, y - r, x + r, y + r, fill=cor,
                          outline=misturar(cor, "#000000", 0.45))

    def _barra(self, b, px, pz, esc, corre) -> None:
        cor = CORES_ARMADURA[b.grupo]
        pontos = [v for q in b.pontos for v in (px(q[corre]), pz(q[2]))]
        w = max(3.0, b.phi * esc)
        for tom, larg in ((misturar(cor, "#000000", 0.4), w + 1.2), (cor, w)):
            self.canvas.create_line(*pontos, fill=tom, width=larg,
                                    joinstyle="round", capstyle="round")

    def _cotas(self, px, pz, esc, comp, x0, x1, z_fundo) -> None:
        """Embaixo o lado; à esquerda h_f; à direita h e h_0, em duas linhas."""
        p, nome = self.peca, "ab"[EIXOS[self.corte][1]]
        self._cota_h(px(-comp / 2), px(comp / 2), pz(z_fundo) + 14, pz(z_fundo),
                     f"{nome} = {comp:.2f} m")
        self._cota_v(pz(0), pz(p.z_base), x0 - 12, -1, f"h_f = {p.m['hf']:.2f}")
        if p.m["h"] > p.m["h0"] + 1e-6:
            # `h` escrito acima da linha dele, para não cruzar a de h_0.
            self._cota_v(pz(p.z_topo), pz(p.z_base), x1 + 12, 1,
                         f"h = {p.m['h']:.2f}", alto=pz(p.z_topo))
            if p.m["h0"] * esc > 11:        # menor que isso, só um borrão
                self._cota_v(pz(p.z_aba), pz(p.z_base), x1 + 30, 1,
                             f"h_0 = {p.m['h0']:.2f}")
        else:
            self._cota_v(pz(p.z_topo), pz(p.z_base), x1 + 12, 1,
                         f"h = {p.m['h']:.2f}")

    def _tique(self, x: float, y: float) -> None:
        self.canvas.create_line(x - 4, y + 4, x + 4, y - 4, fill=tema.PETROLEO,
                                width=2)

    def _cota_h(self, xa, xb, y, y_peca, texto) -> None:
        c = self.canvas
        for x in (xa, xb):
            c.create_line(x, y_peca + 2, x, y + 4, fill="#B9C4C3")
        c.create_line(xa, y, xb, y, fill=tema.PETROLEO)
        self._tique(xa, y)
        self._tique(xb, y)
        c.create_text((xa + xb) / 2, y + 11, text=texto, fill=tema.PETROLEO,
                      font=FONTE_COTA)

    def _cota_v(self, ya, yb, x, lado, texto, alto=None) -> None:
        c = self.canvas
        for y in (ya, yb):
            c.create_line(x - lado * 9, y, x + lado * 4, y, fill="#B9C4C3")
        c.create_line(x, ya, x, yb, fill=tema.PETROLEO)
        self._tique(x, ya)
        self._tique(x, yb)
        c.create_text(x + lado * (7 if alto is None else -6),
                      (ya + yb) / 2 if alto is None else alto - 12,
                      text=texto, anchor="w" if lado > 0 else "e",
                      fill=tema.PETROLEO, font=FONTE_COTA)


class PainelCortes(ttk.Frame):
    """Os dois cortes, cada um com o controle que move o plano. Empilhados ao
    lado do 3D dispensam a legenda, que já está nele."""

    def __init__(self, master: tk.Misc, planos: Planos, lado_a_lado: bool) -> None:
        super().__init__(master, style="Painel.TFrame")
        self.planos = planos
        self.desenhos: dict[str, DesenhoCorte] = {}
        self._escalas: dict[str, ttk.Scale] = {}
        self._valores: dict[str, ttk.Label] = {}
        for i, corte in enumerate("XY"):
            quadro = ttk.Frame(self, style="Painel.TFrame")
            linha, coluna = (0, i) if lado_a_lado else (i, 0)
            quadro.grid(row=linha, column=coluna, sticky="nsew", padx=3, pady=3)
            self.rowconfigure(linha, weight=1, uniform="cortes")
            self.columnconfigure(coluna, weight=1, uniform="cortes")
            barra = ttk.Frame(quadro, style="Painel.TFrame")
            barra.pack(fill="x", padx=6, pady=(4, 0))
            ttk.Label(barra, text=f"Corte {corte}", style="Painel.TLabel",
                      foreground=tema.DESTAQUE, font=tema.FONTE_SECAO).pack(
                side="left", padx=(0, 10))
            rotular(barra, text=f"plano em {'y' if corte == 'X' else 'x'} =",
                    style="PainelFraco.TLabel").pack(side="left")
            valor = ttk.Label(barra, text="0.00 m", width=7,
                              style="PainelFraco.TLabel")
            valor.pack(side="left", padx=(4, 6))
            ttk.Button(barra, text="Centro", style="Barra.TButton",
                       command=lambda c=corte: planos.var(c).set(0.0)).pack(
                side="right")
            escala = ttk.Scale(barra, from_=-0.5, to=0.5,
                               variable=planos.var(corte))
            escala.pack(side="left", fill="x", expand=True, padx=(0, 8))
            canvas = com_simbolos(tk.Canvas(quadro, bg=tema.FUNDO_DESENHO,
                                            highlightthickness=0, width=10,
                                            height=10))
            canvas.pack(fill="both", expand=True, padx=4, pady=4)
            self.desenhos[corte] = DesenhoCorte(
                canvas, corte, planos, com_legenda=lado_a_lado)
            self._escalas[corte], self._valores[corte] = escala, valor
        planos.ouvir(self._escrever)

    def _escrever(self) -> None:
        for corte, rotulo in self._valores.items():
            # `+ 0.0` tira o sinal de "-0.00".
            rotulo.configure(
                text=f"{round(self.planos.var(corte).get(), 2) + 0.0:.2f} m")

    def canvases(self) -> list[tk.Canvas]:
        return [d.canvas for d in self.desenhos.values()]

    def atualizar(self, peca: Peca) -> None:
        meio_a, meio_b = self.planos.limites
        self._escalas["X"].configure(from_=-meio_b, to=meio_b)
        self._escalas["Y"].configure(from_=-meio_a, to=meio_a)
        self._escrever()
        for desenho in self.desenhos.values():
            desenho.definir(peca)

    def limpar(self) -> None:
        for desenho in self.desenhos.values():
            desenho.peca = None
