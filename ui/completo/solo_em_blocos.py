"""
solo_em_blocos.py
-----------------
O que a página "Solo em blocos" mostra e em que ordem, igual na versão de mesa e
na do navegador. Não calcula: as tensões, o afundamento, a ampliação e os quadros
da animação vêm de `calc_core.sapata_isolada.solo_blocos`.

Os textos de `TEXTOS` são os do ruleset (REQ-UI-BLOCOS-02), palavra por palavra.
"""
from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from typing import NamedTuple

from calc_core.sapata_isolada.sapata import ResultadoSapata, Sapata
from calc_core.sapata_isolada.solo_blocos import (
    SEM_ACRESCIMO_ATE,
    SEM_CARGA_LIQUIDA,
    AnaliseBlocos,
    CampoCombinacao,
    fator_de_desenho,
    quadro,
)

from .cena_blocos import CenaBlocos, Cotas, Quadro3D
from .texto_numeros import combinacao, decimais, n, u

TITULO = "Solo em blocos"
TEXTOS = {
    "abre_gaveta": "Tabela e explicação",
    "linha_fixa": "Informativo: não verifica a camada. Boussinesq, não normativo, "
                  "em solo homogêneo.",
    "deformacao_curta": "Deformação ampliada {F} vezes, só desenho.",
    "dois_metodos": "Tronco 2V:1H e cores de Boussinesq: dois métodos, nenhum "
                    "normativo.",
    "cinza": "Cinza: menos tensão que antes da obra.",
    "acima_da_escala": "Acima de {v} kPa a cor não muda mais. O maior bloco tem {m} "
                       "kPa.",
    "sem_acrescimo": "sem acréscimo",
    "envoltoria": "Maior acréscimo de cada bloco entre {n} combinações. Os valores "
                  "não ocorrem juntos.",
    "fora": "Fora da envoltória: {combinacao} ({motivo}).",
    "governa_descolada": "{combinacao} governa com só {p} % da base encostada no "
                         "solo.",
    "em_calculo": "Calculando: {feitas} de {total} combinações.",
    "recusada": "{combinacao}: {motivo}. Sem tensões para mostrar.",
    "topo": "Maior acréscimo no topo da camada.",
    "perfil_em_corte": "Pressão média de serviço, sem excentricidade. Para ver cada "
                       "combinação, abra Solo em blocos.",
    "indo_para": "Indo para {combinacao}",
    "espalhamento_titulo": "Espalhamento da carga: {combinacao}",
    "na_base": "Na base: {a} × {b} m, {q} kPa em média, carga líquida de {F} kN.",
    "no_fundo": "A {z} m da base: {a} × {b} m, {q} kPa em média, carga líquida de "
                "{F} kN.",
    "bulbo_legenda": "100 % = {q} kPa, pressão líquida média da combinação.",
    "nivel_do_bulbo": "{p} %",
    "cota_a": "a = {a} m",
    "cota_b": "b = {b} m",
    "cota_camada": "{camada}: {e} m",
    "cota_trecho": "{camada}: trecho de {e} m",
    "cota_profundidade": "{D} m abaixo da base",
    "tensoes": "Valores informativos: não dizem se a camada resiste. A tensão "
               "admissível é verificada só na base da sapata.",
    "metodo": "Cálculo de Boussinesq, não normativo, com pressão plana e solo "
              "homogêneo: a diferença de rigidez entre as camadas não muda as "
              "tensões.",
    "alivio": "Já descontado o alívio da escavação, {q} kPa.",
    "explica_carga_liquida": "Carga líquida é a carga na base, com o peso próprio, "
                             "menos o alívio da escavação em toda a base.",
    "explica_tronco": "O tronco 2V:1H supõe que a carga se abre 1 m para cada lado a "
                      "cada 2 m de profundidade, com a mesma tensão em toda a área. "
                      "A área cresce, a tensão cai e a carga é a mesma. É uma "
                      "média: não mostra a excentricidade nem as camadas. Com carga "
                      "centrada, perto da base, fica até 37 % abaixo da tensão de "
                      "Boussinesq sob o centro. A NBR 6122:2022 não prescreve "
                      "método de espraiamento.",
    "explica_bulbo": "Cada curva do bulbo une os pontos com a mesma parte da pressão "
                     "líquida média: 80, 50, 20 e 10 %. Curva que chega à borda do "
                     "desenho continua fora dele.",
    "explica_descida": "A descida mostra a profundidade, não o tempo.",
    "explica_cotas": "As cotas são da posição sem deformação.",
    "deformacao": "Deformação ilustrativa, ampliada {F} vezes. O recalque calculado "
                  "está na análise de recalques.",
    "fora_da_base": "Fora da sapata, o solo costuma afundar mais do que o desenho "
                    "mostra.",
    "sapata": "A sapata desce pelo plano médio do solo sob ela.",
}
ESPALHAR = (("Nenhum", ""), ("Bulbo", "bulbo"), ("Tronco 2V:1H", "tronco"))
ANIMAR = (("Combinações", "combinacoes"), ("Espalhamento da carga", "espalhamento"))
NOME_ENVOLTORIA = "Envoltória"
ENVOLTORIA = -1
GRANDEZAS = (("Acréscimo Δσ_z", "dsigma"), ("Antes da obra σ'_v0", "sigma_v0"),
             ("Depois da obra σ'_v", "sigma_v"))
