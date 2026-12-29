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
from collections.abc import Callable, Sequence
from tkinter import ttk

from calc_core.sapata_isolada.acoes import CasoCarga
from calc_core.sapata_isolada.sapata import (
    ArmaduraDirecao,
    ResultadoSapata,
    Sapata,
    VerificacaoPuncao,
)

from . import tema
from .conferencia import aprovado
from .envio_memorial import MODULOS, anexo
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


def _escolher(itens: list, pior, todas: bool) -> list:
    """Todas as linhas, ou só a mais desfavorável e as que não atendem."""
    return [x for x in itens if todas or x is pior or not x.ok]


def _piores_por_contorno(res: ResultadoSapata) -> list[VerificacaoPuncao]:
    piores: dict[str, VerificacaoPuncao] = {}
    for p in res.puncao:
        atual = piores.get(p.contorno)
        if atual is None or p.aproveitamento > atual.aproveitamento:
            piores[p.contorno] = p
    return list(piores.values())


def _utilizacao(res: ResultadoSapata, todas: bool) -> list[
        tuple[str, str, float, float, str, bool]]:
    """(grupo, nome, atuante, limite, unidade, atende), do núcleo."""
    linhas = [("Tensão no solo", t.combinacao if todas
               else "Pior combinação", t.sigma_max, t.limite, "kPa", t.ok)
              for t in _escolher(res.tensoes, _pior_tensao(res), todas)]
    # "-" é o contorno que não se aplica; continua na tabela.
    linhas += [("Punção e cisalhamento",
                _contorno_curto(p.contorno).replace(" [kN/m]", ""), p.tau_sd,
                p.tau_rd, "kN/m" if p.contorno.startswith("cisalhamento")
                else "kPa", p.ok)
               for p in _piores_por_contorno(res) if p.combinacao != "-"]
    linhas += [("Ancoragem das barras", f"Direção {a.direcao}",
                a.lb_necessario, a.lb_disponivel, "m", a.ancoragem_ok)
               for a in res.armaduras]
    if res.recalques is not None:
        r = res.recalques
        linhas.append(("Recalque", "Total estimado", r.recalque_total_mm,
                       r.limite_mm, "mm", r.aprovado))
    return linhas


