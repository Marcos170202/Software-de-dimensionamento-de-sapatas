"""
criterios.py
------------
Etapa "Critérios": coeficientes de norma e critérios de projeto, separados dos
dados da obra e travados até o projetista destravar.

Nada é calculado aqui. O valor padrão de cada critério é lido do próprio núcleo
(default do dataclass), nunca copiado. Cada linha diz de onde vem o padrão:
item de norma, prática consagrada ou critério de projeto.
"""
from __future__ import annotations

import inspect
import tkinter as tk
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from dataclasses import fields as dc_fields
from tkinter import messagebox, ttk

from calc_core.sapata_isolada.acoes import CasoCarga, Esforcos, gerar_combinacoes
from calc_core.sapata_isolada.geotecnia import Solo
from calc_core.sapata_isolada.materiais import (
    ALPHA_E_POR_AGREGADO,
    Aco,
    Concreto,
)
from calc_core.sapata_isolada.sapata import OpcoesProjeto

from . import tema
from .simbolos import plano, quadro, rotular

_CLASSES = {"concreto": Concreto, "aco": Aco, "solo": Solo,
            "opcoes": OpcoesProjeto}
_CASOS = {"Q": CasoCarga.acidental("Q", Esforcos()),
          "W": CasoCarga.vento("W", Esforcos())}


@dataclass(frozen=True)
class Criterio:
    objeto: str
    """`concreto`, `aco`, `solo`, `opcoes` ou o nome do caso (`Q`, `W`)."""
    campo: str
    rotulo: str
    base: str
    unidade: str = ""
    seguro: int = 0
    """+1: valor maior é mais conservador; -1: menor é; 0: depende do caso."""
    minimo: float = 0.0
    estrito: bool = True

    @property
    def chave(self) -> str:
        return f"{self.objeto}.{self.campo}"

    @property
    def padrao(self) -> float:
        if self.objeto in _CASOS:
            return getattr(_CASOS[self.objeto], self.campo)
        return next(f.default for f in dc_fields(_CLASSES[self.objeto])
                    if f.name == self.campo)


_T12 = "NBR 6118:2023, Tabela 12.1 (combinações normais)"
_T11 = "NBR 6118:2023, Tabela 11.2"
_PROJETO = "Critério de projeto (sem item de norma)"
_FS = "Prática consagrada; a NBR 6122:2022 não traz FS global"

