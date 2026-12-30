"""
momentos_bastos.py
------------------
Momento fletor da sapata isolada pelos métodos reunidos em Bastos (2023),
opcionais ao momento na face do pilar, que continua sendo o padrão.

    bastos_ceb70 ........ seção S1 do CEB-70, eqs. 1.26 e 1.27
    bastos_retangulos ... áreas retangulares, eqs. 1.51 e 1.52
    bastos_trapezios .... áreas trapezoidais, eq. 1.59

BASTOS, P. S. Sapatas de fundação. Bauru: UNESP, out. 2023. Notas de aula.
Fonte secundária: a NBR 6118:2023, 22.6.3 (p. 192), admite modelos de flexão
"quando for o caso", mas não prescreve nenhuma destas fórmulas.

O momento adotado nunca fica abaixo do da face do pilar. Esse piso é do
software, não de Bastos.

Unidades: kN, kPa, m. Mx e My atuam na BASE, sem peso próprio nem solo.
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any, NamedTuple

from .momentos import plano_tensoes

METODO_PADRAO = "face_pilar"
NOMES_METODO = {
    "face_pilar": "Face do pilar (padrão)",
    "bastos_ceb70": "Seção S1 do CEB-70, segundo Bastos (2023)",
    "bastos_retangulos": "Áreas retangulares, segundo Bastos (2023)",
    "bastos_trapezios": "Áreas trapezoidais, segundo Bastos (2023)",
}
EQUACOES_METODO = {
    "bastos_ceb70": "Bastos, eq. 1.27",
    "bastos_retangulos": "Bastos, eqs. 1.51 e 1.52",
    "bastos_trapezios": "Bastos, eq. 1.59",
}

_TOL = 1e-9

Poligono = list[tuple[float, float]]


class CargaBase(NamedTuple):
    """Esforços de cálculo na base, por combinação [kN, kN·m]."""

    nome: str
    N: float
    Mx: float
    My: float


class PlanoPressoes(NamedTuple):
    """Pressão p = q0 + kx·x + ky·y [kPa], válida na região comprimida."""

    q0: float
    kx: float
    ky: float
    fracao_comprimida: float      # área comprimida / área da base


class MomentoS1(NamedTuple):
    """Momento total na seção S1 e os dados que o formam."""

    M: float                      # [kN·m], em toda a largura
    x_S1: float                   # distância da borda à seção S1 [m]
    p_S1: float                   # pressão em S1, no eixo da largura [kPa]
    p_borda: float                # pressão na borda, no eixo da largura [kPa]
    fracao_comprimida: float


@dataclass
class MomentoBastosDirecao:
    """Momentos de uma direção: o do método, o da face e o adotado."""

    direcao: str
    c: float                              # balanço [m]
    M_padrao: float                       # momento na face do pilar [kN·m]
    M_d: float                            # momento adotado [kN·m]
    d_flexao: float                       # altura útil usada em A_s [m]
    governa: str = "face"                 # "metodo", "face" ou "um_quinto"
    M_metodo: float | None = None      # None quando o método foi recusado
    combinacao: str = ""                  # combinação que governa M_metodo
    # só CEB-70
    x_S1: float | None = None          # [m]
    p_S1: float | None = None          # [kPa]
    p_borda: float | None = None       # [kPa]
    fracao_comprimida: float | None = None
    d_limite: float | None = None      # 1,5·c [m]
    # só áreas
    N_eq: float | None = None          # [kN]
    p_d: float | None = None           # [kPa]


@dataclass
class ResultadoMomentoBastos:
    """Registro do método escolhido, aplicado ou recusado."""

    metodo: str
    nome: str
    aplicado: bool
    motivos: list[str] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)
    direcoes: dict[str, MomentoBastosDirecao] = field(default_factory=dict)

    @property
    def reprovacao(self) -> str:
        """Texto da recusa para `reprovacoes`; vazio com o método aplicado."""
        if self.aplicado:
            return ""
        return (f"Método de momento “{self.nome}” não aplicado: "
                f"{'; '.join(self.motivos)}. Os momentos e as armaduras "
                "mostrados são os da face do pilar.")


# --------------------------------------------------------------------------- #
#  Pressão no solo, sem tração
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


def _resultante_fora(N: float, Mx: float, My: float, a: float, b: float) -> bool:
    """A resultante cai na borda da base ou fora dela."""
    return abs(My) / N >= a / 2.0 or abs(Mx) / N >= b / 2.0


def plano_sem_tracao(N: float, Mx: float, My: float, a: float, b: float
                     ) -> PlanoPressoes | None:
    """
    Plano de pressões em equilíbrio com N, Mx e My e sem tração no solo.

    Ref.: Bastos (2023), itens 1.6.5 e 1.6.7, p. 26 a 28 e 42 a 46
    (Figura 1.48 e eqs. 1.39 a 1.43).
    [pratica: FB-BASTOS-CEB70-momento-na-secao-S1]
    [pratica: FB-BASTOS-1.39-1.47-tensoes-na-base]

    Com a base toda comprimida é o plano N/A ± M/W. Com tração, o plano é
    refeito só com a região comprimida até a resultante valer N e os momentos,
    My e Mx. Devolve None quando não há equilíbrio: resultante na borda ou fora
    da base, ou sem convergência em 100 passos.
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


