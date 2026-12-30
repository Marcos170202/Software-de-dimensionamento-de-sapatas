"""
pagina_blocos.py
----------------
Desenho "Blocos em 3D" da página "Tensões no solo": o solo dividido em blocos
coloridos pela tensão, o espalhamento da carga e as duas animações.

À vista fica só o essencial; a tabela por camada e a explicação do cálculo abrem
num clique. O que muda durante a animação tem lugar e tamanho fixos.
"""
from __future__ import annotations

import time
import tkinter as tk
from collections.abc import Callable
from tkinter import ttk

from calc_core.sapata_isolada.sapata import ResultadoSapata, Sapata

from . import tema
from .cena_blocos import CenaBlocos
from .cortes import Planos
from .pagina import Pagina
from .papel import fundo_branco
from .simbolos import com_simbolos, rotular
from .solo_em_blocos import (
    ANIMAR,
    COLUNAS,
    DESCIDA,
    ENVOLTORIA,
    ESPALHAR,
    GRANDEZAS,
    NOME_ENVOLTORIA,
    PROFUNDIDADES,
    TEXTOS,
    Descida,
    Escolhas,
    Instante,
    Mostrado,
    SoloEmBlocos,
    duracao,
    no_instante,
)

QUADRO_MS = 60
ESPERA = 0.3
"""Segundos de cálculo até mostrar o andamento."""
LARGURAS = (120, 170, 80, 120, 80, 120, 170)
ALTURA_DO_CLIQUE = 118
"""Da área em que abrem a tabela e a explicação."""


