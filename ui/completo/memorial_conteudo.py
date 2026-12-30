"""
memorial_conteudo.py
--------------------
O texto do memorial formatado, na ordem dos memoriais da Veiga: introdução,
dados de entrada, um capítulo por verificação (fórmula, valores, resultado) e
considerações finais.

Nenhum resultado é calculado aqui. As linhas de cálculo mostram a fórmula que o
núcleo usa e os valores que entraram nela; o resultado, a comparação e o
veredito são os que `ResultadoSapata` trouxe. `tests/test_memorial.py` refaz
cada conta escrita e confere com o resultado impresso.
"""
from __future__ import annotations

import math
from collections.abc import Collection, Sequence
from dataclasses import replace
from datetime import datetime

from calc_core.sapata_isolada.acoes import CasoCarga, TipoCombinacao
from calc_core.sapata_isolada.momentos_bastos import (
    EQUACOES_METODO,
    ResultadoMomentoBastos,
)
from calc_core.sapata_isolada.sapata import (
    ResultadoSapata,
    Sapata,
    VerificacaoPuncao,
)

from .conferencia import aprovado
from .documento import (
    SITUACAO,
    Aviso,
    Capitulo,
    Conta,
    Contas,
    Documento,
    Figura,
    Identificacao,
    Lista,
    Nota,
    Paragrafo,
    Subtitulo,
    Tabela,
    Veredito,
)
from .envio_memorial import anexos, esforcos, tabela_de_utilizacao
from .leitura import (
    METODO_RECUSADO,
    NOTAS_DO_RECALQUE,
    _contorno_curto,
    _pior_estabilidade,
    _pior_tensao,
    _piores_por_contorno,
    armadura_transversal,
    comparacao_de_momentos,
    parcelas_do_recalque,
)
from .solo_em_blocos import COLUNAS, TEXTOS, SoloEmBlocos, linhas_por_camada
from .texto_numeros import combinacao, decimais, inteira, n, u

CAPITULOS = {
    "geometria": "Geometria e rigidez",
    "tensoes": "Tensões no solo",
    "estabilidade": "Deslizamento e tombamento",
    "puncao": "Punção e cisalhamento",
    "bielas": "Bielas e tirantes",
    "flexao": "Armaduras de flexão",
    "ancoragem": "Ancoragem das barras",
    "recalques": "Recalques",
}
"""Capítulos que podem ser retirados. Introdução, dados de entrada e
considerações finais (com os avisos) sempre entram."""
TITULO_CAMADAS = "Tensões no solo por camada"
"""Capítulo opcional, que só entra a pedido."""
_REACAO = {"rigido": "o de distribuição linear (sapata rígida)",
           "elastico": "o de molas de Winkler",
           "grelha": "o de grelha sobre molas de Winkler",
           "envoltoria": "a envoltória entre o linear e o de molas"}

BIBLIOGRAFIA_BASTOS = ("BASTOS, P. S. Sapatas de fundação. Bauru: UNESP, out. "
                       "2023. Notas de aula.")
ESCOPO = (
    "Materiais, ancoragem, cisalhamento e punção foram conferidos item a item "
    "com a NBR 6118. Tensões sob carga excêntrica, bielas e tirantes, rigidez e "
    "grelha, recalques e elementos finitos do solo ainda não foram conferidos "
    "com a norma. Este memorial só vale depois da revisão do responsável "
    "técnico que assina a ART.")


def montar(identificacao: Identificacao, sapata: Sapata, res: ResultadoSapata,
           casos: Sequence[CasoCarga] = (), proveniencia: dict | None = None,
           enviados: Collection[str] = (),
           retirados: Collection[str] = (),
           pe_arranque: float | None = None,
           tensoes_por_camada: bool = False) -> Documento:
    if not identificacao.data.strip():
        identificacao = replace(
            identificacao, data=f"{datetime.now().astimezone():%d/%m/%Y}")
    capitulos = [
        Capitulo("introducao", "Introdução e premissas", _introducao(sapata, res)),
        Capitulo("dados", "Dados de entrada",
                 _dados(sapata, casos, proveniencia, pe_arranque))]
    for chave, titulo in CAPITULOS.items():
        blocos = [] if chave in retirados else _CAPITULOS[chave](sapata, res)
        if blocos:
            capitulos.append(Capitulo(chave, titulo, blocos))
    if tensoes_por_camada:
        capitulos.append(Capitulo("camadas", TITULO_CAMADAS,
                                  _camadas(sapata, res)))
    capitulos.append(Capitulo("conclusao", "Considerações finais",
                              _conclusao(sapata, res, () if "recalques" in retirados
                                         or res.recalques is None
                                         else res.recalques.alertas)))
    return Documento(identificacao, capitulos,
                     anexos(enviados, sapata, res, casos), aprovado(res))


