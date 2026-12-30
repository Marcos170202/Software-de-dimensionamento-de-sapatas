"""
momentos.py
-----------
Campo de momentos fletores em planta para a sapata isolada, no formato usado
para leitura por isovalores (mapa de cores + curvas de nível).

Modelo
------
A sapata rígida é lida como duas famílias de balanços engastados nas faces do
pilar. Para um ponto (x, y) da base, o momento por unidade de largura é o
momento da pressão do solo que atua entre a borda mais próxima e o ponto:

    x >= 0 :  m_x(x, y) = ∫[x .. a/2]  σ(ξ, y) · (ξ − x) dξ
    x <  0 :  m_x(x, y) = ∫[−a/2 .. x] σ(ξ, y) · (x − ξ) dξ

σ é a pressão plana em equilíbrio com a carga, zero onde a base levanta
(`pressoes.plano_sem_tracao`), e a integral tem forma fechada. A expressão acima só vale FORA da projeção do pilar; sob a
projeção, o balanço deixa de existir (a seção de referência é a própria face do
pilar — prática de engenharia consagrada, não item normativo específico) e o
campo é obtido por interpolação linear entre os valores das duas faces opostas.
Ver a discussão em `momento_1d`: a norma não define momento sob a seção de
referência, e a interpolação é uma escolha de desenho do campo de visualização,
contínua e limitada pelos valores de face — o campo não sugere armadura
crescente sob o pilar.

Unidades: momentos em kN·m/m, tensões em kPa, comprimentos em m.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import NamedTuple, Sequence

from .acoes import TipoCombinacao, filtrar
from .pressoes import (
    FOLGA_ESFORCO,
    SemEquilibrioError,
    esforcos_do_lado,
    esforcos_no_balanco,
    plano_equilibrado,
    plano_sem_tracao,
    plano_tensoes,
)

__all__ = ["CampoMomentos", "campo_de_grelha", "campo_momentos", "cor_hex",
           "cor_isovalor", "curvas_nivel", "maior_momento", "momento_da_direcao",
           "momento_unitario", "niveis_uteis", "plano_tensoes"]


# --------------------------------------------------------------------------- #
#  Momento no balanço
#  Usado tanto pelo dimensionamento (sapata.py) quanto pelo mapa de isovalores,
#  para que os dois nunca divirjam.
# --------------------------------------------------------------------------- #
def momento_unitario(N: float, Mx: float, My: float, a: float, b: float,
                     ap: float, bp: float, direcao: str) -> float:
    """
    Momento fletor por unidade de largura [kN·m/m] na face do pilar, na faixa
    de borda mais solicitada.

    Ref.: ABNT NBR 6118:2023, itens 22.6.2.2-a) e 22.6.2.3-a), p. 192.
    [rule: NBR6118-22.6.2.2a-flexao-duas-direcoes]
    REGRA DE PROIBIÇÃO: `direcao` só seleciona QUAL balanço integrar — as duas
    direções são calculadas incondicionalmente pelo mesmo caminho, com a mesma
    expressão e sem nenhum fator dependente da razão entre lados. É proibido
    introduzir aqui (ou em quem chama) redutor, teto ou dispensa de momento/
    armadura numa direção dita "secundária".

    Tomar a face do pilar como seção de referência é prática de engenharia
    consagrada, não item normativo específico: a NBR 6118:2023, 22.6, não
    prescreve a posição dessa seção (22.6.3 exige apenas que o modelo de flexão
    contemple 22.6.2). Decisão de engenharia, portanto, sem identificador de
    regra normativa associado.

    A pressão é a do plano em equilíbrio sem tração no solo, na faixa
    transversal mais comprimida, e vale o maior momento dos dois lados.
    Ref.: ABNT NBR 6122:2022, item 7.6.2, p. 23; ABNT NBR 6118:2023, item
    14.3.1, p. 83. [deriv: DER-NBR6122-7.6.2-esforcos-no-balanco-sem-tracao]

    Levanta `SemEquilibrioError` se não há equilíbrio com o solo só comprimido.
    """
    if N <= 0:
        return 0.0
    plano = plano_equilibrado(N, Mx, My, a, b)
    c = (a - ap) / 2.0 if direcao == "X" else (b - bp) / 2.0
    return max(esforcos_do_lado(plano, a, b, direcao, lado, c)[0]
               for lado in (1.0, -1.0))


class MomentoDaDirecao(NamedTuple):
    """Momento total de uma direção [kN·m]. A ordem dos campos é a de comparação."""

    total: float
    da_faixa: float     # sem o teto: momento da faixa mais comprimida × largura
    maximo: float       # N·c, a carga toda na borda


def momento_da_direcao(N: float, Mx: float, My: float, a: float, b: float,
                       ap: float, bp: float, direcao: str, rigida: bool
                       ) -> MomentoDaDirecao:
    """
    Momento na face do pilar em toda a largura da sapata [kN·m], o maior dos
    dois lados.

        sapata rígida     M = mín( m·largura ; N·c )
        sapata flexível   M = m·largura

    m é o da faixa mais comprimida (`momento_unitario`) e c, o balanço do lado.
    A reação além da face não passa de N, nem o braço dela de c: N·c nunca fica
    abaixo do equilíbrio. O teto vale igual nas duas direções. Supõe a tração
    uniforme na largura, que 22.6.2.2-a) só admite na sapata rígida.
    Ref.: ABNT NBR 6122:2022, item 7.6.2, p. 23; ABNT NBR 6118:2023, itens
    14.3.1, p. 83, 22.6.1, p. 191, e 22.6.2.2-a), p. 192.
    [deriv: DER-NBR6122-7.6.2-esforcos-no-balanco-sem-tracao]

    Levanta `SemEquilibrioError` se não há equilíbrio com o solo só comprimido.
    """
    if N <= 0:
        return MomentoDaDirecao(0.0, 0.0, 0.0)
    plano = plano_equilibrado(N, Mx, My, a, b)
    c, largura = ((a - ap) / 2.0, b) if direcao == "X" else ((b - bp) / 2.0, a)
    lados = []
    for lado in (1.0, -1.0):
        da_faixa = esforcos_do_lado(plano, a, b, direcao, lado, c)[0] * largura
        total = min(da_faixa, N * c) if rigida else da_faixa
        lados.append(MomentoDaDirecao(total, da_faixa, N * c))
    return max(lados)


def maior_momento(N: float, Mx: float, My: float, a: float, b: float, ap: float,
                  bp: float, rigida: bool) -> MomentoDaDirecao:
    """
    Maior `momento_da_direcao` entre X e Y: escolhe a combinação governante no
    cálculo e no campo, para os dois darem o mesmo nome.

    Ref.: ABNT NBR 6118:2023, item 14.3.1, p. 83.
    [deriv: DER-NBR6122-7.6.2-esforcos-no-balanco-sem-tracao]
    """
    return max(momento_da_direcao(N, Mx, My, a, b, ap, bp, direcao, rigida)
               for direcao in ("X", "Y"))


@dataclass
class CampoMomentos:
    """Grade de momentos em planta, para as duas direções de armadura."""

    x: list[float]                     # coordenadas da grade [m]
    y: list[float]
    mx: list[list[float]]              # mx[j][i] — arma a direção X [kN·m/m]
    my: list[list[float]]              # my[j][i] — arma a direção Y [kN·m/m]
    sigma: list[list[float]]           # pressão de cálculo no solo [kPa]
    combinacao: str
    a: float
    b: float
    ap: float
    bp: float
    sigma_max: float
    sigma_min: float
    parcial: bool                      # seção parcialmente comprimida
    md_projeto_x: float                # momento total adotado no cálculo [kN·m]
    md_projeto_y: float
    alertas: list[str] = field(default_factory=list)

    @property
    def mx_max(self) -> float:
        return max(max(linha) for linha in self.mx)

    @property
    def my_max(self) -> float:
        return max(max(linha) for linha in self.my)

    def faixa(self, direcao: str) -> list[list[float]]:
        return self.mx if direcao == "X" else self.my


def campo_momentos(sapata, res, nx: int = 61, ny: int = 61) -> CampoMomentos:
    """
    Monta o campo a partir da combinação última que produziu o maior momento
    de dimensionamento — a mesma que governou a armadura.

    Ref.: ABNT NBR 6118:2023, itens 22.6.2.2-a) e 22.6.2.3-a), p. 192.
    [rule: NBR6118-22.6.2.2a-flexao-duas-direcoes]
    REGRA DE PROIBIÇÃO: o campo é montado para as DUAS direções (`mx` e `my`)
    sempre, com a mesma rotina e a mesma escala; nenhuma delas é suprimida,
    reduzida ou tratada como "de distribuição" por causa da forma da sapata.

    A pressão é a do plano em equilíbrio sem tração no solo.
    [deriv: DER-NBR6122-7.6.2-esforcos-no-balanco-sem-tracao]
    Levanta `SemEquilibrioError` se nenhuma combinação última com compressão
    tem equilíbrio.
    """
    a, b = res.a, res.b
    ap, bp = sapata.pilar.ap, sapata.pilar.bp
    combs = filtrar(sapata.combinacoes, TipoCombinacao.ELU)

    # o peso próprio não flete a sapata
    def na_base(c) -> tuple[float, float, float]:
        e = c.esforcos
        return e.N, e.Mx + e.Hy * res.h, e.My + e.Hx * res.h

    com_carga = [c for c in combs if c.esforcos.N > FOLGA_ESFORCO]
    if not com_carga:
        zeros = [[0.0] * nx for _ in range(ny)]
        return CampoMomentos(
            [0.0], [0.0], zeros, zeros, zeros, combs[0].nome, a, b, ap, bp,
            0.0, 0.0, True, 0.0, 0.0,
            ["Combinação governante sem compressão; campo não avaliado."])
    validas = [c for c in com_carga
               if plano_sem_tracao(*na_base(c), a, b) is not None]
    if not validas:
        raise SemEquilibrioError

    # combinação governante: a de maior momento no balanço, como no cálculo
    comb = max(validas, key=lambda c: maior_momento(*na_base(c), a, b, ap, bp,
                                                    res.rigida))
    plano = plano_equilibrado(*na_base(comb), a, b)
    parcial = plano.fracao_comprimida < 1.0
    alertas: list[str] = []
    if parcial:
        alertas.append(
            f"Só {min(99.9, plano.fracao_comprimida * 100):.1f} % da base encosta no "
            "solo. A pressão foi refeita sem tração.")

    def coords(dim: float, dim_p: float, n: int) -> list[float]:
        """
        Grade uniforme com os dois nós mais próximos das faces do pilar
        deslocados para cima delas.

        A face é a seção de referência adotada (prática de engenharia
        consagrada, não item normativo específico) e é onde o campo tem seu
        máximo: se nenhum nó cai exatamente ali, o pico lido do
        campo fica abaixo do momento de dimensionamento só por erro de
        amostragem (~1,5 % numa grade 61x61), e o cabeçalho dos desenhos passa
        a mostrar um "máx" incompatível com o M_d adotado. O deslocamento é de
        no máximo meio espaçamento, preserva a ordem e preserva a simetria da
        grade (os dois nós são espelhados por construção).
        """
        c = [-dim / 2 + dim * i / (n - 1) for i in range(n)]
        meia = dim_p / 2.0
        if meia <= 1e-9 or meia >= dim / 2.0 - 1e-9:
            return c
        i_neg = min(range(1, n - 1), key=lambda i: abs(c[i] + meia))
        i_pos = n - 1 - i_neg
        if i_neg >= i_pos:                    # pilar menor que uma célula
            return c
        c[i_neg], c[i_pos] = -meia, meia
        return c

    xs = coords(a, ap, nx)
    ys = coords(b, bp, ny)

    def momento_1d(pos: float, fixo: float, dim: float, dim_p: float,
                   eixo: str) -> float:
        """
        Momento do balanço até `pos`; sob a projeção do pilar, interpolação
        linear entre os valores das duas faces.

        Fora da projeção (|pos| >= dim_p/2) o valor é o momento da pressão do
        solo entre a borda mais próxima e `pos` — o balanço engastado na face,
        seção de referência adotada por prática de engenharia consagrada (a
        NBR 6118:2023, 22.6, p. 191-193, lida por imagem da página, não define
        a posição dessa seção).

        Sob a projeção do pilar não há balanço, e a norma nada diz sobre o
        momento ali: 22.6.4.1.1 (p. 192) manda distribuir a armadura de flexão
        uniformemente ao longo da largura, de face a face da sapata, e
        22.6.2.2 a) admite a tração na flexão uniformemente distribuída na
        largura correspondente. Ou seja, a norma NÃO define um valor de momento
        sob a própria seção de referência, e nenhum valor adotado aqui altera a
        armadura (esta vem de `momento_unitario`, que usa só a face crítica).

        A interpolação linear entre m(-dim_p/2) e m(+dim_p/2) é, portanto, uma
        escolha de DESENHO do campo de visualização, não um requisito literal
        da norma. Ela foi adotada porque:
          - é contínua por construção — coincide com a curva externa nos dois
            limites |pos| = dim_p/2, sem degrau artificial no eixo do pilar
            (o clamp por sinal usado antes saltava do valor de uma face para o
            da outra exatamente em pos = 0, o que aparecia como um pico/funil
            falso na superfície 3D e como uma aresta reta no mapa 2D);
          - é limitada pelos dois valores de face, logo nunca sugere armadura
            crescente sob o pilar — a invariante física do campo;
          - é simétrica: não depende de convenção de sinal para pos = 0, e
            girar o problema 90° troca x por y sem mais nada.
        """
        limite = dim_p / 2.0

        def balanco(p: float) -> float:
            borda = math.copysign(dim / 2.0, p if p != 0.0 else 1.0)
            if eixo == "X":
                p_f, p_b = plano.valor(p, fixo), plano.valor(borda, fixo)
            else:
                p_f, p_b = plano.valor(fixo, p), plano.valor(fixo, borda)
            return esforcos_no_balanco(p_f, p_b, abs(borda - p))[0]

        if limite <= 1e-9 or abs(pos) >= limite:
            return balanco(pos)

        m_esq, m_dir = balanco(-limite), balanco(limite)
        t = (pos + limite) / (2.0 * limite)      # 0 na face esquerda, 1 na direita
        return m_esq + (m_dir - m_esq) * t

    mx = [[momento_1d(x, y, a, ap, "X") for x in xs] for y in ys]
    my = [[momento_1d(y, x, b, bp, "Y") for x in xs] for y in ys]
    sig = [[plano.pressao(x, y) for x in xs] for y in ys]

    arm = {ar.direcao: ar.Md for ar in res.armaduras}
    return CampoMomentos(
        x=xs, y=ys, mx=mx, my=my, sigma=sig, combinacao=comb.nome,
        a=a, b=b, ap=ap, bp=bp,
        sigma_max=max(max(l) for l in sig), sigma_min=min(min(l) for l in sig),
        parcial=parcial,
        md_projeto_x=arm.get("X", 0.0), md_projeto_y=arm.get("Y", 0.0),
        alertas=alertas)


# --------------------------------------------------------------------------- #
#  Curvas de nível (marching squares)
# --------------------------------------------------------------------------- #
def curvas_nivel(xs: Sequence[float], ys: Sequence[float],
                 valores: Sequence[Sequence[float]],
                 nivel: float) -> list[list[tuple[float, float]]]:
    """
    Segmentos da isolinha de valor `nivel`, por marching squares.
    Devolve uma lista de segmentos [(x0,y0), (x1,y1)].
    """
    segmentos: list[list[tuple[float, float]]] = []

    def interp(p, q, vp, vq):
        if abs(vq - vp) < 1e-12:
            return p
        t = (nivel - vp) / (vq - vp)
        return (p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1]))

    for j in range(len(ys) - 1):
        for i in range(len(xs) - 1):
            p = [(xs[i], ys[j]), (xs[i + 1], ys[j]),
                 (xs[i + 1], ys[j + 1]), (xs[i], ys[j + 1])]
            v = [valores[j][i], valores[j][i + 1],
                 valores[j + 1][i + 1], valores[j + 1][i]]
            indice = sum((1 << k) for k in range(4) if v[k] >= nivel)
            if indice in (0, 15):
                continue
            # arestas cortadas: 0=(0,1) 1=(1,2) 2=(2,3) 3=(3,0)
            cortes = []
            for k in range(4):
                k2 = (k + 1) % 4
                if (v[k] >= nivel) != (v[k2] >= nivel):
                    cortes.append(interp(p[k], p[k2], v[k], v[k2]))
            for k in range(0, len(cortes) - 1, 2):
                segmentos.append([cortes[k], cortes[k + 1]])
    return segmentos


def niveis_uteis(maximo: float, n: int = 8) -> list[float]:
    """Escolhe níveis 'redondos' para as isolinhas."""
    if maximo <= 0:
        return []
    passo_bruto = maximo / n
    magnitude = 10 ** math.floor(math.log10(passo_bruto))
    for mult in (1, 2, 2.5, 5, 10):
        passo = mult * magnitude
        if maximo / passo <= n + 1:
            break
    k = 1
    saida = []
    while k * passo < maximo * 0.999:
        saida.append(k * passo)
        k += 1
    return saida


# --------------------------------------------------------------------------- #
#  Rampa de cores (azul frio -> vermelho quente, como nos mapas de isovalores)
# --------------------------------------------------------------------------- #
_RAMPA = [
    (0.00, (0.94, 0.96, 0.97)),
    (0.15, (0.66, 0.83, 0.89)),
    (0.35, (0.40, 0.69, 0.78)),
    (0.55, (0.55, 0.76, 0.51)),
    (0.72, (0.94, 0.83, 0.36)),
    (0.87, (0.90, 0.55, 0.24)),
    (1.00, (0.75, 0.20, 0.18)),
]


def cor_isovalor(t: float) -> tuple[float, float, float]:
    """Cor normalizada (0..1) para a fração t do máximo."""
    t = max(0.0, min(1.0, t))
    for (t0, c0), (t1, c1) in zip(_RAMPA, _RAMPA[1:]):
        if t0 <= t <= t1:
            f = (t - t0) / (t1 - t0) if t1 > t0 else 0.0
            return tuple(c0[k] + f * (c1[k] - c0[k]) for k in range(3))
    return _RAMPA[-1][1]


def cor_hex(t: float) -> str:
    r, g, b = cor_isovalor(t)
    return f"#{int(r*255):02x}{int(g*255):02x}{int(b*255):02x}"


# --------------------------------------------------------------------------- #
#  Campo vindo da grelha discretizada
# --------------------------------------------------------------------------- #
def campo_de_grelha(g, md_x: float, md_y: float,
                    combinacao: str) -> CampoMomentos:
    """
    Converte o resultado da grelha num CampoMomentos, para alimentar os mesmos
    desenhos usados pelo campo analítico.

    Dentro da projeção do pilar o campo é interpolado linearmente entre os dois
    nós que ladeiam a projeção, um de cada lado — o mesmo tratamento dado ao
    campo analítico em `campo_momentos.momento_1d`: ali a grelha tem a
    singularidade da carga concentrada e o pico não converge com o refinamento,
    e a norma (NBR 6118:2023, 22.6, p. 191-193) não define momento sob a própria
    seção de referência — que é, ela mesma, prática de engenharia consagrada e
    não item normativo. A interpolação é contínua nos dois nós de apoio e fica
    contida entre eles, logo não sugere armadura crescente sob o pilar.

    A versão anterior copiava o valor do nó "mais próximo da face" escolhido por
    `min(..., key=|‖c‖ − meia|)`, sem olhar o SINAL do nó preenchido: em empate
    de distância — o caso comum numa malha simétrica — `min` devolvia sempre o
    primeiro da lista, isto é, o nó do lado NEGATIVO, e os nós do lado positivo
    sob o pilar recebiam o momento da face oposta.
    """
    xs, ys = g.x, g.y
    ap, bp = g.ap, g.bp

    def clampar(campo, coords, meia: float, ao_longo_de_x: bool):
        """Preenche a faixa |coord| < meia por interpolação entre os vizinhos
        de fora, um de cada lado (respeitando o sinal)."""
        saida = [linha[:] for linha in campo]
        internos = {k for k in range(len(coords)) if abs(coords[k]) < meia}
        if not internos:
            return saida
        neg = [k for k in range(len(coords)) if coords[k] <= -meia]
        pos = [k for k in range(len(coords)) if coords[k] >= meia]
        k_neg = max(neg, key=lambda k: coords[k]) if neg else None
        k_pos = min(pos, key=lambda k: coords[k]) if pos else None
        if k_neg is None and k_pos is None:
            return saida                      # projeção cobre a base inteira
        if k_neg is None:
            k_neg = k_pos
        if k_pos is None:
            k_pos = k_neg

        def valor(k: int, j: int, i: int) -> float:
            return campo[j][k] if ao_longo_de_x else campo[k][i]

        span = coords[k_pos] - coords[k_neg]
        for j in range(len(ys)):
            for i in range(len(xs)):
                k_int = i if ao_longo_de_x else j
                if k_int not in internos:
                    continue
                v_neg, v_pos = valor(k_neg, j, i), valor(k_pos, j, i)
                if span <= 1e-12:
                    saida[j][i] = v_neg
                    continue
                t = (coords[k_int] - coords[k_neg]) / span
                saida[j][i] = v_neg + (v_pos - v_neg) * t
        return saida

    mx = clampar(g.mx, xs, ap / 2.0, True)
    my = clampar(g.my, ys, bp / 2.0, False)
    a = xs[-1] - xs[0]
    b = ys[-1] - ys[0]
    return CampoMomentos(
        x=xs, y=ys, mx=mx, my=my, sigma=g.pressao, combinacao=combinacao,
        a=a, b=b, ap=ap, bp=bp,
        sigma_max=g.p_max, sigma_min=min(min(l) for l in g.pressao),
        parcial=min(min(l) for l in g.pressao) < 0.0,
        md_projeto_x=md_x, md_projeto_y=md_y,
        alertas=list(g.alertas) + ["Campo obtido da grelha discretizada sobre "
                                   "apoios elásticos."])
