"""
geotecnia.py
------------
Módulo Geotecnia: a análise do solo sob a sapata, uma página por modelo. As três
primeiras mostram a pressão na base (placa rígida, molas de Winkler e grelha); as
outras, o que chega ao solo abaixo dela (blocos, elementos finitos e perfil).

Nada é calculado aqui: cada página mostra o que o núcleo resolveu.
"""
from __future__ import annotations

import tkinter as tk
from dataclasses import dataclass
from tkinter import ttk

from calc_core.sapata_isolada.geotecnia import FONTE_2V1H, FONTE_BOUSSINESQ
from calc_core.sapata_isolada.sapata import ResultadoSapata, Sapata
from calc_core.sapata_isolada.visual2d import PerfilCortes
from calc_core.sapata_isolada.visual3d_tensoes import (
    GradeTensoes,
    grade_de_campo_momentos,
    grade_de_grelha,
)

from . import elementos_finitos as mef
from . import tema
from .cena_pressao import ULTIMA, CenaPressao, resumo
from .cortes import Planos
from .molas import DesenhoMolas
from .pagina import LARGURA_OPCOES, Pagina, quebrar_na_largura
from .pagina_blocos import PaginaBlocos
from .pintura_suave import suavizar, suavizar_canvas
from .simbolos import rotular
from .solo_em_blocos import TEXTOS as TEXTOS_BLOCOS
from .solo_em_blocos import TITULO as TITULO_BLOCOS
from .texto_numeros import combinacao, decimais
from .visualizacao import (
    PainelDeDesenhos,
    campos_momento,
    canvas_rolavel,
    centrado,
    novo_canvas,
)

# Alturas em que os desenhos do núcleo cabem sem cortar nem sobrepor texto.
ALTURA_MOLAS = 430
ALTURA_PERFIL = 380
SEM_RESULTADO = "Sem resultado nesta sapata. Veja os alertas em Resultados."
DESCRICAO = {
    "rigida": "A base fica plana e a pressão varia em linha reta. É a hipótese usual "
              "para sapata rígida.",
    "winkler": "O solo é uma fila de molas soltas: cada ponto reage na proporção do "
               "quanto afunda.",
    "grelha": "A sapata vira uma malha de barras apoiada em molas e se deforma nas "
              "duas direções.",
}
"""O que cada modelo supõe, numa frase."""
SEM_COMPRESSAO = ("Em outras combinações o pilar não comprime a sapata, e não há pressão "
                  "para mostrar.")
"""REQ-UI-REACAO-01, texto exato."""


PUXAM = ("Em parte da base as molas puxam a sapata, o que o solo não faz. Ali o modelo "
         "não vale.")


@dataclass(frozen=True)
class Pressao:
    """O que a página de um modelo mostra; `grade` só na placa rígida e na grelha."""

    uso: str                            # se o cálculo usa o modelo, e onde
    resultado: str
    grade: GradeTensoes | None = None


def pressoes(sapata: Sapata, res: ResultadoSapata) -> dict[str, Pressao]:
    """A pressão na base pelos três modelos (REQ-UI-REACAO-01)."""
    campo, _ = campos_momento(sapata, res)
    g, comb = res.grelha, res.combinacao_do_modelo
    saida = dict.fromkeys(DESCRICAO, Pressao(" ", SEM_RESULTADO))
    if campo is not None:
        grade = grade_de_campo_momentos(campo)
        saida["rigida"] = Pressao(_uso("rigida", res), "\n".join(
            (resumo(grade, campo.combinacao), *map(decimais, campo.alertas),
             *[SEM_COMPRESSAO][:bool(res.pilar_sem_compressao)])), grade)
    if res.reacoes and comb:
        negativa = any(min(r.pressao) < 0 for r in res.reacoes.values())
        saida["winkler"] = Pressao(_uso("winkler", res), "\n".join(
            [f"{combinacao(comb)}, {ULTIMA}", *[PUXAM][:negativa]]))
    if g is not None and comb:
        grade = grade_de_grelha(g, g.ap, g.bp)
        negativa = min(map(min, grade.valores)) < 0
        saida["grelha"] = Pressao(_uso("grelha", res), "\n".join(
            [resumo(grade, comb), *[PUXAM][:negativa]]), grade)
    return saida


