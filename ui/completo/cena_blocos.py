"""
cena_blocos.py
--------------
O solo sob a sapata dividido em blocos, cada um com a cor da sua tensão, com o
canto aberto para ver o bulbo por dentro. Só desenha: malha, tensões e
afundamentos vêm de `calc_core.sapata_isolada.solo_blocos`.

O que muda na tela durante a animação é a cor e a posição dos blocos. Câmera,
escala de cores e ampliação ficam fixas (REQ-UI-BLOCOS-03).
"""
from __future__ import annotations

from collections.abc import Callable, Sequence
from itertools import pairwise

from . import tema
from .cena3d import PITCH_PLANTA, Cena3D
from .peca import Ponto, Solido, misturar

RAMPA = ("#EEF4F2", "#B5D3D0", "#6FA6A6", "#33757C", "#12414B")
"""Um só tom, do claro ao escuro: verde e vermelho leriam como veredito."""
COR_NEGATIVO = "#C9C6BF"
COR_INTERFACE = "#7A5A1E"
COR_TOCADO = "#D98B1F"
PASSOS_DA_BARRA = 40


def cor_da_tensao(valor: float, maximo: float) -> str:
    if valor < 0:
        return COR_NEGATIVO
    t = min(valor / maximo, 1.0) * (len(RAMPA) - 1) if maximo > 0 else 0.0
    i = min(int(t), len(RAMPA) - 2)
    return misturar(RAMPA[i], RAMPA[i + 1], t - i)


class CenaBlocos(Cena3D):
    """`mostrar` recebe o quadro; `tocar` diz que bloco está sob um ponto."""

    def __init__(self, canvas) -> None:
        self.malha = None
        self.tensao: Callable[[int, int, int], float] = lambda _i, _j, _k: 0.0
        self.maximo = 1.0
        self.unidade_da_barra = ""
        self.afundamento: Sequence[float] | None = None
        self.plano: tuple[float, float, float] | None = None
        self.fator = 1.0
        self.tocado: tuple[int, int, int] | None = None
        self._faces_da_tela: list[tuple[list[float], tuple[int, int, int]]] = []
        self._projetados: dict[tuple[int, int, int], tuple[float, float, float]] = {}
        super().__init__(canvas)
        self.opcoes.update(solo=False, armaduras=False, cotas=False)

    # --------------------------------------------------------------- dados
    def definir(self, modelo: dict, malha) -> None:
        """Sapata ou malha nova. Tensões e deformação da malha anterior saem
        antes de desenhar: os índices delas não servem nesta."""
        self.malha, self.tocado = malha, None
        self.tensao = lambda _i, _j, _k: 0.0
        self.afundamento = self.plano = None
        self.definir_modelo(modelo)
        self.enquadrar()

    def mostrar(self, tensao: Callable[[int, int, int], float], maximo: float,
                titulo_da_barra: str, afundamento: Sequence[float] | None,
                plano: tuple[float, float, float] | None, fator: float) -> None:
        self.tensao, self.maximo = tensao, maximo
        self.unidade_da_barra = titulo_da_barra
        self.afundamento, self.plano, self.fator = afundamento, plano, fator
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
        c0, cx, cy = self.plano or (0.0, 0.0, 0.0)

        def desce(s: Solido) -> Solido:
            return Solido(tuple(tuple(
                (x, y, z - self.fator * (c0 + cx * x + cy * y)) for x, y, z in f)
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
        return [(x, y, z) for x, y in planta for z in (zf, zb)] + [
            (0.0, 0.0, self.peca.z_pilar)]

    @property
    def _lados(self) -> int:
        """Espaço da barra de cores, e o mesmo do outro lado se houver tela."""
        return 190 if self._dim()[0] > 560 else 150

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
            if self.afundamento is not None:
                nx, ny = len(m.xs), len(m.ys)
                z -= self.fator * self.afundamento[(k * ny + j) * nx + i]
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
        self._olho_atual = self._olho()
        m, (sx, sy) = self.malha, self._frente()
        nx, ny = len(m.xs) - 1, len(m.ys) - 1
        if self.pitch > PITCH_PLANTA:
            self._topo(range(nx), range(ny))
            self._arestas_do_concreto()
        else:
            ci, cj = self.planos_da_malha()
            cx, cy = m.xs[ci], m.ys[cj]
            longe_x, perto_x = _lados_do_corte(ci, nx, sx)
            longe_y, perto_y = _lados_do_corte(cj, ny, sy)
            if self.vista_de_corte == "X":
                self._topo(range(nx), longe_y)
                self._parede(1, cj, range(nx))
                self._concreto([(1, cy, -sy)], [(1, cy, None)])
            elif self.vista_de_corte == "Y":
                self._topo(longe_x, range(ny))
                self._parede(0, ci, range(ny))
                self._concreto([(0, cx, -sx)], [(0, cx, None)])
            else:
                self._topo(longe_x, range(ny))
                self._parede(1, ny if sy > 0 else 0, longe_x)
                self._parede(0, ci, perto_y)
                self._concreto([(0, cx, -sx)], [(0, cx, (1, cy, sy))])
                self._topo(perto_x, longe_y)
                self._parede(0, nx if sx > 0 else 0, longe_y)
                self._parede(1, cj, perto_x)
                self._concreto([(0, cx, sx), (1, cy, -sy)], [(1, cy, (0, cx, sx))])
        self._contornar_tocado()
        self._barra_de_cores()
        self.pool.finalizar()

    def _quadrado(self, vertices, bloco: tuple[int, int, int]) -> None:
        pontos = [v for t in vertices for v in self._vertice(*t)[:2]]
        cor = cor_da_tensao(self.tensao(*bloco), self.maximo)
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

    def _barra_de_cores(self) -> None:
        largura, altura = self._dim()
        alto = min(altura - 96, 260)
        if alto < 60 or not self.unidade_da_barra:      # combinação recusada
            return
        x, y0 = largura - 66, 46
        passo = alto / PASSOS_DA_BARRA
        for n in range(PASSOS_DA_BARRA):
            y = y0 + alto - (n + 1) * passo
            cor = cor_da_tensao((n + 0.5) / PASSOS_DA_BARRA, 1.0)
            self.pool.poligono([x, y, x + 14, y, x + 14, y + passo + 0.5,
                                x, y + passo + 0.5], cor)
        self.pool.polilinha([x, y0, x + 14, y0, x + 14, y0 + alto, x, y0 + alto,
                             x, y0], tema.TEXTO_FRACO, 0.8)
        self.pool.texto(largura - 12, 20, self.unidade_da_barra, tema.TEXTO,
                        tema.FONTE_PEQUENA, "e")
        for n in range(5):
            y = y0 + alto * (1 - n / 4)
            self.pool.texto(x + 20, y, f"{self.maximo * n / 4:.0f}", tema.TEXTO,
                            tema.FONTE_PEQUENA, "w")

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


def _contem(pontos: Sequence[float], x: float, y: float) -> bool:
    dentro = False
    ps = list(zip(pontos[::2], pontos[1::2], strict=True))
    for (x0, y0), (x1, y1) in zip(ps, (*ps[1:], ps[0]), strict=True):
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
            dentro = not dentro
    return dentro