GRUPOS: tuple[tuple[str, tuple[Criterio, ...]], ...] = (
    ("Coeficientes dos materiais (ELU)", (
        Criterio("concreto", "gamma_c", "γ_c do concreto", _T12, seguro=1,
                 minimo=1.0, estrito=False),
        Criterio("aco", "gamma_s", "γ_s do aço", _T12, seguro=1, minimo=1.0,
                 estrito=False),
        Criterio("concreto", "peso_especifico", "Peso do concreto armado",
                 "NBR 6120:2019, Tabela 1", "kN/m³"),
    )),
    ("Combinação das ações", (
        Criterio("Q", "psi0", "ψ_0 da carga acidental", _T11, seguro=1,
                 estrito=False),
        Criterio("Q", "psi1", "ψ_1 da carga acidental", _T11, seguro=1,
                 estrito=False),
        Criterio("Q", "psi2", "ψ_2 da carga acidental", _T11, seguro=1,
                 estrito=False),
        Criterio("W", "psi0", "ψ_0 do vento", _T11, seguro=1, estrito=False),
        Criterio("W", "psi1", "ψ_1 do vento", _T11, seguro=1, estrito=False),
        Criterio("W", "psi2", "ψ_2 do vento", _T11, seguro=1, estrito=False),
    )),
    ("Solo e estabilidade", (
        Criterio("solo", "fs_deslizamento", "FS ao deslizamento", _FS, seguro=1),
        Criterio("solo", "fs_tombamento", "FS ao tombamento", _FS, seguro=1),
        Criterio("opcoes", "area_comprimida_minima", "Área comprimida mínima",
                 "NBR 6122:2022, 7.6.2 (2/3 da área)", "× A", seguro=1),
        Criterio("solo", "coef_sigma_max_excentrico",
                 "Majoração de σ_adm na borda",
                 "Sem item localizado na NBR 6122:2022; confirme", seguro=-1),
        Criterio("solo", "fator_atrito_base", "Atrito na base δ/φ'", _PROJETO,
                 seguro=-1, estrito=False),
        Criterio("opcoes", "limite_recalque_mm", "Recalque admissível",
                 _PROJETO, "mm", seguro=-1),
    )),
    ("Dimensões da sapata", (
        Criterio("opcoes", "dim_minima", "Menor lado em planta",
                 "NBR 6122:2022, 7.7.1", "m", seguro=1),
        Criterio("opcoes", "h_minima", "Altura total mínima", _PROJETO, "m",
                 seguro=1),
        Criterio("opcoes", "h0_minima", "Altura mínima da aba", _PROJETO, "m",
                 seguro=1),
        Criterio("opcoes", "balanco_minimo", "Balanço mínimo por lado",
                 _PROJETO, "m"),
        Criterio("opcoes", "folga_topo", "Folga do topo além do pilar",
                 _PROJETO, "m", estrito=False),
        Criterio("opcoes", "inclinacao_max_graus",
                 "Inclinação máxima das faces", _PROJETO, "graus"),
        Criterio("opcoes", "modulo_dim", "Arredondar medidas a cada", _PROJETO,
                 "m"),
    )),
    ("Armaduras", (
        Criterio("opcoes", "fator_armadura_minima",
                 "Fração da armadura mínima",
                 "NBR 6118:2023, 19.3.3.2 e Tabela 17.3 (1 = integral)", "× A_s,mín",
                 seguro=1),
        Criterio("opcoes", "espacamento_max", "Espaçamento máximo das barras",
                 "NBR 6118:2023, 20.1", "m", seguro=-1),
        Criterio("opcoes", "espacamento_min", "Espaçamento mínimo das barras",
                 _PROJETO, "m"),
        Criterio("opcoes", "theta_minimo_biela", "Inclinação mínima da biela",
                 _PROJETO, "graus"),
    )),
)

@dataclass(frozen=True)
class SimNao:
    """Critério ligado ou desligado de `OpcoesProjeto`."""
    campo: str
    rotulo: str
    base: str

    @property
    def chave(self) -> str:
        return f"opcoes.{self.campo}"

    @property
    def padrao(self) -> bool:
        return next(f.default for f in dc_fields(OpcoesProjeto)
                    if f.name == self.campo)


SIM_NAO = {
    "Punção": SimNao("considerar_excentricidade_puncao",
                     "Somar o efeito do momento em C'",
                     "NBR 6118:2023, 19.5.2.2"),
    "Armaduras": SimNao("boa_aderencia", "Barras em zona de boa aderência",
                        "NBR 6118:2023, 9.3.1 e 9.3.2.1 (η_2 = 1,0; senão, 0,7)"),
}

SUBABAS = ("Materiais e aço", "Ações", "Solo e estabilidade",
           "Punção e cisalhamento", "Dimensões e armaduras")

CLASSES_FCK = [str(f) for f in range(20, 95, 5)]
CATEGORIAS_FYK = ["250", "500", "600"]
MESMO_ACO = "igual à sapata"

VERIFICACOES = (
    ("Compressão diagonal no contorno C (face do pilar)",
     "τ_Sd ≤ τ_Rd2 = 0,27·α_v·f_cd      α_v = 1 − f_ck/250",
     "NBR 6118:2023, 19.5.3.1. Toda sapata; governa a rígida (22.6.2.2)."),
    ("Punção no contorno C' (a 2d da face)",
     ("τ_Sd ≤ τ_Rd1 = 0,13·k_e·(100·ρ·f_ck)^{1/3}      "
      "k_e = 1 + (20/d)^{1/2} ≤ 2      ρ = (ρ_x·ρ_y)^{1/2} ≤ 0,02"),
     "NBR 6118:2023, 19.5.3.2. Obrigatória na sapata flexível (22.6.2.3)."),
    ("Cisalhamento como laje (a d da face)",
     ("V_Sd ≤ V_Rd1 = τ_Rd·k·(1,2 + 40·ρ_1)·b_w·d      τ_Rd = 0,25·f_ctd      "
      "k = 1,6 − d ≥ 1"),
     "NBR 6118:2023, 19.4.1. Usada quando C' cai fora da sapata."),
)