# --------------------------------------------------------------------------- #
#  Momentos
# --------------------------------------------------------------------------- #
def _momento_na_area(plano: PlanoPressoes, a: float, b: float, x_S1: float
                     ) -> float:
    """Maior momento em S1, em X, pela integral da pressão só comprimida."""
    x0 = a / 2.0 - x_S1
    maior = 0.0
    for lado in (1.0, -1.0):
        inicio, fim = sorted((lado * x0, lado * a / 2.0))
        faixa = _retangulo(inicio, fim, -b / 2.0, b / 2.0)
        regiao = _recortar(faixa, plano.q0, plano.kx, plano.ky)
        A, Sx, Sy, Ixx, _, Ixy = _integrais(regiao)
        maior = max(maior, lado * (plano.q0 * Sx + plano.kx * Ixx + plano.ky * Ixy)
                    - x0 * (plano.q0 * A + plano.kx * Sx + plano.ky * Sy))
    return maior


def momento_ceb70(N: float, Mx: float, My: float, a: float, b: float,
                  ap: float, bp: float, direcao: str) -> MomentoS1 | None:
    """
    Momento total na seção S1 do CEB-70, a 0,15 do lado do pilar para dentro
    da face, pela pressão que age na área entre S1 e a borda.

        x_S1 = c + 0,15·dim_p
        M    = larg·[ p_S1·x_S1²/2 + (p_borda − p_S1)·x_S1²/3 ]

    Ref.: Bastos (2023), item 1.6.5.1, p. 27 a 29, eqs. 1.26 e 1.27.
    [pratica: FB-BASTOS-CEB70-momento-na-secao-S1]

    A pressão é a do eixo da largura, isto é, a média na direção transversal.
    Com tração na base, a mesma integral é feita só na região comprimida.
    Devolve None quando não há equilíbrio com o solo só comprimido.
    """
    if direcao == "Y":
        a, b, ap, bp, Mx, My = b, a, bp, ap, My, Mx
    plano = plano_sem_tracao(N, Mx, My, a, b)
    if plano is None:
        return None
    x_S1 = (a - ap) / 2.0 + 0.15 * ap
    p_borda = max(0.0, plano.q0 + abs(plano.kx) * a / 2.0)
    p_S1 = max(0.0, plano.q0 + abs(plano.kx) * (a / 2.0 - x_S1))
    if plano.fracao_comprimida == 1.0:
        M = b * (p_S1 * x_S1 ** 2 / 2.0 + (p_borda - p_S1) * x_S1 ** 2 / 3.0)
    else:
        M = _momento_na_area(plano, a, b, x_S1)
    return MomentoS1(M, x_S1, p_S1, p_borda, plano.fracao_comprimida)


def carga_uniformizada(N: float, Mx: float, My: float, a: float, b: float
                       ) -> tuple[float, float]:
    """
    Carga equivalente à pressão uniformizada: devolve (N_eq [kN], p_d [kPa]).

        p_d  = máx( 0,8·σ_máx ; (σ_máx + σ_mín)/2 )
        N_eq = p_d·a·b

    Ref.: Bastos (2023), Exemplo 5, p. 61.
    [pratica: FB-BASTOS-ex5-uniformizacao-da-tensao]

    Só vale com excentricidade em uma direção e a base toda comprimida, o que
    `avaliar_metodo` confere antes.
    """
    k = sum(_excentricidades(CargaBase("", N, Mx, My), a, b))
    N_eq = N * max(1.0, 0.8 * (1.0 + k))
    return N_eq, N_eq / (a * b)


