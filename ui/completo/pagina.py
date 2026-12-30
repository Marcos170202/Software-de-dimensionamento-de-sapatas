"""
pagina.py
---------
Peças comuns às páginas dos módulos: `Pagina` tem o conteúdo e, sempre à
direita e com a mesma largura, a coluna de opções, que se recolhe num clique.
O que se usa pouco fica em "Mais opções", fechado ao abrir.
"""
from __future__ import annotations

import tkinter as tk
from collections.abc import Callable, Sequence
from tkinter import ttk

from . import tema
from .simbolos import rotular

LARGURA_OPCOES = 248
MOSTRAR, OCULTAR = "‹", "›"
MAIS = "Mais opções"


def _recolhidas(widget: tk.Misc) -> tk.BooleanVar:
    """A mesma escolha para todas as páginas da janela."""
    raiz = widget._root()
    if not hasattr(raiz, "_opcoes_recolhidas"):
        raiz._opcoes_recolhidas = tk.BooleanVar(raiz, False)
    return raiz._opcoes_recolhidas


def quebrar_na_largura(quadro: tk.Misc, rotulo) -> None:
    """Quebra o texto na largura do quadro.

    A folga e o passo evitam um laço sem fim: nova quebra muda a largura que o
    rótulo pede, que muda o quadro em 1 px, que pediria outra quebra."""
    atual = [0]

    def ajustar(evento) -> None:
        largura = max(evento.width - 40, 200) // 16 * 16
        if largura != atual[0]:
            atual[0] = largura
            rotulo.configure(wraplength=largura)

    quadro.bind("<Configure>", ajustar, add="+")


