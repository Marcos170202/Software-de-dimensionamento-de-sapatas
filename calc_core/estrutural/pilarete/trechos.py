"""Estribos do pilarete por trecho da altura: BASE, CORRENTE e TOPO.

Ref.: ABNT NBR 6118:2023, itens 9.4.2.6.1 e 9.5.2.4 com a Figura 9.5, p. 38 e 44
[rule: NBR6118-9.4.2.6-armadura-transversal-na-ancoragem]
[rule: NBR6118-9.5.2.4.2-armadura-transversal-na-emenda]
[deriv: DER-armadura-transversal-da-emenda-e-da-ancoragem]

Ref.: ABNT NBR 6118:2023, item 17.7.2.3, p. 145
[rule: NBR6118-17.7.2-cortante-com-torcao]
[deriv: DER-soma-de-cortante-e-torcao-por-ramo-externo]

[req: REQ-PILARETE-23-cortante-com-torcao-e-a-area-do-estribo]
[req: REQ-PILARETE-25-estribos-por-trecho]
[req: REQ-PILARETE-27-fendilhamento-no-topo]

Uma bitola só. Todos os trechos atendem ao que se pede do CORRENTE; a BASE
atende também à emenda, e o TOPO, à ancoragem das barras e ao fendilhamento.
Emenda e ancoragem NÃO se somam ao cortante e à torção: 9.4.2.6 conta os
estribos que já existem no trecho.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from calc_core.estrutural.dominio import numero
from calc_core.estrutural.pilarete.cortante import TETO_F_YWD_MPA
from calc_core.estrutural.pilarete.fendilhamento import ResultadoFendilhamento
from calc_core.estrutural.pilarete.ligacao import (
    area_transversal_da_ancoragem,
    area_transversal_por_terco_da_emenda,
    numero_de_estribos_no_trecho,
)
from calc_core.estrutural.pilarete.ramos import ESTRIBO_SIMPLES

__all__ = [
    "BASE",
    "CORRENTE",
    "DISTANCIA_ENTRE_RAMOS",
    "ESPACAMENTO_MAXIMO_NA_EMENDA_MM",
    "MINIMA_NOS_RAMOS_DO_CORTANTE",
    "MINIMA_NO_ESTRIBO_EXTERNO",
    "TOPO",
    "DisposicaoDosEstribos",
    "ExigenciaDoTrecho",
    "ExigenciasDaSecao",
    "TrechoDeEstribos",
    "ancoragem_dispensa_estribo",
    "armadura_do_cortante_por_metro",
    "cotas_dos_estribos",
    "dispor_estribos",
    "limites_dos_trechos",
    "montar",
]

BASE = "BASE"
CORRENTE = "CORRENTE"
TOPO = "TOPO"

DISTANCIA_ENTRE_RAMOS = "Distância entre os ramos do estribo"

MINIMA_NOS_RAMOS_DO_CORTANTE = "Armadura transversal mínima, todos os ramos"
MINIMA_NO_ESTRIBO_EXTERNO = "Armadura transversal mínima, estribo externo"

PRIMEIRO_ESTRIBO_M = 0.05
"""Altura do primeiro estribo sobre a sapata [m]. Critério de desenho."""

FOLGA_MINIMA_M = 0.04
"""Entre dois estribos seguidos cabem os dois do duplo e os grampos das duas
direções: 4·phi_t, e no mínimo isto. Critério de desenho."""

ESPACAMENTO_MAXIMO_NA_EMENDA_MM = 150.0
"""Figura 9.5 da NBR 6118:2023, p. 44."""


def armadura_do_cortante_por_metro(
    *, V_Sd: float, V_c: float, d_util: float, f_ywd_MPa: float,
    cotg_theta: float,
) -> float:
    """(A_sw/s)_V [m²/m], a parte do estribo que é do cortante.

    Ref.: ABNT NBR 6118:2023, itens 17.4.2.2-b) e 17.4.2.3-b), p. 137 e 139
    [rule: NBR6118-17.4.2.2-modelo-I-VRd2-Vsw-Vc]
    [rule: NBR6118-17.4.2.3-modelo-II-theta-arbitrado]
    [req: REQ-PILARETE-23-cortante-com-torcao-e-a-area-do-estribo]  (2)

    É a expressão de V_sw resolvida para V_sw = V_Sd − V_c, com estribo a 90°
    (``cotg_theta`` = 1 no Modelo I).
    """
    falta = max(V_Sd - V_c, 0.0)
    return falta / (0.9 * d_util * f_ywd_MPa * 1000.0 * cotg_theta)


def ancoragem_dispensa_estribo(
    *, cobrimento_da_barra_mm: float, distancia_livre_mm: float, phi_mm: float,
) -> bool:
    """True quando 9.4.2.6 dispensa a conferência no topo.

    Ref.: ABNT NBR 6118:2023, item 9.4.1.1, p. 35
    [rule: NBR6118-9.4.2.6-armadura-transversal-na-ancoragem]

    Cobrimento da barra E distância entre barras, os dois >= 3·phi.
    """
    return min(cobrimento_da_barra_mm, distancia_livre_mm) >= 3.0 * phi_mm


@dataclass(frozen=True)
class ExigenciaDoTrecho:
    """Uma exigência sobre o estribo de um trecho, com o pedido e o adotado.

    Ref.: ABNT NBR 6118:2023, itens 9.4.2.6, 9.5.2.4, 17.4, 17.7 e 18.4.3
    [req: REQ-PILARETE-25-estribos-por-trecho]
    """

    nome: str
    item: str
    exigido: float
    adotado: float
    unidade: str
    """``"mm"``, ``"cm²"`` ou ``"cm²/m"``."""
    e_maximo: bool = False
    """True quando ``exigido`` é um teto (espaçamento); False, um piso."""

    @property
    def razao(self) -> float:
        """Aproveitamento [adimensional]: atende quando <= 1.

        Ref.: ABNT NBR 6118:2023, item 18.4.3, p. 153
        [rule: NBR6118-18.4.3-armaduras-transversais-pilarete]
        [req: REQ-PILARETE-25-estribos-por-trecho]
        """
        pedido, disponivel = ((self.adotado, self.exigido) if self.e_maximo
                              else (self.exigido, self.adotado))
        if disponivel <= 0.0:
            return math.inf if pedido > 0.0 else 0.0
        return pedido / disponivel

    @property
    def atende(self) -> bool:
        """razao <= 1, com folga de 1e-9 para o arredondamento.

        Ref.: ABNT NBR 6118:2023, item 18.4.3, p. 153
        [rule: NBR6118-18.4.3-armaduras-transversais-pilarete]
        [req: REQ-PILARETE-25-estribos-por-trecho]
        """
        return self.razao <= 1.0 + 1.0e-9

    @property
    def linha(self) -> str:
        """Texto para o memorial.

        Ref.: ABNT NBR 6118:2023, item 18.4.3, p. 153
        [rule: NBR6118-18.4.3-armaduras-transversais-pilarete]
        [req: REQ-PILARETE-25-estribos-por-trecho]
        """
        sinal = "no máximo" if self.e_maximo else "no mínimo"
        return (f"{self.nome} ({self.item}): {sinal} {numero(self.exigido, '.4g')} "
                f"{self.unidade}, adotado {numero(self.adotado, '.4g')} {self.unidade}: "
                + ("atende" if self.atende else "NÃO ATENDE"))


@dataclass(frozen=True)
class TrechoDeEstribos:
    """Um trecho da altura, com o seu espaçamento e o que ele tem de atender.

    Ref.: ABNT NBR 6118:2023, itens 9.4.2.6, 9.5.2.4 e 18.4.3
    [req: REQ-PILARETE-25-estribos-por-trecho]
    """

    nome: str
    """:data:`BASE`, :data:`CORRENTE` ou :data:`TOPO`."""
    z_inicio: float
    """Do topo da sapata [m]."""
    z_fim: float
    phi_t_mm: float
    s_mm: float
    exigencias: tuple[ExigenciaDoTrecho, ...]

    @property
    def comprimento(self) -> float:
        """Altura do trecho [m]. Zero quando os vizinhos cobrem tudo.

        Ref.: ABNT NBR 6118:2023, item 18.4.3, p. 153
        [rule: NBR6118-18.4.3-armaduras-transversais-pilarete]
        [req: REQ-PILARETE-25-estribos-por-trecho]
        """
        return self.z_fim - self.z_inicio

    @property
    def atendido(self) -> bool:
        """Todas as exigências do trecho.

        Ref.: ABNT NBR 6118:2023, item 18.4.3, p. 153
        [rule: NBR6118-18.4.3-armaduras-transversais-pilarete]
        [req: REQ-PILARETE-25-estribos-por-trecho]
        """
        return all(exigencia.atende for exigencia in self.exigencias)

    @property
    def governante(self) -> ExigenciaDoTrecho:
        """A exigência de maior aproveitamento, a que manda no trecho.

        Ref.: ABNT NBR 6118:2023, item 18.4.3, p. 153
        [rule: NBR6118-18.4.3-armaduras-transversais-pilarete]
        [req: REQ-PILARETE-25-estribos-por-trecho]
        """
        return max(self.exigencias, key=lambda exigencia: exigencia.razao)


@dataclass(frozen=True)
class ExigenciasDaSecao:
    """O que vale em TODOS os trechos.

    Ref.: ABNT NBR 6118:2023, itens 17.4, 17.5, 17.7, 18.3.3.2 e 18.4.3
    [deriv: DER-soma-de-cortante-e-torcao-por-ramo-externo]
    """

    s_max_mm: float
    item_do_s_max: str
    numero_de_ramos: int
    """Ramos que dividem o cortante; 2 quando não há cortante."""
    A_sw_por_s_do_cortante: float | None = None
    """(A_sw/s)_V [m²/m], todos os ramos; ``None`` fora da FAIXA A."""
    A90_por_s: float = 0.0
    """Da torção, por ramo [m²/m]."""
    A_sw_por_s_minima: float | None = None
    """Armadura mínima [m²/m]; ``None`` quando dispensada."""
    minima_so_no_externo: bool = True
    """True: só contam para o mínimo os 2 ramos do estribo externo. False, com
    cortante e sem torção: contam todos os ramos."""
    s_t_max_mm: float | None = None
    """Teto de 18.3.3.2 entre ramos; ``None`` sem cortante verificado."""
    d_util: float | None = None
    """Altura útil do espaçamento máximo de 18.3.3.2 [m]: a do plano do
    cortante; só com torção, a menor das duas direções; ``None`` sem os dois."""
    distancia_entre_ramos_mm: float = 0.0
    distancia_entre_ramos_na_emenda_mm: float = 0.0

    @property
    def ramos_da_minima(self) -> int:
        """Ramos que contam na armadura mínima.

        Ref.: ABNT NBR 6118:2023, itens 17.4.1.1.1 e 17.5.1.2, p. 134 e 139
        [rule: NBR6118-17.5.1.2-armadura-minima-de-torcao]
        [req: REQ-PILARETE-23-cortante-com-torcao-e-a-area-do-estribo]  (10)

        Com torção, 17.5.1.2 pede estribos periféricos: só o externo.
        """
        return ESTRIBO_SIMPLES if self.minima_so_no_externo else self.numero_de_ramos

    @property
    def por_ramo(self) -> float:
        """(A_sw/s)_V/n + A90/s [m²/m], no ramo paralelo ao cortante.

        Ref.: ABNT NBR 6118:2023, item 17.7.2.3, p. 145
        [deriv: DER-soma-de-cortante-e-torcao-por-ramo-externo]
        """
        return ((self.A_sw_por_s_do_cortante or 0.0) / self.numero_de_ramos
                + self.A90_por_s)


def limites_dos_trechos(
    *, ell: float, ell_0: float | None, ell_topo: float, s_base_mm: float,
    s_topo_mm: float,
) -> tuple[float, float]:
    """(fim da BASE, início do TOPO) [m], a partir do topo da sapata.

    Ref.: ABNT NBR 6118:2023, itens 9.4.2.6 e 9.5.2.4, p. 38 e 44
    [rule: NBR6118-9.5.2.4.2-armadura-transversal-na-emenda]
    [req: REQ-PILARETE-25-estribos-por-trecho]

    Se a BASE e o TOPO se cruzam, a parte comum fica com o MENOR espaçamento.
    """
    fim_da_base = min(ell_0 or 0.0, ell)
    inicio_do_topo = max(ell - ell_topo, 0.0)
    if fim_da_base > inicio_do_topo:
        if s_topo_mm < s_base_mm:
            fim_da_base = inicio_do_topo
        else:
            inicio_do_topo = fim_da_base
    return fim_da_base, inicio_do_topo


def _repartir(a: float, b: float, s: float, folga: float) -> list[float]:
    """Cotas em (a, b], de s em s a partir de ``a`` e sempre com ``b``."""
    cotas = []
    k = 1
    while a + k * s < b - 1.0e-9:
        cotas.append(a + k * s)
        k += 1
    if cotas and b - cotas[-1] < folga:
        cotas[-1] = b - (s + b - cotas[-1]) / 2.0
    return [*cotas, b]


def cotas_dos_estribos(
    trechos: tuple[TrechoDeEstribos, ...], *, z_topo: float,
    acima_da_emenda: float | None,
) -> tuple[float, ...]:
    """z de todos os estribos acima da sapata [m].

    Ref.: ABNT NBR 6118:2023, itens 9.5.2.4.2 e 18.4.3, p. 44 e 153
    [rule: NBR6118-9.5.2.4.2-armadura-transversal-na-emenda]
    [req: REQ-PILARETE-25-estribos-por-trecho]

    Dentro de um trecho, nunca há vão maior que o espaçamento dele. Por isso
    todo pedaço de comprimento L tem pelo menos a parte inteira de L/s
    estribos, que é o que a verificação conta. ``z_topo`` é o último estribo;
    ``acima_da_emenda``, o de 4·phi além da ponta da emenda comprimida.
    """
    com_altura = [trecho for trecho in trechos if trecho.comprimento > 1.0e-9]
    primeiro = min(PRIMEIRO_ESTRIBO_M, com_altura[0].s_mm / 2000.0)
    folga = max(FOLGA_MINIMA_M, 4.0 * com_altura[0].phi_t_mm / 1000.0)
    fixas = [z_topo]
    if acima_da_emenda is not None and (
            z_topo - acima_da_emenda >= folga):
        fixas.append(acima_da_emenda)
    for trecho in com_altura[1:]:
        if all(abs(trecho.z_inicio - cota) >= folga
               for cota in [primeiro, *fixas]):
            fixas.append(trecho.z_inicio)
    cotas = [primeiro]
    for fim in sorted(cota for cota in fixas if cota > primeiro):
        inicio = cotas[-1]
        s = min(trecho.s_mm for trecho in com_altura
                if trecho.z_inicio < fim - 1.0e-9
                and trecho.z_fim > inicio + 1.0e-9) / 1000.0
        cotas.extend(_repartir(inicio, fim, s, folga))
    return tuple(cotas)


@dataclass(frozen=True)
class DisposicaoDosEstribos:
    """Onde cada trecho começa e termina e a cota de cada estribo.

    Ref.: ABNT NBR 6118:2023, itens 9.4.2.6, 9.5.2.4 e 18.4.3
    [req: REQ-PILARETE-25-estribos-por-trecho]
    """

    fim_da_base: float
    inicio_do_topo: float
    cotas: tuple[float, ...]
    """z de todos os estribos acima da sapata [m]."""

    def quantos(self, inicio: float, fim: float, s_mm: float) -> int:
        """Estribos que contam de ``inicio`` a ``fim`` [m].

        Ref.: ABNT NBR 6118:2023, itens 9.4.2.6.1, 9.5.2.4 e 21.2.1
        [deriv: DER-armadura-transversal-da-emenda-e-da-ancoragem]

        A parte inteira de comprimento/s, e nunca mais do que os que estão
        posicionados ali.
        """
        colocados = sum(inicio - 1.0e-9 <= z <= fim + 1.0e-9 for z in self.cotas)
        return min(numero_de_estribos_no_trecho(fim - inicio, s_mm), colocados)


def dispor_estribos(
    *, ell: float, ell_0: float | None, ell_b_nec: float, h_fend: float,
    phi_t_mm: float, s_base_mm: float, s_corrente_mm: float, s_topo_mm: float,
    z_topo: float, acima_da_emenda: float | None,
) -> DisposicaoDosEstribos:
    """Limites dos trechos e cotas, antes de qualquer conferência.

    Ref.: ABNT NBR 6118:2023, itens 9.4.2.6, 9.5.2.4 e 18.4.3
    [rule: NBR6118-18.4.3-armaduras-transversais-pilarete]
    [req: REQ-PILARETE-25-estribos-por-trecho]

    O TOPO cobre a ancoragem das barras e o trecho de fendilhamento
    (``h_fend``, zero quando não há).
    """
    fim_da_base, inicio_do_topo = limites_dos_trechos(
        ell=ell, ell_0=ell_0, ell_topo=min(max(ell_b_nec, h_fend), ell),
        s_base_mm=s_base_mm, s_topo_mm=s_topo_mm)
    trechos = tuple(
        TrechoDeEstribos(nome=nome, z_inicio=inicio, z_fim=fim,
                         phi_t_mm=phi_t_mm, s_mm=s_mm, exigencias=())
        for nome, inicio, fim, s_mm in (
            (BASE, 0.0, fim_da_base, s_base_mm),
            (CORRENTE, fim_da_base, inicio_do_topo, s_corrente_mm),
            (TOPO, inicio_do_topo, ell, s_topo_mm)))
    return DisposicaoDosEstribos(
        fim_da_base=fim_da_base, inicio_do_topo=inicio_do_topo,
        cotas=cotas_dos_estribos(trechos, z_topo=z_topo,
                                 acima_da_emenda=acima_da_emenda))


def montar(
    *,
    ell: float,
    ell_0: float | None,
    ell_b_nec: float,
    phi_t_mm: float,
    area_do_ramo: float,
    s_base_mm: float,
    s_corrente_mm: float,
    s_topo_mm: float,
    disposicao: DisposicaoDosEstribos,
    secao: ExigenciasDaSecao,
    area_de_uma_barra: float,
    f_yd_MPa: float,
    f_ywd_MPa: float,
    ancoragem_dispensada: bool,
    fendilhamento: ResultadoFendilhamento,
) -> tuple[TrechoDeEstribos, ...]:
    """Os trechos com tudo que cada um tem de atender. SEM_EMENDA: sem BASE.

    Ref.: ABNT NBR 6118:2023, itens 9.4.2.6.1, 9.5.2.4 (Figura 9.5), 17.4.1.1.1,
    17.5.1.2, 17.7.2.3, 18.3.3.2, 18.4.3 e 21.2.1
    [rule: NBR6118-9.4.2.6-armadura-transversal-na-ancoragem]
    [rule: NBR6118-9.5.2.4.2-armadura-transversal-na-emenda]
    [rule: NBR6118-17.7.2-cortante-com-torcao]
    [deriv: DER-soma-de-cortante-e-torcao-por-ramo-externo]
    [deriv: DER-armadura-transversal-da-emenda-e-da-ancoragem]
    [req: REQ-PILARETE-25-estribos-por-trecho]

    ``ell_0`` é ``None`` quando as barras descem inteiras. Áreas em m²,
    comprimentos em m, espaçamentos em mm.
    """
    f_ywd = min(f_ywd_MPa, TETO_F_YWD_MPA)
    fim_da_base = disposicao.fim_da_base
    inicio_do_topo = disposicao.inicio_do_topo

    def _comuns(s_mm: float, distancia_mm: float) -> list[ExigenciaDoTrecho]:
        do_ramo = area_do_ramo * 1000.0 / s_mm * 1e4
        lista = [ExigenciaDoTrecho(
            "Espaçamento máximo do estribo", secao.item_do_s_max,
            secao.s_max_mm, s_mm, "mm", e_maximo=True)]
        if secao.por_ramo > 0.0:
            com_torcao = secao.A90_por_s > 0.0
            lista.append(ExigenciaDoTrecho(
                ("Ramo do estribo, cortante mais torção" if com_torcao
                 else "Ramo do estribo, cortante"),
                "17.7.2.3" if com_torcao else "17.4.2.2",
                secao.por_ramo * 1e4, do_ramo, "cm²/m"))
        if secao.A_sw_por_s_minima is not None:
            lista.append(ExigenciaDoTrecho(
                (MINIMA_NO_ESTRIBO_EXTERNO if secao.minima_so_no_externo
                 else MINIMA_NOS_RAMOS_DO_CORTANTE),
                "17.5.1.2" if secao.A90_por_s > 0.0 else "17.4.1.1.1",
                secao.A_sw_por_s_minima * 1e4,
                do_ramo * secao.ramos_da_minima, "cm²/m"))
        if secao.s_t_max_mm is not None:
            lista.append(ExigenciaDoTrecho(
                DISTANCIA_ENTRE_RAMOS, "18.3.3.2", secao.s_t_max_mm,
                distancia_mm, "mm", e_maximo=True))
        return lista

    trechos = []
    if ell_0 is not None:
        por_terco = area_transversal_por_terco_da_emenda(
            area_de_uma_barra=area_de_uma_barra, f_yd_MPa=f_yd_MPa,
            f_ywd_MPa=f_ywd)
        trechos.append(TrechoDeEstribos(
            nome=BASE, z_inicio=0.0, z_fim=fim_da_base, phi_t_mm=phi_t_mm,
            s_mm=s_base_mm, exigencias=(
                *_comuns(s_base_mm, secao.distancia_entre_ramos_na_emenda_mm),
                ExigenciaDoTrecho(
                    "Espaçamento dos estribos na emenda", "Figura 9.5",
                    ESPACAMENTO_MAXIMO_NA_EMENDA_MM, s_base_mm, "mm",
                    e_maximo=True),
                ExigenciaDoTrecho(
                    "Estribos em cada terço da emenda", "9.5.2.4",
                    por_terco * 1e4,
                    min(disposicao.quantos(0.0, ell_0 / 3.0, s_base_mm),
                        disposicao.quantos(2.0 * ell_0 / 3.0, ell_0, s_base_mm))
                    * area_do_ramo * 1e4, "cm²"))))
    trechos.append(TrechoDeEstribos(
        nome=CORRENTE, z_inicio=fim_da_base, z_fim=inicio_do_topo,
        phi_t_mm=phi_t_mm, s_mm=s_corrente_mm,
        exigencias=tuple(_comuns(s_corrente_mm,
                                 secao.distancia_entre_ramos_mm))))

    do_topo = _comuns(s_topo_mm, secao.distancia_entre_ramos_mm)
    if not ancoragem_dispensada:
        do_topo.append(ExigenciaDoTrecho(
            "Estribos na ancoragem das barras", "9.4.2.6.1",
            area_transversal_da_ancoragem(
                area_de_uma_barra=area_de_uma_barra, f_yd_MPa=f_yd_MPa,
                f_ywd_MPa=f_ywd) * 1e4,
            disposicao.quantos(max(ell - ell_b_nec, 0.0), ell, s_topo_mm)
            * area_do_ramo * 1e4, "cm²"))
    for conta in fendilhamento.direcoes:
        do_topo.append(ExigenciaDoTrecho(
            f"Fendilhamento na direção de {conta.direcao}", "21.2.1",
            conta.area_exigida * 1e4, conta.area_existente * 1e4, "cm²"))
    trechos.append(TrechoDeEstribos(
        nome=TOPO, z_inicio=inicio_do_topo, z_fim=ell, phi_t_mm=phi_t_mm,
        s_mm=s_topo_mm, exigencias=tuple(do_topo)))
    return tuple(trechos)