def momento_retangulos(N_eq: float, dim: float, dim_p: float) -> float:
    """
    Momento total no eixo do pilar, por áreas retangulares [kN·m].

        M = N_eq·(dim − dim_p)/8

    Ref.: Bastos (2023), item 1.6.8 a), p. 58, eqs. 1.51 e 1.52.
    [pratica: FB-BASTOS-1.51-1.52-momento-areas-retangulares]
    """
    return N_eq * (dim - dim_p) / 8.0


def momento_trapezios(N_eq: float, dim: float, dim_p: float, larg: float,
                      larg_p: float) -> float:
    """
    Momento total na largura, por áreas trapezoidais [kN·m].

        M = (N_eq/4)·[ (dim − dim_p)/6·(2·larg + larg_p)/(larg + larg_p)
                       + dim_p/6 ]

    Ref.: Bastos (2023), item 1.6.8, p. 59 e 60, eqs. 1.58 e 1.59.
    [pratica: FB-BASTOS-1.58-1.59-momento-areas-trapezoidais]

    A fonte atribui N/4 a cada trapézio, qualquer que seja a sua área. Por isso
    a fórmula pode dar menos que o equilíbrio do balanço e só é usada com o
    piso da face do pilar.
    """
    return N_eq / 4.0 * ((dim - dim_p) / 6.0 * (2.0 * larg + larg_p) / (larg + larg_p)
                         + dim_p / 6.0)


# --------------------------------------------------------------------------- #
#  Campo de validade, piso e avisos
# --------------------------------------------------------------------------- #
def _excentricidades(q: CargaBase, a: float, b: float) -> tuple[float, float]:
    """6·e_x/a e 6·e_y/b; a soma 1 é o limite da base toda comprimida."""
    return 6.0 * abs(q.My) / (q.N * a), 6.0 * abs(q.Mx) / (q.N * b)


def _motivos_de_recusa(metodo: str, cargas: Sequence[CargaBase], a: float,
                       b: float, h: float, ap: float, bp: float, rigida: bool,
                       h_necessario: float, modelo_reacao: str) -> list[str]:
    """
    Motivos que impedem o método. Vazio quando ele se aplica.

    Ref.: Bastos (2023), eq. 1.25, p. 26, e item 1.6.8, p. 57 e 58.
    [req: REQ-BASTOS-03-recusa-explicita-fora-do-campo]

    Quando várias combinações saem do campo pelo mesmo motivo, o texto cita a
    mais desfavorável.
    """
    motivos = []
    if metodo == "bastos_ceb70":
        for direcao, c in (("X", (a - ap) / 2.0), ("Y", (b - bp) / 2.0)):
            if c < h / 2.0 - _TOL:
                motivos.append(
                    f"direção {direcao}, balanço de {c:.3f} m menor que h/2 = "
                    f"{h / 2.0:.3f} m: é bloco de fundação (Bastos, eq. 1.25)")
            elif c > 2.0 * h + _TOL:
                motivos.append(
                    f"direção {direcao}, balanço de {c:.3f} m maior que 2h = "
                    f"{2.0 * h:.3f} m: calcule como viga ou placa (Bastos, eq. 1.25)")
    elif rigida:
        motivos.append(
            f"a sapata é rígida (h = {h:.3f} m, limite de {h_necessario:.3f} m, "
            "NBR 6118:2023, 22.6.1) e o método é de sapata flexível (Bastos, 1.6.8)")

    if modelo_reacao in ("elastico", "grelha"):
        motivos.append(
            f"a reação do solo “{modelo_reacao}” não combina com a pressão plana "
            "do método; use “rigido” ou “envoltoria”")

    ks = [(q, _excentricidades(q, a, b)) for q in cargas]
    if metodo == "bastos_ceb70":
        sem_plano = [(q, k) for q, k in ks
                     if plano_sem_tracao(q.N, q.Mx, q.My, a, b) is None]
        fora = [(q, k) for q, k in sem_plano
                if _resultante_fora(q.N, q.Mx, q.My, a, b)]
        dentro = [par for par in sem_plano if par not in fora]
        if fora:
            pior, _ = max(fora, key=lambda par: max(par[1]))
            motivos.append(f"combinação {pior.nome}, a resultante sai da base: não "
                           "há equilíbrio com o solo só comprimido")
        if dentro:
            pior, _ = max(dentro, key=lambda par: max(par[1]))
            motivos.append(f"combinação {pior.nome}, quase toda a base descola: não "
                           "foi possível equilibrar a pressão no solo só comprimido")
    else:
        dupla = [(q, k) for q, k in ks if min(k) > 1e-6]
        tracao = [(q, k) for q, k in ks if sum(k) > 1.0 + _TOL]
        if dupla:
            pior, _ = max(dupla, key=lambda par: sum(par[1]))
            motivos.append(f"combinação {pior.nome}, excentricidade nas duas "
                           "direções: a fonte não trata esse caso")
        if tracao:
            pior, _ = max(tracao, key=lambda par: sum(par[1]))
            motivos.append(f"combinação {pior.nome}, tração na base: a fonte não "
                           "trata esse caso")
    return motivos


