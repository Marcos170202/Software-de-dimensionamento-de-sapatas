"""
indices.py
----------
Separa um texto escrito como `γ_c`, `A_s,mín`, `f_{ck}` ou `m^{1/3}` em partes
normais, subscritas e sobrescritas. Não usa a tela: serve à janela
(`simbolos.py`), ao memorial em PDF e Word e à versão web.
"""
from __future__ import annotations

import re
from typing import NamedTuple

REDUCAO = 0.74
"""Tamanho do índice em relação ao texto."""

_GREGAS = {"gamma": "γ", "sigma": "σ", "theta": "θ", "alpha": "α",
           "lambda": "λ", "delta": "δ", "phi": "φ", "psi": "ψ", "tau": "τ",
           "rho": "ρ", "eta": "η", "ell": "ℓ"}
_NOMES = "|".join(_GREGAS)
_INDICE = r"\{[^}]*\}|[^\W_]+(?:,[^\W_]+)*"
_PADRAO = re.compile(
    rf"(?<!\w)(?P<base>(?:{_NOMES}|FS|pos|Δσ|[^\W\d_])'?)_(?P<sub>{_INDICE})(?!\w)"
    r"|(?<!\w)(?P<base2>FS|σ'|[fhMHSRAI])"
    r"(?P<sub2>(?<=f)(?:ck|cd|ctd|ctm|yk|yd|bd)|(?<=h)0|(?<=FS)g|(?<=')v0"
    r"|(?<=[MH])[xy]|(?<=[SR])d|(?<=A)c|(?<=I)w)(?!\w)"
    rf"|(?<!\w)(?P<grega>{_NOMES})(?!\w)"
    r"|\^(?P<sup>\{[^}]*\}|\d+)")
_CORRECOES = {"max": "máx", "min": "mín", "med": "méd", "secao": "seção"}


class Parte(NamedTuple):
    texto: str
    nivel: int          # 0 normal, -1 subscrito, +1 sobrescrito
    bruto: str          # o trecho original, para manter colunas alinhadas


def partes(texto: str) -> list[Parte]:
    saida: list[Parte] = []
    fim = 0
    for m in _PADRAO.finditer(texto):
        if m.start() > fim:
            saida.append(Parte(texto[fim:m.start()], 0, texto[fim:m.start()]))
        fim = m.end()
        if m["sup"]:
            saida.append(Parte(m["sup"].strip("{}"), 1, m[0]))
        elif m["grega"]:
            bitola = m["grega"] == "phi" and re.match(r" \d", texto[fim:])
            saida.append(Parte("Ø" if bitola else _GREGAS[m["grega"]], 0, m[0]))
        else:
            base = m["base"] or m["base2"]
            letra = base.rstrip("'")
            indice = (m["sub"] or m["sub2"]).strip("{}")
            saida.append(Parte(base.replace(letra, _GREGAS.get(letra, letra)),
                               0, base))
            saida.append(Parte(
                ",".join(_CORRECOES.get(i, i) for i in indice.split(",")), -1,
                m[0][len(base):]))
    if fim < len(texto):
        saida.append(Parte(texto[fim:], 0, texto[fim:]))
    return saida


def tem_simbolo(texto: str) -> bool:
    return _PADRAO.search(texto) is not None


def plano(texto: str) -> str:
    """Para onde não cabe índice (caixas de mensagem, tabelas, botões): `γ_c`
    vira `γc`, sem o traço."""
    return "".join(f"^{p.texto}" if p.nivel > 0 else p.texto
                   for p in partes(texto))
