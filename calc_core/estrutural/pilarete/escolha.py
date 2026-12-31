"""Escolha das barras e dos estribos do pilarete.

Ref.: ABNT NBR 6118:2023, itens 17.2 a 17.7, 18.2.4 e 18.4, p. 120-154
[rule: NBR6118-17.2.1-envoltoria-criterio-de-seguranca]
[rule: NBR6118-18.4.2-armaduras-longitudinais-pilarete]
[rule: NBR6118-18.4.3-armaduras-transversais-pilarete]
[req: REQ-PILARETE-26-escolha-das-barras-e-dos-estribos]

NENHUMA CONTA DE VERIFICAÇÃO SAI DAQUI. Cada tentativa vira uma entrada
completa e passa pela mesma :func:`verificar_pilarete`; só entra na lista a
que sai ATENDIDO. A única regra própria é um critério do programa: quando a
soma do cortante com a torção passa de 0,67, o espaçamento máximo do estribo é
o mais severo de 18.3.3.2 (REQ-PILARETE-23, item 5).

Escolher não é verificar: a opção adotada vira dado de entrada, e o veredito
sai de uma verificação nova.
"""
from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from dataclasses import MISSING, dataclass, fields, replace
from typing import Any

from calc_core.estrutural.dominio import (
    DECLARADO_PELO_USUARIO,
    ESCOPO_DESTA_VERSAO,
    RecusaForaDeDominio,
    numero,
)
from calc_core.estrutural.pilarete.classificacao import (
    FAIXA_A_ELEMENTO_LINEAR,
    classificar_faixa,
)
from calc_core.estrutural.pilarete.detalhamento import recuo_pela_dobra_mm
from calc_core.estrutural.pilarete.elemento import (
    DO_PROGRAMA,
    DadosDoPilarete,
    ResultadoPilarete,
    verificar_pilarete,
)
from calc_core.estrutural.pilarete.entradas import (
    conferir_normal_com_gama_f_1,
    exigir_entradas_possiveis,
    exigir_numero_no_limite,
)
from calc_core.estrutural.pilarete.geometria import (
    espacamentos_entre_eixos_pelas_barras,
)
from calc_core.estrutural.pilarete.ligacao import COM_EMENDA
from calc_core.estrutural.pilarete.ramos import (
    BARRAS_NA_FACE_PARA_O_DUPLO,
    ESTRIBO_DUPLO,
    ESTRIBO_SIMPLES,
)
from calc_core.estrutural.pilarete.secao import BarraLongitudinal
from calc_core.estrutural.pilarete.trechos import (
    BASE,
    CORRENTE,
    DISTANCIA_ENTRE_RAMOS,
    MINIMA_NOS_RAMOS_DO_CORTANTE,
    TOPO,
)
from calc_core.sapata_isolada.materiais import Aco, area_barra

__all__ = [
    "CAMPOS_DA_ARMADURA",
    "CriteriosDaBusca",
    "OpcaoDeArmadura",
    "ResultadoDaEscolha",
    "barras_no_contorno",
    "escolher_armaduras",
]

CAMPOS_DA_ARMADURA: tuple[str, ...] = (
    "phi_longitudinal_mm", "numero_de_barras", "espacamento_entre_eixos_mm",
    "barras", "phi_t_mm", "s_estribo_mm", "s_estribo_base_mm",
    "s_estribo_topo_mm", "numero_de_ramos", "origem_das_posicoes", "A_sw_por_s", "A_s_calculada",
    "aceite_compressao_com_torcao")
"""Campos de ``DadosDoPilarete`` que a busca preenche: não entram nos dados."""

INTERNO_NA_EMENDA = "Espaço para o estribo interno na emenda"

_O_DUPLO_RESOLVE = {
    DISTANCIA_ENTRE_RAMOS, "Cortante, estribos (V_Rd3)",
    "Ramo do estribo, cortante", "Ramo do estribo, cortante mais torção",
    MINIMA_NOS_RAMOS_DO_CORTANTE}
