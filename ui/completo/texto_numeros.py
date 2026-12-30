"""
texto_numeros.py
----------------
Números escritos à brasileira: vírgula decimal e unidade que não se separa do
valor na quebra de linha.
"""
from __future__ import annotations

import math
import re

FIXO = "\u00a0"         # espaço que não quebra
_UNIDADES = r"mm|cm²|cm|m³|m²|m|kPa|MPa|kN/m³|kN·m|kN\.m|kN|kg|°|%|anos"
_DECIMAL = re.compile(rf"(?<![\d.])(\d+)\.(\d+)(?=\s?(?:{_UNIDADES})(?!\w))"
                      r"|(?:(?<== )|(?<=padrão ))(\d+)\.(\d+)(?![\d.]*\.\d)")


def n(valor: float, casas: int = 2) -> str:
    if math.isinf(valor):
        return "∞"
    texto = f"{valor:.{casas}f}"
    if float(texto) == 0:                   # nunca "-0,00"
        texto = texto.lstrip("-")
    return texto.replace(".", ",").replace("-", "−")


def u(valor: float, casas: int, unidade: str) -> str:
    return n(valor, casas) + ("" if unidade == "°" else FIXO) + unidade


def decimais(texto: str) -> str:
    """Troca o ponto decimal dos avisos do núcleo, sem tocar em número de item
    de norma (19.5.3.2)."""
    return _DECIMAL.sub(lambda m: f"{m[1] or m[3]},{m[2] or m[4]}", texto)


def combinacao(nome: str) -> str:
    """"1.4G + 1.4*-W" → "1,4G − 1,4·W"."""
    nome = re.sub(r"\+ ((?:[\d.]+\*)*)-", r"− \1", nome)
    nome = re.sub(r"(?<=\d)\.(?=\d)", ",", nome).replace("*", "·")
    return nome.replace("sum(psi2", "Σ(ψ_2").replace("est -", "est −")


def inteira(nome: str) -> str:
    """A combinação, sem deixar que a linha quebre no meio dela."""
    return combinacao(nome).replace(" ", FIXO)
