"""Fendilhamento no topo do pilarete, com os valores que o ENGENHEIRO informa.

Ref.: ABNT NBR 6118:2023, itens 21.2.1 e 22.3.3, p. 177 e 184
[rule: NBR6118-21.2.1-armadura-sob-area-reduzida]
[req: REQ-PILARETE-27-fendilhamento-no-topo]

A NBR 6118 manda armar para "todos os esforços de tração" sob carga em área
reduzida e não dá a força nem a altura do trecho. Este módulo também não: sem
os quatro dados (duas forças, altura e fonte) não há veredito, e nenhum valor
é sugerido.
"""
from __future__ import annotations

from dataclasses import dataclass

from calc_core.estrutural.dominio import (
    DECLARADO_PELO_USUARIO,
    RecusaForaDeDominio,
    exigir_um_de,
    numero,
)

__all__ = [
    "FENDILHAMENTO_ATENDE",
    "FENDILHAMENTO_NAO_ATENDE",
    "FENDILHAMENTO_NAO_SE_APLICA",
    "FENDILHAMENTO_NAO_VERIFICADO",
    "TIPOS_DE_TOPO",
    "TOPO_NAO_INFORMADO",
    "TOPO_PILAR_MENOR",
    "TOPO_PILAR_MESMA_SECAO",
    "TOPO_PLACA_METALICA",
    "DadosDeFendilhamento",
    "FendilhamentoNumaDirecao",
    "ResultadoFendilhamento",
    "area_exigida",
    "preparar",
    "verificar",
]

TOPO_NAO_INFORMADO = "NAO_INFORMADO"
TOPO_PILAR_MESMA_SECAO = "PILAR_MESMA_SECAO"
TOPO_PILAR_MENOR = "PILAR_MENOR"
TOPO_PLACA_METALICA = "PLACA_METALICA"
TIPOS_DE_TOPO: tuple[str, ...] = (
    TOPO_NAO_INFORMADO, TOPO_PILAR_MESMA_SECAO, TOPO_PILAR_MENOR,
    TOPO_PLACA_METALICA)

FENDILHAMENTO_ATENDE = "ATENDE"
FENDILHAMENTO_NAO_ATENDE = "NAO_ATENDE"
FENDILHAMENTO_NAO_VERIFICADO = "NAO_VERIFICADO"
FENDILHAMENTO_NAO_SE_APLICA = "NAO_SE_APLICA"

DECLARACAO_DA_FONTE = (
    "Força e altura de fendilhamento informadas pelo engenheiro. Fonte: "
    "{fonte}. A NBR 6118 não traz esses valores.")

DECLARACAO_DA_PLACA = (
    "Topo com placa metálica: os chumbadores, a borda e a pressão sob a placa "
    "(NBR 6118:2023, 21.2.1 e 21.2.4, p. 177-178) não são verificados.")

_REGRA = "NBR6118-21.2.1-armadura-sob-area-reduzida"


@dataclass(frozen=True)
class DadosDeFendilhamento:
    """Os valores do engenheiro, completos e já conferidos.

    Ref.: ABNT NBR 6118:2023, item 21.2.1, p. 177
    [rule: NBR6118-21.2.1-armadura-sob-area-reduzida]
    [req: REQ-PILARETE-27-fendilhamento-no-topo]
    """

    F_x_d: float
    """Tração na direção de h, já com gamma_n [kN]."""
    F_y_d: float
    """Tração na direção de b, já com gamma_n [kN]."""
    h_fend: float
    """Altura do trecho, a partir do topo [m]."""
    fonte: str


@dataclass(frozen=True)
class FendilhamentoNumaDirecao:
    """A conta numa direção da seção.

    Ref.: ABNT NBR 6118:2023, itens 21.2.1 e 22.3.3, p. 177 e 184
    [rule: NBR6118-21.2.1-armadura-sob-area-reduzida]
    """

    direcao: str
    """``"h"`` ou ``"b"``."""
    F_d: float
    area_do_fendilhamento: float
    """F_d/f_ywd [m²]."""
    area_do_cortante_e_torcao: float
    """2·e·h_fend [m²]."""
    area_exigida: float
    area_existente: float
    """Estribos que contam no trecho, vezes dois ramos [m²]."""

    @property
    def atende(self) -> bool:
        """Área existente >= área exigida.

        Ref.: ABNT NBR 6118:2023, item 21.2.1, p. 177
        [rule: NBR6118-21.2.1-armadura-sob-area-reduzida]
        """
        return self.area_existente >= self.area_exigida


