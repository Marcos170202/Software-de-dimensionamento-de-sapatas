"""
memorial_word.py
----------------
O memorial em Word (.docx), no timbre da Veiga: as mesmas medidas, fontes e
cores do termo de escopo do painel de projetos. Texto, tabelas e índices são do
próprio Word, para editar à vontade; as figuras são desenhos vetoriais.

O arquivo é um zip de XML escrito aqui mesmo, sem biblioteca extra.
"""
from __future__ import annotations

import io
import zipfile
from collections.abc import Sequence
from datetime import datetime
from xml.sax.saxutils import escape

from . import documento as doc
from .folhas import (
    ITALICO,
    MONO_NEGRITO,
    NEGRITO,
    Area,
    Circulo,
    Folhas,
    Linha,
    Texto,
    png,
)
from .indices import partes
from .memorial_figuras import FIGURAS

PETROLEO, OURO, CINZA = "255359", "B08D4A", "595959"
RESULTADO, VERDE = "B42020", "1A6B33"
UTIL = 9071                             # largura do texto [vigésimos de ponto]
EMU = 36000                             # por milímetro

_NS = " ".join(f'xmlns:{p}="{u}"' for p, u in {
    "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "pic": "http://schemas.openxmlformats.org/drawingml/2006/picture",
    "wp": "http://schemas.openxmlformats.org/drawingml/2006/"
          "wordprocessingDrawing",
    "wps": "http://schemas.microsoft.com/office/word/2010/wordprocessingShape",
    "wpg": "http://schemas.microsoft.com/office/word/2010/wordprocessingGroup",
    "mc": "http://schemas.openxmlformats.org/markup-compatibility/2006",
}.items())
_XML = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'


# --------------------------------------------------------------------------- #
#  Texto
# --------------------------------------------------------------------------- #
def _propriedades(negrito=False, italico=False, cor=None, tam=None, fonte=None,
                  marca=False, nivel=0) -> str:
    """Na ordem que o formato exige."""
    p = ""
    if fonte:
        p += "<w:rFonts " + " ".join(
            f'w:{x}="{fonte}"' for x in ("ascii", "hAnsi", "eastAsia", "cs")) + "/>"
    if negrito:
        p += "<w:b/><w:bCs/>"
    if italico:
        p += "<w:i/><w:iCs/>"
    if cor:
        p += f'<w:color w:val="{cor}"/>'
    if tam:
        p += f'<w:sz w:val="{tam}"/><w:szCs w:val="{tam}"/>'
    if marca:
        p += '<w:highlight w:val="yellow"/>'
    if nivel:
        p += ('<w:vertAlign w:val="'
              f'{"subscript" if nivel < 0 else "superscript"}"/>')
    return f"<w:rPr>{p}</w:rPr>" if p else ""


def _r(texto: str, nivel: int = 0, **fmt) -> str:
    return (f"<w:r>{_propriedades(nivel=nivel, **fmt)}"
            f'<w:t xml:space="preserve">{escape(texto)}</w:t></w:r>')


def _runs(texto: str, **fmt) -> str:
    """O texto com índices de verdade."""
    return "".join(_r(p.texto, p.nivel, **fmt) for p in partes(texto))


def _campos(pedacos: Sequence[str], **fmt) -> str:
    """Pedaço por preencher (`[Obra]`) sai marcado em amarelo."""
    return "".join(_r(p, marca=doc.vazio(p), **fmt) for p in pedacos)


def _campo(instrucao: str, valor: str = "1", **fmt) -> str:
    p = _propriedades(**fmt)
    return (f'<w:r>{p}<w:fldChar w:fldCharType="begin"/></w:r>'
            f'<w:r>{p}<w:instrText xml:space="preserve"> {instrucao} '
            "</w:instrText></w:r>"
            f'<w:r>{p}<w:fldChar w:fldCharType="separate"/></w:r>'
            f"<w:r>{p}<w:t>{valor}</w:t></w:r>"
            f'<w:r>{p}<w:fldChar w:fldCharType="end"/></w:r>')


_TAB = "<w:r><w:tab/></w:r>"


