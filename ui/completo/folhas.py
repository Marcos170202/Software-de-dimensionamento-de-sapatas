"""
folhas.py
---------
Folhas desenhadas uma vez e mostradas em qualquer lugar: na tela, no navegador
e no PDF saem dos mesmos traços, na mesma posição.

`Folhas` tem os métodos de `calc_core.sapata_isolada.pdf.PDF` (milímetros,
origem embaixo à esquerda), então as pranchas do núcleo desenham nela sem
mudança. Em vez de escrever o PDF na hora, ela guarda cada elemento; `salvar`
escreve o PDF. As fontes são as que todo leitor de PDF traz (Helvetica, Times,
Courier e Symbol), com as larguras verdadeiras de cada letra.
"""
from __future__ import annotations

import base64
import math
import struct
import zlib
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import NamedTuple

from calc_core.sapata_isolada.pdf import (
    A4_RETRATO,
    MM,
    SIMBOLOS,
    SUBSTITUICOES,
)

from .indices import REDUCAO, partes
from .timbre_dados import DADOS as TIMBRE

Cor = Sequence[float]
Ponto = tuple[float, float]

# Larguras em milésimos do corpo, para os códigos 32 a 255 do cp1252.
# fmt: off
_NORMAL = (
    278, 278, 355, 556, 556, 889, 667, 191, 333, 333, 389, 584, 278, 333,
    278, 278, 556, 556, 556, 556, 556, 556, 556, 556, 556, 556, 278, 278,
    584, 584, 584, 556, 1015, 667, 667, 722, 722, 667, 611, 778, 722, 278,
    500, 667, 556, 833, 722, 778, 667, 778, 722, 667, 611, 722, 667, 944,
    667, 667, 611, 278, 278, 278, 469, 556, 333, 556, 556, 500, 556, 556,
    278, 556, 556, 222, 222, 500, 222, 833, 556, 556, 556, 556, 333, 500,
    278, 556, 500, 722, 500, 500, 500, 334, 260, 334, 584, 278, 556, 0, 222,
    556, 333, 1000, 556, 556, 333, 1000, 667, 333, 1000, 0, 611, 0, 0, 222,
    222, 333, 333, 350, 556, 1000, 333, 1000, 500, 333, 944, 0, 500, 667,
    278, 333, 556, 556, 556, 556, 260, 556, 333, 737, 370, 556, 584, 333,
    737, 333, 400, 584, 333, 333, 333, 556, 537, 278, 333, 333, 365, 556,
    834, 834, 834, 611, 667, 667, 667, 667, 667, 667, 1000, 722, 667, 667,
    667, 667, 278, 278, 278, 278, 722, 722, 778, 778, 778, 778, 778, 584,
    778, 722, 722, 722, 722, 667, 667, 611, 556, 556, 556, 556, 556, 556,
    889, 500, 556, 556, 556, 556, 278, 278, 278, 278, 556, 556, 556, 556,
    556, 556, 556, 584, 611, 556, 556, 556, 556, 500, 556, 500)
_NEGRITO = (
    278, 333, 474, 556, 556, 889, 722, 238, 333, 333, 389, 584, 278, 333,
    278, 278, 556, 556, 556, 556, 556, 556, 556, 556, 556, 556, 333, 333,
    584, 584, 584, 611, 975, 722, 722, 722, 722, 667, 611, 778, 722, 278,
    556, 722, 611, 833, 722, 778, 667, 778, 722, 667, 611, 722, 667, 944,
    667, 667, 611, 333, 278, 333, 584, 556, 333, 556, 611, 556, 611, 556,
    333, 611, 611, 278, 278, 556, 278, 889, 611, 611, 611, 611, 389, 556,
    333, 611, 556, 778, 556, 556, 500, 389, 280, 389, 584, 278, 556, 0, 278,
    556, 500, 1000, 556, 556, 333, 1000, 667, 333, 1000, 0, 611, 0, 0, 278,
    278, 500, 500, 350, 556, 1000, 333, 1000, 556, 333, 944, 0, 500, 667,
    278, 333, 556, 556, 556, 556, 280, 556, 333, 737, 370, 556, 584, 333,
    737, 333, 400, 584, 333, 333, 333, 611, 556, 278, 333, 333, 365, 556,
    834, 834, 834, 611, 722, 722, 722, 722, 722, 722, 1000, 722, 667, 667,
    667, 667, 278, 278, 278, 278, 722, 722, 778, 778, 778, 778, 778, 584,
    778, 722, 722, 722, 722, 667, 667, 611, 556, 556, 556, 556, 556, 556,
    889, 556, 556, 556, 556, 556, 278, 278, 278, 278, 611, 611, 611, 611,
    611, 611, 611, 584, 611, 611, 611, 611, 611, 556, 611, 556)
