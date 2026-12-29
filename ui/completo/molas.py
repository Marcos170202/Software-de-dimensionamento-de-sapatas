"""
molas.py
--------
A reação do solo pelas molas de Winkler ao lado da distribuição linear: a
sapata em escala apoiada nas molas, o quanto cada ponta afunda e as pressões que
sobem do solo. Só desenha; pressões, recalques e momentos vêm do núcleo.
"""
from __future__ import annotations

from calc_core.sapata_isolada.visual2d import ReacaoSolo

from . import tema
from .cena3d import CORPO, MIUDO
from .peca import CORES_ARMADURA, misturar

MOLAS = 15
AFUNDA = 14             # pixels do maior recalque desenhado
NOMES = {"rigido": "distribuição linear", "elastico": "molas de Winkler",
         "grelha": "grelha sobre molas", "envoltoria": "envoltória dos modelos"}
AZUL = CORES_ARMADURA["Y"]


def _no(r, x: float) -> int:
    return min(range(len(r.x)), key=lambda i: abs(r.x[i] - x))


def _posicoes(r) -> list[float]:
    """Onde se desenha cada mola e cada seta."""
    return [r.x[0] + (r.x[-1] - r.x[0]) * i / (MOLAS - 1) for i in range(MOLAS)]


class DesenhoMolas(ReacaoSolo):
    """Mesma interface do desenho do núcleo."""

    def desenhar(self) -> None:
        larg, alt = self._dim()
        pool, r = self.pool, self.reacao
        pool.iniciar()
        if not r:
            pool.texto(larg / 2, alt / 2, "Reação do solo não calculada",
                       tema.TEXTO_FRACO, CORPO)
            pool.finalizar()
            return
        self._titulo(r)
        m = self.geometria
        em_x = self.direcao == "X"
        dim, pilar = (m["a"], m["ap"]) if em_x else (m["b"], m["bp"])
        topo_tronco = m["at"] if em_x else m["bt"]
        meio, meia = larg / 2, (larg - 176) / 2
        esc = meia / (dim / 2)
        k_alt = min(esc, 0.24 * alt / m["h"])       # altura em escala, se couber
        base = 116 + m["h"] * k_alt
        maior = max(max(r.recalque), 1e-9)

        def px(x: float) -> float:
            return meio + x * esc

        def desce(x: float) -> float:
            """Recalque ampliado no nó mais próximo de `x`."""
            return AFUNDA * r.recalque[_no(r, x)] / maior

        self._molas(r, px, desce, base)
        contorno = [(x, 0.0) for x in r.x] + [
            (dim / 2, m["h0"]), (topo_tronco / 2, m["h"]),
            (-topo_tronco / 2, m["h"]), (-dim / 2, m["h0"])]
        pool.poligono([v for x, z in contorno for v in (
            px(x), base - z * k_alt + desce(x))], "#D3D6D2", "#5E6A68", 1.2)
        topo = base - m["h"] * k_alt + desce(0.0)
        pool.poligono([px(-pilar / 2), topo, px(pilar / 2), topo,
                       px(pilar / 2), topo - 24, px(-pilar / 2), topo - 24],
                      "#BFC4C1", "#5E6A68", 1.2)
        self._seta(meio, topo - 50, topo - 27, tema.VERMELHO, 2.4)
        self._pressoes(r, px, base + AFUNDA + 58, alt - (46 if larg >= 640 else 74))
        adotado = NOMES[m["modelo_reacao"]]
        pelas_molas = f"Momento na face do pilar: {r.momento_face:.1f} pelas molas e"
        pela_linear = f"{r.momento_face_linear:.1f} kN·m/m pela linear."
        em_uso = f"Em uso no cálculo: {adotado}."
        frases = [pelas_molas, pela_linear, em_uso]
        if larg >= 640:
            frases = ["  ".join(frases)]
        for i, frase in enumerate(reversed(frases)):
            pool.texto(meio, alt - 12 - 16 * i, frase, tema.TEXTO, MIUDO)
        pool.finalizar()

    def _titulo(self, r) -> None:
        pool, c = self.pool, self.classificacao
        pool.texto(20, 20, f"Reação do solo na direção {self.direcao}",
                   tema.PETROLEO_ESCURO, CORPO, "w")
        rigidez = "" if not c else (
            f"  ·  sapata {'rígida' if c.rigida_nbr else 'flexível'}"
            " (NBR 6118, 22.6.1)")
        kv = f"{r.kv:,.0f}".replace(",", " ")
        pool.texto(20, 40, f"k_v = {kv} kN/m³{rigidez}", tema.TEXTO_FRACO,
                   MIUDO, "w")

    def _seta(self, x: float, y0: float, y1: float, cor: str,
              esp: float = 1.2) -> None:
        s = 1 if y1 > y0 else -1
        self.pool.polilinha([x, y0, x, y1 - s * 4], cor, esp)
        a = 2.4 + esp
        self.pool.poligono([x, y1, x - a, y1 - s * 2.2 * a, x + a,
                            y1 - s * 2.2 * a], cor)

    def _molas(self, r, px, desce, base: float) -> None:
        pool = self.pool
        chao = base + AFUNDA + 38
        for x in _posicoes(r):
            y0, xp = base + desce(x), px(x)
            passo = (chao - y0 - 10) / 8
            zigue = [xp, y0, xp, y0 + 5]
            for j in range(8):
                zigue += [xp + (5 if j % 2 else -5), y0 + 5 + passo * (j + 0.5)]
            pool.polilinha([*zigue, xp, chao - 5, xp, chao],
                           tema.OURO_ESCURO, 1.4)
        x0, x1 = px(r.x[0]) - 10, px(r.x[-1]) + 10
        pool.polilinha([x0, chao, x1, chao], tema.OURO_TEXTO, 2)
        meio = (base + chao) / 2 + 4
        for x, w, ancora in ((x0 - 6, r.recalque[0], "e"),
                             (x1 + 6, r.recalque[-1], "w")):
            pool.texto(x, meio, f"{w * 1000:.1f} mm", tema.OURO_TEXTO, CORPO,
                       ancora)
            pool.texto(x, meio + 15, "afunda", tema.TEXTO_FRACO, MIUDO, ancora)

    def _pressoes(self, r, px, eixo: float, fundo: float) -> None:
        """As pressões empurram a base para cima: setas do diagrama ao eixo."""
        pool = self.pool
        k = max(fundo - eixo - 40, 20) / max(*r.pressao, *r.pressao_linear, 1e-6)
        curva = [(px(x), eixo + k * p) for x, p in zip(r.x, r.pressao, strict=True)]
        pool.poligono([curva[0][0], eixo, *(v for q in curva for v in q),
                       curva[-1][0], eixo], misturar(AZUL, "#ffffff", 0.86))
        for x in _posicoes(r):
            y = curva[_no(r, x)][1]
            if y - eixo > 12:
                self._seta(px(x), y, eixo + 2, misturar(AZUL, "#ffffff", 0.35))
        pool.polilinha([curva[0][0], eixo, curva[-1][0], eixo], "#5E6A68", 1.2)
        pool.polilinha([v for x, p in zip(r.x, r.pressao_linear, strict=True)
                        for v in (px(x), eixo + k * p)], tema.VERMELHO, 1.6, (6, 4))
        pool.polilinha([v for q in curva for v in q], AZUL, 2.4)
        for i, lado, ancora in ((0, -10, "e"), (-1, 10, "w")):
            x, y = curva[i]
            y = max(y, eixo + 24)
            pool.texto(x + lado, y - 8, f"{r.pressao[i]:.0f} kPa", AZUL, CORPO,
                       ancora)
            pool.texto(x + lado, y + 8, f"{r.pressao_linear[i]:.0f} kPa",
                       tema.VERMELHO, MIUDO, ancora)
        y, x = fundo - 6, px(0.0)
        for dx, cor, traco, texto in ((-150, AZUL, None, "Molas de Winkler"),
                                      (16, tema.VERMELHO, (6, 4),
                                       "Distribuição linear")):
            pool.polilinha([x + dx, y, x + dx + 28, y], cor, 2.2, traco)
            pool.texto(x + dx + 35, y, texto, cor, MIUDO, "w")