def _contorno_curto(nome: str) -> str:
    """O nome do contorno que cabe na coluna da tabela."""
    if nome.startswith("cisalhamento"):
        return f"Cisalhamento {nome.split('dir. ')[1][0]} [kN/m]"
    return {"C (": "C (compressão)", "C' (a": "C' (tração)",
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
    """Um dos seis cartões de resumo."""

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
        self.enviados = {m: tk.BooleanVar(self, False) for m in MODULOS}
        self.ao_mudar_envio: Callable[[], None] = lambda: None
        self._ultimo: tuple | None = None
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

        self.btn_alertas = ttk.Button(
            cab, style="Barra.TButton",
            command=lambda: self.abas.select(self.aba_resumo))
        ttk.Checkbutton(cab, text="Mostrar todas as combinações",
                        variable=self.v_todas,
                        command=self._mudar_combinacoes).pack(side="right",
                                                              padx=(8, 0))

        # Uma fileira só de abas, na largura toda.
        self.abas = ttk.Notebook(self)
        self.abas.pack(fill="both", expand=True, padx=8, pady=(4, 8))

        def aba(titulo: str) -> ttk.Frame:
            f = ttk.Frame(self.abas, padding=4)
            self.abas.add(f, text=titulo)
            return f

        self.aba_resumo = aba("Resumo")
        # `app.py` põe aqui o painel de desenhos.
        self.aba_desenhos = aba("Desenhos")
        self._montar_resumo(self.aba_resumo)
        self._montar_verificacoes(aba("Verificações"))
        self._montar_armaduras(aba("Armaduras"))
        self._montar_recalques(aba("Recalques"))
        self._montar_memorial(aba("Memorial"))

    def _montar_resumo(self, aba: ttk.Frame) -> None:
        """Os seis cartões, as barras de utilização e os alertas."""
        for i in range(6):
            aba.columnconfigure(i, weight=1, uniform="tiles")
        aba.rowconfigure(1, weight=1)
        titulos = ["Tensão no solo", "Estabilidade", "Punção/cisalhamento",
                   "Rigidez", "Flexão", "Recalque"]
        self.tiles: dict[str, _Tile] = {}
        for i, titulo in enumerate(titulos):
            t = _Tile(aba, titulo)
            t.grid(row=0, column=i, sticky="nsew", padx=3, pady=3)
            self.tiles[titulo] = t

        f = ttk.LabelFrame(aba, text="Quanto cada verificação usa do limite")
        f.grid(row=1, column=0, columnspan=4, sticky="nsew", padx=3, pady=(6, 3))
        self._montar_utilizacao(f)

        g = ttk.LabelFrame(aba, text="Alertas")
        g.grid(row=1, column=4, columnspan=2, sticky="nsew", padx=3, pady=(6, 3))
        # `width=1`: a largura vem da grade, não do texto.
        self.texto_alertas = tk.Text(g, width=1, height=4, wrap="word",
                                     bg=tema.FUNDO_CAMPO, fg=tema.AMARELO,
                                     insertbackground=tema.TEXTO, relief="flat",
                                     font=("Segoe UI", 8), spacing3=6,
                                     state="disabled")
        self.texto_alertas.tag_configure("falha", foreground=tema.VERMELHO)
        barra = ttk.Scrollbar(g, orient="vertical",
                              command=self.texto_alertas.yview)
        self.texto_alertas.configure(yscrollcommand=barra.set)
        barra.pack(side="right", fill="y")
        self.texto_alertas.pack(side="left", fill="both", expand=True, padx=4,
                                pady=4)

    def _montar_utilizacao(self, aba: ttk.LabelFrame) -> None:
        self.canvas_utilizacao = com_simbolos(tk.Canvas(
            aba, bg=tema.FUNDO_CAMPO, highlightthickness=0))
        barra = ttk.Scrollbar(aba, orient="vertical",
                              command=self.canvas_utilizacao.yview)
        self.canvas_utilizacao.configure(yscrollcommand=barra.set)
        barra.pack(side="right", fill="y")
        self.canvas_utilizacao.pack(side="left", fill="both", expand=True)
        self._linhas_utilizacao: list[
            tuple[str, str, float, float, str, bool]] = []
        self.canvas_utilizacao.bind("<Configure>", self._desenhar_utilizacao)

    def _atualizar_utilizacao(self, res: ResultadoSapata) -> None:
        self._linhas_utilizacao = _utilizacao(res, self.v_todas.get())
        self._desenhar_utilizacao()

    def _desenhar_utilizacao(self, *_args) -> None:
        """Barras com o limite de cada verificação no mesmo alinhamento.
        A divisão abaixo é só escala de desenho: os números escritos são os
        do núcleo, e a cor é o veredito dele."""
        c = self.canvas_utilizacao
        c.delete("all")
        if not self._linhas_utilizacao:
            return
        largura = max(c.winfo_width(), 420)
        x0, x1 = 12 + largura * 0.27, largura - 130
        x_limite = x0 + (x1 - x0) * 0.8
        y, grupo_anterior = 8, ""
        for grupo, nome, valor, limite, unidade, ok in self._linhas_utilizacao:
            if grupo != grupo_anterior:
                c.create_text(12, y + 9, text=grupo, anchor="w",
                              fill=tema.DESTAQUE, font=tema.FONTE_SECAO)
                if not grupo_anterior:
                    c.create_text(x_limite, y + 9, text="limite",
                                  fill=tema.VERMELHO, font=("Segoe UI", 8))
                y += 22
                grupo_anterior = grupo
            c.create_text(20, y + 9, text=nome, anchor="w", fill=tema.TEXTO,
                          font=("Segoe UI", 8))
            c.create_text(largura - 10, y + 9, anchor="e",
                          fill=tema.cor_status(ok), font=("Segoe UI Semibold", 8),
                          text=f"{valor:.4g} / {limite:.4g} {unidade}")
            fracao = min(valor / limite, 1.24) if limite > 0 else 1.24
            c.create_rectangle(x0, y + 4, x1, y + 14, fill="#EFE6D5", outline="")
            c.create_rectangle(x0, y + 4, x0 + (x_limite - x0) * fracao, y + 14,
                               fill=tema.cor_status(ok), outline="")
            c.create_line(x_limite, y + 1, x_limite, y + 17, fill=tema.VERMELHO,
                          width=2)
            y += 22
        c.configure(scrollregion=(0, 0, largura, y))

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

    def _montar_verificacoes(self, aba: ttk.Frame) -> None:
        """As três tabelas à vista, sem abas dentro de abas."""
        self._aba_verificacoes = aba
        aba.columnconfigure(0, weight=1)
        self._cartoes = [
            self._cartao(aba, "Tensões no solo", ITEM_TENSOES),
            self._cartao(aba, "Estabilidade (fatores de segurança)",
                         ITEM_ESTABILIDADE),
            self._cartao(aba, "Punção e cisalhamento", ITEM_PUNCAO)]
        f1, f2, f3 = self._cartoes
        self.tab_tensoes = _tabela(
            f1, ("Combinação", "σ máx [kPa]", "σ mín [kPa]", "Limite [kPa]",
                 "Situação"), (120, 80, 80, 84, 64))
        self.tab_estabilidade = _tabela(
            f2, ("Combinação", "Deslizamento", "Tomb. X", "Tomb. Y", "Situação"),
            (120, 90, 74, 74, 64))
        self.lbl_transversal = rotular(f3, dinamico=True, style="Painel.TLabel",
                                       wraplength=500)
        self.lbl_transversal.pack(anchor="w", padx=6, pady=(0, 6))
        _quebrar_na_largura(f3, self.lbl_transversal)
        self.tab_puncao = _tabela(
            f3, ("Combinação", "Contorno", "Atuante", "Limite", "Uso",
                 "Situação"), (176, 140, 62, 58, 44, 64))
        self._dispor_verificacoes()

    def _dispor_verificacoes(self) -> None:
        """Só a pior combinação: tabelas de poucas linhas, com punção embaixo.
        Todas: punção numa coluna só dela, e as tabelas ocupam a altura toda."""
        aba, (f1, f2, f3) = self._aba_verificacoes, self._cartoes
        todas = self.v_todas.get()
        aba.columnconfigure(0, weight=5, uniform="v")
        aba.columnconfigure(1, weight=6, uniform="v")
        for linha in (0, 1):
            aba.rowconfigure(linha, weight=int(todas), uniform="v" if todas else "")
        lados = "nsew" if todas else "new"
        f1.grid(row=0, column=0, sticky=lados)
        f2.grid(row=int(todas), column=int(not todas), sticky=lados)
        f3.grid(row=int(not todas), column=int(todas), rowspan=1 + todas,
                columnspan=2 - todas, sticky=lados)

    def _mudar_combinacoes(self) -> None:
        self._dispor_verificacoes()
        if self._ultimo:
            res = self._ultimo[1]
            self._atualizar_utilizacao(res)
            self._atualizar_tiles(res)
            self._atualizar_verificacoes(res)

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

    def _montar_memorial(self, aba: ttk.Frame) -> None:
        envio = ttk.Frame(aba, style="Painel.TFrame", padding=(4, 2, 4, 6))
        envio.grid(row=0, column=0, columnspan=2, sticky="ew")
        ttk.Label(envio, text="Etapas enviadas para o memorial:",
                  style="PainelFraco.TLabel").pack(side="left", padx=(0, 8))
        for modulo, var in self.enviados.items():
            ttk.Checkbutton(envio, text=modulo, variable=var).pack(
                side="left", padx=4)
            var.trace_add("write", lambda *_: self._mudar_envio())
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
        self.texto_memorial.grid(row=1, column=0, sticky="nsew")
        vbar.grid(row=1, column=1, sticky="ns")
        hbar.grid(row=2, column=0, sticky="ew")
        aba.rowconfigure(1, weight=1)
        aba.columnconfigure(0, weight=1)

    def _mudar_envio(self) -> None:
        if self._ultimo:
            self._atualizar_memorial(*self._ultimo)
        self.ao_mudar_envio()

    def anexo_memorial(self) -> str:
        """Os quadros enviados, com os valores do último cálculo."""
        if not self._ultimo:
            return ""
        sapata, res, _, casos = self._ultimo
        return anexo((m for m, v in self.enviados.items() if v.get()), sapata,
                     res, casos, _utilizacao(res, True))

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
        self.btn_alertas.pack_forget()
        self.aviso_obsoleto.pack_forget()
        self._ultimo = None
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
                                 before=self.abas)

    # -------------------------------------------------------------- atualizar
    def atualizar(self, sapata: Sapata, res: ResultadoSapata,
                  proveniencia_sigma_adm: dict | None = None,
                  casos: Sequence[CasoCarga] = ()) -> None:
        """`proveniencia_sigma_adm` só é repassado ao memorial em texto
        (D-02 do GATE 2, rodada 3) — ver a docstring de
        `calc_core.sapata_isolada.relatorio.memorial` para o contrato do
        dicionário. `app.py::_calcular` é quem decide o que passar aqui
        (snapshot de `PainelEntrada.ultimo_sigma_adm_calculado` no momento
        do cálculo); nada nesta classe julga validade."""
        self.aviso_obsoleto.pack_forget()
        self._ultimo = (sapata, res, proveniencia_sigma_adm, casos)
        self._atualizar_cabecalho(res)
        self._atualizar_utilizacao(res)
        self._atualizar_tiles(res)
        self._atualizar_verificacoes(res)
        self._atualizar_armaduras(res)
        self._atualizar_recalques(res)
        self._atualizar_memorial(*self._ultimo)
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

    def _atualizar_tiles(self, res: ResultadoSapata) -> None:
        todas = self.v_todas.get()
        pt = _pior_tensao(res)
        if pt is not None:
            self.tiles["Tensão no solo"].definir(
                f"{pt.sigma_max:.0f} / {pt.limite:.0f} kPa",
                pt.combinacao if todas
                else f"pior de {len(res.tensoes)} combinações", pt.ok)
        pe = _pior_estabilidade(res)
        if pe is not None:
            fs_min = min(pe.fs_deslizamento, pe.fs_tombamento_x, pe.fs_tombamento_y)
            fs_txt = "∞" if fs_min == float("inf") else f"{fs_min:.2f}"
            self.tiles["Estabilidade"].definir(
                f"FS mín {fs_txt}", pe.combinacao if todas
                else f"pior de {len(res.estabilidade)} combinações", pe.ok)
        pp = _pior_puncao(res)
        if pp is not None:
            self.tiles["Punção/cisalhamento"].definir(
                f"{pp.tau_sd:.1f} / {pp.tau_rd:.1f}",
                f"{_contorno_curto(pp.contorno)}, uso {pp.aproveitamento:.2f}",
                pp.ok)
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
        for arv in (self.tab_tensoes, self.tab_estabilidade, self.tab_puncao):
            arv.configure(height=4 if todas else max(len(arv.get_children()), 1))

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

    def _atualizar_memorial(self, sapata: Sapata, res: ResultadoSapata,
                            proveniencia_sigma_adm: dict | None = None,
                            _casos: Sequence[CasoCarga] = ()) -> None:
        texto = texto_memorial(res, sapata, self.anexo_memorial(),
                               proveniencia_sigma_adm=proveniencia_sigma_adm)
        self.texto_memorial.configure(state="normal")
        self.texto_memorial.delete("1.0", "end")
        inserir(self.texto_memorial, texto)
        self.texto_memorial.configure(state="disabled")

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
        n = len(res.reprovacoes) + len(res.alertas)
        self.btn_alertas.pack_forget()
        if n:
            self.btn_alertas.configure(
                text=f"Ver {n} alerta{'s' if n > 1 else ''}")
            self.btn_alertas.pack(side="right")
        self.texto_alertas.configure(state="disabled")