_SERIFA = (
    250, 333, 555, 500, 500, 1000, 833, 278, 333, 333, 500, 570, 250, 333,
    250, 278, 500, 500, 500, 500, 500, 500, 500, 500, 500, 500, 333, 333,
    570, 570, 570, 500, 930, 722, 667, 722, 722, 667, 611, 778, 778, 389,
    500, 778, 667, 944, 722, 778, 611, 778, 722, 556, 667, 722, 722, 1000,
    722, 722, 667, 333, 278, 333, 581, 500, 333, 500, 556, 444, 556, 444,
    333, 500, 556, 278, 333, 556, 278, 833, 556, 500, 556, 556, 444, 389,
    333, 556, 500, 722, 500, 500, 444, 394, 220, 394, 520, 278, 500, 0, 333,
    500, 500, 1000, 500, 500, 333, 1000, 556, 333, 1000, 0, 667, 0, 0, 333,
    333, 500, 500, 350, 500, 1000, 333, 1000, 389, 333, 722, 0, 444, 722,
    250, 333, 500, 500, 500, 500, 220, 500, 333, 747, 300, 500, 570, 333,
    747, 333, 400, 570, 300, 300, 333, 556, 540, 250, 333, 300, 330, 500,
    750, 750, 750, 500, 722, 722, 722, 722, 722, 722, 1000, 722, 667, 667,
    667, 667, 389, 389, 389, 389, 722, 722, 778, 778, 778, 778, 778, 570,
    778, 722, 722, 722, 722, 722, 611, 556, 500, 500, 500, 500, 500, 500,
    722, 444, 444, 444, 444, 444, 278, 278, 278, 278, 500, 556, 500, 500,
    500, 500, 500, 570, 500, 556, 556, 556, 556, 500, 556, 500)
_SIMBOLO = {
    "α": 631, "β": 549, "γ": 411, "δ": 494, "Δ": 612, "ε": 439, "ζ": 494,
    "η": 603, "θ": 521, "κ": 549, "λ": 549, "μ": 576, "ν": 521, "ξ": 493,
    "π": 549, "ρ": 549, "σ": 603, "Σ": 592, "τ": 439, "υ": 576, "φ": 521,
    "ϕ": 603, "χ": 549, "ψ": 686, "ω": 686, "Ω": 768, "Γ": 603, "Θ": 741,
    "Λ": 686, "Ξ": 645, "Π": 768, "Φ": 763, "Ψ": 795, "≤": 549, "≥": 549,
    "≠": 549, "≈": 549, "∞": 713, "∑": 713, "√": 549, "∫": 274, "−": 549,
    "→": 987, "≅": 549}
# fmt: on

NORMAL, NEGRITO, ITALICO, SERIFA, MONO, MONO_NEGRITO, SIMBOLO = "NBITMKS"
"""Letra que identifica a fonte de cada trecho."""

_PDF_FONTES = {
    NORMAL: "Helvetica", NEGRITO: "Helvetica-Bold", MONO: "Courier",
    SIMBOLO: "Symbol", ITALICO: "Helvetica-Oblique",
    MONO_NEGRITO: "Courier-Bold", SERIFA: "Times-Bold"}
