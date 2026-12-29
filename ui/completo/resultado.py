"""
resultado.py
------------
Aba 5 (Resultados): o semáforo de verificações, os quadros-resumo e o memorial.

Nada aqui soma, multiplica ou compara com um limite normativo: cada método
`_pior_*` só faz `max`/`min` de Python sobre listas que `ResultadoSapata` já
trouxe prontas, para mostrar o caso mais desfavorável — a mesma técnica que
`relatorio.memorial` usa para ordenar as tabelas do memorial em texto.
"""
from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from tkinter import ttk

from calc_core.sapata_isolada.sapata import (
    ArmaduraDirecao,
    ResultadoSapata,
    Sapata,
    VerificacaoPuncao,
)

from . import tema
from .conferencia import aprovado
from .imagens import imagem
from .simbolos import (
    com_simbolos,
    inserir,
    rotular,
    texto_memorial,
)

ITEM_TENSOES = "NBR 6122:2022 §7.1/§7.6.1 — tensão admissível na base"
ITEM_ESTABILIDADE = ("Deslizamento e tombamento — FS global = 1,5: prática "
                     "consagrada, SEM respaldo normativo direto. A NBR "
                     "6122:2022 §6.2.1.1.2 trata o assunto só por coeficientes "
                     "parciais (equivalente 1,68 a 2,35). Valor sob decisão de "
                     "engenharia pendente (ver ruleset.yaml).")
ITEM_PUNCAO = ("NBR 6118:2023 §19.5.3.1 (C) · §19.5.3.2 (C') · "
               "§19.4.1 (cisalhamento como laje)")
ITEM_ARMADURAS = ("NBR 6118:2023 §17.2.2 (flexão) · §19.3.3.2 (A_s,mín) · "
                   "§9.4.2.4 (ancoragem) · §22.6.3 (bielas, sapata rígida)")
ITEM_RECALQUES = "NBR 6122:2022 §6.2.2.2/§7.4 — deslocamentos e sua verificação"


def _status(ok: bool) -> str:
    return "OK" if ok else "NÃO OK"


def _pior_tensao(res: ResultadoSapata):
    if not res.tensoes:
        return None
    return max(res.tensoes, key=lambda t: t.sigma_max / max(t.limite, 1e-9))


def _pior_estabilidade(res: ResultadoSapata):
    if not res.estabilidade:
        return None
    return min(res.estabilidade,
               key=lambda e: min(e.fs_deslizamento, e.fs_tombamento_x,
                                  e.fs_tombamento_y))


def _pior_puncao(res: ResultadoSapata):
    if not res.puncao:
        return None
    return max(res.puncao, key=lambda p: p.aproveitamento)


def _contorno_curto(nome: str) -> str:
    """O nome do contorno que cabe na coluna da tabela."""
    if nome.startswith("cisalhamento"):
        return f"Cisalhamento {nome.split('dir. ')[1][0]} [kN/m]"
    return {"C (": "C, compressão diagonal", "C' (a": "C', tração diagonal",
            "C' (2": "C' fora da sapata"}[
        next(p for p in ("C (", "C' (a", "C' (2") if nome.startswith(p))]


def armadura_transversal(res: ResultadoSapata) -> str:
    """Se a sapata precisa de armadura de punção ou de cisalhamento, segundo os
    vereditos que o núcleo já deu."""
    puncao = [p for p in res.puncao if p.contorno.startswith("C'")]
    corte = [p for p in res.puncao if p.contorno.startswith("cisalhamento")]
    if not all(p.ok for p in puncao):
        return ("Armadura de punção: τ_Sd > τ_Rd1 em C'. Aumente h, ou "
                "dimensione a armadura à parte (NBR 6118:2023, 19.5.3.3): o "
                "programa não faz esse cálculo.")
    if not all(p.ok for p in corte):
        return ("Armadura de cisalhamento: V_Sd > V_Rd1. Aumente h: o programa "
                "não dimensiona armadura transversal (NBR 6118:2023, 19.4.2).")
    if not res.puncao:
        return ""
    if res.rigida:
        motivo = "sapata rígida não rompe por tração diagonal (22.6.2.2)"
    elif corte:
        motivo = "V_Sd ≤ V_Rd1 (NBR 6118:2023, 19.4.1)"
    else:
        motivo = "τ_Sd ≤ τ_Rd1 em C' (NBR 6118:2023, 19.5.3.2)"
    return f"Armadura de punção e de cisalhamento: dispensada; {motivo}."