def _momento_do_metodo(metodo: str, q: CargaBase, a: float, b: float, ap: float,
                       bp: float, direcao: str) -> dict[str, Any]:
    """Campos de `MomentoBastosDirecao` que dependem da combinação `q`."""
    if metodo == "bastos_ceb70":
        s1 = momento_ceb70(q.N, q.Mx, q.My, a, b, ap, bp, direcao)
        assert s1 is not None      # falta de equilíbrio já foi recusada
        return {"M_metodo": s1.M, "combinacao": q.nome, "x_S1": s1.x_S1,
                "p_S1": s1.p_S1, "p_borda": s1.p_borda,
                "fracao_comprimida": s1.fracao_comprimida}
    dim, dim_p, larg, larg_p = ((a, ap, b, bp) if direcao == "X"
                                else (b, bp, a, ap))
    N_eq, p_d = carga_uniformizada(q.N, q.Mx, q.My, a, b)
    M = (momento_retangulos(N_eq, dim, dim_p) if metodo == "bastos_retangulos"
         else momento_trapezios(N_eq, dim, dim_p, larg, larg_p))
    return {"M_metodo": M, "combinacao": q.nome, "N_eq": N_eq, "p_d": p_d}


def avaliar_metodo(metodo: str, cargas: Sequence[CargaBase], a: float, b: float,
                   h: float, ap: float, bp: float, M_padrao: dict[str, float],
                   d: dict[str, float], rigida: bool, h_necessario: float,
                   modelo_reacao: str = "rigido",
                   so_comparacao: bool = False) -> ResultadoMomentoBastos:
    """
    Aplica o método às duas direções e adota o maior entre ele e a face:

        M_d = máx( M_método ; M_padrão )

    Ref.: ABNT NBR 6118:2023, item 14.3.1, p. 83 (equilíbrio) e item 22.6.3,
    p. 192 (modelos de flexão).
    [deriv: DER-NBR6118-14.3.1-piso-do-momento-no-balanco]
    [req: REQ-BASTOS-02-ordem-do-calculo]

    No CEB-70, depois do piso, o menor M_d sobe para 1/5 do maior e a altura
    útil da flexão fica limitada a 1,5·c. Ref.: Bastos (2023), item 1.6.5.1,
    p. 27 a 29. [pratica: FB-BASTOS-CEB70-momento-na-secao-S1]

    `M_padrao` [kN·m] e `d` [m] vêm por direção ("X", "Y"). `so_comparacao`
    indica que a armadura sai do modelo de bielas. Fora do campo de validade o
    método é recusado na sapata inteira e valem os números da face.
    """
    res = ResultadoMomentoBastos(metodo, NOMES_METODO[metodo], aplicado=False)
    for direcao, c in (("X", (a - ap) / 2.0), ("Y", (b - bp) / 2.0)):
        res.direcoes[direcao] = MomentoBastosDirecao(
            direcao=direcao, c=c, M_padrao=M_padrao[direcao],
            M_d=M_padrao[direcao], d_flexao=d[direcao])

    cargas = [q for q in cargas if q.N > 0.0]
    if not cargas:
        return recusar_sem_calculo(metodo, res.direcoes)
    res.motivos = _motivos_de_recusa(metodo, cargas, a, b, h, ap, bp, rigida,
                                     h_necessario, modelo_reacao)
    if res.motivos:
        return res

    res.aplicado = True
    for direcao, m in res.direcoes.items():
        dados, governante = max(
            ((_momento_do_metodo(metodo, q, a, b, ap, bp, direcao), q)
             for q in cargas), key=lambda par: par[0]["M_metodo"])
        for campo, valor in dados.items():
            setattr(m, campo, valor)
        M_metodo = dados["M_metodo"]
        m.M_d = max(M_metodo, m.M_padrao)
        if M_metodo >= m.M_padrao * (1.0 - _TOL):
            m.governa = "metodo"

    if metodo == "bastos_ceb70":
        menor, maior = sorted(res.direcoes.values(), key=lambda m: m.M_d)
        if maior.M_d / 5.0 > menor.M_d:
            menor.M_d, menor.governa = maior.M_d / 5.0, "um_quinto"
        for m in res.direcoes.values():
            m.d_limite = 1.5 * m.c
            m.d_flexao = min(m.d_flexao, m.d_limite)

    # nas áreas, a mesma N_eq governa as duas direções
    uniformizada = (metodo != "bastos_ceb70"
                    and max(_excentricidades(governante, a, b)) > 1e-6)
    res.avisos = _avisos(res, d, rigida, uniformizada, so_comparacao)
    return res


