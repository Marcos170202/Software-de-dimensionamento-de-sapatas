"""
cena_blocos.py
--------------
O solo sob a sapata dividido em blocos, cada um com a cor da sua tensão, com o
canto aberto para ver o bulbo por dentro. Só desenha: malha, tensões e
afundamentos vêm de `calc_core.sapata_isolada.solo_blocos`.

O que muda na tela durante a animação é a cor e a posição dos blocos, ou a frente
que desce no espalhamento da carga. Câmera, cotas, escala de cores e ampliação
ficam fixas (REQ-UI-BLOCOS-03).
"""
from __future__ import annotations

from collections.abc import Callable, Sequence
from itertools import pairwise
from typing import NamedTuple

from calc_core.sapata_isolada.solo_blocos import Espalhamento

from . import tema
from .cena3d import AFASTAMENTO, FONTE_COTA, PITCH_PLANTA, Cena3D
from .peca import Ponto, Solido, misturar

RAMPA = ("#EEF4F2", "#B5D3D0", "#6FA6A6", "#33757C", "#12414B")
"""Um só tom, do claro ao escuro: verde e vermelho leriam como veredito."""
COR_NEGATIVO = "#C9C6BF"
COR_INTERFACE = "#7A5A1E"
COR_TOCADO = "#D98B1F"
COR_TRONCO = "#B4541A"
COR_BULBO = "#16363D"
PASSOS_DA_BARRA = 40
MARGEM_DA_BARRA = 95
"""Pixels à direita do solo, para a barra de cores."""

Curva = Sequence[tuple[float, float]]           # pontos (h, z) num plano vertical


class Cotas(NamedTuple):
    """Textos já escritos; `trechos` são (z do topo, z do fundo, texto)."""

    a: str
    b: str
    trechos: list[tuple[float, float, str]]
    profundidade: str


class Quadro3D(NamedTuple):
    """O que se pinta sobre a malha. `titulo_da_barra` vazio: sem tensões."""

    tensao: Callable[[int, int, int], float] = lambda _i, _j, _k: 0.0
    maximo: float = 1.0
    titulo_da_barra: str = ""
    afundamento: Sequence[float] | None = None
    plano: tuple[float, float, float] | None = None
    fator: float = 1.0
    frente: float | None = None
    """Profundidade já alcançada; abaixo dela os blocos ainda não têm cor."""
    curvas: Callable[[int, float], list[tuple[str, Sequence[Curva]]]] | None = None
    """(eixo normal, plano) → [(rótulo, curvas)]."""
    tronco: Espalhamento | None = None
    """O fundo do tronco 2V:1H, calculado pelo núcleo."""


def cor_da_tensao(valor: float, maximo: float) -> str:
    if valor < 0:
        return COR_NEGATIVO
    t = min(valor / maximo, 1.0) * (len(RAMPA) - 1) if maximo > 0 else 0.0
    i = min(int(t), len(RAMPA) - 2)
    return misturar(RAMPA[i], RAMPA[i + 1], t - i)


def barra_de_cores(pool, largura: float, altura: float, titulo: str,
                   maximo: float) -> None:
    """A escala de cores, em pé, à direita do desenho."""
    alto = min(altura - 96, 260)
    if alto < 60:
        return
    x, y0 = largura - 66, 46
    passo = alto / PASSOS_DA_BARRA
    for k in range(PASSOS_DA_BARRA):
        y = y0 + alto - (k + 1) * passo
        pool.poligono([x, y, x + 14, y, x + 14, y + passo + 0.5, x, y + passo + 0.5],
                      cor_da_tensao((k + 0.5) / PASSOS_DA_BARRA, 1.0))
    pool.polilinha([x, y0, x + 14, y0, x + 14, y0 + alto, x, y0 + alto, x, y0],
                   tema.TEXTO_FRACO, 0.8)
    pool.texto(largura - 12, 20, titulo, tema.TEXTO, tema.FONTE_PEQUENA, "e")
    for k in range(5):
        pool.texto(x + 20, y0 + alto * (1 - k / 4), f"{maximo * k / 4:.0f}",
                   tema.TEXTO, tema.FONTE_PEQUENA, "w")


