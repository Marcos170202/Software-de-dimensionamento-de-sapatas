"""
tema.py
-------
Paleta clara e configuração do ttk.Style, compartilhadas por toda a
interface do escopo amplo. Não há cálculo aqui — só cor e geometria de
widget.

Segue a linguagem visual do EstruturasMetalicas (fundo claro, azul #1565c0,
vereditos em verde/vermelho), para que os dois programas pareçam da mesma
família.
"""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

FUNDO = "#f3f3f3"
FUNDO_PAINEL = "#fafafa"
FUNDO_CAMPO = "#ffffff"
FUNDO_TILE = "#ffffff"
BORDA = "#bdbdbd"
TEXTO = "#212121"
TEXTO_FRACO = "#5f6368"
DESTAQUE = "#1565c0"
LARANJA = "#e0a94f"
VERDE = "#2e7d32"
VERMELHO = "#c62828"
AMARELO = "#7a5200"
FUNDO_AVISO = "#fff3e0"

# Os desenhos vêm prontos do núcleo, que os pinta sobre fundo escuro; a
# moldura do canvas acompanha essa cor, não a da janela.
FUNDO_DESENHO = "#1a2026"
TEXTO_DESENHO = "#8b96a0"

FONTE = ("Segoe UI", 9)
FONTE_TITULO = ("Segoe UI Semibold", 14)
FONTE_SUBTITULO = ("Segoe UI", 9)
FONTE_SECAO = ("Segoe UI Semibold", 9)
FONTE_MONO = ("Consolas", 9)


def aplicar_tema(root: tk.Tk) -> ttk.Style:
    """Configura um `ttk.Style` claro sobre o tema base 'clam'."""
    style = ttk.Style(root)
    style.theme_use("clam")
    root.configure(bg=FUNDO)

    style.configure(".", background=FUNDO, foreground=TEXTO, font=FONTE,
                     fieldbackground=FUNDO_CAMPO, bordercolor=BORDA,
                     lightcolor=FUNDO_PAINEL, darkcolor=FUNDO_PAINEL)
    style.configure("TFrame", background=FUNDO)
    style.configure("Painel.TFrame", background=FUNDO_PAINEL)
    style.configure("Tile.TFrame", background=FUNDO_TILE, relief="solid",
                     bordercolor=BORDA, borderwidth=1)
    style.configure("TLabel", background=FUNDO, foreground=TEXTO)
    style.configure("Painel.TLabel", background=FUNDO_PAINEL, foreground=TEXTO)
    style.configure("Tile.TLabel", background=FUNDO_TILE, foreground=TEXTO)
    style.configure("Fraco.TLabel", background=FUNDO, foreground=TEXTO_FRACO)
    style.configure("PainelFraco.TLabel", background=FUNDO_PAINEL,
                     foreground=TEXTO_FRACO)
    style.configure("Secao.TLabel", background=FUNDO_PAINEL, foreground=DESTAQUE,
                     font=FONTE_SECAO)
    style.configure("Titulo.TLabel", background=FUNDO, foreground=TEXTO,
                     font=FONTE_TITULO)
    style.configure("Subtitulo.TLabel", background=FUNDO, foreground=TEXTO_FRACO,
                     font=FONTE_SUBTITULO)

    style.configure("TEntry", fieldbackground=FUNDO_CAMPO, foreground=TEXTO,
                     insertcolor=TEXTO, bordercolor=BORDA)
    style.configure("TCombobox", fieldbackground=FUNDO_CAMPO, foreground=TEXTO,
                     background=FUNDO_CAMPO, arrowcolor=TEXTO)
    style.map("TCombobox", fieldbackground=[("readonly", FUNDO_CAMPO)],
              foreground=[("readonly", TEXTO)])
    style.configure("TCheckbutton", background=FUNDO_PAINEL, foreground=TEXTO)
    style.map("TCheckbutton", background=[("active", FUNDO_PAINEL)])

    style.configure("TButton", background=FUNDO_CAMPO, foreground=TEXTO,
                     bordercolor=BORDA, padding=(8, 4))
    style.map("TButton", background=[("active", "#e3ecf7")])
    # Botões das barras de desenho: largura do próprio texto (o 'clam' impõe um
    # mínimo de 11 caracteres), para a barra caber na janela mínima.
    style.configure("Barra.TButton", width=-5, padding=(8, 4))
    style.configure("Acento.TButton", background=DESTAQUE, foreground="#ffffff",
                     bordercolor=DESTAQUE, padding=(10, 5), font=FONTE_SECAO)
    style.map("Acento.TButton", background=[("active", "#1e78d6")])
    style.configure("Pdf.TButton", background=LARANJA, foreground="#212121",
                     bordercolor=LARANJA, padding=(10, 5), font=FONTE_SECAO)
    style.map("Pdf.TButton", background=[("active", "#ecc07a")])

    style.configure("TNotebook", background=FUNDO, bordercolor=BORDA)
    style.configure("TNotebook.Tab", background=FUNDO_PAINEL, foreground=TEXTO_FRACO,
                     padding=(9, 5))
    style.map("TNotebook.Tab", background=[("selected", FUNDO_CAMPO)],
              foreground=[("selected", TEXTO)])

    style.configure("Treeview", background=FUNDO_CAMPO, fieldbackground=FUNDO_CAMPO,
                     foreground=TEXTO, bordercolor=BORDA, rowheight=22)
    style.configure("Treeview.Heading", background=FUNDO_PAINEL, foreground=DESTAQUE,
                     relief="flat", font=FONTE_SECAO)
    style.map("Treeview", background=[("selected", "#cfe0f5")],
              foreground=[("selected", TEXTO)])

    style.configure("TLabelframe", background=FUNDO_PAINEL, bordercolor=BORDA,
                     relief="groove")
    style.configure("TLabelframe.Label", background=FUNDO_PAINEL, foreground=DESTAQUE,
                     font=FONTE_SECAO)

    style.configure("TPanedwindow", background=FUNDO)
    style.configure("TScrollbar", background=FUNDO_PAINEL, bordercolor=FUNDO,
                     arrowcolor=TEXTO_FRACO, troughcolor=FUNDO)

    style.map("TEntry", fieldbackground=[("disabled", "#ececec")],
              foreground=[("disabled", TEXTO_FRACO)])
    # O 'clam' encolhe a aba ativa; aqui todas mantêm o tamanho e a ativa se
    # destaca pela cor.
    style.map("TNotebook.Tab", padding=[("selected", (9, 5))],
              foreground=[("selected", DESTAQUE)])
    style.map("Principal.TNotebook.Tab", padding=[("selected", (16, 8))])
    style.configure("TRadiobutton", background=FUNDO_PAINEL, foreground=TEXTO)
    style.map("TRadiobutton", background=[("disabled", FUNDO_PAINEL),
                                          ("active", FUNDO_PAINEL)],
              foreground=[("disabled", TEXTO_FRACO)])
    style.configure("Principal.TNotebook", background=FUNDO)
    style.configure("Principal.TNotebook.Tab", padding=(16, 8))
    _marcadores(root, style)

    style.configure("StatusOk.TLabel", background=VERDE, foreground="#ffffff",
                     font=FONTE_SECAO, padding=(10, 4))
    style.configure("StatusErro.TLabel", background=VERMELHO, foreground="#ffffff",
                     font=FONTE_SECAO, padding=(10, 4))
    style.configure("Banner.TLabel", background=FUNDO_AVISO, foreground=AMARELO,
                     font=("Segoe UI", 8))
    style.configure("Rodape.TLabel", background=FUNDO_PAINEL, foreground=TEXTO_FRACO,
                     font=("Segoe UI", 8))
    return style


