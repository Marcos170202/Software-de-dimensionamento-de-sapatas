"""
painel_modulo.py
----------------
O que os módulos à parte da sapata (Pilarete e Melhoramento) têm em comum na versão
de mesa: a faixa de aviso, as páginas com rolagem, o campo com o "?", a tabela de
resultado e o memorial em texto. Só há janela aqui.
"""
from __future__ import annotations

import tkinter as tk
from collections.abc import Callable, Sequence
from tkinter import filedialog, ttk
from typing import Any

from . import tema
from .pagina import quebrar_na_largura
from .pilarete import ESCOLHA, NAO, SIM, Campo
from .simbolos import inserir, quadro, rotular

LARGURA_CARTAO = 470


class Ajuda:
    """O balão do "?": um só, por cima da página, sem empurrar os campos. Fecha no
    mesmo "?", em outro, com Esc ou com um clique em qualquer lugar."""

    LARGURA = 330

    def __init__(self, dono: tk.Misc) -> None:
        self.dono = dono
        self.botao: tk.Misc | None = None
        self.balao: tk.Frame | None = None

    def criar(self, pai: tk.Misc, texto: str | Callable[[], str]) -> ttk.Button:
        """`texto` pode ser uma função, se ele depende do que já foi calculado."""
        def ler() -> str:
            return texto if isinstance(texto, str) else texto()
        botao = ttk.Button(pai, text="?", width=2, style="Ajuda.TButton")
        botao.configure(command=lambda: self.alternar(botao, ler()))
        botao.ajuda = ler()
        return botao

    def alternar(self, botao: tk.Misc, texto: str) -> None:
        era_este = self.botao is botao
        self.fechar()
        if era_este:
            return
        self.botao = botao
        self.balao = tk.Frame(self.dono, bg=tema.FUNDO_CAMPO, highlightthickness=1,
                              highlightbackground=tema.OURO_ESCURO)
        rotular(self.balao, text=texto, background=tema.FUNDO_CAMPO,
                foreground=tema.TEXTO, wraplength=self.LARGURA, justify="left",
                font=tema.FONTE).pack(padx=12, pady=10)
        self.balao.update_idletasks()
        x = botao.winfo_rootx() - self.dono.winfo_rootx() + botao.winfo_width() + 6
        y = botao.winfo_rooty() - self.dono.winfo_rooty()
        x = min(x, self.dono.winfo_width() - self.balao.winfo_reqwidth() - 8)
        y = min(y, self.dono.winfo_height() - self.balao.winfo_reqheight() - 8)
        self.balao.place(x=max(x, 4), y=max(y, 4))
        self.balao.lift()

    def fechar(self) -> None:
        if self.balao is not None:
            self.balao.destroy()
        self.balao = self.botao = None

    def clique(self, evento: tk.Event) -> None:
        if self.balao is not None and evento.widget is not self.botao:
            self.fechar()


def rolavel(pai: ttk.Notebook, titulo: str) -> ttk.Frame:
    """Uma página com rolagem vertical, que só aparece se faltar altura."""
    aba = ttk.Frame(pai, style="Painel.TFrame")
    pai.add(aba, text=titulo)
    visor = tk.Canvas(aba, bg=tema.FUNDO, highlightthickness=0)
    barra = ttk.Scrollbar(aba, orient="vertical", command=visor.yview)
    visor.configure(yscrollcommand=barra.set)
    # O lugar da barra fica reservado: ela aparecer não estreita os campos.
    faixa = ttk.Frame(aba, width=16)
    faixa.pack(side="right", fill="y")
    visor.pack(side="left", fill="both", expand=True)
    dentro = ttk.Frame(visor, padding=(10, 8))
    item = visor.create_window((0, 0), window=dentro, anchor="nw")

    def ajustar(_evento: tk.Event | None = None) -> None:
        visor.itemconfigure(item, width=visor.winfo_width())
        visor.configure(scrollregion=visor.bbox("all"))
        if dentro.winfo_reqheight() > visor.winfo_height():
            barra.place(in_=faixa, relwidth=1, relheight=1)
            barra.lift()
        else:
            barra.place_forget()
            visor.yview_moveto(0)

    def rolar(passo: int) -> None:
        if barra.winfo_manager():
            visor.yview_scroll(passo, "units")
    dentro.bind("<Configure>", ajustar)
    visor.bind("<Configure>", ajustar)
    aba.rolar = rolar
    aba.visor = visor
    return dentro


