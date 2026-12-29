"""
papel.py
--------
Fundo branco nos desenhos que vêm prontos do núcleo. Ele os pinta com cores
pensadas para fundo escuro; aqui cada uma vira a equivalente para papel branco,
no próprio canvas. As escalas de cor dos mapas (momento, tensão) não mudam.
"""
from __future__ import annotations

import tkinter as tk

from calc_core.sapata_isolada.visual2d import CORES_SUBSTRATO, _escurecer

from . import tema
from .peca import CORES_SOLO, misturar

# Traços e textos.
_TRACO = {
    "#1a2026": "#ffffff", "#e6eaec": tema.TEXTO, "#8b96a0": tema.TEXTO_FRACO,
    "#38434d": "#DAD5CA", "#39c2dc": tema.PETROLEO, "#f0873c": "#B4551A",
    "#2b3238": "#B5AB98", "#f4f6f7": tema.TEXTO, "#dfe6e9": "#2F3B3D",
    "#7d8a91": "#6C7876", "#4a5760": "#B9C4C3", "#252d33": "#ECE8DE",
    "#454f56": "#C9CFCD", "#55636c": "#98A3A1", "#ccd2ce": "#5E6A68",
    "#eef0ec": "#5E6A68", "#7fd8e8": "#1F6F8B", "#43707d": "#8FB4BF",
    "#4aa8d8": "#2F7FAE", "#e2b53f": tema.AMARELO, "#f0a35c": "#B4551A",
    "#6b7a85": tema.TEXTO_FRACO, "#4f5d66": tema.TEXTO_FRACO,
}
# Áreas preenchidas.
_AREA = {
    "#1a2026": "#ffffff", "#3a2a10": tema.FUNDO_AVISO, "#c79a2e": "#E6CB8C",
    "#6f8c6b": "#AFC7A4", "#9a7b57": "#D0B391", "#6b7c8e": "#B1BCC6",
    "#ccd2ce": "#D3D6D2", "#a7aeaa": "#B4BAB7", "#3a4249": "#DCDFDB",
    "#4a545b": "#C6CBC8", "#12181c": "#ffffff", "#1b2126": "#ffffff",
}
# No perfil o núcleo pinta as camadas pelo tipo: a coluna na cor cheia e, em
# seguida, o fundo do corte na mesma cor escurecida.
_COLUNA = {cor: tipo for tipo, cor in CORES_SUBSTRATO.items()}
_FUNDO_CORTE = {_escurecer(cor) for cor in CORES_SUBSTRATO.values()}
# O laranja das linhas some em letra miúda sobre o mapa de cores.
_TEXTO = _TRACO | {"#f0873c": "#6E2B08", "#43707d": "#3E7585"}


def fundo_branco(c: tk.Canvas) -> tk.Canvas:
    """Troca as cores de tudo o que se desenhar em `c` daqui em diante."""
    camadas: dict[str, int] = {}        # quantas de cada tipo neste desenho
    tom = ["#ffffff"]

    def camada(cor: str) -> str | None:
        """Um tom por camada, os mesmos do modelo 3D e dos cortes."""
        if cor in _FUNDO_CORTE:
            return misturar(tom[0], "#ffffff", 0.35)
        if cor not in _COLUNA:
            return None
        tipo = _COLUNA[cor]
        n = camadas[tipo] = camadas.get(tipo, -1) + 1
        tom[0] = CORES_SOLO[tipo][n % len(CORES_SOLO[tipo])]
        return tom[0]

    def traduzir(tipo: str, kw: dict) -> dict:
        for chave, mapa in (("fill", {"line": _TRACO, "text": _TEXTO}.get(tipo, _AREA)),
                            ("outline", _TRACO)):
            cor = kw.get(chave)
            if isinstance(cor, str):
                kw[chave] = (tipo == "rectangle" and chave == "fill"
                             and camada(cor.lower())
                             or mapa.get(cor.lower(), cor))
        return kw

    for tipo in ("line", "text", "polygon", "rectangle", "oval", "arc"):
        original = getattr(c, f"create_{tipo}")
        setattr(c, f"create_{tipo}",
                lambda *a, _f=original, _t=tipo, **kw: _f(*a, **traduzir(_t, kw)))
    alterar, apagar = c.itemconfigure, c.delete

    def delete(*itens):
        if "all" in itens:
            camadas.clear()
        apagar(*itens)

    def itemconfigure(item, cnf=None, **kw):
        if "fill" in kw or "outline" in kw:
            kw = traduzir(c.type(item), kw)
        return alterar(item, cnf, **kw)

    c.itemconfigure = c.itemconfig = itemconfigure
    c.traduzir = traduzir
    c.delete = delete
    return c
