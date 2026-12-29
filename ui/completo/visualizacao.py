"""
visualizacao.py
----------------
Aba "Desenhos" dos Resultados. O modelo 3D e os cortes são de `cena3d.py` e
`cortes.py`; momentos, reação e perfil vêm prontos do núcleo
(`calc_core.sapata_isolada.visual2d`/`visual3d_momentos`/`visual3d_tensoes`).
Este módulo instancia os widgets, alimenta com `definir_modelo`/`definir` e
liga os botões aos métodos que eles já expõem. Nada é calculado aqui.
"""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from calc_core.sapata_isolada.geotecnia import FONTE_2V1H, FONTE_BOUSSINESQ
from calc_core.sapata_isolada.momentos import (
    CampoMomentos,
    campo_de_grelha,
    campo_momentos,
)
from calc_core.sapata_isolada.sapata import ResultadoSapata, Sapata
from calc_core.sapata_isolada.visual2d import MapaMomentos, PerfilCortes, ReacaoSolo
from calc_core.sapata_isolada.visual3d_momentos import SuperficieMomentos3D
from calc_core.sapata_isolada.visual3d_tensoes import (
    GradeTensoes,
    SuperficieTensoes3D,
    grade_de_campo_momentos,
    grade_de_grelha,
)

from . import tema
from .cena3d import Cena3D
from .cortes import PainelCortes, Planos
from .papel import fundo_branco
from .peca import Peca
from .simbolos import com_simbolos


def _barra_ferramentas(pai: ttk.Frame) -> ttk.Frame:
    barra = ttk.Frame(pai, style="Painel.TFrame")
    barra.pack(side="top", fill="x", padx=4, pady=(4, 2))
    return barra


def _canvas(pai: ttk.Frame) -> tk.Canvas:
    c = fundo_branco(com_simbolos(tk.Canvas(pai, bg=tema.FUNDO_DESENHO,
                                            highlightthickness=0)))
    c.pack(side="top", fill="both", expand=True, padx=4, pady=(0, 4))
    return c


# Alturas em que os desenhos 2D do núcleo cabem sem cortar nem sobrepor texto.
ALTURA_MOMENTOS = 340
ALTURA_REACAO = 430
ALTURA_PERFIL = 380


def _canvas_rolavel(pai: ttk.Frame, altura_minima: int) -> tk.Canvas:
    """Canvas de desenho que nunca fica mais baixo que `altura_minima`: se a
    janela for menor, aparece rolagem em vez de o desenho sair cortado."""
    moldura = ttk.Frame(pai, style="Painel.TFrame")
    moldura.pack(side="top", fill="both", expand=True, padx=4, pady=(0, 4))
    visor = tk.Canvas(moldura, bg=tema.FUNDO_DESENHO, highlightthickness=0,
                      width=10, height=10)
    barra = ttk.Scrollbar(moldura, orient="vertical", command=visor.yview)
    visor.configure(yscrollcommand=barra.set)
    visor.pack(side="left", fill="both", expand=True)
    desenho = fundo_branco(com_simbolos(tk.Canvas(
        visor, bg=tema.FUNDO_DESENHO, highlightthickness=0)))
    item = visor.create_window((0, 0), window=desenho, anchor="nw")

    def ajustar(evento: tk.Event) -> None:
        altura = max(evento.height, altura_minima)
        visor.itemconfigure(item, width=evento.width, height=altura)
        visor.configure(scrollregion=(0, 0, evento.width, altura))
        if evento.height < altura_minima:
            barra.pack(side="right", fill="y", before=visor)
        else:
            visor.yview_moveto(0)
            barra.pack_forget()

    def rolar(passo: int) -> None:
        if visor.winfo_height() < altura_minima:
            visor.yview_scroll(passo, "units")

    visor.bind("<Configure>", ajustar)
    desenho.bind("<MouseWheel>", lambda e: rolar(-1 if e.delta > 0 else 1))
    desenho.bind("<Button-4>", lambda e: rolar(-1))
    desenho.bind("<Button-5>", lambda e: rolar(1))
    return desenho