_LARGURAS = {NORMAL: _NORMAL, ITALICO: _NORMAL, NEGRITO: _NEGRITO,
             SERIFA: _SERIFA}
_CODIGO = {**SIMBOLOS, "−": "-", "→": "\u00ae"}
_TROCAS = {k: v for k, v in SUBSTITUICOES.items() if k not in ("\u2212", "\u00a0")}
_TROCAS |= {"ℓ": "l", "ØC": "Ø", "₀": "0", "▸": ">"}


class Trecho(NamedTuple):
    """Pedaço de texto de uma só fonte, já no lugar."""

    texto: str
    fonte: str
    dx: float       # a partir do início do texto [mm]
    dy: float       # elevação do índice [mm]
    tamanho: float  # [pt]


class Linha(NamedTuple):
    pontos: tuple[Ponto, ...]
    espessura: float
    cor: Cor
    tracejado: tuple[float, ...]


class Area(NamedTuple):
    pontos: tuple[Ponto, ...]
    preenchimento: Cor | None
    contorno: Cor | None
    espessura: float


class Circulo(NamedTuple):
    x: float
    y: float
    raio: float
    preenchimento: Cor | None
    contorno: Cor | None
    espessura: float


class Texto(NamedTuple):
    x: float
    y: float
    trechos: tuple[Trecho, ...]
    largura: float
    cor: Cor
    rotacao: float


class Imagem(NamedTuple):
    nome: str
    x: float
    y: float
    largura: float
    altura: float


@dataclass
class Folha:
    largura: float
    altura: float
    itens: list = field(default_factory=list)
    marcas: list[tuple[str, float]] = field(default_factory=list)
    """Títulos que entram no índice lateral do PDF: (texto, y)."""


def largura(texto: str, tamanho: float, fonte: str) -> float:
    """Largura de um trecho [mm]."""
    if fonte == SIMBOLO:
        total = sum(_SIMBOLO[c] for c in texto)
    elif fonte in (MONO, MONO_NEGRITO):
        total = 600 * len(texto)
    else:
        tabela = _LARGURAS[fonte]
        total = sum(tabela[b - 32] for b in texto.encode("cp1252", "replace"))
    return total / 1000.0 * tamanho / MM


def compor(texto: str, tamanho: float, fonte: str = NORMAL
           ) -> tuple[tuple[Trecho, ...], float]:
    """Trechos de `texto`, com índices e letras gregas, e a largura total."""
    for de, para in _TROCAS.items():
        texto = texto.replace(de, para)
    return compor_partes([(p.texto, p.nivel) for p in partes(texto)], tamanho,
                         fonte)


def compor_partes(pedacos: Sequence[tuple[str, int]], tamanho: float,
                  fonte: str) -> tuple[tuple[Trecho, ...], float]:
    saida: list[Trecho] = []
    x = 0.0
    for texto, nivel in pedacos:
        tam = tamanho * (REDUCAO if nivel else 1.0)
        dy = {0: 0.0, -1: -0.16, 1: 0.34}[nivel] * tamanho / MM
        for grega, grupo in _agrupar(texto):
            f = SIMBOLO if grega else fonte
            saida.append(Trecho(grupo, f, x, dy, tam))
            x += largura(grupo, tam, f)
    return tuple(saida), x


def _agrupar(texto: str) -> list[tuple[bool, str]]:
    grupos: list[tuple[bool, str]] = []
    for c in texto:
        grega = c in _CODIGO
        if grupos and grupos[-1][0] == grega:
            grupos[-1] = (grega, grupos[-1][1] + c)
        else:
            grupos.append((grega, c))
    return grupos


