"""
imagens.py
----------
Emblema da Veiga e ícones da interface, embutidos em `imagens_dados.py`
(gerado por `tools/gerar_imagens_ui.js`).
"""
from __future__ import annotations

import tkinter as tk

from .imagens_dados import DADOS


def imagem(widget: tk.Misc, nome: str) -> tk.PhotoImage:
    """`PhotoImage` pronta, guardada na janela raiz: o Tk apaga a imagem da
    tela se ninguém mantiver a referência Python."""
    raiz = widget._root()
    guardadas = raiz.__dict__.setdefault("_imagens_ui", {})
    if nome not in guardadas:
        guardadas[nome] = tk.PhotoImage(master=raiz, data=DADOS[nome])
    return guardadas[nome]


def aplicar_icone(janela: tk.Tk) -> None:
    """Brasão como ícone desta janela e de todas as que ela abrir."""
    janela.iconphoto(True, *(imagem(janela, f"janela_{px}")
                             for px in (64, 32, 16)))
