"""
resultado.py
------------
Módulo Resultados, uma página por assunto: resumo, solo e estabilidade, punção
e cisalhamento, armaduras, recalques e alertas.

Nada aqui soma, multiplica ou compara com um limite normativo: o que se escolhe
(o caso mais desfavorável) vem de `leitura.py`.
"""
from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from tkinter import ttk

from calc_core.sapata_isolada.sapata import (
    ArmaduraDirecao,
    ResultadoSapata,
)

from . import tema
from .conferencia import aprovado
from .leitura import (
    ITEM_ARMADURAS,
    ITEM_ESTABILIDADE,
    ITEM_PUNCAO,
    ITEM_RECALQUES,
    ITEM_TENSOES,
    Linha,
    _contorno_curto,
    _escolher,
    _pior_estabilidade,
    _pior_tensao,
    _piores_por_contorno,
    _status,
    armadura_transversal,
    linhas_do_resumo,
)
from .simbolos import (
    com_simbolos,
    inserir,
    rotular,
)


def _quebrar_na_largura(quadro: tk.Misc, rotulo) -> None:
    """Quebra o texto na largura do quadro.

    A folga e o passo evitam um laço sem fim: nova quebra muda a largura que o
    rótulo pede, que muda o quadro em 1 px, que pediria outra quebra."""
    atual = [0]

    def ajustar(evento) -> None:
        largura = max(evento.width - 40, 200) // 16 * 16
        if largura != atual[0]:
            atual[0] = largura
            rotulo.configure(wraplength=largura)

    quadro.bind("<Configure>", ajustar, add="+")


def _tabela(pai: ttk.Frame, colunas: tuple[str, ...],
            larguras: tuple[int, ...]) -> ttk.Treeview:
    """Primeira coluna à esquerda, as outras centradas; linha reprovada em
    vermelho (etiqueta "NÃO OK")."""
    arv = ttk.Treeview(pai, columns=colunas, show="headings", height=4)
    for i, (c, larg) in enumerate(zip(colunas, larguras)):
        lado = "center" if i else "w"
        arv.heading(c, text=c, anchor=lado)
        arv.column(c, width=larg, anchor=lado)
    arv.larguras = dict(zip(colunas, larguras))
    arv.tag_configure(_status(False), foreground=tema.cor_status(False))
    barra = ttk.Scrollbar(pai, orient="vertical", command=arv.yview)
    arv.configure(yscrollcommand=barra.set)
    # A barra primeiro: numa janela estreita quem cede largura é a tabela.
    barra.pack(side="right", fill="y")
    arv.pack(side="left", fill="both", expand=True)
    return arv