ARMADURA_TRANSVERSAL = (
    ("Sapata rígida",
     ("Não. Ela não rompe por tração diagonal, e sim por compressão diagonal "
      "(NBR 6118:2023, 22.6.2.2).")),
    ("Sapata flexível",
     ("Só se τ_Sd > τ_Rd1 em C' (19.5.3.3). No modo automático, a altura "
      "aumenta até dispensar essa armadura. O programa só aprova sapata "
      "rígida.")),
    ("Medidas impostas",
     ("Se τ_Sd > τ_Rd1, o programa reprova e avisa. Ele ainda não dimensiona a "
      "armadura de punção (τ_Rd3).")),
)

CRITERIOS: tuple[Criterio, ...] = tuple(c for _, cs in GRUPOS for c in cs)

# NBR 6118:2023, Tabela 11.2, p. 65: ψ_0, ψ_1, ψ_2 das cargas de utilização.
PSI_POR_USO = {
    "Residencial": (0.5, 0.4, 0.3),
    "Comercial ou público": (0.7, 0.6, 0.4),
    "Biblioteca ou garagem": (0.8, 0.7, 0.6),
}

AVISO_DESTRAVAR = (
    "Os critérios valem para todo o cálculo e, em sua maioria, vêm de norma.\n\n"
    "O que você alterar fica marcado nesta tela e registrado nos alertas, no "
    "memorial e nas exportações.\n\nDestravar para editar?")


def texto_numero(valor: float) -> str:
    return f"{valor:.4g}"


def textos_alterados(valores: Mapping[str, float | bool]) -> list[str]:
    """Um texto por critério de `valores` (por chave) que saiu do padrão."""
    return [f"Critério alterado pelo projetista: {c.rotulo} = "
            f"{valores[c.chave]:.10g} {c.unidade}".rstrip()
            + f" (padrão {texto_numero(c.padrao)}; {c.base})."
            for c in CRITERIOS if valores[c.chave] != c.padrao] + [
        f"Critério alterado pelo projetista: {s.rotulo} = "
        f"{'sim' if valores[s.chave] else 'não'} ({s.base})."
        for s in SIM_NAO.values() if valores[s.chave] != s.padrao]


class BarraTrava(ttk.Frame):
    """Situação da trava e o botão que a abre e fecha. Destravar pede
    confirmação; travar, não."""

    def __init__(self, master: tk.Misc, ao_mudar: Callable[[bool], None],
                 aviso: str = AVISO_DESTRAVAR) -> None:
        super().__init__(master, style="Painel.TFrame", padding=(12, 8))
        self._ao_mudar = ao_mudar
        self._aviso = aviso
        self.travado = True
        self.situacao = ttk.Label(self, style="Secao.TLabel")
        self.situacao.pack(side="left")
        self.botao = ttk.Button(self, command=self.alternar)
        self.botao.pack(side="right")

    def alternar(self) -> None:
        if self.travado and not messagebox.askyesno(
                "Destravar critérios", plano(self._aviso), parent=self):
            return
        self.definir(not self.travado)

    def definir(self, travado: bool) -> None:
        self.travado = travado
        self.situacao.configure(
            text="Travado: os valores não podem ser editados" if travado
            else "Destravado: edição liberada",
            foreground=tema.DESTAQUE if travado else tema.VERMELHO)
        self.botao.configure(
            text="Destravar para editar" if travado else "Travar",
            style="TButton" if travado else "Acento.TButton")
        self._ao_mudar(travado)