class _Tile(ttk.Frame):
    """Um dos seis cartões de resumo do cabeçalho."""

    def __init__(self, master: tk.Misc, titulo: str) -> None:
        super().__init__(master, style="Tile.TFrame", padding=(11, 8, 5, 8))
        tk.Frame(self, bg=tema.OURO).place(
            x=0, y=0, width=3, relheight=1, bordermode="outside")
        cab = ttk.Frame(self, style="TileCab.TFrame")
        cab.pack(fill="x")
        rotular(cab, text=titulo, style="Tile.TLabel",
                  foreground=tema.TEXTO_FRACO,
                  font=tema.FONTE_SECAO).pack(side="left")
        self.selo = rotular(cab, style="Tile.TLabel",
                              image=imagem(self, "selo_neutro"))
        self.selo.pack(side="right")
        self.valor = rotular(self, text="—", style="Tile.TLabel",
                               font=("Consolas", 11, "bold"))
        self.valor.pack(anchor="w", pady=(4, 0))
        self.detalhe = rotular(self, text="", style="Tile.TLabel",
                                 font=("Segoe UI", 8), wraplength=170,
                                 justify="left")
        self.detalhe.pack(anchor="w", pady=(2, 0))
        self.bind("<Configure>", lambda e: self.detalhe.configure(
            wraplength=max(e.width - 24, 80)))

    def definir(self, valor: str, detalhe: str, ok: bool | None) -> None:
        self.valor.configure(text=valor)
        self.detalhe.configure(text=detalhe)
        cor = tema.TEXTO_FRACO if ok is None else tema.cor_status(ok)
        self.valor.configure(foreground=cor)
        self.selo.configure(image=imagem(self, {
            None: "selo_neutro", True: "selo_ok", False: "selo_erro"}[ok]))


def _tabela(pai: ttk.Frame, colunas: tuple[str, ...],
            larguras: tuple[int, ...]) -> ttk.Treeview:
    arv = ttk.Treeview(pai, columns=colunas, show="headings", height=8)
    for c, rot, larg in zip(colunas, colunas, larguras):
        arv.heading(c, text=rot)
        arv.column(c, width=larg, anchor="center")
    barra = ttk.Scrollbar(pai, orient="vertical", command=arv.yview)
    arv.configure(yscrollcommand=barra.set)
    # A barra primeiro: numa janela estreita quem cede largura é a tabela.
    barra.pack(side="right", fill="y")
    arv.pack(side="left", fill="both", expand=True)
    return arv


