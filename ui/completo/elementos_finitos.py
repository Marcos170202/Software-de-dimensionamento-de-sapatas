"""
elementos_finitos.py
--------------------
O que a página "Elementos finitos" mostra: a malha do solo em corte, com a cor
da grandeza escolhida, e ao lado o acréscimo sob o centro da sapata pelos dois
cálculos. Só desenha e escreve: a malha, as tensões e a comparação vêm de
`calc_core.sapata_isolada.solo_mef`, que ainda está em conferência.
"""
from __future__ import annotations

from collections.abc import Sequence
from itertools import pairwise
from textwrap import wrap
from typing import NamedTuple

from calc_core.sapata_isolada.geotecnia import TipoSubstrato
from calc_core.sapata_isolada.sapata import ResultadoSapata, Sapata
from calc_core.sapata_isolada.solo_mef import (
    MalhaSolo,
    analisar_solo,
    conferir_com_boussinesq,
)

from . import tema
from .cena3d import CORPO, MIUDO
from .cena_blocos import COR_INTERFACE, cor_da_tensao
from .pintura_suave import pool_de
from .solo_em_blocos import TEXTOS as TEXTOS_BLOCOS
from .solo_em_blocos import _teto
from .texto_numeros import decimais, n

TITULO = "Elementos finitos"
TEXTOS = {
    "linha_fixa": "Informativo e em conferência: não verifica o solo nem entra no "
                  "dimensionamento.",
    "resultado": "Pressão líquida de {q} kPa, a mesma da análise de recalques. "
                 "Afundamento no centro, só neste modelo: {w} mm.",
    "circulo": "A sapata vira um círculo de mesma área, com raio de {R} m e pressão "
               "igual em toda a base: não mostra a excentricidade.",
    "camadas": "Cada camada entra só com o seu módulo E_s, sem adensamento. A "
               "diferença entre as curvas vem quase toda das camadas e do fundo fixo, "
               "a {z} m da base.",
    "sem_modulo": "Sem módulo E_s: {camadas}. Entraram com 15 MPa, valor arbitrário.",
    "cinza": TEXTOS_BLOCOS["cinza"],
    "sem_perfil": "Cadastre as camadas em Solo para ver os elementos finitos.",
    "sem_recalque": "Os elementos finitos usam a pressão da análise de recalques, que "
                    "não foi feita nesta sapata.",
    "sem_carga": "A pressão de serviço não passa do alívio da escavação: não há "
                 "acréscimo para mostrar.",
    "rocha_sem_modulo": "A rocha “{camada}” está sem módulo E_s. Informe um para ver "
                        "os elementos finitos.",
    "sem_volume": "com coeficiente de Poisson de 0,50 o solo não muda de volume, e "
                  "este modelo não resolve esse caso.",
    "vazio": "Os elementos finitos não puderam ser resolvidos: {motivo}",
}
GRANDEZAS = (("Acréscimo Δσ_z", "dsigma"), ("Desviadora σ_1 − σ_3", "desviadora"),
             ("Afundamento", "recalque"))
NA_BARRA = {"dsigma": "Δσ_z [kPa]", "desviadora": "σ_1 − σ_3 [kPa]",
            "recalque": "Afundamento [mm]"}
CURVAS = (("Elementos finitos", tema.PETROLEO, None),
          ("Boussinesq, solo homogêneo", tema.VERMELHO, (6, 4)))
COR_MALHA = "#A9BFBC"
VAO = 5
NOME_CABE = 14          # letras à esquerda da malha
ALTO, BAIXO, ESQUERDA = 62, 58, 96
"""Pixels para a sapata em cima, a escala embaixo e as camadas à esquerda."""


class Dados(NamedTuple):
    """A sapata resolvida, ou o motivo de não haver o que mostrar."""

    malha: MalhaSolo | None
    curva: list[tuple[float, float, float]]
    """(profundidade, elementos finitos, Boussinesq), positivos na compressão."""
    motivo: str = ""
    sem_modulo: tuple[str, ...] = ()
    """Camadas que o núcleo resolveu com um módulo arbitrário."""


