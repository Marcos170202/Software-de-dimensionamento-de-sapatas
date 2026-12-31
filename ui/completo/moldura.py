"""
moldura.py
----------
Moldura da janela principal, no padrão do painel de projetos da Veiga: barra
lateral com o emblema e os módulos, faixa de comandos e o cabeçalho do módulo
aberto. Só aciona o que `app.py` lhe entrega; não lê dados nem calcula.
"""
from __future__ import annotations

import tkinter as tk
from collections.abc import Callable, Sequence
from tkinter import ttk

from . import tema
from .imagens import imagem

ETAPAS = (("geometria", "Geometria"), ("cargas", "Cargas"), ("solo", "Solo"),
          ("armaduras", "Armaduras"), ("resultados", "Resultados"),
          ("geotecnia", "Geotecnia"), ("modelo3d", "Desenhos"),
          ("memorial", "Memorial"),
          ("criterios", "Critérios"), ("pilarete", "Pilarete"),
          ("melhoramento", "Melhoramento"))
SEPARADA = 8
"""Critérios, Pilarete e Melhoramento não são passos da sapata: ficam abaixo de uma
linha e sem número."""
PILARETE, MELHORAMENTO = 9, 10

SITUACOES = {"neutro": "selo_neutro", "ok": "selo_ok", "erro": "selo_erro",
             "alerta": "selo_alerta"}

NOME = "Basis"


class BarraLateral(tk.Frame):
    """Emblema, navegação pelas etapas e situação do cálculo — esta
    última fica à vista também enquanto se editam os dados."""

    def __init__(self, master: tk.Misc, ao_escolher: Callable[[int], None]
                 ) -> None:
        super().__init__(master, bg=tema.PETROLEO_ESCURO)
        tk.Frame(self, bg=tema.OURO, width=3).pack(side="right", fill="y")
        self._emblema = tk.Label(self, bg=tema.PETROLEO_ESCURO, bd=0)
        self._emblema.pack(side="top", pady=(10, 8))
        tk.Frame(self, bg=tema.OURO_APAGADO, height=1).pack(side="top", fill="x")
        tk.Label(self, text=NOME, bg=tema.PETROLEO_ESCURO, fg=tema.OURO,
                 font=tema.FONTE_TITULO).pack(side="top", pady=(8, 6))
        tk.Frame(self, bg=tema.OURO_APAGADO, height=1).pack(side="top", fill="x")

        menu = tk.Frame(self, bg=tema.PETROLEO_ESCURO)
        menu.pack(side="top", fill="x", pady=(6, 0))
        self.botoes: list[ttk.Button] = []
        self._filetes: list[tk.Frame] = []
        for i, _ in enumerate(ETAPAS):
            if i == SEPARADA:
                tk.Frame(menu, bg=tema.OURO_APAGADO, height=1).pack(
                    fill="x", padx=14, pady=5)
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
        self._quadro.pack(side="bottom", fill="x", pady=(0, 8))
        tk.Frame(self._quadro, bg=tema.OURO_APAGADO, height=1).pack(
            fill="x", pady=(0, 8))
        self._titulo = tk.Label(self._quadro, bg=tema.PETROLEO_ESCURO,
                                fg=tema.CREME, compound="left",
                                font=tema.FONTE_SECAO)
        self._detalhe = tk.Label(self._quadro, bg=tema.PETROLEO_ESCURO,
                                 fg=tema.OURO_CLARO, font=tema.FONTE_PEQUENA,
                                 justify="left")
        self.compacta: bool | None = None
        self._ativa = 0
        self._situacao = ("neutro", "Não calculado", "")
        self._outra: tuple[str, str, str] | None = None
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
        self._escrever(*(self._outra or self._situacao))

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
        return f"        {nome}" if i >= SEPARADA else f"  {i + 1}   {nome}"

    def definir_situacao(self, estado: str, titulo: str,
                         detalhe: str = "") -> None:
        """A situação da sapata. Com outra no lugar, fica guardada."""
        self._situacao = (estado, titulo, detalhe)
        self._escrever(*(self._outra or self._situacao))

    def no_lugar(self, outra: tuple[str, str, str] | None) -> None:
        """A situação do módulo aberto, se ele não for da sapata."""
        self._outra = outra
        self._escrever(*(outra or self._situacao))

    def _escrever(self, estado: str, titulo: str, detalhe: str) -> None:
        self._titulo.configure(image=imagem(self, SITUACOES[estado]),
                               text="" if self.compacta else f"  {titulo}")
        # O detalhe ocupa a linha dele mesmo vazio: o quadro não muda de altura.
        self._detalhe.configure(text=detalhe)
        if self.compacta:
            self._detalhe.pack_forget()
            self._titulo.pack(anchor="center", padx=0)
        else:
            self._titulo.pack(anchor="w", padx=16)
            self._detalhe.pack(anchor="w", padx=16, pady=(3, 0))


class FaixaFerramentas(ttk.Frame):
    """Uma linha só: comandos que valem para o programa todo. O que é de um
    módulo fica no módulo."""

    def __init__(self, master: tk.Misc, grupos: Sequence[
            Sequence[tuple[str, str, Callable[[], None]]]]) -> None:
        super().__init__(master, style="Faixa.TFrame", padding=(8, 5))
        self.botoes: dict[str, ttk.Button] = {}
        for grupo in grupos:
            for icone, texto, comando in grupo:
                botao = ttk.Button(
                    self, text=f" {texto}", image=imagem(self, f"faixa_{icone}"),
                    compound="left", command=comando,
                    style=("FaixaOuro" if icone == "calcular" else "Faixa")
                    + ".TButton")
                botao.pack(side="left", padx=1)
                self.botoes[icone] = botao
            tk.Frame(self, bg=tema.BORDA, width=1).pack(
                side="left", fill="y", padx=8, pady=4)


