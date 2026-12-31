"""Onde fica cada barra, cada estribo e cada grampo do pilarete, para o desenho.

Ref.: ABNT NBR 6118:2023, itens 9.4.6.1, 9.5.2.4.2, 18.2.4 e 18.4.3,
p. 40, 44, 147 e 153
[rule: NBR6118-9.4.6.1-gancho-e-dobra-do-estribo]
[rule: NBR6118-9.5.2.4.2-armadura-transversal-na-emenda]
[rule: NBR6118-18.2.4-protecao-contra-flambagem-das-barras]
[rule: NBR6118-18.4.3-armaduras-transversais-pilarete]
[req: REQ-PILARETE-25-estribos-por-trecho]
[req: REQ-PILARETE-26-escolha-das-barras-e-dos-estribos]

Nenhuma verificação sai daqui: é a tradução, em coordenadas, do que
``verificar_pilarete`` já conferiu.

EIXOS. ``pos_h`` e ``pos_b`` como em ``BarraLongitudinal``: a partir de uma
borda da seção, em metros. ``z`` a partir do TOPO DA SAPATA, para cima;
negativo é dentro da sapata.

SEM BARRAS EM CONFLITO, e é por isso que:

* a espera fica encostada na barra do pilarete, na mesma camada, sempre para o
  mesmo lado do contorno: cada vão perde um diâmetro só, como a conferência do
  espaçamento livre na emenda supõe;
* o grampo passa do lado oposto ao da espera e um diâmetro abaixo do estribo;
* na emenda, o gancho dá a volta na barra e na espera, e o estribo interno
  abre um diâmetro de cada lado para abraçar as esperas;
* a barra fica afastada do canto do estribo o que a dobra pede.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from functools import cache

from calc_core.estrutural.pilarete.detalhamento import (
    GANCHO_DO_ESTRIBO_GRAUS,
    Grampo,
    ponta_do_gancho_mm,
)
from calc_core.estrutural.pilarete.ramos import EstriboInterno, RamosDoEstribo
from calc_core.estrutural.pilarete.secao import BarraLongitudinal
from calc_core.estrutural.pilarete.torcao import ordem_no_contorno
from calc_core.estrutural.pilarete.trechos import BASE, TrechoDeEstribos
from calc_core.sapata_isolada.materiais import massa_linear

__all__ = [
    "ESPERA",
    "PILARETE",
    "ArmaduraPosicionada",
    "BarraPosicionada",
    "Contorno",
    "EstribosDoTrecho",
    "GrampoPosicionado",
    "cotas_dos_estribos",
    "posicionar",
]

PILARETE = "PILARETE"
ESPERA = "ESPERA"

PRIMEIRO_ESTRIBO_M = 0.05
"""Altura do primeiro estribo sobre a sapata [m]. Critério de desenho."""

FOLGA_MINIMA_M = 0.04
"""Entre dois estribos seguidos cabem os dois do duplo e os grampos das duas
direções: 4·phi_t, e no mínimo isto. Critério de desenho."""

Ponto = tuple[float, float]


@dataclass(frozen=True)
class BarraPosicionada:
    """Uma barra longitudinal ou uma espera.

    Ref.: ABNT NBR 6118:2023, itens 9.5.2 e 18.4.2, p. 43 e 153
    [req: REQ-PILARETE-26-escolha-das-barras-e-dos-estribos]
    """

    papel: str
    """:data:`PILARETE` ou :data:`ESPERA`."""
    indice: int
    """Posição na tupla ``barras``; a espera leva o índice da barra que emenda."""
    pos_h: float
    pos_b: float
    z_inicio: float
    z_fim: float
    phi_mm: float

    @property
    def comprimento(self) -> float:
        """Trecho reto [m]; a dobra dentro da sapata é do módulo da sapata.

        Ref.: ABNT NBR 6118:2023, item 9.4.2.5, p. 38
        [rule: NBR6118-9.4.2.5-lb-necessario]
        [req: REQ-PILARETE-26-escolha-das-barras-e-dos-estribos]
        """
        return self.z_fim - self.z_inicio


@dataclass(frozen=True)
class GrampoPosicionado:
    """Um grampo na seção.

    Ref.: ABNT NBR 6118:2023, item 18.2.4 e Figura 18.2, p. 147 (Emenda 1)
    [rule: NBR6118-18.2.4-protecao-contra-flambagem-das-barras]
    """

    barras: tuple[int, int]
    direcao: str
    eixo: tuple[Ponto, Ponto]
    """Trecho reto, de uma barra à outra [m]."""
    pontas: tuple[tuple[Ponto, Ponto], tuple[Ponto, Ponto]]
    """Início e fim da ponta reta de cada gancho [m]."""
    abaixo_do_estribo_m: float
    comprimento: float
    """Comprimento de corte [m]."""


@dataclass(frozen=True)
class Contorno:
    """Um estribo retangular fechado, na seção.

    Ref.: ABNT NBR 6118:2023, itens 9.4.6.1 e 18.4.3, p. 40 e 153
    [rule: NBR6118-9.4.6.1-gancho-e-dobra-do-estribo]
    """

    contorno: tuple[Ponto, Ponto, Ponto, Ponto]
    """Eixo, canto a canto [m]."""
    pontas: tuple[tuple[Ponto, Ponto], tuple[Ponto, Ponto]]
    """Início e fim da ponta reta de cada gancho [m]."""
    comprimento: float
    """Comprimento de corte [m]."""


@dataclass(frozen=True)
class EstribosDoTrecho:
    """Os estribos e os grampos de um trecho da altura.

    Ref.: ABNT NBR 6118:2023, itens 9.4.6.1 e 18.4.3, p. 40 e 153
    [req: REQ-PILARETE-25-estribos-por-trecho]
    """

    trecho: str
    z_inicio: float
    z_fim: float
    phi_t_mm: float
    s_mm: float
    cotas: tuple[float, ...]
    """z de cada estribo [m], de baixo para cima."""
    cota_dentro_da_sapata: float | None
    """O estribo a 4·phi abaixo da emenda comprimida (z negativo) [m]."""
    contorno: tuple[Ponto, Ponto, Ponto, Ponto]
    """Eixo do estribo retangular fechado, canto a canto [m]."""
    raio_de_dobra_mm: float
    """Raio INTERNO nos cantos: metade do pino de 9.4.6.1."""
    gancho_graus: float
    ponta_do_gancho_mm: float
    pontas: tuple[tuple[Ponto, Ponto], tuple[Ponto, Ponto]]
    comprimento: float
    """Comprimento de corte de um estribo [m]."""
    grampos: tuple[GrampoPosicionado, ...]
    gancho_envolve_a_espera: bool
    interno: Contorno | None
    """O segundo estribo, no estribo duplo (4 ramos)."""
    interno_acima_do_externo_m: float
    """O interno vai encostado em cima do externo: soma-se a cada cota [m]."""

    @property
    def quantidade(self) -> int:
        """Número de estribos do trecho, com o de dentro da sapata. O duplo
        conta um.

        Ref.: ABNT NBR 6118:2023, item 18.4.3, p. 153
        [rule: NBR6118-18.4.3-armaduras-transversais-pilarete]
        [req: REQ-PILARETE-25-estribos-por-trecho]
        """
        return len(self.cotas) + (self.cota_dentro_da_sapata is not None)


@dataclass(frozen=True)
class ArmaduraPosicionada:
    """Tudo que o desenho 3D e a lista de aço precisam.

    Ref.: ABNT NBR 6118:2023, itens 18.4.2 e 18.4.3, p. 153
    [req: REQ-PILARETE-26-escolha-das-barras-e-dos-estribos]
    """

    barras: tuple[BarraPosicionada, ...]
    estribos: tuple[EstribosDoTrecho, ...]

    @property
    def massa_longitudinal_kg(self) -> float:
        """Barras e esperas, com o trecho reto dentro da sapata [kg], a 7850 kg/m³.

        Ref.: ABNT NBR 6118:2023, item 18.4, p. 153
        [rule: NBR6118-18.4.3-armaduras-transversais-pilarete]
        [req: REQ-PILARETE-26-escolha-das-barras-e-dos-estribos]
        """
        return sum(barra.comprimento * massa_linear(barra.phi_mm)
                   for barra in self.barras)

    @property
    def massa_transversal_kg(self) -> float:
        """Estribos e grampos, com os ganchos [kg], a 7850 kg/m³.

        Ref.: ABNT NBR 6118:2023, item 18.4, p. 153
        [rule: NBR6118-18.4.3-armaduras-transversais-pilarete]
        [req: REQ-PILARETE-26-escolha-das-barras-e-dos-estribos]
        """
        return sum(
            conjunto.quantidade * massa_linear(conjunto.phi_t_mm)
            * (conjunto.comprimento
               + (conjunto.interno.comprimento if conjunto.interno else 0.0)
               + sum(grampo.comprimento for grampo in conjunto.grampos))
            for conjunto in self.estribos)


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


def _ponta(centro: Ponto, sentido: Ponto, lado: Ponto, afastamento: float,
           ponta_m: float) -> tuple[Ponto, Ponto]:
    """Ponta reta que sai de uma volta de raio ``afastamento`` em ``centro``."""
    x = centro[0] + afastamento * lado[0]
    y = centro[1] + afastamento * lado[1]
    return (x, y), (x + ponta_m * sentido[0], y + ponta_m * sentido[1])


def _deslocamentos(barras: tuple[BarraLongitudinal, ...],
                   phi: float) -> list[Ponto]:
    """Da barra à sua espera: um diâmetro, sempre no mesmo sentido do contorno."""
    ordem = ordem_no_contorno(barras)
    desloca = [(0.0, 0.0)] * len(barras)
    for k, indice in enumerate(ordem):
        seguinte = barras[ordem[(k + 1) % len(ordem)]]
        atual = barras[indice]
        dh, db = seguinte.pos_h - atual.pos_h, seguinte.pos_b - atual.pos_b
        comprimento = math.hypot(dh, db)
        desloca[indice] = (phi * dh / comprimento, phi * db / comprimento)
    return desloca


def _posicionar_grampo(
    grampo: Grampo, *, barras: tuple[BarraLongitudinal, ...],
    desloca: list[Ponto], envolve: bool, raio: float, phi_t: float,
    ponta_m: float, raio_de_dobra: float,
) -> GrampoPosicionado:
    diagonal = math.sqrt(0.5)
    transversal = 1 if grampo.direcao == "h" else 0
    extremos, pontas = [], []
    # O grampo passa do lado contrário ao da espera. Se os lados das duas
    # barras são opostos, o trecho reto é a tangente que cruza entre elas.
    lados = [-1.0 if desloca[indice][transversal] > 0.0 else 1.0
             for indice in grampo.barras]
    centros = [(barras[indice].pos_h, barras[indice].pos_b)
               for indice in grampo.barras]
    inclina = (lados[0] - lados[1]) * raio / math.dist(*centros)
    for posicao, indice in enumerate(grampo.barras):
        centro, lado = centros[posicao], lados[posicao]
        reto = [centro[0], centro[1]]
        reto[1 - transversal] += lado * raio * inclina
        reto[transversal] += lado * raio * math.sqrt(1.0 - inclina ** 2)
        extremos.append((reto[0], reto[1]))
        para_dentro = 1.0 if posicao == 0 else -1.0
        volta = ((centro[0] + desloca[indice][0], centro[1] + desloca[indice][1])
                 if envolve else centro)
        sentido, normal = [0.0, 0.0], [0.0, 0.0]
        sentido[1 - transversal] = para_dentro * diagonal
        sentido[transversal] = -lado * diagonal
        normal[1 - transversal] = -para_dentro * diagonal
        normal[transversal] = -lado * diagonal
        pontas.append(_ponta(volta, (sentido[0], sentido[1]),
                             (normal[0], normal[1]), raio, ponta_m))
    reto_m = math.dist(extremos[0], extremos[1])
    ordem_de_altura = 1.0 if grampo.direcao == "h" else 2.0
    return GrampoPosicionado(
        barras=grampo.barras, direcao=grampo.direcao,
        eixo=(extremos[0], extremos[1]), pontas=(pontas[0], pontas[1]),
        abaixo_do_estribo_m=ordem_de_altura * phi_t,
        comprimento=(reto_m + 2.0 * ponta_m + 2.0 * math.radians(
            GANCHO_DO_ESTRIBO_GRAUS) * max(raio, raio_de_dobra + phi_t / 2.0)))


def _fechado(
    h: tuple[float, float], b: tuple[float, float], *, canto: Ponto,
    raio_do_eixo: float, volta: float, ponta_m: float, desvio: Ponto,
) -> Contorno:
    """Estribo retangular com os ganchos em um canto.

    ``canto``: (±1, ±1), o sentido de quem entra na seção a partir dele.
    ``desvio``: quanto cada gancho se afasta para passar depois da espera, em
    cada direção. ``volta``: raio do eixo do gancho.
    """
    diagonal = math.sqrt(0.5)
    ih, ib = canto
    centro = ((h[0] if ih > 0 else h[1]) + ih * volta,
              (b[0] if ib > 0 else b[1]) + ib * volta)
    sentido = (ih * diagonal, ib * diagonal)
    pontas = (
        _ponta((centro[0], centro[1] + ib * desvio[1]), sentido,
               (-ih * diagonal, ib * diagonal), volta, ponta_m),
        _ponta((centro[0] + ih * desvio[0], centro[1]), sentido,
               (ih * diagonal, -ib * diagonal), volta, ponta_m))
    return Contorno(
        contorno=((h[0], b[0]), (h[1], b[0]), (h[1], b[1]), (h[0], b[1])),
        pontas=pontas,
        comprimento=(2.0 * (h[1] - h[0] + b[1] - b[0]) - 8.0 * raio_do_eixo
                     + 3.0 * math.pi / 2.0 * raio_do_eixo
                     + 2.0 * math.radians(GANCHO_DO_ESTRIBO_GRAUS) * raio_do_eixo
                     + 2.0 * ponta_m))


def posicionar(
    *,
    ell: float,
    barras: tuple[BarraLongitudinal, ...],
    phi_longitudinal_mm: float,
    phi_t_mm: float,
    diametro_do_pino_mm: float,
    cobrimento_do_topo_mm: float,
    ell_b_nec: float,
    ell_0: float | None,
    emenda_comprimida: bool,
    trechos: tuple[TrechoDeEstribos, ...],
    grampos: tuple[Grampo, ...],
    ramos: RamosDoEstribo,
    recuo_mm: float,
) -> ArmaduraPosicionada:
    """Coordenadas de barras, esperas, estribos e grampos.

    Ref.: ABNT NBR 6118:2023, itens 9.4.2.5, 9.4.6.1, 9.5.2.4.2, 18.2.4 e
    18.4.3, p. 38, 40, 44, 147 e 153
    [rule: NBR6118-9.4.2.5-lb-necessario]
    [rule: NBR6118-9.4.6.1-gancho-e-dobra-do-estribo]
    [rule: NBR6118-9.5.2.4.2-armadura-transversal-na-emenda]
    [deriv: DER-recuo-da-barra-pela-dobra-do-estribo]
    [req: REQ-PILARETE-25-estribos-por-trecho]
    [req: REQ-PILARETE-30-barra-de-canto-e-dobra-do-estribo]

    Com emenda, a barra do pilarete começa no topo da sapata e a espera vai de
    ell_b,nec dentro da sapata até ell_0 acima. Sem emenda, a própria barra
    desce ell_b,nec. Se isso cabe na sapata, quem confere é o módulo dela.
    """
    phi, phi_t = phi_longitudinal_mm / 1000.0, phi_t_mm / 1000.0
    raio = (phi + phi_t) / 2.0
    ponta_mm = ponta_do_gancho_mm(phi_t_mm)
    topo_da_barra = ell - cobrimento_do_topo_mm / 1000.0
    base_da_barra = 0.0 if ell_0 is not None else -ell_b_nec
    desloca = _deslocamentos(barras, phi)

    posicionadas = [BarraPosicionada(
        papel=PILARETE, indice=indice, pos_h=barra.pos_h, pos_b=barra.pos_b,
        z_inicio=base_da_barra, z_fim=topo_da_barra,
        phi_mm=phi_longitudinal_mm) for indice, barra in enumerate(barras)]
    if ell_0 is not None:
        posicionadas.extend(BarraPosicionada(
            papel=ESPERA, indice=indice, pos_h=barra.pos_h + desloca[indice][0],
            pos_b=barra.pos_b + desloca[indice][1], z_inicio=-ell_b_nec,
            z_fim=min(ell_0, topo_da_barra), phi_mm=phi_longitudinal_mm)
            for indice, barra in enumerate(barras))

    # Eixo do estribo: por fora das barras extremas, com a folga da dobra.
    fora = raio + recuo_mm / 1000.0
    em_h = [barra.pos_h for barra in barras]
    em_b = [barra.pos_b for barra in barras]
    lados_h = (min(em_h) - fora, max(em_h) + fora)
    lados_b = (min(em_b) - fora, max(em_b) + fora)
    raio_do_eixo = diametro_do_pino_mm / 2000.0 + phi_t / 2.0
    volta = max(raio_do_eixo, raio)

    def _externo(na_emenda: bool) -> Contorno:
        # A espera da barra deste canto fica na direção de h: o gancho desse
        # lado sai depois dela.
        return _fechado(lados_h, lados_b, canto=(1.0, 1.0),
                        raio_do_eixo=raio_do_eixo, volta=volta,
                        ponta_m=ponta_mm / 1000.0,
                        desvio=(phi if na_emenda else 0.0, 0.0))

    def _interno(interno: EstriboInterno, na_emenda: bool) -> Contorno:
        eixos = interno.eixos_na_emenda if na_emenda else interno.eixos
        desvio = phi if na_emenda else 0.0
        comum = {"raio_do_eixo": raio_do_eixo, "volta": volta,
                 "ponta_m": ponta_mm / 1000.0}
        if ramos.direcao == "h":
            return _fechado(lados_h, eixos, canto=(1.0, 1.0),
                            desvio=(0.0, desvio), **comum)
        return _fechado(eixos, lados_b, canto=(-1.0, 1.0),
                        desvio=(desvio, 0.0), **comum)

    @cache  # os trechos sem espera têm os mesmos grampos
    def _grampos(envolve: bool) -> tuple[GrampoPosicionado, ...]:
        return tuple(_posicionar_grampo(
            grampo, barras=barras, desloca=desloca, envolve=envolve,
            raio=raio, phi_t=phi_t, ponta_m=ponta_mm / 1000.0,
            raio_de_dobra=diametro_do_pino_mm / 2000.0) for grampo in grampos)

    dentro = acima = None
    if ell_0 is not None and emenda_comprimida:
        dentro = -4.0 * phi
        acima = ell_0 + 4.0 * phi
    # O último estribo, com o interno em cima, não passa da ponta da barra.
    cotas = cotas_dos_estribos(
        trechos, z_topo=topo_da_barra - (1.5 if ramos.interno else 0.5) * phi_t,
        acima_da_emenda=acima)
    conjuntos = []
    for posicao, trecho in enumerate(trechos):
        if trecho.comprimento <= 1.0e-9:
            continue
        ultimo = all(outro.comprimento <= 1.0e-9
                     for outro in trechos[posicao + 1:])
        envolve = trecho.nome == BASE
        externo = _externo(envolve)
        conjuntos.append(EstribosDoTrecho(
            trecho=trecho.nome, z_inicio=trecho.z_inicio, z_fim=trecho.z_fim,
            phi_t_mm=trecho.phi_t_mm, s_mm=trecho.s_mm,
            cotas=tuple(z for z in cotas if trecho.z_inicio <= z
                        and (z < trecho.z_fim or ultimo)),
            cota_dentro_da_sapata=dentro if trecho.nome == BASE else None,
            contorno=externo.contorno, raio_de_dobra_mm=diametro_do_pino_mm / 2.0,
            gancho_graus=GANCHO_DO_ESTRIBO_GRAUS, ponta_do_gancho_mm=ponta_mm,
            pontas=externo.pontas, comprimento=externo.comprimento,
            grampos=_grampos(envolve),
            gancho_envolve_a_espera=envolve,
            interno=(_interno(ramos.interno, envolve) if ramos.interno
                     else None),
            interno_acima_do_externo_m=phi_t))
    return ArmaduraPosicionada(barras=tuple(posicionadas),
                               estribos=tuple(conjuntos))
