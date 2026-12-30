"""
pagina_blocos.py
----------------
Página "Solo em blocos" do módulo Desenhos: o solo dividido em blocos coloridos
pela tensão, a tabela por camada, os avisos e a animação das combinações.

Tudo o que muda durante a animação (título, tabela, leitura e avisos) tem lugar
e tamanho fixos.
"""
from __future__ import annotations

import time
import tkinter as tk
from tkinter import ttk

from calc_core.sapata_isolada.sapata import ResultadoSapata, Sapata

from . import tema
from .cena_blocos import CenaBlocos
from .cortes import Planos
from .pagina import LARGURA_OPCOES, Pagina
from .papel import fundo_branco
from .simbolos import com_simbolos, rotular
from .solo_em_blocos import (
    COLUNAS,
    ENVOLTORIA,
    GRANDEZAS,
    NOME_ENVOLTORIA,
    PROFUNDIDADES,
    TEXTOS,
    Instante,
    SoloEmBlocos,
    duracao,
    no_instante,
)

QUADRO_MS = 60
ESPERA = 0.3
"""Segundos de cálculo até mostrar o andamento."""
LARGURAS = (120, 170, 80, 120, 80, 120, 170)


class PaginaBlocos(Pagina):
    def __init__(self, master: tk.Misc, planos: Planos) -> None:
        super().__init__(master)
        self.planos = planos
        self.solo: SoloEmBlocos | None = None
        self._dados: tuple[Sapata, ResultadoSapata, dict] | None = None
        self._qual: int | Instante = 0
        self._relogio: str | None = None
        self._inicio = 0.0
        self._ordem: list[int] = []
        self._montar_area()
        self._montar_opcoes()
        planos.ouvir(self._mover_corte)
        self.bind("<Map>", lambda _e: self._preparar())
        self.bind("<Unmap>", lambda _e: self.pausar())

    # -------------------------------------------------------------- montagem
    def _montar_area(self) -> None:
        self.titulo = rotular(self.area, dinamico=True, text=" ",
                              style="Secao.TLabel")
        self.titulo.pack(side="top", anchor="w", padx=12, pady=(6, 0))
        base = ttk.Frame(self.area, style="Painel.TFrame")
        base.pack(side="bottom", fill="x", padx=10, pady=(0, 6))
        self.canvas = fundo_branco(com_simbolos(tk.Canvas(
            self.area, bg=tema.FUNDO_DESENHO, highlightthickness=0)))
        self.canvas.pack(side="top", fill="both", expand=True, padx=4)
        self.cena = CenaBlocos(self.canvas)
        self.canvas.bind("<Configure>", self._ao_mudar_tamanho, add="+")
        self.canvas.bind("<ButtonPress-1>", self._pressionar, add="+")
        self.canvas.bind("<ButtonRelease-1>", self._soltar, add="+")

        lugar = ttk.Frame(base, style="Painel.TFrame", height=26)
        lugar.pack(fill="x")
        lugar.pack_propagate(False)
        self.leitura = rotular(lugar, dinamico=True, text=" ", style="Painel.TLabel",
                               font=tema.FONTE_PEQUENA)
        self.leitura.pack(side="left", pady=4)

        moldura = ttk.Frame(base, style="Painel.TFrame")
        moldura.pack(fill="x")
        colunas = [c.replace("_", "") for c in COLUNAS]
        self.tabela = ttk.Treeview(moldura, columns=colunas, show="headings",
                                   height=3, selectmode="none")
        for i, (c, larg) in enumerate(zip(colunas, LARGURAS, strict=True)):
            lado = "center" if i else "w"
            self.tabela.heading(c, text=c, anchor=lado)
            self.tabela.column(c, width=larg, minwidth=40, anchor=lado)
        barra = ttk.Scrollbar(moldura, orient="vertical", command=self.tabela.yview)
        self.tabela.configure(yscrollcommand=barra.set)
        barra.pack(side="right", fill="y")
        self.tabela.pack(side="left", fill="x", expand=True)

        # Os avisos da combinação têm quadro próprio: não empurram os permanentes.
        moldura = ttk.Frame(base, style="Painel.TFrame", height=104)
        moldura.pack(fill="x", pady=(4, 0))
        moldura.pack_propagate(False)
        moldura.grid_propagate(False)
        moldura.rowconfigure(0, weight=1)
        self.avisos = self._quadro_de_texto(moldura, 0, 4, tema.TEXTO)
        self.notas = self._quadro_de_texto(moldura, 1, 5, tema.TEXTO_FRACO)

    @staticmethod
    def _quadro_de_texto(moldura: ttk.Frame, coluna: int, peso: int, cor: str
                         ) -> tk.Text:
        f = ttk.Frame(moldura, style="Painel.TFrame")
        f.grid(row=0, column=coluna, sticky="nsew", padx=(12 * coluna, 0))
        moldura.columnconfigure(coluna, weight=peso, uniform="textos")
        texto = tk.Text(f, wrap="word", bd=0, highlightthickness=0, width=1,
                        bg=tema.FUNDO_PAINEL, fg=cor, font=tema.FONTE_PEQUENA,
                        state="disabled", cursor="arrow", height=1)
        barra = ttk.Scrollbar(f, orient="vertical", command=texto.yview)
        texto.configure(yscrollcommand=barra.set)
        barra.pack(side="right", fill="y")
        texto.pack(side="left", fill="both", expand=True)
        return texto

    def _montar_opcoes(self) -> None:
        f = self.grupo("Combinação de serviço")
        self.lista = ttk.Combobox(f, state="readonly", width=18)
        self.lista.pack(fill="x")
        self.lista.bind("<<ComboboxSelected>>", self._escolher)
        self.v_grandeza = tk.StringVar(self, "dsigma")
        self._botoes_grandeza = dict(zip(
            (v for _, v in GRANDEZAS), self._radios("Cor dos blocos", GRANDEZAS),
            strict=True))
        self.v_vezes = tk.IntVar(self, 2)
        f = self.grupo("Profundidade")
        for texto, valor in PROFUNDIDADES:
            ttk.Radiobutton(f, text=texto, value=valor, variable=self.v_vezes,
                            command=self._recalcular).pack(side="left", padx=(0, 14))
        self.camera(self._mudar_vista, (
            ("Perspectiva", "iso"), ("Planta", "topo"), ("Corte X", "frente"),
            ("Corte Y", "lado")))

        f = self.grupo("Animação")
        linha = ttk.Frame(f, style="Painel.TFrame")
        linha.pack(fill="x", pady=(0, 4))
        self.b_reproduzir = ttk.Button(linha, text="Reproduzir",
                                       style="Barra.TButton", command=self.reproduzir)
        self.b_pausar = ttk.Button(linha, text="Pausar", style="Barra.TButton",
                                   command=self.pausar, state="disabled")
        for c, b in enumerate((self.b_reproduzir, self.b_pausar)):
            b.grid(row=0, column=c, sticky="ew", padx=(0, 4))
            linha.columnconfigure(c, weight=1, uniform="anima")
        self.v_deformar = tk.BooleanVar(self, True)
        ttk.Checkbutton(f, text="Mostrar a deformação", variable=self.v_deformar,
                        command=self._desenhar).pack(anchor="w", pady=2)
        ttk.Label(f, text="Combinações que entram:", style="PainelFraco.TLabel").pack(
            anchor="w", pady=(2, 2))
        moldura = ttk.Frame(f, style="Painel.TFrame")
        moldura.pack(fill="x")
        self.entram = tk.Listbox(
            moldura, selectmode="multiple", exportselection=False, height=5, bd=0,
            highlightthickness=1, highlightbackground=tema.BORDA, activestyle="none",
            bg=tema.FUNDO_CAMPO, fg=tema.TEXTO, font=tema.FONTE_PEQUENA,
            selectbackground=tema.PETROLEO_FUNDO, selectforeground=tema.TEXTO)
        barra = ttk.Scrollbar(moldura, orient="vertical", command=self.entram.yview)
        self.entram.configure(yscrollcommand=barra.set)
        barra.pack(side="right", fill="y")
        self.entram.pack(side="left", fill="x", expand=True)
        self.entram.bind("<<ListboxSelect>>", lambda _e: self._situar_botoes())
        self.motivo = ttk.Label(f, text="", style="PainelFraco.TLabel",
                                wraplength=LARGURA_OPCOES - 40, justify="left")
        self.motivo.pack(anchor="w", pady=(4, 0))

    def _radios(self, titulo: str, itens) -> list[ttk.Radiobutton]:
        """Como `escolha`, com índices no nome da grandeza."""
        f = self.grupo(titulo)
        botoes = []
        for texto, valor in itens:
            linha = ttk.Frame(f, style="Painel.TFrame")
            linha.pack(anchor="w", pady=1)
            b = ttk.Radiobutton(linha, value=valor, variable=self.v_grandeza,
                                command=self._desenhar)
            b.pack(side="left")
            nome = rotular(linha, text=texto, style="Painel.TLabel",
                           font=tema.FONTE_PEQUENA)
            nome.pack(side="left")
            nome.bind("<Button-1>", lambda _e, b=b: b.invoke())
            botoes.append(b)
        return botoes

    # ----------------------------------------------------------------- dados
    def atualizar(self, sapata: Sapata, res: ResultadoSapata, modelo: dict) -> None:
        """Resultado novo. O cálculo dos blocos espera a página ser aberta."""
        self.pausar()
        self._dados, self.solo = (sapata, res, modelo), None
        if self.winfo_ismapped():
            self._preparar()

    def limpar(self) -> None:
        self.pausar()
        self._dados = self.solo = None
        self.cena.modelo = self.cena.peca = self.cena.malha = None
        self.tabela.delete(*self.tabela.get_children())
        self.titulo.configure(text=" ")
        self.leitura.configure(text=" ")
        self._escrever(self.avisos, [])
        self._escrever(self.notas, [])

    def _preparar(self) -> None:
        if self._dados is None or self.solo is not None:
            return
        sapata, res, modelo = self._dados
        anterior = self.lista.get()
        self.solo = solo = SoloEmBlocos(sapata, res, self.v_vezes.get(),
                                        self._progresso(time.monotonic()))
        self.lista.configure(values=[*solo.nomes, NOME_ENVOLTORIA])
        if anterior in (NOME_ENVOLTORIA, *solo.nomes):
            self._qual = self._indice(anterior)
        else:
            self._qual = solo.inicial
        self.lista.set(solo.titulo(self._qual) if solo.nomes else "")
        for chave, botao in self._botoes_grandeza.items():
            botao.configure(state="normal" if chave in solo.grandezas else "disabled")
        if self.v_grandeza.get() not in solo.grandezas:
            self.v_grandeza.set("dsigma")
        self.entram.delete(0, "end")
        for i in solo.validas:
            self.entram.insert("end", solo.nomes[i])
        self.entram.selection_set(0, "end")
        self.motivo.configure(text=solo.sem_deformacao)
        self.cena.definir(modelo, solo.analise.malha)
        self._mover_corte()
        self._situar_botoes()
        self._desenhar()

    def _progresso(self, inicio: float):
        """Só em cálculo demorado, para o texto não piscar."""
        def mostrar(feitas: int, total: int) -> None:
            if time.monotonic() - inicio > ESPERA:
                self.titulo.configure(text=TEXTOS["em_calculo"].format(
                    feitas=feitas, total=total))
                self.update_idletasks()
        return mostrar

    def _recalcular(self) -> None:
        self.pausar()
        self.solo = None
        self._preparar()

    def _indice(self, nome: str) -> int:
        return ENVOLTORIA if nome == NOME_ENVOLTORIA else self.solo.nomes.index(nome)

    # --------------------------------------------------------------- desenho
    def _desenhar(self) -> None:
        solo = self.solo
        if solo is None:
            return
        deformar = self.v_deformar.get()
        solo.pintar(self.cena, self._qual, self.v_grandeza.get(), deformar)
        self.titulo.configure(text=solo.titulo(self._qual) if solo.nomes else " ")
        self.leitura.configure(text=solo.leitura(self._qual, self.cena.tocado) or " ")
        linhas = solo.camadas(self._qual)
        self.tabela.delete(*self.tabela.get_children())
        for linha in linhas:
            self.tabela.insert("", "end", values=linha)
        self._escrever(self.avisos, solo.avisos(self._qual, self.v_grandeza.get()))
        self._escrever(self.notas, solo.notas(self._qual, deformar))

    @staticmethod
    def _escrever(quadro: tk.Text, textos: list[str]) -> None:
        novo = "\n".join(textos)
        if quadro.get("1.0", "end-1c") != novo:
            quadro.configure(state="normal")
            quadro.delete("1.0", "end")
            quadro.insert("1.0", novo)
            quadro.configure(state="disabled")

    def _escolher(self, _evento: tk.Event) -> None:
        self.pausar()
        self.lista.selection_clear()
        if self.solo is not None and self.lista.get():
            self._qual = self._indice(self.lista.get())
            self._desenhar()

    def _mudar_vista(self, nome: str) -> None:
        if self.solo is not None:
            self.cena.vista(nome)

    def _mover_corte(self) -> None:
        if self.solo is not None:
            self.cena.mover_corte(self.planos.x.get(), self.planos.y.get())

    def _ao_mudar_tamanho(self, _evento: tk.Event) -> None:
        if self.cena.modelo:
            self.cena.enquadrar()
            self.cena.desenhar()

    def _pressionar(self, evento: tk.Event) -> None:
        self._toque = (evento.x, evento.y)

    def _soltar(self, evento: tk.Event) -> None:
        """Toque sem arrastar lê o bloco; arrastar gira."""
        x, y = getattr(self, "_toque", (evento.x, evento.y))
        if self.solo is None or abs(evento.x - x) + abs(evento.y - y) > 5:
            return
        self.cena.tocar(evento.x, evento.y)
        self.leitura.configure(
            text=self.solo.leitura(self._qual, self.cena.tocado) or " ")

    # -------------------------------------------------------------- animação
    def _marcadas(self) -> list[int]:
        validas = self.solo.validas
        return [validas[i] for i in self.entram.curselection()]

    def _situar_botoes(self) -> None:
        rodando = self._relogio is not None
        pode = self.solo is not None and bool(self.entram.curselection())
        self.b_reproduzir.configure(state="normal" if pode and not rodando
                                    else "disabled")
        self.b_pausar.configure(state="normal" if rodando else "disabled")

    def reproduzir(self) -> None:
        if self.solo is None or not self._marcadas() or self._relogio is not None:
            return
        ordem = self._marcadas()
        if ordem != self._ordem or not isinstance(self._qual, Instante):
            self._ordem, self._decorrido = ordem, 0.0
        self._inicio = time.monotonic() - self._decorrido
        self._quadro()

    def _quadro(self) -> None:
        self._decorrido = time.monotonic() - self._inicio
        if self._decorrido >= duracao(self._ordem):
            self._relogio, self._decorrido = None, 0.0
            self._qual = self._ordem[-1]
            self.lista.set(self.solo.nomes[self._qual])
        else:
            novo = no_instante(self._ordem, self._decorrido)
            self._relogio = self.after(QUADRO_MS, self._quadro)
            if novo == self._qual:          # parada na combinação: nada mudou
                return
            self._qual = novo
        self._desenhar()
        self._situar_botoes()

    def pausar(self) -> None:
        if self._relogio is not None:
            self.after_cancel(self._relogio)
            self._relogio = None
            self._situar_botoes()