class CenaBlocos(Cena3D):
    """`mostrar` recebe o quadro; `tocar` diz que bloco está sob um ponto."""

    def __init__(self, canvas) -> None:
        self.malha = None
        self.quadro = Quadro3D()
        self.cotas: Cotas | None = None
        self.tocado: tuple[int, int, int] | None = None
        self._faces_da_tela: list[tuple[list[float], tuple[int, int, int]]] = []
        self._projetados: dict[tuple[int, int, int], tuple[float, float, float]] = {}
        super().__init__(canvas)
        self.opcoes.update(solo=False, armaduras=False, cotas=True)

    # --------------------------------------------------------------- dados
    def definir(self, modelo: dict, malha, cotas: Cotas | None = None) -> None:
        """Sapata ou malha nova. Tensões e deformação da malha anterior saem
        antes de desenhar: os índices delas não servem nesta."""
        self.malha, self.cotas, self.tocado = malha, cotas, None
        self.quadro = Quadro3D()
        self.definir_modelo(modelo)
        self.enquadrar()
        self.desenhar()

    def mostrar(self, quadro: Quadro3D) -> None:
        self.quadro = quadro
        self._mover_concreto()
        self.desenhar()

    def _montar_peca(self, m: dict):
        peca = super()._montar_peca(m)
        self._parado = (list(peca.concreto), peca.pilar)
        return peca

    def _mover_concreto(self) -> None:
        """A sapata desce pelo plano médio do solo sob ela."""
        if not self.peca:
            return
        c0, cx, cy = self.quadro.plano or (0.0, 0.0, 0.0)

        def desce(s: Solido) -> Solido:
            return Solido(tuple(tuple(
                (x, y, z - self.quadro.fator * (c0 + cx * x + cy * y)) for x, y, z in f)
                for f in s.faces), s.cor, s.nome)
        concreto, pilar = self._parado
        self.peca.concreto = [desce(s) for s in concreto]
        self.peca.pilar = desce(pilar)

    # -------------------------------------------------------------- medidas
    def _bloco(self) -> tuple[float, float, float]:
        m = self.malha
        if m is None:
            return super()._bloco()
        return m.xs[-1], m.ys[-1], self.peca.z_base - m.zs[-1]

    def _cantos(self) -> list[Ponto]:
        ex, ey, zf = self._bloco()
        zb = self.peca.z_base
        planta = [(i * ex, j * ey) for i in (-1, 1) for j in (-1, 1)]
        if not self.vista_de_corte and self.pitch <= PITCH_PLANTA and self.malha:
            # O canto aberto não ocupa a tela: contam as arestas do corte.
            sx, sy = self._frente()
            cx, cy = self.corte
            planta.remove((sx * ex, sy * ey))
            planta += [(sx * ex, cy), (cx, sy * ey)]
        cantos = [(x, y, z) for x, y in planta for z in (zf, zb)] + [
            (0.0, 0.0, self.peca.z_pilar)]
        if self.opcoes["cotas"] and self.cotas:
            cantos += [p for linha in self._linhas_de_a_e_b() for p in linha[:2]]
        return cantos

    @property
    def _margens(self) -> tuple[float, float]:
        """À esquerda, os nomes das camadas; à direita, a barra de cores."""
        largura = self._dim()[0]
        if not (self.opcoes["cotas"] and self.cotas) or self.pitch > PITCH_PLANTA:
            lado = MARGEM_DA_BARRA if largura > 560 else 75
            return lado, lado
        # Nomes numa linha, em duas ou, se nem assim couberem, só as medidas.
        nomes = next((w for w in (
            max((self._medidor_cota.measure(t) for *_, texto in self.cotas.trechos
                 for t in divide(texto)), default=0.0)
            for divide in (lambda t: [t], _em_duas)) if w + 34 <= 0.27 * largura), 0.0)
        dir_ = 90.0
        if largura > 560:               # o texto da profundidade cabe em duas linhas
            dir_ = MARGEM_DA_BARRA + (22 if largura < 700 else 30 + max(
                map(self._medidor_cota.measure, self._profundidade())))
        return nomes + 34.0, dir_

    def _profundidade(self) -> tuple[str, str]:
        """"4,10 m" e "abaixo da base"."""
        medida, unidade, resto = self.cotas.profundidade.partition(" m ")
        return medida + unidade.rstrip(), resto

    def planos_da_malha(self) -> tuple[int, int]:
        """Os planos da malha mais perto de onde o corte está."""
        def perto(limites, c: float) -> int:
            return min(range(1, len(limites) - 1), key=lambda i: abs(limites[i] - c))
        return perto(self.malha.xs, self.corte[0]), perto(self.malha.ys, self.corte[1])

    def _vertice(self, i: int, j: int, k: int) -> tuple[float, float, float]:
        ponto = self._projetados.get((i, j, k))
        if ponto is None:
            m = self.malha
            z = self.peca.z_base - m.zs[k]
            if self.quadro.afundamento is not None:
                nx, ny = len(m.xs), len(m.ys)
                z -= self.quadro.fator * self.quadro.afundamento[
                    (k * ny + j) * nx + i]
            ponto = self.projetar((m.xs[i], m.ys[j], z))
            self._projetados[i, j, k] = ponto
        return ponto

    # -------------------------------------------------------------- pintura
    def desenhar(self) -> None:
        if not self.peca or self.malha is None:
            self.pool.iniciar()
            self.pool.finalizar()
            return
        self.pool.iniciar()
        self._projetados.clear()
        self._faces_da_tela.clear()
        self._rotulos: list[tuple[float, float, str]] = []
        self._olho_atual = self._olho()
        m, (sx, sy) = self.malha, self._frente()
        nx, ny = len(m.xs) - 1, len(m.ys) - 1
        if self.pitch > PITCH_PLANTA:
            self._topo(range(nx), range(ny))
            self._arestas_do_concreto()
            self._tronco_em_planta()
        else:
            ci, cj = self.planos_da_malha()
            cx, cy = m.xs[ci], m.ys[cj]
            longe_x, perto_x = _lados_do_corte(ci, nx, sx)
            longe_y, perto_y = _lados_do_corte(cj, ny, sy)
            if self.vista_de_corte == "X":
                self._topo(range(nx), longe_y)
                self._corte_aberto(1, cj, range(nx))
                self._concreto([(1, cy, -sy)], [(1, cy, None)])
            elif self.vista_de_corte == "Y":
                self._topo(longe_x, range(ny))
                self._corte_aberto(0, ci, range(ny))
                self._concreto([(0, cx, -sx)], [(0, cx, None)])
            else:
                self._topo(longe_x, range(ny))
                self._parede(1, ny if sy > 0 else 0, longe_x)
                self._corte_aberto(0, ci, perto_y)
                self._concreto([(0, cx, -sx)], [(0, cx, (1, cy, sy))])
                self._topo(perto_x, longe_y)
                self._parede(0, nx if sx > 0 else 0, longe_y)
                self._corte_aberto(1, cj, perto_x)
                self._canto_do_tronco(cx, cy, sx, sy)
                self._concreto([(0, cx, sx), (1, cy, -sy)], [(1, cy, (0, cx, sx))])
        self._contornar_tocado()
        self._escrever_niveis()
        if self.opcoes["cotas"] and self.cotas:
            self._cotar()
        if self.quadro.titulo_da_barra:         # vazio: combinação recusada
            barra_de_cores(self.pool, *self._dim(), self.quadro.titulo_da_barra,
                           self.quadro.maximo)
        self.pool.finalizar()

    def _quadrado(self, vertices, bloco: tuple[int, int, int]) -> None:
        pontos = [v for t in vertices for v in self._vertice(*t)[:2]]
        q, m = self.quadro, self.malha
        if q.frente is not None and m.zs[bloco[2]] + m.zs[bloco[2] + 1] > 2 * q.frente:
            self.pool.poligono(pontos, "#ffffff", "#CFD6D4", 0.6)
            self._faces_da_tela.append((pontos, bloco))
            return
        cor = cor_da_tensao(q.tensao(*bloco), q.maximo)
        self.pool.poligono(pontos, cor, misturar(cor, "#0F3038", 0.22), 0.6)
        self._faces_da_tela.append((pontos, bloco))

    def _topo(self, colunas: Sequence[int], linhas: Sequence[int]) -> None:
        if self.pitch <= 1e-3:
            return
        for j in linhas:
            for i in colunas:
                self._quadrado(((i, j, 0), (i + 1, j, 0), (i + 1, j + 1, 0),
                                (i, j + 1, 0)), (i, j, 0))

    def _parede(self, eixo: int, plano: int, faixa: Sequence[int]) -> None:
        """Face vertical no plano `plano` da malha; mostra os blocos de trás."""
        m = self.malha
        frente = self._frente()[eixo]
        dentro = plano - 1 if frente > 0 else plano

        def v(s: int, k: int) -> tuple[int, int, int]:
            return (plano, s, k) if eixo == 0 else (s, plano, k)
        for k in range(len(m.zs) - 1):
            for s in faixa:
                self._quadrado((v(s, k), v(s + 1, k), v(s + 1, k + 1), v(s, k + 1)),
                               (dentro, s, k) if eixo == 0 else (s, dentro, k))
        for k, (acima, abaixo) in enumerate(pairwise(m.camadas), start=1):
            if acima != abaixo and faixa:
                self.pool.polilinha(
                    [c for s in (*faixa, faixa[-1] + 1)
                     for c in self._vertice(*v(s, k))[:2]], COR_INTERFACE, 2)

    def _contornar_tocado(self) -> None:
        for pontos, bloco in self._faces_da_tela:
            if bloco == self.tocado:
                self.pool.polilinha([*pontos, *pontos[:2]], COR_TOCADO, 2.4)

    # ----------------------------------------------------------- espalhamento
    def _corte_aberto(self, eixo: int, plano: int, faixa: Sequence[int]) -> None:
        """Parede do corte, com o bulbo, o tronco e a frente desenhados nela."""
        self._parede(eixo, plano, faixa)
        q, m = self.quadro, self.malha
        if not faixa:
            return
        c = (m.ys if eixo else m.xs)[plano]
        hs = m.xs if eixo else m.ys
        h0, h1 = hs[faixa[0]], hs[faixa[-1] + 1]

        def tela(curva: Curva) -> list[float]:
            zb = self.peca.z_base
            return [v for h, z in curva for v in self.projetar(
                (h, c, zb - z) if eixo else (c, h, zb - z))[:2]]
        for rotulo, curvas in q.curvas(eixo, c) if q.curvas else []:
            visiveis = [t for curva in curvas for t in recortar(curva, h0, h1)]
            for t in visiveis:
                self._linha_com_borda(tela(t), COR_TRONCO if q.tronco else COR_BULBO)
            if rotulo and visiveis:
                x, y = tela([max((p for t in visiveis for p in t),
                                 key=lambda p: (round(p[1], 3), -abs(p[0])))])
                fim = max(p[1] for t in visiveis for p in t) >= m.zs[-1] - 1e-6
                self._rotulos.append((x, y - 11 if fim else y, rotulo))
        if q.frente is not None and 0 < q.frente < m.zs[-1]:
            self.pool.polilinha(tela([(h0, q.frente), (h1, q.frente)]),
                                tema.OURO_ESCURO, 2.6)

    def _linha_com_borda(self, pontos: list[float], cor: str) -> None:
        """Borda clara: a linha aparece sobre qualquer cor da escala."""
        self.pool.polilinha(pontos, "#ffffff", 4)
        self.pool.polilinha(pontos, cor, 2)

    def _canto_do_tronco(self, cx: float, cy: float, sx: int, sy: int) -> None:
        """As faces do tronco no canto aberto, transparentes."""
        fundo = self.quadro.tronco
        if not fundo:
            return
        z, zb = fundo.z, self.peca.z_base
        x0, y0 = self.peca.a / 2, self.peca.b / 2
        x1, y1 = fundo.a_eq / 2, fundo.b_eq / 2

        def tela(*pontos: Ponto) -> list[float]:
            return [v for p in pontos for v in self.projetar(p)[:2]]
        a, b = (sx * x0, sy * y0, zb), (sx * x1, sy * y1, zb - z)
        for p, q in (((cx, sy * y0, zb), (cx, sy * y1, zb - z)),
                     ((sx * x0, cy, zb), (sx * x1, cy, zb - z))):
            self.pool.poligono(tela(p, a, b, q), COR_TRONCO, "", alfa=0.13)
            self.pool.polilinha(tela(p, a), COR_TRONCO, 1.4)
            self.pool.polilinha(tela(q, b), COR_TRONCO, 2)
        self.pool.polilinha(tela(a, b), COR_TRONCO, 2)

    def _tronco_em_planta(self) -> None:
        """Visto de cima, o fundo do tronco está sob o solo: tracejado."""
        if not self.quadro.tronco:
            return
        x, y = self.quadro.tronco.a_eq / 2, self.quadro.tronco.b_eq / 2
        zb = self.peca.z_base
        cantos = [self.projetar((i * x, j * y, zb))[:2]
                  for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1), (-1, -1))]
        self.pool.polilinha([v for p in cantos for v in p], COR_TRONCO, 2, (7, 4))

    def _escrever_niveis(self) -> None:
        """Um rótulo por curva; o que cairia sobre outro não sai."""
        postos: list[tuple[float, float]] = []
        for x, y, texto in self._rotulos:
            if any(abs(x - u) < 34 and abs(y - v) < 15 for u, v in postos):
                continue
            postos.append((x, y))
            meio = self._medidor_cota.measure(texto) / 2 + 3
            self.pool.poligono([x - meio, y - 8, x + meio, y - 8, x + meio, y + 8,
                                x - meio, y + 8], "#ffffff", COR_BULBO, 0.8)
            self.pool.texto(x, y, texto, COR_BULBO, FONTE_COTA)

    # ----------------------------------------------------------------- cotas
    def _linhas_de_a_e_b(self) -> list[tuple[Ponto, Ponto, str, Ponto]]:
        """As cotas dos lados da sapata, por fora do bloco e no fundo dele."""
        p, (sx, sy) = self.peca, self._frente()
        ex, ey, zf = self._bloco()
        o = AFASTAMENTO * max(p.a, p.b)
        if self.vista_de_corte:         # no plano do corte, e abaixo dele
            i, j = self.planos_da_malha()
            x, y, z = self.malha.xs[i], self.malha.ys[j], zf - max(o, 0.09 * self.malha.zs[-1])
            if self.vista_de_corte == "X":
                return [((-p.a / 2, y, z), (p.a / 2, y, z), self.cotas.a, (0, 0, -1))]
            return [((x, -p.b / 2, z), (x, p.b / 2, z), self.cotas.b, (0, 0, -1))]
        cy, sy_, *_ = self._eixos()
        planta, saida = self.pitch > PITCH_PLANTA, []
        zf = p.z_base if planta else zf
        if planta or abs(cy) > 0.25:
            y = sy * (ey + o)
            saida.append(((-p.a / 2, y, zf), (p.a / 2, y, zf), self.cotas.a,
                          (0, sy, 0)))
        if planta or abs(sy_) > 0.25:
            x = sx * (ex + o)
            saida.append(((x, -p.b / 2, zf), (x, p.b / 2, zf), self.cotas.b,
                          (sx, 0, 0)))
        return saida

    def _cotar(self) -> None:
        """Medidas reais, na posição sem deformação (REQ-UI-BLOCOS-06)."""
        for linha in self._linhas_de_a_e_b():
            self._cota3d(*linha)
        if self.pitch > PITCH_PLANTA:
            return
        ex, ey, _ = self._bloco()
        zb, fundo = self.peca.z_base, self.malha.zs[-1]
        cantos = [(i * ex, j * ey) for i in (-1, 1) for j in (-1, 1)]
        if self.vista_de_corte:
            i, j = self.planos_da_malha()
            x, y = self.malha.xs[i], self.malha.ys[j]
            cantos = [(k * ex, y) if self.vista_de_corte == "X" else (x, k * ey)
                      for k in (-1, 1)]

        def y_da_tela(canto: tuple[float, float], z: float) -> float:
            return self.projetar((*canto, zb - z))[1]
        esq = min(cantos, key=lambda c: self.projetar((*c, zb))[0])
        dir_ = max(cantos, key=lambda c: self.projetar((*c, zb))[0])
        x = min(self.projetar((*esq, zb - z))[0] for z in (0, fundo)) - 14
        livre = 0.0
        for z0, z1, texto in self.cotas.trechos:
            y0, y1 = y_da_tela(esq, z0), y_da_tela(esq, z1)
            self._cota_vertical(x, y0, y1)
            linhas = next((t for t in ([texto], _em_duas(texto)) if all(
                self._medidor_cota.measure(v) <= x - 14 for v in t)), [])
            topo = (y0 + y1) / 2 - 7 * len(linhas)
            if topo < livre:            # encostaria no nome da camada de cima
                continue
            for i, linha in enumerate(linhas):
                self.pool.texto(x - 8, topo + 7 + 14 * i, linha, tema.PETROLEO,
                                FONTE_COTA, "e")
            livre = topo + 14 * len(linhas) + 1
        x = max(self.projetar((*dir_, zb - z))[0] for z in (0, fundo)) + 12
        y0, y1 = y_da_tela(dir_, 0), y_da_tela(dir_, fundo)
        self._cota_vertical(x, y0, y1)
        duas = self._profundidade()
        if (x + 12 + max(map(self._medidor_cota.measure, duas))
                < self._dim()[0] - MARGEM_DA_BARRA + 22 and y1 - y0 > 30):
            for i, linha in enumerate(duas):
                self.pool.texto(x + 9, (y0 + y1) / 2 + 14 * (i - 0.5), linha,
                                tema.PETROLEO, FONTE_COTA, "w")
        elif y1 - y0 > self._medidor_cota.measure(self.cotas.profundidade) + 8:
            self.pool.texto(x + 10, (y0 + y1) / 2, self.cotas.profundidade,
                            tema.PETROLEO, FONTE_COTA, "center", 90)

    def _cota_vertical(self, x: float, y0: float, y1: float) -> None:
        self.pool.linha(x, y0, x, y1, tema.PETROLEO)
        for y in (y0, y1):
            self.pool.linha(x - 4, y + 4, x + 4, y - 4, tema.PETROLEO, 2)

    # ---------------------------------------------------------------- toque
    def tocar(self, x: float, y: float) -> tuple[int, int, int] | None:
        """Escolhe o bloco sob o ponto da tela; fora do solo, nenhum."""
        self.tocado = next((bloco for pontos, bloco in reversed(self._faces_da_tela)
                            if _contem(pontos, x, y)), None)
        self.desenhar()
        return self.tocado


