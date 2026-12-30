"""
solo_blocos.py
--------------
Solo sob a sapata dividido em blocos, para o modelo 3D: acréscimo de tensão
vertical em cada bloco, por combinação de serviço, e o afundamento usado só
para desenhar a deformação.

    tensões ........ Boussinesq integrado para pressão linear em polígono
                     [pratica: PC-BOUSSINESQ-pressao-linear-em-poligono]
    afundamento .... soma de fatias por coluna, as mesmas de AnaliseRecalque
                     [pratica: PC-AFUNDAMENTO-POR-COLUNA-somente-desenho]
    espalhamento ... tronco 2V:1H e isóbaras de Boussinesq, por combinação
                     [pratica: PC-ESPRAIAMENTO-2V1H]

Nenhum item de norma prescreve estes métodos. Os valores são informativos: não
dizem se uma camada resiste e não entram no dimensionamento (REQ-PROP-03 e
REQ-BLOCOS-09).

Unidades: kN, kPa, m. x e y têm origem no centro da base; z é a profundidade a
partir da BASE, para baixo. Só usa a biblioteca padrão.
"""
from __future__ import annotations

import math
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass, field
from itertools import pairwise
from typing import Any, NamedTuple, Protocol

from .acoes import Combinacao, TipoCombinacao
from .geotecnia import (
    Camada,
    PerfilGeotecnico,
    Solo,
    TipoSubstrato,
    _validar_dominio_propagacao,
    acrescimo_tensao_2v1h,
)
from .momentos import curvas_nivel
from .momentos_bastos import _recortar, _retangulo, plano_sem_tracao
from .pintura import encadear_segmentos
from .recalques import recalque_adensamento

# --- malha (REQ-BLOCOS-03)
DIVISOES_PADRAO = 8               # blocos em B = mín(a, b), junto da base
TETO_BLOCOS = 6000
PROFUNDIDADE_MIN_B = 2.0          # profundidade aceita, em múltiplos de B
PROFUNDIDADE_MAX_B = 4.0
MARGEM_LATERAL_B = 1.5
CRESCIMENTO_PLANTA = 0.5          # g de h(s) = h0 + g·s
CRESCIMENTO_PROFUNDIDADE = 0.25
DIVISOES_BASE_MIN, DIVISOES_BASE_MAX = 4, 24
AUMENTO_DO_BLOCO = 1.15           # passo de h0 enquanto a malha passa do teto
_FOLGA_TETO = 1e-9
_TOL_COTA = 1e-6                  # [m] interface colada noutro corte não conta

# --- maior Δσz no topo da camada (REQ-BLOCOS-04)
PASSO_INICIAL_BUSCA = 0.5         # fração do espaçamento da malha no vértice
PASSO_FINAL_BUSCA_Z = 1.0 / 40.0  # a busca para com o passo menor que z/40
SEM_ACRESCIMO_ATE = 0.05          # [kPa] sairia como 0,0 na tabela

# --- afundamento (as mesmas fatias de recalques.AnaliseRecalque)
FATIA_ALVO = 0.50                 # [m]
INFLUENCIA_B = 2.0
DEFORMACAO_MAX = 0.5              # acima disso a deformação não é desenhada

# --- desenho (REQ-BLOCOS-06)
DESLOCAMENTO_MAX_B = 0.25         # maior deslocamento desenhado, em B
DEFORMACAO_MAX_DESENHO = 0.5      # já ampliada; com 1 o bloco viraria do avesso

# --- espalhamento da carga (REQ-BLOCOS-10)
NIVEIS_ISOBARAS = (0.80, 0.50, 0.20, 0.10)   # frações da pressão líquida média
ISOBARA_PASSO_B = 0.01            # grade das isóbaras: h0 em B, na borda da base
ISOBARA_CRESCIMENTO = 0.08
ISOBARA_TOPO_B = 0.001            # em z = 0 a tensão salta na borda da base

_TOL_BORDA = 1e-9                 # [m] ponto na borda conta como dentro
_TOL_EMPATE = 1e-9                # relativo
# Mesmo corte de Sapata._estado_tensao entre flexão uniaxial e Meyerhof.
_EXCENTRICIDADE_DESPREZIVEL = 0.02

_TIPOS_SERVICO = (TipoCombinacao.ELS_RARA, TipoCombinacao.ELS_QP)

CAMADA_SEM_PERFIL = "Solo sem perfil"
SEM_COMBINACAO = "Nenhuma combinação de serviço."
PERFIL_ACIMA_DA_BASE = "O perfil do solo termina acima da base da sapata."
CAMADAS_DEMAIS = ("O perfil tem camadas demais sob a base para dividir o solo em "
                  "blocos. Junte camadas finas parecidas.")
SEM_PERFIL = ("Sem perfil do solo não há deformação a mostrar. As tensões "
              "continuam válidas.")
SEM_COMPRESSAO = "sem compressão na base"
RESULTANTE_FORA = "a resultante sai da base"
SEM_EQUILIBRIO = "quase toda a base descola; não há equilíbrio calculável"

SEM_CARGA_LIQUIDA = "Sem carga líquida na base: não há espalhamento a mostrar."
BASE_DESCOLADA = ("A base encosta só em parte: o tronco 2V:1H não se aplica. O bulbo "
                  "continua válido.")

PontoPlanta = tuple[float, float]
PontoCorte = tuple[float, float]                # (h, z) num plano vertical [m]
Ponto = tuple[float, float, float]
Influencia = tuple[float, float, float]         # I [-], Jx [m], Jy [m]
Lado = tuple[float, float, float, float, float]  # x1, y1, ux, uy, comprimento


class _SapataLida(Protocol):
    """O que se lê de `Sapata`."""

    @property
    def solo(self) -> Solo: ...
    @property
    def combinacoes(self) -> Sequence[Combinacao]: ...


class _ResultadoLido(Protocol):
    """O que se lê de `ResultadoSapata`."""

    @property
    def a(self) -> float: ...
    @property
    def b(self) -> float: ...
    @property
    def h(self) -> float: ...
    @property
    def peso_proprio(self) -> float: ...


class _TetoDeBlocosError(ValueError):
    """A malha passa do teto mesmo com os maiores blocos."""


# --------------------------------------------------------------------------- #
#  Estruturas
# --------------------------------------------------------------------------- #
class CargaServico(NamedTuple):
    """Esforços na BASE, com o peso próprio [kN, kN·m]."""

    nome: str
    tipo: TipoCombinacao
    N: float
    Mx: float                     # Mx > 0 comprime o lado +y
    My: float                     # My > 0 comprime o lado +x


class PressaoLiquida(NamedTuple):
    """Pressão de contato q0 + kx·x + ky·y no polígono e alívio em a x b."""

    q0: float                     # [kPa]
    kx: float                     # [kPa/m]
    ky: float                     # [kPa/m]
    poligono: tuple[PontoPlanta, ...]    # região comprimida, anti-horária [m]
    fracao_comprimida: float      # área comprimida / área da base
    alivio: float                 # [kPa]
    a: float                      # [m]
    b: float                      # [m]


class MalhaBlocos(NamedTuple):
    """Planos que limitam os blocos [m]; z a partir da base, para baixo."""

    xs: tuple[float, ...]
    ys: tuple[float, ...]
    zs: tuple[float, ...]
    camadas: tuple[int | None, ...]  # índice no perfil por fileira k; None sem perfil


class MaximoCamada(NamedTuple):
    """
    Maior Δσz no topo de uma camada e as tensões NESSE ponto [m, kPa].

    Sem acréscimo (até 0,05 kPa), x, y, dsigma e sigma_v são None e combinacao
    é "".
    """

    camada: str
    z_topo: float
    x: float | None
    y: float | None
    dsigma: float | None
    sigma_v0: float | None        # None sem perfil
    sigma_v: float | None         # None sem perfil
    combinacao: str