class Pagina(ttk.Frame):
    FOLGA = (8, 6)
    """Espaço antes e depois de cada grupo de opções."""

    def __init__(self, master: tk.Misc) -> None:
        super().__init__(master, style="Painel.TFrame")
        self.opcoes = ttk.Frame(self, style="Painel.TFrame", width=LARGURA_OPCOES,
                                padding=(14, 4, 6, 4))
        self.opcoes.pack(side="right", fill="y")
        self.opcoes.pack_propagate(False)
        # A tira do botão não sai do lugar: só a coluna abre e fecha.
        self._tira = ttk.Frame(self, style="Painel.TFrame")
        self._tira.pack(side="right", fill="y")
        self.b_recolher = ttk.Button(self._tira, text=OCULTAR, width=2,
                                     style="Recolher.TButton",
                                     command=self._trocar_recolhidas)
        self.b_recolher.pack(side="top", fill="y", expand=True)
        self._recolhidas = _recolhidas(self)
        self._recolhidas.trace_add("write", lambda *_: self._recolher())
        self._recolher()
        self._mais: ttk.Frame | None = None
        tk.Frame(self, bg=tema.BORDA_CARTAO, width=1).pack(side="right", fill="y")
        self.area = ttk.Frame(self, style="Painel.TFrame")
        self.area.pack(side="left", fill="both", expand=True)

    # -------------------------------------------------------------- recolher
    def _trocar_recolhidas(self) -> None:
        self._recolhidas.set(not self._recolhidas.get())

    def _recolher(self) -> None:
        """Vale para todas as páginas: quem quer só o desenho não precisa
        fechar a coluna uma por uma."""
        fechada = self._recolhidas.get()
        self.b_recolher.configure(text=MOSTRAR if fechada else OCULTAR)
        if fechada:
            self.opcoes.pack_forget()
        else:
            self.opcoes.pack(side="right", fill="y", before=self._tira)

    def mais_opcoes(self) -> None:
        """Daqui em diante, os grupos novos ficam atrás de "Mais opções"."""
        self.b_mais = ttk.Button(self.opcoes, text=f"▸ {MAIS}",
                                 style="Mais.TButton", command=self.abrir_mais)
        self.b_mais.pack(fill="x", pady=(8, 2))
        self._mais = ttk.Frame(self.opcoes, style="Painel.TFrame")

    def abrir_mais(self) -> None:
        if self._mais.winfo_manager():
            self._mais.pack_forget()
        else:
            self._mais.pack(fill="x")
        aberta = bool(self._mais.winfo_manager())
        self.b_mais.configure(text=f"{'▾' if aberta else '▸'} {MAIS}")

    def grupo(self, titulo: str) -> ttk.Frame:
        """Um bloco da coluna de opções."""
        f = ttk.Frame(self._mais or self.opcoes, style="Painel.TFrame")
        f.pack(fill="x", pady=self.FOLGA)
        ttk.Label(f, text=titulo, style="Secao.TLabel").pack(anchor="w",
                                                             pady=(0, 3))
        return f

    def escolha(self, titulo: str, var: tk.StringVar,
                itens: Sequence[tuple[str, str]],
                ao_mudar: Callable[[], None], em_linha: bool = False
                ) -> list[ttk.Radiobutton]:
        """Uma opção entre várias, com a atual sempre visível."""
        f = self.grupo(titulo)
        botoes = []
        for texto, valor in itens:
            b = ttk.Radiobutton(f, text=texto, value=valor, variable=var,
                                command=ao_mudar)
            if em_linha:
                b.pack(side="left", padx=(0, 6))
            else:
                b.pack(anchor="w", pady=2)
            botoes.append(b)
        return botoes

    def escolha_com_indices(self, titulo: str, var: tk.StringVar,
                            itens: Sequence[tuple[str, str]],
                            ao_mudar: Callable[[], None]) -> list[ttk.Radiobutton]:
        """Como `escolha`, para nomes com subscrito."""
        f = self.grupo(titulo)
        botoes = []
        for texto, valor in itens:
            linha = ttk.Frame(f, style="Painel.TFrame")
            linha.pack(anchor="w", pady=1)
            b = ttk.Radiobutton(linha, value=valor, variable=var, command=ao_mudar)
            b.pack(side="left")
            nome = rotular(linha, text=texto, style="Painel.TLabel",
                           font=tema.FONTE_PEQUENA)
            nome.pack(side="left")
            nome.bind("<Button-1>", lambda _e, b=b: b.invoke())
            botoes.append(b)
        return botoes

    def marcas(self, titulo: str, itens: Sequence[tuple[str, tk.BooleanVar,
                                                       Callable[[], None]]]
               ) -> list[ttk.Checkbutton]:
        f = self.grupo(titulo)
        botoes = []
        for texto, var, ao_mudar in itens:
            b = ttk.Checkbutton(f, text=texto, variable=var, command=ao_mudar)
            b.pack(anchor="w", pady=2)
            botoes.append(b)
        return botoes

    def camera(self, mudar: Callable[[str], None],
               vistas: Sequence[tuple[str, str]] = (
                   ("Perspectiva", "iso"), ("Planta", "topo"), ("Frente", "frente"),
                   ("Lado", "lado"))) -> list[ttk.Button]:
        """As vistas prontas, em duas linhas."""
        f = ttk.Frame(self.grupo("Vista"), style="Painel.TFrame")
        f.pack(fill="x")
        botoes = []
        for i, (texto, nome) in enumerate(vistas):
            b = ttk.Button(f, text=texto, style="Barra.TButton",
                           command=lambda n=nome: mudar(n))
            b.grid(row=i // 2, column=i % 2, sticky="ew", padx=(0, 4), pady=2)
            f.columnconfigure(i % 2, weight=1, uniform="vista")
            botoes.append(b)
        return botoes


class Legenda(ttk.Frame):
    """Quadradinho com a cor e o texto, um item por linha."""

    def __init__(self, master: tk.Misc) -> None:
        super().__init__(master, style="Painel.TFrame")
        self._itens: list[tuple[str, str]] = []

    def mostrar(self, itens: list[tuple[str, str]]) -> None:
        if itens == self._itens:
            return
        self._itens = itens
        for filho in self.winfo_children():
            filho.destroy()
        for i, (cor, texto) in enumerate(itens):
            tk.Frame(self, bg=cor, width=11, height=11, highlightthickness=1,
                     highlightbackground="#4A5554").grid(row=i, column=0, pady=3)
            rotular(self, text=texto, style="Painel.TLabel",
                    font=tema.FONTE_PEQUENA, wraplength=LARGURA_OPCOES - 48,
                    justify="left").grid(row=i, column=1, sticky="w", padx=(7, 0))