def _uso(modelo: str, res: ResultadoSapata) -> str:
    armadas = {ar.modelo for ar in res.armaduras}
    if modelo == "rigida":
        texto = ("Em uso no cálculo, nas combinações últimas que o solo equilibra."
                 if res.pilar_sem_compressao or res.sem_equilibrio else
                 "Em uso no cálculo, em todas as combinações últimas.")
    elif "flexao" in armadas and res.modelo_reacao in (
            "envoltoria", "elastico" if modelo == "winkler" else "grelha"):
        texto = "Em uso na flexão, junto com a placa rígida: vale o maior momento."
    else:
        texto = "Só para comparar. O cálculo não usa este modelo."
    return texto + ("\nA armadura desta sapata vem das bielas, com a pressão da placa "
                    "rígida." if armadas == {"bielas"} else "")


class _PaginaDeModelo(Pagina):
    """Página de um dos modelos de pressão na base: em cima, se o cálculo o usa e o
    resultado; embaixo, o desenho."""

    def __init__(self, master: tk.Misc) -> None:
        super().__init__(master)
        self.uso = rotular(self.area, dinamico=True, text=" ", style="Painel.TLabel",
                           justify="left")
        self.uso.pack(side="top", anchor="w", padx=12, pady=(8, 0))
        self.linha = rotular(self.area, dinamico=True, text=" ", style="Secao.TLabel",
                             justify="left")
        self.linha.pack(side="top", anchor="w", padx=12, pady=(2, 2))
        quebrar_na_largura(self.area, self.uso)
        quebrar_na_largura(self.area, self.linha)

    def _explicar(self, modelo: str) -> None:
        ttk.Label(self.grupo("Sobre o modelo"), text=DESCRICAO[modelo],
                  style="PainelFraco.TLabel", wraplength=LARGURA_OPCOES - 28,
                  justify="left").pack(anchor="w")

    def _escrever(self, p: Pressao) -> None:
        self.uso.configure(text=p.uso)
        self.linha.configure(text=p.resultado)


class PaginaPressao(_PaginaDeModelo):
    """A pressão na base em 3D, pela placa rígida ou pela grelha."""

    def __init__(self, master: tk.Misc, modelo: str) -> None:
        super().__init__(master)
        self.cena = CenaPressao(novo_canvas(self.area))
        centrado(self.cena.canvas, self.cena)
        self._explicar(modelo)
        self.camera(self.cena.vista)

    def atualizar(self, modelo: dict, p: Pressao) -> None:
        self.cena.definir(modelo, p.grade)
        self._escrever(p)

    def limpar(self) -> None:
        self.cena.grade = None
        self._escrever(Pressao(" ", " "))


class PaginaWinkler(_PaginaDeModelo):
    """A sapata apoiada nas molas, com a distribuição linear ao lado."""

    def __init__(self, master: tk.Misc) -> None:
        super().__init__(master)
        self.painel = suavizar(DesenhoMolas(canvas_rolavel(self.area, ALTURA_MOLAS)))
        self.v_direcao = tk.StringVar(self, "X")
        self.escolha("Corte na direção", self.v_direcao, (("X", "X"), ("Y", "Y")),
                     lambda: self.painel.definir_direcao(self.v_direcao.get()))
        self._explicar("winkler")

    def atualizar(self, res: ResultadoSapata, modelo: dict, p: Pressao) -> None:
        self.painel.definir(res.reacoes, res.classificacao, modelo)
        self._escrever(p)

    def limpar(self) -> None:
        self._escrever(Pressao(" ", " "))


class AbaPerfilGeologico(Pagina):
    """Página "Perfil do solo": camadas, sapata e bulbo de tensões."""

    def __init__(self, master: tk.Misc) -> None:
        super().__init__(master)
        ttk.Label(self.area, text=TEXTOS_BLOCOS["perfil_em_corte"],
                  style="PainelFraco.TLabel", font=tema.FONTE_PEQUENA).pack(
            side="bottom", anchor="w", padx=12, pady=(2, 8))
        self.painel = PerfilCortes(suavizar_canvas(
            canvas_rolavel(self.area, ALTURA_PERFIL)))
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