class Folhas:
    """Mesma interface de `PDF`; `paginas` guarda o que foi desenhado."""

    def __init__(self, tamanho: tuple[float, float] = A4_RETRATO) -> None:
        self.paginas: list[Folha] = []
        self.nova_pagina(tamanho)

    def nova_pagina(self, tamanho: tuple[float, float] | None = None) -> None:
        self.largura, self.altura = tamanho or (self.largura, self.altura)
        self.atual = Folha(self.largura, self.altura)
        self.paginas.append(self.atual)

    @property
    def n_paginas(self) -> int:
        return len(self.paginas)

    # ------------------------------------------------------------- primitivas
    def linha(self, x0: float, y0: float, x1: float, y1: float,
              espessura: float = 0.20, cor: Cor = (0, 0, 0),
              tracejado: Sequence[float] | None = None) -> None:
        self.polilinha([(x0, y0), (x1, y1)], espessura, cor, tracejado)

    def polilinha(self, pts: Sequence[Sequence[float]], espessura: float = 0.20,
                  cor: Cor = (0, 0, 0),
                  tracejado: Sequence[float] | None = None,
                  fechar: bool = False) -> None:
        if len(pts) < 2:
            return
        pontos = tuple((p[0], p[1]) for p in pts)
        self.atual.itens.append(Linha(pontos + pontos[:1] if fechar else pontos,
                                      espessura, cor, tuple(tracejado or ())))

    def poligono(self, pts: Sequence[Sequence[float]],
                 preenchimento: Cor | None = None,
                 contorno: Cor | None = (0, 0, 0),
                 espessura: float = 0.20) -> None:
        if len(pts) >= 3:
            self.atual.itens.append(Area(tuple((p[0], p[1]) for p in pts),
                                         preenchimento, contorno, espessura))

    def retangulo(self, x: float, y: float, larg: float, alt: float,
                  preenchimento: Cor | None = None,
                  contorno: Cor | None = (0, 0, 0),
                  espessura: float = 0.20) -> None:
        self.poligono([(x, y), (x + larg, y), (x + larg, y + alt), (x, y + alt)],
                      preenchimento, contorno, espessura)

    def circulo(self, cx: float, cy: float, raio: float,
                preenchimento: Cor | None = None,
                contorno: Cor | None = (0, 0, 0),
                espessura: float = 0.20) -> None:
        self.atual.itens.append(Circulo(cx, cy, raio, preenchimento, contorno,
                                        espessura))

    def imagem(self, nome: str, x: float, y: float, larg: float,
               alt: float) -> None:
        self.atual.itens.append(Imagem(nome, x, y, larg, alt))

    def texto(self, x: float, y: float, txt: str, tamanho: float = 8.0,
              cor: Cor = (0, 0, 0), negrito: bool = False, mono: bool = False,
              ancora: str = "sw", rotacao: float = 0.0,
              fonte: str | None = None) -> float:
        """Escreve e devolve a largura [mm]."""
        fonte = fonte or (MONO if mono else NEGRITO if negrito else NORMAL)
        trechos, larg = compor(txt, tamanho, fonte)
        self.trechos(x, y, trechos, larg, cor, ancora, rotacao)
        return larg

    def trechos(self, x: float, y: float, trechos: tuple[Trecho, ...],
                larg: float, cor: Cor = (0, 0, 0), ancora: str = "sw",
                rotacao: float = 0.0) -> None:
        if not trechos:
            return
        recuo = {"center": larg / 2.0, "se": larg}.get(ancora, 0.0)
        r = math.radians(rotacao)
        self.atual.itens.append(Texto(
            x - recuo * math.cos(r), y - recuo * math.sin(r), trechos, larg, cor,
            rotacao))

    # ------------------------------------------------------------------- PDF
    def salvar(self, caminho: str) -> None:
        with open(caminho, "wb") as f:
            f.write(self.bytes())

    def bytes(self, titulo: str = "", autor: str = "") -> bytes:
        return _escrever_pdf(self.paginas, titulo, autor)


# --------------------------------------------------------------------------- #
#  Imagens do timbre
# --------------------------------------------------------------------------- #
def png(nome: str) -> bytes:
    return base64.b64decode(TIMBRE[nome])


