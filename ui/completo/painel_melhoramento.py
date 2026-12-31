"""
painel_melhoramento.py
----------------------
Módulo Melhoramento na versão de mesa: as páginas Camadas, Cunha, Resultado e Desenho
(REQ-UI-MELHORA-01 a 03). Os campos, os textos e a ida ao núcleo estão em
`melhoramento.py`; aqui só há janela. A sapata é só lida.
"""
from __future__ import annotations

import tkinter as tk
import tkinter.font as tkfont
from collections.abc import Callable
from tkinter import ttk

from calc_core.sapata_isolada import melhoramento as nucleo

from . import melhoramento as m
from . import tema
from .desenho_melhoramento import desenhar, legenda
from .pagina import Legenda, Pagina
from .painel_modulo import PainelDeModulo, rolavel
from .pilarete import Campo
from .pintura_suave import suavizar_canvas
from .simbolos import com_simbolos, rotular

CORES = {nucleo.ATENDE: tema.VERDE, nucleo.NAO_ATENDE: tema.VERMELHO,
         nucleo.NAO_VERIFICADO: tema.AMARELO, nucleo.ATENDE_CONTANDO: tema.AMARELO}


class PainelMelhoramento(PainelDeModulo):
    """`modelo` guarda o digitado e a resposta; os widgets só o mostram."""

    def __init__(self, master: tk.Misc, sapata: Callable[[], m.Sapata | None],
                 ao_mudar: Callable[[], None] = lambda: None) -> None:
        super().__init__(master, m.FAIXA, m.SOBRE)
        self.modelo = m.Melhoramento(sapata)
        self._ao_mudar: Callable[[], None] = lambda: None
        self._celulas: list[tuple[int, str, tk.StringVar, tk.Widget]] = []
        self._montar_camadas(rolavel(self.abas, m.PAGINAS[0]))
        self._montar_cunha(rolavel(self.abas, m.PAGINAS[1]))
        self.area_do_resultado = rolavel(self.abas, m.PAGINAS[2])
        self._montar_desenho()
        self._ligar_eventos()
        self._mostrar()
        self._ao_mudar = ao_mudar

    # ------------------------------------------------------------- páginas
    def _ajuda_de(self, c: Campo) -> Callable[[], str]:
        return lambda: self.modelo.ajuda(c)

    def _opcoes_de(self, c: Campo) -> tuple[tuple[str, str], ...]:
        return m.opcoes_de(self.modelo.estado, c)

    def _grupo(self, f: ttk.Frame, titulo: str, linha: int = 0) -> int:
        for c in m.CAMPOS:
            if c.grupo == titulo:
                linha = self._campo(f, linha, c)
        return linha

    def _lugar(self, f: ttk.Frame, linhas: int) -> ttk.Frame:
        """Altura de `linhas` linhas de texto, que existe também vazia."""
        lugar = ttk.Frame(f, style="Painel.TFrame", height=linhas * tkfont.Font(
            font=tema.FONTE).metrics("linespace") + 4)
        lugar.pack_propagate(False)
        return lugar

    def _montar_camadas(self, pagina: ttk.Frame) -> None:
        for i in range(2):
            pagina.columnconfigure(i, weight=1, uniform="melhoramento")
        f = self._cartao(pagina, "Camadas sob a sapata")
        f.grid(row=0, column=0, columnspan=2, sticky="ew", padx=5, pady=(0, 10))
        dados = ttk.Frame(f, style="Painel.TFrame")
        dados.grid(row=0, column=0, sticky="w")
        dados.columnconfigure(0, minsize=300)
        self._grupo(dados, "Camadas sob a sapata")
        self.tabela = ttk.Frame(f, style="Painel.TFrame")
        self.tabela.grid(row=1, column=0, sticky="ew", padx=10, pady=(4, 0))
        self.b_acrescentar = ttk.Button(f, text="Acrescentar camada",
                                        style="Barra.TButton", command=self.acrescentar)
        self.b_acrescentar.grid(row=2, column=0, sticky="w", padx=10, pady=(6, 10))

        g = self._cartao(pagina, "Solo natural e espalhamento")
        g.grid(row=1, column=0, sticky="new", padx=5)
        linha = self._grupo(g, "Solo natural e espalhamento")
        lugar = self._lugar(g, 1)
        lugar.grid(row=linha, column=0, columnspan=4, sticky="ew", padx=10, pady=(0, 6))
        self.sem_fonte = ttk.Label(lugar, text="", style="Painel.TLabel",
                                   foreground=tema.AMARELO)
        self.sem_fonte.pack(anchor="w")
        g = self._cartao(pagina, "Escavação e espaço")
        g.grid(row=1, column=1, sticky="new", padx=5)
        self._grupo(g, "Escavação e espaço")

        g = self._cartao(pagina, "Espessura mínima")
        g.grid(row=2, column=0, columnspan=2, sticky="ew", padx=5, pady=(10, 0))
        botoes = ttk.Frame(g, style="Painel.TFrame")
        botoes.grid(row=0, column=0, sticky="w", padx=10, pady=(4, 0))
        self.b_procurar = ttk.Button(botoes, text="Espessura mínima",
                                     style="Barra.TButton", command=self.procurar)
        self.b_procurar.pack(side="left")
        self.b_usar = ttk.Button(botoes, text="Usar", style="Barra.TButton",
                                 command=self.usar)
        self.b_usar.pack(side="left", padx=8)
        lugar = self._lugar(g, 3)
        lugar.grid(row=1, column=0, sticky="ew", padx=10, pady=(4, 8))
        self.da_espessura = rotular(lugar, dinamico=True, text=" ",
                                    style="Painel.TLabel", wraplength=900,
                                    justify="left")
        self.da_espessura.pack(anchor="nw")

    def _montar_cunha(self, pagina: ttk.Frame) -> None:
        for i, titulo in enumerate(("Cunha de solo", "Peso da cunha a favor")):
            pagina.columnconfigure(i, weight=1, uniform="melhoramento")
            f = self._cartao(pagina, titulo)
            f.grid(row=0, column=i, sticky="new", padx=5)
            linha = self._grupo(f, titulo)
            if i:
                self._nota(f, linha, m.NOTA_DAS_DECLARACOES)

    # ------------------------------------------------------------- camadas
    def _mostrar_tabela(self) -> None:
        """Refeita só quando muda o número de camadas."""
        t = self.tabela
        for filho in t.winfo_children():
            filho.destroy()
        self._celulas = []
        for coluna, (_, nome) in enumerate(m.COLUNAS_DAS_CAMADAS):
            rotular(t, text=nome, style="PainelFraco.TLabel").grid(
                row=0, column=coluna, sticky="w", padx=(0, 12), pady=(0, 2))
        for i, camada in enumerate(self.modelo.estado["camadas"]):
            for coluna, (chave, _) in enumerate(m.COLUNAS_DAS_CAMADAS):
                if chave == "tipo" and not i:
                    caixa = ttk.Frame(t, style="Painel.TFrame")
                    ttk.Label(caixa, text=m.LASTRO, style="Painel.TLabel").pack(
                        side="left")
                    self.ajuda.criar(caixa, m.AJUDA_DO_LASTRO).pack(side="left", padx=6)
                    caixa.grid(row=1, column=coluna, sticky="w", padx=(0, 12))
                    continue
                var = tk.StringVar(self, m.curto(camada[chave]))
                alvo = (self._tipo(t, i, var) if chave == "tipo" else
                        ttk.Entry(t, textvariable=var, width=11, justify="right"))
                if chave != "tipo":
                    var.trace_add("write", lambda *_, i=i, chave=chave, var=var:
                                  self._editar_camada(i, chave, var.get()))
                alvo.grid(row=i + 1, column=coluna, sticky="w", padx=(0, 12), pady=2)
                self._celulas.append((i, chave, var, alvo))
            if i:
                b = ttk.Button(t, text="Tirar", style="Barra.TButton",
                               command=lambda i=i: self.tirar(i))
                b.grid(row=i + 1, column=len(m.COLUNAS_DAS_CAMADAS))
                self._celulas.append((i, "", tk.StringVar(self), b))

    def _tipo(self, t: ttk.Frame, i: int, var: tk.StringVar) -> ttk.Combobox:
        nomes = dict(m.TIPOS)
        lista = ttk.Combobox(t, values=list(nomes.values()), state="readonly", width=20)
        lista.set(nomes.get(var.get(), m.ESCOLHA))
        lista.bind("<<ComboboxSelected>>", lambda _e: self._editar_camada(
            i, "tipo", {v: k for k, v in nomes.items()}[lista.get()]))
        self._sem_roda(lista)
        return lista

    def _editar_camada(self, i: int, chave: str, valor: str) -> None:
        if self._preenchendo or valor == m.curto(self.modelo.estado["camadas"][i][chave]):
            return
        self._mudando(lambda: self.modelo.mudar_camada(i, chave, valor))

    def acrescentar(self) -> None:
        self._mudando(self.modelo.acrescentar)
        self._mostrar_tabela()
        self._mostrar_campos()

    def tirar(self, i: int) -> None:
        self._mudando(lambda: self.modelo.tirar(i))
        self._mostrar_tabela()
        self._mostrar_campos()

    def procurar(self) -> None:
        self.modelo.procurar_espessura()
        self._mostrar_campos()
        if self.modelo.resultado is not None:      # o memorial traz a espessura
            self._mostrar_resultado()

    def usar(self) -> None:
        self._mudando(self.modelo.usar_espessura)

    # ---------------------------------------------------------- resultado
    def _mostrar_resultado(self) -> None:
        pagina, modelo = self.area_do_resultado, self.modelo
        for filho in pagina.winfo_children():
            filho.destroy()
        pagina.columnconfigure(0, weight=1)
        f = ttk.Frame(pagina, style="Painel.TFrame", padding=(16, 12))
        f.grid(row=0, column=0, sticky="nsew")
        if modelo.resultado is None:
            texto, problema = modelo.no_lugar_do_resultado
            self._texto(f, texto, tema.AMARELO if problema else tema.TEXTO_FRACO)
            return
        q = m.quadro(modelo.resultado, modelo.espessura)
        self._texto(f, q.veredito, tema.VERMELHO if q.reprovado else tema.DESTAQUE
                    if q.atende else tema.AMARELO, tema.FONTE_MODULO)
        for texto in q.falhas:
            self._texto(f, texto, tema.VERMELHO)
        for texto in filter(None, (q.falta, *q.avisos)):
            self._texto(f, texto, tema.AMARELO)
        if q.topos:
            linha = ttk.Frame(f, style="Painel.TFrame")
            linha.pack(anchor="w", pady=(4, 0))
            ttk.Label(linha, text="Tensões", style="Secao.TLabel").pack(side="left")
            self.ajuda.criar(linha, q.comparacoes).pack(side="left", padx=6)
            self._tabela(f, q.colunas_dos_topos, q.topos, CORES, (4, 2, 2, 5, 5))
            self._texto(f, q.folga, tema.TEXTO)
            self._tabela(f, m.COLUNAS_DOS_VOLUMES, q.volumes, {}, (3, 5))
        if q.cunha:
            ttk.Label(f, text="Cunha de solo", style="Secao.TLabel").pack(anchor="w")
            for texto in q.da_cunha:
                self._texto(f, texto, tema.TEXTO)
            self._tabela(f, m.COLUNAS_DA_CUNHA, q.cunha, CORES, (4, 3, 3, 3, 2, 3, 6))
        self._texto(f, q.nao_verificado, tema.AMARELO)
        self._memorial(f, "Memorial do melhoramento", q.memorial)

    # ------------------------------------------------------------ desenho
    def _montar_desenho(self) -> None:
        pagina = Pagina(self.abas)
        self.abas.add(pagina, text=m.PAGINAS[3])
        self.vazio = ttk.Label(pagina.area, text=m.SEM_DESENHO,
                               style="PainelFraco.TLabel")
        self.canvas = suavizar_canvas(com_simbolos(tk.Canvas(
            pagina.area, bg=tema.FUNDO_DESENHO, highlightthickness=0, width=10,
            height=10)))
        self.canvas.bind("<Configure>", lambda _e: self._desenhar())
        self.v_eixo = tk.StringVar(self, "x")
        grupo = pagina.grupo("Corte")
        for eixo in "xy":
            ttk.Radiobutton(grupo, text=f"Em {eixo}", value=eixo, variable=self.v_eixo,
                            command=self._desenhar).pack(anchor="w", pady=2)
        self.legenda = Legenda(pagina.grupo("Legenda"))
        self.legenda.pack(anchor="w")

    def _desenhar(self) -> None:
        if self.modelo.resultado is not None:
            desenhar(self.canvas, self.modelo.resultado, self.v_eixo.get())

    def _mostrar_desenho(self) -> None:
        r = self.modelo.resultado
        self.legenda.mostrar([] if r is None else legenda(r))
        if r is None:
            self.canvas.pack_forget()
            self.vazio.pack(padx=20, pady=20, anchor="w")
        else:
            self.vazio.pack_forget()
            self.canvas.pack(fill="both", expand=True, padx=4, pady=4)
            self._desenhar()

    # ------------------------------------------------------- estado e tela
    def _editar(self, chave: str, valor: str) -> None:
        atual = self.modelo.estado[chave]
        if not self._preenchendo and valor not in (atual, m.curto(atual)):
            self._mudando(lambda: self.modelo.mudar(chave, valor))

    def _mudando(self, fazer: Callable[[], None]) -> None:
        tinha = self.modelo.resultado is not None or bool(
            self.modelo.problema) or self.modelo.vencido
        fazer()
        self._mostrar_campos()
        if tinha:
            self._mostrar_respostas()
        else:
            self._ao_mudar()

    def _mostrar_campos(self) -> None:
        """Leva o estado aos campos, sem disparar edição."""
        modelo, estado = self.modelo, self.modelo.estado
        fora = m.apagados(estado)
        self._preenchendo = True
        for chave, var in self.vars.items():
            if var.get() != m.curto(estado[chave]):
                var.set(m.curto(estado[chave]))
        for i, chave, var, _ in self._celulas:
            if chave and var.get() != m.curto(estado["camadas"][i][chave]):
                var.set(m.curto(estado["camadas"][i][chave]))
        self._preenchendo = False

        def ligar(alvo: tk.Widget, ligado: str, apagado: bool) -> None:
            novo = "disabled" if apagado else ligado
            if str(alvo.cget("state")) != novo:
                alvo.configure(state=novo)
        for chave, controles in self.controles.items():
            for controle, ligado in controles:
                ligar(controle, ligado, chave in fora)
        for _, chave, _, alvo in self._celulas:
            ligar(alvo, "readonly" if chave == "tipo" else "normal",
                  "camadas" in fora or f"camadas.{chave}" in fora)
        for botao in (self.b_acrescentar, self.b_procurar):
            ligar(botao, "normal", "camadas" in fora)
        ligar(self.b_usar, "normal", not modelo.pode_usar)
        self.sem_fonte.configure(text=m.sem_fonte(estado))
        texto, problema = modelo.da_espessura
        self.da_espessura.configure(text=texto, foreground=tema.VERMELHO if problema
                                    else tema.TEXTO_FRACO)

    def _mostrar_respostas(self) -> None:
        self._mostrar_resultado()
        self._mostrar_desenho()
        self._ao_mudar()

    def _mostrar(self) -> None:
        self._mostrar_tabela()
        self._mostrar_campos()
        self._mostrar_respostas()

    def calcular(self) -> None:
        self.modelo.calcular()
        self._mostrar_respostas()
        if self.abas.index("current") != 3 or self.modelo.resultado is None:
            self.abas.select(2)

    def sapata_mudou(self) -> None:
        if self.modelo.sapata_mudou():
            self._mostrar_campos()
            self._mostrar_respostas()

    def abrir(self, bloco: object) -> str:
        """Repõe o que veio do projeto; devolve o aviso, se algo não foi lido."""
        aviso = self.modelo.abrir(bloco)
        self._mostrar()
        self.abas.select(0)
        return aviso

    def bloco(self) -> dict | None:
        return m.para_projeto(self.modelo.estado)