def _p(conteudo: str = "", estilo: str | None = None, lado: str | None = None,
       antes: int | None = None, depois: int | None = None,
       linha: int | None = None, primeira: int | None = None,
       esq: int | None = None, dir_: int | None = None, pend: int | None = None,
       junto: bool = False, inteiro: bool = False, folha_nova: bool = False,
       bordas: dict[str, tuple[str, int, int]] | None = None,
       fundo: str | None = None, tabs: Sequence[tuple[str, int, str]] = ()
       ) -> str:
    p = f'<w:pStyle w:val="{estilo}"/>' if estilo else ""
    p += "<w:keepNext/>" if junto else ""
    p += "<w:keepLines/>" if inteiro else ""
    p += "<w:pageBreakBefore/>" if folha_nova else ""
    if bordas:
        p += "<w:pBdr>" + "".join(
            f'<w:{b} w:val="single" w:sz="{bordas[b][1]}" w:space="{bordas[b][2]}" '
            f'w:color="{bordas[b][0]}"/>'
            for b in ("top", "left", "bottom", "right") if b in bordas) + "</w:pBdr>"
    if fundo:
        p += f'<w:shd w:val="clear" w:color="auto" w:fill="{fundo}"/>'
    if tabs:
        p += "<w:tabs>" + "".join(
            f'<w:tab w:val="{v}"' + (f' w:leader="{pt}"' if pt else "")
            + f' w:pos="{pos}"/>' for v, pos, pt in tabs) + "</w:tabs>"
    if (antes, depois, linha) != (None, None, None):
        p += "<w:spacing" + (f' w:before="{antes}"' if antes is not None else "") + (
            f' w:after="{depois}"' if depois is not None else "") + (
            f' w:line="{linha}" w:lineRule="auto"' if linha else "") + "/>"
    recuos = {"left": esq, "right": dir_, "hanging": pend, "firstLine": primeira}
    if any(v is not None for v in recuos.values()):
        p += "<w:ind" + "".join(f' w:{k}="{v}"' for k, v in recuos.items()
                                if v is not None) + "/>"
    if lado:
        p += f'<w:jc w:val="{lado}"/>'
    return f"<w:p>{'<w:pPr>' + p + '</w:pPr>' if p else ''}{conteudo}</w:p>"


# --------------------------------------------------------------------------- #
#  Imagens do timbre
# --------------------------------------------------------------------------- #
def _imagem(rid: str, larg: float, alt: float, n: int, nome: str,
            fundo: bool = False) -> str:
    cx, cy = round(larg * EMU), round(alt * EMU)
    grafico = (
        '<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/'
        'drawingml/2006/picture"><pic:pic><pic:nvPicPr>'
        f'<pic:cNvPr id="{n}" name="{nome}"/><pic:cNvPicPr/></pic:nvPicPr>'
        f'<pic:blipFill><a:blip r:embed="{rid}"/><a:stretch><a:fillRect/>'
        "</a:stretch></pic:blipFill><pic:spPr><a:xfrm>"
        f'<a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
        '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic>'
        "</a:graphicData></a:graphic>")
    comum = (f'<wp:docPr id="{n}" name="{nome}" descr="{nome}"/>'
             f"<wp:cNvGraphicFramePr/>{grafico}")
    if not fundo:
        return ('<w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" '
                f'distR="0"><wp:extent cx="{cx}" cy="{cy}"/>{comum}</wp:inline>'
                "</w:drawing></w:r>")
    meio = "<wp:align>center</wp:align>"
    return ('<w:r><w:drawing><wp:anchor distT="0" distB="0" distL="0" distR="0" '
            'simplePos="0" relativeHeight="1" behindDoc="1" locked="1" '
            'layoutInCell="1" allowOverlap="1"><wp:simplePos x="0" y="0"/>'
            f'<wp:positionH relativeFrom="page">{meio}</wp:positionH>'
            f'<wp:positionV relativeFrom="page">{meio}</wp:positionV>'
            f'<wp:extent cx="{cx}" cy="{cy}"/><wp:wrapNone/>{comum}</wp:anchor>'
            "</w:drawing></w:r>")


