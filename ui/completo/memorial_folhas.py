"""
memorial_folhas.py
------------------
Diagrama o memorial em folhas A4 com o timbre da Veiga: cabeçalho com o brasão,
marca-d'água, rodapé com o responsável e a página. As folhas são as que a tela
mostra e as que o PDF leva.
"""
from __future__ import annotations

from collections.abc import Callable, Sequence

from calc_core.sapata_isolada import pranchas
from calc_core.sapata_isolada.pdf import A3_PAISAGEM

from . import documento as doc
from .folhas import (
    ITALICO,
    NEGRITO,
    NORMAL,
    SERIFA,
    Folhas,
    Linha,
    compor,
    compor_partes,
    largura,
)
from .indices import partes
from .memorial_figuras import FIGURAS

A4 = (210.0, 297.0)
ESQUERDA, DIREITA = 30.0, 190.0
TOPO, BASE = 297.0 - 37.0, 25.0
UTIL = DIREITA - ESQUERDA

PRETO = (0.0, 0.0, 0.0)
TEXTO = (0.11, 0.13, 0.13)
PETROLEO = (0.145, 0.325, 0.349)
OURO = (0.690, 0.553, 0.290)
CINZA = (0.35, 0.35, 0.35)
CLARO = (0.60, 0.60, 0.60)
RESULTADO = (0.706, 0.125, 0.125)
VERDE = (0.10, 0.42, 0.20)
FUNDO_CONTA = (0.957, 0.961, 0.953)
FUNDO_CABECALHO = (0.925, 0.933, 0.929)
FUNDO_AVISO = (0.984, 0.949, 0.871)
AMARELO = (1.0, 0.93, 0.35)

CORPO = 10.5
PT = 25.4 / 72.0


class _Palavra(tuple):
    """(trechos, largura): pedaço que não se divide na quebra de linha."""

    __slots__ = ()


def _palavras(texto: str, tamanho: float, fonte: str) -> list[_Palavra]:
    grupos: list[list[tuple[str, int]]] = [[]]
    for p in partes(texto):
        for i, pedaco in enumerate(p.texto.split(" ")):
            if i:
                grupos.append([])
            if pedaco:
                grupos[-1].append((pedaco, p.nivel))
    return [_Palavra(compor_partes(_trocar(g), tamanho, fonte))
            for g in grupos if g]


def _trocar(pedacos: list[tuple[str, int]]) -> list[tuple[str, int]]:
    return [(t.replace("ℓ", "l").replace("ØC", "Ø").replace("₀", "0"), v)
            for t, v in pedacos]


def _quebrar(palavras: Sequence[_Palavra], livre: float, espaco: float,
             recuo: float = 0.0) -> list[list[_Palavra]]:
    linhas: list[list[_Palavra]] = [[]]
    x = recuo
    for p in palavras:
        if linhas[-1] and x + p[1] > livre + 1e-6:
            linhas.append([])
            x = 0.0
        linhas[-1].append(p)
        x += p[1] + espaco
    return linhas


