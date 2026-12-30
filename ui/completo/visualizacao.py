"""
visualizacao.py
----------------
Módulo Desenhos. O modelo 3D e os cortes são de `cena3d.py` e
`cortes.py`; momentos, reação e perfil vêm prontos do núcleo
(`calc_core.sapata_isolada.visual2d`/`visual3d_momentos`/`visual3d_tensoes`).
Este módulo instancia os widgets, alimenta com `definir_modelo`/`definir` e
liga os botões aos métodos que eles já expõem. Nada é calculado aqui.
"""
from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from tkinter import ttk

from calc_core.sapata_isolada.geotecnia import FONTE_2V1H, FONTE_BOUSSINESQ
from calc_core.sapata_isolada.momentos import (
    CampoMomentos,
    campo_de_grelha,
    campo_momentos,
)
from calc_core.sapata_isolada.sapata import ResultadoSapata, Sapata
from calc_core.sapata_isolada.visual2d import MapaMomentos, PerfilCortes
from calc_core.sapata_isolada.visual3d_momentos import SuperficieMomentos3D
from calc_core.sapata_isolada.visual3d_tensoes import (
    GradeTensoes,
    SuperficieTensoes3D,
    grade_de_campo_momentos,
    grade_de_grelha,
)

from . import tema
from .cena3d import Cena3D, CenaArmacao
from .cortes import ControlePlanos, PainelCortes, Planos
from .leitura import nota_do_mapa
from .molas import DesenhoMolas
from .pagina import Legenda, Pagina
from .pagina_blocos import PaginaBlocos
from .papel import fundo_branco
from .peca import CORES_ARMADURA, Peca
from .pintura_suave import suavizar, suavizar_canvas
from .simbolos import com_simbolos, rotular
from .solo_em_blocos import TEXTOS as TEXTOS_BLOCOS
from .solo_em_blocos import TITULO as TITULO_BLOCOS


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


def _centrado(canvas: tk.Canvas, cena) -> None:
    """O visualizador do núcleo só redesenha no `<Configure>`; o enquadramento
    tem de acompanhar o tamanho da tela."""
    def ajustar(_evento: tk.Event) -> None:
        if cena.modelo:
            cena.enquadrar()
            cena.desenhar()
    canvas.bind("<Configure>", ajustar, add="+")


class PaginaArmacao(Pagina):
    """Armação 3D: o aço dentro do concreto em vidro e, ao lado, as posições."""

    def __init__(self, master: tk.Misc) -> None:
        super().__init__(master)
        canvas = _canvas(self.area)
        self.cena = CenaArmacao(canvas)
        _centrado(canvas, self.cena)
        self.camera(self.cena.vista)
        self.opcoes_cena = {k: tk.BooleanVar(self, True) for k in
                            ("X", "Y", "arranque", "concreto", "chamadas")}
        self.marcas("Mostrar", [
            (texto, self.opcoes_cena[k], lambda k=k: self.cena.alternar(
                k, self.opcoes_cena[k].get()))
            for k, texto in (("X", "N1, direção X"), ("Y", "N2, direção Y"),
                             ("arranque", "Arranques do pilar"),
                             ("concreto", "Concreto"), ("chamadas", "Chamadas"))])
        self.v_separar = tk.DoubleVar(self, 0.0)
        ttk.Scale(self.grupo("Separar as camadas"), from_=0.0, to=1.0,
                  variable=self.v_separar,
                  command=lambda v: self.cena.separar(float(v))).pack(fill="x")
        self.posicoes = EsquemaDeBarras(self.grupo("Posições"))

    def atualizar(self, modelo: dict) -> None:
        self.cena.definir_modelo(modelo)
        self.posicoes.mostrar(self.cena.peca)