def _lados_do_corte(c: int, n: int, frente: int) -> tuple[range, range]:
    """Índices do lado de trás e do lado da frente do plano `c`."""
    return (range(c), range(c, n)) if frente > 0 else (range(c, n), range(c))


def _em_duas(texto: str) -> list[str]:
    """A cota partida depois do nome da camada."""
    nome, _, medida = texto.rpartition(": ")
    return [f"{nome}:", medida]


def recortar(curva: Curva, h0: float, h1: float) -> list[list[tuple[float, float]]]:
    """Os pedaços da curva com h entre `h0` e `h1`: o resto está atrás do solo."""
    saida: list[list[tuple[float, float]]] = []
    for (ha, za), (hb, zb) in pairwise(curva):
        t0, t1 = 0.0, 1.0
        if ha == hb:
            if not h0 <= ha <= h1:
                continue
        else:
            u, v = sorted(((h0 - ha) / (hb - ha), (h1 - ha) / (hb - ha)))
            t0, t1 = max(t0, u), min(t1, v)
            if t0 >= t1:
                continue
        p, q = ((ha + (hb - ha) * t, za + (zb - za) * t) for t in (t0, t1))
        if saida and abs(saida[-1][-1][0] - p[0]) + abs(saida[-1][-1][1] - p[1]) < 1e-9:
            saida[-1].append(q)
        else:
            saida.append([p, q])
    return saida


def _contem(pontos: Sequence[float], x: float, y: float) -> bool:
    dentro = False
    ps = list(zip(pontos[::2], pontos[1::2], strict=True))
    for (x0, y0), (x1, y1) in zip(ps, (*ps[1:], ps[0]), strict=True):
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
            dentro = not dentro
    return dentro
