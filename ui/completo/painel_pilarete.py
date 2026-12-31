"""
painel_pilarete.py
------------------
Módulo Pilarete na versão de mesa: as páginas Dados, Armaduras, Resultado e
Desenho (REQ-UI-PILARETE-13 e 14). Os campos, os textos e a ida ao núcleo estão em
`pilarete.py`; aqui só há janela. Nada é lido da sapata nem escrito nela.
"""
from __future__ import annotations

import tkinter as tk
import tkinter.font as tkfont
from collections.abc import Callable
from tkinter import filedialog, ttk

from . import pilarete as p
from . import tema
from .criterios import BarraTrava
from .desenho_pilarete import desenhar, legenda
from .pagina import Legenda, Pagina, quebrar_na_largura
from .pintura_suave import suavizar_canvas
from .simbolos import com_simbolos, inserir, quadro, rotular

LARGURA_CARTAO = 470
COR_DA_SITUACAO = {p.ATENDE: tema.VERDE, p.NAO_ATENDE: tema.VERMELHO,
                   p.FALTA_DECIDIR: tema.VERMELHO, p.NAO_VERIFICADO: tema.AMARELO}


class Ajuda:
    """O balão do "?": um só, por cima da página, sem empurrar os campos. Fecha no
    mesmo "?", em outro, com Esc ou com um clique em qualquer lugar."""

    LARGURA = 330

    def __init__(self, dono: tk.Misc) -> None:
        self.dono = dono
        self.botao: tk.Misc | None = None
        self.balao: tk.Frame | None = None

    def criar(self, pai: tk.Misc, texto: str) -> ttk.Button:
        botao = ttk.Button(pai, text="?", width=2, style="Ajuda.TButton")
        botao.configure(command=lambda: self.alternar(botao, texto))
        botao.ajuda = texto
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


def _rolavel(pai: ttk.Notebook, titulo: str) -> ttk.Frame:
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