def resolver(sapata: Sapata, res: ResultadoSapata) -> Dados:
    solo, recalques = sapata.solo, res.recalques
    motivo = ("sem_perfil" if solo.perfil is None or not solo.perfil.camadas else
              "sem_recalque" if recalques is None else
              "sem_carga" if recalques.q_liquido <= 0 else "")
    if motivo:
        return Dados(None, [], TEXTOS[motivo])
    try:
        malha = analisar_solo(solo.perfil, res.a, res.b, solo.hf,
                              recalques.q_liquido)
    except ZeroDivisionError:
        return Dados(None, [], TEXTOS["vazio"].format(motivo=TEXTOS["sem_volume"]))
    except ValueError as erro:
        return Dados(None, [], TEXTOS["vazio"].format(motivo=erro))
    # Pela profundidade, como no núcleo: duas camadas podem ter o mesmo nome.
    sem = []
    for za, zb in pairwise(malha.z):
        c = solo.perfil.camada_em((za + zb) / 2)
        if c.modulo_deformabilidade_opcional() is None and c not in sem:
            sem.append(c)
    for c in sem:
        if c.tipo is TipoSubstrato.ROCHA:
            return Dados(None, [], TEXTOS["rocha_sem_modulo"].format(camada=c.nome))
    centros = [(z0 + z1) / 2 - malha.z[0] for z0, z1 in pairwise(malha.z)]
    # No núcleo a compressão é negativa; na tela, positiva, como nos blocos.
    return Dados(malha, [(z, -mef, -teoria) for z, mef, teoria in
                         conferir_com_boussinesq(malha, centros)],
                 sem_modulo=tuple(dict.fromkeys(c.nome for c in sem)))


def fixos(d: Dados | None) -> str:
    """O que fica sempre à vista, embaixo do desenho."""
    if d is None or not d.sem_modulo:
        return TEXTOS["linha_fixa"]
    return TEXTOS["sem_modulo"].format(camadas=", ".join(d.sem_modulo)) + "\n" + (
        TEXTOS["linha_fixa"])


def textos(d: Dados, grandeza: str = "dsigma") -> list[str]:
    """Os parágrafos da página, na ordem; o primeiro é o resultado. O cinza só quer
    dizer alívio na cor Δσ_z."""
    m = d.malha
    if m is None:
        return [d.motivo]
    saida = [TEXTOS["resultado"].format(q=n(m.q_liquido, 1),
                                        w=n(m.recalque_superficie * 1000, 1)),
             TEXTOS["circulo"].format(R=n(m.raio_equivalente)),
             TEXTOS["camadas"].format(z=n(m.z[-1] - m.z[0], 1))]
    if grandeza == "dsigma" and max(map(max, m.dsigma_z)) > 0:
        saida.append(TEXTOS["cinza"])
    # O alerta do núcleo sobre o módulo cita só a primeira camada; vale `fixos`.
    return [*saida, *(decimais(a) for a in m.alertas
                      if not (d.sem_modulo and "15 MPa" in a))]


