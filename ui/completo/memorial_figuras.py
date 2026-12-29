"""
memorial_figuras.py
-------------------
As figuras do corpo do memorial: fôrmas e armação, em escala, com o mínimo de
cotas. Desenham em `Folhas` com a `Vista` das pranchas do núcleo. Todas as
medidas vêm prontas do resultado.

Cada função recebe o canto inferior esquerdo, a largura e a altura livres [mm].
"""
from __future__ import annotations

from calc_core.sapata_isolada import pranchas

from .folhas import Folhas, compor
from .peca import Peca

TRACO = (0.15, 0.20, 0.21)
FRACO = (0.45, 0.50, 0.50)
CONCRETO = (0.90, 0.91, 0.89)
PILAR = (0.78, 0.80, 0.79)
BARRA_X = (0.70, 0.20, 0.13)
BARRA_Y = (0.12, 0.36, 0.55)
EIXO = (0.69, 0.55, 0.29)


class Vista(pranchas.Vista):
    """A do núcleo, com o texto da cota vertical ao lado da linha."""

    def cota_v(self, y0: float, y1: float, x: float, desloc: float,
               texto: str | None = None, tam: float = 6.5) -> None:
        super().cota_v(y0, y1, x, desloc, "", tam)
        texto = texto or _m(abs(y1 - y0))
        linha, meio = self.px(x) + desloc, (self.py(y0) + self.py(y1)) / 2
        if compor(texto, tam)[1] > abs(y1 - y0) * self.escala - 3:
            # Não cabe em pé: deitado, em cima da cota.
            self.pdf.texto(linha, max(self.py(y0), self.py(y1)) + 1.6, texto, tam,
                           pranchas.COTA, ancora="center")
            return
        self.pdf.texto(linha - 1.0, meio, texto, tam, pranchas.COTA, rotacao=90,
                       ancora="center")


def _m(v: float) -> str:
    return f"{v:.2f}".replace(".", ",")


def _titulo(f: Folhas, x: float, y: float, texto: str, vista: Vista) -> None:
    f.texto(x, y, texto, 8, TRACO, negrito=True, ancora="center")
    f.texto(x, y - 3.4, f"escala 1:{vista.denominador:.0f}", 6.5, FRACO,
            ancora="center")


def _planta(f: Folhas, v: Vista, m: dict, simples: bool) -> None:
    def ret(dx: float, dy: float, fundo, esp: float) -> None:
        f.poligono([v.p(-dx / 2, -dy / 2), v.p(dx / 2, -dy / 2),
                    v.p(dx / 2, dy / 2), v.p(-dx / 2, dy / 2)], fundo, TRACO, esp)
    ret(m["a"], m["b"], None if simples else CONCRETO, 0.4)
    if not simples:
        ret(m["at"], m["bt"], None, 0.25)
        for sx in (-1, 1):
            for sy in (-1, 1):
                f.linha(*v.p(sx * m["a"] / 2, sy * m["b"] / 2),
                        *v.p(sx * m["at"] / 2, sy * m["bt"] / 2), 0.15, FRACO)
    ret(m["ap"], m["bp"], PILAR, 0.35)


def _perfil(f: Folhas, v: Vista, m: dict, direcao: str) -> tuple[float, float]:
    """Corte de concreto; devolve a dimensão e a do pilar nesta direção."""
    dim, topo, pilar = ((m["a"], m["at"], m["ap"]) if direcao == "X"
                        else (m["b"], m["bt"], m["bp"]))
    f.retangulo(v.px(-dim / 2) - 1.5, v.py(-0.05), dim * v.escala + 3,
                0.05 * v.escala, (0.82, 0.81, 0.77), FRACO, 0.15)
    f.poligono([v.p(-dim / 2, 0), v.p(dim / 2, 0), v.p(dim / 2, m["h0"]),
                v.p(topo / 2, m["h"]), v.p(-topo / 2, m["h"]),
                v.p(-dim / 2, m["h0"])], CONCRETO, TRACO, 0.4)
    f.poligono([v.p(-pilar / 2, m["h"]), v.p(pilar / 2, m["h"]),
                v.p(pilar / 2, m["h"] + 0.35), v.p(-pilar / 2, m["h"] + 0.35)],
               PILAR, TRACO, 0.35)
    return dim, pilar