class AbaModelo3D(ttk.Frame):
    """Aba 'Modelo 3D': a cena, com os dois cortes ao lado."""

    def __init__(self, master: tk.Misc, planos: Planos) -> None:
        super().__init__(master, style="Painel.TFrame")
        self.planos = planos
        barra = _barra_ferramentas(self)
        for rotulo, nome in (("3D", "iso"), ("Corte X", "frente"),
                             ("Corte Y", "lado"), ("Planta", "topo")):
            ttk.Button(barra, text=rotulo, style="Barra.TButton",
                       command=lambda n=nome: self.visualizador.vista(n)).pack(
                side="left", padx=2)
        ttk.Separator(barra, orient="vertical").pack(side="left", fill="y",
                                                       padx=6)
        self.opcoes: dict[str, tk.BooleanVar] = {}
        for chave, rotulo in (("solo", "Solo"), ("concreto", "Concreto"),
                              ("armaduras", "Armaduras"), ("cotas", "Cotas")):
            var = self.opcoes[chave] = tk.BooleanVar(value=True)
            ttk.Checkbutton(barra, text=rotulo, variable=var,
                            command=lambda c=chave, v=var:
                            self.visualizador.alternar(c, v.get())).pack(
                side="left", padx=4)
        self.v_cortes = tk.BooleanVar(value=True)
        ttk.Checkbutton(barra, text="Cortes ao lado", variable=self.v_cortes,
                        command=self._mostrar_cortes).pack(side="right", padx=4)

        corpo = ttk.Frame(self, style="Painel.TFrame")
        corpo.pack(fill="both", expand=True)
        corpo.rowconfigure(0, weight=1)
        corpo.columnconfigure(0, weight=11, uniform="modelo")
        corpo.columnconfigure(1, weight=9, uniform="modelo")
        self._cena = ttk.Frame(corpo, style="Painel.TFrame")
        self.cortes = PainelCortes(corpo, planos, lado_a_lado=False)
        canvas = _canvas(self._cena)
        canvas.configure(width=10, height=10)
        self.visualizador = Cena3D(canvas)
        self._mostrar_cortes()
        # O visualizador só redesenha no <Configure>, sem refazer o
        # enquadramento: calculado antes de o canvas ter tamanho, o modelo
        # ficava minúsculo no meio da tela.
        canvas.bind("<Configure>", self._reenquadrar, add="+")
        planos.ouvir(lambda: self.visualizador.mover_corte(planos.x.get(),
                                                           planos.y.get()))

    def _mostrar_cortes(self) -> None:
        ao_lado = self.v_cortes.get()
        self._cena.grid(row=0, column=0, sticky="nsew",
                        columnspan=1 if ao_lado else 2)
        if ao_lado:
            self.cortes.grid(row=0, column=1, sticky="nsew")
        else:
            self.cortes.grid_remove()

    def _reenquadrar(self, _evento: tk.Event) -> None:
        if self.visualizador.modelo:
            self.visualizador.enquadrar()
            self.visualizador.desenhar()

    def atualizar(self, modelo: dict, peca: Peca) -> None:
        self.visualizador.definir_modelo(modelo)
        self.cortes.atualizar(peca)