@dataclass
class CampoCombinacao:
    """
    Tensões e afundamento de uma combinação. Com `motivo`, não há campo.

    `afundamento` e `plano_sapata` são None também quando `deformacao_max`
    passa de 0,5; o aviso correspondente está em `avisos`. `avisos` qualificam
    os números; `notas` só explicam.
    """

    carga: CargaServico
    motivo: str = ""
    pressao: PressaoLiquida | None = None
    dsigma: list[float] = field(default_factory=list)      # por bloco [kPa]
    afundamento: list[float] | None = None                 # por vértice [m]
    # (c0, cx, cy) [m, m/m, m/m], só desenho
    plano_sapata: tuple[float, float, float] | None = None
    maximos: list[MaximoCamada] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)
    notas: list[str] = field(default_factory=list)
    deformacao_max: float = 0.0               # maior ε das fatias, só p/ o fator


@dataclass
class EnvoltoriaBlocos:
    """Maior Δσz de cada bloco entre as combinações já calculadas."""

    dsigma: list[float]                       # [kPa]
    governante: list[int]                     # índice em AnaliseBlocos.cargas
    maximos: list[MaximoCamada]
    calculadas: int
    total: int                                # combinações válidas
    excluidas: list[tuple[str, str]]          # (nome, motivo)
    # base em contato só em parte e que governa alguma camada: (nome, fração)
    descoladas: list[tuple[str, float]]


class Quadro(NamedTuple):
    """Quadro da animação. `resultado` False é transição, só desenho."""

    dsigma: list[float]
    afundamento: list[float] | None
    plano_sapata: tuple[float, float, float] | None
    resultado: bool


class Espalhamento(NamedTuple):
    """Seção do tronco 2V:1H na profundidade z. Valor médio, informativo."""

    z: float                      # [m] abaixo da base
    a_eq: float                   # [m]
    b_eq: float                   # [m]
    dsigma_area: float            # [kPa] média em a_eq x b_eq
    carga: float                  # [kN] líquida, a mesma em todo z


class Isobara(NamedTuple):
    """Linha de igual Δσz num plano vertical, pontos (h, z) [m]."""

    nivel: float                  # fração da pressão líquida média
    tensao: float                 # [kPa]
    curvas: tuple[tuple[PontoCorte, ...], ...]
    fundo: PontoCorte             # ponto mais fundo
    aberta: bool                  # sai pela lateral ou pelo fundo da malha


class Trecho(NamedTuple):
    """Parte de uma camada dentro da malha, para as cotas."""

    camada: str
    z0: float                     # [m] abaixo da base
    z1: float
    inteira: bool                 # False: a base ou o fundo da malha a corta


class _Tensoes(NamedTuple):
    """Resultado de um conjunto de esforços, sem o nome da combinação."""

    pressao: PressaoLiquida | None
    motivo: str
    dsigma: list[float]
    maximos: list[MaximoCamada]


class _Topo(NamedTuple):
    """Topo de uma camada da malha."""

    camada: str
    z: float
    sigma_v0: float | None


# --------------------------------------------------------------------------- #
#  Tensão por pressão linear em polígono
# --------------------------------------------------------------------------- #
def _lados(poligono: Sequence[PontoPlanta]) -> list[Lado]:
    """(x1, y1, ux, uy, comprimento) de cada lado; lado nulo é ignorado."""
    lados = []
    for (x1, y1), (x2, y2) in zip(poligono, [*poligono[1:], poligono[0]]):
        comprimento = math.hypot(x2 - x1, y2 - y1)
        if comprimento > 0.0:
            lados.append((x1, y1, (x2 - x1) / comprimento,
                          (y2 - y1) / comprimento, comprimento))
    return lados


def _influencia(lados: Sequence[Lado], x: float, y: float, z: float
                ) -> Influencia:
    """I, Jx e Jy no ponto; ver `influencia_poligono`."""
    if z == 0.0:
        dentro = all((x1 - x) * uy - (y1 - y) * ux >= -_TOL_BORDA
                     for x1, y1, ux, uy, _ in lados)
        return (1.0 if dentro else 0.0), 0.0, 0.0
    z2 = z * z
    soma = soma_x = soma_y = 0.0
    for x1, y1, ux, uy, comprimento in lados:
        dx, dy = x1 - x, y1 - y
        t1 = dx * ux + dy * uy
        t2 = t1 + comprimento
        d = dx * uy - dy * ux
        d2 = d * d
        K2 = d2 + z2
        R1, R2 = math.sqrt(K2 + t1 * t1), math.sqrt(K2 + t2 * t2)
        g = (t2 / R2 - t1 / R1) / K2
        soma += (math.atan2(t2 * d * (R2 - z), d2 * R2 + z * t2 * t2)
                 - math.atan2(t1 * d * (R1 - z), d2 * R1 + z * t1 * t1)
                 + z * d * g)
        soma_x += uy * g
        soma_y += ux * g
    fator = z2 * z / (2.0 * math.pi)
    return soma / (2.0 * math.pi), -fator * soma_x, fator * soma_y


def influencia_poligono(poligono: Sequence[PontoPlanta],
                        x: float, y: float, z: float) -> Influencia:
    """
    Fatores (I [-], Jx [m], Jy [m]) da tensão vertical em (x, y, z) causada por
    pressão linear em um polígono convexo, com os vértices em sentido
    anti-horário.

        σ_c = (q0 + kx·x + ky·y)·I + kx·Jx + ky·Jy

    Fórmula exata, sem subdivisões: a integral de 3z³/(2πR⁵) reduzida aos
    lados. Em z = 0, I vale 1 no polígono e na borda e 0 fora.

    Método não normativo.
    [pratica: PC-BOUSSINESQ-pressao-linear-em-poligono]

    Levanta ValueError se z < 0 ou se o polígono não é anti-horário.
    """
    if not z >= 0.0:
        raise ValueError(f"z = {z} m: a profundidade é medida da base da "
                         "sapata, para baixo, e deve ser >= 0.")
    poligono = list(poligono)
    if len(poligono) < 3 or not sum(
            p[0] * q[1] - q[0] * p[1]
            for p, q in zip(poligono, poligono[1:] + poligono[:1])) > 0.0:
        raise ValueError("O polígono deve ter área e os vértices em sentido "
                         "anti-horário.")
    return _influencia(_lados(poligono), x, y, z)


def acrescimo_tensao_ponto(p: PressaoLiquida, x: float, y: float, z: float
                           ) -> float:
    """
    Acréscimo líquido de tensão vertical Δσz [kPa] em (x, y, z).

        Δσz = σ_c − q_a·I_ret

    σ_c é a tensão da pressão de contato, na região comprimida, e I_ret é o
    fator da base inteira: a escavação alivia toda a base. Onde a sapata
    descola, Δσz fica negativo.

    Método não normativo e informativo: meio elástico homogêneo e pressão plana.
    [pratica: PC-BOUSSINESQ-pressao-linear-em-poligono]

    Levanta ValueError se z < 0, a <= 0, b <= 0 ou alívio negativo.
    """
    _validar_dominio_propagacao(p.alivio, p.a, p.b, z)
    return _acrescimos(p, [(x, y, z)], [_influencia(_lados_da_base(p.a, p.b),
                                                    x, y, z)])[0]


def _lados_da_base(a: float, b: float) -> list[Lado]:
    return _lados(_retangulo(-a / 2.0, a / 2.0, -b / 2.0, b / 2.0))


def _acrescimos(p: PressaoLiquida, pontos: Sequence[Ponto],
                influencias_base: Sequence[Influencia]) -> list[float]:
    """Δσz em cada ponto, dados I, Jx e Jy da base inteira já calculados."""
    q0, kx, ky, q_a = p.q0, p.kx, p.ky, p.alivio
    if p.fracao_comprimida == 1.0:
        return [(q0 - q_a) * i + kx * (x * i + jx) + ky * (y * i + jy)
                for (x, y, _), (i, jx, jy) in zip(pontos, influencias_base)]
    lados = _lados(p.poligono)
    saida = []
    for (x, y, z), (i_base, _, _) in zip(pontos, influencias_base):
        i, jx, jy = _influencia(lados, x, y, z)
        saida.append((q0 + kx * x + ky * y) * i + kx * jx + ky * jy
                     - q_a * i_base)
    return saida


