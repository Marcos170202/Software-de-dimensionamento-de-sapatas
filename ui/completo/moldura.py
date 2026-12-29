"""
moldura.py
----------
Moldura da janela principal, no padrão do painel de projetos da Veiga: barra
lateral com o emblema e as etapas, e faixa de ferramentas em grupos. Só
aciona o que `app.py` lhe entrega; não lê dados nem calcula.
"""
from __future__ import annotations

import tkinter as tk
from collections.abc import Callable, Sequence
from tkinter import ttk

from . import tema
from .imagens import imagem

ETAPAS = (("geometria", "Geometria"), ("cargas", "Cargas"), ("solo", "Solo"),
          ("armaduras", "Armaduras"), ("resultados", "Resultados"),
          ("criterios", "Critérios"))
SEPARADA = 5
"""Critérios não é um passo: fica abaixo de uma linha e sem número."""

SITUACOES = {"neutro": "selo_neutro", "ok": "selo_ok", "erro": "selo_erro",
             "alerta": "selo_alerta"}


class BarraLateral(tk.Frame):
    """Emblema, navegação pelas etapas e situação do cálculo — esta
    última fica à vista também enquanto se editam os dados."""

    def __init__(self, master: tk.Misc, ao_escolher: Callable[[int], None]
                 ) -> None:
        super().__init__(master, bg=tema.PETROLEO_ESCURO)
        tk.Frame(self, bg=tema.OURO, width=3).pack(side="right", fill="y")
        self._emblema = tk.Label(self, bg=tema.PETROLEO_ESCURO, bd=0)
        self._emblema.pack(side="top", pady=(14, 10))
        tk.Frame(self, bg=tema.OURO_APAGADO, height=1).pack(side="top", fill="x")

        menu = tk.Frame(self, bg=tema.PETROLEO_ESCURO)
        menu.pack(side="top", fill="x", pady=(10, 0))
        self.botoes: list[ttk.Button] = []
        self._filetes: list[tk.Frame] = []
        for i, _ in enumerate(ETAPAS):
            if i == SEPARADA:
                tk.Frame(menu, bg=tema.OURO_APAGADO, height=1).pack(
                    fill="x", padx=14, pady=8)
            linha = tk.Frame(menu, bg=tema.PETROLEO_ESCURO)
            linha.pack(fill="x", pady=1)
            filete = tk.Frame(linha, bg=tema.PETROLEO_ESCURO, width=3)
            filete.pack(side="left", fill="y")
            botao = ttk.Button(linha, style="Nav.TButton",
                               command=lambda i=i: ao_escolher(i))
            botao.pack(side="left", fill="x", expand=True)
            self._filetes.append(filete)
            self.botoes.append(botao)

        self._quadro = tk.Frame(self, bg=tema.PETROLEO_ESCURO)
        self._quadro.pack(side="bottom", fill="x", pady=(0, 12))
        tk.Frame(self._quadro, bg=tema.OURO_APAGADO, height=1).pack(
            fill="x", pady=(0, 10))
        self._titulo = tk.Label(self._quadro, bg=tema.PETROLEO_ESCURO,
                                fg=tema.CREME, compound="left",
                                font=tema.FONTE_SECAO)
        self._detalhe = tk.Label(self._quadro, bg=tema.PETROLEO_ESCURO,
                                 fg=tema.OURO_CLARO, font=tema.FONTE_PEQUENA,
                                 justify="left")
        self.compacta: bool | None = None
        self._ativa = 0
        self._situacao = ("neutro", "Não calculado", "")
        self.compactar(False)

    def compactar(self, compacta: bool) -> None:
        """Em janela estreita, só ícones com o nome embaixo."""
        if compacta == self.compacta:
            return
        self.compacta = compacta
        self._emblema.configure(image=imagem(
            self, "emblema_compacto" if compacta else "emblema"),
            padx=10 if compacta else 12)
        self.marcar(self._ativa)
        self.definir_situacao(*self._situacao)

    def marcar(self, ativa: int) -> None:
        self._ativa = ativa
        for i, (chave, nome) in enumerate(ETAPAS):
            sel = i == ativa
            self.botoes[i].configure(
                image=imagem(self, f"nav_{chave}" + ("_ativo" if sel else "")),
                text=self._texto(i),
                compound="top" if self.compacta else "left",
                style=("NavAtiva" if sel else "Nav")
                + ("Compacta" if self.compacta else "") + ".TButton")
            self._filetes[i].configure(
                bg=tema.OURO if sel else tema.PETROLEO_ESCURO)

    def _texto(self, i: int) -> str:
        nome = ETAPAS[i][1]
        if self.compacta:
            return nome
        return f"        {nome}" if i == SEPARADA else f"  {i + 1}   {nome}"

    def definir_situacao(self, estado: str, titulo: str,
                         detalhe: str = "") -> None:
        self._situacao = (estado, titulo, detalhe)
        self._titulo.pack_forget()
        self._detalhe.pack_forget()
        self._titulo.configure(image=imagem(self, SITUACOES[estado]),
                               text="" if self.compacta else f"  {titulo}")
        if self.compacta:
            self._titulo.pack()
            return
        self._titulo.pack(anchor="w", padx=16)
        if detalhe:
            self._detalhe.configure(text=detalhe)
            self._detalhe.pack(anchor="w", padx=16, pady=(3, 0))