class PainelResultado(ttk.Frame):
    def __init__(self, master: tk.Misc) -> None:
        super().__init__(master, style="Painel.TFrame")
        self.v_todas = tk.BooleanVar(self, False)
        self._ultimo: ResultadoSapata | None = None
        self._montar()

    # ------------------------------------------------------------------ ui
    def _montar(self) -> None:
        self.abas = ttk.Notebook(self, style="Principal.TNotebook")
        self.abas.pack(fill="both", expand=True)

        def aba(titulo: str) -> ttk.Frame:
            f = ttk.Frame(self.abas, style="Painel.TFrame", padding=(12, 10))
            self.abas.add(f, text=titulo)
            return f

        self._montar_resumo(aba("Resumo"))
        self._montar_solo(aba("Solo e estabilidade"))
        self._montar_puncao(aba("Punção e cisalhamento"))
        self._montar_armaduras(aba("Armaduras"))
        self._montar_recalques(aba("Recalques"))
        self.aba_alertas = aba("Alertas")
        self._montar_alertas(self.aba_alertas)

    def _montar_resumo(self, aba: ttk.Frame) -> None:
        """O veredito, a dimensão adotada e um quadro com todas as verificações."""
        cab = ttk.Frame(aba, style="Painel.TFrame")
        cab.pack(fill="x", pady=(0, 10))
        self.selo = rotular(cab, text="—", style="StatusErro.TLabel",
                            anchor="center")
        self.selo.pack(side="left")
        self.dims = rotular(cab, text="—", style="Painel.TLabel",
                            font=("Segoe UI Semibold", 14))
        self.dims.pack(side="left", padx=(14, 0))
        self.governante = rotular(cab, text="—", style="PainelFraco.TLabel",
                                  wraplength=560, justify="left")
        self.governante.pack(side="left", padx=(14, 0))
        self._montar_todas(cab)

        quadro = tk.Frame(aba, bg=tema.FUNDO_CAMPO, highlightthickness=1,
                          highlightbackground=tema.BORDA_CARTAO)
        quadro.pack(fill="both", expand=True)
        self.canvas_resumo = com_simbolos(tk.Canvas(
            quadro, bg=tema.FUNDO_CAMPO, highlightthickness=0, width=10, height=10))
        barra = ttk.Scrollbar(quadro, orient="vertical",
                              command=self.canvas_resumo.yview)
        self.canvas_resumo.configure(yscrollcommand=barra.set)
        barra.pack(side="right", fill="y")
        self.canvas_resumo.pack(side="left", fill="both", expand=True)
        self.linhas: list[Linha] = []
        self.canvas_resumo.bind("<Configure>", self._desenhar_resumo)

    def _montar_todas(self, pai: ttk.Frame) -> None:
        ttk.Checkbutton(pai, text="Mostrar todas as combinações",
                        variable=self.v_todas,
                        command=self._mudar_combinacoes).pack(side="right")

    def _desenhar_resumo(self, *_args) -> None:
        """Verificação, valor, limite, quanto do limite está em uso, situação."""
        c = self.canvas_resumo
        topo = c.yview()[0]
        c.delete("all")
        if not self.linhas:
            return
        L = max(c.winfo_width(), 700)
        x_nome, x_valor, x_limite = 26, L * 0.33, L * 0.53
        x0, x1, x_fim = L * 0.66, L * 0.89, L - 16
        cheio = x0 + (x1 - x0) * 0.8        # onde fica o limite na barra
        for x, texto in ((12, "Verificação"), (x_valor, "Valor"),
                         (x_limite, "Limite"), (x0, "Uso do limite")):
            c.create_text(x, 16, text=texto, anchor="w", fill=tema.TEXTO_FRACO,
                          font=tema.FONTE_SECAO)
        c.create_text(x_fim, 16, text="Situação", anchor="e",
                      fill=tema.TEXTO_FRACO, font=tema.FONTE_SECAO)
        c.create_line(0, 32, L, 32, fill=tema.BORDA)
        # Em janela baixa as linhas apertam, para o quadro caber sem rolar.
        grupos = len({x.grupo for x in self.linhas})
        folgado = 34 + 24 * grupos + 26 * len(self.linhas) <= c.winfo_height()
        h_grupo, h_linha = (24, 26) if folgado else (21, 22)
        y, grupo = 32, ""
        for linha in self.linhas:
            if linha.grupo != grupo:
                grupo = linha.grupo
                c.create_rectangle(0, y, L, y + h_grupo, fill=tema.FUNDO, outline="")
                c.create_text(12, y + h_grupo / 2, text=grupo, anchor="w",
                              fill=tema.DESTAQUE, font=tema.FONTE_SECAO)
                y += h_grupo
            meio = y + h_linha / 2
            for x, texto in ((x_nome, linha.nome), (x_valor, linha.valor),
                             (x_limite, linha.limite)):
                c.create_text(x, meio, text=texto, anchor="w", fill=tema.TEXTO,
                              font=tema.FONTE)
            if linha.ok is not None:
                cor = tema.cor_status(linha.ok)
                c.create_text(x_fim, meio, anchor="e", fill=cor,
                              font=tema.FONTE_SECAO, text=_status(linha.ok))
                if linha.uso is not None:
                    c.create_rectangle(x0, meio - 5, x1, meio + 5, fill="#EFE6D5",
                                       outline="")
                    c.create_rectangle(
                        x0, meio - 5, x0 + (cheio - x0) * min(linha.uso, 1.25),
                        meio + 5, fill=cor, outline="")
                    c.create_line(cheio, meio - 8, cheio, meio + 8,
                                  fill=tema.VERMELHO, width=2)
            y += h_linha
            c.create_line(0, y, L, y, fill=tema.BORDA_CARTAO)
        c.configure(scrollregion=(0, 0, L, max(y, c.winfo_height())))
        c.yview_moveto(topo)

    def _montar_alertas(self, aba: ttk.Frame) -> None:
        # `width=1`: a largura vem da página, não do texto.
        self.texto_alertas = tk.Text(aba, width=1, height=4, wrap="word",
                                     bg=tema.FUNDO_CAMPO, fg=tema.TEXTO,
                                     relief="flat", font=tema.FONTE, spacing3=9,
                                     padx=14, pady=12, state="disabled",
                                     highlightthickness=1,
                                     highlightbackground=tema.BORDA_CARTAO)
        self.texto_alertas.tag_configure("falha", foreground=tema.VERMELHO)
        barra = ttk.Scrollbar(aba, orient="vertical",
                              command=self.texto_alertas.yview)
        self.texto_alertas.configure(yscrollcommand=barra.set)
        barra.pack(side="right", fill="y")
        self.texto_alertas.pack(side="left", fill="both", expand=True)

    def _cartao(self, aba: ttk.Frame, titulo: str, item: str,
                **grade) -> ttk.LabelFrame:
        """Cartão com título e, embaixo dele, o item de norma."""
        f = ttk.LabelFrame(aba, text=titulo)
        f.grid(sticky="nsew", padx=3, pady=3, **grade)
        nota = rotular(f, text=item, style="PainelFraco.TLabel",
                       font=("Segoe UI", 8), wraplength=460)
        nota.pack(anchor="w", padx=6, pady=(2, 4))
        _quebrar_na_largura(f, nota)
        return f

    def _montar_solo(self, aba: ttk.Frame) -> None:
        aba.columnconfigure(0, weight=1)
        topo = ttk.Frame(aba, style="Painel.TFrame")
        topo.grid(row=0, column=0, sticky="ew")
        self._montar_todas(topo)
        self.tab_tensoes = _tabela(
            self._cartao(aba, "Tensões no solo", ITEM_TENSOES, row=1, column=0),
            ("Combinação", "σ máx [kPa]", "σ mín [kPa]", "Limite [kPa]",
             "Situação"), (240, 120, 120, 120, 90))
        self.tab_estabilidade = _tabela(
            self._cartao(aba, "Fatores de segurança", ITEM_ESTABILIDADE,
                         row=2, column=0),
            ("Combinação", "Deslizamento", "Tombamento X", "Tombamento Y",
             "Situação"), (240, 120, 120, 120, 90))

    def _montar_puncao(self, aba: ttk.Frame) -> None:
        aba.columnconfigure(0, weight=1)
        topo = ttk.Frame(aba, style="Painel.TFrame")
        topo.grid(row=0, column=0, sticky="ew")
        self._montar_todas(topo)
        f = self._cartao(aba, "Punção e cisalhamento", ITEM_PUNCAO, row=1,
                         column=0)
        self.lbl_transversal = rotular(f, dinamico=True, style="Painel.TLabel",
                                       wraplength=500)
        self.lbl_transversal.pack(anchor="w", padx=6, pady=(0, 6))
        _quebrar_na_largura(f, self.lbl_transversal)
        self.tab_puncao = _tabela(
            f, ("Combinação", "Contorno", "Atuante", "Limite", "Uso",
                "Situação"), (230, 190, 90, 90, 70, 90))

    def _mudar_combinacoes(self) -> None:
        if self._ultimo:
            self._atualizar_resumo(self._ultimo)
            self._atualizar_verificacoes(self._ultimo)

    def _montar_armaduras(self, aba: ttk.Frame) -> None:
        aba.columnconfigure(0, weight=1)
        aba.rowconfigure(0, weight=1)
        f = self._cartao(aba, "Armaduras inferiores", ITEM_ARMADURAS, row=0,
                         column=0)
        self.frame_armaduras = ttk.Frame(f, style="Painel.TFrame")
        self.frame_armaduras.pack(fill="both", expand=True, padx=4, pady=4)

    def _montar_recalques(self, aba: ttk.Frame) -> None:
        aba.columnconfigure(0, weight=1)
        aba.rowconfigure(0, weight=1)
        f = self._cartao(aba, "Recalques", ITEM_RECALQUES, row=0, column=0)
        self.frame_recalques = ttk.Frame(f, style="Painel.TFrame")
        self.frame_recalques.pack(fill="both", expand=True, padx=4, pady=4)

    # ---------------------------------------------------------------- limpar
    def limpar(self, mensagem: str = "Dados alterados — calcule (F5) para "
                                       "atualizar o resultado.") -> None:
        """Marca o painel como OBSOLETO em relação aos dados de entrada
        atuais — chamado por `app.py::_abrir_projeto`/`_importar_excel`
        depois de repor o formulário, para que a tela nunca mostre (nem
        exporte) um resultado de um cálculo anterior junto de dados novos
        (ver defeito D3 do GATE 2, rodada 1: exportar Excel/PDF depois de
        abrir outro projeto sem apertar F5 exportava o cálculo velho)."""
        self.selo.configure(text="NÃO CALCULADO", style="PainelFraco.TLabel")
        self.dims.configure(text="—")
        self.governante.configure(text=mensagem)
        self._ultimo = None
        self.linhas = []
        self._desenhar_resumo()
        self.lbl_transversal.configure(text="")
        for arv in (self.tab_tensoes, self.tab_estabilidade, self.tab_puncao):
            arv.delete(*arv.get_children())
        for filho in self.frame_armaduras.winfo_children():
            filho.destroy()
        for filho in self.frame_recalques.winfo_children():
            filho.destroy()
        self.texto_alertas.configure(state="normal")
        self.texto_alertas.delete("1.0", "end")
        self.texto_alertas.insert("1.0", mensagem)
        self.texto_alertas.configure(state="disabled")

    # -------------------------------------------------------------- atualizar
    def atualizar(self, res: ResultadoSapata) -> None:
        self._ultimo = res
        self._atualizar_cabecalho(res)
        self._atualizar_resumo(res)
        self._atualizar_verificacoes(res)
        self._atualizar_armaduras(res)
        self._atualizar_recalques(res)
        self._atualizar_alertas(res)

    def _atualizar_cabecalho(self, res: ResultadoSapata) -> None:
        if aprovado(res):
            self.selo.configure(text="APROVADA", style="StatusOk.TLabel")
        else:
            self.selo.configure(text="REPROVADA", style="StatusErro.TLabel")
        self.dims.configure(
            text=f"{res.a:.2f} × {res.b:.2f} × {res.h:.2f} m"
                 + (f"  (aba {res.h0:.2f} m)" if res.h0 != res.h else ""))
        self.governante.configure(
            text="Geometria imposta: só verificação" if res.modo_verificacao
            else "Dimensionamento automático")

    def _atualizar_resumo(self, res: ResultadoSapata) -> None:
        self.linhas = linhas_do_resumo(res, self.v_todas.get())
        self._desenhar_resumo()

    def _atualizar_verificacoes(self, res: ResultadoSapata) -> None:
        self.lbl_transversal.configure(text=armadura_transversal(res))
        todas = self.v_todas.get()
        for arv in (self.tab_tensoes, self.tab_estabilidade, self.tab_puncao):
            arv.delete(*arv.get_children())
            # Sem todas as combinações, a coluna com o nome delas também sai.
            arv.configure(displaycolumns="#all" if todas else arv["columns"][1:])
            # O Tk alarga as colunas ao esticar a tabela, mas não as devolve.
            for coluna, largura in arv.larguras.items():
                arv.column(coluna, width=largura)
        for t in _escolher(res.tensoes, _pior_tensao(res), todas):
            self.tab_tensoes.insert("", "end", values=(
                t.combinacao, f"{t.sigma_max:.1f}", f"{t.sigma_min:.1f}",
                f"{t.limite:.0f}", _status(t.ok)), tags=(_status(t.ok),))

        def fmt(v: float) -> str:
            return "∞" if v == float("inf") else f"{v:.2f}"

        for e in _escolher(res.estabilidade, _pior_estabilidade(res), todas):
            self.tab_estabilidade.insert("", "end", values=(
                e.combinacao, fmt(e.fs_deslizamento), fmt(e.fs_tombamento_x),
                fmt(e.fs_tombamento_y), _status(e.ok)), tags=(_status(e.ok),))
        piores = _piores_por_contorno(res)
        for p in res.puncao:
            if not (todas or p.ok is False or any(p is x for x in piores)):
                continue
            self.tab_puncao.insert("", "end", values=(
                p.combinacao, _contorno_curto(p.contorno), f"{p.tau_sd:.1f}",
                f"{p.tau_rd:.1f}", f"{p.aproveitamento:.2f}", _status(p.ok)),
                tags=(_status(p.ok),))

        # Do tamanho do que mostram; as muito longas rolam.
        for arv, maximo in ((self.tab_tensoes, 6), (self.tab_estabilidade, 6),
                            (self.tab_puncao, 14)):
            arv.configure(height=min(max(len(arv.get_children()), 1), maximo))

    def _atualizar_armaduras(self, res: ResultadoSapata) -> None:
        for filho in self.frame_armaduras.winfo_children():
            filho.destroy()
        if not res.armaduras:
            return
        arv = _tabela(self.frame_armaduras,
                      ("Grandeza", *(f"Direção {ar.direcao}"
                                     for ar in res.armaduras)),
                      (260, *(200 for _ in res.armaduras)))
        self.tab_armaduras = arv
        arv.tag_configure(_status(True), foreground=tema.cor_status(True))
        arv.tag_configure("grupo", foreground=tema.DESTAQUE,
                          background=tema.FUNDO, font=tema.FONTE_SECAO)

        def grupo(titulo: str) -> None:
            arv.insert("", "end", values=(titulo,), tags=("grupo",))

        def linha(rotulo: str, valor: Callable[[ArmaduraDirecao], str]) -> None:
            arv.insert("", "end", values=(rotulo, *map(valor, res.armaduras)))

        def veredito(rotulo: str,
                     valor: Callable[[ArmaduraDirecao], bool]) -> None:
            oks = [valor(ar) for ar in res.armaduras]
            arv.insert("", "end", values=(rotulo, *map(_status, oks)),
                       tags=(_status(all(oks)),))

        grupo("Barras")
        linha("Detalhamento", lambda ar: (
            f"{ar.n_barras} Ø {ar.phi_mm:g} c/ {ar.espacamento*100:.0f} cm"
            + ("  [imposto]" if ar.imposta else "")))
        linha("Comprimento da barra [m]",
              lambda ar: f"{ar.comprimento_barra:.2f}")
        linha("Peso total [kg]", lambda ar: f"{ar.peso_total:.1f}")
        veredito("Espaçamento", lambda ar: ar.espacamento_ok)
        grupo("Flexão")
        linha("Momento de cálculo [kN·m]", lambda ar: f"{ar.Md:.1f}")
        linha("Altura útil d [m]", lambda ar: f"{ar.d:.3f}")
        linha("Linha neutra x/d", lambda ar: f"{ar.x_d:.3f}")
        linha("Modelo adotado", lambda ar: ar.modelo)
        veredito("Domínio (x/d)", lambda ar: ar.dominio_ok)
        grupo("Área de aço")
        linha("Armadura calculada [cm²]", lambda ar: f"{ar.As_calc*1e4:.2f}")
        linha("Armadura mínima [cm²]", lambda ar: f"{ar.As_min*1e4:.2f}")
        linha("Armadura adotada [cm²]", lambda ar: f"{ar.As_adot*1e4:.2f}")
        linha("Armadura efetiva [cm²]", lambda ar: f"{ar.As_efetiva*1e4:.2f}")
        veredito("Armadura suficiente", lambda ar: ar.as_suficiente)
        grupo("Ancoragem")
        linha("Ancoragem necessária [cm]", lambda ar: f"{ar.lb_necessario*100:.0f}")
        linha("Ancoragem disponível [cm]", lambda ar: f"{ar.lb_disponivel*100:.0f}")
        veredito("Ancoragem", lambda ar: ar.ancoragem_ok)

    def _atualizar_recalques(self, res: ResultadoSapata) -> None:
        for filho in self.frame_recalques.winfo_children():
            filho.destroy()
        r = res.recalques
        if r is None:
            rotular(self.frame_recalques,
                     text="Recalque não avaliado: nenhum perfil geotécnico foi "
                          "informado (ou a verificação de recalque está "
                          "desativada nas opções). Preencha o perfil em camadas "
                          "na etapa Solo para habilitar esta análise.",
                     style="PainelFraco.TLabel", wraplength=380,
                     justify="left").pack(anchor="w", padx=6, pady=6)
            return
        resumo = ttk.Frame(self.frame_recalques, style="Painel.TFrame")
        resumo.pack(side="left", anchor="n", padx=(4, 16), pady=4)
        linhas = [
            ("Tensão líquida na base [kPa]", f"{r.q_liquido:.1f}"),
            ("Profundidade de influência [m]", f"{r.profundidade_influencia:.2f}"),
            ("Recalque imediato [mm]", f"{r.recalque_imediato_mm:.1f}"),
            ("Recalque por adensamento [mm]", f"{r.recalque_adensamento_mm:.1f}"),
            ("Compressão secundária [mm]", f"{r.recalque_secundario_mm:.1f}"),
            ("TOTAL estimado [mm]",
             f"{r.recalque_total_mm:.1f}  (limite {r.limite_mm:.0f})"),
        ]
        for i, (rot, val) in enumerate(linhas):
            rotular(resumo, text=rot, style="PainelFraco.TLabel").grid(
                row=i, column=0, sticky="w", padx=4, pady=4)
            rotular(resumo, text=val, style="Painel.TLabel").grid(
                row=i, column=1, sticky="w", padx=4, pady=4)
        rotular(resumo, text=_status(r.aprovado),
                 foreground=tema.cor_status(r.aprovado),
                 background=tema.FUNDO_PAINEL, font=tema.FONTE_SECAO).grid(
            row=len(linhas), column=0, sticky="w", padx=4, pady=4)

        tabela_frame = ttk.Frame(self.frame_recalques, style="Painel.TFrame")
        tabela_frame.pack(side="left", fill="both", expand=True, padx=4, pady=4)
        arv = _tabela(tabela_frame,
                     ("Camada", "z [m]", "σ'v0", "Δσ", "recalque [mm]"),
                     (110, 80, 60, 60, 90))
        for pc in r.parcelas:
            arv.insert("", "end", values=(
                pc.camada, f"{pc.z_topo:.2f}–{pc.z_base:.2f}",
                f"{pc.sigma_v0:.1f}", f"{pc.delta_sigma:.1f}",
                f"{pc.recalque_mm:.2f}"))

    def _atualizar_alertas(self, res: ResultadoSapata) -> None:
        self.texto_alertas.configure(state="normal")
        self.texto_alertas.delete("1.0", "end")
        if res.reprovacoes:
            inserir(self.texto_alertas,
                    "\n".join(f"Não atende: {r}" for r in res.reprovacoes) + "\n")
            self.texto_alertas.tag_add("falha", "1.0", "end")
        if res.alertas:
            inserir(self.texto_alertas, "\n".join(f"• {a}" for a in res.alertas))
        elif not res.reprovacoes:
            self.texto_alertas.insert("1.0", "Nenhum alerta para esta geometria.")
        self.texto_alertas.configure(state="disabled")