# --------------------------------------------------------------------------- #
#  Combinações
# --------------------------------------------------------------------------- #
def cargas_de_servico(sapata: _SapataLida, res: _ResultadoLido
                      ) -> list[CargaServico]:
    """
    Combinações ELS rara e quase permanente levadas à base, na ordem em que
    estão em `sapata.combinacoes`.

        N = N_comb + peso próprio ;  Mx = Mx + Hy·h ;  My = My + Hx·h

    São os mesmos esforços de `EstadoTensao`. As combinações últimas ficam de
    fora: a prática só vale em serviço.
    [pratica: PC-BOUSSINESQ-pressao-linear-em-poligono]
    """
    cargas = []
    for comb in sapata.combinacoes:
        if comb.tipo in _TIPOS_SERVICO:
            e = comb.esforcos
            cargas.append(CargaServico(comb.nome, comb.tipo,
                                       e.N + res.peso_proprio,
                                       e.Mx + e.Hy * res.h, e.My + e.Hx * res.h))
    return cargas


def _pressao_da_carga(carga: CargaServico, a: float, b: float, alivio: float
                      ) -> tuple[PressaoLiquida | None, str]:
    """Pressão na base ou, sem equilíbrio, (None, motivo). ELU: ValueError."""
    if carga.tipo not in _TIPOS_SERVICO:
        raise ValueError(f"{carga.nome}: só combinações de serviço (ELS rara ou "
                         "quase permanente) têm tensões no solo em blocos.")
    N, Mx, My = carga.N, carga.Mx, carga.My
    if not N > 0.0:
        return None, SEM_COMPRESSAO
    if abs(My) / N >= a / 2.0 or abs(Mx) / N >= b / 2.0:
        return None, RESULTANTE_FORA
    plano = plano_sem_tracao(N, Mx, My, a, b)
    if plano is None:
        return None, SEM_EQUILIBRIO
    poligono = _retangulo(-a / 2.0, a / 2.0, -b / 2.0, b / 2.0)
    if plano.fracao_comprimida != 1.0:
        poligono = _recortar(poligono, plano.q0, plano.kx, plano.ky)
    return PressaoLiquida(plano.q0, plano.kx, plano.ky, tuple(poligono),
                          plano.fracao_comprimida, alivio, a, b), ""


# --------------------------------------------------------------------------- #
#  Malha
# --------------------------------------------------------------------------- #
def _graduar(s0: float, s1: float, h0: float, g: float) -> list[float]:
    """
    Divide [s0 ; s1] com tamanho-alvo h0 + g·s; extremos exatos.
    [req: REQ-BLOCOS-03-malha]
    """
    A, C = h0 + g * s0, h0 + g * s1
    n = max(1, math.ceil(math.log(C / A) / g - _FOLGA_TETO))
    return [s0, *((A * (C / A) ** (k / n) - h0) / g for k in range(1, n)), s1]


def _divisao_em_planta(lado: float, margem: float, h0: float
                       ) -> tuple[float, ...]:
    """
    Planos em x ou y, simétricos, com limite em 0 e nas bordas da base.
    [req: REQ-BLOCOS-03-malha]
    """
    n = 2 * max(1, math.ceil(lado / (2.0 * h0) - _FOLGA_TETO))
    meios = min(DIVISOES_BASE_MAX, max(DIVISOES_BASE_MIN, n)) // 2
    borda = lado / 2.0
    lado_positivo = [borda * k / meios for k in range(1, meios)] + [
        borda + s for s in _graduar(0.0, margem, h0, CRESCIMENTO_PLANTA)]
    return (*(-x for x in reversed(lado_positivo)), 0.0, *lado_positivo)


def _indice_da_camada(perfil: PerfilGeotecnico, z: float) -> int:
    """Índice da camada que `perfil.camada_em(z)` devolve."""
    for i, (topo, fundo, _) in enumerate(perfil.limites()):
        if topo <= z < fundo:
            return i
    return len(perfil.camadas) - 1


def montar_malha(a: float, b: float, hf: float,
                 perfil: PerfilGeotecnico | None = None,
                 profundidade: float | None = None,
                 divisoes: int = DIVISOES_PADRAO,
                 teto_blocos: int = TETO_BLOCOS) -> MalhaBlocos:
    """
    Malha de blocos sob a base e em volta dela, mais fina junto da sapata.

    Com B = mín(a, b): profundidade padrão 2B, aceita de 2B a 4B e limitada ao
    fundo do perfil; margem lateral de 1,5B. Há sempre um plano no eixo, na
    borda da base e em cada interface do perfil, e nenhum bloco atravessa uma
    interface. Se a malha passa de `teto_blocos`, os blocos crescem.
    [req: REQ-BLOCOS-03-malha]
    [pratica: PC-BOUSSINESQ-pressao-linear-em-poligono]

    Levanta ValueError com dimensões não positivas, profundidade fora da faixa,
    perfil que não passa da base ou teto de blocos inalcançável.
    """
    _validar_dominio_propagacao(0.0, a, b, 0.0)
    if divisoes < 2:
        raise ValueError(f"divisoes = {divisoes}: use 2 ou mais.")
    B = min(a, b)
    H = PROFUNDIDADE_MIN_B * B if profundidade is None else profundidade
    if not (PROFUNDIDADE_MIN_B * B - _TOL_COTA <= H
            <= PROFUNDIDADE_MAX_B * B + _TOL_COTA):
        raise ValueError(
            f"profundidade = {H} m: use de {PROFUNDIDADE_MIN_B * B:.2f} m a "
            f"{PROFUNDIDADE_MAX_B * B:.2f} m (2B a 4B).")
    cortes = [0.0]
    if perfil is not None:
        disponivel = perfil.profundidade_total - hf
        if disponivel <= _TOL_COTA:
            raise ValueError(PERFIL_ACIMA_DA_BASE)
        H = min(H, disponivel)
        for _, fundo, _ in perfil.limites():
            if cortes[-1] + _TOL_COTA < fundo - hf < H - _TOL_COTA:
                cortes.append(fundo - hf)
    cortes.append(H)

    h0 = B / divisoes
    while True:
        xs = _divisao_em_planta(a, MARGEM_LATERAL_B * B, h0)
        ys = _divisao_em_planta(b, MARGEM_LATERAL_B * B, h0)
        zs = [0.0]
        for s0, s1 in pairwise(cortes):
            zs += _graduar(s0, s1, h0, CRESCIMENTO_PROFUNDIDADE)[1:]
        blocos = (len(xs) - 1) * (len(ys) - 1) * (len(zs) - 1)
        if blocos <= teto_blocos:
            break
        if h0 >= B / 2.0:
            raise _TetoDeBlocosError(f"A malha precisa de {blocos} blocos, mais que "
                                     f"o teto de {teto_blocos}.")
        h0 = min(AUMENTO_DO_BLOCO * h0, B / 2.0)

    camadas = tuple(
        None if perfil is None else _indice_da_camada(perfil, hf + (z0 + z1) / 2.0)
        for z0, z1 in pairwise(zs))
    return MalhaBlocos(xs, ys, tuple(zs), camadas)


# --------------------------------------------------------------------------- #
#  Animação
# --------------------------------------------------------------------------- #
def _exigir_campo(campo: CampoCombinacao | Quadro | EnvoltoriaBlocos) -> None:
    if not campo.dsigma:
        motivo = getattr(campo, "motivo", "") or "nenhuma combinação calculada"
        raise ValueError(f"Sem tensões para mostrar: {motivo}.")


