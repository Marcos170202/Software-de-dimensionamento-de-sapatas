"""Ramos do estribo: simples (2) ou duplo (4), e a distância entre eles.

Ref.: ABNT NBR 6118:2023, itens 17.4.1.1.6, 18.3.3.2 e 18.4.3, p. 134, 151 e 153
[rule: NBR6118-18.3.3.2-detalhamento-do-estribo-por-cortante]
[req: REQ-PILARETE-23-cortante-com-torcao-e-a-area-do-estribo]  (7) e (8)

O estribo duplo é o externo mais um interno FECHADO, em volta de duas barras de
cada face que os ramos atravessam. Um número de ramos que não corresponde a um
estribo desenhável não vale: seria área que não existe.
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from itertools import pairwise

from calc_core.estrutural.dominio import ESCOPO_DESTA_VERSAO, RecusaForaDeDominio
from calc_core.estrutural.pilarete.secao import BarraLongitudinal

__all__ = [
    "BARRAS_NA_FACE_PARA_O_DUPLO",
    "ESTRIBO_DUPLO",
    "ESTRIBO_SIMPLES",
    "NUMEROS_DE_RAMOS",
    "TOLERANCIA_DE_POSICAO_M",
    "EstriboInterno",
    "RamosDoEstribo",
    "barras_das_faces",
    "direcao_com_mais_barras",
    "montar_ramos",
]

ESTRIBO_SIMPLES = 2
ESTRIBO_DUPLO = 4
NUMEROS_DE_RAMOS: tuple[int, ...] = (ESTRIBO_SIMPLES, ESTRIBO_DUPLO)
BARRAS_NA_FACE_PARA_O_DUPLO = 4

TOLERANCIA_DE_POSICAO_M = 1.0e-3
"""Posição digitada com arredondamento de até 1 mm continua na mesma face
(REQ-PILARETE-07, v27.1)."""


def barras_das_faces(barras: Sequence[BarraLongitudinal], direcao: str,
                     ) -> tuple[tuple[int, ...], tuple[int, ...]]:
    """Barras das duas faces que os ramos paralelos a ``direcao`` atravessam.

    Ref.: ABNT NBR 6118:2023, item 18.4.2.2, p. 153
    [rule: NBR6118-18.4.2-armaduras-longitudinais-pilarete]

    Índices na tupla ``barras``, em ordem ao longo da face.
    """
    atravessa, ao_longo = (("pos_h", "pos_b") if direcao == "h"
                           else ("pos_b", "pos_h"))
    cotas = [getattr(barra, atravessa) for barra in barras]

    def _na_face(cota: float) -> tuple[int, ...]:
        return tuple(sorted(
            (i for i, c in enumerate(cotas)
             if abs(c - cota) <= TOLERANCIA_DE_POSICAO_M),
            key=lambda i: getattr(barras[i], ao_longo)))
    return _na_face(min(cotas)), _na_face(max(cotas))


def direcao_com_mais_barras(barras: Sequence[BarraLongitudinal]) -> str:
    """Direção dos quatro ramos quando não há cortante: onde o duplo cabe.

    Ref.: ABNT NBR 6118:2023, item 18.4.2.2, p. 153
    [rule: NBR6118-18.4.2-armaduras-longitudinais-pilarete]

    No empate, os ramos cruzam as duas faces mais compridas, onde as barras do
    meio ficam mais longe do canto; se as faces também empatam, as de maior vão
    entre barras. Assim a escolha não depende de qual lado se chamou de h.
    """
    def _peso(direcao: str) -> tuple[int, float, float]:
        ao_longo = "pos_b" if direcao == "h" else "pos_h"
        face = barras_das_faces(barras, direcao)[0]
        cotas = [getattr(barras[i], ao_longo) for i in face]
        vaos = [b - a for a, b in pairwise(cotas)]
        return (len(face), round(cotas[-1] - cotas[0], 6),
                round(max(vaos, default=0.0), 6))
    return max(("h", "b"), key=_peso)


@dataclass(frozen=True)
class EstriboInterno:
    """O estribo fechado de dentro, no estribo duplo.

    Ref.: ABNT NBR 6118:2023, item 18.4.3, p. 153
    [req: REQ-PILARETE-23-cortante-com-torcao-e-a-area-do-estribo]  (8)
    """

    barras: tuple[int, int, int, int]
    """Barras que ele abraça: duas da primeira face, duas da oposta."""
    eixos: tuple[float, float]
    """Posição dos dois ramos, ao longo da face [m]."""
    eixos_na_emenda: tuple[float, float]
    """Na emenda ele abre um diâmetro de cada lado, para abraçar as esperas."""
    folga_na_emenda_mm: float
    """Do ramo interno à espera vizinha; negativa quando se tocam."""


@dataclass(frozen=True)
class RamosDoEstribo:
    """Os ramos paralelos ao cortante e a maior distância entre vizinhos.

    Ref.: ABNT NBR 6118:2023, item 18.3.3.2, p. 151
    [rule: NBR6118-18.3.3.2-detalhamento-do-estribo-por-cortante]
    [req: REQ-PILARETE-23-cortante-com-torcao-e-a-area-do-estribo]  (7) e (8)
    """

    numero_de_ramos: int
    direcao: str
    """``"h"`` ou ``"b"``: o lado da seção a que os ramos são paralelos."""
    barras_na_face: int
    interno: EstriboInterno | None
    """``None`` no estribo simples, ou quando faltam barras para o duplo."""
    distancia_mm: float
    distancia_na_emenda_mm: float

    @property
    def tem_as_barras(self) -> bool:
        """False quando se pediram 4 ramos e a face tem menos de 4 barras.

        Ref.: ABNT NBR 6118:2023, item 18.4.3, p. 153
        [rule: NBR6118-18.4.3-armaduras-transversais-pilarete]
        [req: REQ-PILARETE-23-cortante-com-torcao-e-a-area-do-estribo]  (8)
        """
        return self.numero_de_ramos == ESTRIBO_SIMPLES or self.interno is not None


def montar_ramos(
    barras: Sequence[BarraLongitudinal], *, numero_de_ramos: int, direcao: str,
    phi_longitudinal_mm: float, phi_t_mm: float, recuo_mm: float,
) -> RamosDoEstribo:
    """Posição dos ramos. RECUSA número diferente de 2 e de 4.

    Ref.: ABNT NBR 6118:2023, itens 18.3.3.2 e 18.4.3, p. 151 e 153
    [rule: NBR6118-18.3.3.2-detalhamento-do-estribo-por-cortante]
    [deriv: DER-recuo-da-barra-pela-dobra-do-estribo]
    [req: REQ-PILARETE-23-cortante-com-torcao-e-a-area-do-estribo]  (7) e (8)

    O eixo do ramo fica a (phi + phi_t)/2 + recuo da barra, por fora, como no
    desenho. O interno abraça as barras i e m−1−i da face, com o i que dá a
    menor distância máxima.
    """
    if numero_de_ramos not in NUMEROS_DE_RAMOS:
        raise RecusaForaDeDominio(
            parametro="numero_de_ramos", valor=numero_de_ramos,
            intervalo="2 (estribo simples) ou 4 (estribo duplo)",
            fonte="ABNT NBR 6118:2023, 18.4.3, p. 153 — a área do estribo é a "
                  "dos ramos que existem",
            forca=ESCOPO_DESTA_VERSAO,
            apoio_no_ruleset="REQ-PILARETE-23-cortante-com-torcao-e-a-area-do-"
                             "estribo")
    face, oposta = barras_das_faces(barras, direcao)
    ao_longo = "pos_b" if direcao == "h" else "pos_h"
    p: list[float] = [getattr(barras[i], ao_longo) for i in face]
    phi, phi_t = phi_longitudinal_mm / 1000.0, phi_t_mm / 1000.0
    fora = (phi + phi_t) / 2.0 + recuo_mm / 1000.0
    m = len(p)
    todas: list[float] = [getattr(barra, ao_longo) for barra in barras]
    externo = (min(todas) - fora, max(todas) + fora)

    def _maior(eixos: tuple[float, float] | tuple[()]) -> float:
        cotas = sorted((*externo, *eixos))
        return max(b - a for a, b in pairwise(cotas)) * 1000.0

    interno = None
    if (numero_de_ramos == ESTRIBO_DUPLO and len(oposta) == m
            and m >= BARRAS_NA_FACE_PARA_O_DUPLO):
        i = min(range(1, m // 2),
                key=lambda k: _maior((p[k] - fora, p[m - 1 - k] + fora)))
        j = m - 1 - i
        interno = EstriboInterno(
            barras=(face[i], face[j], oposta[i], oposta[j]),
            eixos=(p[i] - fora, p[j] + fora),
            eixos_na_emenda=(p[i] - fora - phi, p[j] + fora + phi),
            folga_na_emenda_mm=(p[i] - p[i - 1] - 2.0 * phi - fora
                                - (phi + phi_t) / 2.0) * 1000.0)
    return RamosDoEstribo(
        numero_de_ramos=numero_de_ramos, direcao=direcao, barras_na_face=m,
        interno=interno,
        distancia_mm=_maior(interno.eixos if interno else ()),
        distancia_na_emenda_mm=_maior(interno.eixos_na_emenda if interno else ()))