class PainelResultado(ttk.Frame):
    def __init__(self, master: tk.Misc) -> None:
        super().__init__(master, style="Painel.TFrame")
        self._montar()

    # ------------------------------------------------------------------ ui
    def _montar(self) -> None:
        cab = ttk.Frame(self, style="Painel.TFrame")
        cab.pack(fill="x", padx=8, pady=(8, 4))
        self.selo = rotular(cab, text="—", style="StatusErro.TLabel",
                              anchor="center")
        self.selo.pack(side="left")
        self.dims = rotular(cab, text="—", style="Painel.TLabel",
                              font=("Consolas", 13, "bold"))
        self.dims.pack(side="left", padx=(14, 0))
        self.governante = rotular(cab, text="—", style="PainelFraco.TLabel",
                                    wraplength=640, justify="left")
        self.governante.pack(side="left", padx=(14, 0))

        self.aviso_obsoleto = rotular(
            self, style="Banner.TLabel", padding=(12, 6),
            text="Os dados de entrada mudaram depois deste cálculo. Os "
                 "resultados e as exportações ainda são os do cálculo "
                 "anterior: clique em Dimensionar sapata (F5).")

        tiles = ttk.Frame(self, style="Painel.TFrame")
        tiles.pack(fill="x", padx=6, pady=(0, 6))
        self._quadro_tiles = tiles
        for i in range(6):
            tiles.columnconfigure(i, weight=1, uniform="tiles")
        titulos = ["Tensão no solo", "Estabilidade", "Punção/cisalhamento",
                   "Rigidez", "Flexão", "Recalque"]
        self.tiles: dict[str, _Tile] = {}
        for i, titulo in enumerate(titulos):
            t = _Tile(tiles, titulo)
            t.grid(row=0, column=i, sticky="nsew", padx=3, pady=3)
            self.tiles[titulo] = t

        # `app.py` insere o painel de desenhos à esquerda deste divisor.
        self.divisor = ttk.PanedWindow(self, orient="horizontal")
        # Largura pedida: sem ela os desenhos tomam o espaço e, na janela
        # mínima, os títulos destas abas saem cortados.
        notebook = ttk.Notebook(self.divisor, width=450)
        self.divisor.add(notebook, weight=1)
        self.abas = notebook
        self._montar_aba_utilizacao(notebook)
        self._montar_aba_verificacoes(notebook)
        self._montar_aba_armaduras(notebook)
        self._montar_aba_recalques(notebook)
        self._montar_aba_memorial(notebook)

        alertas_frame = ttk.LabelFrame(self, text="Alertas")
        alertas_frame.pack(side="bottom", fill="x", padx=8, pady=(0, 8))
        self.divisor.pack(fill="both", expand=True, padx=8, pady=4)
        self.texto_alertas = tk.Text(alertas_frame, height=3, wrap="word",
                                     bg=tema.FUNDO_CAMPO, fg=tema.AMARELO,
                                     insertbackground=tema.TEXTO, relief="flat",
                                     font=("Segoe UI", 8), state="disabled")
        self.texto_alertas.pack(fill="x", padx=4, pady=4)

    def _montar_aba_utilizacao(self, notebook: ttk.Notebook) -> None:
        aba = ttk.Frame(notebook, style="Painel.TFrame")
        notebook.add(aba, text="Utilização")
        self.canvas_utilizacao = com_simbolos(tk.Canvas(
            aba, bg=tema.FUNDO_CAMPO, highlightthickness=0))
        barra = ttk.Scrollbar(aba, orient="vertical",
                              command=self.canvas_utilizacao.yview)
        self.canvas_utilizacao.configure(yscrollcommand=barra.set)
        barra.pack(side="right", fill="y")
        self.canvas_utilizacao.pack(side="left", fill="both", expand=True)
        self._linhas_utilizacao: list[tuple[str, float, float, str, bool]] = []
        self.canvas_utilizacao.bind("<Configure>", self._desenhar_utilizacao)

    def _atualizar_utilizacao(self, res: ResultadoSapata) -> None:
        """Pares solicitante/limite que o núcleo já devolveu. A estabilidade
        fica de fora: ali o valor tem de ser MAIOR que o mínimo, e misturar
        os dois sentidos no mesmo gráfico confundiria a leitura."""
        linhas = [(f"Tensão no solo — {t.combinacao}", t.sigma_max, t.limite,
                   "kPa", t.ok) for t in res.tensoes]
        piores: dict[str, VerificacaoPuncao] = {}
        for p in res.puncao:
            atual = piores.get(p.contorno)
            if atual is None or p.aproveitamento > atual.aproveitamento:
                piores[p.contorno] = p
        linhas += [(f"{c} — {p.combinacao}", p.tau_sd, p.tau_rd, "", p.ok)
                   for c, p in piores.items()]
        for a in res.armaduras:
            linhas.append((f"Ancoragem {a.direcao} (necessária / disponível)",
                           a.lb_necessario, a.lb_disponivel, "m",
                           a.ancoragem_ok))
        if res.recalques is not None:
            r = res.recalques
            linhas.append(("Recalque total", r.recalque_total_mm, r.limite_mm,
                           "mm", r.aprovado))
        self._linhas_utilizacao = linhas
        self._desenhar_utilizacao()

    def _desenhar_utilizacao(self, *_args) -> None:
        """Barras com o limite de cada verificação no mesmo alinhamento.
        A divisão abaixo é só escala de desenho: os números escritos são os
        do núcleo, e a cor é o veredito dele."""
        c = self.canvas_utilizacao
        c.delete("all")
        if not self._linhas_utilizacao:
            return
        largura = max(c.winfo_width(), 200)
        x0, x_limite, passo = 12, 12 + (largura - 24) * 0.8, 52
        y = 34
        c.create_text(x_limite, 12, text="limite", fill=tema.VERMELHO,
                      font=("Segoe UI", 8))
        for rotulo, valor, limite, unidade, ok in self._linhas_utilizacao:
            c.create_text(x0, y + 8, text=rotulo, anchor="sw", fill=tema.TEXTO,
                          font=("Segoe UI", 8), width=largura - 130)
            c.create_text(largura - 12, y + 8, anchor="se", fill=tema.cor_status(ok),
                          font=("Segoe UI Semibold", 8),
                          text=f"{valor:.4g} / {limite:.4g} {unidade}".strip())
            fracao = min(valor / limite, 1.24) if limite > 0 else 1.24
            c.create_rectangle(x0, y + 11, largura - 12, y + 23,
                               fill="#EFE6D5", outline="")
            c.create_rectangle(x0, y + 11, x0 + (x_limite - x0) * fracao,
                               y + 23, fill=tema.cor_status(ok), outline="")
            c.create_line(x_limite, y + 8, x_limite, y + 26,
                          fill=tema.VERMELHO, width=2)
            y += passo
        c.configure(scrollregion=(0, 0, largura, y))

    def _montar_aba_verificacoes(self, notebook: ttk.Notebook) -> None:
        aba = ttk.Frame(notebook, style="Painel.TFrame")
        notebook.add(aba, text="Verificações")
        sub = ttk.Notebook(aba)
        sub.pack(fill="both", expand=True)

        f1 = ttk.Frame(sub, style="Painel.TFrame")
        sub.add(f1, text="Tensões")
        rotular(f1, text=ITEM_TENSOES, style="PainelFraco.TLabel",
                  font=("Segoe UI", 8)).pack(anchor="w", padx=4, pady=(4, 0))
        self.tab_tensoes = _tabela(
            f1, ("Combinação", "σ máx [kPa]", "σ mín [kPa]", "limite [kPa]",
                 "status"), (140, 80, 80, 80, 60))

        f2 = ttk.Frame(sub, style="Painel.TFrame")
        sub.add(f2, text="Estabilidade")
        rotular(f2, text=ITEM_ESTABILIDADE, style="PainelFraco.TLabel",
                  font=("Segoe UI", 8), wraplength=420).pack(anchor="w", padx=4,
                                                             pady=(4, 0))
        self.tab_estabilidade = _tabela(
            f2, ("Combinação", "FS desliz.", "FS tomb.X", "FS tomb.Y", "status"),
            (150, 80, 80, 80, 60))

        f3 = ttk.Frame(sub, style="Painel.TFrame")
        sub.add(f3, text="Punção/Cisalhamento")
        rotular(f3, text=ITEM_PUNCAO, style="PainelFraco.TLabel",
                  font=("Segoe UI", 8), wraplength=420).pack(anchor="w", padx=4,
                                                              pady=(4, 0))
        self.lbl_transversal = rotular(f3, dinamico=True, style="Painel.TLabel",
                                      wraplength=420)
        self.lbl_transversal.pack(anchor="w", padx=4, pady=4)
        self.tab_puncao = _tabela(
            f3, ("Combinação", "Contorno", "Atuante", "Limite", "Uso", "status"),
            (92, 148, 58, 52, 40, 48))

    def _montar_aba_armaduras(self, notebook: ttk.Notebook) -> None:
        aba = ttk.Frame(notebook, style="Painel.TFrame")
        notebook.add(aba, text="Armaduras")
        rotular(aba, text=ITEM_ARMADURAS, style="PainelFraco.TLabel",
                  font=("Segoe UI", 8), wraplength=420).pack(anchor="w", padx=6,
                                                              pady=(6, 4))
        self.frame_armaduras = ttk.Frame(aba, style="Painel.TFrame")
        self.frame_armaduras.pack(fill="both", expand=True, padx=4, pady=4)

    def _montar_aba_recalques(self, notebook: ttk.Notebook) -> None:
        aba = ttk.Frame(notebook, style="Painel.TFrame")
        notebook.add(aba, text="Recalques")
        rotular(aba, text=ITEM_RECALQUES, style="PainelFraco.TLabel",
                  font=("Segoe UI", 8)).pack(anchor="w", padx=6, pady=(6, 4))
        self.frame_recalques = ttk.Frame(aba, style="Painel.TFrame")
        self.frame_recalques.pack(fill="both", expand=True, padx=4, pady=4)

    def _montar_aba_memorial(self, notebook: ttk.Notebook) -> None:
        aba = ttk.Frame(notebook, style="Painel.TFrame")
        notebook.add(aba, text="Memorial")
        self.texto_memorial = tk.Text(aba, wrap="none", bg=tema.FUNDO_CAMPO,
                                      fg=tema.TEXTO, insertbackground=tema.TEXTO,
                                      relief="flat", font=tema.FONTE_MONO,
                                      state="disabled")
        vbar = ttk.Scrollbar(aba, orient="vertical",
                             command=self.texto_memorial.yview)
        hbar = ttk.Scrollbar(aba, orient="horizontal",
                             command=self.texto_memorial.xview)
        self.texto_memorial.configure(yscrollcommand=vbar.set,
                                      xscrollcommand=hbar.set)
        self.texto_memorial.grid(row=0, column=0, sticky="nsew")
        vbar.grid(row=0, column=1, sticky="ns")
        hbar.grid(row=1, column=0, sticky="ew")
        aba.rowconfigure(0, weight=1)
        aba.columnconfigure(0, weight=1)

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
        for tile in self.tiles.values():
            tile.definir("—", "", None)
        self.aviso_obsoleto.pack_forget()
        self._linhas_utilizacao = []
        self._desenhar_utilizacao()
        self.lbl_transversal.configure(text="")
        for arv in (self.tab_tensoes, self.tab_estabilidade, self.tab_puncao):
            arv.delete(*arv.get_children())
        for filho in self.frame_armaduras.winfo_children():
            filho.destroy()
        for filho in self.frame_recalques.winfo_children():
            filho.destroy()
        self.texto_memorial.configure(state="normal")
        self.texto_memorial.delete("1.0", "end")
        self.texto_memorial.insert("1.0", mensagem)
        self.texto_memorial.configure(state="disabled")
        self.texto_alertas.configure(state="normal")
        self.texto_alertas.delete("1.0", "end")
        self.texto_alertas.insert("1.0", mensagem)
        self.texto_alertas.configure(state="disabled")

    def marcar_obsoleto(self) -> None:
        """Entrada mudou, mas o último cálculo continua exibido."""
        self.aviso_obsoleto.pack(fill="x", padx=8, pady=(0, 4),
                                 before=self._quadro_tiles)

    # -------------------------------------------------------------- atualizar
    def atualizar(self, sapata: Sapata, res: ResultadoSapata,
                  proveniencia_sigma_adm: dict | None = None) -> None:
        """`proveniencia_sigma_adm` só é repassado ao memorial em texto
        (D-02 do GATE 2, rodada 3) — ver a docstring de
        `calc_core.sapata_isolada.relatorio.memorial` para o contrato do
        dicionário. `app.py::_calcular` é quem decide o que passar aqui
        (snapshot de `PainelEntrada.ultimo_sigma_adm_calculado` no momento
        do cálculo); nada nesta classe julga validade."""
        self.aviso_obsoleto.pack_forget()
        self._atualizar_cabecalho(res)
        self._atualizar_utilizacao(res)
        self._atualizar_tiles(res)
        self._atualizar_verificacoes(res)
        self._atualizar_armaduras(res)
        self._atualizar_recalques(res)
        self._atualizar_memorial(sapata, res, proveniencia_sigma_adm)
        self._atualizar_alertas(res)

    def _atualizar_cabecalho(self, res: ResultadoSapata) -> None:
        if aprovado(res):
            self.selo.configure(text="APROVADA", style="StatusOk.TLabel")
        else:
            self.selo.configure(text="REPROVADA", style="StatusErro.TLabel")
        self.dims.configure(
            text=f"{res.a:.2f} × {res.b:.2f} × {res.h:.2f} m"
                 + (f"  (aba {res.h0:.2f} m)" if res.h0 != res.h else ""))
        pior = _pior_tensao(res)
        modo = "verificação (geometria imposta)" if res.modo_verificacao else "dimensionamento automático"
        if pior is not None:
            self.governante.configure(
                text=f"Modo: {modo}  ·  combinação governante (tensão): "
                     f"{pior.combinacao}")
        else:
            self.governante.configure(text=f"Modo: {modo}")

    def _atualizar_tiles(self, res: ResultadoSapata) -> None:
        pt = _pior_tensao(res)
        if pt is not None:
            self.tiles["Tensão no solo"].definir(
                f"{pt.sigma_max:.0f} / {pt.limite:.0f} kPa",
                pt.combinacao, pt.ok)
        pe = _pior_estabilidade(res)
        if pe is not None:
            fs_min = min(pe.fs_deslizamento, pe.fs_tombamento_x, pe.fs_tombamento_y)
            fs_txt = "∞" if fs_min == float("inf") else f"{fs_min:.2f}"
            self.tiles["Estabilidade"].definir(f"FS mín {fs_txt}", pe.combinacao,
                                               pe.ok)
        pp = _pior_puncao(res)
        if pp is not None:
            self.tiles["Punção/cisalhamento"].definir(
                f"{pp.tau_sd:.1f} / {pp.tau_rd:.1f}",
                f"{pp.contorno} (uso {pp.aproveitamento:.2f})", pp.ok)
        if res.classificacao is not None:
            c = res.classificacao
            lam = max(c.lambda_L_x, c.lambda_L_y)
            self.tiles["Rigidez"].definir(
                "RÍGIDA" if res.rigida else "FLEXÍVEL",
                f"λ·L = {lam:.2f} — {c.classe_hetenyi}", res.rigida)
        if res.armaduras:
            partes = [f"{a.direcao}: {a.n_barras}Ø{a.phi_mm:g} c/"
                     f"{a.espacamento*100:.0f}cm" for a in res.armaduras]
            ok_flex = all(a.dominio_ok and a.as_suficiente and a.espacamento_ok
                         and a.ancoragem_ok for a in res.armaduras)
            self.tiles["Flexão"].definir(" | ".join(f"{a.n_barras}Ø{a.phi_mm:g}"
                                                     for a in res.armaduras),
                                         " | ".join(partes), ok_flex)
        if res.recalques is not None:
            r = res.recalques
            self.tiles["Recalque"].definir(
                f"{r.recalque_total_mm:.1f} / {r.limite_mm:.0f} mm",
                "recalque total estimado", r.aprovado)
        else:
            self.tiles["Recalque"].definir("não avaliado",
                                           "perfil geotécnico não informado ou "
                                           "verificação desativada", None)

    def _atualizar_verificacoes(self, res: ResultadoSapata) -> None:
        self.lbl_transversal.configure(text=armadura_transversal(res))
        for arv in (self.tab_tensoes, self.tab_estabilidade, self.tab_puncao):
            arv.delete(*arv.get_children())
        for t in res.tensoes:
            self.tab_tensoes.insert("", "end", values=(
                t.combinacao, f"{t.sigma_max:.1f}", f"{t.sigma_min:.1f}",
                f"{t.limite:.0f}", _status(t.ok)))
        def fmt(v: float) -> str:
            return "∞" if v == float("inf") else f"{v:.2f}"

        for e in res.estabilidade:
            self.tab_estabilidade.insert("", "end", values=(
                e.combinacao, fmt(e.fs_deslizamento), fmt(e.fs_tombamento_x),
                fmt(e.fs_tombamento_y), _status(e.ok)))
        for p in res.puncao:
            self.tab_puncao.insert("", "end", values=(
                p.combinacao, _contorno_curto(p.contorno), f"{p.tau_sd:.1f}", f"{p.tau_rd:.1f}",
                f"{p.aproveitamento:.2f}", _status(p.ok)))

    def _atualizar_armaduras(self, res: ResultadoSapata) -> None:
        for filho in self.frame_armaduras.winfo_children():
            filho.destroy()
        if not res.armaduras:
            return
        arv = _tabela(self.frame_armaduras,
                      ("Grandeza", *(f"Direção {ar.direcao}"
                                     for ar in res.armaduras)),
                      (190, *(110 for _ in res.armaduras)))
        arv.column("Grandeza", anchor="w")
        arv.heading("Grandeza", anchor="w")
        self.tab_armaduras = arv
        for ok in (True, False):
            arv.tag_configure(_status(ok), foreground=tema.cor_status(ok))

        def linha(rotulo: str, valor: Callable[[ArmaduraDirecao], str]) -> None:
            arv.insert("", "end", values=(rotulo, *map(valor, res.armaduras)))

        def veredito(rotulo: str,
                     valor: Callable[[ArmaduraDirecao], bool]) -> None:
            oks = [valor(ar) for ar in res.armaduras]
            arv.insert("", "end", values=(rotulo, *map(_status, oks)),
                       tags=(_status(all(oks)),))

        linha("Detalhamento", lambda ar: (
            f"{ar.n_barras} Ø {ar.phi_mm:g} c/ {ar.espacamento*100:.0f} cm"
            + ("  [imposto]" if ar.imposta else "")))
        veredito("Domínio (x/d)", lambda ar: ar.dominio_ok)
        veredito("Armadura suficiente", lambda ar: ar.as_suficiente)
        veredito("Espaçamento", lambda ar: ar.espacamento_ok)
        veredito("Ancoragem", lambda ar: ar.ancoragem_ok)
        linha("Momento de cálculo [kN·m]", lambda ar: f"{ar.Md:.1f}")
        linha("Altura útil d [m]", lambda ar: f"{ar.d:.3f}")
        linha("Linha neutra x/d", lambda ar: f"{ar.x_d:.3f}")
        linha("Modelo adotado", lambda ar: ar.modelo)
        linha("Armadura calculada [cm²]", lambda ar: f"{ar.As_calc*1e4:.2f}")
        linha("Armadura mínima [cm²]", lambda ar: f"{ar.As_min*1e4:.2f}")
        linha("Armadura adotada [cm²]", lambda ar: f"{ar.As_adot*1e4:.2f}")
        linha("Armadura efetiva [cm²]", lambda ar: f"{ar.As_efetiva*1e4:.2f}")
        linha("Ancoragem necessária [cm]", lambda ar: f"{ar.lb_necessario*100:.0f}")
        linha("Ancoragem disponível [cm]", lambda ar: f"{ar.lb_disponivel*100:.0f}")
        linha("Comprimento da barra [m]",
              lambda ar: f"{ar.comprimento_barra:.2f}")
        linha("Peso total [kg]", lambda ar: f"{ar.peso_total:.1f}")

    def _atualizar_recalques(self, res: ResultadoSapata) -> None:
        for filho in self.frame_recalques.winfo_children():
            filho.destroy()
        r = res.recalques
        if r is None:
            rotular(self.frame_recalques,
                     text="Recalque não avaliado: nenhum perfil geotécnico foi "
                          "informado (ou a verificação de recalque está "
                          "desativada nas opções). Preencha o perfil em camadas "
                          "na seção 'Solo de apoio' para habilitar esta análise.",
                     style="PainelFraco.TLabel", wraplength=380,
                     justify="left").pack(anchor="w", padx=6, pady=6)
            return
        resumo = ttk.Frame(self.frame_recalques, style="Painel.TFrame")
        resumo.pack(fill="x", padx=4, pady=4)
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
                row=i, column=0, sticky="w", padx=4, pady=1)
            rotular(resumo, text=val, style="Painel.TLabel").grid(
                row=i, column=1, sticky="w", padx=4, pady=1)
        rotular(resumo, text=_status(r.aprovado),
                 foreground=tema.cor_status(r.aprovado),
                 background=tema.FUNDO_PAINEL, font=tema.FONTE_SECAO).grid(
            row=0, column=2, sticky="e", padx=8)

        tabela_frame = ttk.Frame(self.frame_recalques, style="Painel.TFrame")
        tabela_frame.pack(fill="both", expand=True, padx=4, pady=(6, 4))
        arv = _tabela(tabela_frame,
                     ("Camada", "z [m]", "σ'v0", "Δσ", "recalque [mm]"),
                     (110, 80, 60, 60, 90))
        for pc in r.parcelas:
            arv.insert("", "end", values=(
                pc.camada, f"{pc.z_topo:.2f}–{pc.z_base:.2f}",
                f"{pc.sigma_v0:.1f}", f"{pc.delta_sigma:.1f}",
                f"{pc.recalque_mm:.2f}"))

    def _atualizar_memorial(self, sapata: Sapata, res: ResultadoSapata,
                            proveniencia_sigma_adm: dict | None = None) -> None:
        texto = texto_memorial(res, sapata, proveniencia_sigma_adm=proveniencia_sigma_adm)
        self.texto_memorial.configure(state="normal")
        self.texto_memorial.delete("1.0", "end")
        inserir(self.texto_memorial, texto)
        self.texto_memorial.configure(state="disabled")

    def _atualizar_alertas(self, res: ResultadoSapata) -> None:
        self.texto_alertas.configure(state="normal")
        self.texto_alertas.delete("1.0", "end")
        if res.alertas:
            inserir(self.texto_alertas, "\n".join(f"• {a}" for a in res.alertas))
        else:
            self.texto_alertas.insert("1.0", "Nenhum alerta do núcleo para esta "
                                              "geometria.")
        self.texto_alertas.configure(state="disabled")