def quadro(de: CampoCombinacao | None, para: CampoCombinacao, t: float
           ) -> Quadro:
    """
    Quadro da animação no instante t, de 0 a 1.

        de = None ... t·para                      carregamento da combinação
        senão ....... (1 − t)·de + t·para         passagem entre combinações

    Interpola o campo, não os esforços: entre os extremos é transição de
    desenho, não etapa de obra. `resultado` só é True em t = 1, ou em t = 0 com
    `de` informado. Se uma das combinações não tem afundamento, o quadro também
    não tem.
    [req: REQ-BLOCOS-06-quadros-da-animacao]
    [pratica: PC-AFUNDAMENTO-POR-COLUNA-somente-desenho]

    Levanta ValueError se t sai de [0 ; 1] ou se falta o campo de uma das
    combinações.
    """
    if not 0.0 <= t <= 1.0:
        raise ValueError(f"t = {t}: use de 0 a 1.")
    _exigir_campo(para)
    if de is not None:
        _exigir_campo(de)
        if len(de.dsigma) != len(para.dsigma):
            raise ValueError("Os dois campos são de malhas diferentes.")

    afundamento = plano = None
    if para.afundamento is not None and para.plano_sapata is not None:
        if de is None:
            afundamento = _misturar(None, para.afundamento, t)
            plano = _misturar(None, para.plano_sapata, t)
        elif de.afundamento is not None and de.plano_sapata is not None:
            afundamento = _misturar(de.afundamento, para.afundamento, t)
            plano = _misturar(de.plano_sapata, para.plano_sapata, t)
    return Quadro(_misturar(None if de is None else de.dsigma, para.dsigma, t),
                  afundamento,
                  None if plano is None else (plano[0], plano[1], plano[2]),
                  t == 1.0 or (t == 0.0 and de is not None))


def _misturar(antes: Sequence[float] | None, depois: Sequence[float], t: float
              ) -> list[float]:
    """(1 − t)·antes + t·depois; sem `antes`, t·depois."""
    if antes is None:
        return [t * v for v in depois]
    return [(1.0 - t) * u + t * v for u, v in zip(antes, depois)]


def fator_de_desenho(campos: Sequence[CampoCombinacao], B: float) -> int:
    """
    Ampliação da deformação no desenho: o maior número da série 1, 2, 5, 10,
    20, 50... que não passa de mín(0,25·B/w_máx ; 0,5/ε_máx), nunca menor que 1.

    Os máximos são os de TODAS as combinações passadas, para a escala não mudar
    no meio da animação. Combinação sem afundamento não conta.
    [req: REQ-BLOCOS-06-quadros-da-animacao]
    [pratica: PC-AFUNDAMENTO-POR-COLUNA-somente-desenho]
    """
    if not B > 0.0:
        raise ValueError(f"B = {B} m: deve ser > 0.")
    maiores = [(max(c.afundamento), c.deformacao_max)
               for c in campos if c.afundamento]
    w_max = max((w for w, _ in maiores), default=0.0)
    if w_max <= 0.0:
        return 1
    teto = DESLOCAMENTO_MAX_B * B / w_max
    eps_max = max(eps for _, eps in maiores)
    if eps_max > 0.0:
        teto = min(teto, DEFORMACAO_MAX_DESENHO / eps_max)
    fator, decada = 1, 1
    while decada <= teto < math.inf:
        fator = max(m * decada for m in (1, 2, 5) if m * decada <= teto)
        decada *= 10
    return fator


# --------------------------------------------------------------------------- #
#  Afundamento por coluna
# --------------------------------------------------------------------------- #
class _Fatia(NamedTuple):
    """Fatia do solo, com as mesmas cotas de AnaliseRecalque.executar."""

    z0: float                     # topo e fundo, a partir da base [m]
    z1: float
    z_meio: float
    sigma_v0: float               # [kPa]
    indice: int                   # camada no perfil
    camada: Camada


def _fatiar(perfil: PerfilGeotecnico, hf: float, B: float) -> list[_Fatia]:
    """Fatias de 0,50 m até 2B ou o fundo do perfil."""
    z_fim = min(hf + INFLUENCIA_B * B, perfil.profundidade_total)
    n = max(1, math.ceil((z_fim - hf) / FATIA_ALVO))
    dz = (z_fim - hf) / n
    fatias = []
    for i in range(n):
        # Mesma ordem de contas do núcleo: numa interface que caia no meio da
        # fatia, um arredondamento diferente trocaria a camada.
        topo = hf + i * dz
        meio = 0.5 * (topo + (topo + dz))
        indice = _indice_da_camada(perfil, meio)
        fatias.append(_Fatia(i * dz, (i + 1) * dz, meio - hf,
                             perfil.tensao_vertical_efetiva(meio),
                             indice, perfil.camadas[indice]))
    return fatias


def _adensa(camada: Camada) -> bool:
    return (camada.tipo is TipoSubstrato.COESIVO
            and camada.Cc is not None and camada.e0 is not None)


def _deformacoes(fatia: _Fatia, dsigmas: Sequence[float]) -> list[float]:
    """ε da fatia em cada coluna; zero em rocha e onde Δσz <= 0."""
    camada = fatia.camada
    if camada.tipo is TipoSubstrato.ROCHA:
        return [0.0] * len(dsigmas)
    e0, Cc = camada.e0, camada.Cc
    if camada.tipo is TipoSubstrato.COESIVO and Cc is not None and e0 is not None:
        dz = fatia.z1 - fatia.z0
        Cs, svm = camada.indice_recompressao(), camada.OCR * fatia.sigma_v0
        return [recalque_adensamento(dz, e0, Cc, Cs, fatia.sigma_v0, ds, svm) / dz
                for ds in dsigmas]
    Es = camada.modulo_deformabilidade()
    return [max(0.0, ds) / Es for ds in dsigmas]


def _sem_repetir(valores: Iterable[str]) -> list[str]:
    return list(dict.fromkeys(valores))


# --------------------------------------------------------------------------- #
#  Espalhamento da carga
# --------------------------------------------------------------------------- #
def _trechos(m: MalhaBlocos, perfil: PerfilGeotecnico | None, hf: float
             ) -> list[Trecho]:
    """
    Fileiras vizinhas da mesma camada, unidas.
    [req: REQ-BLOCOS-10-espalhamento-da-carga]
    """
    if perfil is None:
        return [Trecho(CAMADA_SEM_PERFIL, 0.0, m.zs[-1], False)]
    limites = perfil.limites()
    cortes = [k for k in range(len(m.camadas))
              if k == 0 or m.camadas[k] != m.camadas[k - 1]]
    saida = []
    for k, proximo in pairwise([*cortes, len(m.camadas)]):
        topo, fundo, camada = limites[m.camadas[k] or 0]
        saida.append(Trecho(camada.nome, m.zs[k], m.zs[proximo],
                            topo - hf >= -_TOL_COTA
                            and fundo - hf <= m.zs[-1] + _TOL_COTA))
    return saida


def _grade_do_bulbo(lado: float, B: float, h_fim: float, z_fim: float
                    ) -> tuple[list[float], list[float]]:
    """
    Linhas h e z das isóbaras, juntas na borda da base e perto dela.
    [req: REQ-BLOCOS-10-espalhamento-da-carga]
    """
    borda, h0 = lado / 2.0, ISOBARA_PASSO_B * B
    dentro = _graduar(0.0, borda, h0, ISOBARA_CRESCIMENTO)
    fora = _graduar(0.0, h_fim - borda, h0, ISOBARA_CRESCIMENTO)
    metade = [*(borda - s for s in reversed(dentro[1:-1])), borda,
              *(borda + s for s in fora[1:-1]), h_fim]
    # A segunda parcela só vale com a sondagem acabando colada na base.
    topo = min(ISOBARA_TOPO_B * B, z_fim / 2.0)
    zs = [z for z in _graduar(0.0, z_fim, h0, ISOBARA_CRESCIMENTO) if z > topo]
    return [*(-h for h in reversed(metade)), 0.0, *metade], [topo, *zs]