"""Só estas falhas justificam tentar quatro ramos (REQ-PILARETE-26). A mínima
do estribo externo não está aqui: o interno não conta nela."""

SOMA_COM_ESPACAMENTO_SEVERO = "Espaçamento do estribo com a soma acima de 0,67"

_RECUSAS_DA_ARMADURA = {
    "N_Sd": "Flexocompressão",
    "he": "Seção pequena para a torção",
    "phi_mm": "Bitola das barras (10 mm a b/8)",
    "phi_longitudinal_mm": "Bitola das barras (10 mm a b/8)",
    "barras": "Lugar para o grampo entre as barras",
}
"""Recusas que outra armadura resolve. As demais são dos dados e sobem."""

_NAO_MELHORAM_COM_ESTRIBO_MAIS_GROSSO = {
    "Flexocompressão": 1.02,
    "Armadura longitudinal mínima": 1.02,
    "Compressão com torção": 1.10,
}
"""Aproveitamento acima do qual não se tenta o mesmo arranjo com outro estribo.

Engrossar o estribo empurra a barra poucos milímetros para dentro, e isso muda
esses números em menos do que a folga daqui. Só poupa tempo: nenhuma armadura é
aceita por este caminho.
"""


MAIOR_LADO_DA_BUSCA_M = 2.0
"""Com 2 m a busca já leva dezenas de segundos; com 3 m passa de um minuto."""

_LIMITES_DOS_CRITERIOS = {
    "bitolas_das_barras_mm": (8.0, 40.0),
    "bitolas_dos_estribos_mm": (3.0, 20.0),
    "espacamentos_mm": (25.0, 1000.0),
}
"""Do menor ao maior valor que a busca aceita experimentar [mm]."""


@dataclass(frozen=True)
class CriteriosDaBusca:
    """O que a busca experimenta. NÃO é da Norma: é do projetista, e editável.

    Ref.: critério do programa, dentro dos limites da ABNT NBR 6118:2023, 18.4
    [req: REQ-PILARETE-26-escolha-das-barras-e-dos-estribos]

    Fixos: uma bitola de barra só, arranjo simétrico, todas as barras no
    contorno. O estribo duplo só é tentado quando o simples não passa pela
    distância entre ramos ou pela área.
    """

    bitolas_das_barras_mm: tuple[float, ...] = (10.0, 12.5, 16.0, 20.0, 25.0)
    bitolas_dos_estribos_mm: tuple[float, ...] = (5.0, 6.3, 8.0, 10.0)
    espacamentos_mm: tuple[float, ...] = (75.0, 100.0, 125.0, 150.0, 175.0, 200.0)
    maximo_de_opcoes: int = 4
    estribo_duplo: bool = True
    """False: só estribo simples, de dois ramos."""

    def __post_init__(self) -> None:
        for nome in ("bitolas_das_barras_mm", "bitolas_dos_estribos_mm",
                     "espacamentos_mm"):
            valores = getattr(self, nome)
            if not valores:
                raise RecusaForaDeDominio(
                    parametro=nome, valor=valores,
                    intervalo="pelo menos um valor",
                    fonte="critério da busca, escolhido pelo projetista",
                    forca=DECLARADO_PELO_USUARIO,
                    apoio_no_ruleset="REQ-PILARETE-26-escolha-das-barras-e-dos-"
                                     "estribos")
            minimo, maximo = _LIMITES_DOS_CRITERIOS[nome]
            for valor in valores:
                exigir_numero_no_limite(nome, valor, minimo, maximo, "mm")
        exigir_numero_no_limite("maximo_de_opcoes", self.maximo_de_opcoes,
                                1, 100, inteiro=True)