# --------------------------------------------------------------------------- #
#  1. Introdução
# --------------------------------------------------------------------------- #
def _introducao(sapata: Sapata, res: ResultadoSapata) -> list:
    p = sapata.pilar
    modo = ("As dimensões da sapata foram informadas pelo projetista, e o cálculo "
            "verifica se elas atendem." if res.modo_verificacao else
            "As dimensões da sapata foram obtidas por dimensionamento automático: "
            "a menor planta que respeita a tensão admissível e a menor altura que "
            "atende às verificações estruturais.")
    impostas = [a.direcao for a in res.armaduras if a.imposta]
    if impostas:
        modo += (" O arranjo de barras da direção " + " e da direção ".join(impostas)
                 + " foi definido pelo projetista.")
    return [
        Paragrafo(
            "Este memorial apresenta o dimensionamento da sapata isolada que "
            f"recebe o pilar de {n(p.ap * 100, 0)} × {n(p.bp * 100, 0)} cm. São "
            "verificados as tensões no solo, a estabilidade, a punção e o "
            "cisalhamento, a armadura inferior, a ancoragem das barras e, "
            "havendo perfil de sondagem, os recalques."),
        Paragrafo(modo),
        Aviso("Conferência em andamento", ESCOPO),
        Subtitulo("Normas adotadas"),
        Lista(("ABNT NBR 6118:2023 – Projeto de estruturas de concreto",
               "ABNT NBR 6122:2022 – Projeto e execução de fundações")),
        Subtitulo("Notação"),
        Tabela("Símbolos usados neste memorial",
               ("Símbolo", "Descrição", "Unidade"), (
                   ("a, b", "Lados da sapata nas direções X e Y", "m"),
                   ("h, h_0", "Altura total e altura da aba", "m"),
                   ("a_p, b_p", "Lados do pilar nas direções X e Y", "m"),
                   ("d", "Altura útil", "m"),
                   ("N, M, H", "Força normal, momento e força horizontal",
                    "kN, kN·m, kN"),
                   ("e_x, e_y", "Excentricidades da carga na base", "m"),
                   ("σ_máx, σ_adm", "Tensão máxima na base e tensão admissível",
                    "kPa"),
                   ("τ_Sd, τ_Rd", "Tensão de cálculo solicitante e resistente",
                    "kPa"),
                   ("M_d", "Momento de cálculo na face do pilar", "kN·m"),
                   ("A_s", "Área de aço", "cm²"),
                   ("l_b", "Comprimento de ancoragem", "cm")),
               (22, 78, 26), (0, 1)),
    ]


# --------------------------------------------------------------------------- #
#  2. Dados de entrada
# --------------------------------------------------------------------------- #
def _dados(sapata: Sapata, casos: Sequence[CasoCarga],
           proveniencia: dict | None, pe_arranque: float | None) -> list:
    p, s, c, a = sapata.pilar, sapata.solo, sapata.concreto, sapata.aco
    blocos: list = [
        Tabela("Materiais", ("Material", "Propriedade", "Valor"), (
            ("Concreto", "Resistência característica f_ck", u(c.fck, 0, "MPa")),
            ("", "Coeficiente de ponderação γ_c", n(c.gamma_c)),
            ("", "Resistência de cálculo f_cd", u(c.fcd, 2, "MPa")),
            ("", "Resistência de cálculo à tração f_ctd", u(c.fctd, 2, "MPa")),
            ("Aço", f"Escoamento característico f_yk ({a.categoria})",
             u(a.fyk, 0, "MPa")),
            ("", "Coeficiente de ponderação γ_s", n(a.gamma_s)),
            ("", "Escoamento de cálculo f_yd", u(a.fyd, 1, "MPa")),
            ("Detalhamento", "Cobrimento nominal",
             u(sapata.cobrimento * 100, 1, "cm")),
            ("", "Diâmetro dos arranques do pilar", f"Ø {n(p.phi_arranque_mm, 1)} mm"),
            ("", "Pé dos arranques", u(pe_arranque * 100, 1, "cm") if pe_arranque
             else "sem pé (barra reta)")),
            (30, 72, 30), (0, 1)),
        Tabela("Solo de apoio", ("Grandeza", "Valor"), (
            ("Tensão admissível σ_adm", u(s.sigma_adm, 1, "kPa")),
            ("Cota de assentamento", u(s.hf, 2, "m")),
            ("Peso específico do reaterro γ_solo", u(s.gamma_solo, 1, "kN/m³")),
            ("Ângulo de atrito φ'", u(s.phi, 1, "°")),
            ("Coesão c'", u(s.coesao, 1, "kPa"))), (72, 40)),
    ]
    if proveniencia is not None:
        blocos += [Subtitulo("Origem da tensão admissível"), *(
            Paragrafo(decimais(t)) for t in (
                proveniencia.get("origem"), proveniencia.get("rotulo_ELU"),
                proveniencia.get("rotulo_fonte")) if t)]
        avisos = proveniencia.get("avisos") or []
        if avisos:
            blocos.append(Lista([decimais(t) for t in avisos]))
    else:
        blocos.append(Nota("A tensão admissível foi informada pelo projetista. "
                           "Cabe a ele fixá-la (NBR 6122:2022, 7.2)."))
    if casos:
        blocos.append(Tabela(
            "Ações características no topo da sapata",
            ("Caso", "N [kN]", "M_x [kN·m]", "M_y [kN·m]", "H_x [kN]", "H_y [kN]"),
            [(x.nome, *esforcos(x.esforcos)) for x in casos],
            (20, 22, 24, 24, 22, 22)))
    nomes = {TipoCombinacao.ELU: "últimas", TipoCombinacao.ELS_RARA: "raras",
             TipoCombinacao.ELS_QP: "quase permanentes"}
    contagem = [f"{len(x)} {nome}" for tipo, nome in nomes.items() if (
        x := [y for y in sapata.combinacoes if y.tipo is tipo])]
    blocos.append(Paragrafo(
        "Com estas ações foram geradas estas combinações: "
        + ", ".join(contagem[:-1]) + (" e " if contagem[1:] else "")
        + contagem[-1] + ". As raras servem às verificações do solo, as últimas às da estrutura e as "
        "quase permanentes aos recalques. Cada capítulo mostra a combinação mais "
        "desfavorável."))
    return blocos