class AbaMomentos(ttk.Frame):
    """
    Aba 'Momentos': sub-abas com o mapa de isovalores em planta (2D) e a
    superfície tridimensional do mesmo campo — o engenheiro escolhe a
    leitura que preferir, ambas vêm do mesmo `CampoMomentos`.
    """

    def __init__(self, master: tk.Misc) -> None:
        super().__init__(master, style="Painel.TFrame")
        sub = ttk.Notebook(self)
        sub.pack(fill="both", expand=True)

        aba2d = ttk.Frame(sub, style="Painel.TFrame")
        aba3d = ttk.Frame(sub, style="Painel.TFrame")
        sub.add(aba2d, text="Mapa 2D")
        sub.add(aba3d, text="Superfície 3D")

        barra2d = _barra_ferramentas(aba2d)
        ttk.Button(barra2d, text="Direção X", style="Barra.TButton",
                   command=lambda: self._mudar_direcao_2d("X")).pack(
            side="left", padx=2)
        ttk.Button(barra2d, text="Direção Y", style="Barra.TButton",
                   command=lambda: self._mudar_direcao_2d("Y")).pack(
            side="left", padx=2)
        ttk.Separator(barra2d, orient="vertical").pack(side="left", fill="y",
                                                          padx=6)
        self.v_isolinhas = tk.BooleanVar(value=True)
        self.v_grade = tk.BooleanVar(value=False)
        ttk.Checkbutton(barra2d, text="Isolinhas", variable=self.v_isolinhas,
                        command=lambda: self.mapa2d.alternar(
                            "mostrar_isolinhas", self.v_isolinhas.get())).pack(
            side="left", padx=4)
        ttk.Checkbutton(barra2d, text="Grade", variable=self.v_grade,
                        command=lambda: self.mapa2d.alternar(
                            "mostrar_grade", self.v_grade.get())).pack(
            side="left", padx=4)
        ttk.Separator(barra2d, orient="vertical").pack(side="left", fill="y",
                                                          padx=6)
        ttk.Button(barra2d, text="Analítico", style="Barra.TButton",
                   command=lambda: self.mapa2d.definir_fonte("analitico")).pack(
            side="left", padx=2)
        ttk.Button(barra2d, text="Grelha", style="Barra.TButton",
                   command=lambda: self.mapa2d.definir_fonte("grelha")).pack(
            side="left", padx=2)
        canvas2d = _canvas_rolavel(aba2d, ALTURA_MOMENTOS)
        self.mapa2d = MapaMomentos(canvas2d)

        barra3d = _barra_ferramentas(aba3d)
        ttk.Button(barra3d, text="Direção X", style="Barra.TButton",
                   command=lambda: self._mudar_direcao_3d("X")).pack(
            side="left", padx=2)
        ttk.Button(barra3d, text="Direção Y", style="Barra.TButton",
                   command=lambda: self._mudar_direcao_3d("Y")).pack(
            side="left", padx=2)
        ttk.Separator(barra3d, orient="vertical").pack(side="left", fill="y",
                                                          padx=6)
        ttk.Button(barra3d, text="Grelha", style="Barra.TButton",
                   command=lambda: self.superficie3d.definir_modo("grelha")).pack(
            side="left", padx=2)
        ttk.Button(barra3d, text="Superfície", style="Barra.TButton",
                   command=lambda: self.superficie3d.definir_modo(
                       "superficie")).pack(side="left", padx=2)
        ttk.Separator(barra3d, orient="vertical").pack(side="left", fill="y",
                                                          padx=6)
        for rotulo, nome in (("ISO", "iso"), ("Frente", "frente"),
                             ("Lado", "lado"), ("Topo", "topo")):
            ttk.Button(barra3d, text=rotulo, style="Barra.TButton",
                       command=lambda n=nome: self.superficie3d.vista(n)).pack(
                side="left", padx=2)
        canvas3d = _canvas(aba3d)
        self.superficie3d = SuperficieMomentos3D(canvas3d)

        self._campo: CampoMomentos | None = None
        self._geometria: dict = {}

    def _mudar_direcao_2d(self, direcao: str) -> None:
        self.mapa2d.definir_direcao(direcao)

    def _mudar_direcao_3d(self, direcao: str) -> None:
        self.superficie3d.definir_direcao(direcao)

    def atualizar(self, sapata: Sapata, res: ResultadoSapata, modelo: dict,
                 campo: CampoMomentos | None,
                 campo_grelha: CampoMomentos | None) -> None:
        """
        `campo`/`campo_grelha` já vêm prontos de `_campos_momento()`
        (montada uma única vez por `PainelVisualizacao.atualizar`) — a aba
        Reação do solo consome os mesmos dois campos para a superfície de
        tensões, e recalcular `campo_momentos()` aqui duplicaria trabalho.
        """
        self._campo = campo
        self._geometria = modelo

        # Fonte padrão: quando a sapata é FLEXÍVEL a hipótese de placa rígida
        # do campo analítico não vale — ver 22.6.1/22.6.2.3. O modo "Grelha" do 3D já
        # é o padrão da aba e já usa o campo real; aqui é o Mapa 2D e o modo
        # "Superfície" do 3D que precisam saber a classificação.
        if campo is not None:
            self.mapa2d.definir(campo, campo_grelha, res.rigida)

        self.superficie3d.definir(campo, campo_grelha, modelo, res.rigida)


