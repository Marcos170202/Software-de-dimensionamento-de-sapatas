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
    AnaliseBlocos,
    CampoCombinacao,
    fator_de_desenho,
    quadro,
)

from .cena_blocos import CenaBlocos
from .texto_numeros import combinacao, decimais, n, u

TITULO = "Solo em blocos"
TEXTOS = {
    "tensoes": "Valores informativos: não dizem se a camada resiste. A tensão "
               "admissível é verificada só na base da sapata.",
    "metodo": "Cálculo de Boussinesq, não normativo, com pressão plana e solo "
              "homogêneo: a diferença de rigidez entre as camadas não muda as "
              "tensões.",
    "alivio": "Já descontado o alívio da escavação, {q} kPa.",
    "cinza": "Em cinza, o solo fica com menos tensão que antes da obra.",
    "acima_da_escala": "Acima de {v} kPa a cor não muda mais. O maior bloco tem {m} "
                       "kPa.",
    "sem_acrescimo": "sem acréscimo",
    "envoltoria": "Maior acréscimo de cada bloco entre {n} combinações. Os valores "
                  "não ocorrem juntos.",
    "fora": "Fora da envoltória: {combinacao} ({motivo}).",
    "em_calculo": "Calculando: {feitas} de {total} combinações.",
    "recusada": "{combinacao}: {motivo}. Sem tensões para mostrar.",
    "topo": "Maior acréscimo no topo da camada.",
    "deformacao": "Deformação ilustrativa, ampliada {F} vezes. O recalque calculado "
                  "está na análise de recalques.",
    "fora_da_base": "Fora da sapata, o solo costuma afundar mais do que o desenho "
                    "mostra.",
    "sapata": "A sapata desce pelo plano médio do solo sob ela.",
    "transicao": "Transição, só desenho",
}
NOME_ENVOLTORIA = "Envoltória"
ENVOLTORIA = -1
GRANDEZAS = (("Acréscimo de tensão Δσ_z", "dsigma"),
             ("Tensão efetiva antes da obra σ'_v0", "sigma_v0"),
             ("Tensão efetiva final σ'_v", "sigma_v"))
NA_BARRA = {"dsigma": "Δσ_z [kPa]", "sigma_v0": "σ'_v0 [kPa]",
            "sigma_v": "σ'_v [kPa]"}
PROFUNDIDADES = (("2B", 2), ("3B", 3), ("4B", 4))
COLUNAS = ("Camada", "Profundidade do topo [m]", "σ'_v0 [kPa]", "Maior Δσ_z [kPa]",
           "σ'_v [kPa]", "Onde (x; y) [m]", "Combinação")
BASE_NA_ESCALA = 2 / 3
"""Só combinação com esta parte da base comprimida, e com algum acréscimo, dá a
escala de cores."""
TOQUE = "Toque num bloco para ler as tensões dele."
MOVE, PARADA = 1.6, 1.4
"""Segundos de cada passagem da animação e da pausa em cada combinação."""


class Instante(NamedTuple):
    """`de` None: a combinação `para` está sendo carregada."""

    de: int | None
    para: int
    t: float


def duracao(ordem: Sequence[int]) -> float:
    return len(ordem) * (MOVE + PARADA)


def no_instante(ordem: Sequence[int], segundos: float) -> Instante:
    """Carrega a primeira, para, passa para a seguinte, para..."""
    i = min(int(segundos / (MOVE + PARADA)), len(ordem) - 1)
    t = min((segundos - i * (MOVE + PARADA)) / MOVE, 1.0)
    return Instante(ordem[i - 1] if i else None, ordem[i], max(t, 0.0))


