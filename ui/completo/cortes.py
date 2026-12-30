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
from tkinter import ttk

from . import tema
from .pagina import Legenda, Pagina
from .peca import (
    COR_AGUA,
    COR_CONTORNO,
    CORES_ARMADURA,
    SOBRA_ARRANQUE,
    Peca,
    misturar,
    secao,
)
from .pintura_suave import suavizar_canvas
from .simbolos import com_simbolos, rotular

FONTE = ("Segoe UI", 8)
FONTE_COTA = ("Segoe UI Semibold", 9)
# corte -> (eixo do plano, eixo que corre no papel)
EIXOS = {"X": (1, 0), "Y": (0, 1)}

# (largura e deslocamento em fração da bitola, cor misturada, quanto dela)
FAIXAS_BARRA = ((None, 0.0, "#10191A", 0.62), (1.0, 0.0, "#10191A", 0.28),
                (0.74, 0.11, "#10191A", 0.0), (0.42, 0.19, "#ffffff", 0.30),
                (0.15, 0.25, "#ffffff", 0.74))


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

    def __init__(self, canvas: tk.Canvas, corte: str, planos: Planos) -> None:
        self.canvas, self.corte, self.planos = canvas, corte, planos
        self.peca: Peca | None = None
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

        # Escala única nas duas direções, com lugar reservado para as cotas.
        folga = 0.14 * comp
        z_fundo, z_cima = p.z_base - 0.16 * p.m["hf"], p.z_pilar + SOBRA_ARRANQUE
        esq, dir_, cima, baixo = 78, 104, 8, 34
        esc = max(min((W - esq - dir_) / (comp + 2 * folga),
                      (H - cima - baixo) / (z_cima - z_fundo)), 5.0)
        x_meio = esq + (W - esq - dir_) / 2
        y_cima = cima + ((H - cima - baixo) - esc * (z_cima - z_fundo)) / 2

        def px(s: float) -> float:
            return x_meio + s * esc

        def pz(z: float) -> float:
            return y_cima + (z_cima - z) * esc

        c.create_text(14, 16, text=f"Corte {self.corte}", anchor="w",
                      fill=tema.DESTAQUE, font=tema.FONTE_SECAO)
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
        vistas = {round(b.pontos[-1][corre], 6): b for b in arranques}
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
        reta = b.grupo != "arranque"
        for parte, puxa, outra, tom in FAIXAS_BARRA:
            # O brilho vai para o lado de cima (ou da esquerda, nas em pé).
            dx, dy = (0.0, -w * puxa) if reta else (-w * puxa, 0.0)
            self.canvas.create_line(
                *(v + (dy if i % 2 else dx) for i, v in enumerate(pontos)),
                fill=misturar(cor, outra, tom), joinstyle="round",
                width=w + 1.2 if parte is None else max(w * parte, 0.7))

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


class ControlePlanos(ttk.Frame):
    """Move os dois planos. Está nos Cortes e no Modelo 3D: é a mesma posição."""

    def __init__(self, master: tk.Misc, planos: Planos) -> None:
        super().__init__(master, style="Painel.TFrame")
        self.planos = planos
        self._escalas: dict[str, ttk.Scale] = {}
        self._valores: dict[str, ttk.Label] = {}
        self.columnconfigure(0, weight=1)
        for i, corte in enumerate("XY"):
            rotular(self, text=f"Corte {corte}, plano em "
                               f"{'y' if corte == 'X' else 'x'}",
                    style="Painel.TLabel").grid(row=2 * i, column=0, sticky="w",
                                                pady=(4, 0))
            valor = ttk.Label(self, text="0.00 m", width=7, anchor="e",
                              style="PainelFraco.TLabel")
            valor.grid(row=2 * i, column=1, sticky="e", pady=(4, 0))
            escala = ttk.Scale(self, from_=-0.5, to=0.5,
                               variable=planos.var(corte))
            escala.grid(row=2 * i + 1, column=0, columnspan=2, sticky="ew",
                        pady=(2, 4))
            self._escalas[corte], self._valores[corte] = escala, valor
        ttk.Button(self, text="Voltar ao centro", style="Barra.TButton",
                   command=self._centrar).grid(row=4, column=0, columnspan=2,
                                               sticky="w", pady=(4, 0))
        planos.ouvir(self._escrever)

    def _centrar(self) -> None:
        self.planos.x.set(0.0)
        self.planos.y.set(0.0)

    def _escrever(self) -> None:
        for corte, rotulo in self._valores.items():
            # `+ 0.0` tira o sinal de "-0.00".
            rotulo.configure(
                text=f"{round(self.planos.var(corte).get(), 2) + 0.0:.2f} m")

    def ajustar(self) -> None:
        """Curso das barras: o tamanho da sapata."""
        meio_a, meio_b = self.planos.limites
        self._escalas["X"].configure(from_=-meio_b, to=meio_b)
        self._escalas["Y"].configure(from_=-meio_a, to=meio_a)
        self._escrever()


class PainelCortes(Pagina):
    """Página Cortes: os dois, ou um só em tamanho maior."""

    def __init__(self, master: tk.Misc, planos: Planos) -> None:
        super().__init__(master)
        self.desenhos: dict[str, DesenhoCorte] = {}
        for corte in "XY":
            canvas = suavizar_canvas(com_simbolos(tk.Canvas(
                self.area, bg=tema.FUNDO_DESENHO, highlightthickness=0, width=10,
                height=10)))
            self.desenhos[corte] = DesenhoCorte(canvas, corte, planos)
        self.v_ver = tk.StringVar(self, "XY")
        self.escolha("Ver", self.v_ver, (
            ("Os dois cortes", "XY"), ("Só o corte X", "X"),
            ("Só o corte Y", "Y")), self._dispor)
        self._dispor()
        self.controle = ControlePlanos(self.grupo("Posição dos cortes"), planos)
        self.controle.pack(fill="x")
        self.legenda = Legenda(self.grupo("Legenda"))
        self.legenda.pack(anchor="w")

    def _dispor(self) -> None:
        """Um embaixo do outro: a sapata é larga e baixa."""
        for corte, desenho in self.desenhos.items():
            desenho.canvas.pack_forget()
            if corte in self.v_ver.get():
                desenho.canvas.pack(fill="both", expand=True, padx=4, pady=2)

    def canvases(self) -> list[tk.Canvas]:
        return [d.canvas for d in self.desenhos.values()]

    def atualizar(self, peca: Peca) -> None:
        self.controle.ajustar()
        self.legenda.mostrar(peca.legenda())
        for desenho in self.desenhos.values():
            desenho.definir(peca)

    def limpar(self) -> None:
        for desenho in self.desenhos.values():
            desenho.peca = None
