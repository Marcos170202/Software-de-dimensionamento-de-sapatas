"""
tema.py
-------
Paleta clara e configuração do ttk.Style, compartilhadas por toda a
interface do escopo amplo. Não há cálculo aqui — só cor e geometria de
widget.

Segue o painel de projetos da Veiga: verde-petróleo e ouro do brasão, cartões
cor de papel sobre fundo creme. Verde e vermelho ficam só para vereditos.
"""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

PETROLEO = "#27525A"
PETROLEO_ESCURO = "#1B3C42"
PETROLEO_CLARO = "#3C6E76"
PETROLEO_FUNDO = "#E3ECEB"
OURO = "#CBA65C"
OURO_ESCURO = "#BF984C"
OURO_CLARO = "#E8D5A6"
OURO_TEXTO = "#7E6026"
OURO_APAGADO = "#475648"     # ouro a 25% sobre o petróleo escuro
NAV_ATIVA = "#374D46"        # ouro a 16% sobre o petróleo escuro
CREME = "#FBF3E6"

FUNDO = CREME
FUNDO_PAINEL = "#FFFCF6"
FUNDO_CAMPO = "#ffffff"
FUNDO_TILE = FUNDO_PAINEL
BORDA = "#D6C7AB"
BORDA_CARTAO = "#E8DDC9"
TEXTO = "#1F2A2C"
TEXTO_FRACO = "#56605F"
DESTAQUE = PETROLEO
VERDE = "#2e7d32"
VERMELHO = "#c62828"
AMARELO = "#7a5200"
FUNDO_AVISO = "#F5EAD2"

# Papel dos desenhos; as cores dos que vêm do núcleo são trocadas em `papel.py`.
FUNDO_DESENHO = "#ffffff"
TEXTO_DESENHO = TEXTO_FRACO