def _cabecalho() -> str:
    corpo = _p(
        _imagem("rIdBrasao", 15.3, 18.5, 1, "Brasão")
        + _imagem("rIdMarca", 105.8, 139.2, 2, "Marca-d'água".replace("'", "’"),
                  fundo=True)
        + _TAB + _r("VEIGA", negrito=True, cor=PETROLEO, tam=32, fonte="Georgia"),
        bordas={"bottom": (PETROLEO, 12, 8)}, tabs=[("right", UTIL, "")])
    corpo += _p(_r("PROJETOS ESTRUTURAIS", negrito=True, cor=OURO, tam=16,
                   fonte="Georgia"), lado="right", antes=0, depois=0)
    return f"{_XML}<w:hdr {_NS}>{corpo}</w:hdr>"


def _rodape(i: doc.Identificacao) -> str:
    fmt = {"cor": CINZA, "tam": 15}
    corpo = _p(_campos(doc.linha_do_rodape(i), **fmt) + _TAB + _r("Página ", **fmt)
               + _campo("PAGE", **fmt) + _r(" de ", **fmt)
               + _campo("NUMPAGES", **fmt),
               bordas={"top": (PETROLEO, 6, 4)}, tabs=[("right", UTIL, "")])
    return f"{_XML}<w:ftr {_NS}>{corpo}</w:ftr>"


# --------------------------------------------------------------------------- #
#  Figuras: os traços de `Folhas` como formas do Word
# --------------------------------------------------------------------------- #
def _hex(cor) -> str:
    return "".join(f"{round(min(max(c, 0), 1) * 255):02X}" for c in cor)


def _tinta(cor) -> str:
    return (f'<a:solidFill><a:srgbClr val="{_hex(cor)}"/></a:solidFill>'
            if cor is not None else "<a:noFill/>")


def _borda(cor, espessura: float, tracejado=()) -> str:
    if cor is None:
        return "<a:ln><a:noFill/></a:ln>"
    ponto = '<a:prstDash val="lgDashDot"/>' if tracejado else ""
    return f'<a:ln w="{max(round(espessura * EMU), 3175)}">{_tinta(cor)}{ponto}</a:ln>'