# --------------------------------------------------------------------------- #
#  Verificações
# --------------------------------------------------------------------------- #
def _geometria(sapata: Sapata, res: ResultadoSapata) -> list:
    p = sapata.pilar
    blocos: list = [
        Figura("formas", "Fôrmas da sapata", 84),
        Tabela("Geometria adotada", ("Grandeza", "Valor"), (
            ("Lado a (direção X)", u(res.a, 2, "m")),
            ("Lado b (direção Y)", u(res.b, 2, "m")),
            ("Altura total h", u(res.h, 2, "m")),
            ("Altura da aba h_0", u(res.h0, 2, "m")),
            ("Inclinação das faces", u(res.inclinacao_graus, 1, "°")),
            ("Volume de concreto", u(res.volume_concreto, 2, "m³")),
            ("Peso da sapata e do solo sobre ela", u(res.peso_proprio, 1, "kN"))),
            (72, 40)),
    ]
    c = res.classificacao
    if c is None:
        return blocos
    blocos += [
        Subtitulo("Rigidez (NBR 6118:2023, 22.6.1)"),
        Paragrafo("A sapata é rígida quando a altura não é menor que um terço da "
                  "diferença entre os lados da sapata e do pilar, nas duas "
                  "direções."),
        Contas((Conta(
            "h_nec", "maior de (a − a_p)/3 e (b − b_p)/3",
            f"maior de ({n(res.a)} − {n(p.ap)})/3 e ({n(res.b)} − {n(p.bp)})/3",
            u(c.h_necessario, 2, "m"),
            f"{'≤' if c.rigida_nbr else '>'} h = {u(res.h, 2, 'm')}"),)),
        Paragrafo("A sapata é " + (
            "rígida: a ruptura possível é por compressão diagonal, verificada na "
            "face do pilar." if c.rigida_nbr else
            "flexível: a punção na seção C' é obrigatória (NBR 6118:2023, "
            "22.6.2.3).")),
        Paragrafo(
            "Como leitura complementar, o parâmetro de Hetényi vale λ·L = "
            f"{n(max(c.lambda_L_x, c.lambda_L_y))}, faixa {c.classe_hetenyi}, e a "
            f"rigidez relativa de Meyerhof vale K_r = {n(c.rigidez_relativa)}. O "
            f"modelo de reação do solo adotado foi {_REACAO[res.modelo_reacao]}."
            + ("" if res.modelo_reacao == "rigido" else
               " Na flexão vale o maior entre o momento dele e o da pressão "
               "linear.")),
    ]
    linhas = [(f"Direção {r.direcao}", n(r.kv, 0), n(r.p_max, 1),
               n(r.p_max_linear, 1), n(r.momento_face, 1),
               n(r.momento_face_linear, 1)) for r in res.reacoes.values()]
    if linhas:
        blocos.append(Tabela(
            "Reação do solo sobre molas e distribuição linear média na largura",
            ("", "k_v [kN/m³]", "p_máx molas [kPa]", "p_máx linear [kPa]",
             "M molas [kN·m/m]", "M linear [kN·m/m]"), linhas,
            (22, 22, 26, 26, 26, 26)))
    if res.grelha:
        g = res.grelha
        blocos.append(Tabela(
            "Grelha sobre base elástica", ("Grandeza", "Valor"), (
                ("Pressão máxima no contato", u(g.p_max, 1, "kPa")),
                ("Momento na face do pilar, direção X", u(g.mx_face, 1, "kN·m/m")),
                ("Momento na face do pilar, direção Y", u(g.my_face, 1, "kN·m/m")),
                ("Equilíbrio (reação / carga)", n(g.equilibrio, 4))), (72, 40)))
    return blocos