@dataclass(frozen=True)
class ResultadoFendilhamento:
    """Situação do fendilhamento no topo, com os textos do memorial.

    Ref.: ABNT NBR 6118:2023, item 21.2.1, p. 177
    [rule: NBR6118-21.2.1-armadura-sob-area-reduzida]
    [req: REQ-PILARETE-27-fendilhamento-no-topo]  (5)
    """

    situacao: str
    """Uma das constantes ``FENDILHAMENTO_*``."""
    tipo_de_topo: str
    motivo: str
    """Por que não foi verificado, ou por que não se aplica."""
    dados: DadosDeFendilhamento | None = None
    direcoes: tuple[FendilhamentoNumaDirecao, ...] = ()

    @property
    def atendido(self) -> bool:
        """False só quando a conta foi feita e não passou.

        Ref.: ABNT NBR 6118:2023, item 21.2.1, p. 177
        [rule: NBR6118-21.2.1-armadura-sob-area-reduzida]
        [req: REQ-PILARETE-27-fendilhamento-no-topo]  (5)
        """
        return self.situacao != FENDILHAMENTO_NAO_ATENDE

    def linhas_de_memorial(self) -> tuple[str, ...]:
        """Linhas do memorial sobre o topo do pilarete.

        Ref.: ABNT NBR 6118:2023, itens 21.2.1 e 21.2.4, p. 177-178
        [rule: NBR6118-21.2.1-armadura-sob-area-reduzida]
        [req: REQ-PILARETE-27-fendilhamento-no-topo]  (6) e (7)
        """
        linhas = []
        if self.dados is None or not self.direcoes:
            rotulo = ("não se aplica" if self.situacao
                      == FENDILHAMENTO_NAO_SE_APLICA else "NÃO VERIFICADO")
            linhas.append(f"Fendilhamento no topo: {rotulo}. {self.motivo}")
        else:
            linhas.append(DECLARACAO_DA_FONTE.format(fonte=self.dados.fonte))
            for conta in self.direcoes:
                linhas.append(
                    "NBR 6118:2023, 21.2.1 e 22.3.3 (p. 177 e 184): "
                    f"fendilhamento na direção de {conta.direcao}, F_d = "
                    f"{numero(conta.F_d, '.2f')} kN em {numero(self.dados.h_fend * 100.0, '.1f')} cm "
                    f"de altura: precisa de "
                    f"{numero(conta.area_do_fendilhamento * 1e4, '.3f')} + "
                    f"{numero(conta.area_do_cortante_e_torcao * 1e4, '.3f')} (cortante e "
                    f"torção no trecho) = {numero(conta.area_exigida * 1e4, '.3f')} cm²; "
                    f"os estribos dão {numero(conta.area_existente * 1e4, '.3f')} cm²: "
                    + ("atende." if conta.atende else "NÃO ATENDE."))
        if self.tipo_de_topo == TOPO_PLACA_METALICA:
            linhas.append(DECLARACAO_DA_PLACA)
        return tuple(linhas)


def _recusar(parametro: str, valor: object, intervalo: str,
             sugestao: str = "") -> None:
    raise RecusaForaDeDominio(
        parametro=parametro, valor=valor, intervalo=intervalo,
        fonte="dado do engenheiro: a NBR 6118:2023, 21.2.1 (p. 177), não dá a "
              "força nem a altura de fendilhamento",
        forca=DECLARADO_PELO_USUARIO, apoio_no_ruleset=_REGRA,
        sugestao=sugestao)


