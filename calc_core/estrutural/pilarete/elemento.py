"""Orquestração do pilarete, veredito por FAIXA e memorial rastreável.

Ref.: ABNT NBR 6118:2023, item 17.2.1, p. 120 (ELU de solicitações normais)
[rule: NBR6118-17.2.1-envoltoria-criterio-de-seguranca]

Ref.: ABNT NBR 6118:2023, item 17.4.2.1, p. 136 (ELU de força cortante)
[rule: NBR6118-17.4.2.1-duas-condicoes-simultaneas-do-ELU-de-cortante]

Ref.: ABNT NBR 6118:2023, item 14.4.1, p. 83 (as duas FAIXAS)
[rule: NBR6118-14.4.1-elemento-linear-classificacao]
[deriv: DER-NBR6118-14.4.1-faixa-B-recusa-do-cortante]

Ref.: ABNT NBR 6118:2023, item 13.2.3 e Tabela 13.1, p. 73 (gamma_n)
[rule: NBR6118-13.2.3-dimensoes-limites-pilarete]

Ref.: ABNT NBR 6118:2023, item 16.3, p. 116 (proibição de carga centrada)
[rule: NBR6118-16.3-proibicao-de-carga-centrada]

[req: REQ-PILARETE-12-memorial-e-o-que-ele-e-obrigado-a-dizer]
[req: REQ-PILARETE-14-proibicao-de-mistura-de-metodo-e-de-majoracao-por-vento]
[req: REQ-PILARETE-15-veredito-de-ELU-de-solicitacoes-normais]
[req: REQ-PILARETE-16-escopo-do-veredito-e-o-cortante-nao-verificado]
[req: REQ-PILARETE-17-guarda-de-elemento-linear-14.4.1]
[req: REQ-PILARETE-20-cruzar-as-outras-tres-declaracoes-redundantes]
[req: REQ-PILARETE-22-torcao]
[req: REQ-PILARETE-23-cortante-com-torcao-e-a-area-do-estribo]
[req: REQ-PILARETE-24-compressao-com-torcao]
[req: REQ-PILARETE-25-estribos-por-trecho]
[req: REQ-PILARETE-27-fendilhamento-no-topo]

ORDEM DAS GUARDAS, E ELA NÃO É NEGOCIÁVEL (REQ-PILARETE-15(1) e -17(5)):

    12.3.3 (j >= 28 dias)  ->  13.2.3 (geometria, gamma_n)  ->  21.6 (junta)
      ->  15.8.1/15.8.2 (pilar curto)  ->  14.4.1 (FAIXA)
      ->  17.2 (N+M)  ->  17.4 (V, só na FAIXA A)  ->  detalhamento

Um V_Rd2 calculado antes de a FAIXA ser conhecida é defeito com veto do a6,
mesmo que o valor nunca chegue à tela.

COM TORÇÃO a ordem dos três últimos muda, e só com ela: 17.4, depois 17.5 e
17.7, e 17.2 por último. A torção toma uma parte da área de cada barra, e a
flexocompressão tem de ser conferida com o que sobra.

O QUE ESTE MÓDULO NÃO PODE DIZER, em nenhuma formulação: "APROVADO", "OK",
"pilarete verificado" ou cor verde de peça inteira. Mesmo na FAIXA A, o que
foi verificado é o ELU de solicitações NORMAIS, o ELU de FORÇA CORTANTE e o
detalhamento — e NÃO o ELS, nem a fadiga, nem a ligação com a sapata além da
emenda por traspasse. O que ficou de fora em cada caso está em
``ResultadoPilarete.nao_verificados``.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from functools import cached_property

from calc_core.estrutural.dominio import (
    DECLARADO_EM_TEXTO,
    DECLARADO_PELO_USUARIO,
    ESCOPO_DESTA_VERSAO,
    RecusaForaDeDominio,
    exigir_declarado,
    exigir_positivo,
    exigir_um_de,
    numero,
    por_extenso,
)
from calc_core.estrutural.materiais_6118 import (
    exigir_classe_normalizada,
    exigir_idade_28_dias,
    gamma_c_com_correcao_12_4_1,
)
from calc_core.estrutural.pilarete import classificacao as classificacao_14_4_1
from calc_core.estrutural.pilarete import cortante as cortante_17_4
from calc_core.estrutural.pilarete import detalhamento as detalhamento_18
from calc_core.estrutural.pilarete import fendilhamento as fendilhamento_21_2
from calc_core.estrutural.pilarete import ligacao as ligacao_9_5_21_6
from calc_core.estrutural.pilarete import torcao as torcao_17_5
from calc_core.estrutural.pilarete import trechos as trechos_do_estribo
from calc_core.estrutural.pilarete.entradas import (
    NormalComGamaF1,
    conferir_normal_com_gama_f_1,
    exigir_barras_possiveis,
    exigir_entradas_possiveis,
)
from calc_core.estrutural.pilarete.esbeltez import (
    FRASE_16_3,
    ResultadoEsbeltez,
    momento_minimo_1a_ordem,
    verificar_pilar_curto,
)
from calc_core.estrutural.pilarete.geometria import (
    ConsistenciaDaArmaduraDeclarada,
    ConsistenciaDeCobrimento,
    ResultadoDimensoesLimites,
    cobrimento_nominal_minimo,
    exigir_armadura_consistente_com_as_barras,
    exigir_cobrimento_consistente_com_as_barras,
    verificar_dimensoes_limites,
)
from calc_core.estrutural.pilarete.posicionamento import (
    ArmaduraPosicionada,
    posicionar,
)
from calc_core.estrutural.pilarete.ramos import (
    ESTRIBO_SIMPLES,
    RamosDoEstribo,
    direcao_com_mais_barras,
    montar_ramos,
)
from calc_core.estrutural.pilarete.secao import (
    ALPHA_INTERACAO_INFORMATIVO,
    BarraLongitudinal,
    ResultadoELUNormal,
    SecaoRetangular,
    verificar_elu_solicitacoes_normais,
)
from calc_core.estrutural.pilarete.verificacoes import (
    Verificacao,
    montar_verificacoes,
)
from calc_core.sapata_isolada.materiais import Aco, Concreto, area_barra

__all__ = [
    "DIGITADAS",
    "DO_PROGRAMA",
    "METODO_DE_SEGURANCA_DO_PILARETE",
    "ORIGENS_DAS_POSICOES",
    "DadosDoPilarete",
    "ResultadoPilarete",
    "exigir_valores_de_calculo",
    "verificar_pilarete",
]

METODO_DE_SEGURANCA_DO_PILARETE = "calculo"
"""Único método de segurança aceito pelo pilarete: valores DE CÁLCULO.

Ref.: ABNT NBR 6118:2023, itens 11.7 e 12.3.3, p. 66 e 70
[req: REQ-PILARETE-14-proibicao-de-mistura-de-metodo-e-de-majoracao-por-vento]

COLISÃO DE MÉTODO DE SEGURANÇA, e esta é a primeira versão em que ela fica
perigosa de verdade, porque passam a coexistir no mesmo software um bloco
``admissivel`` (geotécnico: valores CARACTERÍSTICOS + FS global da NBR 6122,
Tabela 1) e um bloco inteiramente ``calculo`` (pilarete: gamma_f/gamma_m da
NBR 6118). A API do pilarete aceita SOMENTE valores de cálculo, o parâmetro
carrega o metadado do método, e receber valor característico é ERRO
EXPLÍCITO — o software NÃO multiplica por 1,4 sozinho.

É PROIBIDO comparar qualquer grandeza do pilarete com tensão admissível do
solo, e é PROIBIDO alimentar o pilarete com o N usado na verificação
geotécnica de ELS.