def _tensoes(sapata: Sapata, res: ResultadoSapata) -> list:
    t = _pior_tensao(res)
    if t is None:
        return []
    s = sapata.solo
    blocos: list = [Paragrafo(
        "A tensão máxima na base, com o peso da sapata e do solo sobre ela, não "
        "pode passar da tensão admissível (NBR 6122:2022, 7.6). A combinação "
        f"rara mais desfavorável é {inteira(t.combinacao)}.")]
    if not math.isfinite(t.sigma_max):
        return [*blocos, Veredito(f"Tensões no solo: {t.metodo}.", ok=False)]
    comb = next((c for c in sapata.combs_els if c.nome == t.combinacao), None)
    linhas = [
        Conta("N", "N_k + peso próprio", f"{n(comb.esforcos.N, 1)} + "
              f"{n(res.peso_proprio, 1)}" if comb else "", u(t.N_total, 1, "kN")),
        Conta("e_x", "|M_y| / N", f"{n(abs(t.My_base))} / {n(t.N_total, 1)}",
              u(t.ex, 3, "m")),
        Conta("e_y", "|M_x| / N", f"{n(abs(t.Mx_base))} / {n(t.N_total, 1)}",
              u(t.ey, 3, "m"))]
    limite = f"{'≤' if t.pico_ok else '>'} {u(t.limite, 1, 'kPa')}"
    valores = {"N": n(t.N_total, 1), "a": n(res.a), "b": n(res.b),
               "ex": n(t.ex, 3), "ey": n(t.ey, 3)}
    minimo: list[Conta] = []
    if t.dentro_nucleo:
        maximo = ("N/(a·b) · (1 + 6·e_x/a + 6·e_y/b)",
                  "{N}/({a}·{b}) · (1 + 6·{ex}/{a} + 6·{ey}/{b})")
        texto = ("A resultante cai dentro do núcleo central: a base está toda "
                 "comprimida.")
        minimo.append(Conta(
            "σ_mín", "N/(a·b) · (1 − 6·e_x/a − 6·e_y/b)",
            "{N}/({a}·{b}) · (1 − 6·{ex}/{a} − 6·{ey}/{b})".format(**valores),
            u(t.sigma_min, 1, "kPa")))
    else:
        maximo = (
            ("2·N/[3·b·(a/2 − e_x)]", "2·{N}/[3·{b}·({a}/2 − {ex})]")
            if not t.ey else
            ("2·N/[3·a·(b/2 − e_y)]", "2·{N}/[3·{a}·({b}/2 − {ey})]")
            if not t.ex else ("", ""))
        texto = ("A resultante cai fora do núcleo central: parte da base levanta, e a "
                 "pressão plana foi refeita sem tração, em equilíbrio com N, M_x e "
                 f"M_y. {u(t.fracao_comprimida * 100, 0, '%')} da base encosta no "
                 "solo.")
        if t.ex and t.ey:
            texto += (" Com excentricidade nas duas direções, a área comprimida do "
                      "critério de 2/3 é a área efetiva de Meyerhof.")
        if s.coef_sigma_max_excentrico != 1.0:
            texto += (" O limite da tensão máxima foi multiplicado por "
                      f"{n(s.coef_sigma_max_excentrico)}.")
        minimo.append(Conta(
            "A_c", "área comprimida", "", u(t.area_comprimida, 2, "m²"),
            f"{'≥' if t.area_ok else '<'} {u(t.area_exigida, 2, 'm²')}", t.area_ok))
    linhas += [
        Conta("σ_máx", maximo[0], maximo[1].format(**valores),
              u(t.sigma_max, 1, "kPa"), limite, t.pico_ok),
        *minimo,
        Conta("σ_méd", "N/(a·b)", "{N}/({a}·{b})".format(**valores),
              u(t.sigma_media, 1, "kPa"),
              f"{'≤' if t.media_ok else '>'} σ_adm = "
              f"{u(s.sigma_adm, 1, 'kPa')}",
              t.media_ok)]
    return [*blocos, Contas(linhas), Paragrafo(texto), Veredito(
        "As tensões no solo atendem ao limite em todas as combinações."
        if all(x.ok for x in res.tensoes) else
        "As tensões no solo não atendem ao limite.",
        all(x.ok for x in res.tensoes))]


def _estabilidade(sapata: Sapata, res: ResultadoSapata) -> list:
    pior = _pior_estabilidade(res)
    if pior is None:
        return []
    s = sapata.solo
    totais = {t.combinacao: t for t in res.tensoes}

    def fator(v: float) -> str:
        return "sem esforço" if math.isinf(v) else n(v)

    blocos: list = [Paragrafo(
        "O fator de segurança é a razão entre o que estabiliza e o que "
        "desestabiliza a sapata, nas combinações raras. O exigido foi "
        f"{n(s.fs_deslizamento, 1)} para deslizamento e {n(s.fs_tombamento, 1)} "
        "para tombamento.")]
    linhas = []
    t = totais.get(pior.combinacao)
    if t and t.N_total <= 0:       # REQ-BASE-09: não há conta de fator a mostrar
        blocos.append(Paragrafo(
            f"A combinação mais desfavorável é {inteira(pior.combinacao)}. Nela a carga "
            "total arranca a sapata: não há apoio que resista ao deslizamento nem ao "
            "tombamento."))
        t = None
    comb = next((c for c in sapata.combs_els if c.nome == pior.combinacao), None)
    if t and comb and math.isfinite(pior.fs_deslizamento):
        linhas.append(Conta(
            "FS_desl", "(N·tan δ + c'·a·b)/H",
            f"({n(t.N_total, 1)}·tan {n(math.degrees(s.atrito_base_rad), 1)}° + "
            f"{n(s.coesao, 1)}·{n(res.a)}·{n(res.b)})/"
            f"{n(comb.esforcos.resultante_horizontal())}",
            n(pior.fs_deslizamento),
            f"{'≥' if pior.fs_deslizamento >= s.fs_deslizamento else '<'} "
            f"{n(s.fs_deslizamento, 1)}",
            pior.fs_deslizamento >= s.fs_deslizamento))
    for nome, fs, lado, letra, momento in (
            ("X", pior.fs_tombamento_x, res.a, "a", t and t.My_base),
            ("Y", pior.fs_tombamento_y, res.b, "b", t and t.Mx_base)):
        if t and math.isfinite(fs):
            linhas.append(Conta(
                f"FS_tomb,{nome}", f"(N·{letra}/2)/M",
                f"({n(t.N_total, 1)}·{n(lado)}/2)/{n(abs(momento))}", n(fs),
                f"{'≥' if fs >= s.fs_tombamento else '<'} {n(s.fs_tombamento, 1)}",
                fs >= s.fs_tombamento))
    if linhas:
        blocos += [Paragrafo("A combinação mais desfavorável é "
                             f"{inteira(pior.combinacao)}."), Contas(linhas)]
    piores = sorted(res.estabilidade, key=lambda e: min(
        e.fs_deslizamento, e.fs_tombamento_x, e.fs_tombamento_y))[:6]
    return [*blocos, Tabela(
        "Fatores de segurança nas combinações mais desfavoráveis",
        ("Combinação", "Deslizamento", "Tomb. X", "Tomb. Y", "Situação"),
        [(combinacao(e.combinacao), fator(e.fs_deslizamento),
          fator(e.fs_tombamento_x), fator(e.fs_tombamento_y), SITUACAO[e.ok])
         for e in piores], (62, 26, 24, 24, 26)),
        Nota("O fator global de 1,5 é prática consagrada, sem respaldo direto na "
             "norma: a NBR 6122:2022 (6.2.1.1.2) trata o assunto por coeficientes "
             "parciais, equivalentes a fatores entre 1,68 e 2,35. A adoção do "
             "valor é decisão do responsável técnico."),
        Veredito("A sapata é estável ao deslizamento e ao tombamento."
                 if all(e.ok for e in res.estabilidade) else
                 "A sapata não atende ao fator de segurança exigido.",
                 all(e.ok for e in res.estabilidade))]