class EsquemaDeBarras:
    """Cada barra dobrada com as medidas por fora, o comprimento de corte e o
    peso, que são os do núcleo. Fora de escala."""

    ALTURA = 104

    def __init__(self, pai: ttk.Frame) -> None:
        self.canvas = suavizar_canvas(com_simbolos(tk.Canvas(
            pai, bg=tema.FUNDO_PAINEL, highlightthickness=0, width=10,
            height=3 * self.ALTURA)))
        self.canvas.pack(fill="x")
        self._peca: Peca | None = None
        self.canvas.bind("<Configure>", lambda _e: self._desenhar())

    def mostrar(self, peca: Peca | None) -> None:
        self._peca = peca
        self._desenhar()

    def _desenhar(self) -> None:
        c = self.canvas
        c.delete("all")
        if self._peca is None:
            return
        largura = max(c.winfo_width(), 160)
        for i, x in enumerate(self._peca.m["armaduras"]):
            self._da_malha(i, x, largura)
        if self._peca.m.get("phi_arranque_mm"):
            self._arranque(len(self._peca.m["armaduras"]) * self.ALTURA)

    def _cota(self, x0: float, y0: float, x1: float, y1: float, texto: str) -> None:
        c = self.canvas
        c.create_line(x0, y0, x1, y1, fill=tema.PETROLEO)
        for x, y in ((x0, y0), (x1, y1)):
            c.create_line(x - 3, y + 3, x + 3, y - 3, fill=tema.PETROLEO, width=2)
        em_pe = x0 == x1
        c.create_text((x0 + x1) / 2 + (6 if em_pe else 0),
                      (y0 + y1) / 2 + (0 if em_pe else 9),
                      anchor="w" if em_pe else "center", text=texto,
                      fill=tema.TEXTO, font=tema.FONTE_PEQUENA)

    def _da_malha(self, i: int, x: dict, largura: int) -> None:
        c, y, cor = self.canvas, i * self.ALTURA, CORES_ARMADURA[x["direcao"]]
        c.create_text(0, y + 9, anchor="w", fill=cor, font=tema.FONTE_SECAO,
                      text=f"N{i + 1}   {x['n']} Ø {x['phi_mm']:g} c/ "
                           f"{x['espacamento'] * 100:.0f} cm")
        x0, x1, base = 30, largura - 30, y + 48
        dobra = 22 if x["gancho"] > 0 else 0
        c.create_line(x0, base - dobra, x0, base, x1, base, x1, base - dobra,
                      fill=cor, width=4, joinstyle="round", capstyle="round")
        if dobra:
            for px, lado in ((x0 - 8, "e"), (x1 + 8, "w")):
                c.create_text(px, base - dobra / 2, anchor=lado, fill=tema.TEXTO,
                              font=tema.FONTE_PEQUENA,
                              text=f"{x['gancho'] * 100:.0f}")
        self._cota(x0, base + 11, x1, base + 11, f"{x['reto'] * 100:.0f} cm")
        c.create_text(0, y + 84, anchor="w", fill=tema.TEXTO,
                      font=tema.FONTE_PEQUENA,
                      text=f"C = {x['comprimento']:.2f} m     "
                           f"{x['peso']:.1f} kg no total")

    def _arranque(self, y: float) -> None:
        c, p, cor = self.canvas, self._peca, CORES_ARMADURA["arranque"]
        pe = p.m.get("pe_arranque")
        c.create_text(0, y + 9, anchor="w", fill=cor, font=tema.FONTE_SECAO,
                      text=f"Arranque Ø {p.m['phi_arranque_mm']:g}")
        alto, base, x = y + 24, y + 78, 40
        pontos = (x, alto, x, base) + ((x + 52, base) if pe else ())
        c.create_line(*pontos, fill=cor, width=4, joinstyle="round",
                      capstyle="round")
        self._cota(x - 14, alto + 6, x - 14, base, "")
        c.create_text(x + 12, y + 42, anchor="w", fill=tema.TEXTO,
                      font=tema.FONTE_PEQUENA,
                      text=f"{p.embutido * 100:.0f} cm dentro da sapata")
        if pe:
            self._cota(x, base + 10, x + 52, base + 10, f"{pe * 100:g} cm")


class PaginaModelo3D(Pagina):
    """Modelo 3D: a sapata no solo, aberta nos planos dos cortes."""

    def __init__(self, master: tk.Misc, planos: Planos) -> None:
        super().__init__(master)
        canvas = _canvas(self.area)
        self.visualizador = Cena3D(canvas)
        _centrado(canvas, self.visualizador)
        self.camera(self.visualizador.vista, (
            ("Perspectiva", "iso"), ("Planta", "topo"), ("Corte X", "frente"),
            ("Corte Y", "lado")))
        self.opcoes_cena = {k: tk.BooleanVar(self, True) for k in
                            ("solo", "concreto", "armaduras", "cotas")}
        self.marcas("Mostrar", [
            (k.capitalize(), v, lambda k=k, v=v: self.visualizador.alternar(
                k, v.get())) for k, v in self.opcoes_cena.items()])
        self.controle = ControlePlanos(self.grupo("Posição dos cortes"), planos)
        self.controle.pack(fill="x")
        self.legenda = Legenda(self.grupo("Legenda"))
        self.legenda.pack(anchor="w")
        planos.ouvir(lambda: self.visualizador.mover_corte(planos.x.get(),
                                                           planos.y.get()))

    def atualizar(self, modelo: dict, peca: Peca) -> None:
        self.controle.ajustar()
        self.legenda.mostrar(peca.legenda())
        self.visualizador.definir_modelo(modelo)


