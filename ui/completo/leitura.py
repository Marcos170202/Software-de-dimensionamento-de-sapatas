"""
leitura.py
----------
O que a tela, o memorial e a versão web leem de `ResultadoSapata`: o caso mais
desfavorável de cada verificação e a lista de utilizações. São `max`/`min` de
Python sobre o que o núcleo já trouxe pronto; nada é calculado.
"""
from __future__ import annotations

from dataclasses import dataclass

from calc_core.sapata_isolada.sapata import ResultadoSapata, VerificacaoPuncao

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
            grupo, nome, f"{valor:.4g} {unidade}", f"{limite:.4g} {unidade}",
            valor / limite if limite > 0 else None, ok))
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
        "Rigidez", "Classificação", "rígida" if res.rigida else "flexível")]
    flexao = [Linha("Flexão", f"Barras na direção {a.direcao}",
                    f"{a.n_barras} Ø {a.phi_mm:g} c/ {a.espacamento * 100:.0f} cm",
                    ok=a.dominio_ok and a.as_suficiente and a.espacamento_ok)
              for a in res.armaduras]
    recalque = uso.get("Recalque") or [Linha(
        "Recalque", "Total estimado", "não avaliado: sem perfil de camadas ou "
        "verificação desligada")]
    return [*uso.get("Tensão no solo", []), *estabilidade, *rigidez,
            *uso.get("Punção e cisalhamento", []), *flexao,
            *uso.get("Ancoragem das barras", []), *recalque]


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