def _puncao(sapata: Sapata, res: ResultadoSapata) -> list:
    if not res.puncao:
        return []
    c, pilar = sapata.concreto, sapata.pilar
    normais: dict[str, set[float]] = {}
    for x in sapata.combs_elu:
        normais.setdefault(x.nome, set()).add(x.esforcos.N)
    blocos: list = []
    for p in _piores_por_contorno(res):
        sinal = "≤" if p.tau_sd <= p.tau_rd else ">"
        nome = _contorno_curto(p.contorno)
        # Combinações de mesmo nome com cargas diferentes: a conta sai sem os
        # valores, para não mostrar os da outra.
        cargas = normais.get(p.combinacao, set())
        carga = min(cargas) if len(cargas) == 1 else None
        if p.contorno.startswith("C ("):
            blocos += [
                Subtitulo("Compressão diagonal na face do pilar, seção C "
                          "(NBR 6118:2023, 19.5.3.1)"),
                Contas((
                    Conta("τ_Rd2", "0,27·α_v·f_cd",
                          f"0,27·{n(c.alpha_v, 3)}·{n(c.fcd * 1000, 0)}",
                          u(p.tau_rd, 0, "kPa")),
                    Conta("τ_Sd", "F_Sd/(u·d)",
                          "" if carga is None else
                          f"{n(carga, 1)}/({n(pilar.perimetro)}·{n(res.d, 3)})",
                          u(p.tau_sd, 0, "kPa"),
                          f"{sinal} τ_Rd2 = {u(p.tau_rd, 0, 'kPa')}", p.ok)))]
        elif p.combinacao == "-":
            blocos += [Subtitulo(
                "Tração diagonal na seção C', a 2d do pilar (19.5.3.2)"
                if p.contorno.startswith("C'") else nome),
                Paragrafo(decimais(_frase(p.observacao)))]
        elif p.contorno.startswith("C'"):
            blocos += [
                Subtitulo("Tração diagonal na seção C', a 2d do pilar "
                          "(NBR 6118:2023, 19.5.3.2)"),
                Contas((
                    Conta("τ_Rd1", "0,13·[1 + √(20/d)]·(100·ρ·f_ck)^{1/3}", "",
                          u(p.tau_rd, 0, "kPa")),
                    Conta("τ_Sd", "F_Sd,ef/(u_1·d) + K·M_Sd/(W_p·d)"
                          if sapata.op.considerar_excentricidade_puncao
                          else "F_Sd,ef/(u_1·d)", "", u(p.tau_sd, 0, "kPa"),
                          f"{sinal} τ_Rd1 = {u(p.tau_rd, 0, 'kPa')}", p.ok))),
                Paragrafo(decimais(_frase(p.observacao)))]
        else:
            direcao = nome.split()[1]
            blocos += [
                Subtitulo(f"Cisalhamento na direção {direcao}, a uma distância d "
                          "do pilar (NBR 6118:2023, 19.4.1)"),
                Contas((
                    Conta("V_Rd1", "0,25·f_ctd·k·(1,2 + 40·ρ_1)·d", "",
                          u(p.tau_rd, 1, "kN/m")),
                    *_pressao_do_corte(p),
                    Conta("V_Sd", *_forca_do_corte(p), u(p.tau_sd, 1, "kN/m"),
                          f"{sinal} V_Rd1 = {u(p.tau_rd, 1, 'kN/m')}", p.ok)))]
    texto = armadura_transversal(res)
    if texto:
        blocos.append(Veredito(texto, all(p.ok for p in res.puncao)))
    return blocos


def _pressao_do_corte(p: VerificacaoPuncao) -> list[Conta]:
    """A pressão que empurra o trecho além da seção, do lado que governa."""
    if p.p_secao is None or p.p_borda is None or p.trecho is None:
        return []
    return [Conta("p_d", "pressão a d da face", "", u(p.p_secao, 1, "kPa")),
            Conta("p_b", "pressão na borda", "", u(p.p_borda, 1, "kPa")),
            Conta("c_d", "da seção até a borda", "", u(p.trecho, 3, "m"))]


def _forca_do_corte(p: VerificacaoPuncao) -> tuple[str, str]:
    """Fórmula e substituição de V_Sd; o trecho sem contato não conta."""
    if p.p_secao is None or p.p_borda is None or p.trecho is None:
        return "", ""
    pd, pb, c = n(p.p_secao, 1), n(p.p_borda, 1), n(p.trecho, 3)
    if min(p.p_secao, p.p_borda) >= 0:
        return "(p_d + p_b)/2·c_d", f"({pd} + {pb})/2·{c}"
    if p.p_borda > 0:
        return "p_b²·c_d/[2·(p_b − p_d)]", f"{pb}²·{c}/[2·({pb} − ({pd}))]"
    return "p_d²·c_d/[2·(p_d − p_b)]", f"{pd}²·{c}/[2·({pd} − ({pb}))]"


def _frase(texto: str) -> str:
    texto = texto.replace(" ; ", "; ").strip()
    return texto[:1].upper() + texto[1:] + ("" if texto.endswith(".") else ".")