def _marcadores(root: tk.Tk, style: ttk.Style) -> None:
    """Caixa de seleção com "✓" (o 'clam' desenha um "x", que se lê como
    "recusado"). As imagens ficam presas ao `root` para não serem coletadas."""
    nome = "S7.Checkbutton.indicator"
    if nome in style.element_names():
        return
    def caixa(borda: str, fundo: str, marca: str | None) -> tk.PhotoImage:
        img = tk.PhotoImage(master=root, width=18, height=15)
        img.put(borda, to=(0, 0, 15, 15))
        img.put(fundo, to=(1, 1, 14, 14))
        if marca:
            for x, y in ((3, 7), (4, 8), (5, 9), (6, 8), (7, 7), (8, 6),
                         (9, 5), (10, 4)):
                img.put(marca, to=(x, y, x + 1, y + 3))
        return img
    vazia = caixa("#8a8a8a", FUNDO_CAMPO, None)
    cheia = caixa(DESTAQUE, DESTAQUE, "#ffffff")
    root._imagens_tema = (vazia, cheia)  # type: ignore[attr-defined]
    style.element_create(nome, "image", vazia, ("selected", cheia))
    style.layout("TCheckbutton", [("Checkbutton.padding", {
        "sticky": "nswe", "children": [
            (nome, {"side": "left", "sticky": ""}),
            ("Checkbutton.focus", {"side": "left", "sticky": "w", "children": [
                ("Checkbutton.label", {"sticky": "nswe"})]})]})])


def cor_status(ok: bool) -> str:
    return VERDE if ok else VERMELHO