class _PaginaDuasVistas(Pagina):
    """Um desenho plano e um 3D da mesma grandeza, no mesmo lugar."""

    PLANA = SOLIDA = ""

    def _montar_vistas(self, altura: int) -> tuple[tk.Canvas, tk.Canvas]:
        self._quadros = {}
        self.area.rowconfigure(0, weight=1)
        self.area.columnconfigure(0, weight=1)
        for vista in ("2d", "3d"):
            f = self._quadros[vista] = ttk.Frame(self.area, style="Painel.TFrame")
            f.grid(row=0, column=0, sticky="nsew")
        self.v_vista = tk.StringVar(self, "2d")
        self.v_direcao = tk.StringVar(self, "X")
        self.escolha("Desenho", self.v_vista,
                     ((self.PLANA, "2d"), (self.SOLIDA, "3d")), self.trocar_vista)
        self._da_vista: dict[str, list[ttk.Widget]] = {"2d": [], "3d": []}
        return (_canvas_rolavel(self._quadros["2d"], altura),
                _canvas(self._quadros["3d"]))

    def trocar_vista(self) -> None:
        atual = self.v_vista.get()
        self._quadros[atual].tkraise()
        # As opções da outra vista ficam no lugar, apagadas.
        for vista, controles in self._da_vista.items():
            for w in controles:
                w.configure(state="normal" if vista == atual else "disabled")


class AbaMomentos(_PaginaDuasVistas):
    PLANA, SOLIDA = "Mapa em planta", "Superfície 3D"

    def __init__(self, master: tk.Misc) -> None:
        super().__init__(master)
        canvas2d, canvas3d = self._montar_vistas(ALTURA_MOMENTOS)
        self.mapa2d = suavizar(MapaMomentos(canvas2d))
        self.superficie3d = suavizar(SuperficieMomentos3D(canvas3d))
        self.escolha("Momento que arma", self.v_direcao,
                     (("Direção X", "X"), ("Direção Y", "Y")), self._mudar_direcao)
        self.v_fonte = tk.StringVar(self, "analitico")
        self.escolha("Cálculo", self.v_fonte,
                     (("Placa rígida", "analitico"), ("Grelha", "grelha")),
                     self._mudar_fonte)
        self.v_isolinhas = tk.BooleanVar(self, True)
        self.v_grade = tk.BooleanVar(self, False)
        self._da_vista["2d"] = self.marcas("No mapa", (
            ("Isolinhas", self.v_isolinhas, lambda: self.mapa2d.alternar(
                "mostrar_isolinhas", self.v_isolinhas.get())),
            ("Grade", self.v_grade, lambda: self.mapa2d.alternar(
                "mostrar_grade", self.v_grade.get()))))
        self._da_vista["3d"] = self.camera(self.superficie3d.vista)
        self.nota = rotular(self.opcoes, dinamico=True, text="", style="PainelFraco.TLabel",
                            wraplength=190, justify="left")
        self.nota.pack(anchor="w", padx=10, pady=(10, 0))
        self.trocar_vista()

    def _mudar_direcao(self) -> None:
        self.mapa2d.definir_direcao(self.v_direcao.get())
        self.superficie3d.definir_direcao(self.v_direcao.get())

    def _mudar_fonte(self) -> None:
        fonte = self.v_fonte.get()
        self.mapa2d.definir_fonte(fonte)
        self.superficie3d.definir_modo("grelha" if fonte == "grelha"
                                       else "superficie")

    def atualizar(self, res: ResultadoSapata, modelo: dict,
                  campo: CampoMomentos | None,
                  campo_grelha: CampoMomentos | None) -> None:
        # O núcleo escolhe a fonte: com sapata flexível a hipótese de placa
        # rígida não vale (NBR 6118, 22.6.1 e 22.6.2.3). A tela acompanha.
        if campo is not None:
            self.mapa2d.definir(campo, campo_grelha, res.rigida)
            self.v_fonte.set(self.mapa2d.fonte)
        self.superficie3d.definir(campo, campo_grelha, modelo, res.rigida)
        self._mudar_fonte()
        self.nota.configure(text=nota_do_mapa(res))


