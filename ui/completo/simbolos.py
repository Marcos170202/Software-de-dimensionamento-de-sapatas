"""
simbolos.py
-----------
Subscritos, sobrescritos e letras gregas em tudo o que o programa mostra.

O texto continua escrito como `γ_c`, `A_s,mín`, `f_{ck}` ou `m^{1/3}`; aqui ele
é dividido em partes e desenhado com índices de verdade em rótulos, desenhos,
caixas de texto, PDF e Excel. Nomes por extenso que o núcleo usa (`gamma_c`,
`fcd`, `phi`) também são convertidos. Nenhum número é tocado.
"""
from __future__ import annotations

import math
import re
import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

from .indices import REDUCAO, Parte, partes, plano, tem_simbolo


# --------------------------------------------------------------------------- #
#  Tela
# --------------------------------------------------------------------------- #
def _fontes(widget: tk.Misc, fonte: object) -> tuple[tkfont.Font, tkfont.Font]:
    raiz = widget.winfo_toplevel()
    guardadas = raiz.__dict__.setdefault("_fontes_de_simbolos", {})
    chave = str(fonte)
    if chave not in guardadas:
        normal = tkfont.Font(root=raiz, font=fonte)
        menor = normal.copy()
        tam = normal.cget("size")
        menor.configure(size=int(math.copysign(
            max(6, round(abs(tam) * REDUCAO)), tam)))
        guardadas[chave] = (normal, menor)
    return guardadas[chave]


def _linhas(texto: str, normal: tkfont.Font, menor: tkfont.Font,
            limite: float) -> list[tuple[list[tuple[str, int, float]], float]]:
    """Quebra em linhas; cada uma é ([(texto, nível, x)], largura)."""
    prontas = []
    for paragrafo in texto.split("\n"):
        palavras: list[list[Parte]] = [[]]
        for p in partes(paragrafo):
            for i, pedaco in enumerate(p.texto.split(" ")):
                if i:
                    palavras.append([])
                if pedaco:
                    palavras[-1].append(Parte(pedaco, p.nivel, ""))
        espaco = normal.measure(" ")
        linha: list[tuple[str, int, float]] = []
        x = 0.0
        for n, palavra in enumerate(palavras):
            larg = sum((menor if p.nivel else normal).measure(p.texto)
                       for p in palavra)
            if n:
                if limite and linha and x + espaco + larg > limite:
                    prontas.append((linha, x))
                    linha, x = [], 0.0
                else:
                    x += espaco
            for p in palavra:
                linha.append((p.texto, p.nivel, x))
                x += (menor if p.nivel else normal).measure(p.texto)
        prontas.append((linha, x))
    return prontas


def desenhar(c: tk.Canvas, x: float, y: float, texto: str, fonte: object,
             cor: str, ancora: str = "nw", limite: float = 0,
             criar=None) -> tuple[list[int], float, float]:
    """Desenha `texto` com índices; devolve (itens, largura, altura)."""
    criar = criar or c.create_text
    normal, menor = _fontes(c, fonte)
    linhas = _linhas(texto, normal, menor, limite)
    passo = normal.metrics("linespace")
    queda = max(2, round(normal.metrics("ascent") * 0.22))
    larg = max(w for _, w in linhas)
    alt = passo * len(linhas) + (queda if tem_simbolo(texto) else 0)
    if "e" in ancora and ancora != "center":
        x -= larg
    elif ancora in ("center", "n", "s"):
        x -= larg / 2
    if ancora.startswith("s"):
        y -= alt
    elif ancora in ("center", "w", "e"):
        y -= passo * len(linhas) / 2
    itens = []
    for i, (linha, _) in enumerate(linhas):
        base = y + i * passo + normal.metrics("ascent")
        for pedaco, nivel, dx in linha:
            f = menor if nivel else normal
            desvio = (queda if nivel < 0
                      else -normal.metrics("ascent") * 0.38 if nivel else 0)
            itens.append(criar(x + dx, base + desvio - f.metrics("ascent"),
                               text=pedaco, anchor="nw", fill=cor, font=f))
    return itens, larg, alt


