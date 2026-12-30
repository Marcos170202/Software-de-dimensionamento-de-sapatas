"""
barras3d.py
-----------
As barras como tubos no espaço: cada uma tem volume, luz própria da direção em
que está, nervuras e ponta cortada. A luz é fixa na peça, e não na tela: ao
girar, o brilho corre pela barra como num objeto de verdade.

A ordem de pintura sai da posição na obra, e não da distância média de cada
trecho, que errava nos cruzamentos. Quem olha está sempre acima da malha; então,
do fundo para a frente: dobras do lado de lá, barras de baixo, barras de cima,
arranques e dobras do lado de cá.
"""
from __future__ import annotations

import math
from collections.abc import Iterable, Sequence
from itertools import pairwise
from typing import Any, NamedTuple

from .peca import CORES_ARMADURA, Barra, Ponto, misturar

LUZ = (-0.45, -0.62, 0.64)
CORTES = (-1.0, -0.86, -0.6, -0.26, 0.12, 0.48, 0.78, 1.0)
"""Limites das faixas de cor na largura da barra, de -1 a 1."""
CORTES_FINOS = (-1.0, -0.5, 0.1, 0.62, 1.0)
LARGURA_FINA = 6.0          # [px] até aqui bastam as faixas largas
LARGURA_MINIMA = 2.6
PERTO = 0.25                # [m] nada é desenhado mais perto do olho que isto
PASSO_NERVURA = 0.75        # entre nervuras, em diâmetros
NERVURA_LARGURA = (6.0, 11.0)   # [px] onde começam a aparecer e já estão cheias
ANGULO_LONGITUDINAL = 0.9   # posição das duas nervuras ao longo da barra [rad]
ACO_CORTADO = "#D8DAD6"
SOMBRA, LUZ_CHEIA = "#0B1416", "#FFFFFF"


class Nervuras(NamedTuple):
    """As de um trecho reto: `n` a partir de `t0`, de `dt` em `dt` (frações do
    comprimento). `riscos` são linhas de (posição na largura, avanço no trecho)."""

    t0: float
    dt: float
    n: int
    riscos: list[list[tuple[float, float]]]
    ao_longo: float         # posição da longitudinal na largura
    escura: str
    clara: str


class Tubo(NamedTuple):
    """Uma barra na tela, ponto a ponto do eixo."""

    pontos: list[float]                 # x0, y0, x1, y1, ...
    raios: list[float]                  # [px]
    normais: list[float]                # nx0, ny0, nx1, ...
    cortes: Sequence[float]
    tons: list[list[str]]               # por trecho, uma cor por faixa
    contorno: str
    nervuras: list[Nervuras | None]     # por trecho


def _menos(a: Ponto, b: Ponto) -> Ponto:
    return a[0] - b[0], a[1] - b[1], a[2] - b[2]


def _escalar(a: Ponto, b: Ponto) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _vetorial(a: Ponto, b: Ponto) -> Ponto:
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0])


def _unitario(a: Ponto) -> Ponto:
    m = math.sqrt(_escalar(a, a)) or 1.0
    return a[0] / m, a[1] / m, a[2] / m


def tom(cor: str, n: Ponto, olho: Ponto) -> str:
    """Cor do ponto de normal `n` visto na direção `olho`: luz fixa na peça, um
    pouco de luz de quem olha e o brilho do metal."""
    luz = max(_escalar(n, LUZ), 0.0)
    claro = 0.46 + 0.54 * luz + 0.26 * max(_escalar(n, olho), 0.0)
    meio = _unitario(tuple(a + b for a, b in zip(LUZ, olho, strict=True)))
    brilho = 0.62 * max(_escalar(n, meio), 0.0) ** 22
    base = (misturar(cor, SOMBRA, 1.0 - claro) if claro < 1.0
            else misturar(cor, LUZ_CHEIA, 0.7 * (claro - 1.0)))
    return misturar(base, LUZ_CHEIA, brilho)


