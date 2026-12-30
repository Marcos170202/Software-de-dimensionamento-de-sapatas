"""
conferencia.py
--------------
Limites conhecidos do cálculo, avisados no projeto em que pesam, e a troca do
aço dos arranques. Nenhuma conta é feita aqui: as condições só olham os dados, e
o que muda no resultado vem de outra chamada ao núcleo.

Os avisos vêm da leitura da NBR 6118:2023 (p. 131, 161, 163 e 167) contra
`sapata.py`. Cada um some quando o núcleo for corrigido.
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace

from calc_core.sapata_isolada.materiais import Aco
from calc_core.sapata_isolada.sapata import (
    GeometriaImposta,
    ResultadoSapata,
    Sapata,
)

from .leitura import POR_MOLAS


def aprovado(res: ResultadoSapata) -> bool:
    """`ResultadoSapata.aprovado` não olha a ancoragem dos arranques, que o
    próprio núcleo lista em `reprovacoes` (NBR 6118:2023, 22.6.4.1.2)."""
    return res.aprovado and not res.reprovacoes


def dimensionar(sapata: Sapata, fyk_arranque: float | None = None,
                criterios: Sequence[str] = (),
                pe_arranque: float | None = None) -> ResultadoSapata:
    """O cálculo do núcleo com os avisos da interface no começo dos alertas, de
    onde vão para a tela, o memorial, o PDF e o Excel. `criterios` são os
    textos dos critérios que saíram do padrão."""
    res = sapata.dimensionar()
    limites = [*avisos(sapata, res), *de_montagem(sapata, res, pe_arranque)]
    if fyk_arranque not in (None, sapata.aco.fyk):
        limites.append(trocar_aco_do_arranque(sapata, res, replace(
            sapata.aco, fyk=fyk_arranque, categoria=None)))
    res.alertas[:0] = [*criterios, *limites]
    return res


def avisos(sapata: Sapata, res: ResultadoSapata) -> list[str]:
    textos = []
    concreto, aco = sapata.concreto, sapata.aco
    momento = any(c.esforcos.Mx or c.esforcos.My or c.esforcos.Hx or c.esforcos.Hy
                  for c in sapata.combs_elu)
    corte = any(p.contorno.startswith("cisalhamento") for p in res.puncao)
    if not res.rigida:
        textos.append(
            "A sapata é flexível, e o programa só dá como aprovada a sapata "
            "rígida (NBR 6118:2023, 22.6.1). Use os números para conferência.")
    if res.modelo_reacao in POR_MOLAS:
        textos.append(
            "A flexão usa o momento da reação por molas de Winkler, que pode ser "
            "bem menor que o da pressão linear, contra a segurança. Para ficar com "
            "o maior dos dois, escolha a envoltória em Armaduras.")
    if momento:
        textos.append(
            "Confira à parte: a tensão τ_Sd no contorno C "
            + ("e a força V_Sd do cisalhamento foram calculadas "
               if corte else "foi calculada ")
            + "sem o efeito do momento (NBR 6118:2023, 19.5.2.2 e 19.5.3.1). O "
              "valor real é maior.")
    if (aco.fyk, concreto.gamma_c, aco.gamma_s) != (500.0, 1.4, 1.15):
        textos.append(
            "Confira à parte: a armadura mínima usa a Tabela 17.3 da NBR "
            "6118:2023, que só vale para CA-50, γ_c = 1,4 e γ_s = 1,15. O "
            "programa não a recalcula para os valores escolhidos.")
    if corte and concreto.fck > 60:
        textos.append(
            "Confira à parte: no cisalhamento, τ_Rd deve ficar limitado ao "
            "valor de f_ck = 60 MPa (NBR 6118:2023, 19.4.1), e o programa não "
            "aplica esse limite.")
    return textos


def de_montagem(sapata: Sapata, res: ResultadoSapata,
                pe_arranque: float | None) -> list[str]:
    """O que não cabe no concreto do jeito que foi detalhado."""
    cob = sapata.cobrimento
    textos = [
        f"Direção {ar.direcao}: a dobra de {ar.gancho * 100:.0f} cm não cabe na "
        f"aba de {res.h0 * 100:.0f} cm com o cobrimento. Aumente a aba ou use "
        "bitola menor."
        for ar in res.armaduras if ar.gancho > res.h0 - 2 * cob + 1e-6]
    if pe_arranque and sapata.pilar.ap / 2 + pe_arranque > res.a / 2:
        textos.append(f"O pé de {pe_arranque * 100:g} cm dos arranques passa da "
                      "borda da sapata. Diminua o pé.")
    return textos


def trocar_aco_do_arranque(sapata: Sapata, res: ResultadoSapata,
                           aco: Aco) -> str:
    """Refaz a ancoragem dos arranques com `aco`, verificando no núcleo a mesma
    sapata já dimensionada. Só essa parte de `res` muda."""
    prefixo = "Ancoragem do arranque"
    outra = Sapata(
        sapata.pilar, sapata.solo, sapata.concreto, aco, sapata.combinacoes,
        cobrimento=sapata.cobrimento, opcoes=replace(
            sapata.op, armaduras_impostas={}, verificar_recalque=False,
            modelo_reacao="rigido",
            geometria_imposta=GeometriaImposta(a=res.a, b=res.b, h=res.h,
                                               h0=res.h0))).dimensionar()
    res.ancoragem_arranque = outra.ancoragem_arranque
    res.alertas[:] = [a for a in res.alertas if not a.startswith(prefixo)] + [
        a for a in outra.alertas if a.startswith(prefixo)]
    res.reprovacoes = Sapata._listar_reprovacoes(res)
    return (f"Arranques do pilar em {aco.categoria}; as barras da sapata são em "
            f"{sapata.aco.categoria}.")
