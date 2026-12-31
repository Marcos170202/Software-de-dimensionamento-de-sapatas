"""Limites de digitação do pilarete e conferência da normal com gamma_f = 1,0.

Ref.: ABNT NBR 6118:2023, itens 13.2.3 e 17.4.2.2, p. 73 e 137
[req: REQ-PILARETE-02-entradas-explicitas-e-recusa-por-ausencia]
[req: REQ-PILARETE-18-verificacao-de-forca-cortante]

Os limites daqui são largos: param o valor que não é número, o zero onde se
divide e o erro de unidade. Os da Norma ficam nos módulos de cada item.
"""
from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from calc_core.estrutural.dominio import (
    DECLARADO_PELO_USUARIO,
    ESCOPO_DESTA_VERSAO,
    RecusaForaDeDominio,
    numero,
)
from calc_core.estrutural.pilarete.secao import BarraLongitudinal

__all__ = [
    "LIMITES_DE_ENTRADA",
    "NormalComGamaF1",
    "conferir_normal_com_gama_f_1",
    "exigir_barras_possiveis",
    "exigir_entradas_possiveis",
    "exigir_numero_no_limite",
]

_FONTE = "o programa confere os valores digitados antes de calcular"
_REGRA = "REQ-PILARETE-02-entradas-explicitas-e-recusa-por-ausencia"

F_YK_ACEITOS = (250.0, 500.0, 600.0)
"""CA-25, CA-50 e CA-60 [MPa]: 8.3.1, p. 28."""

DISTANCIA_MINIMA_ENTRE_BARRAS_MM = 1.0
"""Abaixo disto são duas barras no mesmo lugar: erro de digitação."""


@dataclass(frozen=True)
class _Limite:
    minimo: float
    maximo: float
    unidade: str = ""
    com_o_minimo: bool = False

    @property
    def _texto(self) -> str:
        unidade = f" {self.unidade}" if self.unidade else ""
        inicio = "de " if self.com_o_minimo else "maior que "
        return f"{inicio}{numero(self.minimo)} até {numero(self.maximo)}{unidade}"

    def _aceita(self, valor: float) -> bool:
        return (self.minimo < valor <= self.maximo
                or (self.com_o_minimo and valor == self.minimo))


_LADO = _Limite(0.0, 5.0, "m")
_ALTURA = _Limite(0.0, 100.0, "m")
_FORCA = _Limite(-1.0e6, 1.0e6, "kN", com_o_minimo=True)
_MOMENTO = _Limite(-1.0e6, 1.0e6, "kN·m", com_o_minimo=True)
_GAMA = _Limite(1.0, 3.0, com_o_minimo=True)
_BITOLA = _Limite(3.0, 60.0, "mm", com_o_minimo=True)
_ESPACAMENTO = _Limite(10.0, 5000.0, "mm", com_o_minimo=True)
_POSICAO = _Limite(0.0, 5.0, "m, a posição de cada barra")
_AREA_DA_BARRA = _Limite(0.0, 0.01, "m², a área de cada barra")
_ANGULO = _Limite(0.0, 90.0, "graus")

LIMITES_DE_ENTRADA: dict[str, _Limite] = {
    "h_secao": _LADO,
    "b_secao": _LADO,
    "ell": _Limite(0.05, 100.0, "m", com_o_minimo=True),
    "f_ck_MPa": _Limite(0.0, 200.0, "MPa"),
    "gamma_c_base": _GAMA,
    "gamma_s": _GAMA,
    "f_yk_longitudinal_MPa": _Limite(0.0, 1000.0, "MPa"),
    "f_yk_estribo_MPa": _Limite(0.0, 1000.0, "MPa"),
    "d_agregado_mm": _Limite(0.0, 200.0, "mm"),
    "cobrimento_declarado_mm": _Limite(0.0, 500.0, "mm", com_o_minimo=True),
    "phi_longitudinal_mm": _BITOLA,
    "numero_de_barras": _Limite(1.0, 1000.0, com_o_minimo=True),
    "espacamento_entre_eixos_mm": _Limite(0.0, 5000.0, "mm"),
    "phi_t_mm": _BITOLA,
    "s_estribo_mm": _ESPACAMENTO,
    "s_estribo_base_mm": _ESPACAMENTO,
    "s_estribo_topo_mm": _ESPACAMENTO,
    "N_d": _Limite(0.0, 1.0e6, "kN"),
    "M_Sd_x": _MOMENTO,
    "M_Sd_y": _MOMENTO,
    "H_x": _FORCA,
    "H_y": _FORCA,
    "T_d": _MOMENTO,
    "A_s_calculada": _Limite(0.0, 10.0, "m²", com_o_minimo=True),
    "theta_biela_graus": _ANGULO,
    "alpha_estribo_graus": _ANGULO,
    "A_sw_por_s": _Limite(0.0, 10.0, "m²/m"),
    "N_gamma_f_1": _FORCA,
    "ell_e_declarado": _ALTURA,
    "ell_0": _ALTURA,
    "numero_de_ramos": _Limite(1.0, 100.0, com_o_minimo=True),
    "F_fend_x_d": _FORCA,
    "F_fend_y_d": _FORCA,
    "h_fend": _ALTURA,
}
"""Campo de ``DadosDoPilarete``: o que o programa aceita que se digite."""