class PainelDeModulo(ttk.Frame):
    """Quem herda define `modelo`, com `estado`, e `_editar(chave, valor)`."""

    modelo: Any

    def __init__(self, master: tk.Misc, faixa: str, sobre: str) -> None:
        super().__init__(master, style="Painel.TFrame")
        self._preenchendo = False
        self.ajuda = Ajuda(self)
        self.vars: dict[str, tk.StringVar] = {}
        self.controles: dict[str, list[tuple[tk.Widget, str]]] = {}
        aviso = tk.Frame(self, bg=tema.FUNDO_AVISO)
        aviso.pack(side="top", fill="x")
        rotular(aviso, text=faixa, background=tema.FUNDO_AVISO,
                foreground=tema.AMARELO, font=tema.FONTE_SECAO).pack(
            side="left", padx=(12, 4), pady=5)
        self.ajuda.criar(aviso, sobre).pack(side="left")
        self.abas = ttk.Notebook(self, style="Principal.TNotebook")
        self.abas.pack(side="top", fill="both", expand=True)

    def _ligar_eventos(self) -> None:
        """Depois de montadas as páginas."""
        self.abas.bind("<<NotebookTabChanged>>", self._mudar_pagina, add="+")
        self.bind_all("<ButtonPress-1>", self.ajuda.clique, add="+")
        self.bind_all("<Escape>", lambda _e: self.ajuda.fechar(), add="+")
        for evento, passo in (("<Button-4>", -2), ("<Button-5>", 2)):
            self.bind_all(evento, lambda e, q=passo: self._rolar(e, q), add="+")
        self.bind_all("<MouseWheel>",
                      lambda e: self._rolar(e, -2 if e.delta > 0 else 2), add="+")

    def _mudar_pagina(self, _evento: tk.Event | None = None) -> None:
        self.ajuda.fechar()

    def _editar(self, chave: str, valor: Any) -> None:
        raise NotImplementedError

    def _rolar(self, evento: tk.Event, passo: int) -> None:
        if str(evento.widget).startswith(str(self)):
            aba = self.nametowidget(self.abas.select())
            if hasattr(aba, "rolar"):
                self.ajuda.fechar()
                aba.rolar(passo)

    # ------------------------------------------------------------- campos
    def _cartao(self, pai: ttk.Frame, titulo: str) -> ttk.LabelFrame:
        f = quadro(pai, titulo)
        f.columnconfigure(0, weight=1)
        return f

    def _campo(self, f: ttk.Frame, linha: int, c: Campo) -> int:
        """Nome, "?" e controle; a nota fixa na linha de baixo. Devolve a próxima
        linha."""
        var = self.vars[c.chave] = tk.StringVar(self, self.modelo.estado[c.chave])
        var.trace_add("write", lambda *_: self._editar(c.chave, var.get()))
        controles: list[tuple[tk.Widget, str]] = []
        largo = c.tipo == "texto"
        if c.tipo == "marca":
            alvo = ttk.Checkbutton(f, text=c.nome, variable=var, onvalue=SIM,
                                   offvalue="")
            alvo.grid(row=linha, column=0, columnspan=3, sticky="w", padx=8, pady=3)
            controles.append((alvo, "normal"))
        else:
            rotular(f, text=c.nome, style="Painel.TLabel", wraplength=330,
                    justify="left").grid(row=linha, column=0, sticky="w",
                                         padx=(10, 4), pady=3,
                                         columnspan=1 if c.tipo == "lista" else 2)
        if c.ajuda:
            self.ajuda.criar(f, self._ajuda_de(c)).grid(row=linha, column=3, padx=(4, 8))
        if c.tipo in ("num", "texto"):
            alvo = ttk.Entry(f, textvariable=var, width=11,
                             justify="left" if largo else "right")
            controles.append((alvo, "normal"))
            if largo:
                linha += 1
                alvo.grid(row=linha, column=0, columnspan=4, sticky="ew", padx=10,
                          pady=(0, 6))
            else:
                alvo.grid(row=linha, column=2, sticky="e", pady=3)
        elif c.tipo == "lista":
            alvo = self._lista(f, c, var)
            alvo.grid(row=linha, column=1, columnspan=2, sticky="e", pady=3)
            controles.append((alvo, "readonly"))
        elif c.tipo == "pergunta":
            par = ttk.Frame(f, style="Painel.TFrame")
            par.grid(row=linha, column=2, sticky="e", pady=3)
            for texto, valor in (("Sim", SIM), ("Não", NAO)):
                b = ttk.Radiobutton(par, text=texto, value=valor, variable=var)
                b.pack(side="left", padx=(8, 0))
                controles.append((b, "normal"))
        self.controles[c.chave] = controles
        if c.nota:
            linha += 1
            self._nota(f, linha, c.nota)
        return linha + 1

    def _ajuda_de(self, c: Campo) -> str | Callable[[], str]:
        return c.ajuda

    def _opcoes_de(self, c: Campo) -> tuple[tuple[str, str], ...]:
        """As opções da lista agora; podem depender de outro campo."""
        return c.opcoes

    def _lista(self, f: ttk.Frame, c: Campo, var: tk.StringVar) -> ttk.Combobox:
        """Mostra o nome e guarda o valor do núcleo; vazia, mostra "Escolha"."""
        nomes = dict(c.opcoes)
        valores = {nome: valor for valor, nome in c.opcoes}
        largura = min(max(len(x) for x in valores) + 1, 34)
        lista = ttk.Combobox(f, state="readonly", width=largura)
        lista.configure(postcommand=lambda: lista.configure(
            values=[nome for _, nome in self._opcoes_de(c)]))
        lista.configure(values=list(valores))

        def mostrar(*_args: object) -> None:
            lista.set(nomes.get(var.get(), ESCOLHA))
        lista.bind("<<ComboboxSelected>>", lambda _e: var.set(valores[lista.get()]))
        self._sem_roda(lista)
        var.trace_add("write", mostrar)
        mostrar()
        return lista

    def _sem_roda(self, lista: ttk.Combobox) -> None:
        """A roda do mouse rola a página, não troca a escolha."""
        for evento in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            lista.bind(evento, lambda e: (self._rolar(e, -2 if getattr(e, "delta", 0) > 0
                                                      or e.num == 4 else 2), "break")[1])

    def _nota(self, f: ttk.Frame, linha: int, texto: str) -> None:
        rotular(f, text=texto, style="PainelFraco.TLabel", font=tema.FONTE_PEQUENA,
                wraplength=LARGURA_CARTAO - 40, justify="left").grid(
            row=linha, column=0, columnspan=4, sticky="w", padx=10, pady=(0, 5))

    # ---------------------------------------------------------- resultado
    def _texto(self, f: ttk.Frame, texto: str, cor: str,
               fonte: object = tema.FONTE) -> None:
        rotulo = rotular(f, dinamico=True, text=texto, style="Painel.TLabel",
                         foreground=cor, font=fonte, justify="left", wraplength=900)
        rotulo.pack(anchor="w", pady=(0, 6))
        quebrar_na_largura(f, rotulo)

    def _tabela(self, f: ttk.Frame, colunas: Sequence[str],
                linhas: Sequence[Sequence[str]], cores: dict[str, str],
                pesos: Sequence[int]) -> ttk.Frame:
        """A última coluna é a situação, com a cor dela, se estiver em `cores`."""
        t = ttk.Frame(f, style="Painel.TFrame")
        t.pack(fill="x", pady=(4, 12))
        for coluna, nome in enumerate(colunas):
            t.columnconfigure(coluna, weight=pesos[coluna], uniform="t")
            rotular(t, text=nome, style="PainelFraco.TLabel",
                    font=tema.FONTE_SECAO).grid(row=0, column=coluna, sticky="w",
                                                padx=(0, 16), pady=(0, 4))
        for i, linha in enumerate(linhas):
            tk.Frame(t, bg=tema.BORDA_CARTAO, height=1).grid(
                row=2 * i + 1, column=0, columnspan=len(colunas), sticky="ew")
            for coluna, texto in enumerate(linha):
                cor = cores.get(texto) if coluna == len(linha) - 1 else None
                rotular(t, text=texto, style="Painel.TLabel",
                        font=tema.FONTE_SECAO if cor else tema.FONTE,
                        foreground=cor or tema.TEXTO).grid(
                    row=2 * i + 2, column=coluna, sticky="w", padx=(0, 16), pady=3)
        return t

    def _memorial(self, f: ttk.Frame, titulo: str, texto: str) -> None:
        linha = ttk.Frame(f, style="Painel.TFrame")
        linha.pack(fill="x", pady=(8, 4))
        ttk.Label(linha, text=titulo, style="Secao.TLabel").pack(
            side="left")
        ttk.Button(linha, text="Salvar", style="Barra.TButton",
                   command=lambda: self._salvar(titulo, texto)).pack(side="right")
        ttk.Button(linha, text="Copiar", style="Barra.TButton",
                   command=lambda: self._copiar(texto)).pack(side="right", padx=6)
        self.caixa = tk.Text(f, height=14, wrap="word", bg=tema.FUNDO_CAMPO,
                             fg=tema.TEXTO, relief="flat", font=tema.FONTE,
                             highlightthickness=1, padx=10, pady=8,
                             highlightbackground=tema.BORDA_CARTAO)
        inserir(self.caixa, texto, literal=True)
        self.caixa.configure(state="disabled")
        self.caixa.pack(fill="x")

    def _copiar(self, texto: str) -> None:
        self.clipboard_clear()
        self.clipboard_append(texto)

    def _salvar(self, titulo: str, texto: str) -> None:
        caminho = filedialog.asksaveasfilename(
            title=f"Salvar: {titulo}", defaultextension=".txt",
            filetypes=[("Texto", "*.txt")])
        if caminho:
            with open(caminho, "w", encoding="utf-8") as arquivo:
                arquivo.write(texto)
