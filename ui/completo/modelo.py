"""
modelo.py
---------
Empacota os campos que já saíram de `calc_core.sapata_isolada` no formato de
dicionário que os desenhos (`visual3d.Visualizador3D`, `visual2d.PerfilCortes`)
e o exportador (`pranchas.gerar_memorial_pdf`) esperam.

Nenhuma conta nova é feita aqui: `at`/`bt` (dimensões do topo do tronco)
vêm de `Sapata._geometria_volumes`, a mesma rotina que o núcleo usa
internamente para chegar em `res.volume_concreto`. É a mesma fórmula, só
não exposta por um atributo público em `ResultadoSapata` — chamá-la aqui é
reaproveitar o cálculo do núcleo, não recalcular nada na UI. Os demais
campos são leitura direta de `sapata` e `res`.
"""
from __future__ import annotations

from calc_core.sapata_isolada.sapata import ResultadoSapata, Sapata


def construir_modelo_visual(sapata: Sapata, res: ResultadoSapata,
                            pe_arranque: float | None = None) -> dict:
    """Dicionário de geometria/estratigrafia para os visualizadores e o PDF.
    `pe_arranque` [m] é construtivo: só entra nos desenhos e no memorial."""
    # _geometria_volumes é privada, mas é a própria rotina do núcleo que
    # produziu res.volume_concreto — reaproveitada aqui só para expor "at"/
    # "bt" (dimensões do topo do tronco) aos desenhos.
    geo = sapata._geometria_volumes(res.a, res.b, res.h, res.h0)

    perfil = sapata.solo.perfil
    camadas: list[dict] = []
    if perfil is not None:
        for z_topo, z_base, camada in perfil.limites():
            camadas.append({
                "nome": camada.nome,
                "tipo": camada.tipo.value,
                "z_topo": z_topo,
                "z_base": z_base,
            })

    armaduras = [{"direcao": ar.direcao, "n": ar.n_barras, "phi_mm": ar.phi_mm,
                  "gancho": ar.gancho, "espacamento": ar.espacamento,
                  "reto": ar.comprimento_reto,
                  "comprimento": ar.comprimento_barra, "peso": ar.peso_total}
                 for ar in res.armaduras]

    q_liquido: float | None = None
    if res.recalques is not None:
        q_liquido = res.recalques.q_liquido

    return {
        "a": res.a, "b": res.b, "h": res.h, "h0": res.h0,
        "at": geo["at"], "bt": geo["bt"],
        "ap": sapata.pilar.ap, "bp": sapata.pilar.bp,
        "phi_arranque_mm": sapata.pilar.phi_arranque_mm,
        "pe_arranque": pe_arranque,
        "modelo_reacao": res.modelo_reacao,
        "hf": sapata.solo.hf,
        "cobrimento": sapata.cobrimento,
        "camadas": camadas,
        "nivel_agua": perfil.nivel_agua if perfil is not None else None,
        "armaduras": armaduras,
        "q_liquido": q_liquido,
        # Pressão TOTAL de serviço na base [kPa], já pronta em
        # `ResultadoSapata.q_servico` (a4, commit 783b3c3). Passagem simples,
        # sem cálculo: existe SEMPRE (mesmo com `verificar_recalque=False` ou
        # perfil ausente), ao contrário de `q_liquido` acima, que só existe
        # quando `res.recalques is not None`. É o que `_propagacao_atual`
        # (visual2d.py) passa para `geotecnia.propagacao_em_profundidade`.
        "q_servico": res.q_servico,
        # Objeto `Solo` inteiro (não um número derivado): o corte de
        # espraiamento por camada (`visual2d.PerfilCortes._espraiamento`)
        # chama `geotecnia.propagacao_em_profundidade(solo, ...)` — a UI só
        # repassa a referência, quem calcula é o núcleo.
        "solo": sapata.solo,
    }