E É PROIBIDO MAJORAR RESISTÊNCIA POR VENTO: as regras NBR 6122 §6.3.2
(15 %/30 %) e §6.3.3 (10 %) são EXCLUSIVAS da tensão do SOLO. O vento entra no
pilarete pelos coeficientes de combinação das ações (NBR 8681/NBR 6118 §11) e
só. Uma referência a 6.3.2/6.3.3 em ``calc_core/estrutural/`` é veto do a6.
"""


def exigir_valores_de_calculo(metodo_de_seguranca: str) -> str:
    """Recusa qualquer método que não seja 'calculo'. Não converte nada.

    Ref.: ABNT NBR 6118:2023, item 12.3.3, p. 70
    [rule: NBR6118-12.3.3-12.4.1-valores-de-calculo]
    [req: REQ-PILARETE-14-proibicao-de-mistura-de-metodo-e-de-majoracao-por-vento]

    O metadado viaja com a entrada, como já se faz em REQ-SIGMA-01/02 do motor
    geotécnico. Receber valor característico é ERRO, não conversão automática:
    multiplicar por um gamma_f suposto seria inventar a composição da
    combinação, que este software não conhece.
    """
    if metodo_de_seguranca != METODO_DE_SEGURANCA_DO_PILARETE:
        raise RecusaForaDeDominio(
            parametro="metodo_de_seguranca",
            valor=metodo_de_seguranca,
            intervalo=f"= {por_extenso(METODO_DE_SEGURANCA_DO_PILARETE)}",
            fonte="ABNT NBR 6118:2023, 12.3.3, p. 70 — a verificação de ELU do "
                  "pilarete é feita com valores DE CÁLCULO (ações majoradas por "
                  "gamma_f, resistências divididas por gamma_m)",
            forca=ESCOPO_DESTA_VERSAO,
            apoio_no_ruleset="NBR6118-12.3.3-12.4.1-valores-de-calculo",
            sugestao="É PROIBIDO alimentar o pilarete com o N característico da "
                     "verificação geotécnica de ELS (método 'admissivel' da NBR "
                     "6122, Tabela 1) e é PROIBIDO que este software multiplique "
                     "por 1,4 sozinho. Combine as ações fora e informe N_d, "
                     "M_Sd,x e M_Sd,y de cálculo.",
        )
    return metodo_de_seguranca


DIGITADAS = "DIGITADAS"
DO_PROGRAMA = "DO_PROGRAMA"
ORIGENS_DAS_POSICOES: tuple[str, ...] = (DIGITADAS, DO_PROGRAMA)
"""Posição tirada do cobrimento não o confere de forma independente: por isso o
memorial diz de onde ela veio (REQ-UI-PILARETE-14, item 4)."""

FRASE_POSICOES_DO_PROGRAMA = (
    "Posições das barras escolhidas pelo programa a partir do cobrimento "
    "declarado. Execute conforme as cotas do desenho.")

AVISO_INTERNO_NA_EMENDA = (
    "Na emenda, o estribo interno e a espera da barra vizinha se sobrepõem "
    "{x} mm. Afaste as barras ou use barras sem emenda.")
"""``{x}``: a sobreposição, com 1 casa."""


@dataclass(frozen=True)
class DadosDoPilarete:
    """Entradas do pilarete — todas EXPLÍCITAS, sem default silencioso.

    Ref.: ABNT NBR 6118:2023, itens 12.3.3, 13.2.3, 15.6, 17.4.2 e 21.6
    [req: REQ-PILARETE-02-entradas-explicitas-e-recusa-por-ausencia]
    [req: REQ-PILARETE-18-verificacao-de-forca-cortante]

    Os campos com valor ``None`` NÃO são opcionais no sentido usual: são os
    que dependem de um ramo declarado (``ell_e_declarado`` só existe com
    ``VINCULADO_DOIS_EXTREMOS``; ``theta_biela_graus`` só com ``MODELO_II``) e
    cuja ausência no ramo errado é RECUSA nomeando o campo e o item.

    GUARDA DE UNIDADE NO NOME DO PARÂMETRO, porque a checagem dimensional NÃO
    pega estes erros: ``_m`` para metros, ``_mm`` para milímetros, ``_MPa``
    para megapascal. ``h_secao``/``b_secao``/``ell`` em METROS; diâmetros e
    espaçamentos em MILÍMETROS; forças em kN e momentos em kN·m.

    QUATRO GRANDEZAS FÍSICAS SÃO DECLARADAS DUAS VEZES AQUI, e as quatro são
    CRUZADAS no passo (6-bis) de :func:`verificar_pilarete`
    (REQ-PILARETE-09 e -20): ``cobrimento_declarado_mm`` × as posições das
    barras, ``phi_longitudinal_mm`` × ``BarraLongitudinal.area``,
    ``numero_de_barras`` × ``len(barras)`` e ``espacamento_entre_eixos_mm`` ×
    as posições. Divergência entre dois canais da MESMA grandeza é RECUSA
    citando os dois valores — nenhuma checagem dimensional a pegaria (área é
    m² nas duas leituras, contagem é adimensional nas duas), e cada uma delas
    já foi medida virando um veredito para ATENDIDO do lado INSEGURO.
    """

    # --- geometria e vinculação (13.2.3, 15.6, 15.8.2) --------------------
    h_secao: float
    b_secao: float
    ell: float
    vinculacao: str
    secao_constante: bool | None
    armadura_constante: bool | None

    # --- materiais (8.2.10.1, 8.3.5, 12.3.1, 12.4.1) ----------------------
    f_ck_MPa: float
    gamma_c_base: float
    condicoes_desfavoraveis_de_execucao: bool | None
    f_yk_longitudinal_MPa: float
    f_yk_estribo_MPa: float
    gamma_s: float
    idade_maior_ou_igual_28_dias: bool | None

    # --- durabilidade e detalhamento (Tab. 7.2, 18.4.2, 18.4.3) -----------
    classe_de_agressividade: str
    d_agregado_mm: float
    cobrimento_declarado_mm: float
    phi_longitudinal_mm: float
    numero_de_barras: int
    espacamento_entre_eixos_mm: float
    phi_t_mm: float
    s_estribo_mm: float
    barras: tuple[BarraLongitudinal, ...]

    # --- solicitações DE CÁLCULO (REQ-PILARETE-14) ------------------------
    N_d: float
    M_Sd_x: float
    M_Sd_y: float
    H_x: float
    H_y: float
    metodo_de_seguranca: str = METODO_DE_SEGURANCA_DO_PILARETE

    # --- ligação com a sapata (9.5.2.x, 21.6) -----------------------------
    tipo_de_junta: str | None = None
    boa_aderencia: bool | None = None
    armadura_tracionada_em_alguma_combinacao: bool | None = None
    A_s_calculada: float | None = None

    # --- cortante (17.4), só usados na FAIXA A -----------------------------
    modelo_de_calculo: str | None = None
    theta_biela_graus: float | None = None
    alpha_estribo_graus: float | None = None
    A_sw_por_s: float | None = None
    """Só para conferência [m²/m]: a conta usa o estribo declarado, e valor que
    difira dele em mais de 1 % é RECUSA (REQ-PILARETE-23, item 6)."""
    N_gamma_f_1: float | None = None
    normal_de_compressao_em_todas_as_combinacoes: bool = False

    # --- ramo VINCULADO_DOIS_EXTREMOS (15.6) -------------------------------
    ell_e_declarado: float | None = None
    ell_0: float | None = None
    """Distância livre de 15.6 [m]. NÃO é o comprimento da emenda."""

    # --- estribos, torção, base e topo (REQ-PILARETE-22 a 27) ---------------
    numero_de_ramos: int | None = None
    """2: estribo simples; 4: duplo, com um interno fechado. Sem valor: 2."""
    T_d: float | None = None
    """Torção de cálculo [kN·m]. ``None``: não informada; 0: não há torção."""
    aceite_compressao_com_torcao: str = ""
    """Motivo escrito pelo engenheiro para aceitar sigma_1 entre f_cd2 e f_cd1."""
    emenda_na_base: str = ligacao_9_5_21_6.COM_EMENDA
    s_estribo_base_mm: float | None = None
    """Espaçamento no trecho da emenda [mm]. Sem valor: ``s_estribo_mm``."""
    s_estribo_topo_mm: float | None = None
    """Espaçamento no trecho do topo [mm]. Sem valor: ``s_estribo_mm``."""
    tipo_de_topo: str = fendilhamento_21_2.TOPO_NAO_INFORMADO
    F_fend_x_d: float | None = None
    """Tração de fendilhamento na direção de h [kN, de cálculo]."""
    F_fend_y_d: float | None = None
    """Tração de fendilhamento na direção de b [kN, de cálculo]."""
    h_fend: float | None = None
    """Altura do trecho de fendilhamento, a partir do topo [m]."""
    fonte_fend: str | None = None

    # --- de onde vieram as posições das barras (REQ-UI-PILARETE-14, 4) ------
    origem_das_posicoes: str = DIGITADAS
    """Livro e página, ou o modelo do engenheiro."""


@dataclass(frozen=True)
class ResultadoPilarete:
    """Tudo que o memorial de REQ-PILARETE-12 é obrigado a dizer.

    Ref.: ABNT NBR 6118:2023, itens 17.2.1, 17.4.2.1 e 14.4.1, p. 120, 136 e 83
    [req: REQ-PILARETE-12-memorial-e-o-que-ele-e-obrigado-a-dizer]
    [req: REQ-PILARETE-16-escopo-do-veredito-e-o-cortante-nao-verificado]
    """

    faixa: str
    """Um de :data:`~calc_core.estrutural.pilarete.classificacao.FAIXAS`.

    CAMPO PRÓPRIO, não texto: um consumidor programático tem de distinguir as
    duas faixas sem interpretar string (REQ-PILARETE-16-i).
    """
    classificacao: classificacao_14_4_1.ResultadoClassificacao
    dimensoes: ResultadoDimensoesLimites
    esbeltez: ResultadoEsbeltez
    junta: ligacao_9_5_21_6.ResultadoJunta
    traspasse: ligacao_9_5_21_6.ResultadoTraspasse | None
    """``None`` quando as barras descem inteiras até a sapata (SEM_EMENDA)."""
    exigencias_da_emenda: tuple[str, ...]
    elu_normal: ResultadoELUNormal
    elu_cortante: cortante_17_4.ResultadoCortante | None
    """``None`` na FAIXA B — e ali §17.4 foi RECUSADO, não "não aplicável"."""
    armadura_longitudinal: detalhamento_18.ResultadoArmaduraLongitudinal
    estribos: detalhamento_18.ResultadoEstribos
    cobrimento_minimo_mm: float
    cobrimento_declarado_mm: float
    atende_cobrimento: bool
    consistencia_de_cobrimento: ConsistenciaDeCobrimento
    """Cruzamento cobrimento DECLARADO × IMPLÍCITO nas posições das barras.

    Ref.: ABNT NBR 6118:2023, item 7.4.7.5 e Tabela 7.2, nota (d), p. 20
    [rule: NBR6118-Tab7.2-nota-d-cobrimento-pilarete]
    [req: REQ-PILARETE-09-cobrimento-proprio-e-a-incompatibilidade-com-Sapata]

    Se este campo existe, o cruzamento PASSOU — ele é feito por
    :func:`~calc_core.estrutural.pilarete.geometria.exigir_cobrimento_consistente_com_as_barras`
    ANTES de §17.2 e de §17.4, e o caso inconsistente RECUSA em vez de chegar
    até aqui. Guardá-lo no resultado é o que põe os três números no memorial:
    um cruzamento que não aparece no memorial é indistinguível de um
    cruzamento que não existe.
    """
    consistencia_da_armadura: ConsistenciaDaArmaduraDeclarada
    """Cruzamento dos OUTROS TRÊS pares redundantes da armadura declarada.

    Ref.: ABNT NBR 6118:2023, itens 18.4.2.1 e 18.4.2.2, p. 153
    [rule: NBR6118-18.4.2-armaduras-longitudinais-pilarete]
    [req: REQ-PILARETE-20-cruzar-as-outras-tres-declaracoes-redundantes]

    ``phi_longitudinal_mm`` × as áreas das barras, ``numero_de_barras`` ×
    ``len(barras)`` e ``espacamento_entre_eixos_mm`` × as posições. Como no
    campo acima: se este campo existe, os três cruzamentos PASSARAM — quem
    RECUSA é
    :func:`~calc_core.estrutural.pilarete.geometria.exigir_armadura_consistente_com_as_barras`,
    no mesmo passo (6-bis), ANTES de §17.2 e de §17.4.
    """
    gamma_c_usado: float
    gamma_s_usado: float
    correcao_12_4_1_aplicada: bool
    gamma_n: float
    gamma_n_aplicado: bool
    N_d_majorado: float
    M_Sd_x_majorado: float
    M_Sd_y_majorado: float
    H_x_majorado: float
    """Força horizontal no plano de h, já com gamma_n [kN]."""
    H_y_majorado: float
    """Força horizontal no plano de b, já com gamma_n [kN]."""
    M_1d_min_xx: float
    M_1d_min_yy: float
    M_Sd_max_x: float
    """max(|M_Sd,x|, M_1d,mín,xx) — o de CÁLCULO usado no veredito [kN·m]."""
    M_Sd_max_y: float
    ell: float
    """Altura do pilarete [m]."""
    numero_de_ramos: int
    A_sw_por_s: float
    """n·A_phi_t/s do estribo do meio [m²/m], calculado do estribo declarado."""
    situacao_da_torcao: str
    """Uma das constantes ``TORCAO_*`` de :mod:`...pilarete.torcao`."""
    T_d_majorado: float | None
    """Torção informada, já com gamma_n [kN·m]."""
    torcao: torcao_17_5.ResultadoTorcao | None
    """Só quando ``situacao_da_torcao`` é VERIFICADA."""
    emenda_na_base: str
    ell_b_nec_na_sapata: float
    """Ancoragem reta que a barra (ou a espera) precisa na sapata [m]."""
    exigencias_dos_estribos: trechos_do_estribo.ExigenciasDaSecao
    trechos: tuple[trechos_do_estribo.TrechoDeEstribos, ...]
    grampos: tuple[detalhamento_18.Grampo, ...]
    cantos_sem_barra: int
    """Cantos do estribo sem barra longitudinal; 0 atende (18.4.2.2)."""
    fendilhamento: fendilhamento_21_2.ResultadoFendilhamento
    armadura_posicionada: ArmaduraPosicionada
    ramos: RamosDoEstribo
    origem_das_posicoes: str
    normal_com_gama_f_1: NormalComGamaF1
    avisos: tuple[str, ...]
    """O que não reprova e o engenheiro precisa ler."""
    hipoteses_declaradas: tuple[str, ...] = field(default_factory=tuple)

    @property
    def atendido(self) -> bool:
        """Conjunção do que foi verificado na FAIXA correspondente.

        Ref.: ABNT NBR 6118:2023, itens 17.2.1 e 17.4.2.1, p. 120 e 136
        [rule: NBR6118-17.2.1-envoltoria-criterio-de-seguranca]
        [rule: NBR6118-17.4.2.1-duas-condicoes-simultaneas-do-ELU-de-cortante]
        [req: REQ-PILARETE-16-escopo-do-veredito-e-o-cortante-nao-verificado]

        FAIXA A: §17.2 **e** §17.4 **e** detalhamento — e §17.5 com §17.7,
        quando há torção.
        FAIXA B: §17.2 **e** detalhamento — o cortante e a torção NÃO entram
        porque NÃO FORAM VERIFICADOS, e é PROIBIDO tratá-los como atendidos
        por omissão.
        """
        return not self.exigencias_nao_atendidas

    @property
    def cabe_a_emenda(self) -> bool:
        """True quando a emenda cabe na altura do pilarete, ou não há emenda.

        Ref.: ABNT NBR 6118:2023, itens 9.5.2.2 e 9.5.2.3, p. 44
        [rule: NBR6118-9.5.2.2-traspasse-de-barras-tracionadas]
        [rule: NBR6118-9.5.2.3-traspasse-comprimidas]
        [req: REQ-PILARETE-25-estribos-por-trecho]  (3)
        """
        return self.traspasse is None or self.traspasse.ell_0 <= self.ell

    @property
    def exigencias_nao_atendidas(self) -> tuple[str, ...]:
        """Nome de cada verificação que não passou; vazia quando tudo atende.

        Ref.: ABNT NBR 6118:2023, itens 17.2.1, 17.4.2.1, 17.5, 17.7 e 18.4
        [rule: NBR6118-17.2.1-envoltoria-criterio-de-seguranca]
        [rule: NBR6118-17.4.2.1-duas-condicoes-simultaneas-do-ELU-de-cortante]
        [req: REQ-PILARETE-16-escopo-do-veredito-e-o-cortante-nao-verificado]
        [req: REQ-PILARETE-26-escolha-das-barras-e-dos-estribos]
        """
        return tuple(dict.fromkeys(
            linha.nome for linha in self.verificacoes if not linha.atende))

    @cached_property
    def verificacoes(self) -> tuple[Verificacao, ...]:
        """Uma linha por conferência, com as que não atendem primeiro.

        Ref.: ABNT NBR 6118:2023, itens 17.2 a 17.7, 18.2 a 18.4 e 21.2.1
        [rule: NBR6118-17.2.1-envoltoria-criterio-de-seguranca]
        [req: REQ-UI-PILARETE-14-modulo-paginas-e-o-que-fica-a-vista]  (3)
        """
        return montar_verificacoes(self)

    @property
    def aproveitamento_das_barras(self) -> tuple[tuple[str, float], ...]:
        """(verificação, pedido/disponível) da armadura longitudinal e da seção.

        Ref.: ABNT NBR 6118:2023, itens 17.2.1, 17.3.5.3, 17.7.2.2 e 18.4.2
        [rule: NBR6118-17.2.1-envoltoria-criterio-de-seguranca]
        [rule: NBR6118-17.3.5.3-armaduras-limite-pilarete]
        [req: REQ-PILARETE-26-escolha-das-barras-e-dos-estribos]

        Do maior para o menor: o primeiro é o que manda na escolha das barras.
        O dos estribos está em ``trecho(...).governante``.
        """
        return tuple(sorted(
            ((linha.nome, linha.razao) for linha in self.verificacoes
             if linha.das_barras), key=lambda par: -par[1]))

    @property
    def nao_verificados(self) -> tuple[str, ...]:
        """O que esta verificação deixou de fora, para sair ao lado do veredito.

        Ref.: ABNT NBR 6118:2023, itens 14.4.1, 17.5 e 21.2.1
        [rule: NBR6118-14.4.1-elemento-linear-classificacao]
        [req: REQ-PILARETE-16-escopo-do-veredito-e-o-cortante-nao-verificado]
        [req: REQ-PILARETE-27-fendilhamento-no-topo]  (5)
        """
        fora = ["o ELS (fissuração, deformação)", "a fadiga"]
        if self.elu_cortante is None:
            fora.append("a força cortante")
        if self.situacao_da_torcao in (torcao_17_5.TORCAO_NAO_INFORMADA,
                                       torcao_17_5.TORCAO_RECUSADA):
            fora.append("a torção (NBR 6118:2023, §17.5)")
        if (self.fendilhamento.situacao
                == fendilhamento_21_2.FENDILHAMENTO_NAO_VERIFICADO):
            fora.append("o fendilhamento no topo")
        if self.fendilhamento.tipo_de_topo == fendilhamento_21_2.TOPO_PLACA_METALICA:
            fora.append("os chumbadores, a borda e a pressão sob a placa")
        fora.append("a ligação com a sapata além da emenda por traspasse")
        return tuple(fora)

    def trecho(self, nome: str) -> trechos_do_estribo.TrechoDeEstribos | None:
        """O trecho ``BASE``, ``CORRENTE`` ou ``TOPO``; ``None`` se não existe.

        Ref.: ABNT NBR 6118:2023, item 18.4.3, p. 153
        [rule: NBR6118-18.4.3-armaduras-transversais-pilarete]
        [req: REQ-PILARETE-25-estribos-por-trecho]
        """
        return next((t for t in self.trechos if t.nome == nome), None)

    @property
    def nome_do_veredito(self) -> str:
        """Nome EXATO do veredito, e ele DEPENDE DA FAIXA.

        Ref.: ABNT NBR 6118:2023, itens 17.2.1 e 17.4.2.1, p. 120 e 136
        [rule: NBR6118-14.4.1-elemento-linear-classificacao]
        [deriv: DER-NBR6118-14.4.1-faixa-B-recusa-do-cortante]
        [req: REQ-PILARETE-16-escopo-do-veredito-e-o-cortante-nao-verificado]

        FAIXA A: "ELU de solicitações NORMAIS (NBR 6118:2023, 17.2.1) e ELU de
        FORÇA CORTANTE (NBR 6118:2023, 17.4.2.1): ATENDIDO / NÃO ATENDIDO".
        FAIXA B: "ELU de solicitações NORMAIS (NBR 6118:2023, 17.2.1):
        ATENDIDO / NÃO ATENDIDO".
        Com torção verificada, o nome é o de REQ-PILARETE-22.

        CONTINUA PROIBIDO "APROVADO", "OK", "pilarete verificado" ou qualquer
        formulação que um leitor apressado leia como aprovação do ELEMENTO.
        """
        estado = "ATENDIDO" if self.atendido else "NÃO ATENDIDO"
        if self.torcao is not None:
            return ("ELU de solicitações NORMAIS (NBR 6118:2023, 17.2.1), de "
                    "FORÇA CORTANTE (NBR 6118:2023, 17.4.2.1) e de TORÇÃO (NBR "
                    f"6118:2023, 17.5 e 17.7): {estado}")
        if self.faixa == classificacao_14_4_1.FAIXA_A_ELEMENTO_LINEAR:
            return ("ELU de solicitações NORMAIS (NBR 6118:2023, 17.2.1) e ELU "
                    f"de FORÇA CORTANTE (NBR 6118:2023, 17.4.2.1): {estado}")
        return f"ELU de solicitações NORMAIS (NBR 6118:2023, 17.2.1): {estado}"

    def memorial(self) -> tuple[str, ...]:
        """Linhas do memorial, na ordem das alíneas de REQ-PILARETE-12.

        Ref.: ABNT NBR 6118:2023, itens 11.3.3.4.3, 12.4.1, 13.2.3, 14.4.1,
        15.8.2, 16.3, 17.2.1, 17.2.5, 17.4.2.1 e 21.6
        [rule: NBR6118-16.3-proibicao-de-carga-centrada]
        [rule: NBR6118-11.3.3.4.3-fig11.3-envoltoria-minima-1a-ordem]
        [req: REQ-PILARETE-12-memorial-e-o-que-ele-e-obrigado-a-dizer]

        Cada linha carrega item normativo e página — é isso que torna o
        memorial auditável sem o código ao lado. As alíneas cobertas: (a) itens
        com página; (b) M_1d,mín e a frase de 16.3; (c) lambda/lambda_1/i/ell_e
        por direção; (d) N_Rd0 e nu rotulados INFORMATIVOS; (e) gamma_c,
        gamma_s e a correção de 12.4.1; (f) junta, H e a declaração; (g)
        hipóteses; (h) a (k) os momentos resistentes, domínios e índices; (m) a
        razão de 14.4.1 e a FAIXA; (n) a (r) o cortante na FAIXA A; (s) as duas
        frases na FAIXA B.
        """
        linhas: list[str] = [self.nome_do_veredito]

        # (m) — a razão de 14.4.1 vai ao memorial nas DUAS faixas, com número.
        linhas.append(
            "NBR 6118:2023, 14.4.1 (p. 83): razão comprimento/maior dimensão "
            f"da seção = {numero(self.classificacao.razao_14_4_1, '.4f')} contra o limite "
            f"de {numero(classificacao_14_4_1.LIMITE_14_4_1, '.1f')} -> {por_extenso(self.faixa)}. "
            "ATENÇÃO: esta verificação é INDEPENDENTE de lambda < lambda_1 "
            "(15.8.2) — uma decide a CLASSE do elemento, a outra a dispensa "
            "dos efeitos locais de 2ª ordem.")

        # (b) — M_1d,mín nas duas direções e a proibição de carga centrada.
        linhas.append(
            "NBR 6118:2023, 11.3.3.4.3 (p. 60) e Figura 11.3 (p. 61): "
            f"M_1d,mín,xx = {numero(self.M_1d_min_xx, '.4f')} kN·m (usa h) e "
            f"M_1d,mín,yy = {numero(self.M_1d_min_yy, '.4f')} kN·m (usa b).")
        linhas.append(FRASE_16_3)

        # (c) — esbeltez por direção, com a vinculação declarada.
        linhas.append(
            f"NBR 6118:2023, 15.8.2 (p. 107-108): vinculação declarada "
            f"{por_extenso(self.esbeltez.vinculacao)}, ell = {numero(self.esbeltez.ell, '.4f')} m, "
            f"ell_e = {numero(self.esbeltez.ell_e, '.4f')} m, "
            f"alpha_b = {numero(self.esbeltez.alpha_b, '.2f')}. "
            + self.esbeltez.justificativa_elemento_isolado)
        for direcao in self.esbeltez.direcoes:
            linhas.append(
                f"  direção {direcao.direcao}: i = {numero(direcao.i_raio_de_giracao, '.5f')} m, "
                f"lambda = {numero(direcao.lambda_esbeltez, '.4f')} < "
                f"lambda_1 = {numero(direcao.lambda_1, '.4f')} "
                f"(e_1 = {numero(direcao.e_1, '.5f')} m) — pilar curto por 15.8.2.")

        # (e) — coeficientes de ponderação efetivamente usados.
        linhas.append(
            f"NBR 6118:2023, Tabela 12.1 e 12.4.1 (p. 71): gamma_c = "
            f"{numero(self.gamma_c_usado, '.4f')} (correção × 1,1 de 12.4.1 "
            f"{'APLICADA' if self.correcao_12_4_1_aplicada else 'não aplicada'}), "
            f"gamma_s = {numero(self.gamma_s_usado, '.4f')}.")

        # 13.2.3 — gamma_n, com o valor, quando aplicado.
        if self.gamma_n_aplicado:
            linhas.append(
                "NBR 6118:2023, 13.2.3 e Tabela 13.1 (p. 73): menor dimensão "
                f"{numero(self.dimensoes.b_min_cm, '.2f')} cm na faixa 14 a 19 cm — "
                f"gamma_n = 1,95 − 0,05·b = {numero(self.gamma_n, '.4f')} APLICADO aos "
                f"esforços de cálculo (N_d = {numero(self.N_d_majorado, '.2f')} kN, "
                f"M_Sd,x = {numero(self.M_Sd_x_majorado, '.2f')} kN·m, "
                f"M_Sd,y = {numero(self.M_Sd_y_majorado, '.2f')} kN·m, "
                f"H_x = {numero(self.H_x_majorado, '.2f')} kN, "
                f"H_y = {numero(self.H_y_majorado, '.2f')} kN"
                + ("" if self.T_d_majorado is None else
                   f", T = {numero(self.T_d_majorado, '.2f')} kN·m") + ").")
        else:
            linhas.append(
                "NBR 6118:2023, 13.2.3 e Tabela 13.1 (p. 73): menor dimensão "
                f"{numero(self.dimensoes.b_min_cm, '.2f')} cm >= 19 cm, área "
                f"{numero(self.dimensoes.area_cm2, '.2f')} cm² >= 360 cm² — gamma_n = 1,00 "
                "(não há majoração adicional).")

        # (d) e (h) a (k) — ELU de solicitações normais.
        linhas.append(
            f"NBR 6118:2023, 17.2.2-g) e Figura 17.1 (p. 122): N_Rd0 = "
            f"{numero(self.elu_normal.N_Rd0_informativo, '.2f')} kN e nu = N_d/N_Rd0 = "
            f"{numero(self.elu_normal.nu_informativo, '.4f')} — INFORMATIVOS. N_Rd0 é "
            "condição NECESSÁRIA e NÃO SUFICIENTE: ultrapassá-lo reprova, "
            "atendê-lo NÃO aprova.")
        for resultado in (self.elu_normal.resultado_xx,
                          self.elu_normal.resultado_yy):
            linhas.append(
                f"NBR 6118:2023, 17.2.2 (p. 120-122): M_Rd,{resultado.plano} = "
                f"{numero(resultado.M_Rd_normal, '.4f')} kN·m para N_Sd = "
                f"{numero(resultado.N_Sd, '.2f')} kN, com x = "
                f"{numero(resultado.x_linha_neutra, '.5f')} m, polo {resultado.polo}, "
                f"{resultado.dominio}.")
        linhas.append(
            "NBR 6118:2023, 17.2.1 e 17.2.5 (p. 120 e 125): índice do par "
            "solicitante REAL I_A = |M_Sd,x|/M_Rd,xx + |M_Sd,y|/M_Rd,yy = "
            f"{numero(self.elu_normal.indice_A_par_solicitante, '.4f')} "
            f"(alpha = {numero(self.elu_normal.alpha_interacao_usado, '.1f')}).")
        linhas.append(
            "NBR 6118:2023, 11.3.3.4.3 e Figura 11.3 (p. 61): índice de "
            "inclusão da envoltória mínima I_B = "
            "sqrt((M_1d,mín,xx/M_Rd,xx)² + (M_1d,mín,yy/M_Rd,yy)²) = "
            f"{numero(self.elu_normal.indice_B_envoltoria_minima, '.4f')}. As DUAS "
            "verificações são necessárias e nenhuma implica a outra.")
        linhas.append(
            "Índice do CANTO (atalho que só pode APROVAR, nunca reprovar) = "
            f"{numero(self.elu_normal.indice_canto, '.4f')}"
            + (" — aprovou por atalho." if self.elu_normal.aprovado_por_atalho_do_canto
               else " — não aprovou por atalho; as verificações A e B foram "
                    "calculadas."))
        linhas.append(
            "A NBR 6118:2023, 17.2.5 (p. 125), escreve \"= 1\" e não \"<= 1\": "
            "a expressão descreve a SUPERFÍCIE da envoltória resistente, e ler "
            "o INTERIOR como conjunto admissível é INTERPRETAÇÃO declarada "
            "deste software [deriv: DER-NBR6118-17.2.5-criterio-menor-ou-igual"
            "-a-1].")
        linhas.append(
            f"alpha adotado = {numero(self.elu_normal.alpha_interacao_usado, '.1f')}. "
            f"A NBR 6118:2023, 17.2.5 (p. 125), autorizaria "
            f"{numero(ALPHA_INTERACAO_INFORMATIVO, '.1f')} para seção retangular, o que "
            f"daria I_A = "
            f"{numero(self.elu_normal.indice_A_com_alpha_1_2_informativo, '.4f')} — "
            "informativo, NÃO usado no veredito.")

        # (f) — junta e H.
        linhas.extend(self.junta.declaracoes)
        linhas.append(
            f"Junta declarada: {por_extenso(self.junta.tipo_de_junta)}; H_x = "
            f"{numero(self.junta.H_x, '.4f')} kN e H_y = {numero(self.junta.H_y, '.4f')} kN.")

        linhas.extend(self._linhas_da_base())

        # Detalhamento — armadura longitudinal.
        longitudinal = self.armadura_longitudinal
        linhas.append(
            "NBR 6118:2023, 17.3.5.3 (p. 133): A_s = "
            f"{numero(longitudinal.A_s_adotada * 1e4, '.2f')} cm², A_s,mín = "
            f"{numero(longitudinal.A_s_minima_valor * 1e4, '.2f')} cm², A_s,máx = "
            f"{numero(longitudinal.A_s_maxima_valor * 1e4, '.2f')} cm²; na seção de EMENDA "
            f"a armadura duplicada dá {numero(longitudinal.A_s_na_emenda * 1e4, '.2f')} "
            "cm², que também tem de caber nos 8 % de A_c.")
        linhas.extend(longitudinal.declaracoes)

        # (r) — detalhamento composto, com o valor de CADA fonte.
        for limite in (self.estribos.piso_phi_t, self.estribos.teto_phi_t,
                       self.estribos.teto_s, self.estribos.teto_s_transversal):
            if limite is not None:
                linhas.append("NBR 6118:2023, composição 18.4.3 × 18.3.3.2 "
                              "[deriv: DER-NBR6118-composicao-18.3.3.2-com-"
                              "18.4.3] — " + limite.descricao_para_memorial)
        if self.elu_cortante is not None and not self.estribos.cortante_verificado:
            linhas.append("Sem cortante e sem torção, o espaçamento máximo é o "
                          "de 18.4.3.")
        linhas.extend(self.estribos.declaracoes)
        if self.estribos.nota_C55_a_C90 is not None:
            linhas.append(self.estribos.nota_C55_a_C90)

        # Cobrimento próprio do pilarete.
        linhas.append(
            "NBR 6118:2023, Tabela 7.2, nota (d) (p. 20): cobrimento nominal "
            f"mínimo do PILARETE = {numero(self.cobrimento_minimo_mm, '.1f')} mm; "
            f"declarado {numero(self.cobrimento_declarado_mm, '.1f')} mm — "
            + ("atende." if self.atende_cobrimento else "NÃO ATENDE.")
            + " Campo PRÓPRIO do pilarete, distinto do cobrimento da sapata, "
            "medido à face externa do ESTRIBO (7.4.7.5).")
        linhas.append(self.consistencia_de_cobrimento.linha_de_memorial)

        # Os OUTROS três cruzamentos da armadura declarada (REQ-PILARETE-20).
        linhas.extend(self.consistencia_da_armadura.linhas_de_memorial)

        # (n) a (q) na FAIXA A; (s) na FAIXA B.
        if self.elu_cortante is not None:
            linhas.extend(self._linhas_do_cortante())
        else:
            primeira, segunda = (
                classificacao_14_4_1.frases_obrigatorias_da_faixa_B(
                    self.classificacao))
            linhas.append(primeira)
            linhas.append(segunda)
            if self.junta.H_resultante_declarada_nao_nula:
                linhas.append(
                    f"H declarado NÃO NULO (H_x = {numero(self.junta.H_x, '.4f')} kN, "
                    f"H_y = {numero(self.junta.H_y, '.4f')} kN) e, ainda assim, o ELU de "
                    "força cortante NÃO FOI VERIFICADO: " + primeira + " "
                    + segunda)
            linhas.append(
                "A verificação de §17.2 (solicitações normais) é aplicada a "
                "este elemento com base na remissão nominal a \"pilares\" de "
                "17.2.1 e na natureza de SEÇÃO da verificação — INTERPRETAÇÃO "
                "declarada [deriv: DER-NBR6118-14.4.1-faixa-B-recusa-do-"
                "cortante].")

        linhas.extend(self._linhas_da_torcao())
        if self.origem_das_posicoes == DO_PROGRAMA:
            linhas.append(FRASE_POSICOES_DO_PROGRAMA)
        linhas.extend(self._linhas_dos_trechos())
        linhas.extend(self.fendilhamento.linhas_de_memorial())
        linhas.extend("AVISO: " + aviso for aviso in self.avisos)
        if self.exigencias_nao_atendidas:
            linhas.append("NÃO ATENDEM: "
                          + "; ".join(self.exigencias_nao_atendidas) + ".")

        # (g) — hipóteses declaradas e o que NÃO foi verificado.
        linhas.extend(self.hipoteses_declaradas)
        linhas.append(
            "NÃO FORAM VERIFICADOS por esta versão: "
            + ", ".join(self.nao_verificados[:-1]) + " e "
            + self.nao_verificados[-1] + ". Este software NÃO emite \"APROVADO\" nem \"pilarete OK\": o que "
            "está acima é o veredito dos itens nomeados, e a responsabilidade "
            "do projeto é do engenheiro que assina a ART.")
        return tuple(linhas)

    def _linhas_da_base(self) -> tuple[str, ...]:
        """Emenda com as esperas, ou barras inteiras até a sapata.

        Ref.: ABNT NBR 6118:2023, itens 9.4.2.5, 9.5.2.2 e 9.5.2.3, p. 38 e 44
        [req: REQ-PILARETE-25-estribos-por-trecho]
        """
        t = self.traspasse
        na_sapata = (
            f"ell_b,nec = {numero(self.ell_b_nec_na_sapata * 1000.0, '.1f')} mm dentro da "
            "sapata (NBR 6118:2023, 9.4.2.5, p. 38); quem confere se cabe é o "
            "módulo da sapata.")
        if t is None:
            return ("Barras SEM emenda: descem inteiras até a sapata. "
                    + na_sapata,)
        comum = (f"ell_b = {numero(t.ell_b * 1000.0, '.1f')} mm, ell_b,nec = "
                 f"{numero(t.ell_b_nec * 1000.0, '.1f')} mm, ")
        aderencia = (f"(f_bd = {numero(t.f_bd_MPa, '.4f')} MPa, alpha = "
                     f"{numero(t.alpha_ancoragem, '.1f')}).")
        if t.tracionada:
            motivo = ("há torção" if self.torcao is not None or
                      self.situacao_da_torcao == torcao_17_5.TORCAO_RECUSADA
                      else "conforme declarado")
            linha = (
                f"NBR 6118:2023, 9.5.2.2 (p. 44), barras TRACIONADAS ({motivo}): "
                + comum + f"alpha_0t = {numero(t.alpha_0t, '.1f')}, mínimo "
                f"max(0,3·alpha_0t·ell_b; 15·phi; 200 mm) = "
                f"{_mm(t.ell_0t_minimo)} mm -> ell_0t = "
                f"{_mm(t.ell_0t)} mm " + aderencia)
        else:
            linha = (
                "NBR 6118:2023, 9.5.2.3 (p. 44): " + comum + "mínimo de emenda "
                f"max(0,6·ell_b; 15·phi; 200 mm) = "
                f"{_mm(t.ell_0c_minimo)} mm -> ell_0c = "
                f"{_mm(t.ell_0c)} mm " + aderencia)
        linhas = [linha]
        if not self.cabe_a_emenda:
            linhas.append(
                f"A EMENDA NÃO CABE: pede {numero(t.ell_0 * 100.0, '.1f')} cm e o "
                f"pilarete tem {numero(self.ell * 100.0, '.1f')} cm. Use barras mais "
                "finas ou barras sem emenda.")
        return (*linhas, "Espera: " + na_sapata, *t.declaracoes,
                *self.exigencias_da_emenda)

    def _linhas_da_torcao(self) -> tuple[str, ...]:
        """Torção: a conta inteira, ou por que ela não foi feita.

        Ref.: ABNT NBR 6118:2023, itens 17.5 e 17.7, p. 139-145
        [rule: NBR6118-17.7.2-cortante-com-torcao]
        [req: REQ-PILARETE-22-torcao]
        [req: REQ-PILARETE-23-cortante-com-torcao-e-a-area-do-estribo]
        [req: REQ-PILARETE-24-compressao-com-torcao]
        """
        if self.situacao_da_torcao == torcao_17_5.TORCAO_NAO_INFORMADA:
            return ("Torção não informada: não verificada.",)
        if self.situacao_da_torcao == torcao_17_5.TORCAO_ZERO:
            return ("Torção informada igual a zero.",)
        if self.torcao is None:
            return (
                (f"Torção informada: T = {numero(self.T_d_majorado, '.4f')} kN·m. NÃO "
                "VERIFICADA: a altura é menor que 3 vezes o maior lado, e a "
                "NBR 6118:2023, 17.5 (p. 139), vale para elementos lineares "
                "(14.4.1, p. 83). A flexocompressão foi verificada SEM a "
                "armadura que a torção pediria."),)
        t = self.torcao
        ramos = self.exigencias_dos_estribos.numero_de_ramos
        cortante = self.exigencias_dos_estribos.A_sw_por_s_do_cortante or 0.0
        linhas = [
            (f"NBR 6118:2023, 17.5.1.4.1 (p. 140-141): T = {numero(t.T_Sd, '.4f')} kN·m, "
            f"theta = {numero(t.theta_biela_graus, '.1f')}°. c1 = {numero(t.secao.c1 * 100.0, '.3f')} "
            f"cm (da face ao eixo da barra de canto), A/u = "
            f"{numero(t.secao.A_sobre_u * 100.0, '.2f')} cm; he = {numero(t.secao.he * 100.0, '.2f')} "
            f"cm, por {t.secao.origem_de_he}; Ae = {numero(t.secao.Ae * 1e4, '.2f')} cm²; "
            f"ue = {numero(t.secao.ue * 100.0, '.2f')} cm."),
            f"NBR 6118:2023, 17.5.1.5 e 17.7.2.2 (p. 141 e 145): T_Rd2 = "
            f"{numero(t.T_Rd2_valor, '.3f')} kN·m, V_Rd2 = {numero(t.V_Rd2_valor, '.3f')} kN; "
            f"V_Sd/V_Rd2 + T_Sd/T_Rd2 = {numero(t.parcela_do_cortante, '.4f')} + "
            f"{numero(t.parcela_da_torcao, '.4f')} = {numero(t.soma, '.4f')} (limite 1,00): "
            + ("atende." if t.atende_biela else "NÃO ATENDE."),
            (f"NBR 6118:2023, 17.5.1.6 (p. 142): A90/s = {numero(t.A90_por_s * 1e4, '.4f')} "
            f"cm²/m, de UM ramo. (A_sw/s)_V = {numero(cortante * 1e4, '.4f')} cm²/m, nos "
            f"{ramos} ramos. Por ramo: {numero(cortante * 1e4, '.4f')}/{ramos} + "
            f"{numero(t.A90_por_s * 1e4, '.4f')} = "
            f"{numero(self.exigencias_dos_estribos.por_ramo * 1e4, '.4f')} cm²/m. O ramo "
            f"do estribo do meio tem {numero(self.A_sw_por_s / self.numero_de_ramos * 1e4, '.4f')} cm²/m; "
            "os 2 ramos do estribo externo, os únicos que contam na mínima da "
            f"torção, {numero(self.A_sw_por_s / self.numero_de_ramos * 2.0 * 1e4, '.4f')} cm²/m, "
            "contra o mínimo de "
            f"{numero((self.exigencias_dos_estribos.A_sw_por_s_minima or 0.0) * 1e4, '.4f')} "
            "cm²/m (17.5.1.2, p. 140). Com torção, a dispensa de "
            "17.4.1.1.2-c) não se aplica."),
            f"NBR 6118:2023, 17.5.1.6 e 17.5.1.2 (p. 140 e 142): A_sl = "
            f"{numero(t.A_sl_calculada * 1e4, '.4f')} cm² calculada e "
            f"{numero(t.A_sl_minima * 1e4, '.4f')} cm² mínima; adotada "
            f"{numero(t.A_sl * 1e4, '.4f')} cm², repartida pelo contorno. Sobra nas "
            "barras para a flexocompressão e para a mínima de 17.3.5.3: "
            + ", ".join(f"{numero(barra.area * 1e4, '.4f')}"
                        for barra in t.barras_que_sobram) + " cm². "
            + ("Todas as barras cobrem a sua parte." if t.todas_as_barras_cobrem
               else "HÁ BARRA QUE NÃO COBRE a sua parte: não atende."),
            f"NBR 6118:2023, 18.3.4 (p. 151): maior distância entre barras no "
            f"contorno = {numero(t.maior_distancia_no_contorno * 1000.0, '.0f')} mm, "
            "contra 350 mm: "
            + ("atende." if t.atende_distancia_no_contorno else "NÃO ATENDE.")
            + " Estribo fechado com ganchos a 135°.",
        ]
        linhas.append(self._linha_da_compressao_com_torcao(t))
        return tuple(linhas)

    def _linha_dos_ramos(self) -> str:
        """Estribo simples ou duplo, e a distância entre os ramos."""
        r = self.ramos
        limite = self.exigencias_dos_estribos.s_t_max_mm
        texto = (f"Estribo {'duplo' if r.numero_de_ramos == 4 else 'simples'}, "
                 f"de {r.numero_de_ramos} ramos paralelos ao lado {r.direcao}")
        if r.interno is not None:
            texto += (", com o interno fechado em volta das barras "
                      + ", ".join(str(i + 1) for i in r.interno.barras))
        elif not r.tem_as_barras:
            texto += (f". Quatro ramos pedem quatro barras na face, e há "
                      f"{r.barras_na_face}: NÃO ATENDE")
        texto += f". Maior distância entre ramos vizinhos: {numero(r.distancia_mm, '.1f')} mm"
        if r.interno is not None and self.traspasse is not None:
            texto += (f"; na emenda, {numero(r.distancia_na_emenda_mm, '.1f')} mm, porque o "
                      "interno abre para abraçar as esperas")
        if limite is None:
            return (texto + ". Sem cortante verificado, 18.3.3.2 não dá limite "
                    "para ela.")
        maior = (max(r.distancia_mm, r.distancia_na_emenda_mm)
                 if self.traspasse is not None else r.distancia_mm)
        return (texto + f". NBR 6118:2023, 18.3.3.2 (p. 151): no máximo "
                f"{numero(limite, '.1f')} mm: "
                + ("atende." if maior <= limite * (1.0 + 1.0e-9)
                   else "NÃO ATENDE."))

    @staticmethod
    def _linha_da_compressao_com_torcao(t: torcao_17_5.ResultadoTorcao) -> str:
        """sigma_1 contra f_cd2 e f_cd1, com a situação por extenso.

        Ref.: ABNT NBR 6118:2023, itens 17.7.1.4 e 22.3.2, p. 144 e 184
        [req: REQ-PILARETE-24-compressao-com-torcao]
        """
        inicio = ("NBR 6118:2023, 17.7.1.4 e 22.3.2 (p. 144 e 184), compressão "
                  f"com torção: tau_Td = {numero(t.tau_Td_MPa, '.3f')} MPa; ")
        limites = (f"f_cd2 = {numero(t.f_cd2_MPa, '.3f')} MPa e f_cd1 = "
                   f"{numero(t.f_cd1_MPa, '.3f')} MPa")
        if t.sigma_1_MPa is None:
            return (inicio + "sigma_1 não calculada: não se achou o equilíbrio "
                    "da seção. O conjunto não sai como atendido.")
        inicio += (f"sigma_cmd = {numero(t.sigma_cmd_MPa, '.3f')} MPa; sigma_1 = "
                   f"{numero(t.sigma_1_MPa, '.3f')} MPa, contra {limites}. ")
        return inicio + {
            torcao_17_5.COMPRESSAO_ATENDE:
                "Atende ao menor dos dois.",
            torcao_17_5.COMPRESSAO_NAO_ATENDE:
                "NÃO ATENDE a nenhum dos dois.",
            torcao_17_5.COMPRESSAO_DECISAO_DO_ENGENHEIRO:
                "DECISÃO DO ENGENHEIRO: a Norma não diz qual dos dois limites "
                "vale, e o conjunto não sai como atendido sem o aceite escrito.",
            torcao_17_5.COMPRESSAO_ACEITA_PELO_ENGENHEIRO:
                "A Norma não diz qual dos dois limites vale. ACEITO PELO "
                f"ENGENHEIRO, com o motivo: {t.motivo_do_aceite}",
        }[t.situacao_da_compressao]

    def _linhas_dos_trechos(self) -> tuple[str, ...]:
        """Estribos por trecho e grampos, com o que manda em cada um.

        Ref.: ABNT NBR 6118:2023, itens 9.4.2.6, 9.5.2.4, 18.2.4 e 18.4.3
        [rule: NBR6118-18.2.4-protecao-contra-flambagem-das-barras]
        [req: REQ-PILARETE-25-estribos-por-trecho]
        """
        linhas = []
        for t in self.trechos:
            if t.comprimento <= 1.0e-9:
                linhas.append(f"Estribos, trecho {t.nome}: sem altura própria, "
                              "os outros trechos cobrem o pilarete todo.")
                continue
            linhas.append(
                f"Estribos, trecho {t.nome} ({numero(t.z_inicio * 100.0, '.1f')} a "
                f"{numero(t.z_fim * 100.0, '.1f')} cm acima da sapata): "
                f"{numero(t.phi_t_mm, '.1f')} mm a cada {numero(t.s_mm / 10.0, '.1f')} cm. "
                + "; ".join(exigencia.linha for exigencia in t.exigencias)
                + f". Manda: {t.governante.nome}.")
        if self.cantos_sem_barra:
            linhas.append(
                f"NBR 6118:2023, 18.4.2.2 (p. 153): {self.cantos_sem_barra} "
                "canto(s) do estribo sem barra longitudinal. A Norma pede ao "
                "menos uma em cada vértice: NÃO ATENDE.")
        linhas.append(self._linha_dos_ramos())
        quantos = len(self.grampos)
        linhas.append(
            "NBR 6118:2023, 18.2.4 (p. 147; Emenda 1): "
            + ("nenhuma barra fica longe do canto do estribo; não precisa de "
               "grampo." if not quantos else
               f"{quantos} grampo(s) por estribo, em toda a altura, com a "
               "bitola e o espaçamento do estribo e ganchos a 135°, prendendo "
               "as barras " + ", ".join(f"{g.barras[0] + 1} e {g.barras[1] + 1}"
                                        for g in self.grampos)
               + ". Grampo não conta como ramo do cortante nem da torção.")
            + (" Hipótese do programa: na emenda, a barra e a espera encostada "
               "nela contam como uma só no limite de duas barras de 18.2.4. A "
               "Norma não diz isso." if self.traspasse is not None else ""))
        return tuple(linhas)

    def _linhas_do_cortante(self) -> tuple[str, ...]:
        """Alíneas (n) a (q) de REQ-PILARETE-12 — só existem na FAIXA A.

        Ref.: ABNT NBR 6118:2023, itens 17.4.2.1 a 17.4.2.3, p. 136-139
        [rule: NBR6118-17.4.2.1-duas-condicoes-simultaneas-do-ELU-de-cortante]
        [req: REQ-PILARETE-12-memorial-e-o-que-ele-e-obrigado-a-dizer]  (n)-(q)
        """
        v = self.elu_cortante
        # NÃO é `assert`: `assert` some inteiro sob `python -O`, e o que
        # sobraria seria um AttributeError obscuro em `v.modelo_de_calculo` —
        # ou, pior, linhas de cortante meio formadas num memorial da FAIXA B,
        # onde §17.4 foi RECUSADO e não existe V_Rd2 nenhum. A guarda de uma
        # invariante que protege o memorial não pode depender do modo de
        # execução do interpretador.
        if v is None:
            raise RecusaForaDeDominio(
                parametro="elu_cortante",
                valor=None,
                intervalo="cortante verificado: só existe na FAIXA A de 14.4.1",
                fonte="ABNT NBR 6118:2023, 14.4.1, p. 83 — fora da FAIXA A o "
                      "elemento não é linear e §17.4 NÃO se aplica: não há "
                      "cortante verificado para relatar",
                forca=DECLARADO_EM_TEXTO,
                apoio_no_ruleset="NBR6118-14.4.1-elemento-linear-classificacao",
                sugestao="Na FAIXA B o memorial traz as DUAS frases "
                         "obrigatórias em vez destas linhas. É PROIBIDO redigir linhas de "
                         "cortante para um elemento cujo cortante NÃO FOI "
                         "VERIFICADO.")
        linhas = [
            f"NBR 6118:2023, 17.4.2 (p. 136-139): modelo declarado: "
            f"{por_extenso(v.modelo_de_calculo)}"
            + (f", theta = {numero(v.theta_biela_graus, '.2f')}°"
               if v.theta_biela_graus is not None else "")
            + f"; estribo a {numero(v.alpha_estribo_graus, '.1f')}°. A escolha do "
              "modelo e de theta é do PROJETISTA: este software não a faz, não "
              "a otimiza e não varre theta.",
            (f"Plano de verificação: {por_extenso(v.plano.plano)}, V_Sd = {numero(v.plano.V_Sd, '.4f')} "
            f"kN, b_w = {numero(v.plano.b_w_no_plano_do_cortante, '.4f')} m, d = "
            f"{numero(v.plano.d_util_no_plano_do_cortante, '.4f')} m "
            f"(alpha_v2 = {numero(v.alpha_v2_valor, '.4f')}, f_ywd = {numero(v.f_ywd_MPa, '.1f')} MPa "
            "com o teto de 435 MPa de 17.4.2.2-b)."),
            f"V_Rd2 = {numero(v.V_Rd2_valor, '.4f')} kN; V_c0 = {numero(v.V_c0_valor, '.4f')} kN"
            + (f"; V_c1 = {numero(v.V_c1_valor, '.4f')} kN" if v.V_c1_valor is not None
               else ("; V_c1 NÃO DEFINIDO (V_Sd > V_Rd2: a interpolação de "
                     "17.4.2.3-b) só existe entre V_c0 e V_Rd2)"
                     if v.V_c1_indefinido_por_V_Sd_acima_de_V_Rd2 else ""))
            + f"; V_c = {numero(v.V_c_valor, '.4f')} kN; V_sw = {numero(v.V_sw_valor, '.4f')} kN; "
              f"V_Rd3 = V_c + V_sw = {numero(v.V_Rd3_valor, '.4f')} kN.",
            f"Estado da seção (17.4.2.2-b): {por_extenso(v.estado_da_secao)}. "
            + ("Majoração de V_c pela compressão APLICADA"
               if v.majoracao_aplicada else
               "Majoração de V_c NÃO aplicada")
            + (f", com o teto de 2·V_c {'GOVERNANDO' if v.teto_2Vc_governou else 'não governando'}."
               if v.majoracao_aplicada else "."),
            (f"VEREDITO DE CORTANTE (17.4.2.1): V_Sd <= V_Rd2 "
            f"{'ATENDIDA' if v.condicao_biela_atendida else 'NÃO ATENDIDA'} e "
            f"V_Sd <= V_Rd3 "
            f"{'ATENDIDA' if v.condicao_trelica_atendida else 'NÃO ATENDIDA'} "
            "— as DUAS condições são necessárias."),
            f"NBR 6118:2023, 17.4.1.1.1 (p. 134): rho_sw adotada = "
            f"{numero(v.rho_sw_adotada, '.6f')} contra rho_sw,mín = 0,2·f_ct,m/f_ywk = "
            f"{numero(v.rho_sw_minima, '.6f')} — "
            + ("no mínimo só contam os 2 ramos do estribo externo: ver os "
               "trechos do estribo."
               if self.exigencias_dos_estribos.ramos_da_minima
               < self.numero_de_ramos else
               "atende." if v.rho_sw_adotada >= v.rho_sw_minima
               else "não atende pela taxa; ver a exceção de 17.4.1.1.2-c).")
            + f" Dispensa de 17.4.1.1.2-c): "
              f"{'APLICÁVEL' if v.dispensa.dispensada else 'NÃO aplicável'} "
              f"(condição (i) tensão de tração em estádio I = "
              f"{numero(v.dispensa.tensao_de_tracao_estadio_I, '.4f')} MPa contra "
              f"f_ctk,inf = {numero(v.dispensa.f_ctk_inf, '.4f')} MPa: "
              f"{'ok' if v.dispensa.condicao_i_atendida else 'não'}; "
              f"condição (ii) V_Sd <= V_c: "
              f"{'ok' if v.dispensa.condicao_ii_atendida else 'não'}).",
        ]
        if (v.fibra_governante is not None and v.fibra_x is not None
                and v.fibra_y is not None):
            linhas.append(
                "NBR 6118:2023, 17.4.2.2-b) (p. 138) com "
                "[deriv: DER-NBR6118-17.4.2.2-W1-fibra-mais-tracionada]: "
                f"r_x = {numero(v.fibra_x.razao, '.4f')} (W_1x = {numero(v.fibra_x.W_1, '.6f')} m³, "
                f"M_0 = {numero(v.fibra_x.M_0, '.4f')} kN·m, M_Sd,máx = "
                f"{numero(v.fibra_x.M_Sd_max, '.4f')} kN·m) e r_y = {numero(v.fibra_y.razao, '.4f')} "
                f"(W_1y = {numero(v.fibra_y.W_1, '.6f')} m³, M_0 = {numero(v.fibra_y.M_0, '.4f')} "
                f"kN·m, M_Sd,máx = {numero(v.fibra_y.M_Sd_max, '.4f')} kN·m); GOVERNOU a "
                f"fibra {v.fibra_governante.plano} (a MENOR razão, lado "
                "conservador). A Norma não declara qual fibra usar sob flexão "
                "oblíqua.")
        linhas.append(
            "NBR 6118:2023, 17.4.2.2-b) (p. 138) com "
            "[deriv: DER-NBR6118-17.4.2.2-M0-nivel-de-carregamento]: "
            + (f"N_(gamma_f=1,0) = {numero(v.N_gamma_f_1, '.2f')} kN e N_d = "
               f"{numero(self.N_d_majorado, '.2f')} kN, lado a lado. A Norma manda "
               "calcular a tensão que M_0 anula com gamma_f = 1,0, enquanto "
               "M_Sd,máx é de CÁLCULO — a fração mistura dois níveis de "
               "ponderação DE PROPÓSITO."
               if v.N_gamma_f_1 is not None else
               self.normal_com_gama_f_1.frase_do_memorial or
               "N_(gamma_f=1,0) NÃO foi declarado, portanto a majoração de V_c "
               "pela compressão NÃO foi aplicada. É PROIBIDO obtê-lo dividindo "
               "N_d por um gamma_f suposto."))
        linhas.extend(v.dispensa.declaracoes)
        linhas.extend(v.ausencias_deliberadas)
        return tuple(linhas)


HIPOTESE_M1D_MIN_SUBSTITUI_IMPERFEICOES = (
    "HIPÓTESE DECLARADA: o momento mínimo de 1ª ordem de 11.3.3.4.3 substitui "
    "o efeito das imperfeições locais de 11.3.3.4.2. A Norma diz que ele "
    "\"pode\" substituí-las em estruturas reticuladas, e um pilarete isolado "
    "sob base metálica pode não ser parte de estrutura reticulada; a "
    "substituição é adotada por ser ~10× MAIS conservadora (para H = 1,0 m, a "
    "rota de 11.3.3.4.2 daria e_a = 2,5 mm contra os 24 mm de M_1d,mín/N_d)."
)

HIPOTESE_COBRIMENTO_NO_PILARETE_INTEIRO = (
    "HIPÓTESE DECLARADA: os 45 mm da nota (d) da Tabela 7.2 valem para \"o "
    "trecho dos pilares em contato com o solo junto aos elementos de "
    "fundação\", e a Norma NÃO diz onde esse trecho termina. Este software "
    "aplica o piso ao PILARETE INTEIRO, do topo da sapata ao topo do pilarete "
    "— lado conservador, e evita inventar uma cota de transição."
)

HIPOTESE_GAMMA_N_NAO_MAJORA_N_GAMMA_F_1 = (
    "HIPÓTESE DECLARADA: o gamma_n da Tabela 13.1 majora os ESFORÇOS DE "
    "CÁLCULO (N_d, M_Sd, H). Ele NÃO é aplicado a N_(gamma_f=1,0), que por "
    "definição está no nível de carregamento com gamma_f = 1,0 — a Norma não "
    "trata do cruzamento dos dois, e não majorar reduz M_0, reduz V_c e é o "
    "lado conservador."
)


def _hipoteses(dados: DadosDoPilarete, *, gamma_n_aplicado: bool) -> tuple[str, ...]:
    """Hipóteses declaradas que a alínea (g) de REQ-PILARETE-12 exige.

    Ref.: ABNT NBR 6118:2023, itens 11.3.3.4.2, 12.3.3, 9.3.2.1 e Tabela 7.2
    [req: REQ-PILARETE-12-memorial-e-o-que-ele-e-obrigado-a-dizer]  (g)
    """
    hipoteses = [
        ("HIPÓTESE DECLARADA: verificação em idade j >= 28 dias (NBR 6118:2023, "
        "12.3.3-a, p. 70). A verificação em j < 28 dias exigiria beta_1 de "
        "12.3.3-b) e dupla verificação, fora do escopo desta versão."),
        "HIPÓTESE DECLARADA: situação de aderência "
        + ("BOA (eta_2 = 1,0)" if dados.boa_aderencia else "MÁ (eta_2 = 0,7)")
        + " na espera, conforme 9.3.2.1 (p. 33) — DECLARADA pelo usuário, "
          "nunca assumida.",
        HIPOTESE_COBRIMENTO_NO_PILARETE_INTEIRO,
        HIPOTESE_M1D_MIN_SUBSTITUI_IMPERFEICOES,
    ]
    if gamma_n_aplicado:
        hipoteses.append(HIPOTESE_GAMMA_N_NAO_MAJORA_N_GAMMA_F_1)
    return tuple(hipoteses)


def verificar_pilarete(dados: DadosDoPilarete) -> ResultadoPilarete:
    """Verificação completa do pilarete, na ORDEM das guardas. RECUSA cedo.

    Ref.: ABNT NBR 6118:2023, itens 12.3.3, 13.2.3, 21.6, 15.8.2, 14.4.1,
    17.2 e 17.4, p. 70, 73, 181, 107-108, 83, 120-125 e 133-139
    [rule: NBR6118-13.2.3-dimensoes-limites-pilarete]
    [rule: NBR6118-15.8.2-dispensa-2a-ordem-local]
    [rule: NBR6118-14.4.1-elemento-linear-classificacao]
    [rule: NBR6118-17.2.1-envoltoria-criterio-de-seguranca]
    [rule: NBR6118-21.6-junta-de-concretagem-pilarete-sapata]
    [rule: NBR6118-18.4.2-armaduras-longitudinais-pilarete]
    [req: REQ-PILARETE-15-veredito-de-ELU-de-solicitacoes-normais]
    [req: REQ-PILARETE-16-escopo-do-veredito-e-o-cortante-nao-verificado]
    [req: REQ-PILARETE-17-guarda-de-elemento-linear-14.4.1]
    [req: REQ-PILARETE-22-torcao]
    [req: REQ-PILARETE-23-cortante-com-torcao-e-a-area-do-estribo]
    [req: REQ-PILARETE-25-estribos-por-trecho]
    [req: REQ-PILARETE-27-fendilhamento-no-topo]

    A ORDEM É A DO REQUISITO e cada passo tem seu próprio motivo de recusa:

    1. método de segurança = 'calculo' (REQ-PILARETE-14) e j >= 28 dias
       (12.3.3-b, REQ-PILARETE-06-D);
    2. 13.2.3 — b >= 14 cm, A_c >= 360 cm², gamma_n, e 18.4.1 (pilar-parede);
       os esforços de cálculo são MAJORADOS por gamma_n aqui, uma única vez;
    3. 21.6 — a junta, com as DUAS recusas duras;
    4. 11.3.3.4.3 — M_1d,mín nas DUAS direções, sempre, a partir do N_d já
       majorado; não existe caminho de compressão centrada (16.3);
    5. 15.8.1/15.8.2 — pilar curto, com lambda < lambda_1 ESTRITO;
    6. 14.4.1 — a FAIXA, que decide se §17.4 existe para este elemento;
    6-bis. 7.4.7.5, 18.4.2.1 e 18.4.2.2 — os CRUZAMENTOS das declarações
       redundantes: cobrimento declarado × posições das barras
       (REQ-PILARETE-09) e, na sequência, bitola × áreas das barras, número
       declarado × ``len(barras)`` e espaçamento declarado × posições
       (REQ-PILARETE-20). Vêm antes de 7 e de 8 porque é dali que saem os
       braços de alavanca e as áreas de §17.2, o d' de §17.4 e A_s de
       17.3.5.3: nenhum número pode sair de uma geometria de armadura
       incoerente com o que foi declarado;
    7. 17.2 — o veredito de solicitações normais, SEMPRE, nas duas faixas;
    8. 17.4 — só na FAIXA A; na FAIXA B a chamada nem é feita, e o memorial
       traz as duas frases obrigatórias em vez de um "não aplicável". Com
       torção, 17.5 e 17.7 vêm aqui e o passo 7 fica para depois, com a área
       de aço que sobra (REQ-PILARETE-22, item 5);
    9. detalhamento composto (18.4.2, 18.4.3, 18.3.3.2 e 9.5.2);
    10. estribos por trecho, grampos, fendilhamento e as posições de tudo
       (REQ-PILARETE-25 e -27).

    A armadura do cortante sai do ESTRIBO DECLARADO (n·A_phi_t/s). Se
    ``A_sw_por_s`` também vier e não for essa, é RECUSA (REQ-PILARETE-23, 6).

    NÃO EXISTE, e não pode existir, caminho de "compressão centrada pura":
    mesmo com ``M_Sd_x = M_Sd_y = 0`` o veredito é calculado contra a
    envoltória mínima de 11.3.3.4.3, porque 16.3 (p. 116) diz literalmente que
    "não se aceita o dimensionamento de pilares para carga centrada".
    """
    # (0) o que foi digitado: número, sinal e ordem de grandeza.
    exigir_entradas_possiveis(vars(dados))
    exigir_barras_possiveis(dados.barras)
    normal_1 = conferir_normal_com_gama_f_1(
        N_gamma_f_1=dados.N_gamma_f_1, N_d=dados.N_d,
        normal_de_compressao_em_todas_as_combinacoes=(
            dados.normal_de_compressao_em_todas_as_combinacoes))

    # (1) método de segurança e idade.
    exigir_valores_de_calculo(dados.metodo_de_seguranca)
    exigir_idade_28_dias(dados.idade_maior_ou_igual_28_dias)
    exigir_classe_normalizada(dados.f_ck_MPa)
    exigir_declarado(
        "boa_aderencia", dados.boa_aderencia,
        fonte="ABNT NBR 6118:2023, 9.3.2.1, p. 33 — eta_2 = 1,0 (boa) ou 0,7 "
              "(má) é situação de aderência, decisão de execução",
        apoio_no_ruleset="NBR6118-9.4.2.4-lb-basico",
        sugestao="Declare a situação de aderência da espera. Assumir 'boa' "
                 "silenciosamente subestimaria o comprimento de traspasse.")
    exigir_declarado(
        "armadura_tracionada_em_alguma_combinacao",
        dados.armadura_tracionada_em_alguma_combinacao,
        fonte="ABNT NBR 6118:2023, 9.5.2.1, p. 43 — a autorização de emendar "
              "100 % das barras na mesma seção depende de a armadura ser "
              "PERMANENTEMENTE COMPRIMIDA",
        apoio_no_ruleset="NBR6118-9.5.2.1-emenda-100-por-cento-comprimida",
        sugestao="A hipótese é sobre o ESFORÇO, não sobre o elemento: é "
                 "PROIBIDO assumi-la porque 'é pilar'.")

    com_emenda = exigir_um_de(
        "emenda_na_base", dados.emenda_na_base,
        ligacao_9_5_21_6.SITUACOES_DA_BASE,
        fonte="ABNT NBR 6118:2023, 9.5.2, p. 43",
        apoio_no_ruleset="NBR6118-9.5.2.3-traspasse-comprimidas",
    ) == ligacao_9_5_21_6.COM_EMENDA

    gamma_c = gamma_c_com_correcao_12_4_1(
        dados.gamma_c_base, dados.condicoes_desfavoraveis_de_execucao)
    concreto = Concreto(fck=dados.f_ck_MPa, gamma_c=gamma_c)
    aco_longitudinal = Aco(fyk=dados.f_yk_longitudinal_MPa,
                           gamma_s=dados.gamma_s)
    aco_do_estribo = Aco(fyk=dados.f_yk_estribo_MPa, gamma_s=dados.gamma_s)

    # (2) 13.2.3 + 18.4.1, e a majoração por gamma_n dos esforços de cálculo.
    dimensoes = verificar_dimensoes_limites(h_secao=dados.h_secao,
                                            b_secao=dados.b_secao)
    gamma_n = dimensoes.gamma_n
    N_d = dados.N_d * gamma_n
    M_Sd_x = dados.M_Sd_x * gamma_n
    M_Sd_y = dados.M_Sd_y * gamma_n
    H_x = dados.H_x * gamma_n
    H_y = dados.H_y * gamma_n
    T_d = None if dados.T_d is None else dados.T_d * gamma_n
    ha_torcao = T_d is not None and T_d != 0.0

    # (3) 21.6 — a junta. O gatilho de H != 0 usa o H DECLARADO: gamma_n é
    # multiplicativo e não transforma zero em não zero, mas é o declarado que
    # a mensagem tem de citar.
    junta = ligacao_9_5_21_6.verificar_junta(
        tipo_de_junta=dados.tipo_de_junta, H_x=dados.H_x, H_y=dados.H_y)

    # (4) 11.3.3.4.3 nas DUAS direções, do N_d já majorado.
    M_1d_min_xx = momento_minimo_1a_ordem(N_d, dados.h_secao)
    M_1d_min_yy = momento_minimo_1a_ordem(N_d, dados.b_secao)

    # (5) 15.8.1/15.8.2 — pilar curto.
    esbeltez = verificar_pilar_curto(
        vinculacao=dados.vinculacao, ell=dados.ell, h_secao=dados.h_secao,
        b_secao=dados.b_secao, N_d=N_d, M_1d_x=M_Sd_x, M_1d_y=M_Sd_y,
        M_1d_min_xx=M_1d_min_xx, M_1d_min_yy=M_1d_min_yy,
        f_cd_MPa=concreto.fcd, secao_constante=dados.secao_constante,
        armadura_constante=dados.armadura_constante,
        ell_e_declarado=dados.ell_e_declarado, ell_0=dados.ell_0)

    # (6) 14.4.1 — a FAIXA. NUNCA com ell_e.
    classificacao = classificacao_14_4_1.classificar_faixa(
        ell=dados.ell, h_secao=dados.h_secao, b_secao=dados.b_secao)

    # (6-bis) 7.4.7.5 — CRUZAMENTO do cobrimento declarado com as posições
    # declaradas das barras, e ele vem ANTES de (7) e (8) de propósito.
    #
    # As posições das barras são a ÚNICA fonte da geometria da armadura para os
    # dois passos seguintes: §17.2 usa `dados.barras` nos braços de alavanca da
    # varredura de M_Rd e §17.4 usa o d' delas em V_Rd2 e V_c0. O cobrimento
    # declarado, até aqui, só era comparado ISOLADAMENTE contra o mínimo da
    # Tabela 7.2 (`atende_cobrimento`, lá embaixo) — os dois canais descreviam a
    # MESMA distância física e nunca se encontravam. Declarar c = 45 mm e
    # posicionar as barras como se fosse 30 mm dava d maior, V_Rd2 maior, M_Rd
    # maior e veredito ATENDIDO, do lado INSEGURO e em silêncio.
    #
    # Por isso o cruzamento é feito AQUI e não na montagem do resultado: RECUSA
    # ANTES de qualquer número sair de uma geometria incoerente, e vale nas DUAS
    # faixas (a FAIXA B não chama §17.4, mas chama §17.2, que usa as mesmas
    # barras). O d' é calculado uma vez só, e é o MESMO que (8) consome.
    cobrimento_minimo = cobrimento_nominal_minimo(
        classe_de_agressividade=dados.classe_de_agressividade,
        phi_longitudinal_mm=dados.phi_longitudinal_mm,
        d_agregado_mm=dados.d_agregado_mm)
    d_linha_h, d_linha_b = _distancias_ao_centroide_das_barras(dados)
    consistencia_de_cobrimento = exigir_cobrimento_consistente_com_as_barras(
        d_linha_no_plano_de_h=d_linha_h, d_linha_no_plano_de_b=d_linha_b,
        phi_longitudinal_mm=dados.phi_longitudinal_mm,
        phi_t_mm=dados.phi_t_mm,
        cobrimento_declarado_mm=dados.cobrimento_declarado_mm,
        cobrimento_minimo_mm=cobrimento_minimo)

    # (6-bis, continuação) 18.4.2.1 e 18.4.2.2 — os OUTROS TRÊS pares de
    # declaração redundante da MESMA armadura (REQ-PILARETE-20): a bitola
    # declarada contra a área de cada barra, o número declarado contra o
    # tamanho da tupla e o espaçamento declarado contra as posições. Fica AQUI,
    # colado no cruzamento de cobrimento e antes de (7) e (8), pela MESMA razão
    # e com a mesma força: A_s, a varredura de M_Rd de §17.2 e o N_Rd0 saem das
    # ÁREAS declaradas nas barras, enquanto todo o detalhamento sai do phi
    # declarado — e os dois canais nunca se encontravam. Medido pelo a2: phi 16
    # declarado com barras de área de phi 25 derruba o índice de inclusão da
    # envoltória de 1,1257 para 0,6978 e VIRA o veredito para ATENDIDO, com o
    # detalhamento inteiro "atendendo". Nenhuma checagem dimensional pega.
    consistencia_da_armadura = exigir_armadura_consistente_com_as_barras(
        barras=dados.barras,
        phi_longitudinal_mm=dados.phi_longitudinal_mm,
        numero_de_barras=dados.numero_de_barras,
        espacamento_entre_eixos_mm=dados.espacamento_entre_eixos_mm)

    exigir_um_de(
        "origem_das_posicoes", dados.origem_das_posicoes, ORIGENS_DAS_POSICOES,
        fonte="ABNT NBR 6118:2023, 7.4.7.5, p. 20",
        apoio_no_ruleset="REQ-UI-PILARETE-14-modulo-paginas-e-o-que-fica-a-vista")

    # (6-bis, fim) O estribo declarado é a única fonte de A_sw/s.
    s_corrente = exigir_positivo(
        "s_estribo_mm", dados.s_estribo_mm,
        fonte="ABNT NBR 6118:2023, 18.4.3, p. 153",
        apoio_no_ruleset="NBR6118-18.4.3-armaduras-transversais-pilarete")
    s_base, s_topo = (
        s_corrente if valor is None else exigir_positivo(
            nome, valor, fonte="ABNT NBR 6118:2023, 18.4.3, p. 153",
            apoio_no_ruleset="NBR6118-18.4.3-armaduras-transversais-pilarete")
        for nome, valor in (("s_estribo_base_mm", dados.s_estribo_base_mm),
                            ("s_estribo_topo_mm", dados.s_estribo_topo_mm)))
    ramos = (ESTRIBO_SIMPLES if dados.numero_de_ramos is None
             else dados.numero_de_ramos)
    A_sw_por_s = detalhamento_18.area_transversal_por_metro(
        phi_t_mm=dados.phi_t_mm, s_mm=s_corrente, numero_de_ramos=ramos)
    detalhamento_18.exigir_area_do_estribo_coerente(
        A_sw_por_s_declarada=dados.A_sw_por_s, A_sw_por_s_do_estribo=A_sw_por_s,
        phi_t_mm=dados.phi_t_mm, s_mm=s_corrente, numero_de_ramos=ramos)

    # Os M_Sd,máx do veredito — os mesmos que alimentam M_0 no cortante.
    M_Sd_max_x = max(abs(M_Sd_x), M_1d_min_xx)
    M_Sd_max_y = max(abs(M_Sd_y), M_1d_min_yy)

    def _flexocompressao(barras: tuple[BarraLongitudinal, ...]) -> ResultadoELUNormal:
        return verificar_elu_solicitacoes_normais(
            SecaoRetangular(h_secao=dados.h_secao, b_secao=dados.b_secao,
                            barras=barras, concreto=concreto,
                            aco=aco_longitudinal),
            N_Sd=N_d, M_Sd_x=M_Sd_x, M_Sd_y=M_Sd_y,
            M_1d_min_xx=M_1d_min_xx, M_1d_min_yy=M_1d_min_yy)

    faixa_A = classificacao.faixa == classificacao_14_4_1.FAIXA_A_ELEMENTO_LINEAR
    torcao_na_conta = ha_torcao and faixa_A

    # (7) 17.2 — o veredito de solicitações normais, nas duas faixas. Com
    # torção na conta ele fica para depois de (8), com o aço que sobra.
    if not torcao_na_conta:
        elu_normal = _flexocompressao(dados.barras)

    # (8) 17.4 — SÓ na FAIXA A. Na FAIXA B nem se chama: §17.4 foi RECUSADO,
    # e um V_Rd2 calculado "só para o relatório" é defeito com veto do a6.
    elu_cortante = torcao = None
    d_util_para_detalhamento = None
    V_Sd_para_detalhamento = None
    V_Rd2_para_detalhamento = None
    if faixa_A:
        # d_linha_h/d_linha_b vêm de (6-bis), já cruzados com o cobrimento
        # declarado. Não se recalculam aqui: recalcular reabriria a porta de
        # um caminho que chega a V_Rd2 sem o cruzamento ter passado.
        elu_cortante = cortante_17_4.verificar(
            classificacao=classificacao, concreto=concreto,
            aco_do_estribo=aco_do_estribo, h_secao=dados.h_secao,
            b_secao=dados.b_secao, d_linha_no_plano_de_h=d_linha_h,
            d_linha_no_plano_de_b=d_linha_b, H_x=H_x, H_y=H_y, N_d=N_d,
            M_Sd_max_x=M_Sd_max_x, M_Sd_max_y=M_Sd_max_y,
            modelo_de_calculo=dados.modelo_de_calculo,
            theta_biela_graus=dados.theta_biela_graus,
            alpha_estribo_graus=dados.alpha_estribo_graus,
            A_sw_por_s=A_sw_por_s, N_gamma_f_1=normal_1.valor_usado,
            normal_de_compressao_em_todas_as_combinacoes=(
                dados.normal_de_compressao_em_todas_as_combinacoes))
        # Sem cortante e sem torção vale só 18.4.3: 18.3.3.2 não entra
        # (REQ-PILARETE-23, item 11).
        if ha_torcao or elu_cortante.plano.V_Sd != 0.0:
            d_util_para_detalhamento = (
                elu_cortante.plano.d_util_no_plano_do_cortante)
            V_Sd_para_detalhamento = elu_cortante.plano.V_Sd
            V_Rd2_para_detalhamento = elu_cortante.V_Rd2_valor
        if ha_torcao and V_Sd_para_detalhamento == 0.0:
            # Só torção: ela corre nas quatro faces, e o espaçamento máximo
            # usa a menor altura útil das duas direções.
            d_util_para_detalhamento = min(dados.h_secao - d_linha_h,
                                           dados.b_secao - d_linha_b)
    if elu_cortante is not None and T_d is not None and torcao_na_conta:
        torcao = torcao_17_5.verificar(
            classificacao=classificacao, concreto=concreto,
            aco_longitudinal=aco_longitudinal, aco_do_estribo=aco_do_estribo,
            h_secao=dados.h_secao, b_secao=dados.b_secao, barras=dados.barras,
            c1=_c1_da_torcao(d_linha_h, d_linha_b), T_Sd=T_d, N_d=N_d,
            M_Sd_x=M_Sd_x, M_Sd_y=M_Sd_y, V_Sd=elu_cortante.plano.V_Sd,
            V_Rd2_valor=elu_cortante.V_Rd2_valor,
            modelo_de_calculo=elu_cortante.modelo_de_calculo,
            theta_biela_graus=dados.theta_biela_graus,
            motivo_do_aceite=dados.aceite_compressao_com_torcao)
        elu_normal = _flexocompressao(torcao.barras_que_sobram)

    # (9) detalhamento e ligação.
    A_s_efetiva = sum(barra.area for barra in dados.barras)
    longitudinal = detalhamento_18.verificar_armadura_longitudinal(
        A_s_adotada=A_s_efetiva, numero_de_barras=dados.numero_de_barras,
        phi_longitudinal_mm=dados.phi_longitudinal_mm, N_d=N_d,
        f_yd_MPa=aco_longitudinal.fyd, h_secao=dados.h_secao,
        b_secao=dados.b_secao, d_agregado_mm=dados.d_agregado_mm,
        espacamento_entre_eixos_mm=dados.espacamento_entre_eixos_mm,
        # O TETO de 18.4.2.2 lê o MAIOR espaçamento REAL das posições, não o
        # declarado (REQ-PILARETE-20(c)): o mesmo número servia a dois limites
        # de sinal contrário e o cruzamento de (6-bis) só pode torná-lo
        # conservador em UM deles — o piso.
        espacamento_entre_eixos_maximo_real_mm=(
            consistencia_da_armadura.espacamento_real_maximo_mm),
        # O PISO de 18.4.2.1 (phi >= 10 mm) lê o canal MAIS CONSERVADOR
        # (REQ-PILARETE-21(b)): min(declarado; bitola implícita pela MENOR área
        # das barras). Sem isso, phi 16 declarado com todas as barras de área
        # de phi 8 aprovava barras reais de 8 mm contra um piso de 10 mm —
        # medido pelo a2. O TETO (phi <= b_mín/8) continua no declarado.
        bitola_implicita_minima_mm=(
            consistencia_da_armadura.bitola_implicita_minima_mm),
        fracao_emendada_na_mesma_secao=1.0 if com_emenda else 0.0,
        A_s_para_a_minima=(sum(barra.area for barra in torcao.barras_que_sobram)
                           if torcao is not None else None))
    estribos = detalhamento_18.verificar_estribos(
        concreto=concreto, aco_longitudinal=aco_longitudinal,
        phi_longitudinal_mm=dados.phi_longitudinal_mm,
        phi_t_mm=dados.phi_t_mm, s_adotado_mm=dados.s_estribo_mm,
        h_secao=dados.h_secao, b_secao=dados.b_secao,
        d_util_no_plano_do_cortante=d_util_para_detalhamento,
        V_Sd=V_Sd_para_detalhamento, V_Rd2_valor=V_Rd2_para_detalhamento,
        # "Mesmo tipo de aço nas duas armaduras" é a condição que 18.4.3 impõe
        # para OFERECER a alternativa phi_t < phi/4. Aqui ela é DEDUZIDA das
        # categorias declaradas (não é default): se o projetista declarou
        # CA-50 no longitudinal e CA-25 no estribo, a alternativa não existe e
        # o piso de phi/4 continua valendo.
        mesmo_aco_nas_duas_armaduras=(
            aco_longitudinal.categoria == aco_do_estribo.categoria))
    A_s_calculada = (dados.A_s_calculada if dados.A_s_calculada is not None
                     else A_s_efetiva)
    ell_b_nec = ligacao_9_5_21_6.ell_b_nec_na_ancoragem(
        concreto=concreto, aco=aco_longitudinal,
        phi_mm=dados.phi_longitudinal_mm,
        boa_aderencia=bool(dados.boa_aderencia),
        A_s_calculada=A_s_calculada, A_s_efetiva=A_s_efetiva)
    traspasse = None
    exigencias: tuple[str, ...] = ()
    if com_emenda:
        traspasse = ligacao_9_5_21_6.comprimento_de_traspasse(
            concreto=concreto, aco=aco_longitudinal,
            phi_mm=dados.phi_longitudinal_mm,
            boa_aderencia=bool(dados.boa_aderencia),
            # Com torção as barras trabalham à tração, qualquer que seja a
            # declaração (REQ-PILARETE-25, item 2).
            armadura_tracionada_em_alguma_combinacao=ha_torcao or bool(
                dados.armadura_tracionada_em_alguma_combinacao),
            A_s_calculada=A_s_calculada, A_s_efetiva=A_s_efetiva)
        exigencias = (
            ligacao_9_5_21_6.exigencias_de_armadura_transversal_da_emenda(
                phi_mm=dados.phi_longitudinal_mm, ell_0c=traspasse.ell_0,
                tracionada=traspasse.tracionada))

    recuo_mm = detalhamento_18.recuo_pela_dobra_mm(
        dados.phi_longitudinal_mm, dados.phi_t_mm, str(aco_do_estribo.categoria))
    ha_cortante = bool(V_Sd_para_detalhamento)
    if elu_cortante is not None and ha_cortante:
        direcao = ("h" if elu_cortante.plano.plano == cortante_17_4.PLANO_DE_H
                   else "b")
    else:
        direcao = direcao_com_mais_barras(dados.barras)
    ramos_do_estribo = montar_ramos(
        dados.barras, numero_de_ramos=ramos, direcao=direcao,
        phi_longitudinal_mm=dados.phi_longitudinal_mm, phi_t_mm=dados.phi_t_mm,
        recuo_mm=recuo_mm)

    # (10) estribos por trecho, grampos, fendilhamento e posições.
    area_do_ramo = area_barra(dados.phi_t_mm)
    f_ywd = cortante_17_4.f_ywd(aco_do_estribo)
    exigencias_dos_estribos = _exigencias_da_secao(
        estribos=estribos, ramos=ramos_do_estribo,
        elu_cortante=elu_cortante, torcao=torcao,
        d_util=d_util_para_detalhamento)
    dados_fend, situacao_fend, motivo_fend = fendilhamento_21_2.preparar(
        tipo_de_topo=dados.tipo_de_topo, F_fend_x_d=dados.F_fend_x_d,
        F_fend_y_d=dados.F_fend_y_d, h_fend=dados.h_fend,
        fonte_fend=dados.fonte_fend, ell=dados.ell, gamma_n=gamma_n)
    if dados_fend is not None and not faixa_A and (
            H_x != 0.0 or H_y != 0.0 or ha_torcao):
        dados_fend, situacao_fend, motivo_fend = (
            None, fendilhamento_21_2.FENDILHAMENTO_NAO_VERIFICADO,
            ("O estribo do topo também resiste à força horizontal e à torção, "
            "que não têm conta em pilarete com altura menor que 3 vezes o "
            "maior lado."))
    ell_0 = traspasse.ell_0 if traspasse else None
    emenda_comprimida = traspasse is not None and not traspasse.tracionada
    # O último estribo, com o interno em cima, não passa da ponta da barra.
    disposicao = trechos_do_estribo.dispor_estribos(
        ell=dados.ell, ell_0=ell_0, ell_b_nec=ell_b_nec,
        h_fend=dados_fend.h_fend if dados_fend else 0.0,
        phi_t_mm=dados.phi_t_mm, s_base_mm=s_base, s_corrente_mm=s_corrente,
        s_topo_mm=s_topo,
        z_topo=dados.ell - (dados.cobrimento_declarado_mm + dados.phi_t_mm * (
            1.5 if ramos_do_estribo.interno else 0.5)) / 1000.0,
        acima_da_emenda=(ell_0 + 4.0 * dados.phi_longitudinal_mm / 1000.0
                         if ell_0 is not None and emenda_comprimida else None))
    if dados_fend is None:
        fendilhamento = fendilhamento_21_2.ResultadoFendilhamento(
            situacao=situacao_fend, tipo_de_topo=dados.tipo_de_topo,
            motivo=motivo_fend)
    else:
        no_plano_do_cortante = exigencias_dos_estribos.por_ramo
        no_outro_plano = exigencias_dos_estribos.A90_por_s
        plano_de_h = (elu_cortante is None
                      or elu_cortante.plano.plano == cortante_17_4.PLANO_DE_H)
        fendilhamento = fendilhamento_21_2.verificar(
            dados=dados_fend, tipo_de_topo=dados.tipo_de_topo,
            estribos_no_trecho=disposicao.quantos(
                dados.ell - dados_fend.h_fend, dados.ell, s_topo),
            area_do_ramo=area_do_ramo, f_ywd_MPa=f_ywd,
            exigencia_no_ramo_h=(no_plano_do_cortante if plano_de_h
                                 else no_outro_plano),
            exigencia_no_ramo_b=(no_outro_plano if plano_de_h
                                 else no_plano_do_cortante))

    d_linha = min(d_linha_h, d_linha_b)
    meia_barra = dados.phi_longitudinal_mm / 2.0
    trechos = trechos_do_estribo.montar(
        ell=dados.ell, ell_0=ell_0, disposicao=disposicao,
        ell_b_nec=ell_b_nec, phi_t_mm=dados.phi_t_mm, area_do_ramo=area_do_ramo,
        s_base_mm=s_base, s_corrente_mm=s_corrente, s_topo_mm=s_topo,
        secao=exigencias_dos_estribos,
        area_de_uma_barra=max(barra.area for barra in dados.barras),
        f_yd_MPa=aco_longitudinal.fyd, f_ywd_MPa=f_ywd,
        ancoragem_dispensada=trechos_do_estribo.ancoragem_dispensa_estribo(
            cobrimento_da_barra_mm=d_linha * 1000.0 - meia_barra,
            distancia_livre_mm=(
                consistencia_da_armadura.espacamento_real_minimo_mm
                - dados.phi_longitudinal_mm),
            phi_mm=dados.phi_longitudinal_mm),
        fendilhamento=fendilhamento)
    grampos = detalhamento_18.grampos_necessarios(
        dados.barras, phi_longitudinal_mm=dados.phi_longitudinal_mm,
        phi_t_mm=dados.phi_t_mm,
        recuo_mm=recuo_mm, com_emenda=com_emenda,
        interno=(ramos_do_estribo.interno.barras if ramos_do_estribo.interno
                 else ()))
    posicionada = posicionar(
        ell=dados.ell, barras=dados.barras,
        phi_longitudinal_mm=dados.phi_longitudinal_mm, phi_t_mm=dados.phi_t_mm,
        diametro_do_pino_mm=detalhamento_18.diametro_do_pino_mm(
            dados.phi_t_mm, str(aco_do_estribo.categoria)),
        cobrimento_do_topo_mm=dados.cobrimento_declarado_mm,
        ell_b_nec=ell_b_nec, ell_0=ell_0, emenda_comprimida=emenda_comprimida,
        trechos=trechos, cotas=disposicao.cotas, grampos=grampos, ramos=ramos_do_estribo,
        recuo_mm=recuo_mm)

    if not ha_torcao:
        situacao_da_torcao = (torcao_17_5.TORCAO_NAO_INFORMADA if T_d is None
                              else torcao_17_5.TORCAO_ZERO)
    else:
        situacao_da_torcao = (torcao_17_5.TORCAO_VERIFICADA if torcao is not None
                              else torcao_17_5.TORCAO_RECUSADA)

    # cobrimento_minimo já foi calculado em (6-bis) — é o mesmo número que
    # entrou no cruzamento, e calcular duas vezes só criaria a chance de
    # divergirem.
    return ResultadoPilarete(
        faixa=classificacao.faixa,
        classificacao=classificacao,
        dimensoes=dimensoes,
        esbeltez=esbeltez,
        junta=junta,
        traspasse=traspasse,
        exigencias_da_emenda=exigencias,
        elu_normal=elu_normal,
        elu_cortante=elu_cortante,
        armadura_longitudinal=longitudinal,
        estribos=estribos,
        cobrimento_minimo_mm=cobrimento_minimo,
        cobrimento_declarado_mm=dados.cobrimento_declarado_mm,
        atende_cobrimento=dados.cobrimento_declarado_mm >= cobrimento_minimo,
        consistencia_de_cobrimento=consistencia_de_cobrimento,
        consistencia_da_armadura=consistencia_da_armadura,
        gamma_c_usado=gamma_c,
        gamma_s_usado=dados.gamma_s,
        correcao_12_4_1_aplicada=bool(dados.condicoes_desfavoraveis_de_execucao),
        gamma_n=gamma_n,
        gamma_n_aplicado=dimensoes.gamma_n_aplicado,
        N_d_majorado=N_d,
        M_Sd_x_majorado=M_Sd_x,
        M_Sd_y_majorado=M_Sd_y,
        H_x_majorado=H_x,
        H_y_majorado=H_y,
        M_1d_min_xx=M_1d_min_xx,
        M_1d_min_yy=M_1d_min_yy,
        M_Sd_max_x=M_Sd_max_x,
        M_Sd_max_y=M_Sd_max_y,
        ell=dados.ell,
        numero_de_ramos=ramos,
        A_sw_por_s=A_sw_por_s,
        situacao_da_torcao=situacao_da_torcao,
        T_d_majorado=T_d,
        torcao=torcao,
        emenda_na_base=dados.emenda_na_base,
        ell_b_nec_na_sapata=ell_b_nec,
        exigencias_dos_estribos=exigencias_dos_estribos,
        trechos=trechos,
        grampos=grampos,
        cantos_sem_barra=detalhamento_18.cantos_sem_barra(dados.barras),
        fendilhamento=fendilhamento,
        armadura_posicionada=posicionada,
        ramos=ramos_do_estribo,
        origem_das_posicoes=dados.origem_das_posicoes,
        normal_com_gama_f_1=normal_1,
        avisos=_avisos(
            torcao=torcao, junta=junta, ha_torcao=ha_torcao,
            aviso_da_normal=(normal_1.aviso if elu_cortante is not None
                             and elu_cortante.plano.V_Sd != 0.0 else ""),
            ramos=ramos_do_estribo, d_util=d_util_para_detalhamento,
            com_emenda=com_emenda,
            falta_de_cobrimento_mm=(
                dados.cobrimento_declarado_mm + dados.phi_t_mm
                + dados.phi_longitudinal_mm / 2.0 + recuo_mm
                - min(d_linha_h, d_linha_b) * 1000.0)),
        hipoteses_declaradas=_hipoteses(
            dados, gamma_n_aplicado=dimensoes.gamma_n_aplicado),
    )


def _c1_da_torcao(d_linha_h: float, d_linha_b: float) -> float:
    """c1 de 17.5.1.4.1, pela posição real da barra de canto [m].

    Ref.: ABNT NBR 6118:2023, item 17.5.1.4.1, p. 140-141
    [rule: NBR6118-17.5.1.4.1-secao-vazada-equivalente]
    [req: REQ-PILARETE-22-torcao]  (4)
    """
    if abs(d_linha_h - d_linha_b) > 1.0e-6:
        raise RecusaForaDeDominio(
            parametro="c1 (posição das barras de canto)",
            valor=(round(d_linha_h, 6), round(d_linha_b, 6)),
            intervalo="a mesma distância às duas faces da seção",
            fonte="ABNT NBR 6118:2023, 17.5.1.4.1, p. 140-141 — a seção vazada "
                  "equivalente é escrita com um c1 só",
            forca=ESCOPO_DESTA_VERSAO,
            apoio_no_ruleset="NBR6118-17.5.1.4.1-secao-vazada-equivalente",
            sugestao="Com torção, ponha a barra de canto à mesma distância das "
                     "duas faces.")
    return d_linha_h


def _exigencias_da_secao(
    *, estribos: detalhamento_18.ResultadoEstribos, ramos: RamosDoEstribo,
    elu_cortante: cortante_17_4.ResultadoCortante | None,
    torcao: torcao_17_5.ResultadoTorcao | None, d_util: float | None,
) -> trechos_do_estribo.ExigenciasDaSecao:
    """O que o estribo tem de atender em toda a altura.

    Ref.: ABNT NBR 6118:2023, itens 17.4.1.1.1, 17.5.1.2, 17.7.2.3 e 18.4.3
    [deriv: DER-soma-de-cortante-e-torcao-por-ramo-externo]
    [req: REQ-PILARETE-23-cortante-com-torcao-e-a-area-do-estribo]
    """
    s_max, item = estribos.teto_s.valor_adotado, estribos.teto_s.item_que_governou
    adicional = estribos.s_max_adicional_estribo_fino_mm
    if adicional is not None and adicional < s_max:
        s_max, item = adicional, "18.4.3, estribo fino"
    if elu_cortante is None:
        return trechos_do_estribo.ExigenciasDaSecao(
            s_max_mm=s_max, item_do_s_max=item,
            numero_de_ramos=ramos.numero_de_ramos)
    cotg = (1.0 if elu_cortante.theta_biela_graus is None
            else 1.0 / math.tan(math.radians(elu_cortante.theta_biela_graus)))
    plano = elu_cortante.plano
    b_w = plano.b_w_no_plano_do_cortante
    if torcao is not None:
        minima = torcao.rho_minima * b_w
    elif elu_cortante.dispensa.dispensada:
        minima = None
    else:
        minima = elu_cortante.rho_sw_minima * b_w
    ha_cortante = plano.V_Sd != 0.0
    teto = estribos.teto_s_transversal
    return trechos_do_estribo.ExigenciasDaSecao(
        s_max_mm=s_max, item_do_s_max=item,
        # Sem cortante, a direção que só o externo atravessa também conta.
        numero_de_ramos=(ramos.numero_de_ramos if ha_cortante
                         else ESTRIBO_SIMPLES),
        s_t_max_mm=(teto.valor_adotado if ha_cortante and teto is not None
                    else None),
        d_util=d_util, distancia_entre_ramos_mm=ramos.distancia_mm,
        distancia_entre_ramos_na_emenda_mm=ramos.distancia_na_emenda_mm,
        A_sw_por_s_do_cortante=trechos_do_estribo.armadura_do_cortante_por_metro(
            V_Sd=plano.V_Sd, V_c=elu_cortante.V_c_valor,
            d_util=plano.d_util_no_plano_do_cortante,
            f_ywd_MPa=elu_cortante.f_ywd_MPa, cotg_theta=cotg),
        A90_por_s=torcao.A90_por_s if torcao is not None else 0.0,
        A_sw_por_s_minima=minima,
        minima_so_no_externo=torcao is not None or not ha_cortante)


def _mm(comprimento_m: float | None) -> str:
    return numero(None if comprimento_m is None else comprimento_m * 1000.0, ".1f")


def _avisos(
    *, torcao: torcao_17_5.ResultadoTorcao | None,
    junta: ligacao_9_5_21_6.ResultadoJunta, ha_torcao: bool,
    ramos: RamosDoEstribo, d_util: float | None, com_emenda: bool,
    falta_de_cobrimento_mm: float, aviso_da_normal: str,
) -> tuple[str, ...]:
    """O que não reprova e o engenheiro precisa ler.

    Ref.: ABNT NBR 6118:2023, itens 18.3.3.2 e 21.6, p. 151 e 181
    [rule: NBR6118-18.3.3.2-detalhamento-do-estribo-por-cortante]
    [req: REQ-PILARETE-23-cortante-com-torcao-e-a-area-do-estribo]  (5)
    """
    avisos = [aviso_da_normal] if aviso_da_normal else []
    if (torcao is not None and d_util is not None and torcao.soma > 0.67
            and torcao.parcela_do_cortante <= 0.67):
        avisos.append(
            f"A soma V_Sd/V_Rd2 + T_Sd/T_Rd2 = {numero(torcao.soma, '.3f')} passa de 0,67, "
            "e o cortante sozinho não. A NBR 6118:2023, 18.3.3.2 (p. 151), "
            "manda olhar o cortante, e foi o que se conferiu. Com a soma, o "
            "espaçamento máximo do estribo seria "
            f"{numero(min(0.3 * d_util * 1000.0, 200.0), '.0f')} mm.")
    if falta_de_cobrimento_mm > 0.05:
        avisos.append("Com a dobra do estribo, o cobrimento fica "
                      f"{numero(falta_de_cobrimento_mm, '.1f')} mm "
                      "menor que o declarado.")
    if com_emenda and ramos.interno and ramos.interno.folga_na_emenda_mm < 0.0:
        avisos.append(AVISO_INTERNO_NA_EMENDA.format(
            x=numero(-ramos.interno.folga_na_emenda_mm, ".1f")))
    if ha_torcao and junta.tipo_de_junta != ligacao_9_5_21_6.MONOLITICO:
        avisos.append(
            "Há junta de concretagem e há torção. A NBR 6118:2023, 21.6 "
            "(p. 181), não dá conta para a passagem da torção pela junta, e "
            "ela não foi verificada.")
    return tuple(avisos)


def _distancias_ao_centroide_das_barras(
    dados: DadosDoPilarete,
) -> tuple[float, float]:
    """d' em cada plano, a partir das POSIÇÕES DECLARADAS das barras [m].

    Ref.: ABNT NBR 6118:2023, item 17.4.2.2, alínea a), p. 136 (com Em1:2026)
    [rule: NBR6118-17.4.2.2-modelo-I-VRd2-Vsw-Vc]

    ``d`` de §17.4 é a "distância da borda comprimida ao CENTROIDE da armadura
    de tração" na redação da Emenda 1:2026 (a de 2023 dizia "ao centro de
    gravidade da armadura de tração" — troca terminológica, sem efeito
    numérico). Aqui o d' é DEDUZIDO das posições declaradas das barras, e não
    de um cobrimento suposto: é a mesma geometria que alimenta o equilíbrio de
    seção de §17.2, o que impede que os dois módulos usem armaduras
    diferentes.

    A camada de armadura tomada é a MAIS AFASTADA da borda comprimida em cada
    plano, que é a tracionada na flexão daquele plano; com arranjo simétrico —
    verificado em :func:`verificar_elu_solicitacoes_normais` — as duas bordas
    dão o mesmo d'.
    """
    if not dados.barras:  # pragma: no cover - construção sem barras
        raise RecusaForaDeDominio(
            parametro="barras", valor=(),
            intervalo="ao menos uma barra por vértice (4 na seção retangular)",
            fonte="ABNT NBR 6118:2023, 18.4.2.2, p. 153",
            forca=DECLARADO_PELO_USUARIO,
            apoio_no_ruleset="NBR6118-18.4.2-armaduras-longitudinais-pilarete")
    d_linha_h = min(barra.pos_h for barra in dados.barras)
    d_linha_b = min(barra.pos_b for barra in dados.barras)
    return d_linha_h, d_linha_b
