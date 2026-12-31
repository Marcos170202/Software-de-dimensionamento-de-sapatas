"""Ligação pilarete->sapata — emenda por traspasse (9.5.2.x) e junta (21.6).

Ref.: ABNT NBR 6118:2023, item 9.3.2.1 e Tabela 8.2, p. 33 e 29 (f_bd)
[rule: NBR6118-9.4.2.4-lb-basico]

Ref.: ABNT NBR 6118:2023, item 9.4.2.5, p. 38 (ell_b,nec e alpha_ancoragem)
[rule: NBR6118-9.4.2.5-lb-necessario]

Ref.: ABNT NBR 6118:2023, item 9.5.2 (1º parágrafo conforme Em1:2026) e
9.5.2.3, p. 44
[rule: NBR6118-9.5.2.3-traspasse-comprimidas]

Ref.: ABNT NBR 6118:2023, item 9.5.2.1, p. 42-43
[rule: NBR6118-9.5.2.1-emenda-100-por-cento-comprimida]

Ref.: ABNT NBR 6118:2023, itens 9.5.2.4.1 e 9.5.2.4.2, p. 44
[rule: NBR6118-9.5.2.4.2-armadura-transversal-na-emenda]

Ref.: ABNT NBR 6118:2023, item 21.6, p. 181
[rule: NBR6118-21.6-junta-de-concretagem-pilarete-sapata]

[req: REQ-PILARETE-10-emenda-por-traspasse-pilarete-sapata]
[req: REQ-PILARETE-11-junta-de-concretagem-tres-casos-e-duas-recusas]

DUAS GRANDEZAS QUE O CÓDIGO DO MOTOR AMPLO CONFUNDE, e a distinção é a
armadilha desta matéria:

* ``ell_0c`` — EMENDA POR TRASPASSE, acima do topo da sapata, com mínimo
  ``max(0,6·ell_b ; 15 phi ; 200 mm)`` (9.5.2.3);
* ``ell_b,nec`` de ANCORAGEM da espera DENTRO da sapata, com mínimo
  ``max(0,3·ell_b ; 10 phi ; 100 mm)`` (9.4.2.5).

``sapata_isolada/sapata.py::_ancoragem_pilar`` usa hoje
``max(0,6·ell_b ; 10 phi ; 100 mm)``, que é um HÍBRIDO dos dois mínimos e não
corresponde a nenhum dos itens — conservador na primeira parcela, mas sem
rastreabilidade. REQ-PILARETE-10 PROÍBE reusar aquela função, e este módulo
calcula ell_0c do seu próprio jeito, com o ``[rule: ]`` correto. A função de
lá NÃO é chamada nem corrigida aqui (é código do motor amplo, com aprovações
próprias); a pendência está registrada em kb/pendencias.md > V12.

A JUNTA É OUTRA COISA, AINDA: 21.6 trata da INTERFACE entre pilarete e
sapata; §17.4 trata do cortante AO LONGO DA ALTURA do pilarete. Verificar
§17.4 NÃO cobre a junta, e a recusa da junta aderente com H != 0 vale
integralmente mesmo num pilarete que passe folgado no cortante.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from calc_core.estrutural.dominio import (
    DECLARADO_EM_TEXTO,
    ESCOPO_DESTA_VERSAO,
    NAO_DECLARADO_NA_FONTE,
    RecusaForaDeDominio,
    exigir_positivo,
    exigir_um_de,
    numero,
)
from calc_core.sapata_isolada.materiais import (
    Aco,
    Concreto,
    eta2_aderencia,
    eta3_bitola,
)

__all__ = [
    "ALPHA_0T_TODAS_EMENDADAS",
    "ALPHA_ANCORAGEM_BARRA_COMPRIMIDA",
    "COM_EMENDA",
    "JUNTA_COM_ADERENCIA_DECLARADA",
    "JUNTA_SEM_ADERENCIA_ASSEGURADA",
    "MONOLITICO",
    "PHI_MAXIMO_PARA_TRASPASSE_MM",
    "SEM_EMENDA",
    "SITUACOES_DA_BASE",
    "TIPOS_DE_JUNTA",
    "ResultadoJunta",
    "ResultadoTraspasse",
    "area_transversal_da_ancoragem",
    "area_transversal_por_terco_da_emenda",
    "comprimento_de_traspasse",
    "ell_b_basico",
    "ell_b_nec_na_ancoragem",
    "exigencias_de_armadura_transversal_da_emenda",
    "f_bd",
    "numero_de_estribos_no_trecho",
    "verificar_junta",
]

MONOLITICO = "MONOLITICO"
"""Pilarete concretado monoliticamente com a sapata — 21.6 não se aplica."""

JUNTA_COM_ADERENCIA_DECLARADA = "JUNTA_COM_ADERENCIA_DECLARADA"
"""Junta com aderência e rugosidade DECLARADAS pela execução (21.6)."""

JUNTA_SEM_ADERENCIA_ASSEGURADA = "JUNTA_SEM_ADERENCIA_ASSEGURADA"
"""Junta sem aderência assegurada — RECUSA, com ou sem H."""

TIPOS_DE_JUNTA: tuple[str, ...] = (
    MONOLITICO, JUNTA_COM_ADERENCIA_DECLARADA, JUNTA_SEM_ADERENCIA_ASSEGURADA,
)
"""Enumeração FECHADA, sem default (REQ-PILARETE-02-e)."""

ALPHA_ANCORAGEM_BARRA_COMPRIMIDA = 1.0
"""alpha de 9.4.2.5 para barra COMPRIMIDA [adimensional].