class _Grupo:
    def __init__(self, larg: float, alt: float) -> None:
        self.larg, self.alt = larg, alt
        self.formas: list[str] = []

    def _forma(self, x: float, y: float, w: float, h: float, geometria: str,
               pintura: str, texto: str = "", giro: float = 0) -> None:
        """x, y: canto superior esquerdo, a partir do alto da figura [mm]."""
        n = len(self.formas) + 1
        rot = f' rot="{round(-giro * 60000)}"' if giro else ""
        self.formas.append(
            f'<wps:wsp><wps:cNvPr id="{n}" name="Forma {n}"/>'
            + ('<wps:cNvSpPr txBox="1"/>' if texto else "<wps:cNvSpPr/>")
            + f"<wps:spPr><a:xfrm{rot}>"
            f'<a:off x="{round(x * EMU)}" y="{round(y * EMU)}"/>'
            f'<a:ext cx="{round(w * EMU)}" cy="{round(h * EMU)}"/></a:xfrm>'
            f"{geometria}{pintura}</wps:spPr>"
            + (f"<wps:txbx><w:txbxContent>{texto}</w:txbxContent></wps:txbx>"
               if texto else "")
            + '<wps:bodyPr wrap="none" lIns="0" tIns="0" rIns="0" bIns="0" '
              'anchor="t"><a:noAutofit/></wps:bodyPr></wps:wsp>')

    def caminho(self, pontos, fechado: bool, pintura: str) -> None:
        xs, ys = [p[0] for p in pontos], [self.alt - p[1] for p in pontos]
        x0, y0 = min(xs), min(ys)
        w, h = max(xs) - x0, max(ys) - y0
        passos = "".join(
            f'<a:{"moveTo" if i == 0 else "lnTo"}><a:pt x="{round((x - x0) * EMU)}" '
            f'y="{round((y - y0) * EMU)}"/></a:{"moveTo" if i == 0 else "lnTo"}>'
            for i, (x, y) in enumerate(zip(xs, ys)))
        geometria = (
            "<a:custGeom><a:avLst/><a:gdLst/><a:ahLst/><a:cxnLst/>"
            '<a:rect l="0" t="0" r="r" b="b"/><a:pathLst>'
            f'<a:path w="{round(w * EMU)}" h="{round(h * EMU)}">{passos}'
            f'{"<a:close/>" if fechado else ""}</a:path></a:pathLst></a:custGeom>')
        self._forma(x0, y0, w, h, geometria, pintura)

    def item(self, i) -> None:
        if isinstance(i, Linha):
            self.caminho(i.pontos, False, "<a:noFill/>"
                         + _borda(i.cor, i.espessura, i.tracejado))
        elif isinstance(i, Area):
            self.caminho(i.pontos, True, _tinta(i.preenchimento)
                         + _borda(i.contorno, i.espessura))
        elif isinstance(i, Circulo):
            self._forma(i.x - i.raio, self.alt - i.y - i.raio, 2 * i.raio,
                        2 * i.raio, '<a:prstGeom prst="ellipse"><a:avLst/>'
                        "</a:prstGeom>", _tinta(i.preenchimento)
                        + _borda(i.contorno, i.espessura))
        elif isinstance(i, Texto):
            self._escrever(i)

    def _escrever(self, i: Texto) -> None:
        corpo = max(t.tamanho for t in i.trechos)
        runs = "".join(_r(
            t.texto, 0 if abs(t.dy) < 1e-6 else (-1 if t.dy < 0 else 1),
            cor=_hex(i.cor), tam=round(corpo * 2),
            negrito=t.fonte in (NEGRITO, MONO_NEGRITO),
            italico=t.fonte == ITALICO) for t in i.trechos)
        # Folga à direita: outra fonte pode ser um pouco mais larga.
        w, h = i.largura + 1.0, corpo * 0.3528 * 1.2
        sobe = corpo * 0.3528 * 0.905               # da linha de base ao topo
        y = self.alt - i.y
        if i.rotacao:                               # só 90°, lido de baixo
            cx, cy = i.x - sobe + h / 2, y - w / 2
            x, y = cx - w / 2, cy - h / 2
        else:
            x, y = i.x, y - sobe
        self._forma(x, y, w, h, '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom>',
                    "<a:noFill/><a:ln><a:noFill/></a:ln>",
                    _p(runs, antes=0, depois=0, linha=240), i.rotacao)

    def xml(self, n: int, nome: str) -> str:
        cx, cy = round(self.larg * EMU), round(self.alt * EMU)
        caixa = (f'<a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/>'
                 f'<a:chOff x="0" y="0"/><a:chExt cx="{cx}" cy="{cy}"/>')
        return (
            '<w:r><mc:AlternateContent><mc:Choice Requires="wpg"><w:drawing>'
            '<wp:inline distT="0" distB="0" distL="0" distR="0">'
            f'<wp:extent cx="{cx}" cy="{cy}"/>'
            f'<wp:docPr id="{n}" name="{escape(nome)}" descr="{escape(nome)}"/>'
            '<wp:cNvGraphicFramePr/><a:graphic><a:graphicData uri="http://schemas.'
            'microsoft.com/office/word/2010/wordprocessingGroup"><wpg:wgp>'
            f"<wpg:cNvGrpSpPr/><wpg:grpSpPr><a:xfrm>{caixa}</a:xfrm></wpg:grpSpPr>"
            + "".join(self.formas) + "</wpg:wgp></a:graphicData></a:graphic>"
            "</wp:inline></w:drawing></mc:Choice><mc:Fallback/>"
            "</mc:AlternateContent></w:r>")


