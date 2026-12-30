"""
peca.py
-------
A sapata, o pilar, o solo e as barras como sólidos e linhas no espaço, para a
cena 3D e para os cortes. É só geometria de desenho: dimensões, bitolas,
quantidades e dobras chegam prontas do núcleo (`modelo.py`). As barras ocupam o
lugar que teriam na obra: nenhuma atravessa outra e o comprimento de cada uma é o
do cálculo, medido por fora (`tests/test_ui_barras.py`).

Eixos: x e y no plano, z para cima, com z = 0 no nível do terreno.
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from functools import lru_cache

Ponto = tuple[float, float, float]
Poligono = list[Ponto]
EPS = 1e-7
SOBRA_ARRANQUE = 0.22       # quanto o arranque aparece acima do pilar

CORES_ARMADURA = {"X": "#B5472A", "Y": "#1F6F8B", "arranque": "#8A6A1F"}
COR_CONCRETO = "#D3D6D2"
COR_CONTORNO = "#4A5554"
# Tons por tipo de substrato: camadas do mesmo tipo não se confundem.
CORES_SOLO = {
    "granular": ("#F0DCA6", "#DDBB72", "#C79E50", "#E8CB8C"),
    "coesivo": ("#BFD3B4", "#97B58B", "#77976C", "#ABC49F"),
    "aterro": ("#D9BFA0", "#BF9D78", "#A58158", "#CCAE8C"),
    "rocha": ("#C3CCD4", "#9FACB8", "#7F8E9C", "#B1BCC6"),
}
COR_AGUA = "#4E9CC9"


@lru_cache(maxsize=8192)
def misturar(cor: str, outra: str, parte: float) -> str:
    """`cor` com uma `parte` (0 a 1) de `outra`."""
    a, b = (tuple(int(c[i:i + 2], 16) for i in (1, 3, 5)) for c in (cor, outra))
    return "#" + "".join(f"{round(x + (y - x) * parte):02x}"
                         for x, y in zip(a, b))


@dataclass(frozen=True)
class Solido:
    """Sólido convexo: faces, centro e cor."""

    faces: tuple[tuple[Ponto, ...], ...]
    cor: str
    nome: str = ""

    @property
    def centro(self) -> Ponto:
        pts = [p for f in self.faces for p in f]
        return tuple(sum(p[i] for p in pts) / len(pts) for i in range(3))


def normal(face: Sequence[Ponto], centro: Ponto) -> Ponto:
    """Normal da face, apontada para fora do sólido."""
    n = [0.0, 0.0, 0.0]
    for p, q in zip(face, (*face[1:], face[0])):
        n[0] += (p[1] - q[1]) * (p[2] + q[2])
        n[1] += (p[2] - q[2]) * (p[0] + q[0])
        n[2] += (p[0] - q[0]) * (p[1] + q[1])
    fora = sum(n[i] * (face[0][i] - centro[i]) for i in range(3))
    m = sum(v * v for v in n) ** 0.5 or 1.0
    k = (1.0 if fora >= 0 else -1.0) / m
    return (n[0] * k, n[1] * k, n[2] * k)


def tronco(a0: float, b0: float, z0: float, a1: float, b1: float, z1: float,
           cor: str, nome: str = "") -> Solido:
    """Tronco de pirâmide centrado na origem (ou bloco, se as bases são iguais)."""
    def anel(a: float, b: float, z: float) -> list[Ponto]:
        return [(-a / 2, -b / 2, z), (a / 2, -b / 2, z), (a / 2, b / 2, z),
                (-a / 2, b / 2, z)]
    i, s = anel(a0, b0, z0), anel(a1, b1, z1)
    lados = [(i[k], i[(k + 1) % 4], s[(k + 1) % 4], s[k]) for k in range(4)]
    return Solido((tuple(i), *lados, tuple(s)), cor, nome)


def aparar(face: Sequence[Ponto], eixo: int, c: float, lado: int) -> Poligono:
    """A parte do polígono do lado `lado` (+1 ou -1) do plano `eixo` = `c`."""
    saida: Poligono = []
    for p, q in zip(face, (*face[1:], face[0])):
        dp, dq = lado * (p[eixo] - c), lado * (q[eixo] - c)
        if dp >= -EPS:
            saida.append(p)
        if (dp > EPS and dq < -EPS) or (dp < -EPS and dq > EPS):
            t = dp / (dp - dq)
            novo = [p[i] + (q[i] - p[i]) * t for i in range(3)]
            novo[eixo] = c
            saida.append(tuple(novo))
    return saida if len(saida) >= 3 else []


def secao(solido: Solido, eixo: int, c: float) -> Poligono:
    """Polígono em que o plano `eixo` = `c` corta o sólido."""
    pontos: list[Ponto] = []
    for face in solido.faces:
        for p, q in zip(face, (*face[1:], face[0])):
            dp, dq = p[eixo] - c, q[eixo] - c
            if (dp > 0) == (dq > 0):
                continue
            t = dp / (dp - dq)
            novo = [p[i] + (q[i] - p[i]) * t for i in range(3)]
            novo[eixo] = c
            if all(max(abs(novo[i] - v[i]) for i in range(3)) > 1e-6
                   for v in pontos):
                pontos.append(tuple(novo))
    if len(pontos) < 3:
        return []
    u, v = (i for i in range(3) if i != eixo)
    pontos.sort(key=lambda p: (p[u], p[v]))

    def meia(seq: Sequence[Ponto]) -> list[Ponto]:
        casca: list[Ponto] = []
        for p in seq:
            while len(casca) > 1 and (
                    (casca[-1][u] - casca[-2][u]) * (p[v] - casca[-2][v])
                    - (casca[-1][v] - casca[-2][v]) * (p[u] - casca[-2][u])) <= 1e-12:
                casca.pop()
            casca.append(p)
        return casca[:-1]
    return meia(pontos) + meia(pontos[::-1])


def cortar(solido: Solido, eixo: int, c: float, lado: int) -> Solido | None:
    """O pedaço do sólido de um lado do plano, já com a face de corte."""
    faces = [tuple(f) for f in (aparar(f, eixo, c, lado) for f in solido.faces)
             if f and max(abs(p[eixo] - c) for p in f) > EPS]
    if not faces:
        return None
    tampa = secao(solido, eixo, c)
    if tampa:
        faces.append(tuple(tampa))
    return Solido(tuple(faces), solido.cor, solido.nome)


@dataclass(frozen=True)
class Barra:
    pontos: tuple[Ponto, ...]
    phi: float          # [m]
    grupo: str          # "X", "Y" ou "arranque"


RAIO_DOBRA = 3.0
"""Raio da dobra no eixo da barra, em diâmetros: pino de 5 Ø (NBR 6118:2023,
Tabela 9.1, CA-50 com Ø < 20 mm). Só para o desenho."""


def com_dobras(barra: Barra, partes: int = 5) -> Barra:
    """A mesma barra com as quinas em curva."""
    pts = barra.pontos
    saida = [pts[0]]
    for a, v, b in zip(pts, pts[1:], pts[2:]):
        la, lb = (sum((p[i] - v[i]) ** 2 for i in range(3)) ** 0.5 for p in (a, b))
        r = min(RAIO_DOBRA * barra.phi, 0.8 * la, 0.8 * lb)
        p, q = (tuple(v[i] + (e[i] - v[i]) * r / m for i in range(3))
                for e, m in ((a, la), (b, lb)))
        for k in range(partes + 1):
            t = k / partes
            saida.append(tuple((1 - t) ** 2 * p[i] + 2 * t * (1 - t) * v[i]
                               + t * t * q[i] for i in range(3)))
    return replace(barra, pontos=(*saida, pts[-1]))


class Peca:
    """Tudo o que se desenha de um modelo calculado."""

    def __init__(self, m: dict) -> None:
        self.m = m
        self.a, self.b = m["a"], m["b"]
        self.z_base = -m["hf"]
        self.z_aba = self.z_base + m["h0"]
        self.z_topo = self.z_base + m["h"]
        self.z_pilar = max(0.0, self.z_topo) + 0.30
        self.concreto = [tronco(self.a, self.b, self.z_base, self.a, self.b,
                                self.z_aba, COR_CONCRETO, "aba")]
        if m["h"] > m["h0"] + 1e-6:
            self.concreto.append(tronco(self.a, self.b, self.z_aba, m["at"],
                                        m["bt"], self.z_topo, COR_CONCRETO,
                                        "tronco"))
        self.pilar = tronco(m["ap"], m["bp"], self.z_topo, m["ap"], m["bp"],
                            self.z_pilar, misturar(COR_CONCRETO, "#7C8684", 0.35),
                            "pilar")
        self.barras = [com_dobras(b) for b in self._barras()]
        self.camadas = self._camadas()

    def _camadas(self) -> list[dict]:
        """Camadas do perfil com a cor de cada uma; sem perfil, solo único."""
        origem = self.m.get("camadas") or [
            {"nome": "Solo", "tipo": "granular", "z_topo": 0.0,
             "z_base": self.m["hf"] + 3 * max(self.a, self.b)}]
        usadas: dict[str, int] = {}
        saida = []
        for c in origem:
            tons = CORES_SOLO.get(c["tipo"], CORES_SOLO["granular"])
            n = usadas.get(c["tipo"], 0)
            usadas[c["tipo"]] = n + 1
            saida.append({**c, "cor": tons[n % len(tons)]})
        return saida

    def faixas(self, z_fundo: float) -> list[tuple[float, float, str]]:
        """(z de baixo, z de cima, cor) de baixo para cima, até `z_fundo`.
        Abaixo do nível d'água a cor da camada puxa para o azul."""
        na = self.m.get("nivel_agua")
        saida = []
        for c in reversed(self.camadas):
            z1, z0 = -c["z_topo"], max(-c["z_base"], z_fundo)
            if c is self.camadas[-1]:
                z0 = z_fundo
            if z1 - z0 <= 1e-4:
                continue
            molhada = misturar(c["cor"], COR_AGUA, 0.38)
            if na is None or -na <= z0:
                saida.append((z0, z1, c["cor"]))
            elif -na >= z1:
                saida.append((z0, z1, molhada))
            else:
                saida += [(z0, -na, molhada), (-na, z1, c["cor"])]
        return saida

    @property
    def embutido(self) -> float:
        """Altura do arranque dentro da sapata, do topo dela até a malha."""
        return self.z_topo - self.z_malha

    def _barras(self) -> list[Barra]:
        m, cob = self.m, self.m["cobrimento"]
        barras: list[Barra] = []
        ar = {x["direcao"]: x for x in m["armaduras"]}
        phi_x = ar["X"]["phi_mm"] / 1000 if "X" in ar else 0.0
        phis = {d: x["phi_mm"] / 1000 for d, x in ar.items()}
        self.z_malha = self.z_base + cob + sum(phis.values())
        for direcao, x in ar.items():
            phi, dobra = x["phi_mm"] / 1000, x.get("gancho", 0.0)
            em_x = direcao == "X"
            comp, larg = (self.a, self.b) if em_x else (self.b, self.a)
            z = self.z_base + cob + (0.0 if em_x else phi_x) + phi / 2
            meio = comp / 2 - cob - phi / 2     # eixo; a face fica no cobrimento
            # A primeira barra apoia onde a outra direção ainda é reta: mais
            # para fora, atravessaria a dobra dela.
            outra = phis.get("Y" if em_x else "X", 0.0)
            util = larg - 2 * (cob + (RAIO_DOBRA + 0.5) * outra + phi / 2)
            for i in range(x["n"]):
                t = -util / 2 + util * i / max(x["n"] - 1, 1)
                linha = [(-meio, z), (meio, z)]
                if dobra > 0:
                    ponta = z - phi / 2 + dobra
                    linha = [(-meio, ponta), *linha, (meio, ponta)]
                barras.append(Barra(tuple(
                    (s, t, h) if em_x else (t, s, h) for s, h in linha),
                    phi, direcao))
        phi = m.get("phi_arranque_mm", 0.0) / 1000
        if phi > 0:
            # A quantidade não é dado de projeto: mostram-se as de canto.
            dx, dy = (max(lado / 2 - cob - phi / 2, lado / 4)
                      for lado in (m["ap"], m["bp"]))
            pe = m.get("pe_arranque") or 0.0
            for sx in (-1, 1):
                for sy in (-1, 1):
                    x, y = sx * dx, sy * dy
                    linha = [(x, y, self.z_malha),
                             (x, y, self.z_pilar + SOBRA_ARRANQUE)]
                    if pe:
                        # Para fora e na direção X: atravessa as barras de cima
                        # da malha, e por isso fica apoiado nelas.
                        z = self.z_malha + phi / 2
                        linha[:1] = [(x + sx * (pe - phi / 2), y, z), (x, y, z)]
                    barras.append(Barra(tuple(linha), phi, "arranque"))
        return barras

    def legenda(self) -> list[tuple[str, str]]:
        """(cor, texto) das camadas e das barras."""
        itens = [(c["cor"],
                  f"{c['nome']} ({c['z_topo']:.2f} a {c['z_base']:.2f} m)")
                 for c in self.camadas]
        na = self.m.get("nivel_agua")
        if na is not None:
            itens.append((COR_AGUA, f"Abaixo do N.A. ({na:.2f} m)"))
        return itens + self.legenda_barras()

    def legenda_barras(self) -> list[tuple[str, str]]:
        itens = [(CORES_ARMADURA[x["direcao"]],
                  f"{x['direcao']}: {x['n']} Ø {x['phi_mm']:g}"
                  + (f" c/ {x['espacamento'] * 100:.0f} cm"
                     if x.get("espacamento") else ""))
                 for x in self.m["armaduras"]]
        if self.m.get("phi_arranque_mm"):
            pe = self.m.get("pe_arranque")
            itens.append((CORES_ARMADURA["arranque"],
                          f"Arranques Ø {self.m['phi_arranque_mm']:g}"
                          + (f", pé de {pe * 100:g} cm" if pe else "")))
        return itens