class Rotulo(tk.Canvas):
    """Faz o papel de `ttk.Label` para texto com índices. `cget("text")`
    devolve o texto original."""

    def __init__(self, master: tk.Misc, text: str = "", style: str = "TLabel",
                 wraplength: float = 0, foreground: object = "",
                 background: object = "", font: object = "",
                 justify: str = "left", padding: object = None) -> None:
        self._opcoes = {"text": text, "style": style, "wraplength": wraplength,
                        "foreground": foreground, "background": background,
                        "font": font, "justify": justify,
                        "padding": padding or ""}
        super().__init__(master, highlightthickness=0, bd=0, width=1, height=1)
        self._redesenhar()

    def _estilo(self, opcao: str, padrao: str) -> object:
        return (self._opcoes[opcao]
                or ttk.Style(self).lookup(self._opcoes["style"], opcao)
                or padrao)

    def _redesenhar(self) -> None:
        self.delete("all")
        super().configure(background=str(self._estilo("background", "white")))
        margem = [round(float(str(m))) for m in self.tk.splitlist(
            self._estilo("padding", "0"))]
        # Como no ttk: esquerda, cima, direita e baixo; o que falta repete.
        esq, cima = margem[0], margem[1] if len(margem) > 1 else margem[0]
        dir_ = margem[2] if len(margem) > 2 else esq
        baixo = margem[3] if len(margem) > 3 else cima
        _, larg, alt = desenhar(
            self, esq + 2, cima, self._opcoes["text"], self._estilo("font", "TkDefaultFont"),
            str(self._estilo("foreground", "black")),
            limite=float(self._opcoes["wraplength"] or 0))
        super().configure(width=math.ceil(larg) + esq + dir_ + 4,
                          height=math.ceil(alt) + cima + baixo)

    def configure(self, cnf=None, **kw):
        proprias = {k: kw.pop(k) for k in list(kw) if k in self._opcoes}
        if cnf or kw or not proprias:
            return super().configure(cnf, **kw)
        if any(self._opcoes[k] != v for k, v in proprias.items()):
            self._opcoes.update(proprias)
            self._redesenhar()
        return None

    config = configure

    def keys(self) -> list[str]:
        return [*super().keys(), *self._opcoes]

    def cget(self, key: str):
        return self._opcoes[key] if key in self._opcoes else super().cget(key)


def rotular(master: tk.Misc, *, dinamico: bool = False, **kw) -> tk.Widget:
    """`ttk.Label`, ou `Rotulo` se o texto tiver índice. `dinamico=True` para o
    rótulo cujo texto muda depois."""
    if dinamico or tem_simbolo(str(kw.get("text", ""))):
        return Rotulo(master, **kw)
    return ttk.Label(master, **kw)


def quadro(master: tk.Misc, text: str) -> ttk.LabelFrame:
    """`ttk.LabelFrame` com índices no título."""
    f = ttk.LabelFrame(master)
    f.configure(labelwidget=Rotulo(master, text=text,
                                   style="TLabelframe.Label"))
    return f


def com_simbolos(c: tk.Canvas) -> tk.Canvas:
    """Faz `c` desenhar índices em todo `create_text`, inclusive nos painéis de
    desenho do núcleo, que reaproveitam itens entre quadros. O item original
    fica sem texto e guarda a posição; as partes são itens auxiliares."""
    criar, alterar = c.create_text, c.itemconfigure
    ler, posicao, apagar, caixa = c.itemcget, c.coords, c.delete, c.bbox
    dados: dict[int, dict] = {}
    auxiliares: dict[int, list[int]] = {}

    def refazer(item: int) -> None:
        for i in auxiliares.pop(item, ()):
            apagar(i)
        d = dados[item]
        indices = tem_simbolo(d["text"]) and not float(d["angle"] or 0)
        alterar(item, text="" if indices else plano(d["text"]))
        if not indices or d["state"] == "hidden":
            return
        x, y = posicao(item)
        auxiliares[item], _, _ = desenhar(
            c, x, y, d["text"], d["font"], d["fill"], d["anchor"],
            float(d["width"] or 0), criar)

    def create_text(*args, **kw):
        item = criar(*args, **kw)
        dados[item] = {"text": "", "font": "TkDefaultFont", "fill": "black",
                       "anchor": "center", "angle": 0, "width": 0,
                       "state": "normal"} | {
            k: kw[k] for k in ("text", "font", "fill", "anchor", "angle",
                               "width", "state") if k in kw}
        dados[item]["text"] = str(dados[item]["text"])
        if tem_simbolo(dados[item]["text"]):
            refazer(item)
        return item

    def itemconfigure(item, cnf=None, **kw):
        d = dados.get(item) if isinstance(item, int) else None
        if d is None or not kw:
            return alterar(item, cnf, **kw)
        novo = d | {k: v for k, v in kw.items() if k in d}
        novo["text"] = str(novo["text"])
        mudou, dados[item] = novo != d, novo
        alterar(item, **kw)
        if mudou and (item in auxiliares or tem_simbolo(novo["text"])):
            refazer(item)
        elif tem_simbolo(novo["text"]) and novo["state"] != "hidden":
            alterar(item, text="")
        return None

    def coords(item, *args):
        saida = posicao(item, *args)
        if args and item in auxiliares:
            refazer(item)
        return saida

    def delete(*itens):
        for item in itens:
            if item == "all":
                dados.clear()
                auxiliares.clear()
            for i in auxiliares.pop(item, ()):
                apagar(i)
            dados.pop(item, None)
        apagar(*itens)

    def itemcget(item, opcao):
        if opcao == "text" and item in dados:
            return dados[item]["text"]
        return ler(item, opcao)

    def bbox(*itens):
        todos = [j for i in itens for j in (auxiliares.get(i) or [i])]
        return caixa(*todos)

    c.create_text, c.itemconfigure, c.itemconfig = (create_text, itemconfigure,
                                                    itemconfigure)
    c.coords, c.delete, c.itemcget, c.bbox = coords, delete, itemcget, bbox
    return c