# --------------------------------------------------------------------------- #
#  Corpo
# --------------------------------------------------------------------------- #
class _Escritor:
    def __init__(self, documento: doc.Documento, res, modelo: dict,
                 sumario: bool, folha_nova: bool, paginas: dict[str, int]
                 ) -> None:
        self.d, self.res, self.modelo = documento, res, modelo
        self.folha_nova = folha_nova
        self.b: list[str] = []
        self.tabelas = self.figuras = 0
        self._abertura()
        if sumario:
            self._sumario(paginas)
        for n, (numero, c) in enumerate(documento.numerados(), start=1):
            self._capitulo(n, numero, c)
            if c.chave == "conclusao":
                self._assinatura()

    def _abertura(self) -> None:
        b = self.b
        b.append(_p(_r(doc.TITULO, negrito=True, cor=PETROLEO, tam=28),
                    lado="center", antes=120, depois=60))
        b.append(_p(_r(doc.SUBTITULO, negrito=True, tam=22), lado="center",
                    depois=60))
        b.append(_p(_r(doc.DESCRICAO, italico=True, tam=20), lado="center",
                    depois=240, bordas={"bottom": (PETROLEO, 8, 8)}))
        for rotulo, pedacos in doc.linhas_de_identificacao(self.d.identificacao):
            b.append(_p(_r(rotulo, negrito=True, tam=20) + _TAB
                        + _campos(pedacos, tam=20), depois=40,
                        tabs=[("left", 2552, "")], esq=2552, pend=2552))

    def _sumario(self, paginas: dict[str, int]) -> None:
        self.b.append(_p(_r("SUMÁRIO", negrito=True, cor=PETROLEO, tam=22),
                         lado="center", antes=360, depois=160, junto=True))
        for n, (numero, c) in enumerate(self.d.numerados(), start=1):
            self.b.append(_p(
                f'<w:hyperlink w:anchor="cap_{n}">'
                f"{_r(f'{numero}  {c.titulo}', tam=20)}</w:hyperlink>{_TAB}"
                + _campo(f"PAGEREF cap_{n} \\h", str(paginas.get(c.chave, "")),
                         tam=20), tabs=[("right", UTIL, "dot")], depois=60))

    def _capitulo(self, n: int, numero: str, c: doc.Capitulo) -> None:
        titulo = _r(f"{numero}  {c.titulo}".upper())
        self.b.append(_p(
            f'<w:bookmarkStart w:id="{n}" w:name="cap_{n}"/>{titulo}'
            f'<w:bookmarkEnd w:id="{n}"/>', estilo="Titulo1",
            folha_nova=self.folha_nova and n > 1))
        for bloco in c.blocos:
            getattr(self, "_" + type(bloco).__name__.lower())(bloco)

    def _subtitulo(self, x: doc.Subtitulo) -> None:
        self.b.append(_p(_runs(x.texto), estilo="Titulo2"))

    def _paragrafo(self, x: doc.Paragrafo) -> None:
        self.b.append(_p(_runs(x.texto), estilo="Corpo"))

    def _nota(self, x: doc.Nota) -> None:
        self.b.append(_p(_runs(x.texto, italico=True, cor=CINZA, tam=18),
                         lado="both", depois=140, linha=264))

    def _lista(self, x: doc.Lista) -> None:
        for item in x.itens:
            self.b.append(_p(_r("•", cor=OURO) + _TAB + _runs(item), lado="both",
                             esq=567, pend=283, depois=60, linha=276,
                             tabs=[("left", 567, "")]))
        self.b.append(_p(antes=0, depois=60, linha=120))

    def _aviso(self, x: doc.Aviso) -> None:
        borda = {"left": (OURO, 24, 8)}
        fmt = {"bordas": borda, "fundo": "FBF2DE", "esq": 227, "dir_": 113}
        self.b.append(_p(_r(x.titulo, negrito=True, tam=19), antes=120, depois=0,
                         junto=True, **fmt))
        self.b.append(_p(_runs(x.texto, tam=19), lado="both", depois=200,
                         linha=264, inteiro=True, **fmt))

    def _veredito(self, x: doc.Veredito) -> None:
        self.b.append(_p(_runs(x.texto, negrito=True,
                               cor=VERDE if x.ok else RESULTADO),
                         antes=80, depois=160))

    def _contas(self, x: doc.Contas) -> None:
        for i, c in enumerate(x.linhas):
            runs = "".join(_runs(p, tam=19) for p in c.partes())
            runs += _runs(c.resultado, negrito=True, cor=RESULTADO, tam=19)
            if c.comparacao:
                runs += _runs(" " + c.comparacao, tam=19)
            if c.ok is not None:
                runs += _r(" → " + doc.SITUACAO[c.ok], negrito=True, tam=19,
                           cor=VERDE if c.ok else RESULTADO)
            fim = i == len(x.linhas) - 1
            self.b.append(_p(
                runs, bordas={"left": ("999999", 18, 8)}, fundo="F4F5F3",
                esq=680, pend=453, antes=0, depois=200 if fim else 0, linha=300,
                junto=not fim, inteiro=True))

    def _legenda(self, texto: str, antes: int, depois: int, junto: bool) -> None:
        self.b.append(_p(_runs(texto, negrito=True, tam=18), lado="center",
                         antes=antes, depois=depois, junto=junto))

    def _tabela(self, t: doc.Tabela) -> None:
        self.tabelas += 1
        self._legenda(f"Tabela {self.tabelas} – {t.legenda}", 160, 60, junto=True)
        total = sum(t.larguras)
        escala = min(1.0, 160 / total) * UTIL / 160
        larguras = [round(w * escala) for w in t.larguras]

        def linha(celulas: Sequence[str], cab: bool, ultima: bool) -> str:
            saida = ""
            for j, (texto, w) in enumerate(zip(celulas, larguras)):
                texto = str(texto)
                cor = {doc.SITUACAO[True]: VERDE,
                       doc.SITUACAO[False]: RESULTADO}.get(texto)
                bordas = '<w:bottom w:val="single" w:sz="{}" w:space="0" ' \
                    'w:color="{}"/>'.format(*(
                        (6, PETROLEO) if cab else (10, PETROLEO) if ultima
                        else (4, "BFBFBF")))
                topo = (f'<w:top w:val="single" w:sz="10" w:space="0" '
                        f'w:color="{PETROLEO}"/>' if cab else "")
                fundo = ('<w:shd w:val="clear" w:color="auto" w:fill="ECEEED"/>'
                         if cab else "")
                saida += (
                    f'<w:tc><w:tcPr><w:tcW w:w="{w}" w:type="dxa"/>'
                    f"<w:tcBorders>{topo}{bordas}</w:tcBorders>{fundo}"
                    '<w:vAlign w:val="center"/></w:tcPr>'
                    + _p(_runs(texto, tam=18, negrito=cab, cor=cor), antes=30,
                         depois=30, junto=not ultima and len(t.linhas) < 16,
                         lado="left" if j in t.esquerda else "center")
                    + "</w:tc>")
            return ("<w:tr><w:trPr><w:cantSplit/>"
                    + ("<w:tblHeader/>" if cab else "")
                    + f"</w:trPr>{saida}</w:tr>")
        self.b.append(
            f'<w:tbl><w:tblPr><w:tblW w:w="{sum(larguras)}" w:type="dxa"/>'
            '<w:jc w:val="center"/><w:tblLayout w:type="fixed"/><w:tblCellMar>'
            '<w:left w:w="85" w:type="dxa"/><w:right w:w="85" w:type="dxa"/>'
            "</w:tblCellMar></w:tblPr><w:tblGrid>"
            + "".join(f'<w:gridCol w:w="{w}"/>' for w in larguras)
            + "</w:tblGrid>" + linha(t.cabecalho, True, False)
            + "".join(linha(x, False, i == len(t.linhas) - 1)
                      for i, x in enumerate(t.linhas)) + "</w:tbl>")
        self.b.append(_p(antes=0, depois=0, linha=240))

    def _figura(self, x: doc.Figura) -> None:
        self.figuras += 1
        folhas = Folhas((160.0, x.altura))
        folhas.retangulo(0, 0, 160, x.altura, None, (0.80, 0.82, 0.81), 0.15)
        FIGURAS[x.nome](folhas, 0, 0, 160, x.altura, self.res, self.modelo)
        grupo = _Grupo(160.0, x.altura)
        for item in folhas.atual.itens:
            grupo.item(item)
        self.b.append(_p(grupo.xml(100 + self.figuras, x.legenda), lado="center",
                         antes=120, depois=60, junto=True))
        self._legenda(f"Figura {self.figuras} – {x.legenda}", 0, 200, junto=False)

    def _assinatura(self) -> None:
        i = self.d.identificacao
        self.b.append(_p(
            _campos([i.cidade.strip() or "[Cidade]",
                     f", {doc.data_por_extenso(i.data)}."]),
            lado="right", antes=480, depois=900, junto=True))
        margem = {"esq": 2268, "dir_": 2268, "lado": "center"}
        self.b.append(_p(
            _campos([i.responsavel.strip() or "[Responsável técnico]"],
                    negrito=True), junto=True,
            bordas={"top": ("000000", 6, 4)}, **margem))
        self.b.append(_p(_campos(["CREA ", i.crea.strip() or "[CREA nº]"], tam=19),
                         **margem))

    def xml(self) -> str:
        return (
            f"{_XML}<w:document {_NS}><w:body>" + "".join(self.b)
            + '<w:sectPr><w:headerReference w:type="default" r:id="rIdCab"/>'
              '<w:footerReference w:type="default" r:id="rIdRod"/>'
              '<w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="2240" '
              'w:right="1134" w:bottom="1418" w:left="1701" w:header="567" '
              'w:footer="567" w:gutter="0"/></w:sectPr></w:body></w:document>')