@dataclass(frozen=True)
class OpcaoDeArmadura:
    """Uma armadura que passou em ``verificar_pilarete``.

    Ref.: ABNT NBR 6118:2023, itens 18.4.2 e 18.4.3, p. 153
    [req: REQ-PILARETE-26-escolha-das-barras-e-dos-estribos]
    """

    dados: DadosDoPilarete
    """Entrada completa: verificar de novo com ela dá os mesmos números."""
    resultado: ResultadoPilarete
    barras_por_face_na_direcao_h: int
    """Barras em cada face paralela a h, contando os cantos."""
    barras_por_face_na_direcao_b: int

    @property
    def A_s(self) -> float:
        """Área de aço longitudinal [m²].

        Ref.: ABNT NBR 6118:2023, item 17.3.5.3, p. 133
        [rule: NBR6118-17.3.5.3-armaduras-limite-pilarete]
        """
        return self.resultado.armadura_longitudinal.A_s_adotada

    @property
    def taxa(self) -> float:
        """A_s/A_c [adimensional].

        Ref.: ABNT NBR 6118:2023, item 17.3.5.3, p. 133
        [rule: NBR6118-17.3.5.3-armaduras-limite-pilarete]
        """
        return self.A_s / (self.dados.h_secao * self.dados.b_secao)

    @property
    def indice_de_flexocompressao(self) -> float:
        """O maior dos dois índices de 17.2 [adimensional]; atende até 1.

        Ref.: ABNT NBR 6118:2023, item 17.2.1, p. 120
        [rule: NBR6118-17.2.1-envoltoria-criterio-de-seguranca]
        """
        normal = self.resultado.elu_normal
        return max(normal.indice_A_par_solicitante,
                   normal.indice_B_envoltoria_minima)

    @property
    def soma_cortante_e_torcao(self) -> float | None:
        """V_Sd/V_Rd2 + T_Sd/T_Rd2; ``None`` na FAIXA B, sem cortante na conta.

        Ref.: ABNT NBR 6118:2023, item 17.7.2.2, p. 145
        [rule: NBR6118-17.7.2-cortante-com-torcao]
        """
        r = self.resultado
        if r.torcao is not None:
            return r.torcao.soma
        if r.elu_cortante is not None:
            return r.elu_cortante.plano.V_Sd / r.elu_cortante.V_Rd2_valor
        return None

    @property
    def ell_0(self) -> float | None:
        """Comprimento da emenda [m]; ``None`` sem emenda.

        Ref.: ABNT NBR 6118:2023, item 9.5.2, p. 43-44
        [rule: NBR6118-9.5.2.2-traspasse-de-barras-tracionadas]
        """
        t = self.resultado.traspasse
        return None if t is None else t.ell_0

    @property
    def massa_longitudinal_kg(self) -> float:
        """Barras e esperas [kg].

        Ref.: ABNT NBR 6118:2023, item 18.4.2, p. 153
        [rule: NBR6118-18.4.2-armaduras-longitudinais-pilarete]
        """
        return self.resultado.armadura_posicionada.massa_longitudinal_kg

    @property
    def massa_transversal_kg(self) -> float:
        """Estribos e grampos [kg].

        Ref.: ABNT NBR 6118:2023, item 18.4.3, p. 153
        [rule: NBR6118-18.4.3-armaduras-transversais-pilarete]
        """
        return self.resultado.armadura_posicionada.massa_transversal_kg

    @property
    def aco_transversal_por_metro(self) -> float:
        """Estribo 2·(b + h − 4·c), o interno do duplo e os grampos, no trecho
        corrente [m³/m].

        Ref.: ABNT NBR 6118:2023, item 18.4.3, p. 153
        [rule: NBR6118-18.4.3-armaduras-transversais-pilarete]
        [req: REQ-PILARETE-26-escolha-das-barras-e-dos-estribos]

        Só ordena opções empatadas em área e em número de barras.
        """
        d = self.dados
        c = d.cobrimento_declarado_mm / 1000.0
        comprimento = 2.0 * (d.b_secao + d.h_secao - 4.0 * c)
        interno = self.resultado.ramos.interno
        if interno is not None:
            lado = d.h_secao if self.resultado.ramos.direcao == "h" else d.b_secao
            comprimento += 2.0 * (lado - 2.0 * c + interno.eixos[1]
                                  - interno.eixos[0] + d.phi_t_mm / 1000.0)
        for grampo in self.resultado.grampos:
            lado = d.h_secao if grampo.direcao == "h" else d.b_secao
            comprimento += lado - 2.0 * c
        return area_barra(d.phi_t_mm) * comprimento * 1000.0 / d.s_estribo_mm

    @property
    def governa_barras(self) -> tuple[str, float]:
        """(verificação, aproveitamento) que manda nas barras.

        Ref.: ABNT NBR 6118:2023, itens 17.2.1 e 18.4.2, p. 120 e 153
        [rule: NBR6118-18.4.2-armaduras-longitudinais-pilarete]
        """
        return self.resultado.aproveitamento_das_barras[0]

    @property
    def governa_estribos(self) -> tuple[str, float]:
        """(exigência, aproveitamento) que manda no trecho corrente.

        Ref.: ABNT NBR 6118:2023, item 18.4.3, p. 153
        [rule: NBR6118-18.4.3-armaduras-transversais-pilarete]
        """
        corrente = self.resultado.trecho(CORRENTE)
        assert corrente is not None  # o do meio existe sempre
        exigencia = corrente.governante
        return exigencia.nome, exigencia.razao

    @property
    def ordem(self) -> tuple[float, int, float, float]:
        """Chave de comparação: a menor é a melhor.

        Ref.: critério do programa (ABNT NBR 6118:2023, 18.4, dá só limites)
        [rule: NBR6118-18.4.2-armaduras-longitudinais-pilarete]
        [req: REQ-PILARETE-26-escolha-das-barras-e-dos-estribos]
        """
        return (round(self.A_s, 10), self.dados.numero_de_barras,
                round(self.aco_transversal_por_metro, 12),
                self.indice_de_flexocompressao)


