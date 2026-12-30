"""
pressoes.py
-----------
Pressão plana entre a sapata e o solo, sem tração, e os esforços que ela causa
no balanço. É a mesma pressão no momento, no cortante, nas bielas, no campo de
momentos e na tensão máxima no solo.

Unidades: kN, kPa, m. Origem no centro da base.
Sinais: My (e Hx) positivo comprime o lado +x; Mx (e Hy) positivo, o lado +y.
"""
from __future__ import annotations

from functools import lru_cache
from typing import NamedTuple

_TOL = 1e-9
#: Força [kN] ou momento [kN·m] que é só resto de arredondamento.
#: [req: REQ-BASE-08-pilar-sem-compressao]
FOLGA_ESFORCO = 1e-6

Poligono = list[tuple[float, float]]


class SemEquilibrioError(ValueError):
    """A resultante cai fora da base ou quase toda ela levanta."""

    def __init__(self) -> None:
        super().__init__("A carga cai fora da base ou quase toda ela levanta: não "
                         "há equilíbrio com o solo só comprimido.")


class PlanoPressoes(NamedTuple):
    """Pressão p = q0 + kx·x + ky·y [kPa], válida na região comprimida."""

    q0: float
    kx: float
    ky: float
    fracao_comprimida: float      # área comprimida / área da base

    def valor(self, x: float, y: float) -> float:
        """Plano SEM corte no ponto [kPa]; negativo onde a base levanta."""
        return self.q0 + self.kx * x + self.ky * y

    def pressao(self, x: float, y: float) -> float:
        """Pressão no ponto [kPa], zero onde a base levanta."""
        return max(0.0, self.valor(x, y))

    def pico(self, a: float, b: float) -> float:
        """
        Tensão máxima de borda [kPa]: q0 + |kx|·a/2 + |ky|·b/2.

        Ref.: ABNT NBR 6122:2022, item 7.6.2, p. 24.
        [deriv: DER-NBR6122-7.6.2-tensao-maxima-de-borda]
        """
        return self.q0 + abs(self.kx) * a / 2.0 + abs(self.ky) * b / 2.0


def plano_tensoes(N: float, Mx: float, My: float, a: float, b: float
                  ) -> tuple[float, float, float]:
    """
    (q0, kx, ky) do plano da base INTEIRA, N/A ± M/W [kPa, kPa/m]. Com a base
    levantada ele tem tração: use `plano_sem_tracao`.
    """
    return N / (a * b), 12.0 * My / (b * a ** 3), 12.0 * Mx / (a * b ** 3)


# --------------------------------------------------------------------------- #
#  Polígonos
# --------------------------------------------------------------------------- #
def _recortar(poligono: Poligono, q0: float, kx: float, ky: float) -> Poligono:
    """Parte do polígono convexo em que q0 + kx·x + ky·y >= 0."""
    saida = []
    for p, q in zip(poligono, poligono[1:] + poligono[:1]):
        vp = q0 + kx * p[0] + ky * p[1]
        vq = q0 + kx * q[0] + ky * q[1]
        if vp >= 0.0:
            saida.append(p)
        if (vp >= 0.0) != (vq >= 0.0):
            t = vp / (vp - vq)
            saida.append((p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])))
    return saida


def _integrais(poligono: Poligono
               ) -> tuple[float, float, float, float, float, float]:
    """∫1, ∫x, ∫y, ∫x², ∫y² e ∫xy no polígono, por fórmulas exatas."""
    A = Sx = Sy = Ixx = Iyy = Ixy = 0.0
    for (x0, y0), (x1, y1) in zip(poligono, poligono[1:] + poligono[:1]):
        w = x0 * y1 - x1 * y0
        A += w / 2.0
        Sx += (x0 + x1) * w / 6.0
        Sy += (y0 + y1) * w / 6.0
        Ixx += (x0 * x0 + x0 * x1 + x1 * x1) * w / 12.0
        Iyy += (y0 * y0 + y0 * y1 + y1 * y1) * w / 12.0
        Ixy += (x0 * y1 + 2.0 * x0 * y0 + 2.0 * x1 * y1 + x1 * y0) * w / 24.0
    return A, Sx, Sy, Ixx, Iyy, Ixy


def _retangulo(x0: float, x1: float, y0: float, y1: float) -> Poligono:
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