def camadas(barras: Iterable[tuple[Barra, list[Ponto]]], olho: Ponto
            ) -> list[tuple[Barra, list[Ponto], bool, bool]]:
    """Os pedaços de barra do fundo para a frente: (barra, eixo, a primeira
    ponta é de verdade, a última também)."""
    saida: list[tuple[tuple, tuple]] = []
    for barra, linha in barras:
        if barra.grupo == "arranque":
            x, y, _ = linha[-1]
            longe = -math.hypot(x - olho[0], y - olho[1])
            saida.append(((3, longe), (barra, linha, True, True)))
            continue
        eixo = 0 if barra.grupo == "X" else 1
        retos = [(abs(p[eixo] - q[eixo]), k) for k, (p, q)
                 in enumerate(pairwise(linha)) if abs(p[2] - q[2]) < 1e-9]
        k = max(retos)[1] if retos else None
        partes = [(linha, True, True, False)] if k is None else [
            (linha[:k + 1], True, False, False),
            (linha[k:k + 2], k == 0, k + 2 == len(linha), True),
            (linha[k + 1:], False, True, False)]
        for pts, ini, fim, reta in partes:
            if len(pts) < 2:
                continue
            c = max((p[eixo] for p in pts), key=abs)
            if reta:
                ordem = 1 if eixo == 0 else 2
            else:           # a dobra está entre quem olha e a malha?
                ordem = 4 if olho[eixo] * math.copysign(1.0, c) > abs(c) else 0
            meio = pts[len(pts) // 2]
            d = _menos(meio, olho)
            saida.append(((ordem, -math.sqrt(_escalar(d, d))),
                          (barra, pts, ini, fim)))
    saida.sort(key=lambda s: s[0])
    return [s[1] for s in saida]


class Pintor:
    """Pinta barras numa `Cena3D`."""

    def __init__(self, cena: Any) -> None:
        self.cena = cena
        self.olho: Ponto = cena._olho()
        cy, sy, cp, sp = cena._eixos()
        self.direita: Ponto = (cy, -sy, 0.0)
        self.cima: Ponto = (sy * sp, cy * sp, cp)
        self.frente: Ponto = (sy * cp, cy * cp, -sp)
        self._tons: dict[tuple, tuple] = {}

    def pintar(self, barras: Iterable[tuple[Barra, list[Ponto]]]) -> None:
        for barra, linha, ini, fim in camadas(barras, self.olho):
            self._barra(barra, linha, ini, fim)

    def _fundo(self, p: Ponto) -> float:
        return _escalar(_menos(p, self.olho), self.frente)

    def _a_frente(self, linha: list[Ponto]) -> list[Ponto]:
        """O eixo sem o que está atrás ou colado no olho."""
        ds = [self._fundo(p) for p in linha]
        if min(ds) > PERTO:
            return linha
        if len(linha) > 2 or max(ds) <= PERTO:
            return []
        p, q = linha
        t = (PERTO - ds[0]) / (ds[1] - ds[0])
        corte = tuple(p[i] + (q[i] - p[i]) * t for i in range(3))
        return [corte, q] if ds[0] < PERTO else [p, corte]

    def _barra(self, barra: Barra, linha: list[Ponto], ini: bool,
               fim: bool) -> None:
        inteira, linha = linha, self._a_frente(linha)
        if not linha:
            return
        cena, cor = self.cena, CORES_ARMADURA[barra.grupo]
        if self._fundo(linha[0]) < self._fundo(linha[-1]):  # do fundo para cá
            linha, ini, fim = linha[::-1], fim, ini
            inteira = inteira[::-1]
        ini, fim = ini and linha[0] == inteira[0], fim and linha[-1] == inteira[-1]
        pr = [cena.projetar(p) for p in linha]
        largura, altura = cena._dim()
        if (max(p[0] for p in pr) < -40 or min(p[0] for p in pr) > largura + 40
                or max(p[1] for p in pr) < -40 or min(p[1] for p in pr) > altura + 40):
            return
        raios = [max(LARGURA_MINIMA, barra.phi * cena.focal / p[2]) / 2 for p in pr]
        normais = _normais_na_tela(pr)
        plano: Ponto = (1.0, 0.0, 0.0) if barra.grupo == "Y" else (0.0, 1.0, 0.0)
        larg = 2 * max(raios)
        cortes = CORTES if larg > LARGURA_FINA else CORTES_FINOS
        tons, nervuras, andado = [], [], 0.0
        for k, (p, q) in enumerate(pairwise(linha)):
            d = _menos(q, p)
            comp = math.sqrt(_escalar(d, d)) or 1e-9
            d = (d[0] / comp, d[1] / comp, d[2] / comp)
            cores, angulo, sinal = self._faixas(cor, d, p, q, cortes, plano)
            tons.append(cores)
            nervuras.append(_nervuras(
                cor, barra.phi, comp, andado, larg, angulo, sinal,
                (k == 0 and ini, k == len(linha) - 2 and fim)))
            andado += comp
        pontos = [round(v, 2) for p in pr for v in p[:2]]
        # A ponta que está do lado de lá fica atrás do tubo: não se pinta.
        cena.pool.tubo(Tubo(pontos, [round(r, 2) for r in raios], normais, cortes,
                            tons, misturar(cor, SOMBRA, 0.66), nervuras))
        for vale, p, vizinho, r in ((ini, linha[0], linha[1], raios[0]),
                                    (fim, linha[-1], linha[-2], raios[-1])):
            if vale:
                self._ponta(cor, p, _unitario(_menos(p, vizinho)), r)

    def _faixas(self, cor: str, d: Ponto, p: Ponto, q: Ponto,
                cortes: Sequence[float], plano: Ponto) -> tuple:
        """Cores das faixas, de um lado ao outro da barra, o ângulo do lado
        visto, medido na própria barra, e o sentido em que ele cresce."""
        meio = tuple((a + b) / 2 for a, b in zip(p, q, strict=True))
        v = _unitario(_menos(self.olho, meio))
        chave = (cor, len(cortes), *(round(x, 2) for x in (*d, *v)))
        if chave not in self._tons:
            ao_longo = _escalar(v, d)
            de_cara = _unitario(tuple(v[i] - ao_longo * d[i] for i in range(3)))
            lado = _vetorial(d, de_cara)        # o de `_normais_na_tela`
            cores = []
            for a, b in pairwise(cortes):
                s = (a + b) / 2
                c = math.sqrt(1 - s * s)
                cores.append(tom(cor, tuple(c * de_cara[i] + s * lado[i]
                                            for i in range(3)), v))
            outro = _vetorial(d, plano)
            angulo = math.atan2(_escalar(de_cara, outro), _escalar(de_cara, plano))
            sinal = 1.0 if _escalar(_vetorial(de_cara, lado),
                                    _vetorial(plano, outro)) > 0 else -1.0
            self._tons[chave] = cores, angulo, sinal
        return self._tons[chave]

    def _ponta(self, cor: str, p: Ponto, d: Ponto, r: float) -> None:
        """A face cortada da barra, um disco, se está virada para quem olha."""
        if _escalar(d, _menos(self.olho, p)) <= 0:
            return
        x, y, _ = self.cena.projetar(p)
        u = _unitario(_vetorial(d, (0.0, 0.0, 1.0) if abs(d[2]) < 0.9
                                else (1.0, 0.0, 0.0)))
        w = _vetorial(d, u)
        ux, uy = _escalar(u, self.direita) * r, -_escalar(u, self.cima) * r
        wx, wy = _escalar(w, self.direita) * r, -_escalar(w, self.cima) * r
        disco = [round(v, 2) for k in range(14) for v in (
            x + ux * math.cos(k * math.pi / 7) + wx * math.sin(k * math.pi / 7),
            y + uy * math.cos(k * math.pi / 7) + wy * math.sin(k * math.pi / 7))]
        v = _unitario(_menos(self.olho, p))
        self.cena.pool.poligono(disco, tom(misturar(cor, ACO_CORTADO, 0.72), d, v),
                                misturar(cor, SOMBRA, 0.55), 1)


def _normais_na_tela(pr: list[tuple[float, float, float]]) -> list[float]:
    """Em cada ponto do eixo, a perpendicular à barra na tela, com o mesmo lado
    do começo ao fim; nas dobras é a média das vizinhas, e não abre fresta."""
    trechos: list[tuple[float, float] | None] = []
    for a, b in pairwise(pr):
        dx, dy = b[0] - a[0], b[1] - a[1]
        m = math.hypot(dx, dy)
        trechos.append((-dy / m, dx / m) if m > 0.05 else None)
    validos = [t for t in trechos if t] or [(1.0, 0.0)]
    atual = validos[0]
    cheios = [atual := t or atual for t in trechos]
    saida: list[float] = []
    for a, b in zip([cheios[0], *cheios], [*cheios, cheios[-1]], strict=True):
        x, y = a[0] + b[0], a[1] + b[1]
        m = math.hypot(x, y)
        x, y = (x / m, y / m) if m > 0.2 else b
        saida += [round(x, 4), round(y, 4)]
    return saida


def _nervuras(cor: str, phi: float, comp: float, andado: float, larg: float,
              angulo: float, sinal: float,
              pontas: tuple[bool, bool]) -> Nervuras | None:
    """As do aço CA-50: duas ao longo da barra e, entre elas, as inclinadas, em
    sentidos opostos de cada lado. Só aparecem quando a barra é larga na tela.
    `pontas`: se o trecho começa e se acaba em ponta cortada, que elas não passam."""
    a, b = NERVURA_LARGURA
    forca = min((larg - a) / (b - a), 1.0)
    if forca <= 0:
        return None
    passo = PASSO_NERVURA * phi
    folga = 0.8 * phi
    primeira = math.ceil((andado + folga * pontas[0]) / passo) * passo - andado
    n = math.ceil((comp - folga * pontas[1] - primeira) / passo)
    if n <= 0:
        return None
    # `teta` corre na largura vista, de -90° a 90°; a longitudinal parte-a.
    longo = (sinal * (ANGULO_LONGITUDINAL - angulo) + math.pi / 2) % math.pi - (
        math.pi / 2)
    riscos = []
    for ini, fim, inclina in ((-1.4, longo - 0.12, 1.0), (longo + 0.12, 1.4, -1.0)):
        if fim - ini < 0.3:
            continue
        tetas = [ini + (fim - ini) * k / 3 for k in range(4)]
        riscos.append([(round(math.sin(t), 3),
                        round(inclina * 0.62 * phi / 2 * (t - longo) / comp, 5))
                       for t in tetas])
    return Nervuras(primeira / comp, passo / comp, n, riscos,
                    round(math.sin(longo), 3), misturar(cor, SOMBRA, 0.62),
                    misturar(cor, LUZ_CHEIA, 0.32)) if forca >= 1 else Nervuras(
        primeira / comp, passo / comp, n, riscos, round(math.sin(longo), 3),
        misturar(cor, SOMBRA, 0.25 + 0.37 * forca),
        misturar(cor, LUZ_CHEIA, 0.10 + 0.22 * forca))


def formas(t: Tubo, largura: float, altura: float,
           leve: bool = False) -> Iterable[tuple]:
    """O tubo em formas simples: ("p", pontos, cor) e ("l", pontos, cor,
    largura). `leve`, para o giro: menos faixas e nervuras
    em um traço só. A página da web faz o
    mesmo em `pintor.js`."""
    pts = list(zip(t.pontos[::2], t.pontos[1::2], strict=True))
    nor = list(zip(t.normais[::2], t.normais[1::2], strict=True))

    def borda(k: int, u: float, folga: float = 0.0) -> tuple[float, float]:
        r = t.raios[k] * u + math.copysign(folga, u)
        return pts[k][0] + nor[k][0] * r, pts[k][1] + nor[k][1] * r

    def quadro(k: int, u: float, v: float, folga: float = 0.0) -> list[float]:
        return [c for p in (borda(k, u, folga), borda(k + 1, u, folga),
                            borda(k + 1, v, folga), borda(k, v, folga)) for c in p]
    for k in range(len(pts) - 1):
        yield "p", quadro(k, -1.0, 1.0, 0.7), t.contorno
    for k, cores in enumerate(t.tons):
        # Cada faixa vai até a outra borda e a seguinte a cobre: sem fresta.
        faixas = list(zip(t.cortes, cores, strict=False))
        for u, cor in faixas[::2] if leve else faixas:
            yield "p", quadro(k, u, 1.0), cor
        nerv = t.nervuras[k]
        if nerv is None:
            continue
        r0, r1 = t.raios[k], t.raios[k + 1]
        (x0, y0), (x1, y1) = pts[k], pts[k + 1]
        (a0, b0), (a1, b1) = nor[k], nor[k + 1]
        fino = max(0.12 * (r0 + r1), 0.8)
        u = nerv.ao_longo
        yield ("l", [*borda(k, u), *borda(k + 1, u)], nerv.escura, 1.5 * fino)
        yield ("l", [*borda(k, u - 0.1), *borda(k + 1, u - 0.1)], nerv.clara, fino)
        for j in range(nerv.n):
            t0 = nerv.t0 + j * nerv.dt
            s = t0 * r0 / ((1 - t0) * r1 + t0 * r0)     # em perspectiva
            x, y = x0 + (x1 - x0) * s, y0 + (y1 - y0) * s
            if not (-9 < x < largura + 9 and -9 < y < altura + 9):
                continue
            r = r0 + (r1 - r0) * s
            nx, ny = (a0 + (a1 - a0) * s) * r, (b0 + (b1 - b0) * s) * r
            # Avanço de uma fração do comprimento, aqui na tela.
            f = r * r / (r0 * r1)
            ax, ay = (x1 - x0) * f, (y1 - y0) * f
            for risco in nerv.riscos:
                if leve:
                    risco = (risco[0], risco[-1])
                linha = [c for v, dt in risco for c in (
                    x + nx * v + ax * dt, y + ny * v + ay * dt)]
                yield "l", linha, nerv.escura, 1.3 * fino
                if leve:
                    continue
                desvio = nerv.dt * 0.24
                yield ("l", [c + (ay if i % 2 else ax) * desvio
                             for i, c in enumerate(linha)], nerv.clara, fino)