def recusar_sem_calculo(metodo: str,
                        direcoes: dict[str, MomentoBastosDirecao] | None = None
                        ) -> ResultadoMomentoBastos:
    """
    Registro do método quando não há flexão a calcular.
    [req: REQ-BASTOS-03-recusa-explicita-fora-do-campo]
    """
    return ResultadoMomentoBastos(
        metodo, NOMES_METODO[metodo], aplicado=False,
        motivos=[("não houve cálculo de flexão (altura útil insuficiente ou "
                  "nenhuma combinação última com compressão)")],
        direcoes=direcoes or {})


def _avisos(res: ResultadoMomentoBastos, d: dict[str, float], rigida: bool,
            uniformizada: bool, so_comparacao: bool) -> list[str]:
    """Avisos do método aplicado. [req: REQ-BASTOS-05-avisos-obrigatorios]"""
    avisos = []
    for m in res.direcoes.values():
        if m.governa == "face":
            avisos.append(
                f"Direção {m.direcao}: {res.nome} dá {m.M_metodo:.1f} kN·m, menos "
                f"que os {m.M_padrao:.1f} kN·m da face do pilar. Foi adotado o da "
                "face, piso do software: nenhum método opcional reduz o momento do "
                "critério padrão.")
        elif m.governa == "um_quinto":
            avisos.append(
                f"Direção {m.direcao}: o momento subiu para {m.M_d:.1f} kN·m, 1/5 "
                "do da outra direção (Bastos, 1.6.5.1).")
        if m.d_flexao < d[m.direcao] - _TOL:
            avisos.append(
                f"Direção {m.direcao}: a altura útil usada na flexão foi limitada "
                f"a 1,5c = {m.d_limite:.3f} m (Bastos, 1.6.5.1); a real é "
                f"{d[m.direcao]:.3f} m.")
    if not rigida:
        avisos.append(
            "Sapata flexível: a NBR 6118:2023, 22.6.2.3-a), não admite tração "
            "uniforme na largura e pede avaliar a concentração junto ao pilar. A "
            "armadura foi distribuída por igual; avalie à parte.")
    if uniformizada:
        m = res.direcoes["X"]
        avisos.append(
            f"Combinação {m.combinacao}: a pressão foi uniformizada em "
            f"{m.p_d:.1f} kPa, critério do Exemplo 5 de Bastos (2023).")
    if rigida and so_comparacao:
        avisos.append(
            "A armadura desta sapata rígida vem do modelo de bielas e tirantes: o "
            f"momento de {res.nome} é só comparação. Para que entre na armadura, "
            "escolha “flexao” ou “envoltoria”.")
    return avisos