NA_BARRA = {"dsigma": "Δσ_z [kPa]", "sigma_v0": "σ'_v0 [kPa]",
            "sigma_v": "σ'_v [kPa]"}
PROFUNDIDADES = (("2B", 2), ("3B", 3), ("4B", 4))
COLUNAS = ("Camada", "Profundidade do topo [m]", "σ'_v0 [kPa]", "Maior Δσ_z [kPa]",
           "σ'_v [kPa]", "Onde (x; y) [m]", "Combinação")
BASE_NA_ESCALA = 2 / 3
"""Só combinação com esta parte da base comprimida, e com algum acréscimo, dá a
escala de cores."""
ESCOLHA = "Escolha uma combinação para ver o espalhamento."
TOQUE = "Toque num bloco para ler as tensões dele."
MOVE, PARADA = 1.6, 1.4
"""Segundos de cada passagem da animação e da pausa em cada combinação."""
DESCIDA = 6.0
"""Segundos do espalhamento, da base ao fundo."""


class Instante(NamedTuple):
    """`de` None: a combinação `para` está sendo carregada."""

    de: int | None
    para: int
    t: float


class Descida(NamedTuple):
    """O espalhamento da combinação `qual`, com a frente a `z` m da base."""

    qual: int
    z: float


class Escolhas(NamedTuple):
    """O que está marcado na coluna de opções."""

    grandeza: str = "dsigma"
    deformar: bool = True
    espalhar: str = ""
    cotas: bool = True
    animar: str = "combinacoes"


PADRAO = Escolhas()


class Tela(NamedTuple):
    """Os textos que acompanham o desenho, cada um no seu lugar."""

    titulo: str
    linha: str
    leitura: str
    avisos: list[str]
    sobre: list[str]
    camadas: list[tuple[str, ...]]


Mostrado = int | Instante | Descida


def duracao(ordem: Sequence[int]) -> float:
    return len(ordem) * (MOVE + PARADA)


def no_instante(ordem: Sequence[int], segundos: float) -> Instante:
    """Carrega a primeira, para, passa para a seguinte, para..."""
    i = min(int(segundos / (MOVE + PARADA)), len(ordem) - 1)
    t = min((segundos - i * (MOVE + PARADA)) / MOVE, 1.0)
    return Instante(ordem[i - 1] if i else None, ordem[i], max(t, 0.0))


def _parada(qual: Mostrado) -> Mostrado:
    """O instante parado numa combinação é a própria combinação."""
    if isinstance(qual, Instante):
        if qual.t == 1.0:
            return qual.para
        if qual.t == 0.0 and qual.de is not None:
            return qual.de
    return qual


def _teto(valor: float) -> float:
    """Fim da escala de cores: um número redondo, divisível por quatro marcas."""
    if valor <= 0:
        return 4.0
    p = 10 ** math.floor(math.log10(valor))
    return next(k * p for k in (1, 1.2, 1.6, 2, 2.4, 3.2, 4, 6, 8, 10)
                if k * p >= valor * (1 - 1e-9))