class PainelCriterios:
    """Monta a etapa dentro de `pai`. `vars` guarda um `tk.Variable` por
    critério; os materiais ficam em `v_fck`, `v_fyk`, `v_fyk_arranque`,
    `v_agregado` e `v_cobrimento`."""

    def __init__(self, pai: ttk.Frame,
                 abrir_pilarete: Callable[[], None] = lambda: None) -> None:
        self.vars: dict[str, tk.Variable] = {}
        self._controles: list[tuple[tk.Widget, str]] = []
        self._situacoes: dict[str, tk.Widget] = {}
        self._abrir_pilarete = abrir_pilarete

        self.trava = BarraTrava(pai, self._aplicar_trava)
        self.trava.grid(row=0, column=0, sticky="ew", padx=8, pady=(8, 4))
        self.btn_padroes = ttk.Button(self.trava, text="Voltar aos padrões",
                                      command=self.restaurar)
        self.btn_padroes.pack(side="right", padx=(0, 8))
        self.abas = ttk.Notebook(pai, style="Principal.TNotebook")
        self.abas.grid(row=1, column=0, sticky="nsew", padx=8, pady=(4, 8))
        pai.rowconfigure(1, weight=1)
        paginas = []
        for titulo in SUBABAS:
            pagina = ttk.Frame(self.abas, padding=(2, 4))
            self.abas.add(pagina, text=titulo)
            for c in range(2):
                pagina.columnconfigure(c, weight=1, uniform="criterios")
            paginas.append(pagina)
        materiais, acoes, solo, puncao, detalhes = paginas
        self._materiais(materiais)
        self._grupo(materiais, 1, 0, 0)
        self._aco_por_elemento(materiais)
        self._grupo(acoes, 0, 1, 0, antes=self._linha_uso)
        self._acoes_fixas(acoes)
        self._grupo(solo, 0, 2, 0)
        self._puncao(puncao)
        self._grupo(detalhes, 0, 3, 0)
        self._grupo(detalhes, 0, 4, 1)
        self.trava.definir(True)

    def _cartao(self, pai: ttk.Frame, titulo: str, linha: int, coluna: int,
                colunas: int = 1) -> ttk.LabelFrame:
        f = quadro(pai, titulo)
        f.grid(row=linha, column=coluna, columnspan=colunas, sticky="nsew",
               padx=6, pady=6)
        f.columnconfigure(3, weight=1)
        return f

    def _nota(self, f: ttk.LabelFrame, linha: int, texto: str,
              limite: int = 0) -> None:
        rotular(f, text=texto, style="PainelFraco.TLabel",
               font=tema.FONTE_PEQUENA, wraplength=limite,
               justify="left").grid(row=linha, column=0, columnspan=4,
                                    sticky="w", padx=10, pady=(1, 5))

    def _grupo(self, pai: ttk.Frame, linha: int, indice: int, coluna: int,
               antes: Callable[[ttk.LabelFrame], int] | None = None) -> None:
        titulo, criterios = GRUPOS[indice]
        f = self._cartao(pai, titulo, linha, coluna)
        r = antes(f) if antes else 0
        for c, seguinte in zip(criterios, (*criterios[1:], None), strict=True):
            self._linha(f, r, c)
            r += 1
            # Uma citação só para linhas seguidas com a mesma origem.
            if seguinte is None or seguinte.base != c.base:
                self._nota(f, r, c.base)
                r += 1
        if titulo in SIM_NAO:
            self._linha_sim_nao(f, r, SIM_NAO[titulo])

    # ------------------------------------------------------------- materiais
    def _escolha(self, f: ttk.Widget, linha: int, nome: str, simbolo: str,
                 unidade: str, valores: list[str], padrao: str,
                 digitavel: bool = False, largura: int = 8) -> tk.StringVar:
        rotular(f, text=nome, style="Painel.TLabel").grid(
            row=linha, column=0, sticky="w", padx=(10, 8), pady=4)
        var = tk.StringVar(value=padrao)
        if valores:
            campo: ttk.Entry = ttk.Combobox(f, textvariable=var, values=valores,
                                            width=largura)
        else:
            campo = ttk.Entry(f, textvariable=var, width=largura + 2,
                              justify="right")
        campo.grid(row=linha, column=2, sticky="w", pady=4)
        rotular(f, text=simbolo, style="Secao.TLabel").grid(
            row=linha, column=1, sticky="e", padx=(0, 6), pady=4)
        rotular(f, text=unidade, style="PainelFraco.TLabel").grid(
            row=linha, column=3, sticky="w", padx=(6, 10), pady=4)
        self._controles.append(
            (campo, "readonly" if valores and not digitavel else "normal"))
        return var

    def _materiais(self, pai: ttk.Frame) -> None:
        f = self._cartao(pai, "Concreto", 0, 0)
        self.v_fck = self._escolha(f, 0, "Resistência característica", "f_ck",
                                   "MPa", CLASSES_FCK, "30", digitavel=True)
        self.v_agregado = self._escolha(f, 1, "Agregado graúdo", "", "",
                                        sorted(ALPHA_E_POR_AGREGADO), "granito")
        self.v_cobrimento = self._escolha(f, 2, "Cobrimento nominal", "c_nom",
                                          "cm (NBR 6118:2023, Tabela 7.2)", [],
                                          "4.5")
        self.lbl_concreto = rotular(f, dinamico=True, style="PainelFraco.TLabel")
        self.lbl_concreto.grid(row=3, column=0, columnspan=4, sticky="w",
                               padx=10, pady=(4, 8))
        g = self._cartao(pai, "Aço da sapata", 0, 1)
        self.v_fyk = self._escolha(g, 0, "Resistência característica", "f_yk",
                                   "MPa (CA-25, CA-50 ou CA-60)", CATEGORIAS_FYK,
                                   "500")
        self.lbl_aco = rotular(g, dinamico=True, style="PainelFraco.TLabel")
        self.lbl_aco.grid(row=1, column=0, columnspan=4, sticky="w", padx=10,
                          pady=(4, 8))

    def mostrar_materiais(self, concreto: Concreto | None,
                          aco: Aco | None) -> None:
        """Propriedades que o núcleo devolve para o que está nos campos."""
        falta = "Complete os dados para ver as resistências de cálculo.\n\n"
        self.lbl_concreto.configure(text=falta if concreto is None else (
            f"f_cd = {concreto.fcd:.1f} MPa     f_ctm = {concreto.fctm:.2f} MPa"
            f"     f_ctd = {concreto.fctd:.2f} MPa\n"
            f"E_ci = {concreto.Eci / 1000:.1f} GPa     "
            f"E_cs = {concreto.Ecs / 1000:.1f} GPa     "
            f"α_E = {concreto.alpha_e:g}"))
        self.lbl_aco.configure(text=falta if aco is None else (
            f"{aco.categoria}     f_yd = {aco.fyd:.1f} MPa\n"
            f"E_s = {aco.Es / 1000:.0f} GPa (8.3.5)     "
            f"η_1 = {aco.eta1:g} (aderência, Tabela 8.2)"))

    def _aco_por_elemento(self, pai: ttk.Frame) -> None:
        f = self._cartao(pai, "Aço em cada elemento", 1, 1)

        def fixo(linha: int, nome: str, texto: str) -> None:
            rotular(f, text=nome, style="Painel.TLabel").grid(
                row=linha, column=0, sticky="w", padx=(10, 8), pady=4)
            rotular(f, text=texto, style="PainelFraco.TLabel").grid(
                row=linha, column=2, columnspan=2, sticky="w", pady=4)

        fixo(0, "Barras inferiores, direção X", "aço da sapata (principal)")
        fixo(1, "Barras inferiores, direção Y", "o mesmo da direção X (principal)")
        self.v_fyk_arranque = self._escolha(
            f, 2, "Arranques do pilar", "f_yk", "MPa",
            [MESMO_ACO, *CATEGORIAS_FYK], MESMO_ACO, largura=13)
        rotular(f, text="Pilarete: barras e estribos", style="Painel.TLabel").grid(
            row=3, column=0, sticky="w", padx=(10, 8), pady=4)
        ttk.Button(f, text="Abrir o pilarete", command=self._abrir_pilarete
                   ).grid(row=3, column=2, columnspan=2, sticky="w", pady=4)
        fixo(4, "Punção e cisalhamento", "sem armadura transversal")
        self._nota(f, 5, "Na sapata as duas direções são principais: a NBR "
                         "6118:2023, 22.6.2, exige flexão calculada em ambas.",
                   430)

    def fyk_arranque(self) -> float | None:
        """`None` quando os arranques usam o aço da sapata."""
        texto = self.v_fyk_arranque.get()
        return None if texto == MESMO_ACO else float(texto)

    # ---------------------------------------------------------------- punção
    def _puncao(self, pai: ttk.Frame) -> None:
        f = self._cartao(pai, "O que o programa verifica", 0, 0, colunas=2)
        for i, (nome, formula, base) in enumerate(VERIFICACOES):
            rotular(f, text=nome, style="Secao.TLabel").grid(
                row=3 * i, column=0, columnspan=4, sticky="w", padx=10,
                pady=(8, 2))
            rotular(f, text=formula, style="Painel.TLabel").grid(
                row=3 * i + 1, column=0, columnspan=4, sticky="w", padx=10)
            self._nota(f, 3 * i + 2, base)
        self._linha_sim_nao(f, 9, SIM_NAO["Punção"])
        g = self._cartao(pai, "Precisa de armadura transversal?", 1, 0,
                         colunas=2)
        for i, (caso, texto) in enumerate(ARMADURA_TRANSVERSAL):
            rotular(g, text=caso, style="Painel.TLabel").grid(
                row=i, column=0, sticky="w", padx=(10, 14), pady=4)
            rotular(g, text=texto, style="PainelFraco.TLabel").grid(
                row=i, column=1, columnspan=3, sticky="w", pady=4)

    def _linha_sim_nao(self, f: ttk.LabelFrame, r: int, c: SimNao) -> None:
        var = self.vars[c.chave] = tk.BooleanVar(value=c.padrao)
        caixa = ttk.Checkbutton(f, text=c.rotulo, variable=var)
        caixa.grid(row=r, column=0, columnspan=3, sticky="w", padx=8,
                   pady=(6, 0))
        self._controles.append((caixa, "normal"))
        situacao = self._situacoes[c.chave] = ttk.Label(f, style="Painel.TLabel")
        situacao.grid(row=r, column=3, sticky="w", padx=(4, 8), pady=(6, 0))
        self._nota(f, r + 1, c.base)

        def atualizar(*_args) -> None:
            igual = var.get() == c.padrao
            situacao.configure(text="padrão" if igual else "alterado",
                               foreground=tema.VERDE if igual else tema.AMARELO)

        var.trace_add("write", atualizar)
        atualizar()

    # ---------------------------------------------------------------- linhas
    def _linha(self, f: ttk.LabelFrame, r: int, c: Criterio) -> None:
        rotular(f, text=c.rotulo, style="Painel.TLabel").grid(
            row=r, column=0, sticky="w", padx=(10, 8), pady=(5, 0))
        var = self.vars[c.chave] = tk.StringVar(value=texto_numero(c.padrao))
        entrada = ttk.Entry(f, textvariable=var, width=8, justify="right")
        entrada.grid(row=r, column=1, sticky="w", pady=(5, 0))
        self._controles.append((entrada, "normal"))
        rotular(f, text=c.unidade, style="PainelFraco.TLabel").grid(
            row=r, column=2, sticky="w", padx=(4, 6), pady=(5, 0))
        situacao = self._situacoes[c.chave] = ttk.Label(f, style="Painel.TLabel")
        situacao.grid(row=r, column=3, sticky="w", padx=(4, 8), pady=(5, 0))
        var.trace_add("write", lambda *_: self._atualizar_situacao(c))
        self._atualizar_situacao(c)

    def _linha_uso(self, f: ttk.LabelFrame) -> int:
        ttk.Label(f, text="Preencher pelo uso", style="Painel.TLabel").grid(
            row=0, column=0, sticky="w", padx=(10, 8), pady=(6, 2))
        self.uso = ttk.Combobox(f, state="disabled", width=22,
                                values=list(PSI_POR_USO))
        self.uso.grid(row=0, column=1, columnspan=3, sticky="w", pady=(6, 2))
        self.uso.bind("<<ComboboxSelected>>", self._aplicar_uso)
        return 1

    def _aplicar_uso(self, _evento: tk.Event | None = None) -> None:
        for campo, valor in zip(("psi0", "psi1", "psi2"),
                                PSI_POR_USO[self.uso.get()], strict=True):
            self.vars[f"Q.{campo}"].set(texto_numero(valor))

    def _acoes_fixas(self, pai: ttk.Frame) -> None:
        """γ_f das ações: o núcleo escreve "1.4G" no nome das combinações, então
        editar o valor faria o memorial mentir. Fica só à vista."""
        f = self._cartao(pai, "Majoração das ações (ELU)", 0, 1)
        p = inspect.signature(gerar_combinacoes).parameters
        for r, (nome, campo) in enumerate((
                ("γ_g permanente desfavorável", "gamma_g"),
                ("γ_g permanente favorável", "gamma_g_favoravel"),
                ("γ_q variável", "gamma_q"))):
            rotular(f, text=nome, style="Painel.TLabel").grid(
                row=r, column=0, sticky="w", padx=(10, 8), pady=(5, 0))
            ttk.Label(f, text=texto_numero(p[campo].default),
                      style="Painel.TLabel", width=8, anchor="e").grid(
                row=r, column=1, sticky="w", pady=(5, 0))
            ttk.Label(f, text="fixo nesta versão",
                      style="PainelFraco.TLabel").grid(
                row=r, column=3, sticky="w", padx=(4, 8), pady=(5, 0))
        self._nota(f, 3, "NBR 6118:2023, Tabela 11.1 (combinações normais)")

    # ----------------------------------------------------------------- trava
    def _aplicar_trava(self, travado: bool) -> None:
        for controle, livre in self._controles:
            fechado = ("readonly" if controle.winfo_class() == "TEntry"
                       else "disabled")
            controle.configure(state=fechado if travado else livre)
        self.uso.configure(state="disabled" if travado else "readonly")
        self.btn_padroes.configure(state="disabled" if travado else "normal")

    def restaurar(self) -> None:
        for c in CRITERIOS:
            self.vars[c.chave].set(texto_numero(c.padrao))
        for s in SIM_NAO.values():
            self.vars[s.chave].set(s.padrao)
        self.uso.set("")

    # -------------------------------------------------------------- situação
    def _atualizar_situacao(self, c: Criterio) -> None:
        rotulo = self._situacoes.get(c.chave)
        if rotulo is None:
            return
        try:
            valor = self._valor(c)
        except ValueError:
            rotulo.configure(text="valor inválido", foreground=tema.VERMELHO)
            return
        if valor == c.padrao:
            rotulo.configure(text="padrão", foreground=tema.VERDE)
            return
        texto, cor = f"alterado (padrão {texto_numero(c.padrao)})", tema.AMARELO
        if c.seguro and (valor - c.padrao) * c.seguro < 0:
            texto = f"menos seguro que o padrão {texto_numero(c.padrao)}"
            cor = tema.VERMELHO
        rotulo.configure(text=texto, foreground=cor)

    # ------------------------------------------------------ leitura e escrita
    def _valor(self, c: Criterio) -> float:
        texto = self.vars[c.chave].get().strip().replace(",", ".")
        if texto == texto_numero(c.padrao):
            return c.padrao        # 2/3 aparece como 0.6667, mas vale 2/3
        try:
            valor = float(texto)
        except ValueError:
            raise ValueError(
                f'Critérios: "{c.rotulo}" está vazio ou não é número.') from None
        valido = valor > c.minimo if c.estrito else valor >= c.minimo
        if not valido or valor == float("inf"):
            relacao = "maior que" if c.estrito else "no mínimo"
            raise ValueError(f'Critérios: "{c.rotulo}" deve ser {relacao} '
                             f"{texto_numero(c.minimo)}.")
        return valor

    def ler(self, objeto: str) -> dict[str, float | bool]:
        """Argumentos do construtor do núcleo para `objeto`."""
        lidos: dict[str, float | bool] = {
            c.campo: self._valor(c) for c in CRITERIOS if c.objeto == objeto}
        if objeto == "opcoes":
            lidos |= {s.campo: self.vars[s.chave].get() for s in SIM_NAO.values()}
        return lidos

    def preencher(self, objeto: str, origem: object | None) -> None:
        """Mostra os valores de `origem`, ou os padrões se for `None`."""
        for c in CRITERIOS:
            if c.objeto == objeto:
                valor = (c.padrao if origem is None
                         else getattr(origem, c.campo))
                self.vars[c.chave].set(texto_numero(c.padrao)
                                       if valor == c.padrao else f"{valor:.10g}")
        if objeto == "opcoes":
            for s in SIM_NAO.values():
                self.vars[s.chave].set(s.padrao if origem is None
                                       else getattr(origem, s.campo))

    def alterados(self) -> list[str]:
        """Um texto por critério fora do padrão, para os alertas e o memorial."""
        return textos_alterados(
            {c.chave: self._valor(c) for c in CRITERIOS}
            | {s.chave: self.vars[s.chave].get() for s in SIM_NAO.values()})