def _estilo(ident: str, nome: str, ppr: str, rpr: str = "") -> str:
    return (f'<w:style w:type="paragraph" w:customStyle="0" w:styleId="{ident}">'
            f'<w:name w:val="{nome}"/><w:basedOn w:val="Normal"/>'
            f'<w:next w:val="Corpo"/><w:qFormat/><w:pPr>{ppr}</w:pPr>'
            f"<w:rPr>{rpr}</w:rPr></w:style>").replace(' w:customStyle="0"', "")


_ESTILOS = (
    f'{_XML}<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml'
    '/2006/main"><w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Arial" '
    'w:hAnsi="Arial" w:eastAsia="Arial" w:cs="Arial"/><w:sz w:val="21"/>'
    '<w:szCs w:val="21"/><w:lang w:val="pt-BR" w:eastAsia="pt-BR" '
    'w:bidi="ar-SA"/></w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:spacing '
    'w:after="0" w:line="240" w:lineRule="auto"/></w:pPr></w:pPrDefault>'
    '</w:docDefaults><w:style w:type="paragraph" w:default="1" '
    'w:styleId="Normal"><w:name w:val="Normal"/><w:qFormat/></w:style>'
    + _estilo("Corpo", "Body Text", '<w:spacing w:after="120" w:line="300" '
              'w:lineRule="auto"/><w:ind w:firstLine="709"/><w:jc w:val="both"/>')
    + _estilo("Titulo1", "heading 1", "<w:keepNext/><w:pBdr><w:bottom "
              f'w:val="single" w:sz="6" w:space="3" w:color="{OURO}"/></w:pBdr>'
              '<w:spacing w:before="360" w:after="160"/><w:outlineLvl w:val="0"/>',
              f'<w:b/><w:bCs/><w:color w:val="{PETROLEO}"/><w:sz w:val="24"/>'
              '<w:szCs w:val="24"/>')
    + _estilo("Titulo2", "heading 2", '<w:keepNext/><w:spacing w:before="160" '
              'w:after="80"/><w:outlineLvl w:val="1"/>', "<w:b/><w:bCs/>")
    + "</w:styles>")

