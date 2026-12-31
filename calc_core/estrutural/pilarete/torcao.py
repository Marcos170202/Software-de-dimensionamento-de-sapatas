"""ELU de TORÇÃO do pilarete, com cortante e com solicitações normais.

Ref.: ABNT NBR 6118:2023, itens 17.5.1.2 a 17.5.1.6, p. 139-142
[rule: NBR6118-17.5.1.2-armadura-minima-de-torcao]
[rule: NBR6118-17.5.1.4.1-secao-vazada-equivalente]
[rule: NBR6118-17.5.1.5-TRd2-biela-da-torcao]
[rule: NBR6118-17.5.1.6-TRd3-TRd4-armaduras-de-torcao]

Ref.: ABNT NBR 6118:2023, itens 17.7.1 e 17.7.2, p. 144-145
[rule: NBR6118-17.7.1-flexao-e-torcao]
[rule: NBR6118-17.7.2-cortante-com-torcao]

Ref.: ABNT NBR 6118:2023, item 22.3.2, p. 184 (Emenda 1:2026, p. 16)
[rule: NBR6118-22.3.2-limites-fcd1-fcd2-fcd3]

[deriv: DER-torcao-Ae-ue-do-retangulo]
[deriv: DER-soma-de-cortante-e-torcao-por-ramo-externo]
[req: REQ-PILARETE-22-torcao]
[req: REQ-PILARETE-23-cortante-com-torcao-e-a-area-do-estribo]
[req: REQ-PILARETE-24-compressao-com-torcao]

O ERRO MAIS PROVÁVEL AQUI: A90 é a área de UM ramo do estribo, dentro de uma
parede. Somar com a armadura do cortante e dividir pelos dois ramos corta a
torção pela metade, do lado INSEGURO, e nenhuma conferência de unidade pega.

Unidades: kN, m, kN·m; tensões em MPa; ângulos em graus.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from functools import lru_cache

from calc_core.estrutural.dominio import (
    DECLARADO_EM_TEXTO,
    RecusaForaDeDominio,
    exigir_intervalo,
    exigir_positivo,
    numero,
)
from calc_core.estrutural.materiais_6118 import (
    EPS_S_MAXIMO,
    eps_c2,
    eps_cu,
    eta_c,
    n_diagrama,
)
from calc_core.estrutural.pilarete.classificacao import (
    FAIXA_A_ELEMENTO_LINEAR,
    ResultadoClassificacao,
)
from calc_core.estrutural.pilarete.cortante import (
    MODELO_I,
    TETO_F_YWD_MPA,
    alpha_v2,
)
from calc_core.estrutural.pilarete.ramos import TOLERANCIA_DE_POSICAO_M
from calc_core.estrutural.pilarete.secao import (
    BarraLongitudinal,
    SecaoRetangular,
)
from calc_core.sapata_isolada.materiais import Aco, Concreto

__all__ = [
    "COMPRESSAO_ACEITA_PELO_ENGENHEIRO",
    "COMPRESSAO_ATENDE",
    "COMPRESSAO_DECISAO_DO_ENGENHEIRO",
    "COMPRESSAO_NAO_ATENDE",
    "COMPRESSAO_NAO_CALCULADA",
    "TORCAO_NAO_INFORMADA",
    "TORCAO_RECUSADA",
    "TORCAO_VERIFICADA",
    "TORCAO_ZERO",
    "A90_por_s",
    "A_sl_de_T_Rd4",
    "ResultadoTorcao",
    "SecaoEquivalente",
    "T_Rd2",
    "f_cd1_e_f_cd2",
    "ordem_no_contorno",
    "parcelas_do_contorno",
    "recusar_torcao_na_faixa_B",
    "secao_equivalente",
    "tau_Td",
    "taxa_minima",
    "tensao_media_no_concreto",
    "tensao_principal_de_compressao",
    "verificar",
]

TORCAO_NAO_INFORMADA = "NAO_INFORMADA"
TORCAO_ZERO = "INFORMADA_IGUAL_A_ZERO"
TORCAO_VERIFICADA = "VERIFICADA"
TORCAO_RECUSADA = "RECUSADA_FORA_DA_FAIXA_A"
"""T diferente de zero em pilarete com altura menor que 3 vezes o maior lado."""

COMPRESSAO_ATENDE = "ATENDE"
COMPRESSAO_NAO_ATENDE = "NAO_ATENDE"
COMPRESSAO_DECISAO_DO_ENGENHEIRO = "DECISAO_DO_ENGENHEIRO"
COMPRESSAO_ACEITA_PELO_ENGENHEIRO = "ACEITA_PELO_ENGENHEIRO"
COMPRESSAO_NAO_CALCULADA = "NAO_CALCULADA"

ESPACAMENTO_MAXIMO_COM_TORCAO_MM = 350.0
"""Entre eixos de barras vizinhas, no contorno, quando há torção.