class Diagramador:
    """Põe os blocos do documento nas folhas, de cima para baixo."""

    def __init__(self, documento: doc.Documento, res, modelo: dict,
                 sumario: bool = True, capitulo_em_folha_nova: bool = False,
                 paginas: dict[str, int] | None = None) -> None:
        self.d, self.res, self.modelo = documento, res, modelo
        self.folha_nova = capitulo_em_folha_nova
        self.paginas_conhecidas = paginas or {}
        self.paginas: dict[str, int] = {}
        self.tabelas = self.figuras = 0
        self.f = Folhas(A4)
        self._timbre()
        self._abertura()
        if sumario:
            self._sumario()
        for numero, capitulo in documento.numerados():
            self._capitulo(numero, capitulo)
            if capitulo.chave == "conclusao":
                self._assinatura()

    # -------------------------------------------------------------- folhas
    def _timbre(self) -> None:
        f = self.f
        f.imagem("marca", (210 - 105.8) / 2, (297 - 139.2) / 2, 105.8, 139.2)
        f.imagem("brasao", ESQUERDA, 297 - 10 - 18.5, 15.3, 18.5)
        f.texto(DIREITA, 297 - 21, "VEIGA", 17, PETROLEO, ancora="se",
                fonte=SERIFA)
        f.texto(DIREITA, 297 - 26, "PROJETOS ESTRUTURAIS", 8, OURO, ancora="se",
                fonte=SERIFA)
        f.linha(ESQUERDA, 297 - 30.5, DIREITA, 297 - 30.5, 0.5, PETROLEO)
        self.y = TOPO
        self.vazia = True

    def _nova(self) -> None:
        self.f.nova_pagina(A4)
        self._timbre()

    def _caber(self, altura: float) -> None:
        if self.y - altura < BASE and not self.vazia:
            self._nova()

    def _descer(self, altura: float) -> None:
        self.y -= altura
        self.vazia = False

    def rodapes(self, total: int) -> None:
        """Escritos no fim, quando se sabe o número de folhas."""
        guardada = self.f.atual
        for i, folha in enumerate(self.f.paginas, start=1):
            if folha.largura != A4[0]:
                continue
            self.f.atual = folha
            self.f.linha(ESQUERDA, 18, DIREITA, 18, 0.25, PETROLEO)
            self._pedacos(ESQUERDA, 14, doc.linha_do_rodape(self.d.identificacao),
                          7.5, CINZA)
            self.f.texto(DIREITA, 14, f"Página {i} de {total}", 7.5, CINZA,
                         ancora="se")
        self.f.atual = guardada

    # -------------------------------------------------------------- textos
    def _pedacos(self, x: float, y: float, pedacos: Sequence[str],
                 tamanho: float, cor, fonte: str = NORMAL) -> None:
        """Texto corrido em que o campo por preencher sai com fundo amarelo."""
        for p in pedacos:
            trechos, larg = compor(p, tamanho, fonte)
            if doc.vazio(p):
                self.f.retangulo(x - 0.3, y - 0.22 * tamanho * PT, larg + 0.6,
                                 1.05 * tamanho * PT, AMARELO, None)
            self.f.trechos(x, y, trechos, larg, cor)
            x += larg

    def _texto(self, texto: str, tamanho: float = CORPO, fonte: str = NORMAL,
               cor=TEXTO, x: float = ESQUERDA, livre: float = UTIL,
               recuo: float = 0.0, justificar: bool = True,
               entrelinha: float = 1.32, fundo=None) -> int:
        """Parágrafo quebrado na largura livre; devolve o número de linhas."""
        espaco = largura(" ", tamanho, fonte)
        linhas = _quebrar(_palavras(texto, tamanho, fonte), livre, espaco, recuo)
        passo = tamanho * PT * entrelinha
        for i, linha in enumerate(linhas):
            # Nunca uma linha só no pé ou no alto da folha.
            self._caber(passo * (2 if i in (0, len(linhas) - 2) else 1)
                        if len(linhas) > 1 else passo)
            if fundo:
                fundo(passo)
            ocupado = sum(p[1] for p in linha)
            inicio = recuo if i == 0 else 0.0
            vao = espaco
            if justificar and i < len(linhas) - 1 and len(linha) > 1:
                vao = min((livre - inicio - ocupado) / (len(linha) - 1),
                          4 * espaco)
            xi = x + inicio
            base = self.y - passo + tamanho * PT * 0.34
            for trechos, larg in linha:
                self.f.trechos(xi, base, trechos, larg, cor)
                xi += larg + vao
            self._descer(passo)
        return len(linhas)

    # ------------------------------------------------------------ abertura
    def _abertura(self) -> None:
        f = self.f
        meio = (ESQUERDA + DIREITA) / 2
        f.texto(meio, self.y - 7, doc.TITULO, 15, PETROLEO, negrito=True,
                ancora="center")
        f.texto(meio, self.y - 14, doc.SUBTITULO, 11, TEXTO, negrito=True,
                ancora="center")
        f.texto(meio, self.y - 19.5, doc.DESCRICAO, 10, CINZA, ancora="center",
                fonte=ITALICO)
        f.linha(ESQUERDA, self.y - 24, DIREITA, self.y - 24, 0.35, PETROLEO)
        self._descer(31)
        for rotulo, pedacos in doc.linhas_de_identificacao(self.d.identificacao):
            f.texto(ESQUERDA, self.y, rotulo, 10, TEXTO, negrito=True)
            self._pedacos(ESQUERDA + 45, self.y, pedacos, 10, TEXTO)
            self._descer(5.6)
        self._descer(3)

    def _sumario(self) -> None:
        f = self.f
        self._descer(3)
        f.texto((ESQUERDA + DIREITA) / 2, self.y - 3, "SUMÁRIO", 11, PETROLEO,
                negrito=True, ancora="center")
        self._descer(9)
        for numero, c in self.d.numerados():
            f.texto(ESQUERDA, self.y, f"{numero}  {c.titulo}", 10, TEXTO)
            inicio = ESQUERDA + compor(f"{numero}  {c.titulo}", 10)[1] + 2
            pagina = str(self.paginas_conhecidas.get(c.chave, ""))
            fim = DIREITA - largura(pagina or "00", 10, NORMAL) - 1.5
            ponto = largura(".", 10, NORMAL) * 1.6
            quantos = int((fim - inicio) / ponto)
            for k in range(quantos):
                f.texto(fim - (k + 1) * ponto, self.y, ".", 10, CLARO)
            f.texto(DIREITA, self.y, pagina, 10, TEXTO, ancora="se")
            self._descer(5.4)
        self._descer(3)

    # ----------------------------------------------------------- capítulos
    def _capitulo(self, numero: str, c: doc.Capitulo) -> None:
        if self.folha_nova and not self.vazia:
            self._nova()
        self._caber(34)
        if not self.vazia:
            self._descer(5)
        self.paginas[c.chave] = len(self.f.paginas)
        self.f.atual.marcas.append((f"{numero}  {c.titulo}", self.y))
        self.f.texto(ESQUERDA, self.y - 5, f"{numero}  {c.titulo}".upper(), 12,
                     PETROLEO, negrito=True)
        self.f.linha(ESQUERDA, self.y - 7.2, DIREITA, self.y - 7.2, 0.2, OURO)
        self._descer(11)
        for i, bloco in enumerate(c.blocos):
            seguinte = c.blocos[i + 1] if i + 1 < len(c.blocos) else None
            _DESENHO[type(bloco)](self, bloco, seguinte)

    def _subtitulo(self, b: doc.Subtitulo, _seguinte) -> None:
        self._caber(24)
        self._descer(1.5)
        self._texto(b.texto, fonte=NEGRITO, cor=PRETO, justificar=False)
        self._descer(1.2)

    def _paragrafo(self, b: doc.Paragrafo, _seguinte) -> None:
        self._texto(b.texto, recuo=12.5)
        self._descer(2.2)

    def _nota(self, b: doc.Nota, _seguinte) -> None:
        self._texto(b.texto, 9, ITALICO, CINZA)
        self._descer(2.6)

    def _lista(self, b: doc.Lista, _seguinte) -> None:
        for item in b.itens:
            self._caber(2 * CORPO * PT * 1.32)
            self.f.texto(ESQUERDA + 5, self.y - CORPO * PT * 0.98, "•", CORPO, OURO)
            self._texto(item, x=ESQUERDA + 9, livre=UTIL - 9)
            self._descer(0.8)
        self._descer(1.6)

    def _aviso(self, b: doc.Aviso, _seguinte) -> None:
        def faixa(passo: float) -> None:
            self.f.retangulo(ESQUERDA, self.y - passo, UTIL, passo + 0.05,
                             FUNDO_AVISO, None)
            self.f.retangulo(ESQUERDA, self.y - passo, 1.0, passo + 0.05, OURO,
                             None)
        self._caber(30)
        faixa(2)
        self._descer(2)
        self._texto(b.titulo, 9.5, NEGRITO, x=ESQUERDA + 5, livre=UTIL - 9,
                    justificar=False, fundo=faixa)
        self._texto(b.texto, 9.5, x=ESQUERDA + 5, livre=UTIL - 9, fundo=faixa)
        faixa(2)
        self._descer(5)

    def _veredito(self, b: doc.Veredito, _seguinte) -> None:
        cor = VERDE if b.ok else RESULTADO
        self._caber(10)
        self._descer(0.6)
        self._texto(b.texto, fonte=NEGRITO, cor=cor, justificar=False)
        self._descer(2.4)

    # ------------------------------------------------------------- contas
    def _contas(self, b: doc.Contas, _seguinte) -> None:
        tamanho, passo = 9.5, 5.0
        margem = ESQUERDA + 5

        def faixa(altura: float) -> None:
            self.f.retangulo(ESQUERDA, self.y - altura, UTIL, altura + 0.05,
                             FUNDO_CONTA, None)
            self.f.retangulo(ESQUERDA, self.y - altura, 0.8, altura + 0.05,
                             CLARO, None)
        self._caber(3 + passo * min(2, len(b.linhas)))
        faixa(1.5)
        self._descer(1.5)
        for c in b.linhas:
            pedacos = [(p, NORMAL, TEXTO) for p in c.partes()]
            pedacos.append((c.resultado, NEGRITO, RESULTADO))
            if c.comparacao:
                pedacos.append((" " + c.comparacao, NORMAL, TEXTO))
            if c.ok is not None:
                pedacos.append((" → " + doc.SITUACAO[c.ok], NEGRITO,
                                VERDE if c.ok else RESULTADO))
            linhas: list[list] = [[]]
            x = 0.0
            for texto, fonte, cor in pedacos:
                trechos, larg = compor(texto, tamanho, fonte)
                if linhas[-1] and x + larg > UTIL - 8:
                    linhas.append([])
                    x = 8.0
                linhas[-1].append((x, trechos, larg, cor))
                x += larg
            self._caber(passo * len(linhas))
            for linha in linhas:
                faixa(passo)
                for x, trechos, larg, cor in linha:
                    self.f.trechos(margem + x, self.y - passo + 1.6, trechos, larg,
                                   cor)
                self._descer(passo)
        faixa(1.5)
        self._descer(4.5)

    # ------------------------------------------------------------- tabelas
    def _tabela(self, b: doc.Tabela, _seguinte) -> None:
        tamanho, passo, folga = 9.0, 4.1, 1.5
        total = sum(b.larguras)
        larg_mm = min(UTIL, total * 1.0) if total <= UTIL else UTIL
        colunas = [w / total * larg_mm for w in b.larguras]
        x0 = ESQUERDA + (UTIL - larg_mm) / 2

        def compor_linha(celulas, fonte):
            espaco = largura(" ", tamanho, fonte)
            return [_quebrar(_palavras(str(c), tamanho, fonte), w - 3, espaco)
                    for c, w in zip(celulas, colunas)]

        def escrever(linha, celulas, cor=TEXTO) -> None:
            altura = passo * max(map(len, linha)) + folga
            x = x0
            for j, (texto, w) in enumerate(zip(linha, colunas)):
                espaco = largura(" ", tamanho, NORMAL)
                topo = (altura - passo * len(texto)) / 2
                situacao = str(celulas[j]) in doc.SITUACAO.values()
                tinta = cor if not situacao else (
                    VERDE if celulas[j] == doc.SITUACAO[True] else RESULTADO)
                for i, palavras in enumerate(texto):
                    ocupado = sum(p[1] for p in palavras) + espaco * max(
                        len(palavras) - 1, 0)
                    xi = x + (1.5 if j in b.esquerda else (w - ocupado) / 2)
                    for trechos, larg in palavras:
                        self.f.trechos(xi, self.y - topo - passo * (i + 1) + 1.05,
                                       trechos, larg, tinta)
                        xi += larg + espaco
                x += w
            self._descer(altura)

        cabecalho = compor_linha(b.cabecalho, NEGRITO)
        alto_cab = passo * max(map(len, cabecalho)) + folga

        def abrir(continua: bool = False) -> None:
            self.f.texto((ESQUERDA + DIREITA) / 2, self.y - 3.2,
                         f"Tabela {self.tabelas} – {b.legenda}"
                         + (" (continuação)" if continua else ""), 9, TEXTO,
                         negrito=True, ancora="center")
            self._descer(5)
            self.f.retangulo(x0, self.y - alto_cab, larg_mm, alto_cab,
                             FUNDO_CABECALHO, None)
            self.f.linha(x0, self.y, x0 + larg_mm, self.y, 0.4, PETROLEO)
            escrever(cabecalho, b.cabecalho, PRETO)
            self.f.linha(x0, self.y, x0 + larg_mm, self.y, 0.25, PETROLEO)

        linhas = [compor_linha(x, NORMAL) for x in b.linhas]
        alturas = [passo * max(map(len, x)) + folga for x in linhas]
        inteira = 5 + alto_cab + sum(alturas)
        # Tabela curta não se parte; a longa leva ao menos três linhas.
        self._caber(inteira if inteira < 80 else 5 + alto_cab + sum(alturas[:3]))
        self.tabelas += 1
        self._descer(1)
        abrir()
        for i, (linha, celulas) in enumerate(zip(linhas, b.linhas)):
            if self.y - alturas[i] < BASE:
                self.f.linha(x0, self.y, x0 + larg_mm, self.y, 0.4, PETROLEO)
                self._nova()
                abrir(continua=True)
            escrever(linha, celulas)
            if i < len(linhas) - 1:
                self.f.linha(x0, self.y, x0 + larg_mm, self.y, 0.1, CLARO)
        self.f.linha(x0, self.y, x0 + larg_mm, self.y, 0.4, PETROLEO)
        self._descer(5)

    # ------------------------------------------------------------- figuras
    def _figura(self, b: doc.Figura, _seguinte) -> None:
        self._caber(b.altura + 9)
        self.figuras += 1
        self.f.retangulo(ESQUERDA, self.y - b.altura, UTIL, b.altura, None,
                         (0.80, 0.82, 0.81), 0.15)
        FIGURAS[b.nome](self.f, ESQUERDA, self.y - b.altura, UTIL, b.altura,
                        self.res, self.modelo)
        self._descer(b.altura + 4)
        self.f.texto((ESQUERDA + DIREITA) / 2, self.y,
                     f"Figura {self.figuras} – {b.legenda}", 9, TEXTO,
                     negrito=True, ancora="center")
        self._descer(5)

    # ---------------------------------------------------------- assinatura
    def _assinatura(self) -> None:
        i = self.d.identificacao
        self._caber(42)
        self._descer(8)
        cidade = i.cidade.strip() or "[Cidade]"
        pedacos = [cidade, f", {doc.data_por_extenso(i.data)}."]
        larg = sum(compor(p, CORPO)[1] for p in pedacos)
        self._pedacos(DIREITA - larg, self.y, pedacos, CORPO, TEXTO)
        self._descer(20)
        meio = (ESQUERDA + DIREITA) / 2
        self.f.linha(meio - 40, self.y, meio + 40, self.y, 0.25, PRETO)
        nome = i.responsavel.strip() or "[Responsável técnico]"
        for pedacos, tam, fonte in (([nome], 10.5, NEGRITO),
                                    (["CREA ", i.crea.strip() or "[CREA nº]"],
                                     9.5, NORMAL)):
            self._descer(5)
            larg = sum(compor(p, tam, fonte)[1] for p in pedacos)
            self._pedacos(meio - larg / 2, self.y, pedacos, tam, TEXTO, fonte)
        self._descer(6)