class BarraDeEstado(ttk.Frame):
    """Se o resultado corresponde aos dados, e o botão que confere."""

    def __init__(self, master: tk.Misc, ao_verificar: Callable[[], None]) -> None:
        super().__init__(master, style="Faixa.TFrame")
        self.botao = ttk.Button(self, style="Barra.TButton", command=ao_verificar,
                                text="Verificar valores", width=18)
        self.botao.pack(side="left", padx=(0, 10))
        # Por último: o texto muda de tamanho e não pode empurrar os botões.
        self._selo = ttk.Label(self, style="TLabel")
        self._selo.pack(side="left", padx=(16, 0))
        self.situacao("neutro", "Ainda não calculado")

    def mostrar(self, selo: bool, botao: str) -> None:
        """O selo é da sapata: some nos módulos que não são dela. Sem `botao`, o
        segundo botão também some."""
        self._selo.pack_forget()
        self.botao.pack_forget()
        if botao:
            self.botao.configure(text=botao)
            self.botao.pack(side="left", padx=(0, 10))
        if selo:
            self._selo.pack(side="left", padx=(16, 0))

    def situacao(self, estado: str, texto: str) -> None:
        self._selo.configure(image=imagem(self, SITUACOES[estado]),
                             text=f"  {texto}", compound="left")

    @property
    def texto(self) -> str:
        return str(self._selo.cget("text")).strip()


DESCRICOES = ("Pilar e dimensões da sapata", "Ações no topo da sapata",
              "Terreno e tensão admissível", "Barras e modelo de cálculo")
LARGURA_TITULO = 158


class Cabecalho(tk.Frame):
    """A linha do módulo aberto: nome, páginas dele e o envio ao memorial.
    Altura e posições não mudam de um módulo para outro."""

    def __init__(self, master: tk.Misc, ao_enviar: Callable[[], None]) -> None:
        super().__init__(master, bg=tema.FUNDO_PAINEL, height=46)
        self.pack_propagate(False)
        tk.Frame(self, bg=tema.BORDA_CARTAO, height=1).pack(side="bottom",
                                                            fill="x")
        titulo = tk.Frame(self, bg=tema.FUNDO_PAINEL, width=LARGURA_TITULO)
        titulo.pack(side="left", fill="y")
        titulo.pack_propagate(False)
        self.titulo = tk.Label(titulo, bg=tema.FUNDO_PAINEL, fg=tema.PETROLEO,
                               font=tema.FONTE_MODULO, anchor="w")
        self.titulo.pack(side="left", padx=(16, 0))
        self.botao_enviar = ttk.Button(self, style="Barra.TButton",
                                       command=ao_enviar)
        self._paginas = tk.Frame(self, bg=tema.FUNDO_PAINEL)
        self._paginas.pack(side="left", fill="y")
        self.botoes: list[ttk.Button] = []
        self._filetes: list[tk.Frame] = []
        self._caderno: ttk.Notebook | None = None

    def definir(self, indice: int, caderno: ttk.Notebook | None) -> None:
        self.titulo.configure(text=ETAPAS[indice][1])
        for filho in self._paginas.winfo_children():
            filho.destroy()
        self.botoes, self._filetes, self._caderno = [], [], caderno
        if caderno is None:
            ttk.Label(self._paginas, text=DESCRICOES[indice],
                      style="PainelFraco.TLabel").pack(side="left", padx=8)
            return
        for i in range(caderno.index("end")):
            coluna = tk.Frame(self._paginas, bg=tema.FUNDO_PAINEL)
            coluna.pack(side="left", fill="y", padx=1)
            filete = tk.Frame(coluna, bg=tema.FUNDO_PAINEL, height=3)
            filete.pack(side="bottom", fill="x", padx=8)
            botao = ttk.Button(coluna, style="Pagina.TButton",
                               command=lambda i=i: caderno.select(i))
            botao.pack(side="top", fill="both", expand=True)
            self.botoes.append(botao)
            self._filetes.append(filete)
        if not getattr(caderno, "_no_cabecalho", False):
            caderno._no_cabecalho = True
            caderno.bind("<<NotebookTabChanged>>",
                         lambda _e: self.marcar(caderno), add="+")
        self.marcar(caderno)

    def marcar(self, caderno: ttk.Notebook) -> None:
        if caderno is not self._caderno:
            return
        atual = caderno.index("current")
        for i, botao in enumerate(self.botoes):
            botao.configure(text=caderno.tab(i, "text"), style=(
                "PaginaAtiva" if i == atual else "Pagina") + ".TButton")
            self._filetes[i].configure(
                bg=tema.OURO if i == atual else tema.FUNDO_PAINEL)

    def envio(self, modulo: str | None, enviado: bool) -> None:
        """`modulo` da etapa aberta; `None` se ela não tem o que enviar."""
        if modulo is None:
            self.botao_enviar.pack_forget()
            return
        self.botao_enviar.configure(text="✓ No memorial" if enviado
                                    else "Enviar para o memorial")
        self.botao_enviar.pack(side="right", padx=12)
