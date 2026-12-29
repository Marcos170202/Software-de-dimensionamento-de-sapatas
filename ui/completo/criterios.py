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
from collections.abc import Callable
from dataclasses import dataclass
from dataclasses import fields as dc_fields
from tkinter import messagebox, ttk

from calc_core.sapata_isolada.acoes import CasoCarga, Esforcos, gerar_combinacoes
from calc_core.sapata_isolada.geotecnia import Solo
from calc_core.sapata_isolada.materiais import Aco, Concreto
from calc_core.sapata_isolada.sapata import OpcoesProjeto

from . import tema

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
    ("Resistências de cálculo (ELU)", (
        Criterio("concreto", "gamma_c", "γ_c do concreto", _T12, seguro=1,
                 minimo=1.0, estrito=False),
        Criterio("aco", "gamma_s", "γ_s do aço", _T12, seguro=1, minimo=1.0,
                 estrito=False),
        Criterio("concreto", "peso_especifico", "Peso do concreto armado",
                 "NBR 6120:2019, Tabela 1", "kN/m³"),
    )),
    ("Combinação das ações", (
        Criterio("Q", "psi0", "ψ₀ da carga acidental", _T11, seguro=1,
                 estrito=False),
        Criterio("Q", "psi1", "ψ₁ da carga acidental", _T11, seguro=1,
                 estrito=False),
        Criterio("Q", "psi2", "ψ₂ da carga acidental", _T11, seguro=1,
                 estrito=False),
        Criterio("W", "psi0", "ψ₀ do vento", _T11, seguro=1, estrito=False),
        Criterio("W", "psi1", "ψ₁ do vento", _T11, seguro=1, estrito=False),
        Criterio("W", "psi2", "ψ₂ do vento", _T11, seguro=1, estrito=False),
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
    ("Dimensões e detalhamento", (
        Criterio("opcoes", "dim_minima", "Menor lado em planta",
                 "NBR 6122:2022, 7.7.1", "m", seguro=1),
        Criterio("opcoes", "h_minima", "Altura total mínima", _PROJETO, "m",
                 seguro=1),
        Criterio("opcoes", "h0_minima", "Altura mínima da aba", _PROJETO, "m",
                 seguro=1),
        Criterio("opcoes", "modulo_dim", "Arredondar medidas a cada", _PROJETO,
                 "m"),
        Criterio("opcoes", "espacamento_max", "Espaçamento máximo das barras",
                 "NBR 6118:2023, 20.1", "m", seguro=-1),
        Criterio("opcoes", "espacamento_min", "Espaçamento mínimo das barras",
                 _PROJETO, "m"),
    )),
)

CRITERIOS: tuple[Criterio, ...] = tuple(c for _, cs in GRUPOS for c in cs)

# NBR 6118:2023, Tabela 11.2, p. 65: ψ₀, ψ₁, ψ₂ das cargas de utilização.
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
                "Destravar critérios", self._aviso, parent=self):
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
    """Monta a etapa dentro de `pai` e guarda um `StringVar` por critério."""

    def __init__(self, pai: ttk.Frame) -> None:
        self.vars: dict[str, tk.StringVar] = {}
        self._entradas: list[ttk.Entry] = []
        self._situacoes: dict[str, ttk.Label] = {}

        self.trava = BarraTrava(pai, self._aplicar_trava)
        self.trava.grid(row=0, column=0, columnspan=2, sticky="ew", padx=8,
                        pady=(8, 4))
        self.btn_padroes = ttk.Button(self.trava, text="Voltar aos padrões",
                                      command=self.restaurar)
        self.btn_padroes.pack(side="right", padx=(0, 8))
        for i, (titulo, criterios) in enumerate(GRUPOS):
            quadro = ttk.LabelFrame(pai, text=titulo)
            quadro.grid(row=1 + i // 2, column=i % 2, sticky="nsew", padx=8,
                        pady=6)
            quadro.columnconfigure(3, weight=1)
            linha = 0
            if titulo.startswith("Combinação"):
                linha = self._linha_uso(quadro)
            for c, seguinte in zip(criterios, (*criterios[1:], None),
                                   strict=True):
                self._linha(quadro, linha, c)
                linha += 1
                # Uma citação só para linhas seguidas com a mesma origem.
                if seguinte is None or seguinte.base != c.base:
                    ttk.Label(quadro, text=c.base, style="PainelFraco.TLabel",
                              font=tema.FONTE_PEQUENA).grid(
                        row=linha, column=0, columnspan=4, sticky="w", padx=10,
                        pady=(1, 4))
                    linha += 1
            if titulo.startswith("Resistências"):
                self._linhas_fixas(quadro, linha)
        self.trava.definir(True)

    # ---------------------------------------------------------------- linhas
    def _linha(self, f: ttk.LabelFrame, r: int, c: Criterio) -> None:
        ttk.Label(f, text=c.rotulo, style="Painel.TLabel").grid(
            row=r, column=0, sticky="w", padx=(10, 8), pady=(5, 0))
        var = self.vars[c.chave] = tk.StringVar(value=texto_numero(c.padrao))
        entrada = ttk.Entry(f, textvariable=var, width=8, justify="right")
        entrada.grid(row=r, column=1, sticky="w", pady=(5, 0))
        self._entradas.append(entrada)
        ttk.Label(f, text=c.unidade, style="PainelFraco.TLabel").grid(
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

    def _linhas_fixas(self, f: ttk.LabelFrame, r: int) -> None:
        """γ_f das ações: o núcleo escreve "1.4G" no nome das combinações, então
        editar o valor faria o memorial mentir. Fica só à vista."""
        p = inspect.signature(gerar_combinacoes).parameters
        for rotulo, nome in (("γ_g permanente desfavorável", "gamma_g"),
                             ("γ_g permanente favorável", "gamma_g_favoravel"),
                             ("γ_q variável", "gamma_q")):
            ttk.Label(f, text=rotulo, style="Painel.TLabel").grid(
                row=r, column=0, sticky="w", padx=(10, 8), pady=(5, 0))
            ttk.Label(f, text=texto_numero(p[nome].default),
                      style="Painel.TLabel", width=8, anchor="e").grid(
                row=r, column=1, sticky="w", pady=(5, 0))
            ttk.Label(f, text="fixo nesta versão",
                      style="PainelFraco.TLabel").grid(
                row=r, column=3, sticky="w", padx=(4, 8), pady=(5, 0))
            r += 1
        ttk.Label(f, text="NBR 6118:2023, Tabela 11.1 (combinações normais)",
                  style="PainelFraco.TLabel", font=tema.FONTE_PEQUENA).grid(
            row=r, column=0, columnspan=4, sticky="w", padx=10, pady=(0, 8))

    # ----------------------------------------------------------------- trava
    def _aplicar_trava(self, travado: bool) -> None:
        for entrada in self._entradas:
            entrada.configure(state="readonly" if travado else "normal")
        self.uso.configure(state="disabled" if travado else "readonly")
        self.btn_padroes.configure(state="disabled" if travado else "normal")

    def restaurar(self) -> None:
        for c in CRITERIOS:
            self.vars[c.chave].set(texto_numero(c.padrao))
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

    def ler(self, objeto: str) -> dict[str, float]:
        """Argumentos do construtor do núcleo para `objeto`."""
        return {c.campo: self._valor(c) for c in CRITERIOS if c.objeto == objeto}

    def preencher(self, objeto: str, origem: object | None) -> None:
        """Mostra os valores de `origem`, ou os padrões se for `None`."""
        for c in CRITERIOS:
            if c.objeto == objeto:
                valor = (c.padrao if origem is None
                         else getattr(origem, c.campo))
                self.vars[c.chave].set(texto_numero(c.padrao)
                                       if valor == c.padrao else f"{valor:.10g}")

    def alterados(self) -> list[str]:
        """Um texto por critério fora do padrão, para os alertas e o memorial."""
        return [f"Critério alterado pelo projetista: {c.rotulo} = "
                f"{self._valor(c):.10g} {c.unidade}".rstrip()
                + f" (padrão {texto_numero(c.padrao)}; {c.base})."
                for c in CRITERIOS if self._valor(c) != c.padrao]