# --------------------------------------------------------------------------- #
#  Plano em equilíbrio
# --------------------------------------------------------------------------- #
def _resultante_fora(N: float, Mx: float, My: float, a: float, b: float) -> bool:
    """A resultante cai na borda da base ou fora dela."""
    return abs(My) / N >= a / 2.0 or abs(Mx) / N >= b / 2.0


@lru_cache(maxsize=4096)
def plano_sem_tracao(N: float, Mx: float, My: float, a: float, b: float
                     ) -> PlanoPressoes | None:
    """
    Plano de pressões em equilíbrio com N, Mx e My e sem tração no solo.

    Ref.: ABNT NBR 6122:2022, item 7.6.2, p. 23 (o solo não resiste à tração);
    ABNT NBR 6118:2023, itens 14.3.1, p. 83 (equilíbrio) e 22.6.1, p. 191
    (distribuição plana).
    [deriv: DER-NBR6122-7.6.2-esforcos-no-balanco-sem-tracao]
    [rule: NBR6118-14.3.1-condicoes-de-equilibrio]
    Contraprova: Bastos (2023), itens 1.6.5 e 1.6.7, p. 26 a 28 e 42 a 46
    (Figura 1.48 e eqs. 1.39 a 1.43).
    [pratica: FB-BASTOS-CEB70-momento-na-secao-S1]
    [pratica: FB-BASTOS-1.39-1.47-tensoes-na-base]

    Com a base toda comprimida é o plano N/A ± M/W. Com tração, o plano é
    refeito só com a região comprimida até a resultante valer N e os momentos,
    My e Mx. Devolve None quando não há equilíbrio: N <= 0, resultante na borda
    ou fora da base, ou sem convergência em 100 passos.
    """
    if N <= 0.0 or _resultante_fora(N, Mx, My, a, b):
        return None
    q0, kx, ky = plano_tensoes(N, Mx, My, a, b)
    if abs(kx) * a / 2.0 + abs(ky) * b / 2.0 <= q0 * (1.0 + _TOL):
        return PlanoPressoes(q0, kx, ky, 1.0)

    base = _retangulo(-a / 2.0, a / 2.0, -b / 2.0, b / 2.0)
    for _ in range(100):
        regiao = _recortar(base, q0, kx, ky)
        A, Sx, Sy, Ixx, Iyy, Ixy = _integrais(regiao)
        c1 = Ixx * Iyy - Ixy * Ixy
        c2 = Sy * Ixy - Sx * Iyy
        c3 = Sx * Ixy - Sy * Ixx
        det = A * c1 + Sx * c2 + Sy * c3
        if det <= 0.0:
            return None
        novo = ((c1 * N + c2 * My + c3 * Mx) / det,
                (c2 * N + (A * Iyy - Sy * Sy) * My + (Sx * Sy - A * Ixy) * Mx) / det,
                (c3 * N + (Sx * Sy - A * Ixy) * My + (A * Ixx - Sx * Sx) * Mx) / det)
        variacao = (abs(novo[0] - q0) + abs(novo[1] - kx) * a / 2.0
                    + abs(novo[2] - ky) * b / 2.0)
        q0, kx, ky = novo
        if variacao <= 1e-10 * (abs(q0) + abs(kx) * a / 2.0 + abs(ky) * b / 2.0):
            return PlanoPressoes(q0, kx, ky, A / (a * b))
    return None


def plano_equilibrado(N: float, Mx: float, My: float, a: float, b: float
                      ) -> PlanoPressoes:
    """
    `plano_sem_tracao` para quem não pode seguir sem ele: levanta
    `SemEquilibrioError` no lugar de devolver None.
    [req: REQ-BASE-01-um-plano-so]
    """
    plano = plano_sem_tracao(N, Mx, My, a, b)
    if plano is None:
        raise SemEquilibrioError
    return plano