_INTEIROS = frozenset({"numero_de_barras", "numero_de_ramos"})


def _recusar(parametro: str, valor: object, intervalo: str, sugestao: str = "",
             forca: str = ESCOPO_DESTA_VERSAO, regra: str = _REGRA,
             fonte: str = _FONTE) -> RecusaForaDeDominio:
    return RecusaForaDeDominio(
        parametro=parametro, valor=valor, intervalo=intervalo, fonte=fonte,
        forca=forca, apoio_no_ruleset=regra, sugestao=sugestao)


def exigir_numero_no_limite(parametro: str, valor: object, minimo: float,
                            maximo: float, unidade: str = "",
                            inteiro: bool = False) -> float:
    """Número finito de ``minimo`` a ``maximo``, ou RECUSA.

    Ref.: ABNT NBR 6118:2023, item 13.2.3, p. 73
    [rule: NBR6118-13.2.3-dimensoes-limites-pilarete]
    [req: REQ-PILARETE-02-entradas-explicitas-e-recusa-por-ausencia]
    """
    return _exigir(parametro, valor,
                   _Limite(minimo, maximo, unidade, com_o_minimo=True), inteiro)


def _exigir(parametro: str, valor: object, limite: _Limite,
            inteiro: bool) -> float:
    if (isinstance(valor, bool) or not isinstance(valor, (int, float))
            or not limite._aceita(valor)
            or (inteiro and valor != int(valor))):
        raise _recusar(parametro, valor,
                       ("número inteiro, " if inteiro else "") + limite._texto)
    return valor


def exigir_entradas_possiveis(dados: Mapping[str, Any]) -> None:
    """RECUSA o campo numérico que não é número ou está fora do que se aceita.

    Ref.: ABNT NBR 6118:2023, itens 8.3.1 e 12.4.1, p. 28 e 71
    [rule: NBR6118-12.3.3-12.4.1-valores-de-calculo]
    [req: REQ-PILARETE-02-entradas-explicitas-e-recusa-por-ausencia]

    Campo ausente ou ``None`` não é conferido aqui: quem o exige é o módulo que
    o usa.
    """
    for campo, limite in LIMITES_DE_ENTRADA.items():
        if dados.get(campo) is not None:
            _exigir(campo, dados[campo], limite, campo in _INTEIROS)
    for campo in ("f_yk_longitudinal_MPa", "f_yk_estribo_MPa"):
        if dados.get(campo) is not None and dados[campo] not in F_YK_ACEITOS:
            raise _recusar(campo, dados[campo],
                           "250, 500 ou 600 MPa: CA-25, CA-50 e CA-60",
                           fonte="ABNT NBR 6118:2023, 8.3.1, p. 28",
                           regra="NBR6118-12.3.3-12.4.1-valores-de-calculo")