def formas(f: Folhas, x: float, y: float, larg: float, alt: float, res,
           m: dict) -> None:
    """Planta à esquerda e corte na direção X à direita."""
    meia = larg / 2
    v = Vista.ajustada(f, x + meia / 2, y + alt / 2 - 1, m["a"], m["b"],
                       meia - 26, alt - 30)
    _titulo(f, v.cx, y + alt - 4, "PLANTA", v)
    _planta(f, v, m, simples=False)
    a, b = m["a"] / 2, m["b"] / 2
    traco = (4, 1.2, 0.8, 1.2)
    f.linha(v.px(-a) - 4, v.py(0), v.px(a) + 4, v.py(0), 0.12, EIXO, traco)
    f.linha(v.px(0), v.py(-b) - 4, v.px(0), v.py(b) + 4, 0.12, EIXO, traco)
    v.cota_h(-a, a, -b, -8, f"a = {_m(m['a'])} m")
    v.cota_v(-b, b, a, 9, f"b = {_m(m['b'])} m")

    v = Vista.ajustada(f, x + meia * 1.5, y + alt / 2 - 8, m["a"],
                       m["h"] + 0.4, meia - 26, alt - 34)
    v.cy = y + (alt - 14) / 2 - (m["h"] + 0.35) / 2 * v.escala + 3
    _titulo(f, v.cx, y + alt - 4, "CORTE NA DIREÇÃO X", v)
    dim, pilar = _perfil(f, v, m, "X")
    f.texto(v.px(pilar / 2) + 2, v.py(m["h"] + 0.35) - 2.5,
            f"pilar {m['ap'] * 100:.0f} × {m['bp'] * 100:.0f} cm", 6.5, TRACO)
    v.cota_h(-dim / 2, dim / 2, -0.05, -7, f"a = {_m(dim)} m")
    v.cota_v(0, m["h"], dim / 2, 9, f"h = {_m(m['h'])} m")
    v.cota_v(0, m["h0"], -dim / 2, -7, f"h_0 = {_m(m['h0'])} m")


def armacao(f: Folhas, x: float, y: float, larg: float, alt: float, res,
            m: dict) -> None:
    """Malha inferior em planta e as barras nos dois cortes."""
    ax, ay = (next(r for r in res.armaduras if r.direcao == d) for d in "XY")
    cob = m["cobrimento"]
    meia = larg / 2
    v = Vista.ajustada(f, x + meia / 2, y + alt / 2 - 1, m["a"], m["b"],
                       meia - 14, alt - 28)
    _titulo(f, v.cx, y + alt - 4, "MALHA INFERIOR", v)
    _planta(f, v, m, simples=True)

    # Mesmas posições do 3D e dos cortes: nenhuma barra atravessa outra.
    onde = {d: [b.pontos[0]["YX".index(d)] for b in Peca(m).barras
                if b.grupo == d] for d in "XY"}

    for t in onde["X"]:
        f.linha(v.px(-m["a"] / 2 + cob), v.py(t), v.px(m["a"] / 2 - cob),
                v.py(t), 0.25, BARRA_X)
    for t in onde["Y"]:
        f.linha(v.px(t), v.py(-m["b"] / 2 + cob), v.px(t),
                v.py(m["b"] / 2 - cob), 0.25, BARRA_Y)
    for i, (nome, ar, cor) in enumerate((("N1", ax, BARRA_X),
                                         ("N2", ay, BARRA_Y))):
        f.texto(v.cx, v.py(-m["b"] / 2) - 5 - 4 * i,
                f"{nome} (direção {ar.direcao}): {ar.n_barras} Ø "
                f"{ar.phi_mm:g}".replace(".", ",")
                + f" c/ {ar.espacamento * 100:.0f} cm", 7, cor, negrito=True,
                ancora="center")

    andar = (alt - 2) / 2
    for i, (direcao, barra, cor, outra, cor2) in enumerate((
            ("X", ax, BARRA_X, ay, BARRA_Y), ("Y", ay, BARRA_Y, ax, BARRA_X))):
        dim = m["a"] if direcao == "X" else m["b"]
        v = Vista.ajustada(f, x + meia * 1.5, 0, max(m["a"], m["b"]),
                           m["h"] + 0.4, meia - 12, andar - 15)
        topo = y + alt - 4 - andar * i
        corte = (m["h"] + 0.35) * v.escala
        v.cy = topo - 7 - (andar - 9 + corte) / 2
        _titulo(f, v.cx, topo, f"CORTE NA DIREÇÃO {direcao}", v)
        _perfil(f, v, m, direcao)
        # A barra desta direção corre no plano; a outra aparece em ponta.
        # A malha Y apoia sobre a X.
        alto = cob if direcao == "X" else cob + ax.phi_mm / 1000
        ponta = dim / 2 - cob
        f.polilinha([v.p(-ponta, alto + barra.gancho), v.p(-ponta, alto),
                     v.p(ponta, alto), v.p(ponta, alto + barra.gancho)], 0.45, cor)
        alto2 = cob + ax.phi_mm / 1000 if direcao == "X" else cob
        for t in onde[outra.direcao]:
            f.circulo(v.px(t), v.py(alto2) + (0.5 if direcao == "X" else -0.1),
                      0.42, cor2, None)
        pilar = m["ap"] if direcao == "X" else m["bp"]
        for s in (-1, 1):
            t = s * (pilar / 2 - min(cob, pilar / 4))
            z = cob + (ax.phi_mm + ay.phi_mm) / 1000
            pe = m.get("pe_arranque") if direcao == "X" else None
            f.polilinha([v.p(t, m["h"] + 0.3), v.p(t, z)]
                        + ([v.p(t + s * pe, z)] if pe else []), 0.35, TRACO)


FIGURAS = {"formas": formas, "armacao": armacao}
