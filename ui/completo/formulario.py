"""
formulario.py
-------------
Abas 1 a 4 da janela: coleta de entrada.

Restrição de a3-interface.md: esta tela não calcula nada. Cada método
`ler_*` só instancia os objetos de entrada de `calc_core.sapata_isolada`
(`Pilar`, `Solo`, `Concreto`, `Aco`, `CasoCarga`, `OpcoesProjeto`) a partir do
texto digitado — quem soma, multiplica ou converte unidade de projeto é
sempre o núcleo.
"""
from __future__ import annotations

import tkinter as tk
from collections import Counter
from collections.abc import Callable, Iterator
from dataclasses import replace
from tkinter import messagebox, ttk

from calc_core.modelos import ROTULO_ELU
from calc_core.sapata_isolada.acoes import CasoCarga, Esforcos, Pilar
from calc_core.sapata_isolada.geotecnia import (
    Camada,
    PerfilGeotecnico,
    Solo,
    TipoSubstrato,
)
from calc_core.sapata_isolada.materiais import BITOLAS_COMERCIAIS, Aco, Concreto
from calc_core.sapata_isolada.momentos_bastos import NOMES_METODO
from calc_core.sapata_isolada.sapata import (
    ArmaduraImposta,
    GeometriaImposta,
    OpcoesProjeto,
    ResultadoSapata,
)

from . import tema
from .criterios import MESMO_ACO, PainelCriterios
from .dialogo_sigma_adm import AVISO_GAMMA_EFETIVO, DialogoSigmaAdm
from .esquemas import desenhar_esforcos, desenhar_geometria, desenhar_terreno
from .pintura_suave import suavizar_canvas
from .simbolos import com_simbolos, rotular

TIPOS_SUBSTRATO = [t.value for t in TipoSubstrato]
BITOLAS_TXT = [f"{b:g}" for b in BITOLAS_COMERCIAIS]
MODELOS_REACAO = {"rigido": "Linear (placa rígida)",
                  "elastico": "Molas de Winkler",
                  "grelha": "Grelha sobre molas de Winkler",
                  "envoltoria": "Envoltória dos modelos"}
MODELOS_ARMADURA = {"bielas": "Bielas e tirantes", "flexao": "Flexão",
                    "envoltoria": "Envoltória dos dois"}
MODELOS_MOMENTO = NOMES_METODO
_SO_FLEXIVEL = ("Só para sapata flexível, com a geometria imposta e "
                "excentricidade em no máximo uma direção.")
AJUDA_MOMENTO = {"bastos_retangulos": _SO_FLEXIVEL, "bastos_trapezios": _SO_FLEXIVEL}
AJUDA_CEB70_COM_BIELAS = "Com bielas e tirantes, este momento é só comparação."
"""REQ-UI-BASTOS-01: textos exatos do ruleset, os mesmos na versão web."""


def ajuda_do_momento(metodo: str, armadura: str) -> str:
    if metodo == "bastos_ceb70" and armadura == "bielas":
        return AJUDA_CEB70_COM_BIELAS
    return AJUDA_MOMENTO.get(metodo, "")


# REQ-UI-CAMADA-05, Exigência 1: quando `_remover_camada` esvazia
# `self._camadas` estando a proveniência válida, γ_solo troca de papel —
# deixa de ser o γ (sat/nat) de uma camada do perfil e passa a valer como
# peso do solo na sobrecarga efetiva de h_f (`gamma_solo * h_f`, sem
# perfil — `Solo.sobrecarga_no_nivel_da_base`). O aviso é passivo (rótulo,
# nunca `messagebox`) e reaproveita, PALAVRA POR PALAVRA, o texto de
# `AVISO_GAMMA_EFETIVO` já exigido por REQ-UI-SIGMA-04/pendência V7 — a
# mesma pendência V8 (kb/pendencias.md) torna este aviso obrigatório
# enquanto não houver decisão humana registrada.
AVISO_TRANSICAO_PERFIL_VAZIO = (
    "Perfil geotécnico ficou vazio: γ_solo deixa de vir de uma camada do "
    "perfil e passa a valer como sobrecarga na cota da base (γ_solo × "
    "h_f, sem perfil). " + AVISO_GAMMA_EFETIVO
)


def _float(valor: str, padrao: float = 0.0) -> float:
    valor = (valor or "").strip().replace(",", ".")
    return float(valor) if valor else padrao


def _float_opt(valor: str) -> float | None:
    valor = (valor or "").strip().replace(",", ".")
    return float(valor) if valor else None


def _exigido(var: tk.StringVar, nome: str) -> float:
    """Número maior que zero, ou erro dizendo qual campo corrigir. Em branco
    não vira valor padrão: o cálculo sairia com um dado que ninguém digitou."""
    try:
        valor = _float_opt(var.get())
    except ValueError:
        valor = None
    if valor is None or not 0 < valor < float("inf"):
        raise ValueError(f"Informe {nome}: precisa ser um número maior que zero.")
    return valor


def _int_opt(valor: str) -> int | None:
    valor = (valor or "").strip()
    return int(valor) if valor else None


def _hf_valido(texto: str) -> float | None:
    """Único ponto que decide se um texto de h_f serve de base para
    DERIVAR (REQ-UI-CAMADA-02): em branco, não numérico ("1.", "1.e" —
    estados normais de digitação) ou <= 0 devolvem `None`, sem exceção.
    Usa `_float_opt`, nunca `float()` cru, para aceitar vírgula decimal
    como o resto da tela.

    Devolve o `float` só quando válido — NUNCA o default silencioso de
    1,5 m que `ler_solo`/`_float(..., 1.5)` usam para alimentar o núcleo
    quando o campo está vazio. Esse default é correto para `ler_solo()`
    (o núcleo precisa de um número), mas usá-lo AQUI inventaria uma
    proveniência que o usuário não digitou (REQ-UI-CAMADA-02(b)).

    Reaproveitado por `_derivar_solo_da_camada` (edição interativa) e por
    `ui.completo.app::_importar_excel` (Ramo B, D-04 do GATE 2 desta
    rodada) — a guarda existe num único lugar, não duas cópias que podem
    divergir."""
    try:
        hf = _float_opt(texto)
    except ValueError:
        return None
    if hf is None or hf <= 0:
        return None
    return hf


def _camada_e_abaixo_na(perfil: PerfilGeotecnico, hf: float) -> tuple[Camada, bool]:
    """Único ponto que decide, para uma cota h_f já validada, qual camada
    do perfil vale e se ela está abaixo do N.A. (REQ-UI-CAMADA-01,
    desempates normativos: interface pertence à camada DE BAIXO —
    `camada_em` já implementa `z0 <= z < z1`; h_f == N.A. conta como
    ACIMA, por ser `>` estrito). `abaixo_na` decide entre `gamma_nat` e
    `gamma_sat` em `Camada.gamma(abaixo_na)`.

    Reaproveitado por `_derivar_solo_da_camada` e por
    `ui.completo.app::_importar_excel` (Ramo B) para eliminar a segunda
    cópia da regra normativa (D-03 do GATE 2 desta rodada)."""
    camada = perfil.camada_em(hf)
    abaixo_na = perfil.nivel_agua is not None and hf > perfil.nivel_agua
    return camada, abaixo_na


def _texto_campo(valor: float | str | None) -> str:
    """Formata um valor de `Camada` (float, str ou None) como texto para
    pré-preencher um `StringVar` do diálogo de edição."""
    if valor is None:
        return ""
    if isinstance(valor, float):
        return f"{valor:g}"
    return str(valor)


class DialogoCamada(tk.Toplevel):
    """Coleta os parâmetros de uma camada do perfil geotécnico (`Camada`).

    `camada_inicial`, se fornecida, faz o diálogo abrir em modo EDIÇÃO: os
    campos vêm pré-preenchidos com os valores daquela camada (em vez dos
    defaults fixos de "nova camada"), o título/botão mudam para deixar isso
    explícito, e `_ok` usa `dataclasses.replace(camada_inicial, ...)` em vez
    de construir um `Camada(...)` do zero — os campos que este diálogo NÃO
    coleta (Es, nu, Cc, Cs, e0, OCR, cv, C_alpha, drenagem_dupla, k_spt_MPa)
    são preservados como estavam, em vez de voltarem em silêncio ao default
    do dataclass. Isso importa de verdade para uma camada coesiva que
    chegou com Cc/e0/cv/Es de uma importação de Excel/projeto — editar só a
    espessura, por exemplo, não pode apagar os parâmetros de adensamento
    dela."""

    def __init__(self, master: tk.Misc, camada_inicial: Camada | None = None
                 ) -> None:
        super().__init__(master)
        self._camada_inicial = camada_inicial
        self.title("Editar camada" if camada_inicial is not None
                    else "Nova camada do perfil")
        self.configure(bg=tema.FUNDO_PAINEL)
        self.resultado: Camada | None = None
        self.transient(master)
        self.grab_set()

        campos = [
            ("nome", "Nome", "Camada"),
            ("espessura", "Espessura [m]", "2.0"),
            ("gamma_nat", "γ natural [kN/m³]", "18"),
            ("gamma_sat", "γ saturado [kN/m³]", "20"),
            ("phi", "φ' [graus]", "28"),
            ("coesao", "c' [kPa]", "0"),
            ("nspt", "N_SPT médio (opcional)", ""),
        ]
        self._vars: dict[str, tk.StringVar] = {}
        linha = 0
        for chave, rotulo, padrao in campos:
            rotular(self, text=rotulo, style="PainelFraco.TLabel").grid(
                row=linha, column=0, sticky="w", padx=8, pady=3)
            if camada_inicial is not None:
                valor_inicial = _texto_campo(getattr(camada_inicial, chave))
            else:
                valor_inicial = padrao
            var = tk.StringVar(value=valor_inicial)
            ttk.Entry(self, textvariable=var, width=16).grid(
                row=linha, column=1, sticky="w", padx=8, pady=3)
            self._vars[chave] = var
            linha += 1

        rotular(self, text="Tipo de substrato", style="PainelFraco.TLabel").grid(
            row=linha, column=0, sticky="w", padx=8, pady=3)
        tipo_inicial = (camada_inicial.tipo.value if camada_inicial is not None
                        else TIPOS_SUBSTRATO[0])
        self.v_tipo = tk.StringVar(value=tipo_inicial)
        ttk.Combobox(self, textvariable=self.v_tipo, state="readonly", width=13,
                     values=TIPOS_SUBSTRATO).grid(row=linha, column=1, sticky="w",
                                                   padx=8, pady=3)
        linha += 1

        botoes = ttk.Frame(self)
        botoes.grid(row=linha, column=0, columnspan=2, pady=8)
        texto_confirmar = "Salvar" if camada_inicial is not None else "Adicionar"
        ttk.Button(botoes, text=texto_confirmar, style="Acento.TButton",
                   command=self._ok).pack(side="left", padx=4)
        ttk.Button(botoes, text="Cancelar", command=self.destroy).pack(
            side="left", padx=4)

    def _ok(self) -> None:
        try:
            campos_editados = {
                "nome": self._vars["nome"].get() or "Camada",
                "espessura": _float(self._vars["espessura"].get(), 1.0),
                "tipo": TipoSubstrato(self.v_tipo.get()),
                "gamma_nat": _float(self._vars["gamma_nat"].get(), 18.0),
                "gamma_sat": _float(self._vars["gamma_sat"].get(), 20.0),
                "phi": _float(self._vars["phi"].get(), 28.0),
                "coesao": _float(self._vars["coesao"].get(), 0.0),
                "nspt": _float_opt(self._vars["nspt"].get()),
            }
            if self._camada_inicial is not None:
                camada = replace(self._camada_inicial, **campos_editados)
            else:
                camada = Camada(**campos_editados)
        except ValueError as erro:
            messagebox.showerror("Camada inválida", str(erro), parent=self)
            return
        if camada.espessura <= 0:
            messagebox.showerror("Camada inválida", "Espessura deve ser > 0.",
                                  parent=self)
            return
        self.resultado = camada
        self.destroy()