_DESENHO: dict[type, Callable] = {
    doc.Subtitulo: Diagramador._subtitulo, doc.Paragrafo: Diagramador._paragrafo,
    doc.Nota: Diagramador._nota, doc.Lista: Diagramador._lista,
    doc.Aviso: Diagramador._aviso, doc.Veredito: Diagramador._veredito,
    doc.Contas: Diagramador._contas, doc.Tabela: Diagramador._tabela,
    doc.Figura: Diagramador._figura}


def diagramar(documento: doc.Documento, sapata, res, modelo: dict,
              sumario: bool = True, capitulo_em_folha_nova: bool = False,
              com_pranchas: bool = False) -> tuple[Folhas, dict[str, int]]:
    """As folhas prontas e a página de cada capítulo. Com sumário são duas passadas: a primeira descobre em
    que página cada capítulo cai."""
    d = Diagramador(documento, res, modelo, sumario, capitulo_em_folha_nova)
    if sumario:
        d = Diagramador(documento, res, modelo, sumario, capitulo_em_folha_nova,
                        d.paginas)
    n_a4 = len(d.f.paginas)
    if com_pranchas:
        _pranchas(d.f, documento, sapata, res, modelo)
    d.rodapes(n_a4)
    return d.f, d.paginas


PE_DO_NUCLEO = 0.12      # o que `prancha_armacao` desenha sempre [m]