class PainelPilarete(ttk.Frame):
    """`modelo` guarda o digitado e a resposta; os widgets só o mostram."""

    def __init__(self, master: tk.Misc,
                 ao_mudar: Callable[[], None] = lambda: None) -> None:
        super().__init__(master, style="Painel.TFrame")
        self.modelo = p.Pilarete()
        self._ao_mudar: Callable[[], None] = lambda: None
        self._preenchendo = False
        self.ajuda = Ajuda(self)
        self.vars: dict[str, tk.StringVar] = {}
        self.controles: dict[str, list[tuple[tk.Widget, str]]] = {}

        faixa = tk.Frame(self, bg=tema.FUNDO_AVISO)
        faixa.pack(side="top", fill="x")
        rotular(faixa, text=p.FAIXA, background=tema.FUNDO_AVISO,
                foreground=tema.AMARELO, font=tema.FONTE_SECAO).pack(
            side="left", padx=(12, 4), pady=5)
        self.ajuda.criar(faixa, p.AVISO_METODO_DE_CALCULO).pack(side="left")
        self.abas = ttk.Notebook(self, style="Principal.TNotebook")
        self.abas.pack(side="top", fill="both", expand=True)
        self._montar_dados(_rolavel(self.abas, p.PAGINAS[0]))
        self._montar_armaduras(_rolavel(self.abas, p.PAGINAS[1]))
        self.area_do_resultado = _rolavel(self.abas, p.PAGINAS[2])
        self._montar_desenho()
        self.abas.bind("<<NotebookTabChanged>>", self._mudar_pagina, add="+")
        self.bind_all("<ButtonPress-1>", self.ajuda.clique, add="+")
        self.bind_all("<Escape>", lambda _e: self.ajuda.fechar(), add="+")
        for evento, passo in (("<Button-4>", -2), ("<Button-5>", 2)):
            self.bind_all(evento, lambda e, q=passo: self._rolar(e, q), add="+")
        self.bind_all("<MouseWheel>",
                      lambda e: self._rolar(e, -2 if e.delta > 0 else 2), add="+")
        self.trava.definir(True)
        self._mostrar()
        self._ao_mudar = ao_mudar

    def _mudar_pagina(self, _evento: tk.Event | None = None) -> None:
        self.ajuda.fechar()
        if not self.trava.travado:
            self.trava.definir(True)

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

    def _campo(self, f: ttk.Frame, linha: int, c: p.Campo) -> int:
        """Nome, "?" e controle; a nota fixa na linha de baixo. Devolve a próxima
        linha."""
        var = self.vars[c.chave] = tk.StringVar(self, self.modelo.estado[c.chave])
        var.trace_add("write", lambda *_: self._editar(c.chave, var.get()))
        controles: list[tuple[tk.Widget, str]] = []
        largo = c.tipo == "texto"
        if c.tipo == "marca":
            alvo = ttk.Checkbutton(f, text=c.nome, variable=var, onvalue=p.SIM,
                                   offvalue="")
            alvo.grid(row=linha, column=0, columnspan=3, sticky="w", padx=8, pady=3)
            controles.append((alvo, "normal"))
        else:
            rotular(f, text=c.nome, style="Painel.TLabel", wraplength=330,
                    justify="left").grid(row=linha, column=0, sticky="w",
                                         padx=(10, 4), pady=3,
                                         columnspan=1 if c.tipo == "lista" else 2)
        if c.ajuda:
            self.ajuda.criar(f, c.ajuda).grid(row=linha, column=3, padx=(4, 8))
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
            for texto, valor in (("Sim", p.SIM), ("Não", p.NAO)):
                b = ttk.Radiobutton(par, text=texto, value=valor, variable=var)
                b.pack(side="left", padx=(8, 0))
                controles.append((b, "normal"))
        self.controles[c.chave] = controles
        if c.nota:
            linha += 1
            self._nota(f, linha, c.nota)
        return linha + 1

    def _lista(self, f: ttk.Frame, c: p.Campo, var: tk.StringVar) -> ttk.Combobox:
        """Mostra o nome e guarda o valor do núcleo; vazia, mostra "Escolha"."""
        nomes = dict(c.opcoes)
        valores = {nome: valor for valor, nome in c.opcoes}
        largura = min(max(len(x) for x in valores) + 1, 34)
        lista = ttk.Combobox(f, values=list(valores), state="readonly", width=largura)

        def mostrar(*_args: object) -> None:
            lista.set(nomes.get(var.get(), p.ESCOLHA))
        lista.bind("<<ComboboxSelected>>", lambda _e: var.set(valores[lista.get()]))
        # A roda do mouse rola a página, não troca a escolha.
        for evento in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            lista.bind(evento, lambda e: (self._rolar(e, -2 if getattr(e, "delta", 0) > 0
                                                      or e.num == 4 else 2), "break")[1])
        var.trace_add("write", mostrar)
        mostrar()
        return lista

    def _nota(self, f: ttk.Frame, linha: int, texto: str) -> None:
        rotular(f, text=texto, style="PainelFraco.TLabel", font=tema.FONTE_PEQUENA,
                wraplength=LARGURA_CARTAO - 40, justify="left").grid(
            row=linha, column=0, columnspan=4, sticky="w", padx=10, pady=(0, 5))

    def _montar_dados(self, pagina: ttk.Frame) -> None:
        colunas = []
        for i in range(2):
            pagina.columnconfigure(i, weight=1, uniform="pilarete")
            coluna = ttk.Frame(pagina)
            coluna.grid(row=0, column=i, sticky="new", padx=5)
            colunas.append(coluna)
        lado = {"Geometria": 0, "Materiais e execução": 0, p.GRUPO_COEFICIENTES: 0,
                p.GRUPO_FENDILHAMENTO: 0, "Esforços de cálculo": 1,
                "Ligação com a sapata": 1, p.GRUPO_CORTANTE: 1}
        for titulo, coluna in lado.items():
            f = self._cartao(colunas[coluna], titulo)
            f.pack(fill="x", pady=(0, 10))
            linha = 0
            if titulo == p.GRUPO_COEFICIENTES:
                # Travados, como os critérios da sapata.
                self.trava = BarraTrava(f, lambda _t: self._mostrar_campos(),
                                        p.AVISO_DESTRAVAR)
                self.trava.grid(row=0, column=0, columnspan=4, sticky="ew")
                linha = 1
            if titulo == p.GRUPO_CORTANTE:
                # O lugar das duas linhas existe também vazio: nada se move.
                lugar = ttk.Frame(f, style="Painel.TFrame", height=2 * tkfont.Font(
                    font=tema.FONTE).metrics("linespace") + 4)
                lugar.pack_propagate(False)
                lugar.grid(row=0, column=0, columnspan=4, sticky="ew", padx=10,
                           pady=(0, 4))
                self.aviso_do_cortante = rotular(
                    lugar, dinamico=True, text=" ", style="PainelFraco.TLabel",
                    foreground=tema.AMARELO, wraplength=LARGURA_CARTAO - 40)
                self.aviso_do_cortante.pack(anchor="nw")
                linha = 1
            for c in p.CAMPOS:
                if c.grupo == titulo:
                    linha = self._campo(f, linha, c)
            if titulo == p.GRUPO_CORTANTE:
                self._nota(f, linha, p.ESTRIBOS_A_90 + ".")

    # ---------------------------------------------------------- armaduras
    def _montar_armaduras(self, pagina: ttk.Frame) -> None:
        for i in range(2):
            pagina.columnconfigure(i, weight=1, uniform="pilarete")
        f = self._cartao(pagina, "Armaduras que atendem")
        f.grid(row=0, column=0, columnspan=2, sticky="ew", padx=5, pady=(0, 10))
        self.tabela = ttk.Frame(f, style="Painel.TFrame", height=196)
        self.tabela.pack(fill="x", padx=10, pady=(2, 0))
        self.tabela.pack_propagate(False)       # a altura é a mesma com ou sem opções
        self.tabela.grid_propagate(False)
        self.rodape = ttk.Label(f, style="PainelFraco.TLabel", font=tema.FONTE_PEQUENA)
        self.rodape.pack(anchor="w", padx=10)
        self._montar_criterios(f)
        for coluna, titulo in enumerate(("Barras", "Estribos")):
            g = self._cartao(pagina, titulo)
            g.grid(row=1, column=coluna, sticky="new", padx=5)
            linha = 0
            for c in p.CAMPOS:
                if c.pagina == p.ARMADURAS and c.grupo == titulo:
                    linha = self._campo(g, linha, c)
            if titulo == "Barras":
                self._montar_posicoes(g, linha)

    def _montar_criterios(self, f: ttk.Frame) -> None:
        self.b_criterios = ttk.Button(f, text=f"▸ {p.CRITERIOS_DA_BUSCA}",
                                      style="Mais.TButton", command=self._criterios)
        self.b_criterios.pack(anchor="w", padx=10, pady=(4, 4))
        self._quadro_criterios = ttk.Frame(f, style="Painel.TFrame")
        self.v_busca = {chave: tk.StringVar(self, texto)
                        for chave, texto in p.busca_padrao().items()}
        for i, (chave, nome, _) in enumerate(p.CAMPOS_DA_BUSCA):
            ttk.Label(self._quadro_criterios, text=nome, style="Painel.TLabel").grid(
                row=0, column=2 * i, sticky="w", padx=(10, 4), pady=(0, 8))
            ttk.Entry(self._quadro_criterios, textvariable=self.v_busca[chave], width=24).grid(
                row=0, column=2 * i + 1, pady=(0, 8))

    def _criterios(self) -> None:
        aberto = bool(self._quadro_criterios.winfo_manager())
        if aberto:
            self._quadro_criterios.pack_forget()
        else:
            self._quadro_criterios.pack(fill="x")
        self.b_criterios.configure(
            text=f"{'▸' if aberto else '▾'} {p.CRITERIOS_DA_BUSCA}")

    def _montar_posicoes(self, f: ttk.Frame, linha: int) -> None:
        g = self._posicoes = ttk.Frame(f, style="Painel.TFrame")
        g.grid(row=linha, column=0, columnspan=4, sticky="ew", padx=10, pady=(6, 0))
        for coluna, texto in enumerate(("Barra", "Posição na direção de h (m)",
                                        "Posição na direção de b (m)")):
            rotular(g, text=texto, style="PainelFraco.TLabel").grid(
                row=0, column=coluna, sticky="w", padx=(0, 10), pady=(0, 2))
        self.origem = ttk.Label(f, text="", style="PainelFraco.TLabel",
                                wraplength=LARGURA_CARTAO - 40)
        self.origem.grid(row=linha + 1, column=0, columnspan=4, sticky="w", padx=10,
                         pady=(4, 0))
        ttk.Button(f, text="Acrescentar barra", style="Barra.TButton",
                   command=self.acrescentar_barra).grid(
            row=linha + 2, column=0, sticky="w", padx=10, pady=(4, 10))
        self._posicoes_v: list[tk.StringVar] = []

    def acrescentar_barra(self) -> None:
        self._editar("barras", [*self.modelo.estado["barras"], ["", ""]])
        self._mostrar_posicoes()

    def tirar_barra(self, i: int) -> None:
        barras = list(self.modelo.estado["barras"])
        del barras[i]
        self._editar("barras", barras)
        self._mostrar_posicoes()

    def _editar_posicao(self, i: int, eixo: int, valor: str) -> None:
        barras = [list(b) for b in self.modelo.estado["barras"]]
        if valor != p.curto(barras[i][eixo]):
            barras[i][eixo] = valor
            self._editar("barras", barras)

    def _mostrar_posicoes(self) -> None:
        g = self._posicoes
        for filho in g.winfo_children():
            if int(filho.grid_info()["row"]):
                filho.destroy()
        self._posicoes_v = []
        for i, posicao in enumerate(self.modelo.estado["barras"]):
            ttk.Label(g, text=str(i + 1), style="Painel.TLabel").grid(
                row=i + 1, column=0, sticky="w")
            for coluna, texto in enumerate(posicao, start=1):
                var = tk.StringVar(self, p.curto(texto))
                var.trace_add("write", lambda *_, i=i, eixo=coluna - 1, var=var:
                              self._editar_posicao(i, eixo, var.get()))
                ttk.Entry(g, textvariable=var, width=12, justify="right").grid(
                    row=i + 1, column=coluna, sticky="w", pady=1)
                self._posicoes_v.append(var)
            ttk.Button(g, text="Tirar", style="Barra.TButton",
                       command=lambda i=i: self.tirar_barra(i)).grid(
                row=i + 1, column=3, padx=(6, 0))

    def _mostrar_opcoes(self) -> None:
        t, m = self.tabela, self.modelo
        for filho in t.winfo_children():
            filho.destroy()
        texto, problema = m.no_lugar_das_opcoes
        self.rodape.configure(text=" " if texto else p.RODAPE_DA_ESCOLHA)
        if texto:
            rotulo = rotular(t, text=texto, style="PainelFraco.TLabel", wraplength=880,
                             justify="left", foreground=tema.VERMELHO if problema
                             else tema.TEXTO_FRACO)
            rotulo.grid(row=0, column=0, sticky="w", pady=8)
            return
        for coluna, nome in enumerate(p.COLUNAS_DAS_OPCOES):
            t.columnconfigure(coluna, weight=1)
            ttk.Label(t, text=nome, style="Secao.TLabel").grid(
                row=0, column=coluna, sticky="w", padx=(0, 10), pady=(4, 6))
        for i, linha in enumerate(p.linhas_das_opcoes(m.escolha), start=1):
            for coluna, texto in enumerate(linha):
                ttk.Label(t, text=texto, style="Painel.TLabel").grid(
                    row=2 * i, column=coluna, sticky="w", padx=(0, 10), pady=3)
            ttk.Button(t, text="Usar esta armadura", style="Barra.TButton",
                       command=lambda i=i: self.usar(i - 1)).grid(
                row=2 * i, column=len(linha), pady=3)
        ttk.Label(t, text=p.MENOR_AREA, style="PainelFraco.TLabel",
                  font=tema.FONTE_PEQUENA).grid(row=3, column=0, columnspan=3,
                                                sticky="w")

    # ---------------------------------------------------------- resultado
    def _mostrar_resultado(self) -> None:
        pagina, m = self.area_do_resultado, self.modelo
        for filho in pagina.winfo_children():
            filho.destroy()
        pagina.columnconfigure(0, weight=1)
        f = ttk.Frame(pagina, style="Painel.TFrame", padding=(16, 12))
        f.grid(row=0, column=0, sticky="nsew")
        if m.resultado is None:
            titulo, texto = m.no_lugar_do_resultado
            if titulo:
                ttk.Label(f, text=titulo, style="Painel.TLabel",
                          font=tema.FONTE_MODULO, foreground=tema.AMARELO).pack(
                    anchor="w", pady=(0, 6))
            self._texto(f, texto, tema.TEXTO if titulo else tema.TEXTO_FRACO)
            return
        q = p.quadro(m.entrada, m.resultado)
        # Sem verde na peça inteira: só o que está na tabela foi verificado.
        self._texto(f, q.veredito, tema.DESTAQUE if q.atendido else tema.VERMELHO,
                    tema.FONTE_MODULO)
        if q.decidir:
            self._aceite(f)
        self._verificacoes(f, q)
        for texto in q.destaques:
            self._texto(f, texto, tema.AMARELO)
        for texto in q.notas:
            self._texto(f, texto, tema.TEXTO_FRACO)
        self._memorial(f, q.memorial)

    def _texto(self, f: ttk.Frame, texto: str, cor: str,
               fonte: object = tema.FONTE) -> None:
        rotulo = rotular(f, dinamico=True, text=texto, style="Painel.TLabel",
                         foreground=cor, font=fonte, justify="left", wraplength=900)
        rotulo.pack(anchor="w", pady=(0, 6))
        quebrar_na_largura(f, rotulo)

    def _aceite(self, f: ttk.Frame) -> None:
        linha = ttk.Frame(f, style="Painel.TFrame")
        linha.pack(fill="x", pady=(0, 8))
        ttk.Label(linha, text=p.ACEITE.nome, style="Secao.TLabel").pack(side="left")
        self.v_aceite = tk.StringVar(self)
        ttk.Entry(linha, textvariable=self.v_aceite, width=60).pack(side="left",
                                                                    padx=8)

        def aceitar() -> None:
            self._editar(p.ACEITE.chave, self.v_aceite.get())
            self.verificar()
        ttk.Button(linha, text="Aceitar e verificar", style="Barra.TButton",
                   command=aceitar).pack(side="left")

    def _verificacoes(self, f: ttk.Frame, q: p.Quadro) -> None:
        t = ttk.Frame(f, style="Painel.TFrame")
        t.pack(fill="x", pady=(4, 12))
        t.columnconfigure(0, weight=5)
        t.columnconfigure(1, weight=3)
        t.columnconfigure(2, weight=3)
        for coluna, nome in enumerate(p.COLUNAS_DO_RESULTADO):
            ttk.Label(t, text=nome, style="PainelFraco.TLabel",
                      font=tema.FONTE_SECAO).grid(row=0, column=coluna, sticky="w",
                                                  padx=(0, 16), pady=(0, 4))
        for i, linha in enumerate(q.linhas):
            r = 3 * i + 1
            tk.Frame(t, bg=tema.BORDA_CARTAO, height=1).grid(
                row=r, column=0, columnspan=4, sticky="ew")
            for coluna, texto in enumerate((linha.nome, linha.valor, linha.limite,
                                            linha.situacao)):
                if texto:
                    rotular(t, text=texto, style="Painel.TLabel",
                            font=tema.FONTE_SECAO if coluna == 3 else tema.FONTE,
                            foreground=COR_DA_SITUACAO.get(
                                linha.situacao, tema.TEXTO_FRACO)
                            if coluna == 3 else tema.TEXTO).grid(
                        row=r + 1, column=coluna, sticky="w", padx=(0, 16), pady=3)
            if linha.texto:
                rotular(t, text=linha.texto, style="PainelFraco.TLabel",
                        font=tema.FONTE_PEQUENA, wraplength=860, justify="left").grid(
                    row=r + 2, column=0, columnspan=4, sticky="w", pady=(0, 4))

    def _memorial(self, f: ttk.Frame, texto: str) -> None:
        linha = ttk.Frame(f, style="Painel.TFrame")
        linha.pack(fill="x", pady=(8, 4))
        ttk.Label(linha, text="Memorial do pilarete", style="Secao.TLabel").pack(
            side="left")
        ttk.Button(linha, text="Salvar", style="Barra.TButton",
                   command=lambda: self._salvar(texto)).pack(side="right")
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

    def _salvar(self, texto: str) -> None:
        caminho = filedialog.asksaveasfilename(
            title="Salvar memorial do pilarete", defaultextension=".txt",
            filetypes=[("Texto", "*.txt")])
        if caminho:
            with open(caminho, "w", encoding="utf-8") as arquivo:
                arquivo.write(texto)

    # ------------------------------------------------------------ desenho
    def _montar_desenho(self) -> None:
        pagina = Pagina(self.abas)
        self.abas.add(pagina, text=p.PAGINAS[3])
        self.vazio = ttk.Label(pagina.area, text=p.SEM_DESENHO,
                               style="PainelFraco.TLabel")
        self.canvas = suavizar_canvas(com_simbolos(tk.Canvas(
            pagina.area, bg=tema.FUNDO_DESENHO, highlightthickness=0, width=10,
            height=10)))
        self.canvas.bind("<Configure>", lambda _e: self._desenhar())
        self.legenda = Legenda(pagina.grupo("Legenda"))
        self.legenda.pack(anchor="w")

    def _desenhar(self) -> None:
        if self.modelo.resultado is not None:
            desenhar(self.canvas, self.modelo.entrada, self.modelo.resultado)

    def _mostrar_desenho(self) -> None:
        r = self.modelo.resultado
        self.legenda.mostrar([] if r is None else legenda(self.modelo.entrada, r))
        if r is None:
            self.canvas.pack_forget()
            self.vazio.pack(padx=20, pady=20, anchor="w")
        else:
            self.vazio.pack_forget()
            self.canvas.pack(fill="both", expand=True, padx=4, pady=4)
            self._desenhar()

    # ------------------------------------------------------- estado e tela
    def _editar(self, chave: str, valor: object) -> None:
        """O campo mostra até quatro casas; o estado guarda todas até ser editado."""
        atual = self.modelo.estado[chave]
        if self._preenchendo or valor == atual or (
                isinstance(atual, str) and valor == p.curto(atual)):
            return
        tinha = (self.modelo.resultado, self.modelo.escolha, self.modelo.falta,
                 self.modelo.recusa) != (None, None, "", "")
        self.modelo.mudar(chave, valor)
        self._mostrar_campos()
        if tinha:
            self._mostrar_respostas()

    def _mostrar_campos(self) -> None:
        """Leva o estado aos campos, sem disparar edição."""
        estado, (fora, aviso) = self.modelo.estado, p.apagados(self.modelo.estado)
        self._preenchendo = True
        for chave, var in self.vars.items():
            if var.get() != p.curto(estado[chave]):
                var.set(p.curto(estado[chave]))
        self._preenchendo = False
        for chave, controles in self.controles.items():
            for controle, ligado in controles:
                if chave in p.TRAVADOS and self.trava.travado:
                    ligado = "readonly"
                novo = "disabled" if chave in fora else ligado
                if str(controle.cget("state")) != novo:
                    controle.configure(state=novo)
        self.aviso_do_cortante.configure(text=aviso or " ")
        self.origem.configure(text=self.modelo.nota_das_posicoes)

    def _mostrar_respostas(self) -> None:
        self._mostrar_opcoes()
        self._mostrar_resultado()
        self._mostrar_desenho()
        self._ao_mudar()

    def _mostrar(self) -> None:
        self._mostrar_campos()
        self._mostrar_posicoes()
        self._mostrar_respostas()

    def verificar(self) -> None:
        self.modelo.verificar()
        self._mostrar_respostas()
        if self.abas.index("current") != p.PAGINAS.index("Desenho") or (
                self.modelo.resultado is None):
            self.abas.select(p.PAGINAS.index("Resultado"))

    def escolher(self) -> None:
        janela = self.winfo_toplevel()
        janela.configure(cursor="watch")        # com torção, até uns 2 s
        janela.update_idletasks()
        try:
            self.modelo.escolher({c: v.get() for c, v in self.v_busca.items()})
        finally:
            janela.configure(cursor="")
        self._mostrar_respostas()
        self.abas.select(p.PAGINAS.index("Armaduras"))

    def usar(self, indice: int) -> None:
        self.modelo.usar(indice)
        self._mostrar()
        self.abas.select(p.PAGINAS.index("Resultado"))

    def abrir(self, bloco: object) -> str:
        """Repõe o que veio do projeto; devolve o aviso, se algo não foi lido."""
        aviso = self.modelo.abrir(bloco)
        self._mostrar()
        self.abas.select(0)
        return aviso

    def bloco(self) -> dict | None:
        return p.para_projeto(self.modelo.estado)