Ref.: ABNT NBR 6118:2023, item 9.4.2.5, p. 38
[rule: NBR6118-9.4.2.5-lb-necessario]

Barra comprimida não tem gancho e não tem barra transversal soldada, logo os
outros valores de alpha (0,7 com gancho, 0,7/0,5 com barra soldada) NÃO se
aplicam. Nome COMPLETO ``alpha_ancoragem``: é o quinto ``alpha`` do ruleset e
um símbolo chamado ``alpha`` nu é veto do a6 (REQ-PILARETE-01).
"""

PHI_MAXIMO_PARA_TRASPASSE_MM = 32.0
"""Acima de 32 mm a emenda por traspasse é PROIBIDA (9.5.2, 1º parágrafo)."""

ALPHA_0T_TODAS_EMENDADAS = 2.0
"""α0t da Tabela 9.4 com mais de 50 % das barras emendadas na mesma seção.

Ref.: ABNT NBR 6118:2023, item 9.5.2.2 e Tabela 9.4, p. 44
[rule: NBR6118-9.5.2.2-traspasse-de-barras-tracionadas]
"""

COM_EMENDA = "COM_EMENDA"
"""As barras do pilarete emendam com esperas que saem da sapata."""

SEM_EMENDA = "SEM_EMENDA"
"""As próprias barras do pilarete descem até a sapata."""

SITUACOES_DA_BASE: tuple[str, ...] = (COM_EMENDA, SEM_EMENDA)
"""Valores de ``emenda_na_base`` (REQ-PILARETE-25). Sem o campo: COM_EMENDA."""


def f_bd(*, concreto: Concreto, aco: Aco, phi_mm: float,
         boa_aderencia: bool) -> float:
    """Resistência de aderência de cálculo [MPa].

    Ref.: ABNT NBR 6118:2023, item 9.3.2.1 e Tabela 8.2, p. 33 e 29
    [rule: NBR6118-9.4.2.4-lb-basico]

        f_bd = eta_1·eta_2·eta_3·f_ctd,   f_ctd = f_ctk,inf/gamma_c

    ``eta_2`` é DECLARADO pelo usuário (1,0 boa aderência / 0,7 má,
    REQ-PILARETE-02-g) e NUNCA assumido bom: numa espera de pilarete
    concretada por cima, a situação de aderência é decisão de execução, não de
    software.

    ``eta_1`` sai da Tabela 8.2 por CATEGORIA do aço (``Aco.eta1``, já
    conferido no motor amplo): CA-25 = 1,00, CA-50 = 2,25, CA-60 = 1,00 —
    CA-60 É nervurado e ainda assim tem 1,00, o que um booleano "nervurada"
    erraria do lado inseguro.
    """
    exigir_positivo("phi_mm", phi_mm,
                    fonte="ABNT NBR 6118:2023, 9.3.2.1, p. 33",
                    apoio_no_ruleset="NBR6118-9.4.2.4-lb-basico")
    return (aco.eta1 * eta2_aderencia(boa_aderencia) * eta3_bitola(phi_mm)
            * concreto.fctd)


def ell_b_basico(*, concreto: Concreto, aco: Aco, phi_mm: float,
                 boa_aderencia: bool) -> float:
    """Comprimento de ancoragem básico ell_b [m], com o piso de 25 phi.

    Ref.: ABNT NBR 6118:2023, item 9.4.2.4, p. 37
    [rule: NBR6118-9.4.2.4-lb-basico]

        ell_b = (phi/4)·(f_yd/f_bd) >= 25·phi

    CONTRA-PROVA EXTERNA (tabela consagrada, NÃO fonte do acervo): para
    C25/CA-50 em boa aderência, sem gancho, esta expressão dá
    ell_b/phi = 37,7 contra o valor clássico de 38·phi. É o único ponto desta
    feature com conferência de terceiros, e por isso vira fixture de teste com
    a origem declarada.
    """
    aderencia = f_bd(concreto=concreto, aco=aco, phi_mm=phi_mm,
                     boa_aderencia=boa_aderencia)
    phi_m = phi_mm / 1000.0
    return max(phi_m / 4.0 * (aco.fyd / aderencia), 25.0 * phi_m)


@dataclass(frozen=True)
class ResultadoTraspasse:
    """ell_0c e as parcelas que o produziram, para o memorial.

    Ref.: ABNT NBR 6118:2023, itens 9.4.2.4, 9.4.2.5 e 9.5.2.3, p. 37, 38 e 44
    [rule: NBR6118-9.5.2.3-traspasse-comprimidas]
    """

    phi_mm: float
    f_bd_MPa: float
    ell_b: float
    """Ancoragem básica [m], já com o piso de 25 phi."""
    ell_b_nec: float
    """alpha_ancoragem·ell_b·(A_s,calc/A_s,ef) [m]."""
    ell_0c_minimo: float | None
    """max(0,6·ell_b ; 15·phi ; 200 mm) [m]; ``None`` em barra tracionada."""
    ell_0c: float | None
    """Traspasse da barra COMPRIMIDA [m]; ``None`` em barra tracionada."""
    alpha_ancoragem: float
    boa_aderencia: bool
    fracao_emendada_na_mesma_secao: float
    declaracoes: tuple[str, ...]
    alpha_0t: float | None = None
    """α0t da Tabela 9.4; só em barra tracionada."""
    ell_0t_minimo: float | None = None
    """max(0,3·α0t·ell_b ; 15·phi ; 200 mm) [m]; só em barra tracionada."""
    ell_0t: float | None = None
    """Traspasse da barra TRACIONADA [m]."""

    @property
    def tracionada(self) -> bool:
        """True quando o traspasse é o de 9.5.2.2 (barra tracionada).

        Ref.: ABNT NBR 6118:2023, item 9.5.2.2, p. 44
        [rule: NBR6118-9.5.2.2-traspasse-de-barras-tracionadas]
        """
        return self.ell_0t is not None

    @property
    def ell_0(self) -> float:
        """Comprimento de traspasse adotado [m], comprimida ou tracionada.

        Ref.: ABNT NBR 6118:2023, itens 9.5.2.2 e 9.5.2.3, p. 44
        [rule: NBR6118-9.5.2.2-traspasse-de-barras-tracionadas]
        [rule: NBR6118-9.5.2.3-traspasse-comprimidas]
        """
        adotado = self.ell_0t if self.tracionada else self.ell_0c
        assert adotado is not None
        return adotado


DECLARACAO_ETA_2_DECLARADO = (
    "A situação de aderência (eta_2 = 1,0 boa / 0,7 má, NBR 6118:2023, "
    "9.3.2.1, p. 33) é DECLARADA pelo usuário e não inferida por este "
    "software: numa espera de pilarete concretada por cima ela é decisão de "
    "execução. O valor declarado vai ao memorial junto com o ell_b resultante."
)

DECLARACAO_100_POR_CENTO_EMENDADAS = (
    "A NBR 6118:2023, 9.5.2.1 (p. 43), autoriza emendar TODAS as barras na "
    "mesma seção \"quando se tratar de armadura permanentemente comprimida ou "
    "de distribuição\" — sem a Tabela 9.3 e sem alpha_0t, que valem só para "
    "barras TRACIONADAS. A autorização é uma HIPÓTESE SOBRE O ESFORÇO, não "
    "sobre o elemento: se qualquer combinação tracionar a armadura, ela cai e "
    "passam a valer 9.5.2.2 e a Tabela 9.4."
)

DECLARACAO_TRASPASSE_TRACIONADO = (
    "Barras tratadas como TRACIONADAS na emenda. Todas emendam na mesma "
    "seção: a Tabela 9.3 (NBR 6118:2023, p. 43) permite, com barra de alta "
    "aderência em uma camada, e a Tabela 9.4 (p. 44) dá alpha_0t = 2,0. Barra "
    "e espera encostadas; separadas por mais de 4·phi, soma-se a distância "
    "livre ao comprimento."
)


def comprimento_de_traspasse(
    *,
    concreto: Concreto,
    aco: Aco,
    phi_mm: float,
    boa_aderencia: bool,
    armadura_tracionada_em_alguma_combinacao: bool,
    A_s_calculada: float,
    A_s_efetiva: float,
    fracao_emendada_na_mesma_secao: float = 1.0,
) -> ResultadoTraspasse:
    """Comprimento da emenda pilarete->sapata. RECUSA phi > 32 mm.

    Ref.: ABNT NBR 6118:2023, itens 9.5.2 (Em1:2026), 9.5.2.1, 9.5.2.2,
    9.5.2.3, 9.4.2.4 e 9.4.2.5, p. 42-44 e 37-38
    [rule: NBR6118-9.5.2.3-traspasse-comprimidas]
    [rule: NBR6118-9.5.2.2-traspasse-de-barras-tracionadas]
    [rule: NBR6118-9.5.2.1-emenda-100-por-cento-comprimida]
    [rule: NBR6118-9.4.2.5-lb-necessario]
    [req: REQ-PILARETE-10-emenda-por-traspasse-pilarete-sapata]

        ell_0c = ell_b,nec >= max(0,6·ell_b ; 15·phi ; 200 mm)
        ell_b,nec = alpha_ancoragem·ell_b·(A_s,calc/A_s,ef),  alpha = 1,0

        Barra tracionada: ell_0t = α0t·ell_b,nec
                          >= max(0,3·α0t·ell_b ; 15·phi ; 200 mm),  α0t = 2,0

    DUAS RECUSAS:

    1. ``phi > 32 mm``: o traspasse é PROIBIDO pelo 1º parágrafo de 9.5.2
       (redação da Emenda 1:2026). Solda e luva não estão neste software.
    2. barra tracionada de CA-25 (lisa): a Tabela 9.3 não deixa emendar todas
       na mesma seção.

    "É pilar" não quer dizer "está sempre comprimida": quem diz se há tração é
    a declaração e, com torção, o próprio cálculo (REQ-PILARETE-25, item 2).

    A relação ``A_s,calc/A_s,ef`` entra como a Norma escreve; com armadura
    efetiva igual à calculada ela vale 1,0 e ell_b,nec = ell_b.
    """
    exigir_positivo("A_s_efetiva", A_s_efetiva,
                    fonte="ABNT NBR 6118:2023, 9.4.2.5, p. 38",
                    apoio_no_ruleset="NBR6118-9.4.2.5-lb-necessario")
    exigir_positivo("A_s_calculada", A_s_calculada,
                    fonte="ABNT NBR 6118:2023, 9.4.2.5, p. 38",
                    apoio_no_ruleset="NBR6118-9.4.2.5-lb-necessario")
    if phi_mm > PHI_MAXIMO_PARA_TRASPASSE_MM:
        raise RecusaForaDeDominio(
            parametro="phi_mm",
            valor=phi_mm,
            intervalo=f"<= {numero(PHI_MAXIMO_PARA_TRASPASSE_MM)} mm",
            fonte="ABNT NBR 6118:2023/Em1:2026, 9.5.2, 1º parágrafo, p. 44 — "
                  "emenda por traspasse não é permitida para barras de bitola "
                  "superior a 32 mm",
            forca=DECLARADO_EM_TEXTO,
            apoio_no_ruleset="NBR6118-9.5.2.3-traspasse-comprimidas",
            sugestao=f"Bitola declarada {numero(phi_mm, '.1f')} mm. As alternativas "
                     "(emenda por solda, por luva) não foram extraídas para "
                     "este software: verifique fora dele.",
        )
    tracionada = armadura_tracionada_em_alguma_combinacao
    if tracionada and aco.categoria == "CA-25":
        raise RecusaForaDeDominio(
            parametro="categoria do aço longitudinal",
            valor=aco.categoria,
            intervalo="barra de alta aderência, quando há tração na emenda",
            fonte="ABNT NBR 6118:2023, 9.5.2.1 e Tabela 9.3, p. 43 — barra "
                  "lisa tracionada só pode ter 25 % ou 50 % das emendas na "
                  "mesma seção, e as do pilarete emendam todas juntas",
            forca=DECLARADO_EM_TEXTO,
            apoio_no_ruleset="NBR6118-9.5.2.2-traspasse-de-barras-tracionadas",
            sugestao="Use CA-50 ou barras sem emenda na base.",
        )

    ell_b = ell_b_basico(concreto=concreto, aco=aco, phi_mm=phi_mm,
                         boa_aderencia=boa_aderencia)
    ell_b_nec = (ALPHA_ANCORAGEM_BARRA_COMPRIMIDA * ell_b
                 * (A_s_calculada / A_s_efetiva))
    phi_m = phi_mm / 1000.0
    minimo_comprimida = max(0.6 * ell_b, 15.0 * phi_m, 0.200)
    minimo_tracionada = max(0.3 * ALPHA_0T_TODAS_EMENDADAS * ell_b,
                            15.0 * phi_m, 0.200)
    return ResultadoTraspasse(
        phi_mm=phi_mm,
        f_bd_MPa=f_bd(concreto=concreto, aco=aco, phi_mm=phi_mm,
                      boa_aderencia=boa_aderencia),
        ell_b=ell_b,
        ell_b_nec=ell_b_nec,
        ell_0c_minimo=None if tracionada else minimo_comprimida,
        ell_0c=None if tracionada else max(ell_b_nec, minimo_comprimida),
        alpha_ancoragem=ALPHA_ANCORAGEM_BARRA_COMPRIMIDA,
        boa_aderencia=boa_aderencia,
        fracao_emendada_na_mesma_secao=fracao_emendada_na_mesma_secao,
        declaracoes=(DECLARACAO_ETA_2_DECLARADO,
                     DECLARACAO_TRASPASSE_TRACIONADO if tracionada
                     else DECLARACAO_100_POR_CENTO_EMENDADAS),
        alpha_0t=ALPHA_0T_TODAS_EMENDADAS if tracionada else None,
        ell_0t_minimo=minimo_tracionada if tracionada else None,
        ell_0t=(max(ALPHA_0T_TODAS_EMENDADAS * ell_b_nec, minimo_tracionada)
                if tracionada else None),
    )


def ell_b_nec_na_ancoragem(*, concreto: Concreto, aco: Aco, phi_mm: float,
                           boa_aderencia: bool, A_s_calculada: float,
                           A_s_efetiva: float) -> float:
    """Ancoragem reta necessária da barra [m]: na sapata e no topo do pilarete.

    Ref.: ABNT NBR 6118:2023, item 9.4.2.5, p. 38
    [rule: NBR6118-9.4.2.5-lb-necessario]
    [req: REQ-PILARETE-25-estribos-por-trecho]  (4)

        ell_b,nec = ell_b·A_s,calc/A_s,ef >= max(0,3·ell_b ; 10·phi ; 100 mm)

    Mínimo de ANCORAGEM, que não é o de emenda. RECUSA phi >= 32 mm: ali
    9.4.2.6.2 pede armadura nas duas direções e a conta das tensões de
    fendilhamento, que este software não faz.
    """
    if phi_mm >= PHI_MAXIMO_PARA_TRASPASSE_MM:
        raise RecusaForaDeDominio(
            parametro="phi_longitudinal_mm",
            valor=phi_mm,
            intervalo="< 32 mm",
            fonte="ABNT NBR 6118:2023, 9.4.2.6.2, p. 38 — a ancoragem de "
                  "barra de 32 mm ou mais pede armadura nas duas direções e "
                  "verificação das tensões de fendilhamento",
            forca=ESCOPO_DESTA_VERSAO,
            apoio_no_ruleset="NBR6118-9.4.2.6-armadura-transversal-na-ancoragem",
            sugestao="Use barras mais finas.",
        )
    exigir_positivo("A_s_efetiva", A_s_efetiva,
                    fonte="ABNT NBR 6118:2023, 9.4.2.5, p. 38",
                    apoio_no_ruleset="NBR6118-9.4.2.5-lb-necessario")
    ell_b = ell_b_basico(concreto=concreto, aco=aco, phi_mm=phi_mm,
                         boa_aderencia=boa_aderencia)
    return max(ell_b * A_s_calculada / A_s_efetiva,
               0.3 * ell_b, 10.0 * phi_mm / 1000.0, 0.100)


def numero_de_estribos_no_trecho(comprimento_m: float, s_mm: float) -> int:
    """Estribos contados num trecho: a parte inteira de comprimento/s.

    Ref.: ABNT NBR 6118:2023, itens 9.4.2.6.1 e 9.5.2.4, p. 38 e 44
    [deriv: DER-armadura-transversal-da-emenda-e-da-ancoragem]

    Arredonda para baixo: o estribo da ponta do trecho não conta. A folga de
    1e-9 só evita que 40/10 vire 3 por arredondamento do computador.
    """
    return math.floor(comprimento_m * 1000.0 / s_mm + 1.0e-9)


def area_transversal_por_terco_da_emenda(
    *, area_de_uma_barra: float, f_yd_MPa: float, f_ywd_MPa: float,
) -> float:
    """ΣA_st/2 [m²], por barra emendada, em cada terço extremo da emenda.

    Ref.: ABNT NBR 6118:2023, item 9.5.2.4 e Figura 9.5, p. 44
    [rule: NBR6118-9.5.2.4.2-armadura-transversal-na-emenda]
    [deriv: DER-armadura-transversal-da-emenda-e-da-ancoragem]

        ΣA_st = A_s1·f_yd/f_ywd

    Cada estribo dá UM ramo por barra emendada, não dois.
    """
    return area_de_uma_barra * f_yd_MPa / f_ywd_MPa / 2.0


def area_transversal_da_ancoragem(
    *, area_de_uma_barra: float, f_yd_MPa: float, f_ywd_MPa: float,
) -> float:
    """Área transversal [m²] ao longo da ancoragem: 25 % da força de uma barra.

    Ref.: ABNT NBR 6118:2023, item 9.4.2.6.1, p. 38
    [rule: NBR6118-9.4.2.6-armadura-transversal-na-ancoragem]
    [deriv: DER-armadura-transversal-da-emenda-e-da-ancoragem]
    """
    return 0.25 * area_de_uma_barra * f_yd_MPa / f_ywd_MPa


def exigencias_de_armadura_transversal_da_emenda(
    *, phi_mm: float, ell_0c: float, tracionada: bool = False,
) -> tuple[str, ...]:
    """O TEXTO de 9.5.2.4.1 e 9.5.2.4.2 para o memorial.

    Ref.: ABNT NBR 6118:2023, itens 9.5.2.4.1 e 9.5.2.4.2, p. 44
    [rule: NBR6118-9.5.2.4.2-armadura-transversal-na-emenda]
    [req: REQ-PILARETE-10-emenda-por-traspasse-pilarete-sapata]

    A área e o espaçamento, lidos da Figura 9.5, são conferidos no trecho da
    BASE (:mod:`calc_core.estrutural.pilarete.trechos`). O estribo a 4·phi das
    pontas é só da barra comprimida (9.5.2.4.2). ``ell_0c`` é o comprimento da
    emenda [m], qualquer que seja o caso.
    """
    exigir_positivo("ell_0c", ell_0c,
                    fonte="ABNT NBR 6118:2023, 9.5.2.4.2, p. 44",
                    apoio_no_ruleset="NBR6118-9.5.2.4.2-armadura-transversal-na-emenda")
    quatro_phi_mm = 4.0 * phi_mm
    dez_phi_mm = 10.0 * phi_mm
    dos_4_phi = () if tracionada else (
        (f"NBR 6118:2023, 9.5.2.4.2 (p. 44): pelo menos UMA barra de armadura "
        f"transversal posicionada {numero(quatro_phi_mm, '.0f')} mm (4·phi) ALÉM de cada "
        f"extremidade da emenda, que tem {numero(ell_0c * 1000.0, '.0f')} mm. A de baixo "
        "fica DENTRO da sapata."),)
    return dos_4_phi + (
        ("NBR 6118:2023, 9.5.2.4.1 e Figura 9.5 (p. 44): a armadura transversal "
        "resiste à força de UMA barra emendada, metade em cada um dos terços "
        "extremos, com espaçamento de no máximo 150 mm. Cada estribo conta um "
        "ramo por barra. Por critério do programa, o espaçamento da emenda "
        "vale no comprimento todo."),
        (f"NBR 6118:2023, 9.5.2.4.1 (p. 44): estribos FECHADOS quando a "
        f"distância entre as duas barras mais próximas de duas emendas for "
        f"menor que {numero(dez_phi_mm, '.0f')} mm (10·phi) — no pilarete o estribo já é "
        "fechado por 18.4.3, e o critério fica atendido por construção."),
    )


@dataclass(frozen=True)
class ResultadoJunta:
    """Tipo de junta declarado, H e o que o memorial tem de dizer.

    Ref.: ABNT NBR 6118:2023, item 21.6, p. 181
    [rule: NBR6118-21.6-junta-de-concretagem-pilarete-sapata]
    [req: REQ-PILARETE-11-junta-de-concretagem-tres-casos-e-duas-recusas]
    """

    tipo_de_junta: str
    H_x: float
    H_y: float
    H_resultante_declarada_nao_nula: bool
    declaracoes: tuple[str, ...]


EXIGENCIA_1O_PARAGRAFO_21_6 = (
    "NBR 6118:2023, 21.6, 1º parágrafo (p. 181): o projeto de execução deve "
    "indicar de forma precisa o LOCAL e a CONFIGURAÇÃO da superfície da junta "
    "de concretagem. Esta exigência é do PROJETO DE EXECUÇÃO e não é suprida "
    "por nenhum cálculo deste software."
)

DECLARACAO_JUNTA_ADERENTE = (
    "A aderência e a rugosidade da junta entre pilarete e sapata foram "
    "DECLARADAS ASSEGURADAS pela especificação de execução "
    "(declaração do projetista). Nesse caso a NBR 6118:2023, 21.6 (p. 181), não "
    "exige armadura de costura além da espera já dimensionada por 9.5.2.3, e "
    "é a espera que atravessa a junta."
)


def verificar_junta(*, tipo_de_junta: str | None, H_x: float,
                    H_y: float) -> ResultadoJunta:
    """TRÊS casos, DUAS recusas. O gatilho é ``H != 0`` EXATO, sem tolerância.

    Ref.: ABNT NBR 6118:2023, item 21.6, p. 181
    [rule: NBR6118-21.6-junta-de-concretagem-pilarete-sapata]
    [req: REQ-PILARETE-11-junta-de-concretagem-tres-casos-e-duas-recusas]

    * ``MONOLITICO`` -> segue. Não há junta e 21.6 não se aplica. (Com H != 0
      continuam valendo a rotulagem por FAIXA de 14.4.1 e, na FAIXA A, o ELU
      de força cortante de §17.4 — que é o cortante AO LONGO DA ALTURA, coisa
      DIFERENTE da transferência NA INTERFACE de que trata 21.6.)
    * ``JUNTA_COM_ADERENCIA_DECLARADA`` com ``H == 0`` -> segue, com a
      declaração LITERAL no memorial e a exigência do 1º parágrafo de 21.6.
    * ``JUNTA_COM_ADERENCIA_DECLARADA`` com ``H != 0`` -> **RECUSA**.
    * ``JUNTA_SEM_ADERENCIA_ASSEGURADA`` -> **RECUSA**, com ou sem H.

    DECISÃO HUMANA REGISTRADA (2026-09-03): recusar, e não avisar. A v11
    previa AVISO OBRIGATÓRIO; o usuário decidiu pela recusa, com a razão
    escrita — "mais restritivo, mais seguro", a mesma doutrina de recusar em
    vez de aproximar quando não há fonte no acervo.

    SEM TOLERÂNCIA NUMÉRICA, e a proibição é explícita: o gatilho é H
    DECLARADO diferente de zero. É PROIBIDO criar faixa de "H pequeno", "H
    desprezível" ou fração de N — não há base normativa para o limiar e
    inventá-lo seria exatamente o que a decisão do usuário recusou.
    H = 0,001 kN RECUSA; H = 0,0 segue.

    É PROIBIDO oferecer "prosseguir mesmo assim", caixa de confirmação, aviso
    no memorial em lugar da recusa, ou qualquer cálculo por Eurocódigo, ACI ou
    analogia com cisalhamento-atrito.
    """
    exigir_um_de("tipo_de_junta", tipo_de_junta, TIPOS_DE_JUNTA,
                 fonte="ABNT NBR 6118:2023, 21.6, p. 181",
                 apoio_no_ruleset="NBR6118-21.6-junta-de-concretagem-pilarete-sapata",
                 sugestao="Declare a ligação: o programa não escolhe por você.")
    H_nao_nulo = (H_x != 0.0) or (H_y != 0.0)

    if tipo_de_junta == JUNTA_SEM_ADERENCIA_ASSEGURADA:
        raise RecusaForaDeDominio(
            parametro="tipo_de_junta",
            valor=tipo_de_junta,
            intervalo="ligação monolítica ou junta com aderência "
                      "declarada (esta só com H = 0)",
            fonte="ABNT NBR 6118:2023, 21.6, p. 181 — a junta exige armadura "
                  "de costura e a Norma NÃO fornece modelo de cisalhamento na "
                  "interface (sem coeficiente de atrito, sem coesão, sem "
                  "rugosidade em milímetros, sem taxa mínima)",
            forca=NAO_DECLARADO_NA_FONTE,
            apoio_no_ruleset="NBR6118-21.6-junta-de-concretagem-pilarete-sapata",
            sugestao="A ABNT NBR 9062, que forneceria o modelo de "
                     "cisalhamento-atrito, NÃO ESTÁ NO ACERVO deste software. "
                     "A alternativa é executar a ligação MONOLITICA.",
        )

    if tipo_de_junta == JUNTA_COM_ADERENCIA_DECLARADA and H_nao_nulo:
        raise RecusaForaDeDominio(
            parametro="(tipo_de_junta, H_x, H_y)",
            valor=(tipo_de_junta, H_x, H_y),
            intervalo="H_x = H_y = 0,0 exatamente, quando a junta é declarada "
                      "aderente",
            fonte="ABNT NBR 6118:2023, 21.6, p. 181 — a Norma trata a junta "
                  "APENAS por armadura de costura e NÃO fornece nenhum modelo "
                  "de transferência de CORTANTE na interface: sem coeficiente "
                  "de atrito, sem coesão, sem rugosidade em milímetros, sem "
                  "taxa mínima",
            forca=NAO_DECLARADO_NA_FONTE,
            apoio_no_ruleset="NBR6118-21.6-junta-de-concretagem-pilarete-sapata",
            sugestao=(f"(i) Força horizontal declarada: H_x = {numero(H_x)} kN, "
                      f"H_y = {numero(H_y)} kN. (ii) A junta foi DECLARADA ADERENTE. "
                      "(iii) A NBR 6118:2023, 21.6 (p. 181), não fornece "
                      "modelo de transferência de cortante na interface. "
                      "(iv) A ABNT NBR 9062, que forneceria o modelo de "
                      "cisalhamento-atrito, NÃO ESTÁ NO ACERVO. (v) A "
                      "alternativa é executar a ligação MONOLITICA. NÃO há "
                      "opção de prosseguir mesmo assim, e o gatilho é H != 0 "
                      "exato — não existe faixa de 'H desprezível'. ATENÇÃO: "
                      "verificar §17.4 (cortante ao longo da altura) NÃO cobre "
                      "a junta, que é a interface."),
        )

    declaracoes: tuple[str, ...]
    if tipo_de_junta == MONOLITICO:
        declaracoes = (
            ("Ligação pilarete-sapata declarada MONOLÍTICA: não há junta de "
            "concretagem e a NBR 6118:2023, 21.6 (p. 181), não se aplica. A "
            "espera continua sendo dimensionada por 9.5.2.3 (emenda por "
            "traspasse)."),
        )
    else:
        declaracoes = (DECLARACAO_JUNTA_ADERENTE, EXIGENCIA_1O_PARAGRAFO_21_6)

    return ResultadoJunta(
        tipo_de_junta=str(tipo_de_junta),
        H_x=H_x,
        H_y=H_y,
        H_resultante_declarada_nao_nula=H_nao_nulo,
        declaracoes=declaracoes,
    )