def exigir_barras_possiveis(barras: Sequence[BarraLongitudinal]) -> None:
    """RECUSA posição ou área que não é número e duas barras no mesmo lugar.

    Ref.: ABNT NBR 6118:2023, item 18.4.2.2, p. 153
    [rule: NBR6118-18.4.2-armaduras-longitudinais-pilarete]
    [req: REQ-PILARETE-02-entradas-explicitas-e-recusa-por-ausencia]
    """
    for barra in barras:
        for valor in (barra.pos_h, barra.pos_b):
            _exigir("barras", valor, _POSICAO, inteiro=False)
        _exigir("barras", barra.area, _AREA_DA_BARRA, inteiro=False)
    for i, uma in enumerate(barras):
        for outra in barras[i + 1:]:
            distancia = 1000.0 * math.hypot(uma.pos_h - outra.pos_h,
                                            uma.pos_b - outra.pos_b)
            if distancia < DISTANCIA_MINIMA_ENTRE_BARRAS_MM:
                raise _recusar(
                    "barras", round(distancia, 3),
                    "pelo menos "
                    f"{numero(DISTANCIA_MINIMA_ENTRE_BARRAS_MM)} mm entre os "
                    "eixos de duas barras",
                    "Há duas barras no mesmo lugar. Apague a repetida.")


@dataclass(frozen=True)
class NormalComGamaF1:
    """A normal com gamma_f = 1,0 depois de conferida com N_d.

    Ref.: ABNT NBR 6118:2023, item 17.4.2.2-b), p. 137
    [rule: NBR6118-17.4.2.2-modelo-I-VRd2-Vsw-Vc]
    [req: REQ-PILARETE-18-verificacao-de-forca-cortante]
    """

    valor_usado: float | None
    """O que vai para V_c [kN]; ``None``: V_c não é aumentado."""
    aviso: str = ""
    frase_do_memorial: str = ""
    """Entra no lugar de "NÃO foi declarado" quando o valor foi descartado."""


def conferir_normal_com_gama_f_1(
    *, N_gamma_f_1: float | None, N_d: float,
    normal_de_compressao_em_todas_as_combinacoes: bool,
) -> NormalComGamaF1:
    """Compara a normal com gamma_f = 1,0 com N_d, os dois como DIGITADOS.

    Ref.: ABNT NBR 6118:2023, item 17.4.2.2-b), p. 137, e Tabela 11.3, p. 68
    [rule: NBR6118-17.4.2.2-modelo-I-VRd2-Vsw-Vc]
    [req: REQ-PILARETE-18-verificacao-de-forca-cortante]

    Negativa: RECUSA. Maior que N_d: não aumenta V_c, e não se limita a N_d.
    Acima de N_d/1,4 (com 1 % de folga): usa e avisa.
    """
    if N_gamma_f_1 is None:
        return NormalComGamaF1(None)
    N_1, N_total = numero(N_gamma_f_1, ".1f"), numero(N_d, ".1f")
    if N_gamma_f_1 < 0.0:
        raise _recusar(
            "N_gamma_f_1", N_gamma_f_1, ">= 0 kN",
            f"Normal com γf = 1,0 negativa ({N_1} kN). Aqui a compressão é "
            "positiva. O programa não verifica pilarete tracionado."
            + (" O valor contraria a declaração de compressão em todas as "
               "combinações."
               if normal_de_compressao_em_todas_as_combinacoes else ""),
            forca=DECLARADO_PELO_USUARIO,
            fonte="ABNT NBR 6118:2023, 17.4.2.2-b), p. 137",
            regra="REQ-PILARETE-18-verificacao-de-forca-cortante")
    if N_gamma_f_1 > N_d + 1.0e-6:
        return NormalComGamaF1(
            None,
            f"A normal com γf = 1,0 ({N_1} kN) é maior que N_d ({N_total} kN). "
            "V_c não foi aumentado pela compressão. Confira se os dois valores "
            "são da mesma combinação.",
            f"N_(gamma_f=1,0) = {N_1} kN é maior que N_d = {N_total} kN: a "
            "majoração de V_c pela compressão NÃO foi aplicada.")
    if 1.4 * N_gamma_f_1 > 1.01 * N_d:
        return NormalComGamaF1(
            N_gamma_f_1,
            f"A normal com γf = 1,0 ({N_1} kN) passa de N_d/1,4. Só está certo "
            "se alguma ação entrou em N_d com γf menor que 1,4, ou se alguma "
            "ação traciona o pilarete.")
    return NormalComGamaF1(N_gamma_f_1)