def _imagem_pdf(dados: bytes) -> bytes:
    """PNG de paleta como imagem do PDF, sem recomprimir."""
    larg, alt, bits = struct.unpack(">IIB", dados[16:25])
    paleta, fluxo, i = b"", b"", 8
    while i < len(dados):
        tam, tipo = struct.unpack(">I4s", dados[i:i + 8])
        corpo = dados[i + 8:i + 8 + tam]
        if tipo == b"PLTE":
            paleta = corpo
        elif tipo == b"IDAT":
            fluxo += corpo
        i += 12 + tam
    return (f"<< /Type /XObject /Subtype /Image /Width {larg} /Height {alt} "
            f"/BitsPerComponent {bits} /ColorSpace [/Indexed /DeviceRGB "
            f"{len(paleta) // 3 - 1} <{paleta.hex()}>] /Filter /FlateDecode "
            f"/DecodeParms << /Predictor 15 /Colors 1 /BitsPerComponent {bits} "
            f"/Columns {larg} >> /Length {len(fluxo)} >>\nstream\n").encode(
                ) + fluxo + b"\nendstream"


# --------------------------------------------------------------------------- #
#  Escrita do PDF
# --------------------------------------------------------------------------- #
def _n(v: float) -> str:
    return f"{v * MM:.2f}"


def _cor(c: Cor, operador: str) -> str:
    return f"{c[0]:.3f} {c[1]:.3f} {c[2]:.3f} {operador}"


def _literal(texto: str, fonte: str) -> str:
    if fonte == SIMBOLO:
        texto = "".join(_CODIGO[c] for c in texto)
    return texto.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _pintura(preenche: Cor | None, contorno: Cor | None, espessura: float
             ) -> tuple[str, str]:
    """Operadores antes e depois do caminho."""
    antes = []
    if preenche is not None:
        antes.append(_cor(preenche, "rg"))
    if contorno is not None:
        antes.append(f"{_cor(contorno, 'RG')} {_n(espessura)} w")
    fim = ("B" if contorno is not None else "f") if preenche is not None else "S"
    return " ".join(antes), fim


def _operadores(item) -> str:
    if isinstance(item, Texto):
        co = math.cos(math.radians(item.rotacao))
        si = math.sin(math.radians(item.rotacao))
        corpo = " ".join(
            f"/F{t.fonte} {t.tamanho:.2f} Tf {_n(t.dy)} Ts "
            f"({_literal(t.texto, t.fonte)}) Tj" for t in item.trechos)
        return (f"BT {_cor(item.cor, 'rg')} {co:.5f} {si:.5f} {-si:.5f} {co:.5f} "
                f"{_n(item.x)} {_n(item.y)} Tm {corpo} 0 Ts ET")
    if isinstance(item, Linha):
        traco = " ".join(_n(v) for v in item.tracejado)
        (x0, y0), *resto = item.pontos
        return (f"{_cor(item.cor, 'RG')} {_n(item.espessura)} w [{traco}] 0 d "
                f"{_n(x0)} {_n(y0)} m "
                + " ".join(f"{_n(x)} {_n(y)} l" for x, y in resto) + " S")
    if isinstance(item, Area):
        antes, fim = _pintura(item.preenchimento, item.contorno, item.espessura)
        (x0, y0), *resto = item.pontos
        return (f"[] 0 d {antes} {_n(x0)} {_n(y0)} m "
                + " ".join(f"{_n(x)} {_n(y)} l" for x, y in resto) + f" h {fim}")
    if isinstance(item, Circulo):
        antes, fim = _pintura(item.preenchimento, item.contorno, item.espessura)
        x, y, r, k = item.x, item.y, item.raio, 0.5523 * item.raio
        curvas = ((x + r, y + k, x + k, y + r, x, y + r),
                  (x - k, y + r, x - r, y + k, x - r, y),
                  (x - r, y - k, x - k, y - r, x, y - r),
                  (x + k, y - r, x + r, y - k, x + r, y))
        return (f"[] 0 d {antes} {_n(x + r)} {_n(y)} m " + " ".join(
            " ".join(_n(v) for v in c) + " c" for c in curvas) + f" {fim}")
    return (f"q {_n(item.largura)} 0 0 {_n(item.altura)} {_n(item.x)} "
            f"{_n(item.y)} cm /I{item.nome} Do Q")