class FaixaFerramentas(ttk.Frame):
    """Botões com ícone, reunidos em grupos com o nome embaixo."""

    def __init__(self, master: tk.Misc, grupos: Sequence[
            tuple[str, Sequence[tuple[str, str, Callable[[], None]]]]]) -> None:
        super().__init__(master, style="Faixa.TFrame", padding=(6, 4, 6, 2))
        self.botoes: dict[str, ttk.Button] = {}
        for i, (grupo, itens) in enumerate(grupos):
            if i:
                tk.Frame(self, bg=tema.BORDA, width=1).pack(
                    side="left", fill="y", padx=5, pady=(4, 6))
            quadro = ttk.Frame(self, style="Faixa.TFrame")
            quadro.pack(side="left", fill="y")
            ttk.Label(quadro, text=grupo, style="Grupo.TLabel").pack(
                side="bottom")
            for icone, texto, comando in itens:
                botao = ttk.Button(
                    quadro, text=texto, image=imagem(self, f"faixa_{icone}"),
                    compound="top", command=comando,
                    style=("FaixaOuro" if icone == "calcular" else "Faixa")
                    + ".TButton")
                botao.pack(side="left", padx=1)
                self.botoes[icone] = botao


class BarraDeEstado(ttk.Frame):
    """Uma linha acima das etapas: se o resultado corresponde aos dados, o botão
    que confere e o envio da etapa aberta para o memorial."""

    def __init__(self, master: tk.Misc, ao_verificar: Callable[[], None],
                 ao_enviar: Callable[[], None], automatico: tk.BooleanVar) -> None:
        super().__init__(master, style="Painel.TFrame", padding=(10, 3))
        self.botao_enviar = ttk.Button(self, style="Barra.TButton",
                                       command=ao_enviar)
        self.botao_enviar.pack(side="right")
        self._selo = ttk.Label(self, style="Painel.TLabel")
        self._selo.pack(side="left")
        ttk.Button(self, text="Verificar valores", style="Barra.TButton",
                   command=ao_verificar).pack(side="left", padx=(12, 8))
        ttk.Checkbutton(self, text="Atualizar sozinho", variable=automatico
                        ).pack(side="left")
        self.situacao("neutro", "Ainda não calculado")

    def situacao(self, estado: str, texto: str) -> None:
        self._selo.configure(image=imagem(self, SITUACOES[estado]),
                             text=f"  {texto}", compound="left")

    @property
    def texto(self) -> str:
        return str(self._selo.cget("text")).strip()

    def envio(self, modulo: str | None, enviado: bool) -> None:
        """`modulo` da etapa aberta; `None` se ela não tem o que enviar."""
        if modulo is None:
            self.botao_enviar.pack_forget()
            return
        self.botao_enviar.configure(
            text=f"✓ {modulo} no memorial" if enviado
            else f"Enviar {modulo} para o memorial")
        self.botao_enviar.pack(side="right")