class AbaReacaoSolo(ttk.Frame):
    """
    Aba 'Reação do solo': sub-abas com o corte 2D (modelo rígido x
    discretizado, por direção) e a superfície tridimensional de tensão de
    contato — mesmo padrão de `AbaMomentos` ('Mapa 2D'/'Superfície 3D').
    """

    def __init__(self, master: tk.Misc) -> None:
        super().__init__(master, style="Painel.TFrame")
        sub = ttk.Notebook(self)
        sub.pack(fill="both", expand=True)

        aba2d = ttk.Frame(sub, style="Painel.TFrame")
        aba3d = ttk.Frame(sub, style="Painel.TFrame")
        sub.add(aba2d, text="Corte 2D")
        sub.add(aba3d, text="Superfície 3D")

        barra2d = _barra_ferramentas(aba2d)
        ttk.Button(barra2d, text="Direção X", style="Barra.TButton",
                   command=lambda: self._mudar_direcao("X")).pack(side="left",
                                                                    padx=2)
        ttk.Button(barra2d, text="Direção Y", style="Barra.TButton",
                   command=lambda: self._mudar_direcao("Y")).pack(side="left",
                                                                    padx=2)
        canvas2d = _canvas_rolavel(aba2d, ALTURA_REACAO)
        self.painel = ReacaoSolo(canvas2d)

        barra3d = _barra_ferramentas(aba3d)
        ttk.Button(barra3d, text="Analítico", style="Barra.TButton",
                   command=lambda: self.superficie3d.definir_fonte(
                       "analitico")).pack(side="left", padx=2)
        ttk.Button(barra3d, text="Grelha", style="Barra.TButton",
                   command=lambda: self.superficie3d.definir_fonte(
                       "grelha")).pack(side="left", padx=2)
        ttk.Separator(barra3d, orient="vertical").pack(side="left", fill="y",
                                                          padx=6)
        for rotulo, nome in (("ISO", "iso"), ("Frente", "frente"),
                             ("Lado", "lado"), ("Topo", "topo")):
            ttk.Button(barra3d, text=rotulo, style="Barra.TButton",
                       command=lambda n=nome: self.superficie3d.vista(n)).pack(
                side="left", padx=2)
        canvas3d = _canvas(aba3d)
        self.superficie3d = SuperficieTensoes3D(canvas3d)

    def _mudar_direcao(self, direcao: str) -> None:
        self.painel.definir_direcao(direcao)

    def atualizar(self, res: ResultadoSapata, modelo: dict,
                 campo: CampoMomentos | None) -> None:
        self.painel.definir(res.reacoes, res.classificacao, modelo)

        grade_analitica: GradeTensoes | None = None
        if campo is not None:
            grade_analitica = grade_de_campo_momentos(campo)
        grade_grelha: GradeTensoes | None = None
        if res.grelha is not None:
            grade_grelha = grade_de_grelha(res.grelha, res.grelha.ap,
                                           res.grelha.bp)
        self.superficie3d.definir(grade_analitica, grade_grelha, modelo,
                                  res.rigida)