class SoloEmBlocos:
    """Uma sapata calculada, numa profundidade, com todas as combinações."""

    def __init__(self, sapata: Sapata, res: ResultadoSapata, vezes_b: int = 2,
                 progresso: Callable[[int, int], None] | None = None) -> None:
        self.a, self.b = res.a, res.b
        b = min(res.a, res.b)
        self.analise = AnaliseBlocos(sapata, res, vezes_b * b)
        a = self.analise
        self.nomes = [combinacao(c.nome) for c in a.cargas]
        self.sem_malha = a.motivo_sem_malha
        self.sem_deformacao = a.motivo_sem_deformacao
        self.campos: list[CampoCombinacao] = []
        self.envoltoria = None
        self._acima: dict[tuple[int, str], str] = {}
        self.fator, self.escalas = 1, dict.fromkeys(NA_BARRA, 1.0)
        if self.sem_malha:
            return
        for i in range(len(a.cargas)):
            self.campos.append(a.campo(i))
            if progresso:
                progresso(i + 1, len(a.cargas))
        for self.envoltoria in a.envoltoria():
            pass
        self.fator = fator_de_desenho(self.campos, b)
        validas = [self.campos[i] for i in self.validas]
        apoiadas = [c for c in validas
                    if c.pressao.fracao_comprimida >= BASE_NA_ESCALA
                    and max(c.dsigma) > SEM_ACRESCIMO_ATE] or validas
        # Com todas na escala, a envoltória já é o maior de cada bloco.
        fontes = [self.envoltoria] if len(apoiadas) == len(validas) else apoiadas
        self.escalas = {}
        for g in ("dsigma", *(("sigma_v0", "sigma_v") if a.sigma_v0 is not None
                              else ())):
            self.escalas[g] = _teto(max(
                (self._maior_bloco(f, g) for f in fontes), default=0.0))

    @property
    def validas(self) -> list[int]:
        return [i for i, c in enumerate(self.campos) if not c.motivo]

    @property
    def inicial(self) -> int:
        """A combinação válida de maior acréscimo, para abrir a página."""
        return max(self.validas, key=lambda i: max(self.campos[i].dsigma), default=0)

    @property
    def grandezas(self) -> list[str]:
        """Sem perfil só há o acréscimo."""
        return [v for _, v in GRANDEZAS if v in self.escalas] if self.campos else []

    def _maior_bloco(self, fonte, grandeza: str) -> float:
        """No centro dos blocos, onde a cor é lida."""
        a = self.analise
        if grandeza != "sigma_v" or not fonte.dsigma:
            return max(a.sigma_v0 if grandeza == "sigma_v0" else fonte.dsigma,
                       default=0.0)
        m = a.malha
        return max(a.bloco(fonte, i, j, k)["sigma_v"]
                   for k in range(len(m.zs) - 1) for j in range(len(m.ys) - 1)
                   for i in range(len(m.xs) - 1))

    def _acima_da_escala(self, qual: int, grandeza: str) -> str:
        """Texto para a combinação com bloco mais carregado que a última cor."""
        if (qual, grandeza) not in self._acima:
            fonte, fim = self.fonte(qual), self.escalas[grandeza]
            maior = self._maior_bloco(fonte, grandeza) if fonte else 0.0
            self._acima[qual, grandeza] = "" if maior <= fim else (
                TEXTOS["acima_da_escala"].format(v=n(fim, 0), m=n(maior, 1)))
        return self._acima[qual, grandeza]

    # ------------------------------------------------------------- desenho
    def fonte(self, qual: Mostrado):
        """O que se desenha: campo, envoltória ou quadro. None se recusada."""
        qual = _parada(qual)
        if isinstance(qual, Instante):
            return quadro(None if qual.de is None else self.campos[qual.de],
                          self.campos[qual.para], qual.t)
        if isinstance(qual, Descida):
            qual = qual.qual
        if qual == ENVOLTORIA:
            return self.envoltoria if self.validas else None
        return None if self.campos[qual].motivo else self.campos[qual]

    @property
    def cotas(self) -> Cotas | None:
        """Medidas reais, para a cena desenhar."""
        a = self.analise
        if a.malha is None:
            return None
        trechos = [(t.z0, t.z1, TEXTOS[
            "cota_camada" if t.inteira else "cota_trecho"].format(
                camada=t.camada, e=n(t.z1 - t.z0))) for t in a.trechos]
        return Cotas(TEXTOS["cota_a"].format(a=n(self.a)), TEXTOS["cota_b"].format(
            b=n(self.b)), trechos if a.sigma_v0 is not None else [],
            TEXTOS["cota_profundidade"].format(D=n(a.malha.zs[-1])))

    def pode_espalhar(self, qual: Mostrado, grandeza: str = "dsigma") -> bool:
        """Só o acréscimo de uma combinação tem espalhamento."""
        return (not self.sem_malha and grandeza == "dsigma" and qual != ENVOLTORIA
                and self.fonte(qual) is not None)

    def _espalhado(self, qual: Mostrado, e: Escolhas) -> str:
        """"bulbo", "tronco" ou "", para o que está na tela."""
        if isinstance(qual, Descida):
            return "tronco"
        return e.espalhar if self.pode_espalhar(qual, e.grandeza) else ""

    def cabe_deformar(self, qual: Mostrado, e: Escolhas) -> bool:
        """Se marcar "Deformação" muda o desenho."""
        return (not (self.sem_malha or self.sem_deformacao
                     or self._espalhado(qual, e))
                and getattr(self.fonte(qual), "afundamento", None) is not None)

    def deformado(self, qual: Mostrado, e: Escolhas) -> bool:
        """As linhas do espalhamento são da posição original: sem deformação."""
        return (e.deformar and not self._espalhado(qual, e)
                and getattr(self.fonte(qual), "afundamento", None) is not None)

    def pintar(self, cena: CenaBlocos, qual: Mostrado,
               e: Escolhas = PADRAO) -> None:
        fonte = None if self.sem_malha else self.fonte(qual)
        if fonte is None:
            cena.mostrar(Quadro3D())
            return
        a, grandeza = self.analise, e.grandeza
        frente = qual.z if isinstance(qual, Descida) else None
        if frente is not None:
            grandeza = "dsigma"
        nx, ny = len(a.malha.xs) - 1, len(a.malha.ys) - 1
        lista = {"dsigma": fonte.dsigma, "sigma_v0": a.sigma_v0}.get(grandeza)

        def tensao(i: int, j: int, k: int) -> float:
            if lista is None:
                return a.bloco(fonte, i, j, k)["sigma_v"]
            return lista[(k * ny + j) * nx + i]
        w = fonte.afundamento if self.deformado(qual, e) else None
        cena.mostrar(Quadro3D(
            tensao, self.escalas[grandeza], NA_BARRA[grandeza], w,
            getattr(fonte, "plano_sapata", None) if w else None, self.fator,
            frente, *self._linhas(_parada(qual), e)))

    def _linhas(self, qual: Mostrado, e: Escolhas):
        """(curvas de um plano do corte, fundo do tronco)."""
        modo, a = self._espalhado(qual, e), self.analise
        if not modo or isinstance(qual, Instante):
            return None, None
        i = qual.qual if isinstance(qual, Descida) else qual
        if modo == "bulbo":
            return lambda eixo, plano: [
                (TEXTOS["nivel_do_bulbo"].format(p=n(c.nivel * 100, 0)), c.curvas)
                for c in a.isobaras(i, "xy"[eixo], plano)], None
        z = min(qual.z if isinstance(qual, Descida) else math.inf,
                a.profundidade_do_tronco)
        if z <= 0 or a.motivo_sem_espalhamento(i):
            return None, None
        return (lambda eixo, plano: [
            ("", (a.contorno_do_tronco(i, "xy"[eixo], plano, z),))]), a.espalhamento(i, z)

    # ------------------------------------------------------------ animação
    def motivo_de_nao_descer(self, qual: int) -> str:
        """Por que o espalhamento da combinação não pode ser animado."""
        if self.sem_malha or qual == ENVOLTORIA:
            return self.sem_malha or ESCOLHA
        motivo = self.analise.motivo_sem_espalhamento(qual)
        if self.fonte(qual) is None:
            return motivo
        return motivo if motivo == SEM_CARGA_LIQUIDA else ""

    def descida(self, qual: int, segundos: float) -> Descida:
        fundo = self.analise.malha.zs[-1]
        return Descida(qual, min(segundos / DESCIDA, 1.0) * fundo)

    # -------------------------------------------------------------- textos
    def tela(self, qual: Mostrado, e: Escolhas = PADRAO,
             bloco: tuple[int, int, int] | None = None) -> Tela:
        return Tela(self.titulo(qual), decimais(self.linha(qual, e, bloco)),
                    self.leitura(qual, bloco), self.avisos(qual, e),
                    self.sobre(qual, e), self.camadas(qual))

    def titulo(self, qual: Mostrado) -> str:
        qual = _parada(qual)
        if not self.nomes:
            return ""
        if isinstance(qual, Instante):
            return TEXTOS["indo_para"].format(combinacao=self.nomes[qual.para])
        if isinstance(qual, Descida):
            return TEXTOS["espalhamento_titulo"].format(
                combinacao=self.nomes[qual.qual])
        return NOME_ENVOLTORIA if qual == ENVOLTORIA else self.nomes[qual]

    def linha(self, qual: Mostrado, e: Escolhas,
              bloco: tuple[int, int, int] | None = None) -> str:
        """O que o espalhamento desenhado significa, em números; sem ele, como
        ler um bloco, se não há animação andando nem bloco já tocado."""
        dica = "" if bloco or isinstance(qual, Instante) else TOQUE
        qual = _parada(qual)
        if self.sem_malha or isinstance(qual, Instante):
            return ""
        modo = self._espalhado(qual, e)
        if not modo:
            pede = e.animar == "espalhamento" and self.motivo_de_nao_descer(qual)
            if self.fonte(qual) is None:
                return ""
            return pede or dica
        i, a = qual.qual if isinstance(qual, Descida) else qual, self.analise
        motivo = a.motivo_sem_espalhamento(i)
        if modo == "bulbo":
            return motivo if motivo == SEM_CARGA_LIQUIDA else TEXTOS[
                "bulbo_legenda"].format(q=n(a.q_liquida_media(i), 1))
        if motivo:
            return motivo
        z = a.profundidade_do_tronco
        if isinstance(qual, Descida) and qual.z < z:
            z = math.floor(qual.z * 10 + 1e-6) / 10
        s = a.espalhamento(i, z)
        casas = 1 if abs(z * 10 - round(z * 10)) < 1e-6 else 2
        return TEXTOS["no_fundo" if z > 0 else "na_base"].format(
            z=n(z, casas), a=n(s.a_eq), b=n(s.b_eq), q=n(s.dsigma_area, 1),
            F=n(s.carga, 0))

    def numeros_a_vista(self, qual: Mostrado) -> bool:
        """Numa transição não há número de bloco nem de camada."""
        return not isinstance(_parada(qual), Instante)

    def avisos(self, qual: Mostrado, e: Escolhas = PADRAO) -> list[str]:
        """O que não pode ficar atrás de um clique, além de `linha_fixa`."""
        qual = _parada(qual)
        if self.sem_malha:
            return [decimais(self.sem_malha)]
        saida = []
        if self.sem_deformacao:
            saida.append(self.sem_deformacao)
        elif self.deformado(qual, e):
            saida.append(TEXTOS["deformacao_curta"].format(F=self.fator))
        if isinstance(qual, Instante):          # os outros trazem kPa
            return [decimais(t) for t in saida]
        descendo = isinstance(qual, Descida)
        i, grandeza = ((qual.qual, "dsigma") if descendo else (qual, e.grandeza))
        if i == ENVOLTORIA:
            saida.append(TEXTOS["envoltoria"].format(n=self.envoltoria.total))
            saida += self.descoladas
        elif self.campos[i].motivo:
            return [decimais(TEXTOS["recusada"].format(
                combinacao=self.nomes[i], motivo=self.campos[i].motivo))]
        else:
            saida += self.campos[i].avisos
        saida += self.analise.avisos
        if (self._espalhado(qual, e) == "tronco"
                and not self.analise.motivo_sem_espalhamento(i)):
            saida.append(TEXTOS["dois_metodos"])
        fonte = self.fonte(i)
        if fonte is not None:
            acima = self._acima_da_escala(i, grandeza)
            saida += [acima] if acima else []
            if grandeza == "dsigma" and min(fonte.dsigma) < 0:
                saida.append(TEXTOS["cinza"])
        if i == ENVOLTORIA:
            saida += self.fora
        return [decimais(t) for t in saida]

    @property
    def alivio(self) -> str:
        return TEXTOS["alivio"].format(
            q=n(self.campos[self.validas[0]].pressao.alivio, 1))

    @property
    def fora(self) -> list[str]:
        """As combinações que não entraram na envoltória, com o motivo."""
        return [decimais(TEXTOS["fora"].format(combinacao=combinacao(nome), motivo=m))
                for nome, m in self.envoltoria.excluidas]

    @property
    def descoladas(self) -> list[str]:
        """As que governam a envoltória com parte da base sem contato."""
        return [TEXTOS["governa_descolada"].format(
            combinacao=combinacao(nome), p=n(min(100 * f, 99.9), 1))
            for nome, f in self.envoltoria.descoladas]

    def sobre(self, qual: Mostrado, e: Escolhas = PADRAO) -> list[str]:
        """Um parágrafo por item, na ordem do ruleset."""
        qual = _parada(qual)
        if self.sem_malha:
            return []
        chaves = ["tensoes", "metodo"]
        textos = [TEXTOS[c] for c in chaves] + ([self.alivio] if self.validas else [])
        if self.pode_espalhar(qual, e.grandeza) and not isinstance(qual, Instante):
            textos += [TEXTOS[c] for c in (
                "explica_carga_liquida", "explica_tronco", "explica_bulbo",
                "explica_descida")]
        if e.cotas:
            textos.append(TEXTOS["explica_cotas"])
        if self.deformado(qual, e):
            textos += [TEXTOS["deformacao"].format(F=self.fator),
                       TEXTOS["fora_da_base"], TEXTOS["sapata"],
                       *self.analise.avisos_deformacao]
        i = qual.qual if isinstance(qual, Descida) else qual
        if not isinstance(i, Instante) and i != ENVOLTORIA:
            textos += self.campos[i].notas
        return [decimais(t) for t in textos]

    def camadas(self, qual: Mostrado) -> list[tuple[str, ...]]:
        """Linhas da tabela por camada. Numa transição, só nome e profundidade:
        a tabela aberta não pisca."""
        fonte = None if self.sem_malha else self.fonte(
            qual if self.numeros_a_vista(qual) else qual.para)
        if fonte is None:
            return []
        linhas = linhas_por_camada(fonte.maximos)
        if self.numeros_a_vista(qual):
            return linhas
        return [(*x[:2], *("" for _ in x[2:])) for x in linhas]

    def leitura(self, qual: Mostrado, bloco: tuple[int, int, int] | None) -> str:
        """Uma linha com as tensões do bloco tocado."""
        fonte = None if self.sem_malha else self.fonte(qual)
        if fonte is None:
            return ""
        if bloco is None or not self.numeros_a_vista(qual):
            return ""
        b = self.analise.bloco(fonte, *bloco)
        partes = [b["camada"]] + [
            f"{e} de {n(b[e + '0'])} a {n(b[e + '1'])}" for e in "xyz"]
        partes[-1] += " m"
        partes += [f"{simbolo} = {u(b[chave], 1, 'kPa')}" for simbolo, chave in (
            ("Δσ_z", "dsigma"), ("σ'_v0", "sigma_v0"), ("σ'_v", "sigma_v"))
            if b[chave] is not None]
        if b["afundamento"] is not None:
            partes.append(
                f"afundamento {u(b['afundamento'] * 1000, 1, 'mm')}, só desenho")
        return "   ·   ".join(partes)


def linhas_por_camada(maximos) -> list[tuple[str, ...]]:
    def ou_traco(v: float | None) -> str:
        return "—" if v is None else n(v, 1)
    return [(m.camada, n(m.z_topo), ou_traco(m.sigma_v0),
             *((TEXTOS["sem_acrescimo"], "—", "—", "—") if m.dsigma is None else
               (n(m.dsigma, 1), ou_traco(m.sigma_v), f"({n(m.x)}; {n(m.y)})",
                combinacao(m.combinacao))))
            for m in maximos]