Ref.: ABNT NBR 6118:2023, item 18.3.4, p. 151
[rule: NBR6118-18.3.4-detalhamento-da-torcao]
"""

TETO_F_YWK_NA_TAXA_MINIMA_MPA = 500.0
"""f_ywk máximo na taxa mínima de 17.5.1.2 (p. 140)."""

_FOLGA = 1.0e-9
"""Folga relativa das comparações, só para o arredondamento do computador."""


@dataclass(frozen=True)
class SecaoEquivalente:
    """Seção vazada equivalente do retângulo cheio.

    Ref.: ABNT NBR 6118:2023, item 17.5.1.4.1, p. 140-141 (Emenda 1, p. 11)
    [rule: NBR6118-17.5.1.4.1-secao-vazada-equivalente]
    [deriv: DER-torcao-Ae-ue-do-retangulo]
    """

    c1: float
    """Da face ao EIXO da barra de canto [m], pela posição real."""
    A_sobre_u: float
    he: float
    """Espessura da parede [m]."""
    origem_de_he: str
    """``"2·c1"``, ``"A/u"`` ou ``"A/u (segunda tentativa)"``."""
    Ae: float
    """Área dentro da linha média da parede [m²]."""
    ue: float
    """Perímetro da linha média [m]."""


def secao_equivalente(*, h_secao: float, b_secao: float, c1: float,
                      segunda_tentativa: bool = False) -> SecaoEquivalente:
    """he, Ae e ue do retângulo cheio. RECUSA se a parede não cabe.

    Ref.: ABNT NBR 6118:2023, item 17.5.1.4.1, p. 140-141 (Emenda 1, p. 11)
    [rule: NBR6118-17.5.1.4.1-secao-vazada-equivalente]
    [deriv: DER-torcao-Ae-ue-do-retangulo]

        he = min(2·c1 ; A/u),  Ae = (b − 2·c1)·(h − 2·c1),
        ue = 2·(b + h − 4·c1)

        segunda tentativa (só com A/u > 2·c1):
        he = A/u,  Ae = (b − he)·(h − he),  ue = 2·(b + h − 2·he)
    """
    for nome, valor in (("h_secao", h_secao), ("b_secao", b_secao), ("c1", c1)):
        exigir_positivo(nome, valor,
                        fonte="ABNT NBR 6118:2023, 17.5.1.4.1, p. 140",
                        apoio_no_ruleset="NBR6118-17.5.1.4.1-secao-vazada-equivalente")
    A_sobre_u = h_secao * b_secao / (2.0 * (h_secao + b_secao))
    if segunda_tentativa and A_sobre_u > 2.0 * c1:
        he, origem = A_sobre_u, "A/u (segunda tentativa)"
        Ae = (b_secao - he) * (h_secao - he)
        ue = 2.0 * (b_secao + h_secao - 2.0 * he)
    else:
        he = min(2.0 * c1, A_sobre_u)
        origem = "2·c1" if 2.0 * c1 <= A_sobre_u else "A/u"
        Ae = (b_secao - 2.0 * c1) * (h_secao - 2.0 * c1)
        ue = 2.0 * (b_secao + h_secao - 4.0 * c1)
    limite = min(h_secao, b_secao) - 2.0 * c1
    if he > limite * (1.0 + _FOLGA):
        raise RecusaForaDeDominio(
            parametro="he",
            valor=round(he, 5),
            intervalo=f"<= b_w − 2·c1 = {numero(limite, '.5f')} m",
            fonte="ABNT NBR 6118:2023, 17.5.1.4.1, p. 141 — a parede da seção "
                  "vazada equivalente não cabe na seção",
            forca=DECLARADO_EM_TEXTO,
            apoio_no_ruleset="NBR6118-17.5.1.4.1-secao-vazada-equivalente",
            sugestao=f"c1 = {numero(c1 * 100.0, '.2f')} cm. Aumente a seção.",
        )
    return SecaoEquivalente(c1=c1, A_sobre_u=A_sobre_u, he=he,
                            origem_de_he=origem, Ae=Ae, ue=ue)


def T_Rd2(*, f_ck_MPa: float, f_cd_MPa: float, Ae: float, he: float,
          theta_biela_graus: float) -> float:
    """Torção que a biela de concreto resiste [kN·m].

    Ref.: ABNT NBR 6118:2023, item 17.5.1.5, p. 141
    [rule: NBR6118-17.5.1.5-TRd2-biela-da-torcao]

        T_Rd2 = 0,50·alpha_v2·f_cd·Ae·he·sen(2·theta)
    """
    exigir_intervalo("theta_biela_graus", theta_biela_graus, 30.0, 45.0,
                     fonte="ABNT NBR 6118:2023, 17.5.1.1, p. 139",
                     forca=DECLARADO_EM_TEXTO,
                     apoio_no_ruleset="NBR6118-17.5.1.5-TRd2-biela-da-torcao")
    return (0.50 * alpha_v2(f_ck_MPa) * f_cd_MPa * 1000.0 * Ae * he
            * math.sin(2.0 * math.radians(theta_biela_graus)))


def A90_por_s(*, T_Sd: float, Ae: float, f_ywd_MPa: float,
              theta_biela_graus: float) -> float:
    """A90/s que a torção pede [m²/m], de UM ramo, por T_Rd3 = T_Sd.

    Ref.: ABNT NBR 6118:2023, itens 17.1 e 17.5.1.6, p. 118 e 142
    [rule: NBR6118-17.5.1.6-TRd3-TRd4-armaduras-de-torcao]

        T_Rd3 = (A90/s)·f_ywd·2·Ae·cotg(theta)
    """
    cotg = 1.0 / math.tan(math.radians(theta_biela_graus))
    return abs(T_Sd) / (min(f_ywd_MPa, TETO_F_YWD_MPA) * 1000.0 * 2.0 * Ae * cotg)


def A_sl_de_T_Rd4(*, T_Sd: float, Ae: float, ue: float, f_ywd_MPa: float,
                  theta_biela_graus: float) -> float:
    """Armadura longitudinal que a torção pede [m²], por T_Rd4 = T_Sd.

    Ref.: ABNT NBR 6118:2023, item 17.5.1.6, p. 142
    [rule: NBR6118-17.5.1.6-TRd3-TRd4-armaduras-de-torcao]

        T_Rd4 = (A_sl/ue)·2·Ae·f_ywd·tg(theta)

    O teto de 435 MPa vale também para a barra longitudinal.
    """
    tg = math.tan(math.radians(theta_biela_graus))
    return (abs(T_Sd) * ue
            / (min(f_ywd_MPa, TETO_F_YWD_MPA) * 1000.0 * 2.0 * Ae * tg))


def taxa_minima(*, concreto: Concreto, f_ywk_MPa: float) -> float:
    """rho_sl e rho_sw mínimos com torção [adimensional].

    Ref.: ABNT NBR 6118:2023, item 17.5.1.2, p. 140
    [rule: NBR6118-17.5.1.2-armadura-minima-de-torcao]

        rho_sl = A_sl/(he·ue) e rho_sw = A_sw/(b_w·s), as duas
        >= 0,2·f_ct,m/f_ywk, com f_ywk <= 500 MPa
    """
    return 0.2 * concreto.fctm / min(f_ywk_MPa, TETO_F_YWK_NA_TAXA_MINIMA_MPA)


def tau_Td(*, T_Sd: float, Ae: float, he: float) -> float:
    """Tensão de cisalhamento da torção na parede [MPa].

    Ref.: ABNT NBR 6118:2023, item 17.7.1.4, p. 144
    [rule: NBR6118-17.7.1-flexao-e-torcao]

        tau_Td = T_d/(2·Ae·he)
    """
    return abs(T_Sd) / (2.0 * Ae * he) / 1000.0


def ordem_no_contorno(barras: tuple[BarraLongitudinal, ...]) -> tuple[int, ...]:
    """Índices das barras em ordem ao longo do contorno, começando num canto.

    Ref.: ABNT NBR 6118:2023, item 18.3.4, p. 151
    [rule: NBR6118-18.3.4-detalhamento-da-torcao]

    Vale para armadura em anel, que é o que o pilarete aceita
    (:func:`~calc_core.estrutural.pilarete.geometria.exigir_arranjo_em_anel`).
    """
    h0 = min(barra.pos_h for barra in barras)
    h1 = max(barra.pos_h for barra in barras)
    b0 = min(barra.pos_b for barra in barras)
    b1 = max(barra.pos_b for barra in barras)
    lado_h, lado_b = h1 - h0, b1 - b0
    tol = TOLERANCIA_DE_POSICAO_M

    def _percurso(indice: int) -> float:
        barra = barras[indice]
        if abs(barra.pos_b - b0) <= tol:
            return barra.pos_h - h0
        if abs(barra.pos_h - h1) <= tol:
            return lado_h + barra.pos_b - b0
        if abs(barra.pos_b - b1) <= tol:
            return lado_h + lado_b + h1 - barra.pos_h
        return 2.0 * lado_h + lado_b + b1 - barra.pos_b

    return tuple(sorted(range(len(barras)), key=_percurso))


def parcelas_do_contorno(
    barras: tuple[BarraLongitudinal, ...],
) -> tuple[tuple[float, ...], float]:
    """(Δu de cada barra [m], maior distância entre vizinhas [m]).

    Ref.: ABNT NBR 6118:2023, itens 17.5.1.6 e 18.3.4, p. 142 e 151
    [rule: NBR6118-17.5.1.6-TRd3-TRd4-armaduras-de-torcao]
    [rule: NBR6118-18.3.4-detalhamento-da-torcao]
    [req: REQ-PILARETE-22-torcao]  (5)

    Δu é a metade da distância às duas barras vizinhas, no contorno.
    """
    ordem = ordem_no_contorno(barras)
    n = len(ordem)
    trechos = []
    for k in range(n):
        a, b = barras[ordem[k]], barras[ordem[(k + 1) % n]]
        trechos.append(abs(a.pos_h - b.pos_h) + abs(a.pos_b - b.pos_b))
    du = [0.0] * n
    for k, indice in enumerate(ordem):
        du[indice] = (trechos[k - 1] + trechos[k]) / 2.0
    return tuple(du), max(trechos)


def tensao_principal_de_compressao(sigma_cmd_MPa: float,
                                   tau_Td_MPa: float) -> float:
    """sigma_1 no estado plano de compressão com cisalhamento [MPa].

    Ref.: ABNT NBR 6118:2023, item 17.7.1.4, p. 144
    [rule: NBR6118-17.7.1-flexao-e-torcao]
    [req: REQ-PILARETE-24-compressao-com-torcao]

        sigma_1 = sigma_cmd/2 + raiz((sigma_cmd/2)² + tau_Td²)
    """
    metade = sigma_cmd_MPa / 2.0
    return metade + math.hypot(metade, tau_Td_MPa)


def f_cd1_e_f_cd2(concreto: Concreto) -> tuple[float, float]:
    """(f_cd1, f_cd2) [MPa], os dois limites candidatos para sigma_1.

    Ref.: ABNT NBR 6118:2023, item 22.3.2, p. 184 (Emenda 1:2026, p. 16)
    [rule: NBR6118-22.3.2-limites-fcd1-fcd2-fcd3]

        f_cd1 = 0,85·alpha_v2·f_cd  ;  f_cd2 = 0,60·alpha_v2·f_cd
    """
    base = alpha_v2(concreto.fck) * concreto.fcd
    return 0.85 * base, 0.60 * base


_CELULAS = 80
"""Divisões por lado da malha de sigma_cmd. Com 160 o valor muda menos de 0,1 %."""

_ITERACOES = 60

_Vetor = tuple[float, float, float]


def tensao_media_no_concreto(secao: SecaoRetangular, *, N_d: float,
                             M_Sd_x: float, M_Sd_y: float) -> float | None:
    """sigma_cmd [MPa]: força do concreto sobre a área comprimida.

    Ref.: ABNT NBR 6118:2023, itens 17.7.1.4 e 8.2.10.1, p. 144 e 26
    [rule: NBR6118-17.7.1-flexao-e-torcao]
    [rule: NBR6118-8.2.10.1-diagrama-idealizado-do-concreto]
    [req: REQ-PILARETE-24-compressao-com-torcao]

    É o estado que EQUILIBRA N_d, M_Sd,x e M_Sd,y, com seções planas, o
    diagrama do concreto de 8.2.10.1 e sem tração no concreto. Não é o estado
    último de M_Rd. Resolve deformação no centro e as duas curvaturas por
    Newton, com a seção dividida em malha de 80 x 80. Só ``math`` e listas: a
    versão do navegador não tem outra biblioteca.

    Devolve ``None`` quando não acha equilíbrio dentro dos limites de
    deformação (eps_cu no concreto, 10 por mil no aço): quem chama tem de
    dizer "não calculada".
    """
    concreto, aco = secao.concreto, secao.aco
    h, b = secao.h_secao, secao.b_secao
    # Coordenadas a partir do centro; positivo do lado que o momento comprime.
    return _tensao_media(
        h, b, tuple((h / 2.0 - barra.pos_h, b / 2.0 - barra.pos_b, barra.area)
                    for barra in secao.barras),
        P=0.85 * eta_c(concreto.fck) * concreto.fcd * 1000.0,
        n=n_diagrama(concreto.fck), e_c2=eps_c2(concreto.fck),
        e_cu=eps_cu(concreto.fck), f_yd=aco.fyd * 1000.0, E_s=aco.Es * 1000.0,
        alvo=(N_d, abs(M_Sd_x), abs(M_Sd_y)))


# A escolha das armaduras repete a mesma seção a cada espaçamento de estribo.
@lru_cache(maxsize=64)
def _tensao_media(h: float, b: float, acos: tuple[_Vetor, ...], *, P: float,
                  n: float, e_c2: float, e_cu: float, f_yd: float, E_s: float,
                  alvo: _Vetor) -> float | None:
    """A conta de :func:`tensao_media_no_concreto`, em kN e m."""
    N_d = alvo[0]
    if N_d > P * h * b + f_yd * sum(area for _, _, area in acos):
        return None  # nem a seção toda esmagada equilibra
    maior_N = max(abs(N_d), 1.0)
    escala = (maior_N, h * maior_N, b * maior_N)
    k_0 = P * n / e_c2

    def _estado(v: _Vetor) -> tuple[_Vetor, list[_Vetor], float]:
        """(resíduo do equilíbrio, rigidez tangente, força no concreto)."""
        F, K = _somas_do_concreto(v, h=h, b=b, e_c2=e_c2, n=n)
        dA = h * b / _CELULAS ** 2
        forca = [P * dA * parte for parte in F]
        k = [k_0 * dA * parte for parte in K]
        no_concreto = forca[0]
        for x, y, area in acos:
            tensao = E_s * (v[0] + v[1] * x + v[2] * y)
            if abs(tensao) < f_yd:
                EA = E_s * area
                for m, parte in enumerate((1.0, x, y, x * x, x * y, y * y)):
                    k[m] += EA * parte
            else:
                tensao = math.copysign(f_yd, tensao)
            forca[0] += tensao * area
            forca[1] += tensao * area * x
            forca[2] += tensao * area * y
        return ((forca[0] - alvo[0], forca[1] - alvo[1], forca[2] - alvo[2]),
                [(k[0], k[1], k[2]), (k[1], k[3], k[4]), (k[2], k[4], k[5])],
                no_concreto)

    def _norma(residuo: _Vetor) -> float:
        return max(abs(r) / e for r, e in zip(residuo, escala))

    v = (N_d / (k_0 * h * b), 12.0 * alvo[1] / (k_0 * b * h ** 3),
         12.0 * alvo[2] / (k_0 * h * b ** 3))
    residuo, rigidez, no_concreto = _estado(v)
    norma = _norma(residuo)
    piso = [parte * k_0 * h * b * 1.0e-9
            for parte in (1.0, h * h / 12.0, b * b / 12.0)]
    for _ in range(_ITERACOES):
        if norma <= 1.0e-8:
            break
        passo = _resolver_3x3(
            [[k + (piso[i] if i == j else 0.0) for j, k in enumerate(linha)]
             for i, linha in enumerate(rigidez)], [-r for r in residuo])
        fator = 1.0
        while fator > 1.0e-3:
            novo_v = (v[0] + fator * passo[0], v[1] + fator * passo[1],
                      v[2] + fator * passo[2])
            tentativa = _estado(novo_v)
            nova = _norma(tentativa[0])
            if nova < norma:
                break
            fator /= 2.0
        else:
            return None
        v, norma = novo_v, nova
        residuo, rigidez, no_concreto = tentativa
    if norma > 1.0e-6:
        return None
    maior_no_concreto = v[0] + abs(v[1]) * h / 2.0 + abs(v[2]) * b / 2.0
    maior_no_aco = max(abs(v[0] + v[1] * x + v[2] * y) for x, y, _ in acos)
    if maior_no_concreto > e_cu or maior_no_aco > EPS_S_MAXIMO:
        return None
    area = _area_comprimida(v, h, b)
    if area <= 0.0:
        return 0.0
    return no_concreto / area / 1000.0


def _resolver_3x3(A: list[list[float]], y: list[float]) -> _Vetor:
    """Sistema linear 3x3, por eliminação com pivô."""
    M = [[*linha, termo] for linha, termo in zip(A, y)]
    for c in range(3):
        pivo = max(range(c, 3), key=lambda i: abs(M[i][c]))
        M[c], M[pivo] = M[pivo], M[c]
        for i in range(c + 1, 3):
            f = M[i][c] / M[c][c]
            for j in range(c, 4):
                M[i][j] -= f * M[c][j]
    x = [0.0, 0.0, 0.0]
    for i in (2, 1, 0):
        x[i] = (M[i][3] - sum(M[i][j] * x[j] for j in range(i + 1, 3))) / M[i][i]
    return (x[0], x[1], x[2])


def _somas_do_concreto(v: _Vetor, *, h: float, b: float, e_c2: float,
                       n: float) -> tuple[_Vetor, list[float]]:
    """Somas, na malha, da tensão/P e da rigidez/(P·n/eps_c2) do concreto.

    Devolve ([1, x, y] da tensão, [1, x, y, x², xy, y²] da rigidez). Em cada
    fileira a deformação varia por igual de célula em célula: o patamar é uma
    contagem e a parábola (n = 2, até C50) é soma de potências, sem percorrer
    as células. Acima de C50 a curva não é polinômio e a fileira é percorrida.
    """
    N = _CELULAS
    dx, dy = h / N, b / N
    # A malha é simétrica: troca-se o sentido de y para eps só diminuir.
    sentido = 1.0 if v[2] >= 0.0 else -1.0
    y_0 = (N - 1) / 2.0 * dy
    B = abs(v[2]) * dy / e_c2
    S0 = Sx = Sy = K0 = Kx = Ky = Kxx = Kxy = Kyy = 0.0
    for i in range(N):
        x = ((N - 1) / 2.0 - i) * dx
        A = (v[0] + v[1] * x) / e_c2 + B * (N - 1) / 2.0  # t = A − B·j
        if A <= 0.0:
            continue
        if B * N > 1.0e-14:
            cheias = 0 if A < 1.0 else math.floor((A - 1.0) / B) + 1
            comprimidas = math.ceil(A / B)
            if comprimidas > N:
                comprimidas = N
                cheias = min(cheias, N)
        else:
            cheias, comprimidas = (N if A >= 1.0 else 0), N
        s = float(cheias)
        s_y = cheias * (y_0 - dy * (cheias - 1) / 2.0)
        m = comprimidas - cheias
        if m > 0:
            t_a, y_a = A - B * cheias, y_0 - dy * cheias
            p1 = m * (m - 1) / 2.0
            p2 = p1 * (2 * m - 1) / 3.0
            if n == 2.0:
                p3 = p1 * p1
                s_0, s_1, s_2 = t_a * (2.0 - t_a), 2.0 * B * (t_a - 1.0), -B * B
                da_curva = m * s_0 + p1 * s_1 + p2 * s_2
                da_curva_k = p1 * s_0 + p2 * s_1 + p3 * s_2
                e_0 = 1.0 - t_a
                e, e_k, e_kk = (m * e_0 + p1 * B, p1 * e_0 + p2 * B,
                                p2 * e_0 + p3 * B)
            elif B * N <= 1.0e-14:
                u = (1.0 - t_a) ** (n - 1.0)
                valor = 1.0 - u * (1.0 - t_a)
                da_curva, da_curva_k = m * valor, p1 * valor
                e, e_k, e_kk = m * u, p1 * u, p2 * u
            else:
                da_curva = da_curva_k = e = e_k = e_kk = 0.0
                for k in range(m):
                    falta = max(0.0, 1.0 - t_a + B * k)
                    u = falta ** (n - 1.0)
                    valor = 1.0 - u * falta
                    da_curva += valor
                    da_curva_k += valor * k
                    e += u
                    e_k += u * k
                    e_kk += u * k * k
            s += da_curva
            s_y += y_a * da_curva - dy * da_curva_k
            e_y = y_a * e - dy * e_k
            K0 += e
            Kx += e * x
            Ky += e_y
            Kxx += e * x * x
            Kxy += e_y * x
            Kyy += y_a * y_a * e - 2.0 * y_a * dy * e_k + dy * dy * e_kk
        S0 += s
        Sx += s * x
        Sy += s_y
    return ((S0, Sx, sentido * Sy),
            [K0, Kx, sentido * Ky, Kxx, sentido * Kxy, Kyy])


def _area_comprimida(v: _Vetor, h: float, b: float) -> float:
    """Área da seção com deformação de compressão, recortando o retângulo."""
    cantos = [(h / 2, b / 2), (h / 2, -b / 2), (-h / 2, -b / 2), (-h / 2, b / 2)]
    valor = [v[0] + v[1] * x + v[2] * y for x, y in cantos]
    recorte = []
    for k in range(4):
        (x0, y0), e0 = cantos[k], valor[k]
        (x1, y1), e1 = cantos[(k + 1) % 4], valor[(k + 1) % 4]
        if e0 >= 0.0:
            recorte.append((x0, y0))
        if e0 * e1 < 0.0:
            t = e0 / (e0 - e1)
            recorte.append((x0 + t * (x1 - x0), y0 + t * (y1 - y0)))
    soma = sum(p[0] * q[1] - q[0] * p[1]
               for p, q in zip(recorte, recorte[1:] + recorte[:1]))
    return abs(soma) / 2.0


@dataclass(frozen=True)
class ResultadoTorcao:
    """Torção verificada, com tudo que REQ-PILARETE-23 manda ao memorial.

    Ref.: ABNT NBR 6118:2023, itens 17.5 e 17.7, p. 139-145
    [rule: NBR6118-17.7.2-cortante-com-torcao]
    [req: REQ-PILARETE-23-cortante-com-torcao-e-a-area-do-estribo]
    """

    T_Sd: float
    """Torção de cálculo, em módulo e já com gamma_n [kN·m]."""
    theta_biela_graus: float
    secao: SecaoEquivalente
    T_Rd2_valor: float
    V_Sd: float
    V_Rd2_valor: float
    parcela_do_cortante: float
    """V_Sd/V_Rd2."""
    parcela_da_torcao: float
    """T_Sd/T_Rd2."""
    f_ywd_MPa: float
    A90_por_s: float
    """De UM ramo [m²/m]."""
    A_sl_calculada: float
    """De T_Rd4 [m²]."""
    A_sl_minima: float
    A_sl: float
    """A maior das duas [m²]."""
    delta_u: tuple[float, ...]
    """Trecho do contorno de cada barra [m], na ordem de ``barras``."""
    delta_A_sl: tuple[float, ...]
    """Área que a torção toma de cada barra [m²]."""
    barras_que_sobram: tuple[BarraLongitudinal, ...]
    """As barras com a área que fica para as solicitações normais."""
    todas_as_barras_cobrem: bool
    maior_distancia_no_contorno: float
    """Entre eixos de barras vizinhas [m]; máximo 0,35 m."""
    atende_distancia_no_contorno: bool
    rho_minima: float
    tau_Td_MPa: float
    sigma_cmd_MPa: float | None
    """``None``: não se achou equilíbrio."""
    sigma_1_MPa: float | None
    f_cd1_MPa: float
    f_cd2_MPa: float
    situacao_da_compressao: str
    """Uma das constantes ``COMPRESSAO_*``."""
    motivo_do_aceite: str

    @property
    def soma(self) -> float:
        """V_Sd/V_Rd2 + T_Sd/T_Rd2 [adimensional]; o limite é 1.

        Ref.: ABNT NBR 6118:2023, item 17.7.2.2, p. 145
        [rule: NBR6118-17.7.2-cortante-com-torcao]
        """
        return self.parcela_do_cortante + self.parcela_da_torcao

    @property
    def atende_biela(self) -> bool:
        """V_Sd/V_Rd2 + T_Sd/T_Rd2 <= 1.

        Ref.: ABNT NBR 6118:2023, item 17.7.2.2, p. 145
        [rule: NBR6118-17.7.2-cortante-com-torcao]
        """
        return self.soma <= 1.0

    @property
    def atende_compressao(self) -> bool:
        """sigma_1 dentro do limite, ou aceita por escrito pelo engenheiro.

        Ref.: ABNT NBR 6118:2023, itens 17.7.1.4 e 22.3.2, p. 144 e 184
        [rule: NBR6118-22.3.2-limites-fcd1-fcd2-fcd3]
        [req: REQ-PILARETE-24-compressao-com-torcao]
        """
        return self.situacao_da_compressao in (
            COMPRESSAO_ATENDE, COMPRESSAO_ACEITA_PELO_ENGENHEIRO)

    @property
    def atendido(self) -> bool:
        """O que é da torção e não depende do espaçamento do estribo.

        Ref.: ABNT NBR 6118:2023, itens 17.5, 17.7 e 18.3.4
        [rule: NBR6118-18.3.4-detalhamento-da-torcao]
        [req: REQ-PILARETE-22-torcao]

        A conta do ramo do estribo é feita em cada trecho da altura
        (:mod:`calc_core.estrutural.pilarete.trechos`).
        """
        return (self.atende_biela and self.todas_as_barras_cobrem
                and self.atende_distancia_no_contorno
                and self.atende_compressao)


def recusar_torcao_na_faixa_B(classificacao: ResultadoClassificacao,
                              T_Sd: float) -> None:
    """RECUSA a torção em pilarete com altura menor que 3 vezes o maior lado.

    Ref.: ABNT NBR 6118:2023, itens 14.4.1 e 17.5, p. 83 e 139
    [rule: NBR6118-17.5.1.2-armadura-minima-de-torcao]
    [rule: NBR6118-14.4.1-elemento-linear-classificacao]
    [req: REQ-PILARETE-22-torcao]  (2)
    """
    if classificacao.faixa == FAIXA_A_ELEMENTO_LINEAR or T_Sd == 0.0:
        return
    raise RecusaForaDeDominio(
        parametro="razão comprimento/maior dimensão da seção",
        valor=round(classificacao.razao_14_4_1, 4),
        intervalo=">= 3,0 quando T_d é diferente de zero",
        fonte="ABNT NBR 6118:2023, 14.4.1 (p. 83) e 17.5 (p. 139) — a "
              "torção de 17.5 é escrita para elementos lineares",
        forca=DECLARADO_EM_TEXTO,
        apoio_no_ruleset="NBR6118-17.5.1.2-armadura-minima-de-torcao",
        sugestao=f"T = {numero(T_Sd, '.4f')} kN·m não foi verificado.",
    )


def verificar(
    *,
    classificacao: ResultadoClassificacao,
    concreto: Concreto,
    aco_longitudinal: Aco,
    aco_do_estribo: Aco,
    h_secao: float,
    b_secao: float,
    barras: tuple[BarraLongitudinal, ...],
    c1: float,
    T_Sd: float,
    N_d: float,
    M_Sd_x: float,
    M_Sd_y: float,
    V_Sd: float,
    V_Rd2_valor: float,
    modelo_de_calculo: str,
    theta_biela_graus: float | None,
    motivo_do_aceite: str = "",
) -> ResultadoTorcao:
    """Torção com cortante e com solicitações normais. Só na FAIXA A.

    Ref.: ABNT NBR 6118:2023, itens 17.5.1, 17.7.1, 17.7.2 e 22.3.2,
    p. 139-145 e 184
    [rule: NBR6118-17.5.1.5-TRd2-biela-da-torcao]
    [rule: NBR6118-17.5.1.6-TRd3-TRd4-armaduras-de-torcao]
    [rule: NBR6118-17.7.1-flexao-e-torcao]
    [rule: NBR6118-17.7.2-cortante-com-torcao]
    [rule: NBR6118-22.3.2-limites-fcd1-fcd2-fcd3]
    [deriv: DER-torcao-Ae-ue-do-retangulo]
    [req: REQ-PILARETE-22-torcao]
    [req: REQ-PILARETE-23-cortante-com-torcao-e-a-area-do-estribo]
    [req: REQ-PILARETE-24-compressao-com-torcao]

    theta é o do modelo do cortante: 45° no Modelo I, o declarado no II. Não
    há busca de theta. O sinal de T não importa.

    A espessura da parede começa em min(2·c1 ; A/u). Só se a biela não passar
    e A/u for maior é que se tenta he = A/u, e o MESMO he vale em tudo.

    Fica aqui o que não depende do espaçamento do estribo. A folha da soma
    por ramo está em :mod:`calc_core.estrutural.pilarete.trechos`.
    """
    recusar_torcao_na_faixa_B(classificacao, T_Sd)
    T = abs(T_Sd)
    theta_biela = (45.0 if modelo_de_calculo == MODELO_I
             else float(theta_biela_graus))  # type: ignore[arg-type]
    parcela_V = V_Sd / V_Rd2_valor

    def _com(segunda: bool) -> tuple[SecaoEquivalente, float]:
        eq = secao_equivalente(h_secao=h_secao, b_secao=b_secao, c1=c1,
                               segunda_tentativa=segunda)
        return eq, T_Rd2(f_ck_MPa=concreto.fck, f_cd_MPa=concreto.fcd,
                         Ae=eq.Ae, he=eq.he, theta_biela_graus=theta_biela)

    equivalente, T_Rd2_valor = _com(False)
    if parcela_V + T / T_Rd2_valor > 1.0 and equivalente.A_sobre_u > 2.0 * c1:
        equivalente, T_Rd2_valor = _com(True)

    f_ywd_estribo = min(aco_do_estribo.fyd, TETO_F_YWD_MPA)
    f_ywd_barra = min(aco_longitudinal.fyd, TETO_F_YWD_MPA)
    A90 = A90_por_s(T_Sd=T, Ae=equivalente.Ae, f_ywd_MPa=f_ywd_estribo,
                    theta_biela_graus=theta_biela)
    A_sl_calculada = A_sl_de_T_Rd4(T_Sd=T, Ae=equivalente.Ae, ue=equivalente.ue,
                                   f_ywd_MPa=f_ywd_barra,
                                   theta_biela_graus=theta_biela)
    A_sl_minima = (taxa_minima(concreto=concreto, f_ywk_MPa=aco_longitudinal.fyk)
                   * equivalente.he * equivalente.ue)
    A_sl = max(A_sl_calculada, A_sl_minima)

    du, maior_distancia = parcelas_do_contorno(barras)
    delta = tuple(A_sl * parte / equivalente.ue for parte in du)
    sobra = tuple(barra.area - d for barra, d in zip(barras, delta))
    cobrem = min(sobra) >= 0.0
    # Uma área que faltou vira zero só para o resto da conta poder sair; o
    # conjunto já está reprovado por `cobrem`.
    restantes = tuple(
        BarraLongitudinal(pos_h=barra.pos_h, pos_b=barra.pos_b,
                          area=max(area, 0.0))
        for barra, area in zip(barras, sobra))

    tau = tau_Td(T_Sd=T, Ae=equivalente.Ae, he=equivalente.he)
    f_cd1, f_cd2 = f_cd1_e_f_cd2(concreto)
    sigma_cmd = tensao_media_no_concreto(
        SecaoRetangular(h_secao=h_secao, b_secao=b_secao, barras=restantes,
                        concreto=concreto, aco=aco_longitudinal),
        N_d=N_d, M_Sd_x=M_Sd_x, M_Sd_y=M_Sd_y)
    motivo = motivo_do_aceite.strip()
    if sigma_cmd is None:
        sigma_1, situacao = None, COMPRESSAO_NAO_CALCULADA
    else:
        sigma_1 = float(tensao_principal_de_compressao(sigma_cmd, tau))
        if sigma_1 <= f_cd2:
            situacao = COMPRESSAO_ATENDE
        elif sigma_1 > f_cd1:
            situacao = COMPRESSAO_NAO_ATENDE
        elif motivo:
            situacao = COMPRESSAO_ACEITA_PELO_ENGENHEIRO
        else:
            situacao = COMPRESSAO_DECISAO_DO_ENGENHEIRO

    return ResultadoTorcao(
        T_Sd=T, theta_biela_graus=theta_biela, secao=equivalente,
        T_Rd2_valor=T_Rd2_valor, V_Sd=V_Sd, V_Rd2_valor=V_Rd2_valor,
        parcela_do_cortante=parcela_V, parcela_da_torcao=T / T_Rd2_valor,
        f_ywd_MPa=f_ywd_estribo, A90_por_s=A90,
        A_sl_calculada=A_sl_calculada, A_sl_minima=A_sl_minima, A_sl=A_sl,
        delta_u=du, delta_A_sl=delta, barras_que_sobram=restantes,
        todas_as_barras_cobrem=cobrem,
        maior_distancia_no_contorno=maior_distancia,
        atende_distancia_no_contorno=(
            maior_distancia * 1000.0
            <= ESPACAMENTO_MAXIMO_COM_TORCAO_MM + 1.0e-6),
        rho_minima=taxa_minima(concreto=concreto, f_ywk_MPa=aco_do_estribo.fyk),
        tau_Td_MPa=tau, sigma_cmd_MPa=sigma_cmd, sigma_1_MPa=sigma_1,
        f_cd1_MPa=f_cd1, f_cd2_MPa=f_cd2, situacao_da_compressao=situacao,
        motivo_do_aceite=(motivo if situacao == COMPRESSAO_ACEITA_PELO_ENGENHEIRO
                          else ""),
    )