class AbaPerfilGeologico(ttk.Frame):
    """Aba 'Perfil geológico': cortes com estratigrafia e bulbo de Boussinesq."""

    def __init__(self, master: tk.Misc) -> None:
        super().__init__(master, style="Painel.TFrame")
        barra = _barra_ferramentas(self)
        ttk.Button(barra, text="Corte X", style="Barra.TButton",
                   command=lambda: self._mudar_direcao("X")).pack(side="left",
                                                                    padx=2)
        ttk.Button(barra, text="Corte Y", style="Barra.TButton",
                   command=lambda: self._mudar_direcao("Y")).pack(side="left",
                                                                    padx=2)
        ttk.Separator(barra, orient="vertical").pack(side="left", fill="y",
                                                        padx=6)
        self.v_bulbo = tk.BooleanVar(value=True)
        ttk.Checkbutton(barra, text="Bulbo de tensões", variable=self.v_bulbo,
                        command=lambda: self.painel.alternar(
                            "mostrar_bulbo", self.v_bulbo.get())).pack(
            side="left", padx=4)
        ttk.Separator(barra, orient="vertical").pack(side="left", fill="y",
                                                        padx=6)
        # Espraiamento por camada (q_i, a_eq,i/b_eq,i — REQ-UI-07) — corte
        # alternativo ao bulbo acima, sobre o MESMO perfil de solo natural já
        # desenhado (nunca lastro/reforço, ver ruleset REQ-UI-03). Não
        # influencia recalque nem verificação alguma (REQ-UI-04).
        self.v_espraiamento = tk.BooleanVar(value=False)
        ttk.Checkbutton(barra, text="Espraiamento por camada",
                        variable=self.v_espraiamento,
                        command=self._alternar_espraiamento).pack(
            side="left", padx=4)
        # a6, achado 9: dois `ttk.Button` sem estado visível (nada indicava
        # qual método estava ativo) e habilitados mesmo com o checkbox acima
        # desmarcado. `ttk.Radiobutton` ligados a uma `StringVar` mostram o
        # método corrente pela própria seleção, e ficam desabilitados junto
        # com o checkbox.
        self.v_fonte_espraiamento = tk.StringVar(value=FONTE_BOUSSINESQ)
        self._radios_espraiamento: list[ttk.Radiobutton] = []
        for rotulo, valor in (("Boussinesq", FONTE_BOUSSINESQ),
                              ("2V:1H", FONTE_2V1H)):
            rb = ttk.Radiobutton(
                barra, text=rotulo, value=valor,
                variable=self.v_fonte_espraiamento,
                command=self._mudar_fonte_espraiamento,
                state="disabled")
            rb.pack(side="left", padx=2)
            self._radios_espraiamento.append(rb)
        canvas = _canvas_rolavel(self, ALTURA_PERFIL)
        self.painel = PerfilCortes(canvas)

    def _alternar_espraiamento(self) -> None:
        ativo = self.v_espraiamento.get()
        self.painel.alternar("mostrar_espraiamento", ativo)
        for rb in self._radios_espraiamento:
            rb.configure(state="normal" if ativo else "disabled")

    def _mudar_fonte_espraiamento(self) -> None:
        self.painel.definir_fonte_espraiamento(self.v_fonte_espraiamento.get())

    def _mudar_direcao(self, direcao: str) -> None:
        self.painel.definir_direcao(direcao)

    def atualizar(self, modelo: dict) -> None:
        self.painel.definir_modelo(modelo)