def preparar(
    *, tipo_de_topo: str, F_fend_x_d: float | None, F_fend_y_d: float | None,
    h_fend: float | None, fonte_fend: str | None, ell: float,
    gamma_n: float = 1.0,
) -> tuple[DadosDeFendilhamento | None, str, str]:
    """(dados completos ou None, situação sem dados, motivo).

    Ref.: ABNT NBR 6118:2023, item 21.2.1, p. 177
    [rule: NBR6118-21.2.1-armadura-sob-area-reduzida]
    [req: REQ-PILARETE-27-fendilhamento-no-topo]  (1), (2) e (4)

    Falta número ou fonte: NÃO VERIFICADO, e o que foi informado não entra em
    conta nenhuma. Força negativa, ou altura maior que a do pilarete: RECUSA.
    """
    exigir_um_de("tipo_de_topo", tipo_de_topo, TIPOS_DE_TOPO,
                 fonte="ABNT NBR 6118:2023, 21.2.1, p. 177",
                 apoio_no_ruleset=_REGRA)
    if tipo_de_topo == TOPO_PILAR_MESMA_SECAO:
        return None, FENDILHAMENTO_NAO_SE_APLICA, (
            "A carga entra pela seção inteira, conforme informado pelo "
            "engenheiro.")
    if tipo_de_topo == TOPO_NAO_INFORMADO:
        return None, FENDILHAMENTO_NAO_VERIFICADO, (
            "Não foi informado o que chega no topo do pilarete.")
    numeros = {"F_fend_x_d": F_fend_x_d, "F_fend_y_d": F_fend_y_d,
               "h_fend": h_fend}
    fonte = (fonte_fend or "").strip()
    for nome, valor in numeros.items():
        if valor is not None and valor < 0.0:
            _recusar(nome, valor, ">= 0")
    if h_fend is not None and not 0.0 < h_fend <= ell:
        _recusar("h_fend", h_fend, f"maior que 0 e até {numero(ell, '.3f')} m, a altura "
                                   "do pilarete")
    faltam = [nome for nome, falta in (
        ("a força na direção de h", F_fend_x_d is None),
        ("a força na direção de b", F_fend_y_d is None),
        ("a altura do trecho", h_fend is None),
        ("a fonte desses valores", not fonte)) if falta]
    if faltam:
        return None, FENDILHAMENTO_NAO_VERIFICADO, (
            "Falta informar: " + ", ".join(faltam) + ". A NBR 6118 não traz "
            "esses valores e o programa não calcula nem sugere.")
    return DadosDeFendilhamento(
        F_x_d=float(F_fend_x_d) * gamma_n,  # type: ignore[arg-type]
        F_y_d=float(F_fend_y_d) * gamma_n,  # type: ignore[arg-type]
        h_fend=float(h_fend), fonte=fonte), "", ""  # type: ignore[arg-type]


def area_exigida(*, F_d: float, f_ywd_MPa: float, exigencia_por_ramo: float,
                 h_fend: float) -> tuple[float, float]:
    """(parcela do fendilhamento, parcela do cortante e da torção) [m²].

    Ref.: ABNT NBR 6118:2023, itens 21.2.1 e 22.3.3, p. 177 e 184
    [rule: NBR6118-21.2.1-armadura-sob-area-reduzida]
    [req: REQ-PILARETE-27-fendilhamento-no-topo]  (3)

        A >= F_d/f_ywd + 2·e·h_fend,   f_ywd <= 435 MPa

    ``exigencia_por_ramo`` (e) em m²/m. Somam-se porque 21.2.1 pede armadura
    para todos os esforços de tração.
    """
    return F_d / (f_ywd_MPa * 1000.0), 2.0 * exigencia_por_ramo * h_fend


def verificar(
    *, dados: DadosDeFendilhamento, tipo_de_topo: str, estribos_no_trecho: int,
    area_do_ramo: float, f_ywd_MPa: float, exigencia_no_ramo_h: float,
    exigencia_no_ramo_b: float,
) -> ResultadoFendilhamento:
    """Confere os estribos do topo contra os valores do engenheiro.

    Ref.: ABNT NBR 6118:2023, itens 21.2.1 e 22.3.3, p. 177 e 184
    [rule: NBR6118-21.2.1-armadura-sob-area-reduzida]
    [req: REQ-PILARETE-27-fendilhamento-no-topo]  (3)

    Em cada direção trabalham os dois ramos paralelos a ela. Grampo não conta.
    ``estribos_no_trecho``: os que contam em h_fend
    (:meth:`...trechos.DisposicaoDosEstribos.quantos`).
    """
    direcoes = []
    for direcao, forca, exigencia in (
            ("h", dados.F_x_d, exigencia_no_ramo_h),
            ("b", dados.F_y_d, exigencia_no_ramo_b)):
        do_fendilhamento, das_outras = area_exigida(
            F_d=forca, f_ywd_MPa=f_ywd_MPa, exigencia_por_ramo=exigencia,
            h_fend=dados.h_fend)
        direcoes.append(FendilhamentoNumaDirecao(
            direcao=direcao, F_d=forca,
            area_do_fendilhamento=do_fendilhamento,
            area_do_cortante_e_torcao=das_outras,
            area_exigida=do_fendilhamento + das_outras,
            area_existente=estribos_no_trecho * 2.0 * area_do_ramo))
    atende = all(conta.atende for conta in direcoes)
    return ResultadoFendilhamento(
        situacao=FENDILHAMENTO_ATENDE if atende else FENDILHAMENTO_NAO_ATENDE,
        tipo_de_topo=tipo_de_topo, motivo="", dados=dados,
        direcoes=tuple(direcoes))