def _parada(qual: int | Instante) -> int | Instante:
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
    def fonte(self, qual: int | Instante):
        """O que se desenha: campo, envoltória ou quadro. None se recusada."""
        qual = _parada(qual)
        if isinstance(qual, Instante):
            return quadro(None if qual.de is None else self.campos[qual.de],
                          self.campos[qual.para], qual.t)
        if qual == ENVOLTORIA:
            return self.envoltoria if self.validas else None
        return None if self.campos[qual].motivo else self.campos[qual]

    def pintar(self, cena: CenaBlocos, qual: int | Instante, grandeza: str,
               deformar: bool = True) -> None:
        fonte = None if self.sem_malha else self.fonte(qual)
        if fonte is None:
            cena.mostrar(lambda _i, _j, _k: 0.0, 1.0, "", None, None, 1.0)
            return
        a = self.analise
        nx, ny = len(a.malha.xs) - 1, len(a.malha.ys) - 1
        lista = {"dsigma": fonte.dsigma, "sigma_v0": a.sigma_v0}.get(grandeza)

        def tensao(i: int, j: int, k: int) -> float:
            if lista is None:
                return a.bloco(fonte, i, j, k)["sigma_v"]
            return lista[(k * ny + j) * nx + i]
        w = getattr(fonte, "afundamento", None) if deformar else None
        cena.mostrar(tensao, self.escalas[grandeza], NA_BARRA[grandeza], w,
                     getattr(fonte, "plano_sapata", None) if w else None, self.fator)

    # -------------------------------------------------------------- textos
    def titulo(self, qual: int | Instante) -> str:
        qual = _parada(qual)
        if isinstance(qual, Instante):
            return TEXTOS["transicao"]
        return NOME_ENVOLTORIA if qual == ENVOLTORIA else self.nomes[qual]

    def numeros_a_vista(self, qual: int | Instante) -> bool:
        """Numa transição não há número de bloco nem de camada."""
        return not isinstance(_parada(qual), Instante)

    def avisos(self, qual: int | Instante, grandeza: str = "dsigma") -> list[str]:
        """O que vale só para o que está na tela. Traz kPa: numa transição, nada."""
        qual = _parada(qual)
        if self.sem_malha or isinstance(qual, Instante):
            return [self.sem_malha] if self.sem_malha else []
        saida = []
        if qual == ENVOLTORIA:
            saida.append(TEXTOS["envoltoria"].format(n=self.envoltoria.total))
        elif self.campos[qual].motivo:
            return [TEXTOS["recusada"].format(combinacao=self.nomes[qual],
                                              motivo=self.campos[qual].motivo)]
        else:
            saida += self.campos[qual].avisos
        saida += self.analise.avisos
        if self.validas:
            acima = self._acima_da_escala(qual, grandeza)
            saida += [acima] if acima else []
            saida.append(f"{self.alivio} {TEXTOS['cinza']}")
        if qual == ENVOLTORIA:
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

    def notas(self, qual: int | Instante, deformar: bool = True) -> list[str]:
        """Os textos permanentes e, com deformação desenhada, o que ela é."""
        if self.sem_malha:
            return []
        textos = [f"{TEXTOS['tensoes']} {TEXTOS['topo']}", TEXTOS["metodo"]]
        if self.sem_deformacao:
            textos.append(self.sem_deformacao)
        elif deformar and getattr(self.fonte(qual), "afundamento", None) is not None:
            textos.append(" ".join((TEXTOS["deformacao"].format(F=self.fator),
                                    TEXTOS["fora_da_base"], TEXTOS["sapata"])))
            textos += self.analise.avisos_deformacao
        return [decimais(t) for t in textos]

    def camadas(self, qual: int | Instante) -> list[tuple[str, ...]]:
        """Linhas da tabela por camada; vazia numa transição ou recusa."""
        if self.sem_malha or not self.numeros_a_vista(qual):
            return []
        fonte = self.fonte(qual)
        return [] if fonte is None else linhas_por_camada(fonte.maximos)

    def leitura(self, qual: int | Instante, bloco: tuple[int, int, int] | None) -> str:
        """Uma linha com as tensões do bloco tocado."""
        fonte = None if self.sem_malha else self.fonte(qual)
        if fonte is None:
            return ""
        if bloco is None:
            return TOQUE
        if not self.numeros_a_vista(qual):
            return ""
        b = self.analise.bloco(fonte, *bloco)
        partes = [b["camada"]] + [
            f"{e} de {n(b[e + '0'])} a {n(b[e + '1'])}" for e in "xyz"]
        partes[-1] += " m"
        partes += [f"{simbolo} = {u(b[chave], 1, 'kPa')}" for simbolo, chave in (
            ("Δσ_z", "dsigma"), ("σ'_v0", "sigma_v0"), ("σ'_v", "sigma_v"))
            if b[chave] is not None]
        if b["afundamento"] is not None:
            partes.append(f"afundamento {u(b['afundamento'] * 1000, 1, 'mm')}")
        return "   ·   ".join(partes)


def linhas_por_camada(maximos) -> list[tuple[str, ...]]:
    def ou_traco(v: float | None) -> str:
        return "—" if v is None else n(v, 1)
    return [(m.camada, n(m.z_topo), ou_traco(m.sigma_v0),
             *((TEXTOS["sem_acrescimo"], "—", "—", "—") if m.dsigma is None else
               (n(m.dsigma, 1), ou_traco(m.sigma_v), f"({n(m.x)}; {n(m.y)})",
                combinacao(m.combinacao))))
            for m in maximos]