FONTE = ("Segoe UI", 9)
FONTE_TITULO = ("Segoe UI Semibold", 14)
FONTE_SUBTITULO = ("Segoe UI", 9)
FONTE_SECAO = ("Segoe UI Semibold", 9)
FONTE_MODULO = ("Segoe UI Semibold", 13)
FONTE_PEQUENA = ("Segoe UI", 8)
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
                     bordercolor=BORDA_CARTAO, borderwidth=1)
    style.configure("TileCab.TFrame", background=FUNDO_TILE)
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
    style.configure("TCheckbutton", background=FUNDO_PAINEL, foreground=TEXTO)
    style.map("TCheckbutton", background=[("active", FUNDO_PAINEL)])

    style.configure("TButton", background=FUNDO_CAMPO, foreground=TEXTO,
                     bordercolor=BORDA, padding=(8, 4))
    style.map("TButton", background=[("active", PETROLEO_FUNDO)])
    # Botões das barras de desenho: largura do próprio texto (o 'clam' impõe um
    # mínimo de 11 caracteres), para a barra caber na janela mínima.
    style.configure("Barra.TButton", width=-5, padding=(8, 4))
    style.configure("Ajuda.TButton", width=2, padding=(0, 0), font=FONTE_PEQUENA,
                    background=FUNDO_PAINEL, foreground=DESTAQUE)
    style.configure("Recolher.TButton", width=2, padding=(0, 4), font=FONTE_TITULO,
                    background=FUNDO_PAINEL, foreground=DESTAQUE,
                    bordercolor=FUNDO_PAINEL, lightcolor=FUNDO_PAINEL,
                    darkcolor=FUNDO_PAINEL, relief="flat")
    style.map("Recolher.TButton", background=[("active", PETROLEO_FUNDO)])
    style.configure("Mais.TButton", padding=(0, 4), anchor="w",
                    background=FUNDO_PAINEL, foreground=DESTAQUE,
                    bordercolor=FUNDO_PAINEL, lightcolor=FUNDO_PAINEL,
                    darkcolor=FUNDO_PAINEL, relief="flat")
    style.map("Mais.TButton", background=[("active", PETROLEO_FUNDO)])
    style.configure("TMenubutton", background=FUNDO_CAMPO, foreground=TEXTO,
                    bordercolor=BORDA, arrowcolor=DESTAQUE, padding=(8, 4))
    style.map("TMenubutton", background=[("active", PETROLEO_FUNDO)])
    style.configure("Acento.TButton", background=DESTAQUE, foreground="#ffffff",
                     bordercolor=DESTAQUE, padding=(10, 5), font=FONTE_SECAO)
    style.map("Acento.TButton", background=[("active", PETROLEO_ESCURO)])

    style.configure("Horizontal.TProgressbar", troughcolor=BORDA_CARTAO,
                    background=DESTAQUE, bordercolor=FUNDO_PAINEL,
                    lightcolor=DESTAQUE, darkcolor=DESTAQUE, thickness=6)
    style.configure("Horizontal.TScale", troughcolor=BORDA_CARTAO,
                    background=OURO, bordercolor=OURO_ESCURO, sliderthickness=14,
                    lightcolor=OURO, darkcolor=OURO, gripcount=0)
    style.map("Horizontal.TScale", background=[("active", OURO_ESCURO)])

    # Barra lateral
    for nome, fundo, cor in (("Nav", PETROLEO_ESCURO, CREME),
                             ("NavAtiva", NAV_ATIVA, OURO)):
        for sufixo, opcoes in (("", {"anchor": "w", "padding": (12, 8)}),
                               ("Compacta", {"padding": (2, 1),
                                             "font": FONTE_PEQUENA})):
            estilo = f"{nome}{sufixo}.TButton"
            style.configure(estilo, background=fundo, foreground=cor,
                            bordercolor=fundo, lightcolor=fundo,
                            darkcolor=fundo, relief="flat", width=0,
                            focuscolor=OURO, **opcoes)
            style.map(estilo, background=[("active", PETROLEO)],
                      bordercolor=[("active", PETROLEO)],
                      lightcolor=[("active", PETROLEO)],
                      darkcolor=[("active", PETROLEO)])

    # Faixa de comandos
    style.configure("Faixa.TFrame", background=FUNDO)
    style.configure("Faixa.TCheckbutton", background=FUNDO)
    style.map("Faixa.TCheckbutton", background=[("active", FUNDO)])
    for estilo, fundo, ativo in (("Faixa.TButton", FUNDO, OURO_CLARO),
                                 ("FaixaOuro.TButton", OURO, OURO_ESCURO)):
        style.configure(estilo, background=fundo, foreground=PETROLEO_ESCURO,
                        bordercolor=fundo, lightcolor=fundo, darkcolor=fundo,
                        relief="flat", padding=(8, 4), width=0)
        style.map(estilo, background=[("active", ativo)],
                  bordercolor=[("active", ativo)], lightcolor=[("active", ativo)],
                  darkcolor=[("active", ativo)])

    # Páginas do módulo aberto
    for estilo, cor in (("Pagina.TButton", TEXTO_FRACO),
                        ("PaginaAtiva.TButton", PETROLEO)):
        style.configure(estilo, background=FUNDO_PAINEL, foreground=cor,
                        bordercolor=FUNDO_PAINEL, lightcolor=FUNDO_PAINEL,
                        darkcolor=FUNDO_PAINEL, relief="flat", width=0,
                        padding=(10, 6), font=FONTE_SECAO)
        style.map(estilo, background=[("active", PETROLEO_FUNDO)],
                  bordercolor=[("active", PETROLEO_FUNDO)],
                  lightcolor=[("active", PETROLEO_FUNDO)],
                  darkcolor=[("active", PETROLEO_FUNDO)])

    style.configure("TNotebook", background=FUNDO, bordercolor=BORDA)
    style.configure("TNotebook.Tab", background=FUNDO_PAINEL, foreground=TEXTO_FRACO,
                     padding=(9, 5))
    style.map("TNotebook.Tab", background=[("selected", FUNDO_CAMPO)],
              foreground=[("selected", TEXTO)])

    style.configure("Treeview", background=FUNDO_CAMPO, fieldbackground=FUNDO_CAMPO,
                     foreground=TEXTO, bordercolor=BORDA, rowheight=22)
    style.configure("Treeview.Heading", background=FUNDO_PAINEL, foreground=DESTAQUE,
                     relief="flat", font=FONTE_SECAO)
    style.map("Treeview", background=[("selected", OURO_CLARO)],
              foreground=[("selected", TEXTO)])

    # Cartão: o título fica dentro da área cor de papel, sem linha de contorno.
    style.configure("TLabelframe", labelmargins=(8, 6, 8, 2),
                    background=FUNDO_PAINEL, bordercolor=FUNDO_PAINEL,
                     relief="groove")
    style.configure("TLabelframe.Label", background=FUNDO_PAINEL, foreground=DESTAQUE,
                     font=FONTE_SECAO)

    style.configure("TPanedwindow", background=FUNDO)
    style.configure("TScrollbar", background=FUNDO_PAINEL, bordercolor=FUNDO,
                     arrowcolor=TEXTO_FRACO, troughcolor=FUNDO)

    style.map("TEntry", fieldbackground=[("disabled", "#F3EADA"),
                                         ("readonly", "#F3EADA")],
              foreground=[("disabled", TEXTO_FRACO)])
    style.configure("Invalido.TEntry", fieldbackground="#FBE3DF",
                    bordercolor=VERMELHO)
    style.map("Invalido.TEntry", bordercolor=[("disabled", BORDA)],
              fieldbackground=[("disabled", "#F3EADA")])
    style.map("TCombobox", fieldbackground=[("disabled", "#F3EADA"),
                                            ("readonly", FUNDO_CAMPO)],
              foreground=[("disabled", TEXTO_FRACO), ("readonly", TEXTO)])
    # O 'clam' encolhe a aba ativa; aqui todas mantêm o tamanho e a ativa se
    # destaca pela cor.
    style.map("TNotebook.Tab", padding=[("selected", (9, 5))],
              foreground=[("selected", DESTAQUE)])
    style.configure("TRadiobutton", background=FUNDO_PAINEL, foreground=TEXTO)
    style.map("TRadiobutton", background=[("disabled", FUNDO_PAINEL),
                                          ("active", FUNDO_PAINEL)],
              foreground=[("disabled", TEXTO_FRACO)])
    style.configure("Principal.TNotebook", background=FUNDO, borderwidth=0,
                    bordercolor=FUNDO, lightcolor=FUNDO, darkcolor=FUNDO)
    # As etapas são escolhidas na barra lateral; as abas principais existem,
    # mas sem o cabeçalho.
    style.layout("Principal.TNotebook.Tab", [])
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
    vazia = caixa("#8F8468", FUNDO_CAMPO, None)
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