class PainelVisualizacao(ttk.Notebook):
    """Aba "Desenhos" dos Resultados."""

    ORDEM = ("modelo3d", "cortes", "momentos", "reacao", "perfil")

    def __init__(self, master: tk.Misc) -> None:
        super().__init__(master, width=650)
        self.planos = Planos(self)
        self.aba_3d = AbaModelo3D(self, self.planos)
        self.aba_cortes = PainelCortes(self, self.planos, lado_a_lado=True)
        self.aba_momentos = AbaMomentos(self)
        self.aba_reacao = AbaReacaoSolo(self)
        self.aba_perfil = AbaPerfilGeologico(self)
        self.add(self.aba_3d, text="Modelo 3D")
        self.add(self.aba_cortes, text="Cortes")
        self.add(self.aba_momentos, text="Momentos")
        self.add(self.aba_reacao, text="Reação do solo")
        self.add(self.aba_perfil, text="Perfil geológico")
        self._coberturas: list[tk.Label] = []

    def atualizar(self, sapata: Sapata, res: ResultadoSapata, modelo: dict) -> None:
        for cobertura in self._coberturas:
            cobertura.destroy()
        self._coberturas.clear()
        for canvas in self._canvases():
            canvas.delete("aviso")
        peca = Peca(modelo)
        self.planos.ajustar(peca.a, peca.b)
        self.aba_3d.atualizar(modelo, peca)
        self.aba_cortes.atualizar(peca)
        campo, campo_grelha = _campos_momento(sapata, res)
        self.aba_momentos.atualizar(sapata, res, modelo, campo, campo_grelha)
        self.aba_reacao.atualizar(res, modelo, campo)
        self.aba_perfil.atualizar(modelo)

    # ---------------------------------------------------------------- limpar
    def _canvases(self) -> list[tk.Canvas]:
        """Todos os `tk.Canvas` das abas — usado só por `limpar()`."""
        return [
            self.aba_3d.visualizador.canvas,
            self.aba_momentos.mapa2d.canvas,
            self.aba_momentos.superficie3d.canvas,
            self.aba_reacao.painel.canvas,
            self.aba_reacao.superficie3d.canvas,
            self.aba_perfil.painel.canvas,
            *self.aba_3d.cortes.canvases(),
            *self.aba_cortes.canvases(),
        ]

    def limpar(self, mensagem: str = "Dados alterados — calcule (F5) para "
                                       "atualizar o resultado.") -> None:
        """Simétrico a `PainelResultado.limpar` — chamado por
        `app.py::_invalidar_resultado` (MEDIA #1 do GATE 2, rodada 2):
        sem isto, `_invalidar_resultado` zerava `self._resultado`/
        `PainelResultado`, mas o modelo 3D/diagramas da sapata ANTERIOR
        continuavam desenhados aqui, ao lado de dados de entrada NOVOS já
        repostos no formulário — o usuário via um desenho que não
        correspondia a nenhum dos dois projetos (nem o antigo, calculado; nem
        o novo, ainda não calculado). Apaga tudo que os widgets de desenho
        têm no Canvas (`delete("all")` — a mesma operação que cada widget já
        faz no início do próprio `definir`/`definir_modelo`, ver
        `calc_core.sapata_isolada.visual2d`/`visual3d`) e escreve a mensagem
        no centro de cada um.

        Dois cuidados: os widgets com `PoolCanvas` guardam os ids dos itens,
        então é o pool que tem de se limpar — com um `delete("all")` direto
        ele seguia atualizando itens inexistentes e nenhum desenho voltava
        no cálculo seguinte. E todo widget redesenha o último modelo no
        `<Configure>`; a cobertura impede que a sapata antiga reapareça ao
        trocar de aba ou redimensionar."""
        for pintor in (self.aba_3d.visualizador, self.aba_momentos.mapa2d,
                       self.aba_momentos.superficie3d, self.aba_reacao.painel,
                       self.aba_reacao.superficie3d, self.aba_perfil.painel):
            pool = getattr(pintor, "pool", None)
            if pool is not None:
                pool.limpar()
        self.aba_3d.visualizador.modelo = self.aba_3d.visualizador.peca = None
        for painel in (self.aba_3d.cortes, self.aba_cortes):
            painel.limpar()
        for cobertura in self._coberturas:
            cobertura.destroy()
        self._coberturas.clear()
        for canvas in self._canvases():
            canvas.delete("all")
            cobertura = tk.Label(canvas, text=mensagem, bg=tema.FUNDO_DESENHO,
                                 fg=tema.TEXTO_DESENHO, wraplength=420,
                                 font=("Segoe UI", 10))
            cobertura.place(x=0, y=0, relwidth=1, relheight=1)
            self._coberturas.append(cobertura)
            largura = max(canvas.winfo_width(), 200)
            altura = max(canvas.winfo_height(), 80)
            canvas.create_text(
                largura / 2, altura / 2, text=mensagem, fill=tema.TEXTO_DESENHO,
                width=max(largura - 40, 120), justify="center",
                font=("Segoe UI", 10), tags="aviso")


def _campos_momento(sapata: Sapata, res: ResultadoSapata
                    ) -> tuple[CampoMomentos | None, CampoMomentos | None]:
    """
    Monta os dois campos de momento (analítico e grelha) uma única vez por
    atualização. `AbaMomentos` os consome diretamente; `AbaReacaoSolo` deriva
    a grade de tensões dos mesmos campos (`campo.sigma`/`res.grelha.pressao`,
    via `grade_de_campo_momentos`/`grade_de_grelha`) — assim `campo_momentos()`
    não é recalculado por aba.
    """
    try:
        campo = campo_momentos(sapata, res)
    except Exception:   # noqa: BLE001 — abas ficam vazias, não trava a UI
        campo = None

    campo_grelha = None
    if res.grelha is not None:
        md = {ar.direcao: ar.Md for ar in res.armaduras}
        try:
            campo_grelha = campo_de_grelha(
                res.grelha, md.get("X", 0.0), md.get("Y", 0.0),
                "ELU governante (grelha)")
        except Exception:   # noqa: BLE001 — cai no fallback analítico
            campo_grelha = None

    return campo, campo_grelha
