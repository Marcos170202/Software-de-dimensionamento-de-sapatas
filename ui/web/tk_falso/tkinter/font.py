"""Medidas de texto com as larguras da Helvetica, que é a fonte da página."""
from __future__ import annotations

from typing import Any

PX_POR_PT = 96 / 72


class Font:
    def __init__(self, root: Any = None, font: Any = None, family: str = "",
                 size: float = 9, weight: str = "normal", **_kw: Any) -> None:
        if isinstance(font, (tuple, list)):
            family = str(font[0])
            size = font[1] if len(font) > 1 else 9
            weight = "bold" if "bold" in font[2:] else "normal"
        self.familia = family
        self.negrito = weight == "bold" or "Semibold" in family
        self.tamanho = float(size)
        self.mono = family in ("Consolas", "Courier New")

    @property
    def px(self) -> float:
        return -self.tamanho if self.tamanho < 0 else self.tamanho * PX_POR_PT

    def measure(self, texto: str) -> int:
        from ui.completo.folhas import MONO, NEGRITO, NORMAL, compor
        letra = MONO if self.mono else NEGRITO if self.negrito else NORMAL
        # Largura em mm no corpo 1 pt; daí para o corpo em pixels.
        return round(compor(texto, 1.0, letra)[1] / (25.4 / 72) * self.px)

    def metrics(self, qual: str = "linespace", **_kw: Any) -> int:
        return round(self.px * {"linespace": 1.25, "ascent": 0.95,
                                "descent": 0.3}[qual])

    def cget(self, opcao: str) -> Any:
        return {"size": self.tamanho, "family": self.familia,
                "weight": "bold" if self.negrito else "normal"}[opcao]

    actual = cget

    def copy(self) -> Font:
        return Font(family=self.familia, size=self.tamanho,
                    weight="bold" if self.negrito else "normal")

    def configure(self, **kw: Any) -> None:
        self.tamanho = float(kw.get("size", self.tamanho))
