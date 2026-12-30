"""
cena_pressao.py
---------------
Pressão na base, em 3D: uma superfície que sobe de um piso (pressão zero) até perto
da sapata, desenhada só pelas arestas para não esconder a cor. Os valores vêm
prontos do núcleo, pela placa rígida ou pela grelha.
"""
from __future__ import annotations

from collections.abc import Sequence
from itertools import pairwise

from calc_core.sapata_isolada.visual3d_tensoes import GradeTensoes

from . import tema
from .cena3d import AFASTAMENTO, CORPO, PITCH_PLANTA, Cena3D
from .cena_blocos import COR_BULBO, MARGEM_DA_BARRA, barra_de_cores, cor_da_tensao
from .peca import Ponto, misturar
from .solo_em_blocos import _teto
from .texto_numeros import combinacao, n

ALTURA = 0.34       # da maior pressão, em fração do lado maior
VAO = 0.06          # entre a maior pressão e a base, idem
ULTIMA = "combinação última: não comparar com a tensão admissível."
CELULAS = 20        # por lado, no máximo


def resumo(grade: GradeTensoes) -> str:
    valores = [v for linha in grade.valores for v in linha]
    qual = grade.combinacao
    qual = "A que governa" if qual.startswith("ELU") else combinacao(qual)
    return (f"Pressão na base de {n(min(valores), 1)} a {n(max(valores), 1)} kPa.\n"
            f"{qual}, {ULTIMA}")


class CenaPressao(Cena3D):
    def __init__(self, canvas) -> None:
        self.grade: GradeTensoes | None = None
        super().__init__(canvas)
        self.opcoes.update(solo=False, armaduras=False, cotas=True)

    def definir(self, modelo: dict, grade: GradeTensoes | None) -> None:
        self.grade = grade
        if grade is not None:
            self.maximo = max(map(max, grade.valores))
            self.escala = _teto(self.maximo)
            self.indices = _alguns(len(grade.x)), _alguns(len(grade.y))
        self.definir_modelo(modelo)
        self.enquadrar()
        self.desenhar()

    def _bloco(self) -> tuple[float, float, float]:
        lado = max(self.peca.a, self.peca.b)
        return (self.peca.a / 2, self.peca.b / 2,
                self.peca.z_base - (ALTURA + VAO) * lado)

    @property
    def _margens(self) -> tuple[float, float]:
        return 24.0, float(MARGEM_DA_BARRA)

    def _z(self, valor: float) -> float:
        lado = max(self.peca.a, self.peca.b)
        return self._bloco()[2] + (ALTURA * lado * valor / self.maximo
                                   if self.maximo > 0 else 0.0)

    def _no(self, i: int, j: int) -> Ponto:
        g = self.grade
        return g.x[i], g.y[j], self._z(g.valores[j][i])

    def desenhar(self) -> None:
        self.pool.iniciar()
        if self.peca and self.grade is not None:
            self._olho_atual = self._olho()
            self._superficie()
            self._arestas_do_concreto()
            self._extremos()
            self._cotas_da_base()
            largura, altura = self._dim()
            barra_de_cores(self.pool, largura, altura, "σ [kPa]", self.escala)
        self.pool.finalizar()

    def _superficie(self) -> None:
        g, (sx, sy) = self.grade, self._frente()
        ex, ey, piso = self._bloco()
        faixas = [list(pairwise(k)) for k in self.indices]
        # Da célula mais longe de quem olha para a mais perto.
        fx = faixas[0] if sx > 0 else faixas[0][::-1]
        fy = faixas[1] if sy > 0 else faixas[1][::-1]
        for j0, j1 in fy:
            for i0, i1 in fx:
                cantos = ((i0, j0), (i1, j0), (i1, j1), (i0, j1))
                self._pintado([self._no(*c) for c in cantos],
                              sum(g.valores[j][i] for i, j in cantos) / 4)
        if self.pitch > PITCH_PLANTA:
            return
        # Os dois lados à vista, da superfície até o piso.
        i = len(g.x) - 1 if sx > 0 else 0
        j = len(g.y) - 1 if sy > 0 else 0
        for lados, tom in (([((a, j), (b, j)) for a, b in fx], 0.10),
                           ([((i, a), (i, b)) for a, b in fy], 0.20)):
            for p, q in lados:
                a, b = self._no(*p), self._no(*q)
                media = (g.valores[p[1]][p[0]] + g.valores[q[1]][q[0]]) / 2
                self._pintado([a, b, (*b[:2], piso), (*a[:2], piso)], media, tom)
        chao = [(-ex, -ey, piso), (ex, -ey, piso), (ex, ey, piso), (-ex, ey, piso)]
        for a, b in zip(chao, chao[1:] + chao[:1], strict=True):
            self._traco(a, b, tema.TEXTO_FRACO)

    def _pintado(self, pontos: Sequence[Ponto], valor: float,
                 escurecer: float = 0.0) -> None:
        cor = misturar(cor_da_tensao(valor, self.escala), "#2A3331", escurecer)
        self.pool.poligono([v for p in pontos for v in self.projetar(p)[:2]], cor,
                           misturar(cor, "#12414B", 0.18), 0.6)

    def _extremos(self) -> None:
        """A maior e a menor pressão, no ponto em que acontecem."""
        g = self.grade
        nos = [(g.valores[j][i], i, j) for j in range(len(g.y))
               for i in range(len(g.x))]
        maior, menor = max(nos), min(nos)
        for valor, i, j in (maior, menor) if maior[0] - menor[0] > 0.05 else (maior,):
            x, y, _ = self.projetar(self._no(i, j))
            texto = f"{n(valor, 1)} kPa"
            meio = self._medidor_cota.measure(texto) / 2 + 7
            self.pool.poligono([x - 3, y - 3, x + 3, y - 3, x + 3, y + 3, x - 3,
                                y + 3], COR_BULBO, "#ffffff")
            y -= 18
            self.pool.poligono([x - meio, y - 10, x + meio, y - 10, x + meio, y + 10,
                                x - meio, y + 10], "#ffffff", COR_BULBO, 0.8)
            self.pool.texto(x, y, texto, COR_BULBO, CORPO)

    def _cotas_da_base(self) -> None:
        p, (sx, sy) = self.peca, self._frente()
        ex, ey, zf = self._bloco()
        o = AFASTAMENTO * max(p.a, p.b)
        cy, sy_, *_ = self._eixos()
        planta = self.pitch > PITCH_PLANTA
        if planta or abs(cy) > 0.25:
            y = sy * (ey + o)
            self._cota3d((-ex, y, zf), (ex, y, zf), f"a = {n(p.a, 2)} m", (0, sy, 0))
        if planta or abs(sy_) > 0.25:
            x = sx * (ex + o)
            self._cota3d((x, -ey, zf), (x, ey, zf), f"b = {n(p.b, 2)} m", (sx, 0, 0))


def _alguns(total: int) -> list[int]:
    """Índices de até `CELULAS` células, sempre com as duas bordas."""
    partes = min(CELULAS, total - 1)
    return sorted({round(k * (total - 1) / partes) for k in range(partes + 1)})
