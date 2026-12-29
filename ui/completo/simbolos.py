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
from collections.abc import Sequence
from tkinter import font as tkfont
from tkinter import ttk
from typing import NamedTuple

from calc_core.sapata_isolada import pranchas
from calc_core.sapata_isolada.pdf import (
    A3_PAISAGEM,
    MM,
    PDF,
    SIMBOLOS,
    SUBSTITUICOES,
    _escapar,
    largura_texto,
)
from calc_core.sapata_isolada.relatorio import memorial

from .conferencia import aprovado

REDUCAO = 0.74
"""Tamanho do índice em relação ao texto."""

_GREGAS = {"gamma": "γ", "sigma": "σ", "theta": "θ", "alpha": "α",
           "lambda": "λ", "delta": "δ", "phi": "φ", "psi": "ψ", "tau": "τ",
           "rho": "ρ", "eta": "η", "ell": "ℓ"}
_NOMES = "|".join(_GREGAS)
_INDICE = r"\{[^}]*\}|[^\W_]+(?:,[^\W_]+)*"
_PADRAO = re.compile(
    rf"(?<!\w)(?P<base>(?:{_NOMES}|FS|pos|[^\W\d_])'?)_(?P<sub>{_INDICE})(?!\w)"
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
#  Memorial
# --------------------------------------------------------------------------- #
def texto_memorial(res, sapata=None, anexo: str = "", **kw) -> str:
    """`memorial` do núcleo, seguido de `anexo` (`envio_memorial.anexo`), com σ onde o cabeçalho das tabelas usa "s", CA-50 em
    vez de CA-500 e o mesmo veredito que a tela mostra (`conferencia.aprovado`)."""
    texto = re.sub(r"(?<!\w)s_(?=max|min|méd|v0)", "σ_",
                   memorial(res, sapata, **kw))
    texto = texto.replace(f"{'Ds':>9}", f"{'Δσ':>9}")
    texto = re.sub(r"\bCA-(25|50|60)0\b", r"CA-\1", texto)
    if not aprovado(res):
        texto = texto.replace("SITUAÇÃO GERAL: APROVADA",
                              "SITUAÇÃO GERAL: REPROVADA")
    return texto.rstrip("\n") + "\n" + anexo if anexo else texto


class PDFComSimbolos(PDF):
    """`PDF` do núcleo com índices (operador `Ts`, elevação do texto)."""

    def texto(self, x: float, y: float, txt: str, tamanho: float = 8.0,
              cor: Sequence[float] = (0, 0, 0), negrito: bool = False,
              mono: bool = False, ancora: str = "sw",
              rotacao: float = 0.0) -> None:
        txt = txt.replace("ØC", "Ø")
        if not tem_simbolo(txt):
            super().texto(x, y, txt, tamanho, cor, negrito, mono, ancora, rotacao)
            return
        for de, para in SUBSTITUICOES.items():
            txt = txt.replace(de, para)
        fonte = "F3" if mono else ("F2" if negrito else "F1")
        corpo: list[str] = []
        total = falta = 0.0
        for p in partes(txt):
            tam = tamanho * (REDUCAO if p.nivel else 1.0)
            subida = {0: 0.0, -1: -0.16, 1: 0.34}[p.nivel] * tamanho
            texto = p.texto.replace("ℓ", "l")
            if mono and falta > 0 and p.nivel == 0 and p.texto == p.bruto:
                folga = _FOLGA.search(texto)
                if folga:
                    self._trecho(corpo, texto[:folga.start()], fonte, tam, subida)
                    corpo.append(f"[{-falta * MM / tam * 1000:.0f}] TJ")
                    total += falta
                    falta = 0.0
                    self._trecho(corpo, texto[folga.start():], fonte, tam, subida)
                    total += largura_texto(texto, tam, mono)
                    continue
            self._trecho(corpo, texto, fonte, tam, subida)
            total += largura_texto(texto, tam, mono)
            if texto != p.bruto:
                falta += (largura_texto(p.bruto, tamanho, mono)
                          - largura_texto(texto, tam, mono))
        dx = {"center": -total / 2.0, "se": -total}.get(ancora, 0.0)
        r = math.radians(rotacao)
        co, si = math.cos(r), math.sin(r)
        self._atual.append(
            f"q BT {self._cor(cor, True)} {co:.5f} {si:.5f} {-si:.5f} {co:.5f} "
            f"{(x + dx * co) * MM:.2f} {(y + dx * si) * MM:.2f} Tm "
            f"{' '.join(corpo)} 0 Ts ET Q")

    @staticmethod
    def _trecho(corpo: list[str], texto: str, fonte: str, tamanho: float,
                subida: float) -> None:
        for grupo in re.findall(
                f"[{re.escape(''.join(SIMBOLOS))}]+"
                f"|[^{re.escape(''.join(SIMBOLOS))}]+", texto):
            grega = grupo[0] in SIMBOLOS
            conteudo = "".join(SIMBOLOS[c] for c in grupo) if grega else grupo
            corpo.append(f"/{'F4' if grega else fonte} {tamanho:.2f} Tf "
                         f"{subida:.2f} Ts ({_escapar(conteudo)}) Tj")


def gerar_memorial_pdf(caminho: str, sapata, res, modelo: dict,
                       obra: str = "Obra sem identificação",
                       projetista: str = "—",
                       proveniencia_sigma_adm: dict | None = None,
                       anexo: str = "") -> str:
    """As mesmas folhas de `pranchas.gerar_memorial_pdf`, com índices."""
    texto = texto_memorial(res, sapata, anexo,
                           proveniencia_sigma_adm=proveniencia_sigma_adm)
    try:
        campo = pranchas.campo_momentos(sapata, res, nx=45, ny=45)
    except Exception:   # noqa: BLE001 — mesma tolerância do núcleo
        campo = None
    folhas = [lambda n: pranchas.prancha_formas(pdf, res, modelo, obra,
                                                projetista, n),
              lambda n: pranchas.prancha_armacao(pdf, res, modelo, obra,
                                                 projetista, n)]
    if campo:
        folhas.append(lambda n: pranchas.prancha_momentos(
            pdf, res, campo, obra, projetista, n))
    folhas.append(lambda n: pranchas.prancha_perfil(pdf, res, modelo, obra,
                                                    projetista, n))
    total = len(folhas) + max(1, math.ceil(len(texto.split("\n")) / 62))
    pdf = PDFComSimbolos(A3_PAISAGEM)
    for i, folha in enumerate(folhas, start=1):
        folha(f"{i}/{total}")
    pranchas.paginas_memorial(pdf, texto, obra, projetista, len(folhas) + 1,
                              total)
    pdf.salvar(caminho)
    return caminho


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