# --------------------------------------------------------------------------- #
#  Esforços no balanço
# --------------------------------------------------------------------------- #
def esforcos_no_balanco(p_f: float, p_b: float, c: float) -> tuple[float, float]:
    """
    Momento [kN·m/m] e cortante [kN/m] na seção em que começa um trecho de
    comprimento c [m] até a borda. p_f e p_b são o plano SEM corte na seção e na
    borda [kPa].

        p_f >= 0 e p_b >= 0 ..  m = c²·(p_f + 2·p_b)/6    v = c·(p_f + p_b)/2
        p_f < 0 < p_b .......   s = c·p_b/(p_b − p_f)
                                m = p_b·s/2·(c − s/3)     v = p_b·s/2
        p_b < 0 < p_f .......   s = c·p_f/(p_f − p_b)
                                m = p_f·s²/6              v = p_f·s/2
        p_f <= 0 e p_b <= 0 ..  m = 0                     v = 0

    Ref.: ABNT NBR 6122:2022, item 7.6.2, p. 23; ABNT NBR 6118:2023, item
    14.3.1, p. 83. [deriv: DER-NBR6122-7.6.2-esforcos-no-balanco-sem-tracao]
    """
    if c <= 0.0 or (p_f <= 0.0 and p_b <= 0.0):
        return 0.0, 0.0
    if p_f >= 0.0 and p_b >= 0.0:
        return (p_f * c ** 2 / 2.0 + (p_b - p_f) * c ** 2 / 3.0,
                c * (p_f + p_b) / 2.0)
    if p_b > 0.0:
        s = c * p_b / (p_b - p_f)
        return p_b * s / 2.0 * (c - s / 3.0), p_b * s / 2.0
    s = c * p_f / (p_f - p_b)
    return p_f * s ** 2 / 6.0, p_f * s / 2.0


def pressoes_do_lado(plano: PlanoPressoes, a: float, b: float, direcao: str,
                     lado: float, c: float) -> tuple[float, float]:
    """
    Plano SEM corte [kPa] na seção a c [m] da borda do `lado` (+1 ou -1) e na
    própria borda, na faixa transversal mais comprimida.

    Ref.: ABNT NBR 6122:2022, item 7.6.2, p. 23.
    [deriv: DER-NBR6122-7.6.2-esforcos-no-balanco-sem-tracao]
    """
    if direcao == "X":
        dim, k, k_t, dim_t = a, plano.kx, plano.ky, b
    else:
        dim, k, k_t, dim_t = b, plano.ky, plano.kx, a
    na_faixa = plano.q0 + abs(k_t) * dim_t / 2.0
    borda = lado * dim / 2.0
    return na_faixa + k * (borda - lado * c), na_faixa + k * borda


def esforcos_do_lado(plano: PlanoPressoes, a: float, b: float, direcao: str,
                     lado: float, c: float) -> tuple[float, float]:
    """
    Momento [kN·m/m] e cortante [kN/m] na seção a c [m] da borda do `lado`
    (+1 ou -1) da `direcao` "X" ou "Y", na faixa transversal mais comprimida.

    Só o comprimento c depende da posição do pilar: serve para balanços
    desiguais, com o plano sempre no centro da base.

    Ref.: ABNT NBR 6122:2022, item 7.6.2, p. 23; ABNT NBR 6118:2023, item
    14.3.1, p. 83. [deriv: DER-NBR6122-7.6.2-esforcos-no-balanco-sem-tracao]
    """
    return esforcos_no_balanco(*pressoes_do_lado(plano, a, b, direcao, lado, c), c)


def reacao_do_lado(plano: PlanoPressoes, a: float, b: float, direcao: str,
                   lado: float, eixo: float = 0.0) -> tuple[float, float]:
    """
    Resultante R [kN] da pressão entre o eixo do pilar e a borda do `lado`, em
    toda a largura, e a distância x_R [m] do eixo ao ponto em que ela age.
    `eixo` é a coordenada do pilar na direção [m]. R = 0 devolve x_R = 0.

    Ref.: ABNT NBR 6122:2022, item 7.6.2, p. 23; ABNT NBR 6118:2023, itens
    14.3.1, p. 83, e 22.6.2.2-a), p. 192.
    [deriv: DER-NBR6122-7.6.2-esforcos-no-balanco-sem-tracao]
    [req: REQ-BASE-03-bielas]
    """
    q0, kx, ky, _ = plano
    if direcao == "Y":
        a, b, kx, ky = b, a, ky, kx
    x0, x1 = sorted((eixo, lado * a / 2.0))
    regiao = _recortar(_retangulo(x0, x1, -b / 2.0, b / 2.0), q0, kx, ky)
    A, Sx, Sy, Ixx, _, Ixy = _integrais(regiao)
    R = q0 * A + kx * Sx + ky * Sy
    if R <= 0.0:
        return 0.0, 0.0
    return R, lado * ((q0 * Sx + kx * Ixx + ky * Ixy) / R - eixo)