class PaginaBlocos(Pagina):
    FOLGA = (3, 6)

    def __init__(self, master: tk.Misc, planos: Planos,
                 antes: Callable[[Pagina], None] = lambda _p: None) -> None:
        super().__init__(master)
        self.planos = planos
        self.solo: SoloEmBlocos | None = None
        self._dados: tuple[Sapata, ResultadoSapata, dict] | None = None
        self._qual: Mostrado = 0
        self._relogio: str | None = None
        self._inicio = self._decorrido = 0.0
        self._ordem: list[int] = []
        self._montar_area()
        antes(self)
        self._montar_opcoes()
        planos.ouvir(self._mover_corte)
        self.bind("<Map>", lambda _e: self._preparar())
        self.bind("<Unmap>", lambda _e: self.pausar())

    # -------------------------------------------------------------- montagem
    def _montar_area(self) -> None:
        topo = ttk.Frame(self.area, style="Painel.TFrame", height=46)
        topo.pack(side="top", fill="x", padx=10, pady=(6, 0))
        topo.pack_propagate(False)
        self.titulo = rotular(topo, dinamico=True, text=" ", style="Secao.TLabel")
        self.titulo.pack(side="top", anchor="w")
        self.linha = rotular(topo, dinamico=True, text=" ", style="Painel.TLabel")
        self.linha.pack(side="top", anchor="w")

        base = ttk.Frame(self.area, style="Painel.TFrame")
        base.pack(side="bottom", fill="x", padx=10, pady=(0, 6))
        self.canvas = fundo_branco(com_simbolos(tk.Canvas(
            self.area, bg=tema.FUNDO_DESENHO, highlightthickness=0)))
        self.canvas.pack(side="top", fill="both", expand=True, padx=4)
        self.cena = CenaBlocos(self.canvas)
        self.canvas.bind("<Configure>", self._ao_mudar_tamanho, add="+")
        self.canvas.bind("<ButtonPress-1>", self._pressionar, add="+")
        self.canvas.bind("<ButtonRelease-1>", self._soltar, add="+")

        self._montar_animacao(base)
        lugar = ttk.Frame(base, style="Painel.TFrame", height=26)
        lugar.pack(fill="x")
        lugar.pack_propagate(False)
        self.leitura = rotular(lugar, dinamico=True, text=" ", style="Painel.TLabel",
                               font=tema.FONTE_PEQUENA)
        self.leitura.pack(side="left", pady=4)
        moldura = ttk.Frame(base, style="Painel.TFrame", height=50)
        moldura.pack(fill="x")
        moldura.pack_propagate(False)
        self.avisos = self._quadro_de_texto(moldura, tema.TEXTO)

        # A linha fixa e, ao lado, o que abre num clique.
        faixa = ttk.Frame(base, style="Painel.TFrame")
        faixa.pack(fill="x", pady=(4, 0))
        ttk.Label(faixa, text=TEXTOS["linha_fixa"], style="PainelFraco.TLabel",
                  font=tema.FONTE_PEQUENA).pack(side="left", padx=(2, 0))
        self._cliques: dict[str, tuple[ttk.Button, ttk.Frame]] = {}
        self.aberto = ""
        self._gaveta = ttk.Frame(base, style="Painel.TFrame",
                                 height=ALTURA_DO_CLIQUE)
        self._gaveta.pack_propagate(False)
        for chave in ("abre_sobre", "abre_tabela"):
            b = ttk.Button(faixa, text=f"▸ {TEXTOS[chave]}", style="Barra.TButton",
                           command=lambda c=chave: self.abrir(c))
            b.pack(side="right", padx=(6, 0))
            self._cliques[chave] = b, ttk.Frame(self._gaveta, style="Painel.TFrame")
        self._montar_tabela(self._cliques["abre_tabela"][1])
        self.sobre = self._quadro_de_texto(self._cliques["abre_sobre"][1],
                                           tema.TEXTO_FRACO)

    def _montar_tabela(self, moldura: ttk.Frame) -> None:
        colunas = [c.replace("_", "") for c in COLUNAS]
        self.tabela = ttk.Treeview(moldura, columns=colunas, show="headings",
                                   height=3, selectmode="none")
        for i, (c, larg) in enumerate(zip(colunas, LARGURAS, strict=True)):
            lado = "center" if i else "w"
            self.tabela.heading(c, text=c, anchor=lado)
            self.tabela.column(c, width=larg, minwidth=40, anchor=lado)
        barra = ttk.Scrollbar(moldura, orient="vertical", command=self.tabela.yview)
        self.tabela.configure(yscrollcommand=barra.set)
        ttk.Label(moldura, text=TEXTOS["topo"], style="PainelFraco.TLabel",
                  font=tema.FONTE_PEQUENA).pack(side="bottom", anchor="w")
        barra.pack(side="right", fill="y")
        self.tabela.pack(side="left", fill="both", expand=True)

    def abrir(self, chave: str) -> None:
        """Abre um dos dois, no mesmo lugar; o segundo clique fecha."""
        self.aberto = "" if self.aberto == chave else chave
        for k, (botao, f) in self._cliques.items():
            aqui = k == self.aberto
            botao.configure(text=f"{'▾' if aqui else '▸'} {TEXTOS[k]}")
            if aqui:
                f.pack(fill="both", expand=True)
            else:
                f.pack_forget()
        if self.aberto:
            self._gaveta.pack(fill="x", pady=(4, 0))
        else:
            self._gaveta.pack_forget()

    @staticmethod
    def _quadro_de_texto(moldura: ttk.Frame, cor: str) -> tk.Text:
        texto = tk.Text(moldura, wrap="word", bd=0, highlightthickness=0, width=1,
                        bg=tema.FUNDO_PAINEL, fg=cor, font=tema.FONTE_PEQUENA,
                        state="disabled", cursor="arrow", height=1, spacing3=2)
        barra = ttk.Scrollbar(moldura, orient="vertical", command=texto.yview)

        def rolar(inicio: str, fim: str) -> None:       # só aparece se precisar
            barra.set(inicio, fim)
            if float(inicio) <= 0 and float(fim) >= 1:
                barra.place_forget()
            else:
                barra.place(relx=1, rely=0, relheight=1, anchor="ne")
        texto.configure(yscrollcommand=rolar)
        texto.pack(side="left", fill="both", expand=True, padx=(0, 16))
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
        self.v_espalhar, self._escolha_espalhar = self._lista_curta(
            self.grupo("Espalhamento da carga"), ESPALHAR, self._mudar_opcao)

        f = ttk.Frame(self.opcoes, style="Painel.TFrame")
        f.pack(fill="x", pady=(0, 5))
        self.v_cotas = tk.BooleanVar(self, True)
        self.v_deformar = tk.BooleanVar(self, True)
        ttk.Checkbutton(f, text="Cotas", variable=self.v_cotas,
                        command=self._mudar_cotas).pack(side="left", padx=(0, 12))
        self.c_deformar = ttk.Checkbutton(f, text="Deformação",
                                          variable=self.v_deformar,
                                          command=self._mudar_opcao)
        self.c_deformar.pack(side="left")
        self.camera(self._mudar_vista, (
            ("Perspectiva", "iso"), ("Planta", "topo"), ("Corte X", "frente"),
            ("Corte Y", "lado")))

    def _montar_animacao(self, base: ttk.Frame) -> None:
        """Tudo da animação numa barra só, embaixo do desenho."""
        f = ttk.Frame(base, style="Painel.TFrame")
        f.pack(fill="x", pady=(6, 2))
        self.b_rodar = ttk.Button(f, text="Reproduzir", width=11,
                                  style="Acento.TButton", command=self.alternar)
        self.b_rodar.pack(side="left")
        ttk.Label(f, text="Animar", style="Painel.TLabel").pack(side="left",
                                                                padx=(12, 6))
        self.v_animar, lista = self._lista_curta(f, ANIMAR, self._mudar_opcao)
        lista.configure(width=21)
        lista.pack_configure(side="left", fill="none")
        self.menu = ttk.Menubutton(f, text="Combinações na animação")
        self._itens = tk.Menu(self.menu, tearoff=0)
        self.menu.configure(menu=self._itens)
        self.menu.pack(side="left", padx=(6, 12))
        self.v_entram: list[tk.BooleanVar] = []
        self.andamento = ttk.Progressbar(f, maximum=1.0, mode="determinate",
                                         length=60)
        self.andamento.pack(side="left", fill="x", expand=True)

    def _lista_curta(self, f: ttk.Frame, itens, ao_mudar: Callable[[], None]
                     ) -> tuple[tk.StringVar, ttk.Combobox]:
        """Lista suspensa que guarda a chave, e não o texto."""
        var = tk.StringVar(self, itens[0][1])
        nomes = [t for t, _ in itens]
        lista = ttk.Combobox(f, state="readonly", width=18, values=nomes)
        lista.pack(fill="x")

        def escolher(_evento: object) -> None:
            lista.selection_clear()
            var.set(itens[lista.current()][1])
            ao_mudar()

        def seguir(*_: object) -> None:
            lista.set(next(t for t, v in itens if v == var.get()))
        lista.bind("<<ComboboxSelected>>", escolher)
        var.trace_add("write", seguir)
        seguir()
        return var, lista

    def _radios(self, titulo: str, itens) -> list[ttk.Radiobutton]:
        """Como `escolha`, com índices no nome da grandeza."""
        f = self.grupo(titulo)
        botoes = []
        for texto, valor in itens:
            linha = ttk.Frame(f, style="Painel.TFrame")
            linha.pack(anchor="w", pady=1)
            b = ttk.Radiobutton(linha, value=valor, variable=self.v_grandeza,
                                command=self._mudar_opcao)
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
        self._decorrido = 0.0
        self.cena.modelo = self.cena.peca = self.cena.malha = None
        self.tabela.delete(*self.tabela.get_children())
        self.titulo.configure(text=" ")
        self.linha.configure(text=" ")
        self.leitura.configure(text=" ")
        self._escrever(self.avisos, [])
        self._escrever(self.sobre, [])
        self._situar()

    def _preparar(self) -> None:
        if self._dados is None or self.solo is not None:
            return
        self._decorrido = 0.0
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
        self._itens.delete(0, "end")
        self.v_entram = [tk.BooleanVar(self, True) for _ in solo.validas]
        for i, var in zip(solo.validas, self.v_entram, strict=True):
            self._itens.add_checkbutton(label=solo.nomes[i], variable=var,
                                        command=self._mudar_opcao)
        self.cena.definir(modelo, solo.analise.malha, solo.cotas)
        self._mover_corte()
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
    @property
    def escolhas(self) -> Escolhas:
        return Escolhas(self.v_grandeza.get(), self.v_deformar.get(),
                        self.v_espalhar.get(), self.v_cotas.get(),
                        self.v_animar.get())

    def _desenhar(self) -> None:
        solo = self.solo
        if solo is None:
            return
        solo.pintar(self.cena, self._qual, self.escolhas)
        self._escrever_tela()

    def _escrever_tela(self) -> None:
        t = self.solo.tela(self._qual, self.escolhas, self.cena.tocado)
        for rotulo, texto in ((self.titulo, t.titulo), (self.linha, t.linha),
                              (self.leitura, t.leitura)):
            rotulo.configure(text=texto or " ")
        if t.camadas != getattr(self, "_linhas", None) or not t.camadas:
            self._linhas = t.camadas
            self.tabela.delete(*self.tabela.get_children())
            for linha in t.camadas:
                self.tabela.insert("", "end", values=linha)
        self._escrever(self.avisos, t.avisos)
        self._escrever(self.sobre, t.sobre)
        self._situar()

    def _mudar_opcao(self) -> None:
        """Mexer numa opção encerra a animação e volta ao desenho parado."""
        self._encerrar()
        self._desenhar()

    def _mudar_cotas(self) -> None:
        self.cena.alternar("cotas", self.v_cotas.get())
        if self.solo is not None:
            self._escrever_tela()

    @staticmethod
    def _escrever(quadro: tk.Text, textos: list[str]) -> None:
        novo = "\n".join(textos)
        if quadro.get("1.0", "end-1c") != novo:
            quadro.configure(state="normal")
            quadro.delete("1.0", "end")
            quadro.insert("1.0", novo)
            quadro.configure(state="disabled")

    def _escolher(self, _evento: tk.Event) -> None:
        escolhida = self.lista.get()    # parar a animação reescreve a lista
        self._encerrar()
        self.lista.selection_clear()
        if self.solo is not None and escolhida:
            self.lista.set(escolhida)
            self._qual = self._indice(escolhida)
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
        self._escrever_tela()

    # -------------------------------------------------------------- animação
    def _marcadas(self) -> list[int]:
        return [i for i, v in zip(self.solo.validas, self.v_entram, strict=True)
                if v.get()]

    def _parada(self) -> int:
        """A combinação em que o desenho está, sem a animação."""
        if isinstance(self._qual, Descida):
            return self._qual.qual
        return self._qual.para if isinstance(self._qual, Instante) else self._qual

    def _encerrar(self) -> None:
        self.pausar()
        self._decorrido = 0.0
        if not isinstance(self._qual, int):
            self._qual = self._parada()
            self.lista.set(self.solo.nomes[self._qual])

    def _duracao(self) -> float:
        return DESCIDA if self.v_animar.get() == "espalhamento" else duracao(
            self._ordem)

    def _situar(self) -> None:
        """Botão, menu e barra de andamento conforme o que se pode animar."""
        solo, descer = self.solo, self.v_animar.get() == "espalhamento"
        pode = solo is not None and not solo.sem_malha and (
            not solo.motivo_de_nao_descer(self._parada()) if descer
            else bool(self._marcadas()))
        self.b_rodar.configure(
            text="Reproduzir" if self._relogio is None else "Pausar",
            state="normal" if pode else "disabled")
        self.menu.configure(state="disabled" if descer or solo is None
                            or not solo.validas else "normal")
        self._escolha_espalhar.configure(
            state="readonly" if solo is not None and solo.pode_espalhar(
                self._qual, self.v_grandeza.get()) else "disabled")
        self.c_deformar.configure(
            state="normal" if solo is not None and solo.cabe_deformar(
                self._qual, self.escolhas) else "disabled")
        fim = self._duracao() if self._decorrido else 1.0
        self.andamento.configure(value=min(self._decorrido / fim, 1.0))

    def alternar(self) -> None:
        """O botão único: reproduz, pausa e continua de onde parou."""
        if self._relogio is not None:
            self.pausar()
            return
        solo = self.solo
        if solo is None or str(self.b_rodar.cget("state")) == "disabled":
            return
        if self.v_animar.get() == "espalhamento":
            self.v_grandeza.set("dsigma")
            self._qual = Descida(self._parada(), 0.0)
        else:
            self._ordem = self._marcadas()
        if self._decorrido >= self._duracao():
            self._decorrido = 0.0
        self._inicio = time.monotonic() - self._decorrido
        self._quadro()

    def _quadro(self) -> None:
        self._decorrido = time.monotonic() - self._inicio
        fim = self._decorrido >= self._duracao()
        if self.v_animar.get() == "espalhamento":
            novo = self.solo.descida(self._qual.qual, self._decorrido)
        else:
            novo = self._ordem[-1] if fim else no_instante(self._ordem,
                                                           self._decorrido)
        self._relogio = None if fim else self.after(QUADRO_MS, self._quadro)
        if fim:
            self._decorrido = self._duracao()
        elif novo == self._qual:            # parada na combinação: só a barra anda
            self._situar()
            return
        self._qual = novo
        self.lista.set(self.solo.nomes[self._parada()])
        self._desenhar()

    def pausar(self) -> None:
        if self._relogio is not None:
            self.after_cancel(self._relogio)
            self._relogio = None
            self._situar()
