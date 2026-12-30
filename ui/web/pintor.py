"""
pintor.py
---------
Os desenhos do programa como listas de formas para a página pintar num
`<canvas>`. O navegador já suaviza bordas e aceita transparência, então o
pintor só anota.
"""
from __future__ import annotations

import re
from collections.abc import Sequence
from tkinter.font import Font
from typing import Any

from calc_core.sapata_isolada.pintura import PoolCanvas
from ui.completo.barras3d import Tubo
from ui.completo.indices import partes

_NUMERO = re.compile(r"(?<![\d.])(?<!Tabela )(\d+)\.(\d+)(?![\d.])")
_MEDIDA = re.compile(
    _NUMERO.pattern + r"(?=\s?(?:[ckm]?m\b|kPa|MPa|kN|kg|°|%))"
    r"|(?:(?<== )|(?<=padrão ))(\d+)\.(\d+)(?![\d.])")
_ANCORA_X = {"w": 0, "nw": 0, "sw": 0, "e": 1, "ne": 1, "se": 1}


def decimal(conteudo: str) -> str:
    """Vírgula decimal. Onde há item de norma, só muda número com unidade."""
    norma = "NBR" in conteudo or "§" in conteudo
    return (_MEDIDA if norma else _NUMERO).sub(
        lambda m: m[0].replace(".", ","), conteudo)


def quebrar(texto: str, fonte: Font, limite: float) -> list[str]:
    """Linhas de `texto`, quebradas em `limite` pixels (0 = sem quebra)."""
    saida = []
    for linha in texto.split("\n"):
        atual = ""
        for palavra in linha.split(" "):
            tentativa = f"{atual} {palavra}" if atual else palavra
            if limite and atual and fonte.measure(tentativa) > limite:
                saida.append(atual)
                atual = palavra
            else:
                atual = tentativa
        saida.append(atual)
    return saida


def texto(x: float, y: float, conteudo: str, fonte: Any, cor: str, ancora: str,
          angulo: float = 0.0, limite: float = 0.0) -> list[list]:
    """["t", x, y, partes, corpo em px, estilo, cor, âncora horizontal (0 =
    esquerda, 1 = direita, 0.5 = meio), giro] por linha; y é o meio da linha."""
    if not conteudo:
        return []
    f = fonte if isinstance(fonte, Font) else Font(font=fonte)
    linhas = quebrar(decimal(conteudo), f, limite)
    passo = f.metrics("linespace")
    total = passo * len(linhas)
    y0 = y - (0 if ancora[0] == "n" else total if ancora[0] == "s" else total / 2)
    estilo = "m" if f.mono else "b" if f.negrito else ""
    ax = _ANCORA_X.get(ancora, 0.5)
    return [["t", x, y0 + passo * (i + 0.5),
             [[p.texto, p.nivel] for p in partes(linha)], f.px, estilo, cor, ax,
             angulo] for i, linha in enumerate(linhas) if linha]


class PoolWeb(PoolCanvas):
    """Mesma interface do `PoolCanvas` do núcleo, com opacidade."""

    suave = True

    def __init__(self, canvas: Any) -> None:
        super().__init__(canvas)
        self._traduzir = getattr(canvas, "traduzir", lambda _tipo, kw: kw)
        self._formas: list[list] = []
        self._letras: list[list] = []

    def iniciar(self) -> None:
        self._formas, self._letras = [], []

    def finalizar(self) -> None:
        self.canvas.quadro = self._formas + self._letras

    def limpar(self) -> None:
        self.iniciar()
        self.canvas.delete("all")

    def poligono(self, pontos: Sequence[float], preenchimento: str,
                 contorno: str = "", largura: float = 1,
                 alfa: float = 1.0) -> None:
        cor = self._traduzir("polygon", {"fill": preenchimento,
                                         "outline": contorno})
        self._formas.append(["p", list(pontos), cor["fill"], cor["outline"],
                             largura, alfa])

    def polilinha(self, pontos: Sequence[float], cor: str, largura: float = 1,
                  tracejado: Sequence[int] | None = None) -> None:
        if len(pontos) >= 4:
            cor = self._traduzir("line", {"fill": cor})["fill"]
            self._formas.append(["l", list(pontos), cor, largura,
                                 list(tracejado or ()), 0])

    def tubo(self, t: Tubo) -> None:
        self._formas.append(["b", *t])

    def texto(self, x: float, y: float, texto_: str, cor: str, fonte: Any,
              ancora: str = "center", angulo: float = 0.0) -> None:
        cor = self._traduzir("text", {"fill": cor})["fill"]
        self._letras += texto(x, y, texto_, fonte, cor, ancora, angulo)