@dataclass(frozen=True)
class ResultadoDaEscolha:
    """Até quatro opções, ou nenhuma e o motivo.

    Ref.: ABNT NBR 6118:2023, itens 18.4.2 e 18.4.3, p. 153
    [req: REQ-PILARETE-26-escolha-das-barras-e-dos-estribos]
    """

    opcoes: tuple[OpcaoDeArmadura, ...]
    """A primeira é a de menor área; depois, a melhor de cada outra bitola."""
    criterios: CriteriosDaBusca
    tentativas: int
    """Pares de arranjo de barras e bitola de estribo experimentados."""
    eliminacoes: tuple[tuple[str, int], ...]
    """(exigência, quantas tentativas ela eliminou), da maior para a menor."""

    @property
    def principal_motivo(self) -> str:
        """A exigência que mais eliminou tentativas; vazio se nenhuma.

        Ref.: ABNT NBR 6118:2023, item 18.4, p. 153
        [rule: NBR6118-18.4.2-armaduras-longitudinais-pilarete]
        [req: REQ-PILARETE-26-escolha-das-barras-e-dos-estribos]
        """
        return self.eliminacoes[0][0] if self.eliminacoes else ""

    def memorial(self) -> tuple[str, ...]:
        """Critérios da busca e opções achadas, para imprimir.

        Ref.: ABNT NBR 6118:2023, item 18.4, p. 153
        [rule: NBR6118-18.4.2-armaduras-longitudinais-pilarete]
        [req: REQ-PILARETE-26-escolha-das-barras-e-dos-estribos]
        """
        def _lista(valores: tuple[float, ...], divisor: float = 1.0) -> str:
            return "; ".join(f"{numero(valor / divisor, 'g')}" for valor in valores)

        c = self.criterios
        linhas = [
            "Critérios da busca (não são da Norma): barras de "
            f"{_lista(c.bitolas_das_barras_mm)} mm; estribos de "
            f"{_lista(c.bitolas_dos_estribos_mm)} mm, simples"
            + (" ou, se ele não passar, duplos; " if c.estribo_duplo else "; ") +
            f"espaçamentos de {_lista(c.espacamentos_mm, 10.0)} cm; uma bitola "
            "de barra só, arranjo simétrico, todas no contorno. Com a soma do "
            "cortante e da torção acima de 0,67, espaçamento máximo de "
            "0,3·d e 20 cm."
            + (" Com emenda e estribo duplo, descarta-se a opção em que o "
               "estribo interno encosta na espera da barra vizinha."
               if c.estribo_duplo else ""),
        ]
        if not self.opcoes:
            linhas.append(
                "Nenhuma armadura da busca atende. O que mais eliminou opções: "
                f"{self.principal_motivo}.")
        for ordem, opcao in enumerate(self.opcoes, start=1):
            d, r = opcao.dados, opcao.resultado
            estribos = "; ".join(
                f"{t.nome}: {numero(t.phi_t_mm, 'g')} mm a cada {numero(t.s_mm / 10.0, 'g')} cm"
                for t in r.trechos if t.comprimento > 0.0)
            linhas.append(
                f"Opção {ordem}: {d.numero_de_barras} barras de "
                f"{numero(d.phi_longitudinal_mm, 'g')} mm "
                f"({opcao.barras_por_face_na_direcao_h} por face na direção de "
                f"h e {opcao.barras_por_face_na_direcao_b} na de b), "
                f"{numero(opcao.A_s * 1e4, '.2f')} cm² ({numero(opcao.taxa * 100.0, '.2f')} %). "
                f"Estribo {'duplo' if d.numero_de_ramos == ESTRIBO_DUPLO else 'simples'}"
                f", {estribos}; {len(r.grampos)} grampo(s). "
                f"Aço: {numero(opcao.massa_longitudinal_kg, '.1f')} + "
                f"{numero(opcao.massa_transversal_kg, '.1f')} kg. Mandam: "
                f"{opcao.governa_barras[0]} ({numero(opcao.governa_barras[1], '.2f')}) e "
                f"{opcao.governa_estribos[0]} ({numero(opcao.governa_estribos[1], '.2f')}).")
        return tuple(linhas)


