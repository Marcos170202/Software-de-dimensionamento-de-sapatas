"""
painel_memorial.py
------------------
Módulo Memorial, em três abas: as folhas prontas com as exportações, a
identificação do documento e o que entra nele.
"""
from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from dataclasses import fields
from tkinter import ttk

from . import tema
from .documento import DO_PROFISSIONAL, ROTULOS, Identificacao
from .envio_memorial import MODULOS
from .imagens import imagem
from .memorial_conteudo import CAPITULOS, TITULO_CAMADAS
from .memorial_opcoes import (
    Memorial,
    OpcoesMemorial,
    gerar,
    guardar_profissional,
    ler_profissional,
)
from .previa_folhas import PreviaFolhas
from .simbolos import rotular

ESPERA_MS = 350
"""Pausa na digitação antes de refazer as folhas."""


class PainelMemorial(ttk.Frame):
    def __init__(self, master: tk.Misc) -> None:
        super().__init__(master, style="Painel.TFrame")
        self.enviados = {m: tk.BooleanVar(self, False) for m in MODULOS}
        self.memorial: Memorial | None = None
        self.ao_exportar: Callable[[str], None] = lambda _formato: None
        self.ao_exportar_excel: Callable[[], None] = lambda: None
        self.ao_mudar_envio: Callable[[], None] = lambda: None
        self._calculo: tuple | None = None
        self._espera: str | None = None
        inicial = ler_profissional(Identificacao())
        self.campos = {f.name: tk.StringVar(self, getattr(inicial, f.name))
                       for f in fields(Identificacao)}
        self.capitulos = {k: tk.BooleanVar(self, True) for k in CAPITULOS}
        self.v_sumario = tk.BooleanVar(self, True)
        self.v_folha_nova = tk.BooleanVar(self, False)
        self.v_pranchas = tk.BooleanVar(self, False)
        self.v_camadas = tk.BooleanVar(self, False)

        self.abas = ttk.Notebook(self, style="Principal.TNotebook")
        self.abas.pack(fill="both", expand=True)
        for titulo, montar in (("Folhas", self._montar_folhas),
                               ("Identificação", self._montar_identificacao),
                               ("Conteúdo", self._montar_conteudo)):
            aba = ttk.Frame(self.abas, style="Painel.TFrame", padding=8)
            self.abas.add(aba, text=titulo)
            montar(aba)
        for var in self.campos.values():
            var.trace_add("write", lambda *_: self._agendar())
        for var in self.enviados.values():
            var.trace_add("write", lambda *_: self._mudar_envio())
        self._mostrar_falta()

    # ------------------------------------------------------------------- abas
    def _montar_folhas(self, aba: ttk.Frame) -> None:
        barra = ttk.Frame(aba, style="Painel.TFrame")
        barra.pack(fill="x", pady=(0, 8))
        for icone, texto, comando in (
                ("pdf", "Exportar PDF", lambda: self.ao_exportar("pdf")),
                ("word", "Exportar Word", lambda: self.ao_exportar("docx")),
                ("excel", "Exportar Excel", lambda: self.ao_exportar_excel())):
            ttk.Button(barra, text=f" {texto}", compound="left", command=comando,
                       image=imagem(self, f"faixa_{icone}")).pack(
                side="left", padx=(0, 8))
        self.lbl_pagina = rotular(barra, text="", style="PainelFraco.TLabel")
        self.lbl_pagina.pack(side="right")
        self.previa = PreviaFolhas(aba)
        self.previa.pack(fill="both", expand=True)
        self.previa.ao_mudar_pagina = self._mostrar_pagina

    def _montar_identificacao(self, aba: ttk.Frame) -> None:
        aba.columnconfigure((0, 1), weight=1, uniform="id")
        for coluna, (titulo, nomes) in enumerate((
                ("Projeto", [n for n in ROTULOS if n not in DO_PROFISSIONAL]),
                ("Responsável técnico", DO_PROFISSIONAL))):
            quadro = ttk.LabelFrame(aba, text=titulo, padding=(12, 8))
            quadro.grid(row=0, column=coluna, sticky="nsew", padx=4)
            quadro.columnconfigure(1, weight=1)
            for linha, nome in enumerate(nomes):
                ttk.Label(quadro, text=ROTULOS[nome], style="Painel.TLabel").grid(
                    row=linha, column=0, sticky="w", pady=4)
                entrada = ttk.Entry(quadro, textvariable=self.campos[nome])
                entrada.grid(row=linha, column=1, sticky="ew", padx=(12, 0), pady=4)
                if nome in DO_PROFISSIONAL:
                    entrada.bind("<FocusOut>", lambda _e: self._guardar())
        self.lbl_falta = rotular(aba, text="", style="PainelFraco.TLabel",
                                 foreground=tema.AMARELO)
        self.lbl_falta.grid(row=1, column=0, columnspan=2, sticky="w", padx=8,
                            pady=(12, 2))
        ttk.Label(aba, style="PainelFraco.TLabel", justify="left",
                  text="Campo em branco sai em amarelo no memorial. Data em branco: "
                       "vale o dia da emissão.\nOs dados do responsável ficam "
                       "guardados neste computador.").grid(
            row=2, column=0, columnspan=2, sticky="w", padx=8)

    def _montar_conteudo(self, aba: ttk.Frame) -> None:
        aba.columnconfigure((0, 1, 2), weight=1, uniform="ct")
        grupos = (
            ("Capítulos", [(t, self.capitulos[k]) for k, t in CAPITULOS.items()]
             + [(TITULO_CAMADAS, self.v_camadas)]),
            ("Dados das etapas, em anexo", list(self.enviados.items())),
            ("Formato", [("Sumário", self.v_sumario),
                         ("Cada capítulo em folha nova", self.v_folha_nova),
                         ("Pranchas A3 no fim (só no PDF)", self.v_pranchas)]))
        for coluna, (titulo, itens) in enumerate(grupos):
            quadro = ttk.LabelFrame(aba, text=titulo, padding=(12, 8))
            quadro.grid(row=0, column=coluna, sticky="nsew", padx=4)
            for rotulo, var in itens:
                # Os anexos já avisam pela própria variável.
                extra = {} if coluna == 1 else {"command": self.refazer}
                ttk.Checkbutton(quadro, text=rotulo, variable=var, **extra).pack(
                    anchor="w", pady=4)
        ttk.Label(aba, style="PainelFraco.TLabel",
                  text="Introdução, dados de entrada e considerações finais, com os "
                       "avisos, sempre entram.").grid(
            row=1, column=0, columnspan=3, sticky="w", padx=8, pady=(12, 0))

    def _mostrar_pagina(self, atual: int, total: int) -> None:
        self.lbl_pagina.configure(
            text=f"Página {atual} de {total}" if total else "")

    def _mostrar_falta(self) -> None:
        n = self.opcoes().em_branco()
        self.lbl_falta.configure(text="Identificação completa." if not n else (
            f"{n} campo{'s' if n > 1 else ''} por preencher."))

    # ----------------------------------------------------------------- opções
    @property
    def identificacao(self) -> Identificacao:
        return Identificacao(**{k: v.get().strip() for k, v in self.campos.items()})

    def opcoes(self) -> OpcoesMemorial:
        return OpcoesMemorial(
            self.identificacao,
            {k for k, v in self.capitulos.items() if not v.get()},
            self.v_sumario.get(), self.v_folha_nova.get(), self.v_pranchas.get(),
            self.v_camadas.get())

    def repor_opcoes(self, o: OpcoesMemorial) -> None:
        """As de um projeto aberto; sem responsável, vale o deste computador."""
        i = ler_profissional(o.identificacao)
        for k, v in self.campos.items():
            v.set(getattr(i, k))
        for k, v in self.capitulos.items():
            v.set(k not in o.retirados)
        self.v_sumario.set(o.sumario)
        self.v_folha_nova.set(o.capitulo_em_folha_nova)
        self.v_pranchas.set(o.com_pranchas)
        self.v_camadas.set(o.tensoes_por_camada)
        self.refazer()

    def _guardar(self) -> None:
        try:
            guardar_profissional(self.identificacao)
        except OSError:
            pass            # sem permissão no disco: vale só para esta sessão

    # --------------------------------------------------------------- conteúdo
    def atualizar(self, sapata, res, modelo: dict, casos, proveniencia) -> None:
        self._calculo = (sapata, res, modelo, casos, proveniencia)
        self.refazer()

    def _agendar(self) -> None:
        self._mostrar_falta()
        self._cancelar()
        self._espera = self.after(ESPERA_MS, self.refazer)

    def _cancelar(self) -> None:
        if self._espera is not None:
            self.after_cancel(self._espera)
            self._espera = None

    def _mudar_envio(self) -> None:
        self.refazer()
        self.ao_mudar_envio()

    def refazer(self) -> None:
        self._cancelar()
        self._mostrar_falta()
        if self._calculo is None:
            return
        self.memorial = gerar(self.opcoes(), *self._calculo,
                              [m for m, v in self.enviados.items() if v.get()])
        self.previa.mostrar(self.memorial.folhas)

    def pronto(self) -> Memorial | None:
        """O memorial com o que acabou de ser digitado."""
        if self._espera is not None:
            self.refazer()
        return self.memorial

    def limpar(self, mensagem: str) -> None:
        self._calculo = self.memorial = None
        self.previa.esvaziar(mensagem)
