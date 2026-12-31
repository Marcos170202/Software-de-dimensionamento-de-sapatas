"""
leitura.py
----------
O que a tela, o memorial e a versão web leem de `ResultadoSapata`: o caso mais
desfavorável de cada verificação e a lista de utilizações. São `max`/`min` de
Python sobre o que o núcleo já trouxe pronto; nada é calculado.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from calc_core.sapata_isolada.recalques import ResultadoRecalque
from calc_core.sapata_isolada.sapata import ResultadoSapata, VerificacaoPuncao

from .texto_numeros import combinacao, n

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


SEM_EQUILIBRIO = "sem equilíbrio"


def tensao(valor: float, formato: str = ".1f", unidade: str = "") -> str:
    """A tensão pronta para a tela; sem equilíbrio o núcleo devolve infinito."""
    return (f"{valor:{formato}}{unidade}" if math.isfinite(valor)
            else SEM_EQUILIBRIO)


def _pior_tensao(res: ResultadoSapata):
    if not res.tensoes:
        return None
    return max(res.tensoes, key=lambda t: t.sigma_max / max(t.limite, 1e-9))


def _pior_estabilidade(res: ResultadoSapata):
    if not res.estabilidade:
        return None
    total = {t.combinacao: t.N_total for t in res.tensoes}
    # Cargas que arrancam a sapata empatam em zero: vale a de menor força total.
    return min(res.estabilidade, key=lambda e: (
        min(e.fs_deslizamento, e.fs_tombamento_x, e.fs_tombamento_y),
        total.get(e.combinacao, 0.0)))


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
    if res.ancoragem_arranque:
        a = res.ancoragem_arranque
        linhas.append(("Ancoragem das barras", "Arranques do pilar",
                       a["lb_necessario"], a["disponivel"], "m", a["ok"]))
    if res.recalques is not None:
        r = res.recalques
        linhas.append(("Recalque", "Total estimado", r.recalque_total_mm,
                       r.limite_mm, "mm", r.aprovado))
    return linhas


@dataclass(frozen=True)
class Linha:
    """Uma linha do quadro-resumo, com os textos prontos. `uso` é a parte do
    limite que a barra pinta; `None` se a verificação não tem barra."""

    grupo: str
    nome: str
    valor: str
    limite: str = ""
    uso: float | None = None
    ok: bool | None = None


def linhas_do_resumo(res: ResultadoSapata, todas: bool) -> list[Linha]:
    """O quadro inteiro, na ordem em que se confere uma sapata."""
    uso: dict[str, list[Linha]] = {}
    for grupo, nome, valor, limite, unidade, ok in _utilizacao(res, todas):
        # Só escala de desenho: os números e o veredito são os do núcleo.
        uso.setdefault(grupo, []).append(Linha(
            grupo, nome, tensao(valor, ".4g", f" {unidade}"),
            f"{limite:.4g} {unidade}",
            valor / limite if limite > 0 and math.isfinite(valor) else None, ok))
    estabilidade = []
    for e in _escolher(res.estabilidade, _pior_estabilidade(res), todas):
        fs = {"deslizamento": e.fs_deslizamento,
              "tombamento X": e.fs_tombamento_x, "tombamento Y": e.fs_tombamento_y}
        qual = min(fs, key=fs.get)
        texto = "∞" if fs[qual] == float("inf") else f"{fs[qual]:.2f}"
        estabilidade.append(Linha("Estabilidade", e.combinacao if todas
                                  else "Pior combinação", f"FS {texto} ({qual})",
                                  ok=e.ok))
    rigidez = [] if res.classificacao is None else [Linha(
        "Rigidez", "Classificação", "rígida" if res.rigida else "flexível",
        ok=None if res.rigida else False)]
    flexao = [Linha("Flexão", f"Barras na direção {a.direcao}",
                    f"{a.n_barras} Ø {a.phi_mm:g} c/ {a.espacamento * 100:.0f} cm",
                    ok=a.dominio_ok and a.as_suficiente and a.espacamento_ok)
              for a in res.armaduras]
    recalque = uso.get("Recalque") or [Linha(
        "Recalque", "Total estimado", "não avaliado: sem perfil de camadas ou "
        "verificação desligada")]
    linhas = [*cargas_sem_calculo(res), *uso.get("Tensão no solo", []), *estabilidade,
              *rigidez, *uso.get("Punção e cisalhamento", []), *flexao,
              *uso.get("Ancoragem das barras", []), *recalque, *outros_motivos(res)]
    if all(x.ok is not False for x in linhas):
        linhas[:0] = [Linha("Dimensionamento", "Reprovado", r, ok=False)
                      for r in res.reprovacoes]
    return linhas


def cargas_sem_calculo(res: ResultadoSapata) -> list[Linha]:
    """As combinações últimas que o núcleo não calcula: sem estas linhas, o quadro
    sairia todo verde numa sapata reprovada."""
    linhas = []
    if res.tracao_do_pilar:
        linhas.append(Linha("Carga do pilar", res.combinacao_da_tracao,
                            f"traciona a sapata com {res.tracao_do_pilar:.1f} kN",
                            ok=False))
    elif res.pilar_sem_compressao:
        linhas.append(Linha("Carga do pilar", res.pilar_sem_compressao[0],
                            "momento sem compressão", ok=False))
    return linhas + [Linha("Carga do pilar", comb, "cai fora da base", ok=False)
                     for comb in res.sem_equilibrio]


def outros_motivos(res: ResultadoSapata) -> list[Linha]:
    """O que reprova e não tem linha fixa no quadro: só aparece quando reprova."""
    area = res.a * res.b
    apoiadas = [t for t in res.tensoes if t.N_total > 0 and math.isfinite(t.sigma_max)]
    linhas = []
    if media := [t for t in apoiadas if not t.media_ok]:
        t = max(media, key=lambda t: t.sigma_media)
        linhas.append(Linha("Outros motivos", "Tensão média no solo",
                            f"{t.sigma_media:.4g} kPa", f"{t.limite_media:.4g} kPa",
                            ok=False))
    if base := [t for t in apoiadas if not t.area_ok]:
        t = min(base, key=lambda t: t.area_comprimida)
        linhas.append(Linha("Outros motivos", "Base comprimida, mínimo",
                            f"{100 * t.area_comprimida / area:.1f} %",
                            f"{100 * t.area_exigida / area:.1f} %", ok=False))
    if not res.convergiu:
        linhas.append(Linha("Outros motivos", "Dimensionamento automático",
                            "não convergiu", ok=False))
    if res.momento_bastos and not res.momento_bastos.aplicado:
        linhas.append(Linha("Outros motivos", "Método de Bastos", "não se aplica",
                            ok=False))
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


# ------------------------------------------------------------ tabelas prontas
COLUNAS_TENSOES = ("Combinação", "σ máx [kPa]", "σ mín [kPa]", "Limite [kPa]",
                   "Situação")
COLUNAS_ESTABILIDADE = ("Combinação", "Deslizamento", "Tombamento X",
                        "Tombamento Y", "Situação")
COLUNAS_PUNCAO = ("Combinação", "Contorno", "Atuante", "Limite", "Uso",
                  "Situação")
COLUNAS_RECALQUE = ("Camada", "z [m]", "σ'v0", "Δσ", "recalque [mm]")
SEM_RECALQUE = ("Recalque não avaliado: nenhum perfil geotécnico foi informado "
                "(ou a verificação de recalque está desativada nas opções). "
                "Preencha o perfil em camadas na etapa Solo para habilitar esta "
                "análise.")


def tabela_de_tensoes(res: ResultadoSapata, todas: bool) -> list[tuple[str, ...]]:
    return [(t.combinacao, tensao(t.sigma_max), tensao(t.sigma_min),
             f"{t.limite:.0f}", _status(t.ok))
            for t in _escolher(res.tensoes, _pior_tensao(res), todas)]


def tabela_de_estabilidade(res: ResultadoSapata, todas: bool
                           ) -> list[tuple[str, ...]]:
    def fmt(v: float) -> str:
        return "∞" if v == float("inf") else f"{v:.2f}"
    return [(e.combinacao, fmt(e.fs_deslizamento), fmt(e.fs_tombamento_x),
             fmt(e.fs_tombamento_y), _status(e.ok))
            for e in _escolher(res.estabilidade, _pior_estabilidade(res), todas)]


def tabela_de_puncao(res: ResultadoSapata, todas: bool) -> list[tuple[str, ...]]:
    piores = _piores_por_contorno(res)
    return [(p.combinacao, _contorno_curto(p.contorno), f"{p.tau_sd:.1f}",
             f"{p.tau_rd:.1f}", f"{p.aproveitamento:.2f}", _status(p.ok))
            for p in res.puncao
            if todas or p.ok is False or any(p is x for x in piores)]


@dataclass(frozen=True)
class LinhaDeArmadura:
    """`valores` vazio é título de grupo; `ok` só existe nos vereditos."""

    rotulo: str
    valores: tuple[str, ...] = ()
    ok: bool | None = None


GOVERNA = {"metodo": "o método", "face": "a face do pilar",
           "um_quinto": "1/5 da outra direção"}
METODO_RECUSADO = "Calculado na face do pilar: o método escolhido não foi aplicado"
"""REQ-UI-BASTOS-02: texto exato do ruleset."""
NOTA_DO_MAPA = ("O mapa mostra o momento até a face do pilar; o M_d adotado está no "
                "capítulo de flexão.")
NOME_DO_MODELO = {"elastico": "de molas de Winkler", "grelha": "de grelha"}
NOTAS_DO_RECALQUE = (
    ("Recalque no centro da base, como carga flexível. A sapata rígida recalca cerca "
     "de 20 % menos em solo elástico."),
    "Fórmula elástica não normativa; E_s é o módulo de Young do solo.")
"""REQ-UI-BASE-01: textos exatos do ruleset."""


def metodo_do_momento(res: ResultadoSapata) -> str:
    """Que método deu o momento; vazio com o padrão."""
    mb = res.momento_bastos
    if mb is None:
        return ""
    return mb.nome if mb.aplicado else METODO_RECUSADO


def nota_do_mapa(res: ResultadoSapata) -> str:
    mb = res.momento_bastos
    if mb is not None and mb.aplicado:
        return NOTA_DO_MAPA
    # Quem governa é outro modelo, ou a carga na borda limitou o momento da face.
    return NOTA_DO_MAPA if any(
        ar.modelo_do_momento != "rigido" or ar.Md_linear < ar.Md_faixa
        for ar in res.armaduras) else ""


def comparacao_de_momentos(res: ResultadoSapata) -> list[str]:
    """O momento da pressão linear e o do modelo de reação do solo, e qual dos dois
    o núcleo adotou (REQ-UI-BASE-01)."""
    frases = []
    comparadas = [ar for ar in res.armaduras if ar.Md_modelo is not None]
    for ar in comparadas:
        nome, linear, modelo = (NOME_DO_MODELO[ar.modelo_comparado],
                                n(ar.Md_linear, 1), n(ar.Md_modelo, 1))
        frase = (f"Direção {ar.direcao}: a pressão linear dá {linear} kN·m e o modelo "
                 f"{nome}, {modelo}. Foi adotado o maior: o modelo não reduz a "
                 "armadura."
                 if ar.modelo_do_momento == "rigido" else
                 f"Direção {ar.direcao}: o modelo {nome} dá {modelo} kN·m, mais que os "
                 f"{linear} da pressão linear. Foi adotado o maior.")
        frases.append(frase + (" Só comparação: a armadura vem das bielas."
                               if ar.modelo == "bielas" else ""))
    return frases + [
        f"O modelo {NOME_DO_MODELO[m]} foi resolvido só na combinação "
        f"{combinacao(res.combinacao_do_modelo)}."
        for m in dict.fromkeys(ar.modelo_comparado for ar in comparadas)]


def quadro_de_armaduras(res: ResultadoSapata) -> list[LinhaDeArmadura]:
    """As duas direções lado a lado."""
    ars = res.armaduras

    def linha(rotulo: str, valor) -> LinhaDeArmadura:
        return LinhaDeArmadura(rotulo, tuple(map(valor, ars)))

    def veredito(rotulo: str, campo: str) -> LinhaDeArmadura:
        oks = [getattr(ar, campo) for ar in ars]
        return LinhaDeArmadura(rotulo, tuple(map(_status, oks)), all(oks))

    mb = res.momento_bastos
    momento = [linha("Momento de cálculo [kN·m]", lambda ar: f"{ar.Md:.1f}")]
    if mb is not None and mb.aplicado:
        momento = [
            linha("Momento do método [kN·m]",
                  lambda ar: f"{mb.direcoes[ar.direcao].M_metodo:.1f}"),
            linha("Momento na face do pilar [kN·m]",
                  lambda ar: f"{mb.direcoes[ar.direcao].M_padrao:.1f}"),
            *momento,
            linha("Quem governa", lambda ar: GOVERNA[mb.direcoes[ar.direcao].governa])]
        if any(ar.d_flexao < ar.d for ar in ars):
            momento.append(linha("Altura útil na flexão [m]",
                                 lambda ar: f"{ar.d_flexao:.3f}"))
    elif mb is not None:
        momento.append(LinhaDeArmadura(METODO_RECUSADO, ("—",) * len(ars), False))

    return [
        LinhaDeArmadura("Barras"),
        linha("Detalhamento", lambda ar: (
            f"{ar.n_barras} Ø {ar.phi_mm:g} c/ {ar.espacamento*100:.0f} cm"
            + ("  [imposto]" if ar.imposta else ""))),
        linha("Comprimento da barra [m]", lambda ar: f"{ar.comprimento_barra:.2f}"),
        linha("Peso total [kg]", lambda ar: f"{ar.peso_total:.1f}"),
        veredito("Espaçamento", "espacamento_ok"),
        LinhaDeArmadura("Flexão"),
        *momento,
        linha("Altura útil d [m]", lambda ar: f"{ar.d:.3f}"),
        linha("Linha neutra x/d", lambda ar: f"{ar.x_d:.3f}"),
        linha("Modelo adotado",
              lambda ar: "flexão" if ar.modelo == "flexao" else ar.modelo),
        veredito("Domínio (x/d)", "dominio_ok"),
        LinhaDeArmadura("Área de aço"),
        linha("Armadura calculada [cm²]", lambda ar: f"{ar.As_calc*1e4:.2f}"),
        linha("Armadura mínima [cm²]", lambda ar: f"{ar.As_min*1e4:.2f}"),
        linha("Armadura adotada [cm²]", lambda ar: f"{ar.As_adot*1e4:.2f}"),
        linha("Armadura efetiva [cm²]", lambda ar: f"{ar.As_efetiva*1e4:.2f}"),
        veredito("Armadura suficiente", "as_suficiente"),
        LinhaDeArmadura("Ancoragem"),
        linha("Ancoragem necessária [cm]", lambda ar: f"{ar.lb_necessario*100:.0f}"),
        linha("Ancoragem disponível [cm]", lambda ar: f"{ar.lb_disponivel*100:.0f}"),
        veredito("Ancoragem", "ancoragem_ok")]


def parcelas_do_recalque(r: ResultadoRecalque) -> list[tuple[str, str, float]]:
    """(nome, símbolo, valor em mm) das parcelas não nulas."""
    return [p for p in (
        ("Imediato, até 2B", "ρ_im", r.recalque_imediato_mm),
        ("Complemento elástico", "ρ_el", r.recalque_complemento_elastico_mm),
        ("Adensamento, até 2B", "ρ_ad", r.recalque_adensamento_mm),
        ("Adensamento abaixo de 2B", "ρ_ad,p", r.recalque_adensamento_profundo_mm),
        ("Secundário", "ρ_sec", r.recalque_secundario_mm)) if p[2]]


def resumo_do_recalque(res: ResultadoSapata) -> list[tuple[str, str]]:
    r = res.recalques
    return [
        ("Tensão líquida na base [kPa]", f"{r.q_liquido:.1f}"),
        ("Profundidade de influência [m]", f"{r.profundidade_influencia:.2f}"),
        *((f"{nome} [mm]", f"{valor:.2f}")
          for nome, _, valor in parcelas_do_recalque(r)),
        ("TOTAL estimado [mm]",
         f"{r.recalque_total_mm:.2f}  (limite {r.limite_mm:.0f})")]


def tabela_de_recalque(res: ResultadoSapata) -> list[tuple[str, ...]]:
    return [(p.camada, f"{p.z_topo:.2f}–{p.z_base:.2f}", f"{p.sigma_v0:.1f}",
             f"{p.delta_sigma:.1f}", f"{p.recalque_mm:.2f}")
            for p in (*res.recalques.parcelas,
                      *res.recalques.parcelas_profundas)]