def barras_no_contorno(
    *, h_secao: float, b_secao: float, c1: float, por_face_h: int,
    por_face_b: int, phi_mm: float,
) -> tuple[BarraLongitudinal, ...]:
    """Barras iguais e simétricas nas quatro faces, uma em cada canto.

    Ref.: ABNT NBR 6118:2023, item 18.4.2.2, p. 153
    [rule: NBR6118-18.4.2-armaduras-longitudinais-pilarete]
    [req: REQ-PILARETE-26-escolha-das-barras-e-dos-estribos]

    ``por_face_h``: barras em cada face paralela a h, com os cantos.
    """
    def _cotas(lado: float, quantas: int) -> list[float]:
        passo = (lado - 2.0 * c1) / (quantas - 1)
        metade = [c1 + k * passo for k in range(quantas // 2)]
        meio = [lado / 2.0] if quantas % 2 else []
        return metade + meio + [lado - cota for cota in reversed(metade)]

    area = area_barra(phi_mm)
    em_h, em_b = _cotas(h_secao, por_face_h), _cotas(b_secao, por_face_b)
    return tuple(
        BarraLongitudinal(pos_h=h, pos_b=b, area=area)
        for i, h in enumerate(em_h) for j, b in enumerate(em_b)
        if i in (0, por_face_h - 1) or j in (0, por_face_b - 1))


def _conferir_dados(dados: Mapping[str, Any]) -> None:
    """Nada de armadura nos dados, e nada obrigatório faltando."""
    sobram = sorted(set(dados) & set(CAMPOS_DA_ARMADURA))
    conhecidos = {campo.name for campo in fields(DadosDoPilarete)}
    estranhos = sorted(set(dados) - conhecidos)
    faltam = sorted(
        campo.name for campo in fields(DadosDoPilarete)
        if campo.default is MISSING and campo.name not in dados
        and campo.name not in CAMPOS_DA_ARMADURA)
    if not (sobram or estranhos or faltam):
        return
    partes = [f"{rotulo}: {', '.join(nomes)}." for rotulo, nomes in (
        ("São da armadura, quem preenche é a busca", sobram),
        ("Não existem", estranhos), ("Faltam", faltam)) if nomes]
    raise RecusaForaDeDominio(
        parametro="dados da escolha", valor=tuple(sobram + estranhos + faltam),
        intervalo="os campos de DadosDoPilarete, menos os da armadura",
        fonte="ABNT NBR 6118:2023, 18.4, p. 153",
        forca=DECLARADO_PELO_USUARIO,
        apoio_no_ruleset="REQ-PILARETE-26-escolha-das-barras-e-dos-estribos",
        sugestao=" ".join(partes))


def _recusar_faixa_B_com_cortante_ou_torcao(dados: Mapping[str, Any]) -> None:
    """Pilarete baixo só tem proposta sem força horizontal e sem torção."""
    faixa = classificar_faixa(ell=dados["ell"], h_secao=dados["h_secao"],
                              b_secao=dados["b_secao"])
    if faixa.faixa == FAIXA_A_ELEMENTO_LINEAR or not (
            dados["H_x"] or dados["H_y"] or dados.get("T_d")):
        return
    raise RecusaForaDeDominio(
        parametro="razão comprimento/maior dimensão da seção",
        valor=round(faixa.razao_14_4_1, 4),
        intervalo=">= 3,0 quando há força horizontal ou torção",
        fonte="ABNT NBR 6118:2023, 14.4.1, p. 83 — a Norma não traz a conta "
              "do cortante nem a da torção para este pilarete",
        forca=ESCOPO_DESTA_VERSAO,
        apoio_no_ruleset="REQ-PILARETE-26-escolha-das-barras-e-dos-estribos",
        sugestao="O programa não escolhe armaduras para este pilarete: a "
                 "altura é menor que 3 vezes o maior lado e há força "
                 "horizontal ou torção.")


class _Busca:
    """Uma busca: os dados, os critérios e a contagem do que eliminou."""

    def __init__(self, dados: Mapping[str, Any],
                 criterios: CriteriosDaBusca) -> None:
        self.dados = dict(dados)
        self.criterios = criterios
        self.espacamentos = sorted(set(criterios.espacamentos_mm), reverse=True)
        self.categoria = str(Aco(fyk=float(dados["f_yk_estribo_MPa"]),
                                 gamma_s=float(dados["gamma_s"])).categoria)
        self.tentativas = 0
        self.eliminacoes: Counter[str] = Counter()

    def _arranjos(self, phi_mm: float) -> dict[int, list[tuple[int, int]]]:
        """{número de barras: [(por face em h, por face em b)]} que cabem."""
        d = self.dados
        # Só limita a busca: quem confere o espaço livre é a verificação.
        livre = max(20.0, phi_mm, 1.2 * float(d["d_agregado_mm"]))
        emendadas = d.get("emenda_na_base", COM_EMENDA) == COM_EMENDA
        passo = (livre + phi_mm * (2.0 if emendadas else 1.0)) / 1000.0
        borda = 2.0 * (float(d["cobrimento_declarado_mm"]) + phi_mm / 2.0
                       + min(self.criterios.bitolas_dos_estribos_mm)) / 1000.0
        maximos = [max(2, int((float(d[lado]) - borda) / passo + 1.0e-9) + 1)
                   for lado in ("h_secao", "b_secao")]
        por_total: dict[int, list[tuple[int, int]]] = {}
        for em_h in range(2, maximos[0] + 1):
            for em_b in range(2, maximos[1] + 1):
                por_total.setdefault(2 * (em_h + em_b) - 4, []).append(
                    (em_h, em_b))
        return por_total

    def _melhor_da_bitola(self, phi_mm: float) -> OpcaoDeArmadura | None:
        """A de menor área com esta bitola: para no primeiro total que passa."""
        for _, arranjos in sorted(self._arranjos(phi_mm).items()):
            passaram = []
            for em_h, em_b in arranjos:
                for phi_t in sorted(set(self.criterios.bitolas_dos_estribos_mm)):
                    opcao, insistir = self._tentar(phi_mm, em_h, em_b, phi_t)
                    if opcao is not None:
                        passaram.append(opcao)
                    if not insistir:
                        break
            if passaram:
                return min(passaram, key=lambda opcao: opcao.ordem)
        return None

    def _tentar(self, phi_mm: float, em_h: int, em_b: int,
               phi_t: float) -> tuple[OpcaoDeArmadura | None, bool]:
        """(opção com o maior espaçamento que passa, vale tentar outro estribo).

        As barras recuam o que a dobra do estribo pede (REQ-PILARETE-30).
        """
        self.tentativas += 1
        c1 = (float(self.dados["cobrimento_declarado_mm"]) + phi_t
              + phi_mm / 2.0 + recuo_pela_dobra_mm(phi_mm, phi_t, self.categoria)
              ) / 1000.0
        if min(float(self.dados["h_secao"]), float(self.dados["b_secao"])) <= 2.0 * c1:
            self.eliminacoes["Espaço livre entre as barras, com a emenda"] += 1
            return None, False
        barras = barras_no_contorno(
            h_secao=self.dados["h_secao"], b_secao=self.dados["b_secao"], c1=c1,
            por_face_h=em_h, por_face_b=em_b, phi_mm=phi_mm)
        entrada = DadosDoPilarete(
            **self.dados, phi_longitudinal_mm=phi_mm,
            numero_de_barras=len(barras), barras=barras, phi_t_mm=phi_t,
            espacamento_entre_eixos_mm=min(
                espacamentos_entre_eixos_pelas_barras(barras)),
            s_estribo_mm=self.espacamentos[-1], numero_de_ramos=ESTRIBO_SIMPLES,
            origem_das_posicoes=DO_PROGRAMA)
        # Primeiro com o menor espaçamento: se nem assim passa, nenhum passa.
        resultado = self._verificar(entrada)
        if isinstance(resultado, str):
            self.eliminacoes[resultado] += 1
            return None, True
        falhas = self._falhas(resultado)
        if (falhas and self.criterios.estribo_duplo
                and _O_DUPLO_RESOLVE.issuperset(falhas)
                and resultado.ramos.barras_na_face >= BARRAS_NA_FACE_PARA_O_DUPLO):
            entrada = replace(entrada, numero_de_ramos=ESTRIBO_DUPLO)
            resultado = self._verificar(entrada)
            if isinstance(resultado, str):
                self.eliminacoes[resultado] += 1
                return None, True
            falhas = self._falhas(resultado)
        if falhas:
            self.eliminacoes.update(falhas)
            return None, all(
                razao <= _NAO_MELHORAM_COM_ESTRIBO_MAIS_GROSSO.get(nome, razao)
                for nome, razao in resultado.aproveitamento_das_barras)
        # Do maior para o menor, trecho a trecho: o do meio primeiro, porque a
        # base e o topo atendem também ao que se pede dele.
        for campo, nome in (("s_estribo_mm", CORRENTE),
                            ("s_estribo_base_mm", BASE),
                            ("s_estribo_topo_mm", TOPO)):
            if resultado.trecho(nome) is None:
                continue
            teto = entrada.s_estribo_mm if nome != CORRENTE else float("inf")
            for s in self.espacamentos:
                if s > teto:
                    continue
                troca: dict[str, Any] = {campo: s}
                if nome == CORRENTE:
                    # Prende a base e o topo no menor até chegar a vez deles.
                    troca.update(s_estribo_base_mm=self.espacamentos[-1],
                                 s_estribo_topo_mm=self.espacamentos[-1])
                candidata = replace(entrada, **troca)
                novo = self._verificar(candidata)
                if not isinstance(novo, str) and not self._falhas(novo):
                    entrada, resultado = candidata, novo
                    break
        return OpcaoDeArmadura(
            dados=entrada, resultado=resultado,
            barras_por_face_na_direcao_h=em_h,
            barras_por_face_na_direcao_b=em_b), True

    @staticmethod
    def _verificar(entrada: DadosDoPilarete) -> ResultadoPilarete | str:
        """O resultado, ou o nome do que eliminou quando a armadura é recusada."""
        try:
            return verificar_pilarete(entrada)
        except RecusaForaDeDominio as recusa:
            if recusa.parametro not in _RECUSAS_DA_ARMADURA:
                raise
            return _RECUSAS_DA_ARMADURA[recusa.parametro]

    @staticmethod
    def _falhas(resultado: ResultadoPilarete) -> tuple[str, ...]:
        """O que não atende, com o critério do programa para a soma > 0,67."""
        nomes = resultado.exigencias_nao_atendidas
        interno = resultado.ramos.interno
        if (interno is not None and resultado.traspasse is not None
                and interno.folga_na_emenda_mm < 0.0):
            nomes += (INTERNO_NA_EMENDA,)
        torcao = resultado.torcao
        if torcao is not None and torcao.soma > 0.67:
            d = resultado.exigencias_dos_estribos.d_util
            limite = 200.0 if d is None else min(300.0 * d, 200.0)
            if any(trecho.s_mm > limite for trecho in resultado.trechos):
                nomes += (SOMA_COM_ESPACAMENTO_SEVERO,)
        return nomes


def escolher_armaduras(
    dados: Mapping[str, Any],
    criterios: CriteriosDaBusca | None = None,
) -> ResultadoDaEscolha:
    """Até quatro armaduras já verificadas, a de menor área primeiro.

    Ref.: ABNT NBR 6118:2023, itens 17.2 a 17.7, 18.2.4 e 18.4, p. 120-154
    [rule: NBR6118-17.2.1-envoltoria-criterio-de-seguranca]
    [rule: NBR6118-18.4.2-armaduras-longitudinais-pilarete]
    [rule: NBR6118-18.4.3-armaduras-transversais-pilarete]
    [req: REQ-PILARETE-26-escolha-das-barras-e-dos-estribos]

    ``dados`` tem os mesmos nomes e unidades de ``DadosDoPilarete``, sem os
    campos de :data:`CAMPOS_DA_ARMADURA`.

    Ordem: menor área longitudinal; empate, menos barras, menos aço
    transversal por metro no trecho corrente, menor índice de flexocompressão.
    Em seguida, a melhor de cada outra bitola, na mesma ordem.

    RECUSA pilarete com altura menor que 3 vezes o maior lado quando há força
    horizontal ou torção: o estribo não teria conta que o sustente.
    """
    criterios = criterios or CriteriosDaBusca()
    _conferir_dados(dados)
    exigir_entradas_possiveis(dados)
    for lado in ("h_secao", "b_secao"):
        exigir_numero_no_limite(
            lado, dados[lado], 0.0, MAIOR_LADO_DA_BUSCA_M,
            "m na escolha automática; acima disso, digite a armadura")
    conferir_normal_com_gama_f_1(
        N_gamma_f_1=dados.get("N_gamma_f_1"), N_d=dados["N_d"],
        normal_de_compressao_em_todas_as_combinacoes=bool(
            dados.get("normal_de_compressao_em_todas_as_combinacoes")))
    _recusar_faixa_B_com_cortante_ou_torcao(dados)
    busca = _Busca(dados, criterios)
    melhores = [opcao for phi in sorted(set(criterios.bitolas_das_barras_mm))
                if (opcao := busca._melhor_da_bitola(phi)) is not None]
    melhores.sort(key=lambda opcao: opcao.ordem)
    return ResultadoDaEscolha(
        opcoes=tuple(melhores[:int(criterios.maximo_de_opcoes)]),
        criterios=criterios, tentativas=busca.tentativas,
        eliminacoes=tuple(busca.eliminacoes.most_common()))