_DOC = "application/vnd.openxmlformats-officedocument.wordprocessingml."
_META = ("http://schemas.openxmlformats.org/package/2006/relationships/metadata/"
         "core-properties")
_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/"


def _relacoes(*itens: tuple[str, str, str]) -> str:
    return (f'{_XML}<Relationships xmlns="http://schemas.openxmlformats.org/'
            'package/2006/relationships">' + "".join(
                f'<Relationship Id="{i}" Type="{t}" Target="{alvo}"/>'
                for i, t, alvo in itens) + "</Relationships>")


def gerar_docx(documento: doc.Documento, res, modelo: dict, sumario: bool = True,
               capitulo_em_folha_nova: bool = False,
               paginas: dict[str, int] | None = None) -> bytes:
    """O arquivo .docx. `paginas` traz os números do sumário; o Word os corrige
    ao atualizar os campos."""
    corpo = _Escritor(documento, res, modelo, sumario, capitulo_em_folha_nova,
                      paginas or {}).xml()
    i = documento.identificacao
    titulo = " – ".join(x for x in ("Memorial de cálculo", i.elemento, i.obra) if x)
    agora = f"{datetime.now().astimezone():%Y-%m-%dT%H:%M:%SZ}"
    tipos = {"/word/document.xml": _DOC + "document.main+xml",
             "/word/styles.xml": _DOC + "styles+xml",
             "/word/settings.xml": _DOC + "settings+xml",
             "/word/header1.xml": _DOC + "header+xml",
             "/word/footer1.xml": _DOC + "footer+xml",
             "/docProps/core.xml": "application/vnd.openxmlformats-package."
                                   "core-properties+xml"}
    arquivos: dict[str, str | bytes] = {
        "[Content_Types].xml":
            f'{_XML}<Types xmlns="http://schemas.openxmlformats.org/package/2006/'
            'content-types"><Default Extension="rels" ContentType="application/vnd.'
            'openxmlformats-package.relationships+xml"/><Default Extension="xml" '
            'ContentType="application/xml"/><Default Extension="png" '
            'ContentType="image/png"/>' + "".join(
                f'<Override PartName="{k}" ContentType="{v}"/>'
                for k, v in tipos.items()) + "</Types>",
        "_rels/.rels": _relacoes(
            ("rId1", _REL + "officeDocument", "word/document.xml"),
            ("rId2", _META, "docProps/core.xml")),
        "docProps/core.xml":
            f'{_XML}<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/'
            'package/2006/metadata/core-properties" xmlns:dc="http://purl.org/dc/'
            'elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" xmlns:xsi='
            '"http://www.w3.org/2001/XMLSchema-instance">'
            f"<dc:title>{escape(titulo)}</dc:title>"
            f"<dc:creator>{escape(i.responsavel)}</dc:creator>"
            "<dc:language>pt-BR</dc:language>"
            f'<dcterms:created xsi:type="dcterms:W3CDTF">{agora}</dcterms:created>'
            f'<dcterms:modified xsi:type="dcterms:W3CDTF">{agora}'
            "</dcterms:modified></cp:coreProperties>",
        "word/document.xml": corpo,
        "word/styles.xml": _ESTILOS,
        "word/settings.xml":
            f'{_XML}<w:settings {_NS}><w:defaultTabStop w:val="709"/>'
            '<w:characterSpacingControl w:val="doNotCompress"/><w:compat>'
            '<w:compatSetting w:name="compatibilityMode" w:uri="http://schemas.'
            'microsoft.com/office/word" w:val="15"/></w:compat></w:settings>',
        "word/header1.xml": _cabecalho(),
        "word/footer1.xml": _rodape(i),
        "word/_rels/document.xml.rels": _relacoes(
            ("rIdEst", _REL + "styles", "styles.xml"),
            ("rIdCfg", _REL + "settings", "settings.xml"),
            ("rIdCab", _REL + "header", "header1.xml"),
            ("rIdRod", _REL + "footer", "footer1.xml")),
        "word/_rels/header1.xml.rels": _relacoes(
            ("rIdBrasao", _REL + "image", "media/brasao.png"),
            ("rIdMarca", _REL + "image", "media/marca.png")),
        "word/media/brasao.png": png("brasao"),
        "word/media/marca.png": png("marca")}
    saida = io.BytesIO()
    with zipfile.ZipFile(saida, "w", zipfile.ZIP_DEFLATED) as z:
        for nome, conteudo in arquivos.items():
            z.writestr(nome, conteudo)
    return saida.getvalue()