def _pe_do_projeto(f: Folhas, pe: float | None) -> None:
    """Troca o pé dos arranques da prancha pelo do projeto, virado para fora
    como nos outros desenhos."""
    for i, item in enumerate(f.atual.itens):
        if (isinstance(item, Linha) and item.cor == pranchas.ACO
                and len(item.pontos) == 3):
            topo, dobra, ponta = item.pontos
            x = dobra[0] - (ponta[0] - dobra[0]) * (pe or 0.0) / PE_DO_NUCLEO
            f.atual.itens[i] = item._replace(pontos=(
                (topo, dobra, (x, ponta[1])) if pe else (topo, dobra)))


def _pranchas(f: Folhas, documento: doc.Documento, sapata, res,
              modelo: dict) -> None:
    """As pranchas A3 do núcleo, depois do texto."""
    i = documento.identificacao
    obra = i.obra.strip() or "Obra sem identificação"
    quem = i.responsavel.strip() or "—"
    try:
        campo = pranchas.campo_momentos(sapata, res, nx=45, ny=45)
    except Exception:   # noqa: BLE001 — mesma tolerância do núcleo
        campo = None
    if campo is not None and len(campo.x) < 2:
        campo = None
    # A primeira prancha do núcleo desenha na folha aberta; as outras abrem a sua.
    f.nova_pagina(A3_PAISAGEM)
    desenhos = [
        ("Prancha de fôrmas", lambda n: pranchas.prancha_formas(
            f, res, modelo, obra, quem, n))]
    if res.armaduras:       # sem equilíbrio, o núcleo não calcula armadura
        desenhos.append(("Prancha de armação", lambda n: pranchas.prancha_armacao(
            f, res, modelo, obra, quem, n)))
    if res.armaduras and campo:
        desenhos.append(("Prancha de momentos", lambda n: (
            pranchas.prancha_momentos(f, res, campo, obra, quem, n))))
    desenhos.append(("Prancha do perfil", lambda n: pranchas.prancha_perfil(
        f, res, modelo, obra, quem, n)))
    for k, (nome, desenhar) in enumerate(desenhos, start=1):
        desenhar(f"{k}/{len(desenhos)}")
        if nome == "Prancha de armação":
            _pe_do_projeto(f, modelo.get("pe_arranque"))
        f.atual.marcas.append((nome, A3_PAISAGEM[1]))