class AbaReacaoSolo(_PaginaDuasVistas):
    PLANA, SOLIDA = "Corte", "Superfície 3D"

    def __init__(self, master: tk.Misc) -> None:
        super().__init__(master)
        canvas2d, canvas3d = self._montar_vistas(ALTURA_REACAO)
        self.painel = suavizar(DesenhoMolas(canvas2d))
        self.superficie3d = suavizar(SuperficieTensoes3D(canvas3d))
        self._da_vista["2d"] = self.escolha(
            "Corte na direção", self.v_direcao, (("X", "X"), ("Y", "Y")),
            lambda: self.painel.definir_direcao(self.v_direcao.get()))
        self.v_fonte = tk.StringVar(self, "analitico")
        self._da_vista["3d"] = [
            *self.escolha("Cálculo da superfície", self.v_fonte,
                          (("Placa rígida", "analitico"), ("Grelha", "grelha")),
                          lambda: self.superficie3d.definir_fonte(
                              self.v_fonte.get())),
            *self.camera(self.superficie3d.vista)]
        self.trocar_vista()

    def atualizar(self, res: ResultadoSapata, modelo: dict,
                  campo: CampoMomentos | None) -> None:
        self.painel.definir(res.reacoes, res.classificacao, modelo)
        analitica: GradeTensoes | None = None
        if campo is not None:
            analitica = grade_de_campo_momentos(campo)
        grelha: GradeTensoes | None = None
        if res.grelha is not None:
            grelha = grade_de_grelha(res.grelha, res.grelha.ap, res.grelha.bp)
        self.superficie3d.definir(analitica, grelha, modelo, res.rigida)
        self.v_fonte.set(self.superficie3d.fonte)


class AbaPerfilGeologico(Pagina):
    """Desenho "Perfil em corte": camadas, sapata e bulbo de tensões."""

    def __init__(self, master: tk.Misc,
                 antes: Callable[[Pagina], None] = lambda _p: None) -> None:
        super().__init__(master)
        ttk.Label(self.area, text=TEXTOS_BLOCOS["perfil_em_corte"],
                  style="PainelFraco.TLabel", font=tema.FONTE_PEQUENA).pack(
            side="bottom", anchor="w", padx=12, pady=(2, 8))
        self.painel = PerfilCortes(suavizar_canvas(
            _canvas_rolavel(self.area, ALTURA_PERFIL)))
        antes(self)
        self.v_direcao = tk.StringVar(self, "X")
        self.escolha("Corte na direção", self.v_direcao, (("X", "X"), ("Y", "Y")),
                     lambda: self.painel.definir_direcao(self.v_direcao.get()))
        self.v_bulbo = tk.BooleanVar(self, True)
        # Espraiamento por camada (REQ-UI-07): alternativa ao bulbo sobre o mesmo
        # perfil natural. Não influencia recalque nem verificação (REQ-UI-04).
        self.v_espraiamento = tk.BooleanVar(self, False)
        self.marcas("Mostrar", (
            ("Bulbo de tensões", self.v_bulbo, lambda: self.painel.alternar(
                "mostrar_bulbo", self.v_bulbo.get())),
            ("Espraiamento por camada", self.v_espraiamento,
             self._alternar_espraiamento)))
        self.v_fonte_espraiamento = tk.StringVar(self, FONTE_BOUSSINESQ)
        self._radios_espraiamento = self.escolha(
            "Método do espraiamento", self.v_fonte_espraiamento,
            (("Boussinesq", FONTE_BOUSSINESQ), ("2V:1H", FONTE_2V1H)),
            lambda: self.painel.definir_fonte_espraiamento(
                self.v_fonte_espraiamento.get()))
        self._alternar_espraiamento()

    def _alternar_espraiamento(self) -> None:
        ativo = self.v_espraiamento.get()
        self.painel.alternar("mostrar_espraiamento", ativo)
        for rb in self._radios_espraiamento:
            rb.configure(state="normal" if ativo else "disabled")

    def atualizar(self, modelo: dict) -> None:
        self.painel.definir_modelo(modelo)