# --------------------------------------------------------------------------- #
#  Caixas de texto
# --------------------------------------------------------------------------- #
_FOLGA = re.compile(r"(?: {2,}|\.{2,})")


def _preparar(caixa: tk.Text) -> tuple[tkfont.Font, tkfont.Font]:
    normal, menor = _fontes(caixa, caixa.cget("font"))
    caixa.tag_configure("sub", font=menor,
                        offset=-max(2, round(normal.metrics("ascent") * 0.22)))
    caixa.tag_configure("sup", font=menor,
                        offset=round(normal.metrics("ascent") * 0.38))
    caixa.tag_configure("oculto", elide=True)
    return normal, menor


def inserir(caixa: tk.Text, texto: str, literal: bool = False) -> None:
    """Escreve `texto` com índices, no fim da caixa. O que o índice economiza de
    largura é devolvido na folga seguinte, para as colunas não andarem.

    `literal=True`: o conteúdo da caixa continua idêntico a `texto` (exigência
    do memorial do pilarete); o traço e o nome da letra grega só ficam ocultos."""
    normal, menor = _preparar(caixa)
    vazias = caixa.__dict__.setdefault("_vazias", {})
    for n, linha in enumerate(texto.split("\n")):
        if n:
            caixa.insert("end", "\n")
        falta = 0
        for p in partes(linha):
            tag = {-1: ("sub",), 1: ("sup",), 0: ()}[p.nivel]
            if p.nivel == 0 and p.texto == p.bruto:
                folga = _FOLGA.search(p.texto) if falta > 0 else None
                corte = folga.start() if folga else len(p.texto)
                caixa.insert("end", p.texto[:corte])
                if folga:
                    if falta not in vazias:
                        vazias[falta] = tk.PhotoImage(
                            master=caixa, width=falta, height=1)
                    caixa.image_create("end", image=vazias[falta])
                    falta = 0
                    caixa.insert("end", p.texto[corte:])
                continue
            if not literal:
                caixa.insert("end", p.texto, tag)
            elif p.nivel:
                marca = p.bruto[:1]
                if marca in "_^":
                    caixa.insert("end", marca, "oculto")
                    caixa.insert("end", p.bruto[1:], tag)
                else:
                    caixa.insert("end", p.bruto, tag)
            else:
                caixa.insert("end", p.bruto, "oculto")
                caixa.window_create("end", window=tk.Label(
                    caixa, text=p.texto, font=normal, bd=0, padx=0, pady=0,
                    bg=caixa.cget("background"), fg=caixa.cget("foreground")))
            falta += (normal.measure(p.bruto)
                      - (menor if p.nivel else normal).measure(p.texto))


# --------------------------------------------------------------------------- #
#  Excel
# --------------------------------------------------------------------------- #
def celula(texto: object) -> object:
    """Texto formatado do Excel com índices; o que não tem índice volta igual."""
    if not isinstance(texto, str) or not tem_simbolo(texto):
        return texto
    from openpyxl.cell.rich_text import CellRichText, TextBlock
    from openpyxl.cell.text import InlineFont
    alinhamento = {-1: "subscript", 1: "superscript"}
    return CellRichText(*(
        TextBlock(InlineFont(vertAlign=alinhamento[p.nivel]), p.texto)
        if p.nivel else p.texto for p in partes(texto)))