def _isobara(nivel: float, tensao: float, hs: Sequence[float], zs: Sequence[float],
             valores: Sequence[Sequence[float]]) -> Isobara | None:
    """Curvas de Δσz = tensao na grade; None se o plano não chega a esse valor."""
    segmentos = [s for s in curvas_nivel(hs, zs, valores, tensao) if s[0] != s[1]]
    curvas = tuple(tuple((h, z) for h, z in c) for c in encadear_segmentos(segmentos))
    pontos = [p for c in curvas for p in c]
    if not pontos:
        return None
    z_fundo = max(z for _, z in pontos)
    fundo = min((p for p in pontos if p[1] >= z_fundo - _TOL_BORDA),
                key=lambda p: abs(p[0]))
    aberta = (z_fundo >= zs[-1] - _TOL_BORDA
              or max(abs(h) for h, _ in pontos) >= hs[-1] - _TOL_BORDA)
    return Isobara(nivel, tensao, curvas, fundo, aberta)


# --------------------------------------------------------------------------- #
#  Análise
# --------------------------------------------------------------------------- #
def _maior_vizinho(planos: Sequence[float], n: int) -> float:
    """Maior espaçamento entre o plano n e os vizinhos."""
    return max(v - u for u, v in pairwise(planos[max(0, n - 1):n + 2]))


def _descoladas(cargas: Sequence[CargaServico], fracoes: dict[int, float],
                maximos: Sequence[MaximoCamada], donos: Sequence[int]
                ) -> list[tuple[str, float]]:
    """
    Combinações com a base em parte descolada que governam alguma camada.
    `donos` traz o índice da combinação de cada máximo, porque o nome repete.
    [req: REQ-BLOCOS-10-espalhamento-da-carga]
    """
    governam = {i for m, i in zip(maximos, donos) if m.dsigma is not None}
    return [(cargas[i].nome, fracoes[i]) for i in sorted(governam)
            if fracoes[i] < 1.0]


def _supera(novo: MaximoCamada, atual: MaximoCamada) -> bool:
    """O novo máximo da camada toma o lugar do atual na envoltória."""
    if novo.dsigma is None:
        return False
    return (atual.dsigma is None
            or novo.dsigma > atual.dsigma + _TOL_EMPATE * abs(atual.dsigma))