def _bielas(sapata: Sapata, res: ResultadoSapata) -> list:
    if not res.bielas:
        return []
    fyd = sapata.aco.fyd / 10
    blocos: list = [Paragrafo(
        "Em sapata rígida a carga do pilar desce por bielas inclinadas até a "
        "reação do solo, e a armadura inferior trabalha como tirante (NBR "
        "6118:2023, 22.6.3).")]
    for b in res.bielas.values():
        blocos += [Subtitulo(f"Direção {b.direcao}"), Contas((
            Conta("T", "R·(x_R − x_p)/z",
                  f"{n(b.R, 1)}·({n(b.x_R, 3)} − {n(b.x_p, 3)})/{n(b.z, 3)}",
                  u(b.T, 1, "kN")),
            Conta("A_s", "T/f_yd", f"{n(b.T, 1)}/{n(fyd)}",
                  u(b.As * 1e4, 2, "cm²")),
            Conta("θ", "arctan[z/(x_R − x_p)]", "", u(b.theta, 1, "°"),
                  f"{'≥' if b.inclinacao_ok else '<'} "
                  f"{u(sapata.op.theta_minimo_biela, 0, '°')}", b.inclinacao_ok)))]
    return [*blocos, Nota(
        "A tensão na biela pela expressão de Blévot é própria de blocos sobre "
        "estacas. Em sapata, o esmagamento do concreto é verificado pela "
        "compressão diagonal, no capítulo de punção.")]


_POR_QUE = {
    "metodo": "governa o método",
    "face": "governa a face do pilar",
    "um_quinto": "governa 1/5 da outra direção"}


def _momento_do_metodo(mb: ResultadoMomentoBastos, direcao: str) -> list[Conta]:
    """REQ-UI-BASTOS-03: método, face e adotado, nesta ordem."""
    m = mb.direcoes[direcao]
    return [
        Conta("M_método", "", "", u(m.M_metodo, 1, "kN·m"),
              EQUACOES_METODO[mb.metodo]),
        Conta("M_face", "", "", u(m.M_padrao, 1, "kN·m"), "critério do software"),
        Conta("M_d", "", "", u(m.M_d, 1, "kN·m"), _POR_QUE[m.governa])]


def _dados_do_metodo(mb: ResultadoMomentoBastos) -> Tabela:
    ms = mb.direcoes.values()
    if mb.metodo == "bastos_ceb70":
        return Tabela(
            "Momento na seção S1",
            ("Direção", "Combinação", "x_S1 [m]", "p_S1 [kPa]", "p_borda [kPa]",
             "Base comprimida"),
            [(m.direcao, m.combinacao, n(m.x_S1, 3), n(m.p_S1, 1), n(m.p_borda, 1),
              u(m.fracao_comprimida * 100, 0, "%")) for m in ms],
            (18, 60, 20, 23, 25, 26))
    return Tabela("Carga uniformizada", ("Direção", "Combinação", "N_eq [kN]",
                                         "p_d [kPa]"),
                  [(m.direcao, m.combinacao, n(m.N_eq, 1), n(m.p_d, 1)) for m in ms],
                  (20, 80, 30, 30))


def _armadura_superior(sapata: Sapata, res: ResultadoSapata) -> list:
    """O que falta calcular quando o pilar não comprime a sapata (REQ-BASE-08)."""
    if not res.pilar_sem_compressao:
        return []
    quais = ("com o pilar tracionado" if _pilar_tracionado(sapata, res)
             else "sem compressão do pilar")
    return [Aviso("Armadura superior", f"A armadura superior, para as combinações "
                  f"{quais}, não foi calculada.")]


def _pilar_tracionado(sapata: Sapata, res: ResultadoSapata) -> bool:
    return any(c.esforcos.N < -1e-6 for c in sapata.combs_elu
               if c.nome in res.pilar_sem_compressao)