class PainelEntrada(ttk.Notebook):
    """Abas 1 a 4: formulário derivado dos objetos de entrada do núcleo."""

    _avisar_alteracao: Callable[[], None] | None = None

    def __init__(self, master: tk.Misc) -> None:
        super().__init__(master, style="Principal.TNotebook")
        self._camadas: list[Camada] = []
        self._arm: dict[str, dict] = {}
        self._preenchendo_sigma_adm_calculado = False
        """Guarda interna de `_abrir_calculadora_sigma_adm`/
        `_ao_editar_sigma_adm` — ver docstrings dos dois."""
        self._preenchendo_solo_derivado = False
        """Guarda de escrita de `_derivar_solo_da_camada` — impede que os
        três `.set()` programáticos que ela faz em v_gamma_solo/v_phi_solo/
        v_coesao disparem `_ao_editar_solo_derivado` (que existe para
        invalidar a proveniência em qualquer OUTRA edição desses campos).
        Mesma arquitetura de `_preenchendo_sigma_adm_calculado` (REQ-UI-
        CAMADA-03)."""
        self._carregando_solo = False
        """Guarda de `preencher_solo` — suprime a DERIVAÇÃO disparada pelos
        traces de escrita de v_hf/v_nivel_agua enquanto um projeto/Excel
        está sendo carregado (REQ-UI-CAMADA-04). Assimetria proposital:
        NUNCA suprime a invalidação de `ultima_derivacao_de_camada` — os
        valores de arquivo não são derivados, então a invalidação (via
        `_ao_editar_solo_derivado`, disparada pelos `.set()` de v_gamma_
        solo/v_phi_solo/v_coesao dentro de `preencher_solo`) tem de correr
        normalmente."""
        self._montar_abas()

    # ------------------------------------------------------------- estrutura
    def _montar_abas(self) -> None:
        geometria = self._pagina("1. Geometria", 2)
        self._secao_pilar(geometria, 0, 0)
        self._secao_geometria(geometria, 0, 1)
        self._secao_croqui(geometria, 1)
        geometria.rowconfigure(1, weight=1)

        cargas = self._pagina("2. Cargas", 1)
        self._secao_acoes(cargas, 0)
        self._secao_esforcos(cargas, 1)
        cargas.rowconfigure(1, weight=1)

        solo = self._pagina("3. Solo", 2)
        self._secao_solo(solo, 0)
        self._secao_terreno(solo, 1)
        solo.rowconfigure(1, weight=1)
        solo.columnconfigure(0, weight=21, uniform="secoes")
        solo.columnconfigure(1, weight=20, uniform="secoes")

        armaduras = self._pagina("4. Armaduras", 1)
        self._secao_armaduras(armaduras, 0)
        self._secao_opcoes(armaduras, 1)

        self.criterios = c = PainelCriterios(self._pagina("Critérios", 1),
                                             self._abrir_janela_pilarete)
        self.v_criterios = c.vars
        self.v_fck, self.v_agregado, self.v_cobrimento = (
            c.v_fck, c.v_agregado, c.v_cobrimento)
        self.v_fyk, self.v_fyk_arranque = c.v_fyk, c.v_fyk_arranque
        for var in (self.v_fck, self.v_fyk, self.v_agregado, self.v_cobrimento,
                    self.v_fyk_arranque,
                    *self.v_criterios.values()):
            var.trace_add("write", self._atualizar_resistencias)
        self._atualizar_resistencias()
        self.bind("<<NotebookTabChanged>>", self._travar_ao_sair, add="+")

    def _travar_ao_sair(self, _evento: tk.Event) -> None:
        """Critérios esquecidos abertos voltam a travar ao trocar de etapa."""
        if (self.tab("current", "text") != "Critérios"
                and not self.criterios.trava.travado):
            self.criterios.trava.definir(True)

    def _pagina(self, titulo: str, colunas: int) -> ttk.Frame:
        """Uma aba com rolagem vertical (só aparece se faltar altura)."""
        aba = ttk.Frame(self, style="Painel.TFrame")
        self.add(aba, text=titulo)
        canvas = tk.Canvas(aba, bg=tema.FUNDO, highlightthickness=0)
        barra = ttk.Scrollbar(aba, orient="vertical", command=canvas.yview)
        interior = ttk.Frame(canvas, padding=(8, 6))
        janela = canvas.create_window((0, 0), window=interior, anchor="nw")

        def ajustar(_evento: tk.Event | None = None) -> None:
            canvas.itemconfigure(janela, width=canvas.winfo_width(), height=max(
                interior.winfo_reqheight(), canvas.winfo_height()))
            canvas.configure(scrollregion=canvas.bbox("all"))
            if interior.winfo_reqheight() > canvas.winfo_height():
                barra.pack(side="right", fill="y", before=canvas)
            else:
                canvas.yview_moveto(0)
                barra.pack_forget()

        def rolar(evento: tk.Event) -> None:
            if interior.winfo_reqheight() > canvas.winfo_height():
                canvas.yview_scroll(-1 if evento.delta > 0 else 1, "units")

        interior.bind("<Configure>", ajustar)
        canvas.bind("<Configure>", ajustar)
        canvas.configure(yscrollcommand=barra.set)
        canvas.bind("<Enter>", lambda e: canvas.bind_all("<MouseWheel>", rolar))
        canvas.bind("<Leave>", lambda e: canvas.unbind_all("<MouseWheel>"))
        canvas.pack(side="left", fill="both", expand=True)
        for c in range(colunas):
            interior.columnconfigure(c, weight=1, uniform="secoes")
        return interior

    # ---------------------------------------------------- aviso de alteração
    def ao_alterar(self, aviso: Callable[[], None]) -> None:
        """Chama `aviso()` sempre que qualquer campo do formulário mudar."""
        def variaveis(obj: object) -> Iterator[tk.Variable]:
            if isinstance(obj, tk.Variable):
                yield obj
            elif isinstance(obj, dict):
                for valor in obj.values():
                    yield from variaveis(valor)

        for atributo in list(vars(self).values()):
            for var in variaveis(atributo):
                var.trace_add("write", lambda *_: aviso())
        self._avisar_alteracao = aviso

    # ------------------------------------------------------------- utilidades
    def _campo(self, parent: ttk.Frame, row: int, rotulo: str, padrao: str = "",
               largura: int = 10) -> tk.StringVar:
        var, _ = self._campo_widget(parent, row, rotulo, padrao, largura)
        return var

    def _campo_widget(self, parent: ttk.Frame, row: int, rotulo: str,
                       padrao: str = "", largura: int = 10
                       ) -> tuple[tk.StringVar, ttk.Entry]:
        rotular(parent, text=rotulo, style="PainelFraco.TLabel").grid(
            row=row, column=0, sticky="w", padx=(8, 4), pady=2)
        var = tk.StringVar(value=padrao)
        entrada = ttk.Entry(parent, textvariable=var, width=largura)
        entrada.grid(row=row, column=1, sticky="w", padx=(0, 8), pady=2)
        return var, entrada

    def _combo(self, parent: ttk.Frame, row: int, rotulo: str, valores, padrao: str,
               largura: int = 10) -> tk.StringVar:
        rotular(parent, text=rotulo, style="PainelFraco.TLabel").grid(
            row=row, column=0, sticky="w", padx=(8, 4), pady=2)
        var = tk.StringVar(value=padrao)
        ttk.Combobox(parent, textvariable=var, state="readonly", width=largura - 2,
                     values=list(valores)).grid(row=row, column=1, sticky="w",
                                                 padx=(0, 8), pady=2)
        return var

    def _combo_de_nomes(self, pai: ttk.Frame, row: int, rotulo: str,
                        nomes: dict[str, str], padrao: str) -> tk.StringVar:
        """Lista que mostra o nome por extenso; a variável guarda a chave."""
        chave = tk.StringVar(value=padrao)
        visivel = self._combo(pai, row, rotulo, nomes.values(), nomes[padrao], 40)
        por_nome = {v: k for k, v in nomes.items()}

        def igualar(de: tk.StringVar, para: tk.StringVar, mapa: dict) -> None:
            valor = mapa.get(de.get())
            if valor is not None and para.get() != valor:
                para.set(valor)
        chave.trace_add("write", lambda *_: igualar(chave, visivel, nomes))
        visivel.trace_add("write", lambda *_: igualar(visivel, chave, por_nome))
        return chave

    # ------------------------------------------------------------------ pilar
    def _medida(self, pai: ttk.Frame, row: int, nome: str, simbolo: str,
                unidade: str, padrao: str = "", *, opcional: bool = False,
                cota: str | None = None, dica: str = ""
                ) -> tuple[tk.StringVar, ttk.Entry]:
        """Linha "nome · símbolo · campo · unidade". O campo fica vermelho
        enquanto o texto não servir; `cota` acende a medida no croqui."""
        rotular(pai, text=nome, style="Painel.TLabel").grid(
            row=row, column=0, sticky="w", padx=(10, 6), pady=3)
        rotular(pai, text=simbolo, style="Secao.TLabel").grid(
            row=row, column=1, sticky="e", padx=(0, 6), pady=3)
        var = tk.StringVar(value=padrao)
        entrada = ttk.Entry(pai, textvariable=var, width=8, justify="right")
        entrada.grid(row=row, column=2, sticky="w", pady=3)
        rotular(pai, text=f"{unidade}  {dica}".strip(),
                  style="PainelFraco.TLabel").grid(
            row=row, column=3, sticky="w", padx=(5, 10), pady=3)

        def conferir(*_args) -> None:
            vazio_ok = opcional and not var.get().strip()
            entrada.configure(style="TEntry" if vazio_ok or _hf_valido(var.get())
                              else "Invalido.TEntry")

        var.trace_add("write", conferir)
        if padrao:
            conferir()
        if cota:
            entrada.bind("<FocusIn>", lambda e: self._destacar_cota(cota))
            entrada.bind("<FocusOut>", lambda e: self._destacar_cota(None))
        return var, entrada

    def _secao_pilar(self, pai: ttk.Frame, row: int, col: int) -> None:
        f = ttk.LabelFrame(pai, text="Pilar")
        f.grid(row=row, column=col, sticky="nsew", padx=8, pady=8)
        self.v_ap, _ = self._medida(f, 0, "Lado na direção X", "a_p", "m",
                                    "0.20", cota="a_p")
        self.v_bp, _ = self._medida(f, 1, "Lado na direção Y", "b_p", "m",
                                    "0.50", cota="b_p")
        self.v_phi_arranque, _ = self._medida(
            f, 2, "Barras de arranque", "Ø", "mm", "16")
        # Backlog #13, rodada 5 (REQ-UI-PILARETE-01): botão de acionamento
        # da janela do pilarete de concreto. Colocado nesta seção porque é
        # a única do formulário que também descreve um pilar — mas o
        # pilarete de concreto verificado por aquela janela é um ELEMENTO
        # DIFERENTE (de fundação, engastado na sapata) e a verificação lá
        # é STANDALONE: este botão só ABRE a janela, nunca lê nem escreve
        # nenhum campo daqui (ver `_abrir_janela_pilarete` abaixo).
        self.v_com_pe = tk.BooleanVar(value=True)
        ttk.Checkbutton(f, text="Arranques com pé dobrado (patinha)",
                        variable=self.v_com_pe).grid(
            row=3, column=0, columnspan=4, sticky="w", padx=8, pady=(4, 0))
        self.v_pe, entrada_pe = self._medida(f, 4, "Comprimento do pé", "", "cm",
                                             "15")
        self.v_com_pe.trace_add("write", lambda *_: entrada_pe.configure(
            state="normal" if self.v_com_pe.get() else "disabled"))
        ttk.Button(f, text="Verificar pilarete de concreto (NBR 6118)...",
                   command=self._abrir_janela_pilarete).grid(
            row=5, column=0, columnspan=4, sticky="w", padx=8, pady=(4, 8))

    def _abrir_janela_pilarete(self) -> None:
        """Delega a abertura/foco da janela do pilarete à janela principal
        (REQ-UI-PILARETE-01): a instância ÚNICA e o não-bloqueio pertencem
        a ela, não a este painel — `PainelEntrada` só aciona o botão.
        `winfo_toplevel()` é a janela de nível superior que contém este
        painel (a janela principal do escopo amplo, em produção)."""
        self.winfo_toplevel()._abrir_janela_pilarete()

    # -------------------------------------------------------------- materiais
    def _atualizar_resistencias(self, *_args) -> None:
        """Mostra os valores que o núcleo devolve com os critérios atuais."""
        try:
            concreto, aco, _ = self.ler_materiais()
        except ValueError:
            self.criterios.mostrar_materiais(None, None)
            return
        self.criterios.mostrar_materiais(concreto, aco)

    # ------------------------------------------------------------------ ações
    def _secao_acoes(self, pai: ttk.Frame, row: int) -> None:
        f = ttk.LabelFrame(pai, text="Ações características no topo da sapata, "
                                     "por caso de carga")
        f.grid(row=row, column=0, sticky="new", padx=8, pady=8)
        esforcos = (("N", "kN"), ("Mx", "kN·m"), ("My", "kN·m"),
                    ("Hx", "kN"), ("Hy", "kN"))
        rotular(f, text="Caso de carga", style="Secao.TLabel").grid(
            row=0, column=0, sticky="w", padx=12, pady=(10, 4))
        for i, (chave, unid) in enumerate(esforcos, start=1):
            f.columnconfigure(i, weight=1, uniform="esforcos")
            rotular(f, text=f"{chave} [{unid}]", style="Secao.TLabel").grid(
                row=0, column=i, sticky="w", padx=6, pady=(10, 4))

        def linha(r: int) -> dict:
            vs = {}
            for i, (chave, _unid) in enumerate(esforcos, start=1):
                vs[chave] = tk.StringVar(value="0")
                ttk.Entry(f, textvariable=vs[chave], width=10).grid(
                    row=r, column=i, sticky="ew", padx=6, pady=6)
            return vs

        rotular(f, text="Permanente (G) — sempre incluída",
                  style="Painel.TLabel").grid(row=1, column=0, sticky="w",
                                              padx=12)
        self.v_G = linha(1)
        self.v_G["N"].set("600")
        self.v_G["Mx"].set("15")
        self.v_G["My"].set("8")

        self.usar_q = tk.BooleanVar(value=True)
        ttk.Checkbutton(f, text="Acidental (Q)", variable=self.usar_q).grid(
            row=2, column=0, sticky="w", padx=12)
        self.v_Q = linha(2)
        self.v_Q["N"].set("180")
        self.v_Q["Mx"].set("6")

        self.usar_w = tk.BooleanVar(value=False)
        ttk.Checkbutton(f, text="Vento (W, reversível)",
                        variable=self.usar_w).grid(row=3, column=0, sticky="w",
                                                   padx=12)
        self.v_W = linha(3)
        self.v_W["My"].set("45")
        self.v_W["Hx"].set("18")

        rotular(f, text="Só entram no cálculo os casos marcados. As "
                          "combinações são montadas pelo núcleo ao dimensionar.",
                  style="PainelFraco.TLabel").grid(
            row=4, column=0, columnspan=6, sticky="w", padx=12, pady=(6, 12))

    def _secao_esforcos(self, pai: ttk.Frame, row: int) -> None:
        f = ttk.LabelFrame(pai, text="Sentido positivo dos esforços")
        f.grid(row=row, column=0, sticky="nsew", padx=8, pady=8)
        c = com_simbolos(tk.Canvas(f, bg=tema.FUNDO_CAMPO, height=250,
                                   highlightthickness=0))
        c.pack(fill="both", expand=True, padx=8, pady=8)
        c.bind("<Configure>", lambda e: desenhar_esforcos(c))
        self.esquema_esforcos = c

    # ----------------------------------------------------------------- croqui
    def _secao_croqui(self, pai: ttk.Frame, row: int) -> None:
        f = ttk.LabelFrame(pai, text="Croqui (o que foi digitado)")
        f.grid(row=row, column=0, columnspan=3, sticky="nsew", padx=8, pady=8)
        self.croqui = suavizar_canvas(com_simbolos(tk.Canvas(
            f, bg=tema.FUNDO_CAMPO, height=270, highlightthickness=0)))
        self.croqui.pack(fill="both", expand=True, padx=8, pady=8)
        self.croqui.bind("<Configure>", self._desenhar_croqui)
        for var in (self.v_ap, self.v_bp, self.v_geo_a, self.v_geo_b,
                    self.v_geo_h, self.v_geo_h0, self.modo_verificacao):
            var.trace_add("write", self._desenhar_croqui)

    _cota_ativa: str | None = None

    def _destacar_cota(self, cota: str | None) -> None:
        self._cota_ativa = cota
        if hasattr(self, "croqui"):
            self._desenhar_croqui()

    def _desenhar_croqui(self, *_args) -> None:
        imposta = self.modo_verificacao.get()
        textos = {"a_p": self.v_ap, "b_p": self.v_bp}
        if imposta:
            textos |= {"a": self.v_geo_a, "b": self.v_geo_b, "h": self.v_geo_h,
                       "h0": self.v_geo_h0}
        desenhar_geometria(
            self.croqui, {k: _hf_valido(v.get()) for k, v in textos.items()},
            imposta, self._cota_ativa)

    # -------------------------------------------------------------------- solo
    def _secao_solo(self, pai: ttk.Frame, row: int) -> None:
        f = ttk.LabelFrame(pai, text="Solo na cota da base")
        f.grid(row=row, column=0, sticky="nsew", padx=8, pady=8)
        self.v_sigma_adm = self._campo(f, 0, "σ_adm [kPa]", "250")
        # REQ-UI-SIGMA-01, metade "na tela principal" (a outra metade, no
        # memorial exportado, já existia — ver `_atualizar_rotulo_sigma_
        # adm_elu`): rótulo visível colado ao campo sempre que o valor ali
        # ainda vier de um cálculo desta calculadora, na condição EXATA
        # que já existe para `ultimo_sigma_adm_calculado` (D-02/MÉDIA #4
        # do GATE 2, rodada 3).
        self.lbl_sigma_adm_elu = rotular(
            f, dinamico=True, text="", style="PainelFraco.TLabel", foreground=tema.AMARELO,
            wraplength=520, justify="left")
        self.lbl_sigma_adm_elu.grid(row=10, column=0, columnspan=3, sticky="w",
                                     padx=8, pady=2)
        # D-02 do GATE 2, rodada 3: `ultimo_sigma_adm_calculado` só pode
        # rotular o memorial (ROTULO_ELU/ROTULO_FONTE_NAO_NORMATIVA) se
        # `v_sigma_adm` ainda for EXATAMENTE o que o diálogo calculou — o
        # trace abaixo invalida (`None`) sempre que o texto do campo muda
        # por QUALQUER via, inclusive teclado, "Abrir projeto..." e
        # "Importar do Excel..." (`preencher_solo`, mais abaixo, só chama
        # `.set()`, sem tratamento especial: o trace cobre os dois casos
        # da MÉDIA #4 com o mesmo código). `_abrir_calculadora_sigma_adm`
        # é a ÚNICA chamada que deve sobreviver — ela liga
        # `_preenchendo_sigma_adm_calculado` antes do `.set()` e desliga
        # depois, e o próprio callback pula a invalidação enquanto essa
        # flag está ligada. O mesmo callback também atualiza
        # `lbl_sigma_adm_elu` — um único ponto para as duas metades do
        # requisito.
        self.v_sigma_adm.trace_add("write", self._ao_editar_sigma_adm)
        ttk.Button(f, text="Calcular pelo SPT...",
                   command=self._abrir_calculadora_sigma_adm).grid(
            row=0, column=2, sticky="w", padx=(0, 8), pady=2)
        self.v_hf = self._campo(f, 1, "Cota da base h_f [m]", "1.5")
        self.v_gamma_solo = self._campo(f, 2, "γ_solo [kN/m³]", "18")
        self.v_phi_solo = self._campo(f, 3, "φ' na base [graus]", "30")
        self.v_coesao = self._campo(f, 4, "c' na base [kPa]", "0")
        self.v_nivel_agua = self._campo(f, 5, "Nível d'água [m] (vazio = ausente)", "")

        # REQ-UI-CAMADA-01/03 (backlog #12): γ_solo/φ'/c' na base passam a
        # ser PREENCHIDOS a partir da camada vigente em h_f, em vez de
        # digitados de novo — mesma arquitetura de `ultimo_sigma_adm_
        # calculado`/`_ao_editar_sigma_adm`/`lbl_sigma_adm_elu` acima:
        # rótulo discreto que só `_atualizar_rotulo_solo_derivado()`
        # escreve, ligado à proveniência conjunta dos três campos.
        #
        # D-05 do GATE 2, rodada 1 (a6): linha PRÓPRIA abaixo dos três
        # campos derivados (γ_solo/φ'/c', linhas 2-4), com `columnspan`
        # cobrindo a largura toda — mesmo padrão do rótulo fixo do §7.2
        # logo abaixo (`row=7`). Colado DENTRO da grade dos três campos
        # (como nesta linha antes da correção) fazia o texto longo
        # (derivado+saturado+extrapolado, ou o aviso de perfil vazio)
        # empurrar os campos de 25px para ~93px de espaçamento entre si.
        self.lbl_solo_derivado = rotular(
            f, dinamico=True, text="", style="PainelFraco.TLabel", foreground=tema.AMARELO,
            wraplength=440, justify="left")
        self.lbl_solo_derivado.grid(row=6, column=0, columnspan=3,
                                     sticky="w", padx=8, pady=(2, 2))
        # GATILHOS, lista FECHADA (REQ-UI-CAMADA-01): as duas cotas que
        # decidem qual camada vale disparam a derivação...
        self.v_hf.trace_add("write", self._derivar_solo_da_camada)
        self.v_nivel_agua.trace_add("write", self._derivar_solo_da_camada)
        # ...e a edição manual de QUALQUER um dos três campos derivados
        # invalida a proveniência dos TRÊS ao mesmo tempo (REQ-UI-CAMADA-03).
        # `_preenchendo_solo_derivado` (ligado só dentro de `_derivar_solo_
        # da_camada`) impede que os `.set()` da própria derivação se
        # autoinvalidem.
        self.v_gamma_solo.trace_add("write", self._ao_editar_solo_derivado)
        self.v_phi_solo.trace_add("write", self._ao_editar_solo_derivado)
        self.v_coesao.trace_add("write", self._ao_editar_solo_derivado)

        rotular(f, text="σ_adm sempre admite sobreposição manual pelo "
                          "engenheiro (NBR 6122 §7.2) — inclusive depois de "
                          "\"Calcular pelo SPT...\": o botão só "
                          "PREENCHE este campo, nunca o trava.",
                  style="PainelFraco.TLabel",
                  wraplength=520, justify="left").grid(
            row=7, column=0, columnspan=3, sticky="w", padx=8, pady=(2, 6))

        cam = ttk.LabelFrame(pai, text="Perfil em camadas, de cima para baixo "
                                       "(opcional — habilita recalques)")
        cam.grid(row=row, column=1, sticky="nsew", padx=8, pady=8)
        cam.columnconfigure(0, weight=1)
        cam.rowconfigure(0, weight=1)
        cols = ("nome", "espessura", "tipo", "gamma_nat", "gamma_sat", "phi",
                "coesao", "nspt")
        self.tree_camadas = ttk.Treeview(cam, columns=cols, show="headings",
                                          height=7)
        rotulos = ("Nome", "e [m]", "Tipo", "γ nat", "γ sat", "φ' [°]",
                   "c' [kPa]", "SPT")
        for c, rot, larg in zip(cols, rotulos, (110, 45, 70, 48, 48, 48, 58, 54)):
            self.tree_camadas.heading(c, text=rot)
            self.tree_camadas.column(c, width=larg, anchor="w")
        self.tree_camadas.grid(row=0, column=0, sticky="nsew", padx=6, pady=(6, 2))
        # Duplo-clique numa linha edita a camada daquela posição (padrão
        # usual de Treeview no Tk); o botão "editar" cobre o mesmo caminho
        # para quem prefere/precisa de mouse sem duplo-clique (acessibilidade
        # e descoberta — nem todo usuário tenta duplo-clique por conta
        # própria).
        self.tree_camadas.bind("<Double-1>", self._editar_camada)
        botoes = ttk.Frame(cam)
        botoes.grid(row=1, column=0, sticky="w", padx=6, pady=(0, 6))
        ttk.Button(botoes, text="+ adicionar camada", command=self._adicionar_camada).pack(
            side="left", padx=(0, 4))
        ttk.Button(botoes, text="editar selecionada", command=self._editar_camada).pack(
            side="left", padx=(0, 4))
        ttk.Button(botoes, text="- remover selecionada", command=self._remover_camada).pack(
            side="left")

        expansivo_colapsivel = ttk.Frame(f)
        expansivo_colapsivel.grid(row=9, column=0, columnspan=2, sticky="w",
                                   padx=8, pady=(2, 8))
        self.solo_expansivo = tk.BooleanVar(value=False)
        self.solo_colapsivel = tk.BooleanVar(value=False)
        ttk.Checkbutton(expansivo_colapsivel, text="Solo expansivo (§7.5.2)",
                        variable=self.solo_expansivo,
                        command=self._aviso_solo_especial).pack(anchor="w")
        ttk.Checkbutton(expansivo_colapsivel, text="Solo colapsível (§7.5.3)",
                        variable=self.solo_colapsivel,
                        command=self._aviso_solo_especial).pack(anchor="w")

    def _aviso_solo_especial(self) -> None:
        if self.solo_expansivo.get() or self.solo_colapsivel.get():
            messagebox.showwarning(
                "Solo especial — alerta bloqueante",
                "Solo expansivo ou colapsível foi marcado. A NBR 6122 §7.5.2/"
                "§7.5.3 exige tratamento específico de fundação (ex.: alívio de "
                "pressão, controle de umidade, radier ou estaca) — nenhum dos "
                "dois motores deste software dimensiona esse caso. Não use o "
                "resultado deste cálculo como fundação final.")

    def _abrir_calculadora_sigma_adm(self) -> None:
        """Abre `DialogoSigmaAdm` (teórico Terzaghi/Vesic + semiempírico SPT
        + majoração por vento, todos calc_core.geotecnico) e, se o
        engenheiro escolher um valor ("Usar este valor →"), PREENCHE
        `v_sigma_adm` com ele — nunca substitui o campo por um widget
        travado (NBR 6122 §7.2, mesma nota já fixa na tela). `ler_solo()`
        continua lendo só o texto de `v_sigma_adm`, exatamente como para
        qualquer valor digitado à mão: nenhuma conta acontece aqui, o
        diálogo já devolve o número pronto.

        `dialogo.resultado_info` guarda a proveniência (método, rótulos,
        avisos, regras/práticas, `valor_kPa`) em
        `self.ultimo_sigma_adm_calculado` — `ui.completo.app`/
        `ui.completo.resultado` a repassam para o memorial/Excel do escopo
        amplo (D-02 do GATE 2, rodada 3), que rotula a linha de σ_adm com
        `ROTULO_ELU`/`ROTULO_FONTE_NAO_NORMATIVA` enquanto ela continuar
        válida (ver `_ao_editar_sigma_adm`).

        `self._preenchendo_sigma_adm_calculado` liga ANTES do `.set()` e
        desliga logo depois: sem isto, o próprio `.set()` desta linha
        dispararia o trace `_ao_editar_sigma_adm` (que existe para
        invalidar `ultimo_sigma_adm_calculado` em qualquer OUTRA edição de
        `v_sigma_adm`) e apagaria a proveniência no mesmo instante em que
        ela é gravada."""
        dialogo = DialogoSigmaAdm(self)
        self.wait_window(dialogo)
        if dialogo.resultado_kPa is not None:
            self._preenchendo_sigma_adm_calculado = True
            try:
                self.v_sigma_adm.set(f"{dialogo.resultado_kPa:.10g}")
            finally:
                self._preenchendo_sigma_adm_calculado = False
            self.ultimo_sigma_adm_calculado = dialogo.resultado_info
            self._atualizar_rotulo_sigma_adm_elu()

    def _atualizar_rotulo_sigma_adm_elu(self) -> None:
        """Metade "na tela principal" de REQ-UI-SIGMA-01 — a outra metade
        (memorial exportado) já usava `ultimo_sigma_adm_calculado` desde
        D-02. Chamada pelos dois pontos que mudam esse atributo
        (`_abrir_calculadora_sigma_adm` quando preenche, `_ao_editar_
        sigma_adm` quando invalida) para que o rótulo `ROTULO_ELU` ao
        lado do campo `v_sigma_adm` nunca fique fora de sincronia com a
        proveniência que o memorial vai usar."""
        self.lbl_sigma_adm_elu.configure(
            text=ROTULO_ELU if self.ultimo_sigma_adm_calculado is not None
            else "")

    def _ao_editar_sigma_adm(self, *_args) -> None:
        """MÉDIA #4 do GATE 2, rodada 3: invalida a proveniência calculada
        assim que `v_sigma_adm` muda por qualquer via que não seja o
        próprio preenchimento feito por `_abrir_calculadora_sigma_adm`
        (edição manual pelo engenheiro NBR 6122 §7.2, "Abrir projeto...",
        "Importar do Excel..." — `preencher_solo`, mais abaixo, não
        precisa de tratamento especial: ela só chama `.set()`, e este
        trace já cobre qualquer `.set()` de fora). Sem isto, D-02
        rotularia como "calculado" (com `ROTULO_ELU`/
        `ROTULO_FONTE_NAO_NORMATIVA`) um valor que na verdade foi
        sobrescrito à mão por cima, ou que veio de um projeto carregado
        sem relação alguma com o cálculo anterior."""
        if getattr(self, "_preenchendo_sigma_adm_calculado", False):
            return
        self.ultimo_sigma_adm_calculado = None
        self._atualizar_rotulo_sigma_adm_elu()

    # --------------------------------------------------------------------
    # REQ-UI-CAMADA-01 a 07 (backlog #12) — camada única de dados:
    # γ_solo/φ'/c' na base derivados da camada vigente em h_f, em vez de
    # digitados de novo. Mesma arquitetura de `ultimo_sigma_adm_calculado`/
    # `_ao_editar_sigma_adm`/`_preenchendo_sigma_adm_calculado` acima —
    # reaproveitada, não reinventada (REQ-UI-CAMADA-03).
    # --------------------------------------------------------------------
    def _atualizar_rotulo_solo_derivado(self) -> None:
        """Único ponto que escreve `lbl_solo_derivado` — chamado por
        `_derivar_solo_da_camada` (quando preenche), por
        `_ao_editar_solo_derivado`/`preencher_solo` (quando invalidam) e
        por `_remover_camada` (quando invalida E, potencialmente, liga o
        aviso de transição de perfil vazio), para que o rótulo e
        `ultima_derivacao_de_camada` nunca saiam de sincronia
        (REQ-UI-CAMADA-03).

        D-01 do GATE 2, rodada 1 (a6): os "dois estados" de proveniência
        continuam valendo (texto vazio / texto com o radical "derivad"),
        mas há um terceiro CANAL, ortogonal à proveniência —
        `self._aviso_perfil_vazio` — que este método CONSULTA e
        PRIORIZA sobre o estado "vazio" normal. Esse aviso não é sobre de
        onde vieram os três campos, é sobre uma mudança de REGIME
        (γ_solo deixou de ser γ de uma camada e passou a valer como
        sobrecarga na cota da base, REQ-UI-CAMADA-05 Exigência 1) que
        continua valendo até haver perfil de novo — inclusive através de
        edições manuais nos três campos, que só afetam a proveniência,
        não o regime. Por isso ele só é desligado por uma NOVA derivação
        bem-sucedida (`info is not None` abaixo), nunca por
        `_ao_editar_solo_derivado`."""
        info = self.ultima_derivacao_de_camada
        if info is not None:
            self._aviso_perfil_vazio = False
        elif getattr(self, "_aviso_perfil_vazio", False):
            self.lbl_solo_derivado.configure(text=AVISO_TRANSICAO_PERFIL_VAZIO)
            return
        if info is None:
            self.lbl_solo_derivado.configure(text="")
            return
        texto = (f'valores derivados da camada "{info["nome_camada"]}" em '
                 f'h_f = {info["hf"]:.10g} m')
        if info["abaixo_na"]:
            # REQ-UI-CAMADA-05, Exigência 2: dizer explicitamente que o γ
            # exibido é o SATURADO (total) da camada — nunca sugerir que o
            # software escolheu entre saturado/efetivo/natural por conta
            # própria.
            texto += (" — γ_solo exibido é o SATURADO (total) dessa "
                       "camada, por h_f estar abaixo do N.A.")
        if info["extrapolada"]:
            # REQ-UI-CAMADA-02: extrapolação abaixo do perfil nunca em
            # silêncio. `profundidade_total` é lido do núcleo (soma de
            # espessuras é conta do núcleo, não desta tela).
            perfil = PerfilGeotecnico(camadas=list(self._camadas))
            texto += (" — ATENÇÃO: h_f está ABAIXO da base do perfil "
                      f"cadastrado (profundidade total "
                      f"{perfil.profundidade_total:.10g} m); os três "
                      "campos foram preenchidos com a camada de fundo, "
                      "por extrapolação")
        self.lbl_solo_derivado.configure(text=texto)

    def _derivar_solo_da_camada(self, *_args) -> None:
        """ÚNICA derivação (REQ-UI-CAMADA-01). PREENCHE `v_gamma_solo`/
        `v_phi_solo`/`v_coesao` a partir de `PerfilGeotecnico.camada_em
        (h_f)`, NUNCA trava os campos (continuam `ttk.Entry` comuns,
        editáveis — NBR 6122 §7.2). Chamada pelos três editores de camada
        (`_adicionar_camada`/`_editar_camada`/`_remover_camada`, depois de
        `_atualizar_tree_camadas`) e pelos traces de escrita de `v_hf`/
        `v_nivel_agua` — nunca por `ler_solo`/`ler_perfil`/`preencher_solo`
        (REQ-UI-CAMADA-04/07: o guard `_carregando_solo` cobre o caso em
        que esses dois traces disparariam durante `preencher_solo`).

        GUARDAS DE RECUSA (REQ-UI-CAMADA-02), todas silenciosas — sem
        exceção, sem `messagebox`, sem tocar nos três campos: sem perfil;
        h_f em branco ou não numérico (os traces disparam a CADA tecla,
        "1", "1." e "1.e" são estados normais de digitação); N.A. não
        numérico (em branco é válido — N.A. ausente); h_f <= 0 (evita
        `camada_em` devolver a camada de FUNDO do perfil para uma cota
        negativa digitada por engano, ver geotecnia.py:121-122).

        Extrapolação (h_f além da base do perfil) DERIVA, mas nunca em
        silêncio — `ultima_derivacao_de_camada["extrapolada"]` fica `True`
        e `_atualizar_rotulo_solo_derivado` avisa em texto."""
        if self._carregando_solo:
            return
        if not self._camadas:
            return
        hf = _hf_valido(self.v_hf.get())
        if hf is None:
            return
        try:
            nivel_agua = _float_opt(self.v_nivel_agua.get())
        except ValueError:
            return

        perfil = PerfilGeotecnico(camadas=list(self._camadas),
                                  nivel_agua=nivel_agua)
        camada, abaixo_na = _camada_e_abaixo_na(perfil, hf)
        extrapolada = hf > perfil.profundidade_total

        self._preenchendo_solo_derivado = True
        try:
            self.v_gamma_solo.set(f"{camada.gamma(abaixo_na):.10g}")
            self.v_phi_solo.set(f"{camada.phi:.10g}")
            self.v_coesao.set(f"{camada.coesao:.10g}")
        finally:
            self._preenchendo_solo_derivado = False

        self.ultima_derivacao_de_camada = {
            "nome_camada": camada.nome,
            "hf": hf,
            "abaixo_na": abaixo_na,
            "gamma": camada.gamma(abaixo_na),
            "phi": camada.phi,
            "coesao": camada.coesao,
            "extrapolada": extrapolada,
        }
        self._atualizar_rotulo_solo_derivado()

    def _ao_editar_solo_derivado(self, *_args) -> None:
        """Trace de escrita de v_gamma_solo/v_phi_solo/v_coesao —
        invalida a proveniência dos TRÊS ao mesmo tempo assim que qualquer
        um deles muda por uma via que não seja o próprio preenchimento
        feito por `_derivar_solo_da_camada` (REQ-UI-CAMADA-03). Mesmo
        padrão de `_ao_editar_sigma_adm`: `_preenchendo_solo_derivado`
        (ligada só dentro da derivação) é a única exceção que sobrevive."""
        if getattr(self, "_preenchendo_solo_derivado", False):
            return
        self.ultima_derivacao_de_camada = None
        self._atualizar_rotulo_solo_derivado()

    def _adicionar_camada(self) -> None:
        dialogo = DialogoCamada(self)
        self.wait_window(dialogo)
        if dialogo.resultado is not None:
            self._camadas.append(dialogo.resultado)
            self._atualizar_tree_camadas()
            self._derivar_solo_da_camada()

    def _remover_camada(self) -> None:
        """D-02 do GATE 2, rodada 1 (a6): a chamada a `_derivar_solo_da_
        camada()` abaixo (ramo `if self._camadas`) é um dos três gatilhos
        NOMINALMENTE exigidos por REQ-UI-CAMADA-01 — cobre inclusive o
        caso em que a camada removida NÃO continha h_f, mas a remoção
        desloca as fronteiras o bastante para que a camada EM h_f mude
        (ver `test_remover_camada_que_nao_contem_hf_mas_muda_camada_em_
        hf`)."""
        selecao = self.tree_camadas.selection()
        if not selecao:
            return
        indice = self.tree_camadas.index(selecao[0])
        del self._camadas[indice]
        self._atualizar_tree_camadas()
        if self._camadas:
            self._derivar_solo_da_camada()
        elif self.ultima_derivacao_de_camada is not None:
            # REQ-UI-CAMADA-05, Exigência 1: remoção esvaziou o perfil
            # estando a proveniência válida — γ_solo troca de papel. Aviso
            # passivo (nunca `messagebox`), e o NÚMERO em v_gamma_solo não
            # é tocado: quem decide é o engenheiro.
            #
            # D-01 do GATE 2, rodada 1 (a6): o aviso NÃO é escrito
            # diretamente no `Label` aqui — isso criava um terceiro
            # estado (proveniência `None` com rótulo cheio) e um segundo
            # escritor, e qualquer edição manual SUBSEQUENTE de
            # QUALQUER um dos três campos apagava o aviso via
            # `_ao_editar_solo_derivado` mesmo que γ_solo continuasse
            # intocado (regressão do lado inseguro medida pelo a6: γ_sat
            # sobrevivendo rotulado como se nada tivesse mudado). Em vez
            # disso, liga a flag `_aviso_perfil_vazio` e delega ao ÚNICO
            # escritor do rótulo — que agora CONSULTA essa flag e a
            # prioriza sobre o estado "vazio" normal, e só a desliga
            # numa nova derivação bem-sucedida.
            self.ultima_derivacao_de_camada = None
            self._aviso_perfil_vazio = True
            self._atualizar_rotulo_solo_derivado()

    def _editar_camada(self, evento: tk.Event | None = None) -> None:
        """Abre `DialogoCamada` preenchido com a `Camada` da linha
        selecionada (duplo-clique na `tree_camadas`, ou botão "editar") e,
        se confirmado, SUBSTITUI a camada naquela POSIÇÃO da lista — nunca
        acrescenta uma nova no fim, porque a ordem topo-para-base de
        `self._camadas` é significativa (`PerfilGeotecnico.camadas` é lida
        nessa ordem). Sem seleção (duplo-clique fora de qualquer linha, ou
        botão com a tree vazia), não faz nada — mesmo guard clause de
        `_remover_camada`. Cancelar o diálogo (`dialogo.resultado is None`)
        também não faz nada: a camada original permanece intacta."""
        selecao = self.tree_camadas.selection()
        if not selecao:
            return
        indice = self.tree_camadas.index(selecao[0])
        dialogo = DialogoCamada(self, camada_inicial=self._camadas[indice])
        self.wait_window(dialogo)
        if dialogo.resultado is not None:
            self._camadas[indice] = dialogo.resultado
            self._atualizar_tree_camadas()
            self._derivar_solo_da_camada()

    def _atualizar_tree_camadas(self) -> None:
        self.tree_camadas.delete(*self.tree_camadas.get_children())
        for c in self._camadas:
            self.tree_camadas.insert(
                "", "end", values=(
                    c.nome, f"{c.espessura:.2f}", c.tipo.value,
                    f"{c.gamma_nat:g}", f"{c.gamma_sat:g}", f"{c.phi:g}",
                    f"{c.coesao:g}", "—" if c.nspt is None else f"{c.nspt:g}"))
        self._desenhar_terreno()
        if self._avisar_alteracao is not None:
            self._avisar_alteracao()

    def _secao_terreno(self, pai: ttk.Frame, row: int) -> None:
        f = ttk.LabelFrame(pai, text="Corte do terreno (o que foi digitado)")
        f.grid(row=row, column=0, columnspan=2, sticky="nsew", padx=8, pady=8)
        self.corte_terreno = com_simbolos(tk.Canvas(f, bg=tema.FUNDO_CAMPO, height=190,
                                       highlightthickness=0))
        self.corte_terreno.pack(fill="both", expand=True, padx=8, pady=8)
        self.corte_terreno.bind("<Configure>", self._desenhar_terreno)
        for var in (self.v_hf, self.v_nivel_agua):
            var.trace_add("write", self._desenhar_terreno)

    def _desenhar_terreno(self, *_args) -> None:
        desenhar_terreno(
            self.corte_terreno,
            PerfilGeotecnico(camadas=list(self._camadas),
                             nivel_agua=_hf_valido(self.v_nivel_agua.get())),
            _hf_valido(self.v_hf.get()))

    # -------------------------------------------------------------- geometria
    def _secao_geometria(self, pai: ttk.Frame, row: int, col: int) -> None:
        f = ttk.LabelFrame(pai, text="Geometria da sapata")
        f.grid(row=row, column=col, sticky="nsew", padx=8, pady=8)
        self.modo_verificacao = tk.BooleanVar(value=False)
        for r, (texto, valor) in enumerate((
                ("Dimensionar automaticamente", False),
                ("Verificar as medidas que eu informar", True))):
            ttk.Radiobutton(f, text=texto, value=valor,
                            variable=self.modo_verificacao,
                            command=self._alternar_geometria).grid(
                row=r, column=0, columnspan=4, sticky="w", padx=8,
                pady=(4 if r == 0 else 0, 2))

        self.v_geo_a, e_a = self._medida(f, 2, "Lado na direção X", "a", "m",
                                         cota="a")
        self.v_geo_b, e_b = self._medida(f, 3, "Lado na direção Y", "b", "m",
                                         cota="b")
        self.v_geo_h, e_h = self._medida(f, 4, "Altura total", "h", "m",
                                         cota="h")
        self.v_geo_h0, e_h0 = self._medida(
            f, 5, "Altura da aba", "h_0", "m", opcional=True, cota="h0",
            dica="(ou vazio)")
        self._entradas_geometria = (e_a, e_b, e_h, e_h0)

        self.btn_copiar_geometria = ttk.Button(
            f, text="Copiar do cálculo automático",
            command=self._on_copiar_geometria)
        self.btn_copiar_geometria.grid(row=6, column=0, columnspan=4, padx=8,
                                        pady=(2, 8), sticky="ew")
        self._alternar_geometria()

    def _alternar_geometria(self) -> None:
        """Os campos a/b/h/h0 só valem quando o modo verificação está ativo —
        desabilitá-los no modo automático deixa isso visível na hora."""
        estado = "normal" if self.modo_verificacao.get() else "disabled"
        for entrada in self._entradas_geometria:
            entrada.configure(state=estado)
        if hasattr(self, "croqui"):
            self._desenhar_croqui()

    def _on_copiar_geometria(self) -> None:
        if self._ultimo_automatico is None:
            messagebox.showinfo(
                "Sem resultado automático",
                "Rode primeiro um dimensionamento automático (checkbox de "
                "geometria desmarcado) para ter o que copiar.")
            return
        self.preencher_geometria_automatica(self._ultimo_automatico)

    # -------------------------------------------------------------- armaduras
    def _secao_direcao_armadura(self, pai: ttk.Frame, coluna: int,
                                 direcao: str) -> None:
        f = ttk.LabelFrame(pai, text=f"Direção {direcao}")
        f.grid(row=0, column=coluna, sticky="new", padx=4, pady=2)
        impor = tk.BooleanVar(value=False)
        ttk.Checkbutton(f, text="Impor arranjo", variable=impor).grid(
            row=0, column=0, columnspan=2, sticky="w", padx=6, pady=(4, 2))
        phi = self._combo(f, 1, "Ø [mm]", BITOLAS_TXT, "12.5", largura=8)
        n = self._campo(f, 2, "Nº de barras", "", largura=6)
        esp = self._campo(f, 3, "Espaçamento [m]", "", largura=6)
        botao = ttk.Button(f, text="Copiar do automático",
                           command=lambda d=direcao: self._on_copiar_armadura(d))
        botao.grid(row=4, column=0, columnspan=2, padx=6, pady=(2, 6), sticky="ew")
        self._arm[direcao] = {"impor": impor, "phi": phi, "n": n,
                              "espacamento": esp}

    def _secao_armaduras(self, pai: ttk.Frame, row: int) -> None:
        f = ttk.LabelFrame(pai, text="Arranjo de armaduras")
        f.grid(row=row, column=0, sticky="ew", padx=8, pady=4)
        f.columnconfigure(0, weight=1)
        interno = ttk.Frame(f)
        interno.grid(row=0, column=0, sticky="ew")
        interno.columnconfigure(0, weight=1)
        interno.columnconfigure(1, weight=1)
        self._secao_direcao_armadura(interno, 0, "X")
        self._secao_direcao_armadura(interno, 1, "Y")

    def _on_copiar_armadura(self, direcao: str) -> None:
        if self._ultimo_automatico is None:
            messagebox.showinfo(
                "Sem resultado automático",
                "Rode primeiro um dimensionamento automático para ter o que "
                "copiar.")
            return
        self.preencher_armadura_automatica(self._ultimo_automatico, direcao)

    # ---------------------------------------------------------------- opções
    def _secao_opcoes(self, pai: ttk.Frame, row: int) -> None:
        f = ttk.LabelFrame(pai, text="Opções do modelo (avançado)")
        f.grid(row=row, column=0, sticky="ew", padx=8, pady=(4, 12))
        self.v_modelo_reacao = self._combo_de_nomes(
            f, 0, "Reação do solo", MODELOS_REACAO, "rigido")
        self.v_modelo_armadura = self._combo_de_nomes(
            f, 1, "Armadura (sapata rígida)", MODELOS_ARMADURA, "bielas")
        self.v_metodo_momento = self._combo_de_nomes(
            f, 2, "Momento fletor", MODELOS_MOMENTO, "face_pilar")
        # Ao lado da lista, com duas linhas reservadas: o texto muda sem empurrar nada.
        ajuda = tk.Label(f, height=2, wraplength=360, justify="left", anchor="nw",
                         bg=tema.FUNDO_PAINEL, fg=tema.TEXTO_FRACO,
                         font=tema.FONTE_PEQUENA)
        ajuda.grid(row=2, column=2, sticky="w", padx=(6, 6))

        def explicar(*_args) -> None:
            ajuda.configure(text=ajuda_do_momento(
                self.v_metodo_momento.get(), self.v_modelo_armadura.get()))
        self.ajuda_momento = ajuda
        for var in (self.v_metodo_momento, self.v_modelo_armadura):
            var.trace_add("write", explicar)
        molas = ttk.Frame(f, style="Painel.TFrame")
        molas.grid(row=3, column=0, columnspan=2, sticky="w")
        self.v_kv, _ = self._medida(molas, 0, "Coeficiente das molas", "k_v",
                                    "kN/m³", opcional=True,
                                    dica="(vazio = σ_adm ÷ 1 cm)")

    # ------------------------------------------------------------------------
    # Estado do último dimensionamento automático (para os botões "Copiar")
    # ------------------------------------------------------------------------
    _ultimo_automatico: ResultadoSapata | None = None

    ultimo_sigma_adm_calculado: dict | None = None
    """Proveniência (método, rótulos, avisos, regras/práticas, `valor_kPa`)
    do último σ_adm preenchido por `_abrir_calculadora_sigma_adm` — `None`
    sempre que `v_sigma_adm` mudou por qualquer outra via desde então
    (`_ao_editar_sigma_adm`). `ui.completo.app` repassa isto para o
    memorial/Excel do escopo amplo (D-02 do GATE 2, rodada 3): só quando
    este atributo é `not None` a linha de σ_adm do memorial ganha
    `ROTULO_ELU`/`ROTULO_FONTE_NAO_NORMATIVA`."""

    ultima_derivacao_de_camada: dict | None = None
    """Proveniência (REQ-UI-CAMADA-01/03, backlog #12) do último
    preenchimento de v_gamma_solo/v_phi_solo/v_coesao por
    `_derivar_solo_da_camada` — `None` sempre que qualquer um dos três
    mudou por qualquer outra via desde então (`_ao_editar_solo_derivado`),
    ou o perfil ficou vazio (`_remover_camada`), ou um projeto/Excel foi
    carregado (`preencher_solo`, REQ-UI-CAMADA-04). Chaves: `nome_camada`,
    `hf`, `abaixo_na`, `gamma`, `phi`, `coesao`, `extrapolada`. Auxílio de
    preenchimento de campo — NÃO é repassado a `ler_solo()` nem ao
    memorial/PDF/Excel (REQ-UI-CAMADA-07): o núcleo só vê o número final."""

    _aviso_perfil_vazio: bool = False
    """D-01 do GATE 2, rodada 1 (a6): canal PRÓPRIO, ortogonal à
    proveniência, para o aviso de transição de perfil vazio (REQ-UI-
    CAMADA-05, Exigência 1). Ligado por `_remover_camada` quando a
    remoção esvazia `self._camadas` estando a proveniência válida;
    consultado e priorizado por `_atualizar_rotulo_solo_derivado` sobre o
    estado "vazio" normal; desligado só por uma NOVA derivação
    bem-sucedida (`_derivar_solo_da_camada`) ou por `preencher_solo`
    (carregar projeto/Excel é um regime novo, REQ-UI-CAMADA-04 exige
    rótulo vazio incondicionalmente). Edição manual dos três campos
    (`_ao_editar_solo_derivado`) NÃO desliga esta flag — é exatamente o
    ponto do defeito corrigido: o aviso é sobre um REGIME que continua
    valendo, não sobre proveniência."""

    def registrar_resultado_automatico(self, res: ResultadoSapata) -> None:
        self._ultimo_automatico = res

    def preencher_geometria_automatica(self, res: ResultadoSapata) -> None:
        self.v_geo_a.set(f"{res.a:.3f}")
        self.v_geo_b.set(f"{res.b:.3f}")
        self.v_geo_h.set(f"{res.h:.3f}")
        self.v_geo_h0.set(f"{res.h0:.3f}")

    def preencher_armadura_automatica(self, res: ResultadoSapata, direcao: str) -> None:
        ar = next((a for a in res.armaduras if a.direcao == direcao), None)
        if ar is None:
            return
        w = self._arm[direcao]
        w["phi"].set(f"{ar.phi_mm:.10g}")
        w["n"].set(str(ar.n_barras))
        w["espacamento"].set("")

    # ------------------------------------------------------------------------
    # "Preencher" — caminho inverso de "ler_*": mostra nos campos visíveis um
    # objeto vindo de fora (projeto salvo em .s7proj ou planilha Excel
    # importada). Usado por "Abrir projeto..." e "Importar do Excel..." em
    # `ui/completo/app.py`. Reaproveita os mesmos widgets/estruturas de dados
    # de `ler_*` — nenhum sistema de widgets paralelo.
    # ------------------------------------------------------------------------
    def preencher_pilar(self, pilar: Pilar) -> None:
        self.v_ap.set(f"{pilar.ap:.10g}")
        self.v_bp.set(f"{pilar.bp:.10g}")
        self.v_phi_arranque.set(f"{pilar.phi_arranque_mm:.10g}")

    def preencher_pe_arranque(self, pe: float | None) -> None:
        self.v_com_pe.set(pe is not None)
        if pe is not None:
            self.v_pe.set(f"{pe * 100:.10g}")

    def preencher_materiais(self, concreto: Concreto, aco: Aco,
                            cobrimento: float,
                            fyk_arranque: float | None = None) -> None:
        """`cobrimento` é esperado em METROS — mesma unidade que
        `ler_materiais` devolve (o campo na tela é em cm; a conversão de
        volta espelha a que `ler_materiais` já faz ao ler)."""
        self.v_fck.set(f"{concreto.fck:.10g}")
        self.v_fyk.set(f"{aco.fyk:.10g}")
        self.v_agregado.set(concreto.agregado)
        self.criterios.preencher("concreto", concreto)
        self.criterios.preencher("aco", aco)
        self.v_cobrimento.set(f"{cobrimento*100:.10g}")
        self.v_fyk_arranque.set(MESMO_ACO if fyk_arranque is None
                                else f"{fyk_arranque:g}")

    def preencher_solo(self, solo: Solo) -> None:
        """`self.v_sigma_adm.set(...)` abaixo dispara
        `_ao_editar_sigma_adm` (trace de escrita registrado em
        `_secao_solo`) e zera `ultimo_sigma_adm_calculado` — MÉDIA #4 do
        GATE 2, rodada 3: um projeto carregado (.s7proj ou Excel) nunca
        tem relação com um cálculo de σ_adm feito ANTES de abri-lo, então
        o memorial não pode seguir rotulando o valor antigo como
        "calculado" depois desta chamada.

        REQ-UI-CAMADA-04 (backlog #12): γ_solo/φ'/c' vindos de `solo` são
        valores EXPLÍCITOS de arquivo (possivelmente sobrescritos à mão
        pelo engenheiro antes de salvar, NBR 6122 §7.2) — nunca
        reinterpretados como derivados da estratigrafia, mesmo que `solo`
        traga um `perfil`. `self._carregando_solo` (ligada em TODO o corpo
        desta função, `try/finally`) suprime a derivação que os traces de
        `v_hf`/`v_nivel_agua` disparariam abaixo — sem o guard, a escrita
        de `v_hf` na linha seguinte derivaria da estratigrafia ANTERIOR
        (`self._camadas` só é substituída mais abaixo). A invalidação de
        `ultima_derivacao_de_camada` (via `_ao_editar_solo_derivado`,
        disparada pelos `.set()` de v_gamma_solo/v_phi_solo/v_coesao logo
        abaixo) NÃO é suprimida — é o resultado correto: valores de
        arquivo não são derivados."""
        self._carregando_solo = True
        try:
            self.v_sigma_adm.set(f"{solo.sigma_adm:.10g}")
            self.v_hf.set(f"{solo.hf:.10g}")
            self.v_gamma_solo.set(f"{solo.gamma_solo:.10g}")
            self.v_phi_solo.set(f"{solo.phi:.10g}")
            self.v_coesao.set(f"{solo.coesao:.10g}")
            self.criterios.preencher("solo", solo)

            perfil = solo.perfil
            self._camadas = list(perfil.camadas) if perfil is not None else []
            self._atualizar_tree_camadas()
            nivel_agua = perfil.nivel_agua if perfil is not None else None
            self.v_nivel_agua.set(
                f"{nivel_agua:.10g}" if nivel_agua is not None else "")
        finally:
            self._carregando_solo = False
        # Estado terminal explícito (REQ-UI-CAMADA-04): mesmo que os
        # `.set()` acima já tenham invalidado a proveniência via trace,
        # este par deixa o desfecho garantido e nomeado, o mesmo que
        # `_ao_editar_sigma_adm` já produz para σ_adm nesta função.
        self.ultima_derivacao_de_camada = None
        # D-01 do GATE 2, rodada 1 (a6): um projeto/Excel carregado é um
        # regime NOVO — mesmo que o aviso de transição de perfil vazio
        # estivesse ligado antes (`_remover_camada`), o critério de
        # aceite de REQ-UI-CAMADA-04 exige rótulo VAZIO incondicionalmente
        # depois desta chamada, não o aviso residual.
        self._aviso_perfil_vazio = False
        self._atualizar_rotulo_solo_derivado()

    def preencher_casos(self, casos: list[CasoCarga], *,
                        com_criterios: bool = True) -> None:
        """`com_criterios=False` (planilha Excel, que não traz ψ) mantém os ψ
        da etapa Critérios em vez de voltá-los ao padrão.

        Repõe os grupos G/Q/W a partir de uma lista de casos carregada,
        casando pelo NOME — os mesmos "G"/"Q"/"W" que `ler_casos` sempre usa.
        Um caso "Q"/"W" ausente na lista desmarca o checkbox correspondente
        (o projeto carregado não tinha aquele caso ativo).

        A tela só tem os três slots fixos G/Q/W (`ler_casos` nunca produz
        outro nome). Um `CasoCarga` com QUALQUER outro nome não tem onde
        entrar — levantar `ValueError` aqui, ANTES de mexer em qualquer
        widget, é a alternativa a descartá-lo em silêncio (o defeito
        corrigido depois da verificação independente de 2026-08-28: a
        versão anterior desta função ignorava nomes fora de G/Q/W sem
        aviso, e quem chamava (`ui/completo/app.py::_abrir_projeto`,
        `_importar_excel`) reportava sucesso mesmo assim).

        O mesmo guard clause recusa nomes REPETIDOS (defeito D2 do GATE 2,
        rodada 1): a tela tem UM slot por nome, então `por_nome = {c.nome:
        c for c in casos}`, mais abaixo, colapsaria duplicatas em silêncio
        — o último caso "G" da lista venceria e as parcelas anteriores
        (ex.: peso próprio numa linha, sobrecarga permanente noutra)
        somem sem erro, subestimando a carga permanente exibida na tela.
        Se a origem dos dados tem duas linhas "G", a soma tem de ser feita
        ANTES de chegar aqui (na planilha, ou somando os `Esforcos` no
        `.s7proj`) — nunca dentro da UI (regra "ui/ não calcula")."""
        NOMES_ACEITOS = ("G", "Q", "W")
        desconhecidos = [c.nome for c in casos if c.nome not in NOMES_ACEITOS]
        if desconhecidos:
            raise ValueError(
                "Caso(s) de carga com nome não reconhecido pelo formulário: "
                f"{desconhecidos!r}. Esta tela só tem campos fixos para os "
                f"nomes {NOMES_ACEITOS!r} (G é sempre obrigatório; Q e W são "
                "opcionais). Renomeie o(s) caso(s) para um desses três nomes "
                "(exatamente, maiúsculas) na origem dos dados (planilha "
                "Excel ou arquivo .s7proj) antes de importar/abrir — nenhum "
                "caso foi preenchido nesta tentativa, para não misturar "
                "dados antigos e novos.")

        repetidos = sorted(nome for nome, qtd in Counter(c.nome for c in casos).items()
                           if qtd > 1)
        if repetidos:
            raise ValueError(
                f"Caso(s) de carga com nome repetido: {repetidos!r}. Esta "
                "tela tem UM slot por nome (G/Q/W) — se a origem dos dados "
                "traz mais de uma linha/entrada com o mesmo nome (ex.: "
                "duas linhas 'G' para peso próprio e sobrecarga "
                "permanente), some as parcelas ANTES de importar/abrir "
                "(na planilha, ou somando N/Mx/My/Hx/Hy no arquivo "
                ".s7proj); preencher um dos dois em silêncio descartaria a "
                "carga do outro sem aviso — nenhum caso foi preenchido "
                "nesta tentativa, para não misturar dados antigos e "
                "novos.")

        def preencher_grupo(vs: dict, esforcos: Esforcos) -> None:
            vs["N"].set(f"{esforcos.N:.10g}")
            vs["Mx"].set(f"{esforcos.Mx:.10g}")
            vs["My"].set(f"{esforcos.My:.10g}")
            vs["Hx"].set(f"{esforcos.Hx:.10g}")
            vs["Hy"].set(f"{esforcos.Hy:.10g}")

        por_nome = {c.nome: c for c in casos}

        if "G" in por_nome:
            preencher_grupo(self.v_G, por_nome["G"].esforcos)
        if "Q" in por_nome:
            self.usar_q.set(True)
            preencher_grupo(self.v_Q, por_nome["Q"].esforcos)
        else:
            self.usar_q.set(False)
        if "W" in por_nome:
            self.usar_w.set(True)
            preencher_grupo(self.v_W, por_nome["W"].esforcos)
        else:
            self.usar_w.set(False)
        if com_criterios:
            for nome in ("Q", "W"):
                self.criterios.preencher(nome, por_nome.get(nome))

    def preencher_opcoes(self, opcoes: OpcoesProjeto) -> None:
        self.v_modelo_reacao.set(opcoes.modelo_reacao)
        self.v_modelo_armadura.set(opcoes.modelo_armadura_rigida)
        self.v_metodo_momento.set(opcoes.metodo_momento)
        self.v_kv.set("" if opcoes.kv is None else f"{opcoes.kv:.10g}")
        self.criterios.preencher("opcoes", opcoes)

        imposta = opcoes.geometria_imposta
        self.modo_verificacao.set(imposta is not None)
        if imposta is not None:
            self.v_geo_a.set(f"{imposta.a:.10g}")
            self.v_geo_b.set(f"{imposta.b:.10g}")
            self.v_geo_h.set(f"{imposta.h:.10g}")
            self.v_geo_h0.set(f"{imposta.h0:.10g}" if imposta.h0 is not None else "")
        else:
            self.v_geo_a.set("")
            self.v_geo_b.set("")
            self.v_geo_h.set("")
            self.v_geo_h0.set("")
        self._alternar_geometria()

        for direcao, w in self._arm.items():
            arm = opcoes.armaduras_impostas.get(direcao)
            w["impor"].set(arm is not None)
            if arm is not None:
                w["phi"].set(f"{arm.phi_mm:.10g}")
                w["n"].set(str(arm.n_barras) if arm.n_barras is not None else "")
                w["espacamento"].set(
                    f"{arm.espacamento:.10g}" if arm.espacamento is not None else "")
            else:
                w["phi"].set("12.5")
                w["n"].set("")
                w["espacamento"].set("")

    # ------------------------------------------------------------------ leitura
    def ler_pilar(self) -> Pilar:
        return Pilar(ap=_exigido(self.v_ap, "lado a_p do pilar"),
                     bp=_exigido(self.v_bp, "lado b_p do pilar"),
                     phi_arranque_mm=_exigido(self.v_phi_arranque,
                                              "Ø das barras de arranque"))

    def ler_pe_arranque(self) -> float | None:
        """Comprimento do pé dos arranques [m]; `None` se a barra é reta."""
        if not self.v_com_pe.get():
            return None
        return _exigido(self.v_pe, "comprimento do pé dos arranques") / 100

    def ler_materiais(self) -> tuple[Concreto, Aco, float]:
        concreto = Concreto(fck=_exigido(self.v_fck, "f_ck do concreto"),
                            agregado=self.v_agregado.get(),
                            **self.criterios.ler("concreto"))
        aco = Aco(fyk=_float(self.v_fyk.get(), 500.0),
                  **self.criterios.ler("aco"))
        cobrimento = _exigido(self.v_cobrimento, "cobrimento") / 100.0
        return concreto, aco, cobrimento

    def ler_perfil(self) -> PerfilGeotecnico | None:
        if not self._camadas:
            return None
        return PerfilGeotecnico(camadas=list(self._camadas),
                                nivel_agua=_float_opt(self.v_nivel_agua.get()))

    def ler_solo(self) -> Solo:
        return Solo(sigma_adm=_float(self.v_sigma_adm.get(), 250.0),
                    gamma_solo=_float(self.v_gamma_solo.get(), 18.0),
                    hf=_float(self.v_hf.get(), 1.5),
                    phi=_float(self.v_phi_solo.get(), 30.0),
                    coesao=_float(self.v_coesao.get(), 0.0),
                    perfil=self.ler_perfil())

    def solo_com_criterios(self) -> Solo:
        return replace(self.ler_solo(), **self.criterios.ler("solo"))

    def ler_solo_completo(self) -> Solo:
        """`solo_com_criterios`, recusando campo em branco: `ler_solo` poria no
        lugar um valor que ninguém digitou."""
        _exigido(self.v_sigma_adm, "tensão admissível σ_adm do solo")
        for var, nome in ((self.v_hf, "cota da base h_f"),
                          (self.v_gamma_solo, "peso específico γ_solo"),
                          (self.v_phi_solo, "ângulo de atrito φ' na base")):
            if not var.get().strip():
                raise ValueError(f"Informe {nome}: o campo está em branco.")
        return self.solo_com_criterios()

    def solo_marcado_especial(self) -> bool:
        return bool(self.solo_expansivo.get() or self.solo_colapsivel.get())

    def ler_casos(self) -> list[CasoCarga]:
        def esf(vs: dict) -> Esforcos:
            return Esforcos(N=_float(vs["N"].get()), Mx=_float(vs["Mx"].get()),
                            My=_float(vs["My"].get()), Hx=_float(vs["Hx"].get()),
                            Hy=_float(vs["Hy"].get()))

        casos = [CasoCarga("G", esf(self.v_G))]
        if self.usar_q.get():
            casos.append(replace(CasoCarga.acidental("Q", esf(self.v_Q)),
                                 **self.criterios.ler("Q")))
        if self.usar_w.get():
            casos.append(replace(CasoCarga.vento("W", esf(self.v_W)),
                                 **self.criterios.ler("W")))
        return casos

    def ler_opcoes(self) -> OpcoesProjeto:
        kwargs: dict = {
            "modelo_reacao": self.v_modelo_reacao.get(),
            "modelo_armadura_rigida": self.v_modelo_armadura.get(),
            "metodo_momento": self.v_metodo_momento.get(),
            "kv": _float_opt(self.v_kv.get()),
            **self.criterios.ler("opcoes"),
        }
        if self.modo_verificacao.get():
            kwargs["geometria_imposta"] = GeometriaImposta(
                a=_exigido(self.v_geo_a, "lado a da sapata"),
                b=_exigido(self.v_geo_b, "lado b da sapata"),
                h=_exigido(self.v_geo_h, "altura h da sapata"),
                h0=_float_opt(self.v_geo_h0.get()))

        impostas = {}
        for direcao, w in self._arm.items():
            if w["impor"].get():
                impostas[direcao] = ArmaduraImposta(
                    phi_mm=_float(w["phi"].get(), 12.5),
                    n_barras=_int_opt(w["n"].get()),
                    espacamento=_float_opt(w["espacamento"].get()))
        kwargs["armaduras_impostas"] = impostas
        return OpcoesProjeto(**kwargs)