class CenaMef:
    """Corte vertical da malha, espelhado no eixo, e o gráfico sob o centro na
    mesma escala de profundidade."""

    def __init__(self, canvas) -> None:
        self.canvas = canvas
        self.pool = pool_de(canvas)
        self.dados: Dados | None = None
        self.grandeza, self.malha_a_vista = "dsigma", True
        self.camadas: list[tuple[str, float, float]] = []
        self.escalas: dict[str, float] = {}
        canvas.bind("<Configure>", lambda _e: self.desenhar())

    def definir(self, d: Dados | None) -> None:
        self.dados, self.camadas, self.escalas = d, [], {}
        m = d.malha if d else None
        if m is not None:
            for j, linha in enumerate(m.camada):        # trechos seguidos iguais
                if self.camadas and self.camadas[-1][0] == linha[0]:
                    self.camadas[-1] = (linha[0], self.camadas[-1][1], m.z[j + 1])
                else:
                    self.camadas.append((linha[0], m.z[j], m.z[j + 1]))
            self.escalas = {g: _teto(max(
                self._valor(g, j, i) for j in range(len(m.z) - 1)
                for i in range(len(m.r) - 1))) for _, g in GRANDEZAS}
        self.desenhar()

    def alternar(self, chave: str, valor) -> None:
        setattr(self, chave, valor)
        self.desenhar()

    def _valor(self, grandeza: str, j: int, i: int) -> float:
        m = self.dados.malha
        if grandeza == "dsigma":
            return -m.dsigma_z[j][i]
        if grandeza == "desviadora":
            return m.desviadora(j, i)
        return m.recalque[j][i] * 1000

    def desenhar(self) -> None:
        pool, d = self.pool, self.dados
        larg, alt = self.canvas.winfo_width(), self.canvas.winfo_height()
        pool.iniciar()
        if d is not None and d.malha is not None and min(larg, alt) > 150:
            self._corte(d.malha, larg, alt)
        elif d is not None and d.malha is None:
            pool.texto(larg / 2, alt / 2, d.motivo, tema.TEXTO_FRACO, CORPO)
        pool.finalizar()

    # ------------------------------------------------------------------ corte
    def _corte(self, m: MalhaSolo, larg: int, alt: int) -> None:
        pool = self.pool
        grafico = min(max(0.3 * larg, 150), 300)
        meia = (larg - ESQUERDA - grafico - 34) / 2
        esc = max((alt - ALTO - BAIXO) / (m.z[-1] - m.z[0]), 1.0)
        eixo, z0 = ESQUERDA + meia, m.z[0]

        def py(z: float) -> float:
            return ALTO + (z - z0) * esc
        # A malha vai muito além da sapata: mostra-se o que cabe na largura.
        xs = [min(r * esc, meia) for r in m.r]
        colunas = [i for i, (x0, x1) in enumerate(pairwise(xs)) if x1 - x0 > 0.01]
        fim = self.escalas[self.grandeza]
        for j, (ya, yb) in enumerate(pairwise(map(py, m.z))):
            for i in colunas:
                cor = cor_da_tensao(self._valor(self.grandeza, j, i), fim)
                for s in (-1, 1):
                    x0, x1 = eixo + s * xs[i], eixo + s * xs[i + 1]
                    pool.poligono([x0, ya, x1, ya, x1, yb, x0, yb], cor, cor, 0.6)
        esquerda, direita = eixo - xs[-1], eixo + xs[-1]
        fundo = py(m.z[-1])
        if self.malha_a_vista:
            self._linhas([py(z) for z in m.z], xs, eixo)
        pool.polilinha([esquerda, ALTO, direita, ALTO], "#5E6A68", 1.4)
        pool.polilinha([esquerda, fundo, direita, fundo], "#5E6A68", 3)
        x_graf = larg - grafico
        for nome, za, zb in self.camadas:
            ya, yb = py(za), py(zb)
            if za > z0:
                pool.polilinha([esquerda, ya, direita, ya], COR_INTERFACE, 1.8)
                pool.polilinha([x_graf, ya, larg - 18, ya], COR_INTERFACE, 1)
            if yb - ya > 14:
                partes = wrap(nome, NOME_CABE, max_lines=2 if yb - ya > 34 else 1,
                              placeholder="…")
                for k, parte in enumerate(partes):
                    pool.texto(esquerda - 8, (ya + yb) / 2 + 15 * (
                        k - (len(partes) - 1) / 2), parte, tema.TEXTO, MIUDO, "e")
        self._sapata(m, eixo, esc)
        self._barra(esquerda, direita, alt)
        self._grafico(m, x_graf, larg - 18, py, alt)

    def _linhas(self, ys: list[float], xs: list[float], eixo: float) -> None:
        """As linhas da malha. Junto do eixo ela é mais fina que a tela: ali vai
        uma linha a cada `VAO` pixels, para não esconder a cor."""
        for y in _espacadas(ys):
            self.pool.polilinha([eixo - xs[-1], y, eixo + xs[-1], y], COR_MALHA, 0.7)
        for x in _espacadas(xs):
            for s in (-1, 1):
                self.pool.polilinha([eixo + s * x, ys[0], eixo + s * x, ys[-1]],
                                    COR_MALHA, 0.7)

    def _sapata(self, m: MalhaSolo, eixo: float, esc: float) -> None:
        pool, r = self.pool, m.raio_equivalente * esc
        pool.poligono([eixo - r, ALTO - 9, eixo + r, ALTO - 9, eixo + r, ALTO - 1,
                       eixo - r, ALTO - 1], "#D3D6D2", "#5E6A68", 1.2)
        for k in range(7):
            x = eixo - r + 2 * r * k / 6
            pool.polilinha([x, ALTO - 28, x, ALTO - 15], tema.VERMELHO, 1.3)
            pool.poligono([x, ALTO - 11, x - 3.5, ALTO - 17, x + 3.5, ALTO - 17],
                          tema.VERMELHO)
        pool.texto(eixo, ALTO - 38, f"{n(m.q_liquido, 1)} kPa", tema.VERMELHO, CORPO)

    def _barra(self, x0: float, x1: float, alt: int) -> None:
        """A escala de cores, deitada sob a malha."""
        pool, y, passos = self.pool, alt - 36, 40
        nome, fim = NA_BARRA[self.grandeza], self.escalas[self.grandeza]
        x0 = max(x0, x1 - 420)
        for k in range(passos):
            a, b = (x0 + (x1 - x0) * v / passos for v in (k, k + 1))
            pool.poligono([a, y, b, y, b, y + 10, a, y + 10],
                          cor_da_tensao(fim * (k + 0.5) / passos, fim))
        casas = 0 if fim >= 20 else 1
        for k in range(5):
            pool.texto(x0 + (x1 - x0) * k / 4, y + 20, n(fim * k / 4, casas),
                       tema.TEXTO, MIUDO)
        pool.texto(x0 - 10, y + 5, nome, tema.PETROLEO, MIUDO, "e")

    # ---------------------------------------------------------------- gráfico
    def _grafico(self, m: MalhaSolo, x0: float, x1: float, py, alt: int) -> None:
        pool, curva = self.pool, self.dados.curva
        fim = _teto(max(max(a, b) for _, a, b in curva))

        def px(v: float) -> float:
            return x0 + (x1 - x0) * max(v, 0.0) / fim
        fundo = py(m.z[-1])
        for k in range(5):
            x = px(fim * k / 4)
            pool.polilinha([x, ALTO, x, fundo], "#E3DED2", 1)
            pool.texto(x, ALTO - 10, n(fim * k / 4, 0), tema.TEXTO_FRACO, MIUDO)
        pool.polilinha([x0, fundo, x0, ALTO, x1, ALTO], "#5E6A68", 1.2)
        pool.texto(x0, ALTO - 38, "Δσ_z sob o centro [kPa]", tema.PETROLEO, CORPO, "w")
        for coluna, (_, cor, traco) in reversed(list(enumerate(CURVAS, 1))):
            pool.polilinha([v for p in curva for v in (
                px(p[coluna]), py(m.z[0] + p[0]))], cor, 2.2, traco)
        for z in _profundidades(m.z[-1] - m.z[0]):
            y = py(m.z[0] + z)
            pool.polilinha([x0 - 4, y, x0, y], "#5E6A68", 1.2)
            if z:
                pool.texto(x0 - 7, y, f"{n(z, 0)} m", tema.TEXTO_FRACO, MIUDO, "e")
        for k, (nome, cor, traco) in enumerate(CURVAS):
            y = alt - 36 + 17 * k
            pool.polilinha([x0, y, x0 + 26, y], cor, 2.2, traco)
            pool.texto(x0 + 32, y, nome if x1 - x0 > 160 else nome.split(",")[0],
                       cor, MIUDO, "w")


def _espacadas(valores: Sequence[float]) -> list[float]:
    saida = [valores[0]]
    for v in valores[1:]:
        if v - saida[-1] >= VAO:
            saida.append(v)
    return saida


def _profundidades(total: float) -> Sequence[int]:
    passo = next(p for p in (1, 2, 5, 10, 20) if total / p <= 6 or p == 20)
    return range(0, int(total) + 1, passo)