def _flexao(sapata: Sapata, res: ResultadoSapata) -> list:
    if not res.armaduras:
        return _armadura_superior(sapata, res)
    c, fyd = sapata.concreto, sapata.aco.fyd / 10
    fator = sapata.op.fator_armadura_minima
    mb = res.momento_bastos
    com_metodo = mb is not None and mb.aplicado
    blocos: list = [Paragrafo(
        "O momento é o maior entre o do método escolhido e o da face do pilar, "
        "piso do software. A armadura é a maior entre a calculada e a mínima (NBR "
        "6118:2023, 17.2.2 e 19.3.3.2)."
        if com_metodo and any(a.modelo == "flexao" for a in res.armaduras) else
        "O momento é calculado na face do pilar, com a reação do solo sobre o "
        "balanço. A armadura é a maior entre a calculada e a mínima (NBR "
        "6118:2023, 17.2.2 e 19.3.3.2)."
        if any(a.modelo == "flexao" for a in res.armaduras) else
        "O momento fletor serve de comparação: a armadura adotada vem do modelo de "
        "bielas e tirantes e não pode ser menor que a mínima (NBR 6118:2023, "
        "22.6.3 e 19.3.3.2)."
        if com_metodo else
        "O momento na face do pilar serve de comparação: a armadura adotada vem do "
        "modelo de bielas e tirantes e não pode ser menor que a mínima (NBR "
        "6118:2023, 22.6.3 e 19.3.3.2)."), *_armadura_superior(sapata, res)]
    if com_metodo:
        blocos += [
            Paragrafo(f"Método do momento: {mb.nome}. Não é exigência da NBR 6118."),
            _dados_do_metodo(mb)]
        if mb.avisos:
            blocos.append(Lista([decimais(t) for t in mb.avisos]))
    elif mb is not None:
        blocos.append(Aviso("Momento fletor", decimais(
            f"{METODO_RECUSADO}. Motivo: {'; '.join(mb.motivos)}.")))
    if comparacao := comparacao_de_momentos(res):
        blocos.append(Lista(comparacao))
    for a in res.armaduras:
        largura = res.b if a.direcao == "X" else res.a
        contas = [
            *(_momento_do_metodo(mb, a.direcao) if com_metodo else
              [Conta("M_d", "", "", u(a.Md, 1, "kN·m"))]),
            Conta("x/d", "", "", n(a.x_d, 3),
                  f"{'≤' if a.dominio_ok else '>'} {n(c.csi_limite)}",
                  a.dominio_ok),
            Conta("A_s", "M_d/[d·(1 − λ·x/(2·d))·f_yd]",
                  f"{n(a.Md, 1)}·100/[{n(a.d_flexao * 100, 1)}·(1 − {n(c.lambda_x, 3)}·"
                  f"{n(a.x_d, 3)}/2)·{n(fyd)}]", u(a.As_flexao * 1e4, 2, "cm²"))]
        if a.modelo == "bielas":
            contas.append(Conta("A_s,bielas", "T/f_yd", "",
                                u(a.As_bielas * 1e4, 2, "cm²")))
        contas += [
            Conta("A_s,mín", "ρ_mín·b_w·h" + ("" if fator == 1 else "·k"),
                  f"{n(c.rho_min_flexao * 100, 3)}/100·{n(largura * 100, 0)}·"
                  f"{n(res.h * 100, 0)}" + ("" if fator == 1 else f"·{n(fator)}"),
                  u(a.As_min * 1e4, 2, "cm²")),
            Conta("A_s,ef", "n·π·Ø²/4",
                  f"{a.n_barras}·π·{n(a.phi_mm / 10, 2)}²/4",
                  u(a.As_efetiva * 1e4, 2, "cm²"),
                  f"{'≥' if a.as_suficiente else '<'} "
                  f"{u(a.As_adot * 1e4, 2, 'cm²')}", a.as_suficiente)]
        blocos += [Subtitulo(f"Direção {a.direcao}"), Contas(contas)]
    situacao = all(a.as_suficiente and a.dominio_ok and a.espacamento_ok
                   for a in res.armaduras)
    return [*blocos, Tabela(
        "Armadura inferior adotada",
        ("Posição", "Direção", "Barras", "Espaçamento", "Reto [m]", "Dobra [cm]",
         "Comprimento [m]", "Peso [kg]"),
        [(f"N{i}", a.direcao, f"{a.n_barras} Ø {n(a.phi_mm, 1)}",
          u(a.espacamento * 100, 1, "cm"), n(a.comprimento_reto),
          n(a.gancho * 100, 0), n(a.comprimento_barra), n(a.peso_total, 1))
         for i, a in enumerate(res.armaduras, start=1)],
        (17, 17, 23, 25, 19, 21, 28, 19), ()),
        Figura("armacao", "Armação inferior e cortes", 104),
        Veredito("As armaduras atendem à área necessária e ao espaçamento."
                 if situacao else
                 "As armaduras não atendem: ver as considerações finais.",
                 situacao)]


def _ancoragem(sapata: Sapata, res: ResultadoSapata) -> list:
    linhas = [(f"N{i}, direção {a.direcao}", f"Ø {n(a.phi_mm, 1)}",
               n(a.lb_necessario * 100, 0), n(a.lb_disponivel * 100, 0),
               SITUACAO[a.ancoragem_ok])
              for i, a in enumerate(res.armaduras, start=1)]
    oks = [a.ancoragem_ok for a in res.armaduras]
    arr = res.ancoragem_arranque
    if arr:
        linhas.append(("Arranques do pilar", f"Ø {n(arr['phi_mm'], 1)}",
                       n(arr["lb_necessario"] * 100, 0),
                       n(arr["disponivel"] * 100, 0), SITUACAO[arr["ok"]]))
        oks.append(arr["ok"])
    if not linhas:
        return []
    alfa = "0,7 (com dobra na ponta)" if sapata.op.ganchos_nas_pontas else "1,0"
    return [
        Paragrafo(
            "O comprimento de ancoragem necessário é l_b,nec = α·l_b·A_s,calc / "
            f"A_s,ef, com α = {alfa} nas barras da sapata, não menor que o mínimo "
            "(NBR 6118:2023, 9.4.2.4 e 9.4.2.5). O disponível é o balanço menos o "
            "cobrimento; para os arranques, a altura da sapata menos o "
            "cobrimento."),
        Tabela("Ancoragem", ("Barra", "Diâmetro [mm]", "Necessário [cm]",
                             "Disponível [cm]", "Situação"), linhas,
               (44, 28, 30, 30, 28)),
        *([Paragrafo("Os arranques foram verificados só à compressão.")]
          if arr and _pilar_tracionado(sapata, res) else []),
        Veredito(("Todas as barras têm o comprimento de ancoragem necessário."
                  if res.armaduras else "Os arranques do pilar têm o comprimento de "
                  "ancoragem necessário. As barras da sapata não foram calculadas.")
                 if all(oks) else "Há barras sem o comprimento de ancoragem "
                 "necessário.", all(oks))]