def _utf16(texto: str) -> str:
    return "<FEFF" + texto.encode("utf-16-be").hex() + ">"


def _escrever_pdf(paginas: Sequence[Folha], titulo: str, autor: str) -> bytes:
    objetos: list[bytes] = [b"", b""]       # 1 catálogo e 2 páginas, no fim

    def novo(corpo: bytes | str) -> int:
        objetos.append(corpo.encode() if isinstance(corpo, str) else corpo)
        return len(objetos)

    fontes = " ".join(
        f"/F{letra} " + str(novo(
            f"<< /Type /Font /Subtype /Type1 /BaseFont /{nome}"
            + ("" if letra == SIMBOLO else " /Encoding /WinAnsiEncoding")
            + " >>")) + " 0 R" for letra, nome in _PDF_FONTES.items())
    usadas = sorted({i.nome for p in paginas for i in p.itens
                     if isinstance(i, Imagem)})
    imagens = " ".join(f"/I{n} {novo(_imagem_pdf(png(n)))} 0 R" for n in usadas)
    recursos = novo(f"<< /Font << {fontes} >> /XObject << {imagens} >> >>")

    ids = []
    for p in paginas:
        fluxo = zlib.compress("\n".join(
            _operadores(i) for i in p.itens).encode("cp1252", "replace"))
        conteudo = novo(f"<< /Length {len(fluxo)} /Filter /FlateDecode >>\n"
                        "stream\n".encode() + fluxo + b"\nendstream")
        ids.append(novo(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {_n(p.largura)} "
            f"{_n(p.altura)}] /Resources {recursos} 0 R "
            f"/Contents {conteudo} 0 R >>"))
    objetos[1] = (f"<< /Type /Pages /Count {len(ids)} /Kids ["
                  + " ".join(f"{i} 0 R" for i in ids) + "] >>").encode()

    marcas = [(t, y, ids[n]) for n, p in enumerate(paginas) for t, y in p.marcas]
    indice = ""
    if marcas:
        raiz = len(objetos) + 1
        novo(f"<< /Type /Outlines /First {raiz + 1} 0 R "
             f"/Last {raiz + len(marcas)} 0 R /Count {len(marcas)} >>")
        for n, (texto, y, pagina) in enumerate(marcas, start=1):
            vizinhos = (f"/Prev {raiz + n - 1} 0 R " if n > 1 else "") + (
                f"/Next {raiz + n + 1} 0 R " if n < len(marcas) else "")
            novo(f"<< /Title {_utf16(texto)} /Parent {raiz} 0 R {vizinhos}"
                 f"/Dest [{pagina} 0 R /XYZ 0 {_n(y)} 0] >>")
        indice = f" /Outlines {raiz} 0 R /PageMode /UseOutlines"
    objetos[0] = f"<< /Type /Catalog /Pages 2 0 R{indice} >>".encode()
    info = novo(f"<< /Title {_utf16(titulo)} /Author {_utf16(autor)} "
                f"/Creator {_utf16('SAPATA-7')} >>")

    saida = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    inicios = []
    for numero, corpo in enumerate(objetos, start=1):
        inicios.append(len(saida))
        saida += f"{numero} 0 obj\n".encode() + corpo + b"\nendobj\n"
    xref = len(saida)
    saida += f"xref\n0 {len(objetos) + 1}\n0000000000 65535 f \n".encode()
    saida += b"".join(f"{d:010d} 00000 n \n".encode() for d in inicios)
    saida += (f"trailer\n<< /Size {len(objetos) + 1} /Root 1 0 R "
              f"/Info {info} 0 R >>\nstartxref\n{xref}\n%%EOF\n").encode()
    return bytes(saida)