class AnaliseBlocos:
    """
    Solo em blocos sob uma sapata já calculada, nas combinações de serviço.

    [pratica: PC-BOUSSINESQ-pressao-linear-em-poligono]
    [pratica: PC-AFUNDAMENTO-POR-COLUNA-somente-desenho]
    [pratica: PC-ESPRAIAMENTO-2V1H]

    Só lê `sapata` e `res`. Valores informativos, sem parecer sobre camada
    nenhuma (REQ-PROP-03).

    Atributos
    ---------
    cargas ................. combinações de serviço, na base
    malha .................. MalhaBlocos; None com `motivo_sem_malha`
    sigma_v0 ............... σ'v0 no centro de cada bloco [kPa]; None sem perfil
    avisos ................. sobre as tensões: sondagem curta e N.A. acima da base
    avisos_deformacao ...... sobre o desenho da deformação: argila tratada como
                             elástica e compressão secundária; vazia sem malha ou
                             sem deformação
    motivo_sem_malha ....... "" quando há malha
    motivo_sem_deformacao .. "" quando há deformação a desenhar
    trechos ................ camadas dentro da malha, para as cotas; [] sem malha
    profundidade_do_tronco . até onde vai o tronco 2V:1H [m]; 0 sem malha

    Ordem das listas: bloco = (k·ny + j)·nx + i ;
    vértice = (k·(ny + 1) + j)·(nx + 1) + i.
    """

    def __init__(self, sapata: _SapataLida, res: _ResultadoLido,
                 profundidade: float | None = None) -> None:
        solo = sapata.solo
        self._a, self._b, self._hf = res.a, res.b, solo.hf
        self._perfil: PerfilGeotecnico | None = solo.perfil
        self._alivio = solo.sobrecarga_no_nivel_da_base()
        self.cargas = cargas_de_servico(sapata, res)
        self.malha: MalhaBlocos | None = None
        self.sigma_v0: list[float] | None = None
        self.avisos: list[str] = []
        self.avisos_deformacao: list[str] = []
        self.motivo_sem_malha = ""
        self.motivo_sem_deformacao = ""
        self.trechos: list[Trecho] = []
        self.profundidade_do_tronco = 0.0
        self._isobaras: dict[tuple[int, str, float, tuple[float, ...]],
                             list[Isobara]] = {}
        self._campos: dict[int, CampoCombinacao] = {}
        self._tensoes_por_esforco: dict[Ponto, _Tensoes] = {}
        self._colunas_por_esforco: dict[Ponto, tuple[
            list[float], tuple[float, float, float], float]] = {}
        self._base_nas_colunas: tuple[list[Ponto], list[Influencia]] | None = None
        self._fatias: list[_Fatia] = []
        self._base = _lados_da_base(self._a, self._b)

        if not self.cargas:
            self.motivo_sem_malha = SEM_COMBINACAO
        elif (self._perfil is not None and
              self._perfil.profundidade_total - self._hf <= _TOL_COTA):
            self.motivo_sem_malha = PERFIL_ACIMA_DA_BASE
        else:
            try:
                self.malha = montar_malha(self._a, self._b, self._hf, self._perfil,
                                          profundidade)
            except _TetoDeBlocosError:
                self.motivo_sem_malha = CAMADAS_DEMAIS
        if self.malha is None:
            self.motivo_sem_deformacao = self.motivo_sem_malha
            return
        self.trechos = _trechos(self.malha, self._perfil, self._hf)
        self.profundidade_do_tronco = min(INFLUENCIA_B * min(self._a, self._b),
                                          self.malha.zs[-1])
        self._preparar_pontos(self.malha)
        self._preparar_deformacao()

    # ------------------------------------------------------------ preparação
    def _preparar_pontos(self, m: MalhaBlocos) -> None:
        """Centros dos blocos e topos das camadas, com I, Jx e Jy da base."""
        cx, cy, cz = ([(u + v) / 2.0 for u, v in pairwise(s)]
                      for s in (m.xs, m.ys, m.zs))
        self._centros = [(x, y, z) for z in cz for y in cy for x in cx]
        self._preparar_camadas(m, cz)
        self._planta = [(x, y) for y in m.ys for x in m.xs]
        self._pontos_topo = [(x, y, topo.z) for topo in self._topos
                             for x, y in self._planta]
        self._base_nos_centros = self._influencia_da_base(self._centros)
        self._base_nos_topos = self._influencia_da_base(self._pontos_topo)

    def _preparar_camadas(self, m: MalhaBlocos, cz: Sequence[float]) -> None:
        """Nome da camada por fileira, topos e σ'v0 no centro dos blocos."""
        perfil = self._perfil
        if perfil is None:
            self._nomes = [CAMADA_SEM_PERFIL] * len(cz)
            self._topos = [_Topo(CAMADA_SEM_PERFIL, 0.0, None)]
            return
        na_planta = (len(m.xs) - 1) * (len(m.ys) - 1)
        self._nomes = [perfil.camadas[i or 0].nome for i in m.camadas]
        self.sigma_v0 = [s for z in cz for s in
                         [perfil.tensao_vertical_efetiva(self._hf + z)] * na_planta]
        self._topos = [
            _Topo(self._nomes[k], m.zs[k],
                  perfil.tensao_vertical_efetiva(self._hf + m.zs[k]))
            for k, indice in enumerate(m.camadas)
            if k == 0 or indice != m.camadas[k - 1]]

    def _influencia_da_base(self, pontos: Sequence[Ponto]) -> list[Influencia]:
        return [_influencia(self._base, *p) for p in pontos]

    def _preparar_deformacao(self) -> None:
        """Fatias, dados que faltam e avisos comuns às combinações."""
        perfil = self._perfil
        if perfil is None:
            self.motivo_sem_deformacao = SEM_PERFIL
            return
        B = min(self._a, self._b)
        v = INFLUENCIA_B * B
        disponivel = perfil.profundidade_total - self._hf
        if disponivel < v - _TOL_COTA:
            self.avisos.append(f"A sondagem termina a {disponivel:.2f} m da base, "
                               f"antes de 2B = {v:.2f} m.")
        u = perfil.poropressao(self._hf)
        if u > 0.0:
            self.avisos.append(
                "N.A. acima da base: o alívio usa só a tensão efetiva, e o "
                f"acréscimo fica até {u:.1f} kPa maior.")

        fatias = _fatiar(perfil, self._hf, B)
        camadas = list({f.indice: f.camada for f in fatias}.values())
        elasticas = [c for c in camadas
                     if c.tipo is not TipoSubstrato.ROCHA and not _adensa(c)]
        sem_dado = [c.nome for c in elasticas
                    if not (c.modulo_deformabilidade_opcional() or 0.0) > 0.0]
        if sem_dado:
            self.motivo_sem_deformacao = (
                f"Faltam dados de deformação em: {', '.join(_sem_repetir(sem_dado))}. "
                "Informe Es ou N_SPT; na argila, Cc e e0.")
            return
        self._fatias = fatias
        self.avisos_deformacao += _sem_repetir(
            f"Camada {c.nome}: sem Cc e e0, tratada como elástica."
            for c in elasticas if c.tipo is TipoSubstrato.COESIVO)
        if any(_adensa(c) and c.C_alpha for c in camadas):
            self.avisos_deformacao.append(
                "A compressão secundária não entra no desenho.")

    # -------------------------------------------------------------- tensões
    def _exigir_malha(self) -> MalhaBlocos:
        if self.malha is None:
            raise ValueError(self.motivo_sem_malha)
        return self.malha

    def _tensoes(self, m: MalhaBlocos, indice: int) -> _Tensoes:
        """Tensões e máximos por camada da combinação, sem afundamento."""
        carga = self.cargas[indice]
        chave = (carga.N, carga.Mx, carga.My)
        guardado = self._tensoes_por_esforco.get(chave)
        if guardado is None:
            pressao, motivo = _pressao_da_carga(carga, self._a, self._b, self._alivio)
            guardado = _Tensoes(None, motivo, [], []) if pressao is None else _Tensoes(
                pressao, "",
                _acrescimos(pressao, self._centros, self._base_nos_centros),
                self._maximos(m, pressao))
            self._tensoes_por_esforco[chave] = guardado
        return guardado._replace(maximos=[
            x if x.dsigma is None else x._replace(combinacao=carga.nome)
            for x in guardado.maximos])

    def _maximos(self, m: MalhaBlocos, pressao: PressaoLiquida
                 ) -> list[MaximoCamada]:
        """
        Maior Δσz no topo de cada camada, buscado a partir do melhor vértice.
        [req: REQ-BLOCOS-04-tensoes-por-bloco-e-por-camada]
        """
        nos_topos = _acrescimos(pressao, self._pontos_topo, self._base_nos_topos)
        n = len(self._planta)
        saida = []
        for c, topo in enumerate(self._topos):
            x, y, maior = self._buscar_maximo(m, pressao, topo.z,
                                              nos_topos[c * n:(c + 1) * n])
            if maior <= SEM_ACRESCIMO_ATE:
                saida.append(MaximoCamada(topo.camada, topo.z, None, None, None,
                                          topo.sigma_v0, None, ""))
            else:
                saida.append(MaximoCamada(
                    topo.camada, topo.z, x, y, maior, topo.sigma_v0,
                    None if topo.sigma_v0 is None else topo.sigma_v0 + maior, ""))
        return saida

    def _buscar_maximo(self, m: MalhaBlocos, pressao: PressaoLiquida, z: float,
                       nos_vertices: Sequence[float]) -> tuple[float, float, float]:
        """
        (x, y, Δσz) do maior valor no plano z, dados os valores nos vértices.

        Parte do melhor vértice (no empate, o mais perto do eixo) e anda para o
        melhor de 8 vizinhos, com o passo cada vez menor, até z/40. Em z = 0 o
        vértice já é a resposta exata.
        [req: REQ-BLOCOS-04-tensoes-por-bloco-e-por-camada]
        """
        corte = max(nos_vertices)
        corte -= _TOL_EMPATE * abs(corte)
        partida = min((p for p, v in enumerate(nos_vertices) if v >= corte),
                      key=lambda p: math.hypot(*self._planta[p]))
        x, y = self._planta[partida]
        maior = nos_vertices[partida]
        if z == 0.0:
            return x, y, maior
        j, i = divmod(partida, len(m.xs))
        sx, sy = _maior_vizinho(m.xs, i), _maior_vizinho(m.ys, j)
        s = PASSO_INICIAL_BUSCA
        while s * max(sx, sy) > PASSO_FINAL_BUSCA_Z * z:
            pontos = [(min(max(x + u * s * sx, m.xs[0]), m.xs[-1]),
                       min(max(y + v * s * sy, m.ys[0]), m.ys[-1]), z)
                      for v in (0, -1, 1) for u in (0, -1, 1) if u or v]
            valores = _acrescimos(pressao, pontos, self._influencia_da_base(pontos))
            melhor = max(range(len(pontos)), key=valores.__getitem__)
            if valores[melhor] > maior + _TOL_EMPATE * abs(maior):
                (x, y, _), maior = pontos[melhor], valores[melhor]
            else:
                s /= 2.0
        return x, y, maior

    def _avisar(self, campo: CampoCombinacao, p: PressaoLiquida) -> None:
        """
        Avisos e notas sobre a pressão na base.
        [req: REQ-BLOCOS-02-combinacoes-e-carga-na-base]
        """
        carga = campo.carga
        if p.fracao_comprimida < 1.0:
            pico = p.q0 + abs(p.kx) * p.a / 2.0 + abs(p.ky) * p.b / 2.0
            parte = min(99.9, 100.0 * p.fracao_comprimida)
            campo.avisos.append(
                f"Só {parte:.1f} % da base encosta no solo. A pressão foi "
                f"refeita sem tração; o pico é de {pico:.1f} kPa.")
            # O núcleo não verifica a quase permanente na base.
            if carga.tipo is TipoCombinacao.ELS_RARA and min(
                    6.0 * abs(carga.My) / (carga.N * p.a),
                    6.0 * abs(carga.Mx) / (carga.N * p.b)
                    ) >= _EXCENTRICIDADE_DESPREZIVEL:
                campo.notas.append(
                    "A verificação de tensão na base usa a área efetiva de "
                    "Meyerhof e mostra outro valor.")
        if carga.N / (p.a * p.b) <= p.alivio:
            campo.avisos.append("A pressão média não passa do alívio da escavação "
                                f"({p.alivio:.1f} kPa).")

    # ---------------------------------------------------------- afundamento
    def _colunas(self, m: MalhaBlocos, pressao: PressaoLiquida
                 ) -> tuple[list[float], tuple[float, float, float], float]:
        """(afundamento por vértice, plano da sapata, maior deformação)."""
        n = len(self._planta)
        if self._base_nas_colunas is None:
            pontos = [(x, y, f.z_meio) for f in self._fatias for x, y in self._planta]
            self._base_nas_colunas = (pontos, self._influencia_da_base(pontos))
        dsigmas = _acrescimos(pressao, *self._base_nas_colunas)
        eps = [_deformacoes(f, dsigmas[i * n:(i + 1) * n])
               for i, f in enumerate(self._fatias)]
        afundamento: list[float] = []
        for z in m.zs:
            w = [0.0] * n
            for f, eps_fatia in zip(self._fatias, eps):
                trecho = f.z1 - max(f.z0, z)
                if trecho > _TOL_BORDA:
                    w = [s + e * trecho for s, e in zip(w, eps_fatia)]
            afundamento += w
        return (afundamento, self._plano_da_sapata(afundamento[:n]),
                max(map(max, eps)))

    def _plano_da_sapata(self, w_na_base: Sequence[float]
                         ) -> tuple[float, float, float]:
        """Mínimos quadrados de w sob a base, com pesos de trapézio."""
        meio_a, meio_b = self._a / 2.0, self._b / 2.0
        sp = spw = spx = spy = sx = sy = 0.0
        for (x, y), w in zip(self._planta, w_na_base):
            if abs(x) > meio_a or abs(y) > meio_b:
                continue
            p = (0.5 if abs(x) == meio_a else 1.0) * (0.5 if abs(y) == meio_b else 1.0)
            sp += p
            spw += p * w
            spx += p * w * x
            spy += p * w * y
            sx += p * x * x
            sy += p * y * y
        return spw / sp, spx / sx, spy / sy

    def _afundar(self, m: MalhaBlocos, campo: CampoCombinacao,
                 pressao: PressaoLiquida) -> None:
        """
        Põe no campo o afundamento e a nota dele; com ε_máx > 0,5, só o aviso.
        [req: REQ-BLOCOS-05-afundamento]
        """
        carga = campo.carga
        chave = (carga.N, carga.Mx, carga.My)
        if chave not in self._colunas_por_esforco:
            self._colunas_por_esforco[chave] = self._colunas(m, pressao)
        afundamento, plano, campo.deformacao_max = self._colunas_por_esforco[chave]
        if campo.deformacao_max > DEFORMACAO_MAX:
            campo.avisos.append(
                "Deformação não desenhada: uma fatia do solo encurtaria "
                f"{100.0 * campo.deformacao_max:.0f} %, fora do que este cálculo "
                "representa.")
            return
        campo.afundamento, campo.plano_sapata = afundamento, plano
        if carga.tipo is TipoCombinacao.ELS_RARA and any(
                _adensa(f.camada) for f in self._fatias):
            campo.notas.append(
                "Na argila, o afundamento supõe esta carga agindo por muitos anos, "
                "o que não vale para o vento.")

    # -------------------------------------------------------------- consulta
    def _exigir_combinacao(self, indice: int) -> None:
        if not 0 <= indice < len(self.cargas):
            raise IndexError(f"Não há combinação de índice {indice}.")

    def campo(self, indice: int) -> CampoCombinacao:
        """
        Tensões e afundamento da combinação `cargas[indice]`, calculados na
        primeira chamada e guardados. Combinação recusada volta com `motivo` e
        sem campo.

        [pratica: PC-BOUSSINESQ-pressao-linear-em-poligono]
        [pratica: PC-AFUNDAMENTO-POR-COLUNA-somente-desenho]

        Levanta ValueError sem malha ou com combinação última; IndexError com
        índice fora da lista.
        """
        m = self._exigir_malha()
        self._exigir_combinacao(indice)
        if indice in self._campos:
            return self._campos[indice]
        carga = self.cargas[indice]
        pressao, motivo, dsigma, maximos = self._tensoes(m, indice)
        campo = CampoCombinacao(carga, motivo, pressao, dsigma, maximos=maximos)
        if pressao is not None:
            self._avisar(campo, pressao)
            if self._fatias:
                self._afundar(m, campo, pressao)
        self._campos[indice] = campo
        return campo

    def envoltoria(self) -> Iterator[EnvoltoriaBlocos]:
        """
        Maior Δσz de cada bloco e de cada camada entre as combinações válidas.
        Cada passo do iterador inclui mais uma combinação; o último é o
        completo. No empate fica a primeira combinação; camada com acréscimo
        ganha de camada sem.

        Os valores não ocorrem juntos: não há afundamento nem animação.
        [pratica: PC-BOUSSINESQ-pressao-linear-em-poligono]

        Sem nenhuma combinação válida, dá um só passo, com as listas vazias e as
        excluídas. Levanta ValueError sem malha.
        """
        return self._passos_da_envoltoria(self._exigir_malha())

    def _passos_da_envoltoria(self, m: MalhaBlocos) -> Iterator[EnvoltoriaBlocos]:
        excluidas: list[tuple[str, str]] = []
        fracoes: dict[int, float] = {}            # combinações válidas
        for i, carga in enumerate(self.cargas):
            pressao, motivo = _pressao_da_carga(carga, self._a, self._b, self._alivio)
            if pressao is None:
                excluidas.append((carga.nome, motivo))
            else:
                fracoes[i] = pressao.fracao_comprimida
        if not fracoes:
            yield EnvoltoriaBlocos([], [], [], 0, 0, excluidas, [])
            return
        dsigma: list[float] = []
        governante: list[int] = []
        maximos: list[MaximoCamada] = []
        donos: list[int] = []                     # combinação de cada máximo
        for passo, i in enumerate(fracoes, 1):
            _, _, novo, novos_maximos = self._tensoes(m, i)
            if passo == 1:
                dsigma, governante = list(novo), [i] * len(novo)
                maximos, donos = novos_maximos, [i] * len(novos_maximos)
            else:
                governante = [i if v > u else g
                              for u, v, g in zip(dsigma, novo, governante)]
                dsigma = [max(u, v) for u, v in zip(dsigma, novo)]
                trocar = [_supera(n, atual) for atual, n in zip(maximos, novos_maximos)]
                donos = [i if t else d for t, d in zip(trocar, donos)]
                maximos = [n if t else atual
                           for t, atual, n in zip(trocar, maximos, novos_maximos)]
            yield EnvoltoriaBlocos(dsigma, governante, maximos, passo,
                                   len(fracoes), list(excluidas),
                                   _descoladas(self.cargas, fracoes, maximos, donos))

    def bloco(self, campo_ou_quadro: CampoCombinacao | Quadro | EnvoltoriaBlocos,
              i: int, j: int, k: int) -> dict[str, Any]:
        """
        Leitura de um bloco de um CampoCombinacao, Quadro ou EnvoltoriaBlocos.

        Chaves: x0, x1, y0, y1, z0, z1 [m]; camada; dsigma, sigma_v0 e sigma_v
        [kPa] (os dois últimos None sem perfil); sob_a_base; afundamento [m],
        média dos 8 vértices, None fora da base, sem deformação, na envoltória
        ou em quadro de transição; resultado, False só em quadro de transição,
        em que nenhum número deve ser mostrado.
        [pratica: PC-BOUSSINESQ-pressao-linear-em-poligono]
        [pratica: PC-AFUNDAMENTO-POR-COLUNA-somente-desenho]

        Levanta ValueError sem campo ou com campo de outra malha e IndexError
        fora da malha. Não percebe o campo de outra sapata com a mesma malha:
        quem guarda campos de duas sapatas tem de separá-los.
        """
        m = self._exigir_malha()
        _exigir_campo(campo_ou_quadro)
        nx, ny, nz = len(m.xs) - 1, len(m.ys) - 1, len(m.zs) - 1
        if len(campo_ou_quadro.dsigma) != nx * ny * nz:
            raise ValueError("O campo é de outra malha.")
        if not (0 <= i < nx and 0 <= j < ny and 0 <= k < nz):
            raise IndexError(f"Bloco ({i}; {j}; {k}) fora da malha de "
                             f"{nx} x {ny} x {nz}.")
        n = (k * ny + j) * nx + i
        dsigma = campo_ou_quadro.dsigma[n]
        sigma_v0 = None if self.sigma_v0 is None else self.sigma_v0[n]
        sob_a_base = (abs(m.xs[i] + m.xs[i + 1]) < self._a
                      and abs(m.ys[j] + m.ys[j + 1]) < self._b)
        resultado = not isinstance(campo_ou_quadro, Quadro) or campo_ou_quadro.resultado
        w = (None if isinstance(campo_ou_quadro, EnvoltoriaBlocos)
             else campo_ou_quadro.afundamento)
        afundamento = None
        if w and sob_a_base and resultado:
            afundamento = sum(
                w[(kv * (ny + 1) + jv) * (nx + 1) + iv]
                for kv in (k, k + 1) for jv in (j, j + 1) for iv in (i, i + 1)) / 8.0
        return {
            "x0": m.xs[i], "x1": m.xs[i + 1], "y0": m.ys[j], "y1": m.ys[j + 1],
            "z0": m.zs[k], "z1": m.zs[k + 1],
            "camada": self._nomes[k],
            "dsigma": dsigma, "sigma_v0": sigma_v0,
            "sigma_v": None if sigma_v0 is None else sigma_v0 + dsigma,
            "sob_a_base": sob_a_base, "afundamento": afundamento,
            "resultado": resultado}

    # -------------------------------------------------- espalhamento da carga
    def _carga_liquida(self, indice: int) -> tuple[PressaoLiquida | None, float, str]:
        """
        (pressão, q líquida média, "") da combinação, ou (None, 0, motivo).

            q_m = N/(a·b) − alívio, na base inteira
        """
        self._exigir_malha()
        self._exigir_combinacao(indice)
        carga = self.cargas[indice]
        pressao, motivo = _pressao_da_carga(carga, self._a, self._b, self._alivio)
        if pressao is None:
            return None, 0.0, motivo
        q_m = carga.N / (self._a * self._b) - self._alivio
        if q_m <= SEM_ACRESCIMO_ATE:
            return None, 0.0, SEM_CARGA_LIQUIDA
        return pressao, q_m, ""

    def q_liquida_media(self, indice: int) -> float | None:
        """
        Pressão líquida média da combinação na base inteira [kPa].

            q_m = N/(a·b) − alívio

        É a referência das isóbaras e vale também com a base em parte
        descolada. None com a combinação recusada ou sem carga líquida.
        [req: REQ-BLOCOS-10-espalhamento-da-carga]
        [pratica: PC-BOUSSINESQ-pressao-linear-em-poligono]

        Levanta ValueError sem malha e IndexError com índice fora da lista.
        """
        pressao, q_m, _ = self._carga_liquida(indice)
        return None if pressao is None else q_m

    def motivo_sem_espalhamento(self, indice: int) -> str:
        """
        Por que a combinação não tem tronco 2V:1H; "" quando tem.

        O tronco supõe pressão em toda a base: com a base em parte descolada ele
        não se aplica, mas as isóbaras continuam válidas.
        [req: REQ-BLOCOS-10-espalhamento-da-carga]
        [pratica: PC-ESPRAIAMENTO-2V1H]

        Levanta ValueError sem malha e IndexError com índice fora da lista.
        """
        pressao, _, motivo = self._carga_liquida(indice)
        if pressao is not None and pressao.fracao_comprimida < 1.0:
            return BASE_DESCOLADA
        return motivo

    def espalhamento(self, indice: int, z: float) -> Espalhamento | None:
        """
        Seção do tronco 2V:1H da combinação, z abaixo da base.

            a_eq = a + z ;  b_eq = b + z ;  Δσ_área = q_m·a·b/(a_eq·b_eq)

        q_m é a pressão líquida média da combinação. Com excentricidade o valor
        continua sendo a média na área. Método não normativo e informativo.
        [req: REQ-BLOCOS-10-espalhamento-da-carga]
        [pratica: PC-ESPRAIAMENTO-2V1H]

        None com `motivo_sem_espalhamento`. Levanta ValueError sem malha ou com
        z fora de [0 ; profundidade_do_tronco] e IndexError com índice fora da
        lista.
        """
        motivo = self.motivo_sem_espalhamento(indice)
        self._exigir_z_do_tronco(z)
        if motivo:
            return None
        _, q_m, _ = self._carga_liquida(indice)
        a_eq, b_eq = self._a + z, self._b + z
        dsigma = acrescimo_tensao_2v1h(q_m, self._a, self._b, z)
        return Espalhamento(z, a_eq, b_eq, dsigma, dsigma * a_eq * b_eq)

    def contorno_do_tronco(self, indice: int, eixo: str, plano: float, z: float
                           ) -> tuple[PontoCorte, ...]:
        """
        Corte do tronco 2V:1H, da base até z, por um plano vertical: quatro
        pontos (h, z) [m], ou () sem tronco ou se ele não alcança o plano.

        `eixo` é a normal do plano: "y" é o plano y = cte, com h = x; "x" é o
        plano x = cte, com h = y.
        [req: REQ-BLOCOS-10-espalhamento-da-carga]
        [pratica: PC-ESPRAIAMENTO-2V1H]

        Levanta ValueError como `espalhamento`, e também com outro eixo ou plano
        fora da malha.
        """
        motivo = self.motivo_sem_espalhamento(indice)
        self._exigir_z_do_tronco(z)
        no_plano, na_normal = self._lados_do_corte(eixo, plano)
        z_i = max(0.0, 2.0 * abs(plano) - na_normal)
        if motivo or z_i >= z:
            return ()
        topo, fundo = (no_plano + z_i) / 2.0, (no_plano + z) / 2.0
        return (-topo, z_i), (-fundo, z), (fundo, z), (topo, z_i)

    def isobaras(self, indice: int, eixo: str = "y", plano: float = 0.0,
                 niveis: Sequence[float] = NIVEIS_ISOBARAS) -> list[Isobara]:
        """
        Bulbo de tensões da combinação num plano vertical: linhas em que Δσz de
        Boussinesq vale nivel·q_m. Eixo e plano como em `contorno_do_tronco`.

        Vale também com a base em parte descolada. Nível que o plano não alcança
        fica fora da lista. Calculado quando pedido e guardado. Método não
        normativo e informativo.
        [req: REQ-BLOCOS-10-espalhamento-da-carga]
        [pratica: PC-BOUSSINESQ-pressao-linear-em-poligono]

        Levanta ValueError sem malha, com eixo ou plano inválido ou nível fora
        de ]0 ; 1], e IndexError com índice fora da lista.
        """
        pressao, q_m, _ = self._carga_liquida(indice)
        self._lados_do_corte(eixo, plano)
        if not all(0.0 < n <= 1.0 for n in niveis):
            raise ValueError(f"niveis = {tuple(niveis)}: use valores acima de 0 e até 1.")
        if pressao is None:
            return []
        chave = (indice, eixo, plano, tuple(niveis))
        if chave not in self._isobaras:
            self._isobaras[chave] = self._calcular_isobaras(
                pressao, eixo, plano, [(n, n * q_m) for n in niveis])
        return list(self._isobaras[chave])

    def _calcular_isobaras(self, pressao: PressaoLiquida, eixo: str, plano: float,
                           niveis: Sequence[tuple[float, float]]) -> list[Isobara]:
        m = self._exigir_malha()
        lado, _ = self._lados_do_corte(eixo, plano)
        hs, zs = _grade_do_bulbo(lado, min(self._a, self._b),
                                 (m.xs if eixo == "y" else m.ys)[-1], m.zs[-1])
        pontos = [(h, plano, z) if eixo == "y" else (plano, h, z)
                  for z in zs for h in hs]
        campo = _acrescimos(pressao, pontos, self._influencia_da_base(pontos))
        valores = [campo[k:k + len(hs)] for k in range(0, len(campo), len(hs))]
        curvas = (_isobara(nivel, tensao, hs, zs, valores)
                  for nivel, tensao in niveis if tensao > SEM_ACRESCIMO_ATE)
        return [c for c in curvas if c is not None]

    def _exigir_z_do_tronco(self, z: float) -> None:
        if not 0.0 <= z <= self.profundidade_do_tronco + _TOL_BORDA:
            raise ValueError(f"z = {z} m: use de 0 a {self.profundidade_do_tronco:.2f} "
                             "m, a partir da base.")

    def _lados_do_corte(self, eixo: str, plano: float) -> tuple[float, float]:
        """Lado da base contido no plano e lado na direção da normal [m]."""
        m = self._exigir_malha()
        if eixo not in ("x", "y"):
            raise ValueError(f"eixo = {eixo!r}: use \"x\" ou \"y\".")
        fim = (m.xs if eixo == "x" else m.ys)[-1]
        if not abs(plano) <= fim + _TOL_BORDA:
            raise ValueError(f"plano {eixo} = {plano} m: use de {-fim:.2f} m a "
                             f"{fim:.2f} m, dentro da malha.")
        return (self._a, self._b) if eixo == "y" else (self._b, self._a)
