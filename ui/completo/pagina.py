"""
pagina.py
---------
Peças comuns às páginas dos módulos: `Pagina` tem o conteúdo e, sempre à
direita e com a mesma largura, a coluna de opções.
"""
from __future__ import annotations

import tkinter as tk
from collections.abc import Callable, Sequence
from tkinter import ttk

from . import tema
from .simbolos import rotular

LARGURA_OPCOES = 248


class Pagina(ttk.Frame):
    FOLGA = (8, 6)
    """Espaço antes e depois de cada grupo de opções."""

    def __init__(self, master: tk.Misc) -> None:
        super().__init__(master, style="Painel.TFrame")
        self.opcoes = ttk.Frame(self, style="Painel.TFrame", width=LARGURA_OPCOES,
                                padding=(14, 4, 6, 4))
        self.opcoes.pack(side="right", fill="y")
        self.opcoes.pack_propagate(False)
        tk.Frame(self, bg=tema.BORDA_CARTAO, width=1).pack(side="right", fill="y")
        self.area = ttk.Frame(self, style="Painel.TFrame")
        self.area.pack(side="left", fill="both", expand=True)

    def grupo(self, titulo: str) -> ttk.Frame:
        """Um bloco da coluna de opções."""
        f = ttk.Frame(self.opcoes, style="Painel.TFrame")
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