class PaginaElementosFinitos(Pagina):
    """O solo em elementos finitos, com as camadas. Só calcula ao ser aberta."""

    def __init__(self, master: tk.Misc) -> None:
        super().__init__(master)
        self.fixos = rotular(self.area, dinamico=True, text=mef.fixos(None),
                             style="PainelFraco.TLabel", font=tema.FONTE_PEQUENA,
                             justify="left")
        self.fixos.pack(side="bottom", anchor="w", padx=12, pady=(2, 8))
        quebrar_na_largura(self.area, self.fixos)
        self.resultado = rotular(self.area, dinamico=True, text=" ",
                                 style="Secao.TLabel")
        self.resultado.pack(side="top", anchor="w", padx=12, pady=(8, 2))
        self.cena = mef.CenaMef(novo_canvas(self.area))
        self.v_grandeza = tk.StringVar(self, "dsigma")
        self.escolha_com_indices("Cor", self.v_grandeza, mef.GRANDEZAS,
                                 self._mudar_grandeza)
        self.v_malha = tk.BooleanVar(self, True)
        self.marcas("Mostrar", (("Malha", self.v_malha, lambda: self.cena.alternar(
            "malha_a_vista", self.v_malha.get())),))
        self.sobre = rotular(self.grupo("Sobre o modelo"), dinamico=True, text=" ",
                             style="PainelFraco.TLabel", font=tema.FONTE_PEQUENA,
                             wraplength=LARGURA_OPCOES - 28, justify="left")
        self.sobre.pack(anchor="w")
        self._dados: tuple[Sapata, ResultadoSapata] | None = None
        self.bind("<Map>", lambda _e: self._preparar())

    def atualizar(self, sapata: Sapata, res: ResultadoSapata) -> None:
        self.limpar()
        self._dados = sapata, res
        if self.winfo_ismapped():
            self._preparar()

    def _mudar_grandeza(self) -> None:
        self.cena.alternar("grandeza", self.v_grandeza.get())
        self._explicar()

    def _explicar(self) -> None:
        d = self.cena.dados
        outros = mef.textos(d, self.cena.grandeza)[1:] if d else []
        self.sobre.configure(text="\n\n".join(outros) or " ")

    def limpar(self) -> None:
        self._dados = None
        self.cena.definir(None)
        self.resultado.configure(text=" ")
        self.sobre.configure(text=" ")
        self.fixos.configure(text=mef.fixos(None))

    def _preparar(self) -> None:
        if self._dados is None or self.cena.dados is not None:
            return
        self.resultado.configure(text="Calculando…")
        self.update_idletasks()
        dados = mef.resolver(*self._dados)
        self.cena.definir(dados)
        self.fixos.configure(text=mef.fixos(dados))
        self.resultado.configure(
            text=" " if dados.malha is None else mef.textos(dados)[0])
        self._explicar()


class PainelGeotecnia(PainelDeDesenhos):
    """Módulo Geotecnia, do modelo mais simples ao mais detalhado."""

    ORDEM = ("rigida", "winkler", "grelha", "blocos", "mef", "perfil")

    def __init__(self, master: tk.Misc, planos: Planos) -> None:
        super().__init__(master)
        self.aba_rigida = PaginaPressao(self, "rigida")
        self.aba_winkler = PaginaWinkler(self)
        self.aba_grelha = PaginaPressao(self, "grelha")
        self.aba_blocos = PaginaBlocos(self, planos)
        self.aba_mef = PaginaElementosFinitos(self)
        self.aba_perfil = AbaPerfilGeologico(self)
        for pagina, titulo in ((self.aba_rigida, "Placa rígida"),
                               (self.aba_winkler, "Molas de Winkler"),
                               (self.aba_grelha, "Grelha"),
                               (self.aba_blocos, TITULO_BLOCOS),
                               (self.aba_mef, mef.TITULO),
                               (self.aba_perfil, "Perfil do solo")):
            self.add(pagina, text=titulo)

    def atualizar(self, sapata: Sapata, res: ResultadoSapata, modelo: dict) -> None:
        self.descobrir()
        p = pressoes(sapata, res)
        self.aba_rigida.atualizar(modelo, p["rigida"])
        self.aba_winkler.atualizar(res, modelo, p["winkler"])
        self.aba_grelha.atualizar(modelo, p["grelha"])
        self.aba_perfil.atualizar(modelo)
        self.aba_blocos.atualizar(sapata, res, modelo)
        self.aba_mef.atualizar(sapata, res)

    def _pintores(self) -> list:
        return [self.aba_rigida.cena, self.aba_winkler.painel, self.aba_grelha.cena,
                self.aba_blocos.cena, self.aba_mef.cena, self.aba_perfil.painel]

    def _esvaziar(self) -> None:
        for pagina in (self.aba_rigida, self.aba_winkler, self.aba_grelha,
                       self.aba_blocos, self.aba_mef):
            pagina.limpar()