def _recalques(_sapata: Sapata, res: ResultadoSapata) -> list:
    r = res.recalques
    if r is None:
        return []
    parcelas = parcelas_do_recalque(r)
    blocos: list = [
        Paragrafo(
            f"A pressão líquida na base é de {u(r.q_liquido, 1, 'kPa')}, na combinação "
            "quase permanente. O solo foi dividido em fatias até 2B "
            f"({u(r.profundidade_influencia, 2, 'm')} abaixo da base); o que fica mais "
            "fundo entra em parcelas próprias."),
        Tabela("Recalque por camada",
               ("Camada", "De [m]", "Até [m]", "σ'_v0 [kPa]", "Δσ [kPa]",
                "Recalque [mm]"),
               [(p.camada, n(p.z_topo), n(p.z_base), n(p.sigma_v0, 1),
                 n(p.delta_sigma, 1), n(p.recalque_mm))
                for p in (*r.parcelas, *r.parcelas_profundas)],
               (44, 20, 20, 25, 25, 28)),
        Contas((
            *(Conta(simbolo, nome, "", u(valor, 2, "mm"))
              for nome, simbolo, valor in parcelas),
            Conta("ρ", " + ".join(s for _, s, _ in parcelas),
                  " + ".join(n(v) for *_, v in parcelas),
                  u(r.recalque_total_mm, 2, "mm"),
                  f"{'≤' if r.aprovado else '>'} {u(r.limite_mm, 1, 'mm')}",
                  r.aprovado))),
        *map(Nota, NOTAS_DO_RECALQUE),
    ]
    outros = [u(r.recalque_elastico_global_mm, 1, "mm")
              + " pela solução elástica global"]
    if r.recalque_schmertmann_mm is not None:
        outros.append(f"{u(r.recalque_schmertmann_mm, 1, 'mm')} por Schmertmann")
    blocos.append(Paragrafo("Para comparação, o recalque seria de "
                            + " e de ".join(outros) + "."))
    if r.tempos:
        blocos.append(Tabela(
            "Tempo de adensamento", ("Camada", "50 % [anos]", "90 % [anos]"),
            [(nome, n(t50), n(t90)) for nome, t50, t90 in r.tempos], (50, 30, 30)))
    if r.alertas:
        blocos.append(Lista([decimais(a) for a in r.alertas]))
    return [*blocos, Veredito(
        "O recalque estimado atende ao limite." if r.aprovado else
        "O recalque estimado passa do limite.", r.aprovado)]


def _camadas(sapata: Sapata, res: ResultadoSapata) -> list:
    """Informativo: sem veredito, e fora das verificações e da conclusão."""
    solo = SoloEmBlocos(sapata, res)
    if solo.sem_malha:
        return [Paragrafo(decimais(solo.sem_malha))]
    blocos: list = [
        Paragrafo("Acréscimo de tensão vertical no solo por Boussinesq, integrado "
                  "para pressão linear na base, até a profundidade de duas vezes o "
                  "menor lado da sapata, nas combinações de serviço."),
        Paragrafo(f"{TEXTOS['tensoes']} {TEXTOS['metodo']}")]
    if solo.validas:
        env = solo.envoltoria
        blocos += [
            Tabela("Maior acréscimo de tensão por camada", COLUNAS,
                   linhas_por_camada(env.maximos), (30, 26, 19, 22, 19, 26, 32)),
            Paragrafo(f"{TEXTOS['topo']} "
                      + TEXTOS["envoltoria"].format(n=env.total) + " "
                      + solo.alivio),
            *map(Paragrafo, solo.descoladas)]
    ressalvas = [*solo.fora, *(decimais(t) for t in solo.analise.avisos)]
    if ressalvas:
        blocos.append(Lista(ressalvas))
    return blocos


_CAPITULOS = {"geometria": _geometria, "tensoes": _tensoes,
              "estabilidade": _estabilidade, "puncao": _puncao,
              "bielas": _bielas, "flexao": _flexao, "ancoragem": _ancoragem,
              "recalques": _recalques}


# --------------------------------------------------------------------------- #
#  Considerações finais
# --------------------------------------------------------------------------- #
def _conclusao(sapata: Sapata, res: ResultadoSapata,
               ja_escritos: Collection[str] = ()) -> list:
    """`ja_escritos`: alertas que um capítulo do memorial já trouxe."""
    ok = aprovado(res)
    alertas = [decimais(a) for a in res.alertas if a not in ja_escritos]
    barras = " e ".join(
        f"{a.n_barras} Ø {n(a.phi_mm, 1)} c/ {n(a.espacamento * 100, 0)} cm na "
        f"direção {a.direcao}" for a in res.armaduras)
    blocos: list = [
        Paragrafo(f"A sapata tem {n(res.a)} × {n(res.b)} × {n(res.h)} m"
                  + (f", com aba de {n(res.h0)} m" if res.h0 != res.h else "")
                  + (f", e armadura inferior de {barras}." if barras else ".")),
        tabela_de_utilizacao(sapata, res),
        Veredito("Pelas verificações feitas, a sapata está aprovada." if ok else
                 "A sapata está reprovada: há verificações que não atendem.", ok)]
    if res.reprovacoes:
        blocos += [Subtitulo("Verificações não atendidas"),
                   Lista([decimais(r) for r in res.reprovacoes])]
    if alertas:
        blocos += [Subtitulo("Pontos de atenção e critérios alterados"),
                   Lista(alertas)]
    return [*blocos, Aviso("Limites deste memorial", ESCOPO),
            Paragrafo("A cota de apoio e as condições do solo devem ser "
                      "confirmadas na abertura da cava."),
            *([Subtitulo("Bibliografia"), Paragrafo(BIBLIOGRAFIA_BASTOS)]
              if res.momento_bastos and res.momento_bastos.aplicado else [])]