class AbaTensoesNoSolo(ttk.Frame):
    """Os dois desenhos das tensões no solo, um por vez e cada um com as suas
    opções; a escolha entre eles é a primeira dos dois."""

    def __init__(self, master: tk.Misc, planos: Planos) -> None:
        super().__init__(master, style="Painel.TFrame")
        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)
        self.v_desenho = tk.StringVar(self, "blocos")
        self.blocos = PaginaBlocos(self, planos, self._escolha)
        self.perfil = AbaPerfilGeologico(self, self._escolha)
        self.trocar()

    def _escolha(self, pagina: Pagina) -> None:
        pagina.escolha("Desenho", self.v_desenho, (
            (TEXTOS_BLOCOS["desenho_blocos"], "blocos"),
            (TEXTOS_BLOCOS["desenho_perfil"], "perfil")), self.trocar,
            em_linha=True)

    def trocar(self) -> None:
        for nome, pagina in (("blocos", self.blocos), ("perfil", self.perfil)):
            if nome == self.v_desenho.get():
                pagina.grid(row=0, column=0, sticky="nsew")
            else:
                pagina.grid_remove()


class PainelVisualizacao(ttk.Notebook):
    """Módulo Desenhos: uma página por desenho."""

    ORDEM = ("armacao", "modelo3d", "cortes", "momentos", "reacao", "solo")

    def __init__(self, master: tk.Misc) -> None:
        super().__init__(master, width=650, style="Principal.TNotebook")
        self.planos = Planos(self)
        self.aba_armacao = PaginaArmacao(self)
        self.aba_3d = PaginaModelo3D(self, self.planos)
        self.aba_cortes = PainelCortes(self, self.planos)
        self.aba_momentos = AbaMomentos(self)
        self.aba_reacao = AbaReacaoSolo(self)
        self.aba_solo = AbaTensoesNoSolo(self, self.planos)
        self.aba_blocos, self.aba_perfil = self.aba_solo.blocos, self.aba_solo.perfil
        for pagina, titulo in ((self.aba_armacao, "Armação 3D"),
                               (self.aba_3d, "Modelo 3D"),
                               (self.aba_cortes, "Cortes"),
                               (self.aba_momentos, "Momentos"),
                               (self.aba_reacao, "Reação do solo"),
                               (self.aba_solo, TITULO_BLOCOS)):
            self.add(pagina, text=titulo)
        self._coberturas: list[tk.Label] = []

    def atualizar(self, sapata: Sapata, res: ResultadoSapata, modelo: dict) -> None:
        for cobertura in self._coberturas:
            cobertura.destroy()
        self._coberturas.clear()
        for canvas in self._canvases():
            canvas.delete("aviso")
        peca = Peca(modelo)
        self.planos.ajustar(peca.a, peca.b)
        self.aba_armacao.atualizar(modelo)
        self.aba_3d.atualizar(modelo, peca)
        self.aba_cortes.atualizar(peca)
        campo, campo_grelha = _campos_momento(sapata, res)
        self.aba_momentos.atualizar(res, modelo, campo, campo_grelha)
        self.aba_reacao.atualizar(res, modelo, campo)
        self.aba_perfil.atualizar(modelo)
        self.aba_blocos.atualizar(sapata, res, modelo)

    # ---------------------------------------------------------------- limpar
    def _pintores(self) -> list:
        return [self.aba_armacao.cena, self.aba_3d.visualizador,
                self.aba_momentos.mapa2d, self.aba_momentos.superficie3d,
                self.aba_reacao.painel, self.aba_reacao.superficie3d,
                self.aba_perfil.painel, self.aba_blocos.cena]

    def _canvases(self) -> list[tk.Canvas]:
        """Todos os `tk.Canvas` das páginas — usado só por `limpar()`."""
        return [*(p.canvas for p in self._pintores()),
                *self.aba_cortes.canvases()]

    def limpar(self, mensagem: str = "Dados alterados — calcule (F5) para "
                                       "atualizar o resultado.") -> None:
        """Tira os desenhos da sapata anterior (MEDIA #1 do GATE 2, rodada 2):
        sem isto eles ficavam ao lado dos dados novos de um projeto aberto.

        Os widgets com `PoolCanvas` guardam os ids dos itens, então é o pool que
        tem de se limpar. E todo widget redesenha o último modelo no
        `<Configure>`; a cobertura impede que a sapata antiga reapareça."""
        for pintor in self._pintores():
            pool = getattr(pintor, "pool", None)
            if pool is not None:
                pool.limpar()
        for cena in (self.aba_armacao.cena, self.aba_3d.visualizador):
            cena.modelo = cena.peca = None
        self.aba_armacao.posicoes.mostrar(None)
        self.aba_cortes.limpar()
        self.aba_blocos.limpar()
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
