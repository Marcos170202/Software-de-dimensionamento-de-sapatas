"""
cena3d.py
---------
Vista 3D da sapata: fundo branco, uma cor por camada de solo, concreto sólido
aberto por um corte e as barras em volume, com as dobras. Aproveita do núcleo a
câmera, o giro com o mouse e o reaproveitamento de itens do canvas.

O canto aberto é sempre o que está virado para quem olha, e os dois planos de
corte andam (`mover_corte`). A pintura vai do fundo para a frente: o que resta
depois do corte são dois blocos, e as barras expostas ficam na frente deles.
"""
from __future__ import annotations

import math
from itertools import pairwise
from tkinter import font as tkfont

from calc_core.sapata_isolada.visual3d import Visualizador3D

from . import tema
from .peca import (
    COR_CONCRETO,
    COR_CONTORNO,
    CORES_ARMADURA,
    SOBRA_ARRANQUE,
    Barra,
    Peca,
    Ponto,
    Solido,
    aparar,
    cortar,
    misturar,
    normal,
    secao,
    tronco,
)
from .pintura_suave import pool_de

LUZ = (-0.45, -0.62, 0.64)
FONTE_COTA = ("Segoe UI Semibold", 9)
PITCH_PLANTA = 1.4
LUZ_TELA = (-0.45, -0.89)
# (largura e deslocamento em fração da bitola, cor misturada, quanto dela)
FAIXAS_BARRA = ((None, 0.0, "#10191A", 0.62), (1.0, 0.0, "#10191A", 0.28),
                (0.74, 0.11, "#10191A", 0.0), (0.42, 0.19, "#ffffff", 0.30),
                (0.15, 0.25, "#ffffff", 0.74))
ISO = (-0.72, 0.50)
AFASTAMENTO = 0.12       # das cotas ao bloco, em fração do lado maior
PASSO_BARRA = 0.14      # comprimento de cada trecho, para ordenar por distância


class Cena3D(Visualizador3D):
    def __init__(self, canvas) -> None:
        self.peca: Peca | None = None
        self.corte = [0.0, 0.0]     # x do plano do corte Y, y do plano do corte X
        self._em_ponta: list[Barra] = []
        self.vista_de_corte = ""    # "X" ou "Y": tira toda a metade da frente
        self._medidor_cota = tkfont.Font(root=canvas, font=FONTE_COTA)
        super().__init__(canvas)
        self.pool = pool_de(canvas)
        self.opcoes["concreto"] = True
        self.yaw, self.pitch = ISO
        canvas.bind("<B1-Motion>", self._largar_vista_de_corte, add="+")

    def _largar_vista_de_corte(self, _evento) -> None:
        self.vista_de_corte = ""

    # ------------------------------------------------------------- câmera
    @property
    def pitch(self) -> float:
        return self._pitch

    @pitch.setter
    def pitch(self, valor: float) -> None:
        self._pitch = max(0.0, valor)       # nunca por baixo do terreno

    def _eixos(self) -> tuple[float, float, float, float]:
        return (math.cos(self.yaw), math.sin(self.yaw), math.cos(self.pitch),
                math.sin(self.pitch))

    def projetar(self, p: Ponto) -> tuple[float, float, float]:
        """Vista de cima. A `projetar` do núcleo, com esta inclinação, mostra a
        peça por baixo."""
        largura, altura = self._dim()
        cy, sy, cp, sp = self._eixos()
        x, y, z = (p[i] - self.alvo[i] for i in range(3))
        fundo = x * sy + y * cy
        d = fundo * cp - z * sp + self.dist
        f = self.focal / max(d, 0.08)
        return (largura / 2 + (x * cy - y * sy) * f,
                altura / 2 - (fundo * sp + z * cp) * f, d)

    def _olho(self) -> Ponto:
        cy, sy, cp, sp = self._eixos()
        return tuple(self.alvo[i] - self.dist * v
                     for i, v in enumerate((sy * cp, cy * cp, -sp)))

    def _frente(self) -> tuple[int, int]:
        """Lado de x e de y virado para quem olha."""
        _, sy, _, _ = self._eixos()
        return (1 if sy <= 0 else -1), (-1 if math.cos(self.yaw) >= 0 else 1)

    # ----------------------------------------------------------- dimensões
    def _bloco(self) -> tuple[float, float, float]:
        """Meias larguras e fundo do bloco desenhado."""
        p = self.peca
        if not self.opcoes["solo"] or self.pitch > PITCH_PLANTA:
            return p.a / 2, p.b / 2, p.z_base
        folga = 0.18 * max(p.a, p.b)
        return (p.a / 2 + folga, p.b / 2 + folga,
                p.z_base - 0.30 * min(p.a, p.b))

    _lados = 190        # largura reservada para os textos dos dois lados

    def _cantos(self) -> list[Ponto]:
        """Pontos que têm de caber na tela."""
        ex, ey, zf = self._bloco()
        o = AFASTAMENTO * max(self.peca.a, self.peca.b)
        zt = self.peca.z_pilar + SOBRA_ARRANQUE
        sx, sy = self._frente()
        alto = 0.0 if self.opcoes["solo"] else self.peca.z_aba
        cantos = [(i * ex, j * ey, z) for i in (-1, 1) for j in (-1, 1)
                  for z in (zf, alto)] + [(0.0, 0.0, zt)]
        if self.opcoes["cotas"]:
            cantos += [(k * self.peca.a / 2, sy * (ey + o), zf) for k in (-1, 1)]
            cantos += [(sx * (ex + o), k * self.peca.b / 2, zf) for k in (-1, 1)]
            cantos += [(k * (ex + o), -k * sx * sy * ey, z)
                       for k in (-1, 1) for z in (zf, alto)]
        return cantos

    def enquadrar(self) -> None:
        if not self.peca:
            return
        largura, altura = self._dim()
        self.focal = min(largura, altura) * 3.2
        cantos = self._cantos()
        zs = [p[2] for p in cantos]
        self.alvo = [0.0, 0.0, (min(zs) + max(zs)) / 2]
        self.dist = 6.0 * max(max(map(abs, p)) for p in cantos)
        util = max(altura - 44, 60)
        cy, sy, cp, _ = self._eixos()
        for _ in range(6):
            pr = [self.projetar(c) for c in cantos]
            xs, ys = [p[0] for p in pr], [p[1] for p in pr]
            k = self.dist / self.focal
            dx = ((min(xs) + max(xs)) - largura) / 2 * k
            dy = (altura - (min(ys) + max(ys))) / 2 * k
            self.alvo[0] += dx * cy
            self.alvo[1] -= dx * sy
            if cp > 0.3:
                self.alvo[2] += dy / cp
            self.dist *= max((max(xs) - min(xs)) / max(largura - self._lados, 60),
                             (max(ys) - min(ys)) / util)
        self._justo = self.dist, list(self.alvo)

    # ------------------------------------------------------------- pintura
    def construir(self) -> None:
        """A cena é montada ao desenhar: depende da câmera e do corte."""

    def definir_modelo(self, m: dict) -> None:
        antes = (self.dist / self._justo[0],
                 [a - b for a, b in zip(self.alvo, self._justo[1], strict=True)]
                 ) if self.peca else None
        self.modelo, self.peca = m, self._montar_peca(m)
        self._ajustar_corte()
        self.enquadrar()
        if antes:           # dado novo não tira o usuário do ponto em que olhava
            self.dist *= antes[0]
            self.alvo = [a + b for a, b in zip(self.alvo, antes[1], strict=True)]
        self.desenhar()

    def _montar_peca(self, m: dict) -> Peca:
        return Peca(m)

    def _ajustar_corte(self) -> None:
        for i, lado in enumerate((self.peca.a, self.peca.b)):
            self.corte[i] = max(-lado / 2, min(lado / 2, self.corte[i]))

    def mover_corte(self, x: float, y: float) -> None:
        self.corte = [x, y]
        if self.peca:
            self._ajustar_corte()
            self.desenhar()

    def alternar(self, chave: str, valor: bool) -> None:
        self.opcoes[chave] = valor
        self.enquadrar()
        self.desenhar()

    def vista(self, nome: str) -> dict:
        self.vista_de_corte = {"frente": "X", "lado": "Y"}.get(nome, "")
        self.yaw, self.pitch = {
            "iso": ISO, "frente": (0.0, 0.0),
            "lado": (-math.pi / 2, 0.0), "topo": (0.0, 1.55)}[nome]
        self.enquadrar()
        self.desenhar()
        return {}

    def desenhar(self) -> None:
        if not self.peca:
            super().desenhar()
            return
        self.pool.iniciar()
        sx, sy = self._frente()
        cx, cy = self.corte
        so_x = self.vista_de_corte == "Y"      # corte Y: some a metade de cá em x
        so_y = self.vista_de_corte == "X"
        self._olho_atual = self._olho()
        # Regiões que ficam, da mais distante para a mais próxima. Cada uma é
        # (cortes que a definem, faces de corte à vista).
        if so_y:
            restos = [([(1, cy, -sy)], [(1, cy, None)])]
            exposta = [(1, cy, sy)]
        elif so_x:
            restos = [([(0, cx, -sx)], [(0, cx, None)])]
            exposta = [(0, cx, sx)]
        else:
            restos = [([(0, cx, -sx)], [(0, cx, (1, cy, sy))]),
                      ([(0, cx, sx), (1, cy, -sy)], [(1, cy, (0, cx, sx))])]
            exposta = [(0, cx, sx), (1, cy, sy)]
        planta = self.pitch > PITCH_PLANTA
        for cortes, tampas in restos if not planta else []:
            if self.opcoes["solo"]:
                self._solo(cortes, tampas)
            self._concreto(cortes, tampas)
        cheio = self.opcoes["concreto"] and not planta
        if not cheio:
            self._arestas_do_concreto()
        if self.opcoes["armaduras"]:
            self._barras(exposta if cheio else [])
        if self.opcoes["cotas"]:
            self._cotas_limpas(sx, sy)
        self.pool.finalizar()

    # -------------------------------------------------------------- sólidos
    def _tom(self, cor: str, n: Ponto) -> str:
        luz = sum(a * b for a, b in zip(n, LUZ))
        return misturar(cor, "#ffffff", 0.32 * luz) if luz > 0 else misturar(
            cor, "#2A3331", 0.20 * -luz)

    def _face(self, face, n: Ponto, cor: str, contorno: str = "") -> None:
        olho = self._olho_atual
        if sum(n[i] * (olho[i] - face[0][i]) for i in range(3)) <= 1e-9:
            return
        pontos = [v for p in face for v in self.projetar(p)[:2]]
        tom = self._tom(cor, n)
        self.pool.poligono(pontos, tom, contorno or tom)

    def _aparado(self, s: Solido | None, cortes) -> Solido | None:
        for eixo, c, lado in cortes:
            if s is None:
                return None
            s = cortar(s, eixo, c, lado)
        return s

    def _pintar(self, s: Solido, cortes, tampas, cor: str, contorno: str,
                so_tampas: bool = False) -> None:
        """Faces de fora do pedaço e, por cima, as de corte com contorno."""
        planos = {(e, c) for e, c, _ in cortes}
        pedaco = None if so_tampas else self._aparado(s, cortes)
        if pedaco:
            centro = pedaco.centro
            for f in pedaco.faces:
                if any(all(abs(p[e] - c) < 1e-6 for p in f) for e, c in planos):
                    continue
                self._face(f, normal(f, centro), cor)
                for p, q in zip(f, (*f[1:], f[0])) if contorno else ():
                    if any(abs(p[e] - c) < 1e-6 and abs(q[e] - c) < 1e-6
                           for e, c in planos):
                        continue        # emenda entre os pedaços, não aresta
                    n = normal(f, centro)
                    olho = self._olho_atual
                    if sum(n[i] * (olho[i] - p[i]) for i in range(3)) > 1e-9:
                        self._traco(p, q, contorno)
        for eixo, c, limite in tampas:
            f = secao(s, eixo, c)
            if f and limite:
                f = aparar(f, *limite)
            if not f:
                continue
            lado = next(-ld for e, k, ld in cortes if (e, k) == (eixo, c))
            n = tuple(float(lado) if i == eixo else 0.0 for i in range(3))
            self._face(f, n, cor, contorno)

    def _traco(self, p: Ponto, q: Ponto, cor: str, largura: float = 1,
               tracejado=None) -> None:
        a, b = self.projetar(p), self.projetar(q)
        self.pool.linha(a[0], a[1], b[0], b[1], cor, largura, tracejado)

    def _solo(self, cortes, tampas) -> None:
        ex, ey, zf = self._bloco()
        for z0, z1, cor in self.peca.faixas(zf):
            self._pintar(tronco(2 * ex, 2 * ey, z0, 2 * ex, 2 * ey, z1, cor),
                         cortes, tampas, cor, misturar(cor, "#5B4A2C", 0.38))

    def _concreto(self, cortes, tampas) -> None:
        cheio = self.opcoes["concreto"]
        for s in (*self.peca.concreto, self.peca.pilar):
            cor = s.cor if cheio else misturar(s.cor, "#ffffff", 0.6)
            enterrado = acima = s
            if self.opcoes["solo"]:
                enterrado, acima = cortar(s, 2, 0.0, -1), cortar(s, 2, 0.0, 1)
                if enterrado:
                    self._pintar(enterrado, cortes, tampas, cor, COR_CONTORNO,
                                 so_tampas=True)
            if acima and (cheio or self.opcoes["solo"]):
                self._pintar(acima, cortes, tampas, cor, COR_CONTORNO)

    def _arestas_do_concreto(self) -> None:
        """Concreto transparente: só as arestas."""
        for s in (*self.peca.concreto, self.peca.pilar):
            for f in s.faces:
                for p, q in zip(f, (*f[1:], f[0])):
                    if p < q:           # cada aresta aparece em duas faces
                        self._traco(p, q, "#8C9694")

    # --------------------------------------------------------------- barras
    def _barras(self, regiao) -> None:
        trechos = []
        planta = self.pitch > PITCH_PLANTA
        for barra in self.peca.barras:
            if planta and barra.grupo == "arranque":
                self._em_ponta.append(barra)
                continue
            for linha in _dentro(barra, regiao):
                passo = PASSO_BARRA if barra.grupo != "arranque" else 0.6
                for t in _fatiar(linha, passo):
                    pr = [self.projetar(p) for p in t]
                    trechos.append((sum(p[2] for p in pr) / len(pr), pr, barra))
        self._pintar_barras(trechos)
        for barra in self._em_ponta:        # de topo, um círculo
            x, y, d = self.projetar(barra.pontos[-1])
            r = max(4.0, barra.phi * self.focal / d / 2)
            self.pool.poligono(
                [v for k in range(12) for v in (
                    x + r * math.cos(k * math.pi / 6),
                    y + r * math.sin(k * math.pi / 6))],
                CORES_ARMADURA[barra.grupo], "#3B2C08")
        self._em_ponta.clear()

    def _pintar_barras(self, trechos) -> None:
        """Do fundo para a frente, cada barra com sombra e brilho de cilindro:
        faixas cada vez mais claras e estreitas, puxadas para o lado da luz."""
        linha = self.pool.polilinha
        for d, pr, barra in sorted(trechos, key=lambda t: -t[0]):
            cor = CORES_ARMADURA[barra.grupo]
            w = max(3.0, barra.phi * self.focal / max(d, 0.1))
            pontos = [v for p in pr for v in p[:2]]
            dx, dy = pontos[-2] - pontos[0], pontos[-1] - pontos[1]
            m = math.hypot(dx, dy) or 1.0
            nx, ny = -dy / m, dx / m
            if nx * LUZ_TELA[0] + ny * LUZ_TELA[1] < 0:
                nx, ny = -nx, -ny
            for parte, puxa, outra, tom in FAIXAS_BARRA:
                k = w * puxa
                linha([v + k * (ny if i % 2 else nx) for i, v in enumerate(pontos)]
                      if puxa else pontos,
                      misturar(cor, outra, tom),
                      w + 1.3 if parte is None else max(w * parte, 0.7))

    # ---------------------------------------------------------------- cotas
    def _cotas_limpas(self, sx: int, sy: int) -> None:
        """Só quatro medidas, todas fora do bloco; as outras estão nos cortes."""
        p = self.peca
        ex, ey, zf = self._bloco()
        o = AFASTAMENTO * max(p.a, p.b)
        cy, sy_, *_ = self._eixos()
        planta = self.pitch > PITCH_PLANTA
        if planta or abs(cy) > 0.25:
            y = sy * (ey + o)
            self._cota3d((-p.a / 2, y, zf), (p.a / 2, y, zf), f"a = {p.a:.2f} m",
                         (0, sy, 0))
        if planta or abs(sy_) > 0.25:
            x = sx * (ex + o)
            self._cota3d((x, -p.b / 2, zf), (x, p.b / 2, zf), f"b = {p.b:.2f} m",
                         (sx, 0, 0))
        if planta:
            return
        # h_f de um lado do bloco e h do outro, por fora das duas arestas que
        # fazem a silhueta.
        de_lado = abs(sy_) > abs(cy)
        for (kx, ky), z0, z1, texto in (
                ((-sx, sy), 0.0, p.z_base, f"h_f = {p.m['hf']:.2f} m"),
                ((sx, -sy), p.z_base, p.z_topo, f"h = {p.m['h']:.2f} m")):
            x = kx * (ex if de_lado else ex + o)
            y = ky * (ey + o if de_lado else ey)
            self._cota3d((x, y, z0), (x, y, z1), texto,
                         (0, ky, 0) if de_lado else (kx, 0, 0))

    def _cota3d(self, p: Ponto, q: Ponto, texto: str, fora: Ponto) -> None:
        cor = tema.PETROLEO
        a, b = self.projetar(p), self.projetar(q)
        self.pool.linha(a[0], a[1], b[0], b[1], cor)
        m = math.hypot(b[0] - a[0], b[1] - a[1]) or 1.0
        tx, ty = (b[0] - a[0]) / m, (b[1] - a[1]) / m
        for e in (a, b):            # traço a 45°, como em prancha
            dx, dy = (tx - ty) * 3.5, (ty + tx) * 3.5
            self.pool.linha(e[0] - dx, e[1] - dy, e[0] + dx, e[1] + dy, cor, 2)
        # Texto do lado de fora, afastado o bastante para não tocar a linha.
        meio = tuple((p[i] + q[i]) / 2 for i in range(3))
        s = self.projetar(meio)
        f = self.projetar(tuple(meio[i] + fora[i] * 0.2 for i in range(3)))
        nx, ny = -ty, tx
        if nx * (f[0] - s[0]) + ny * (f[1] - s[1]) < 0:
            nx, ny = -nx, -ny
        dist = (abs(nx) * self._medidor_cota.measure(texto) / 2
                + abs(ny) * 7 + 6)
        self.pool.texto(s[0] + nx * dist, s[1] + ny * dist, texto, cor, FONTE_COTA)


def _dentro(barra: Barra, regiao) -> list[list[Ponto]]:
    """Trechos contínuos da barra dentro da região aberta pelo corte."""
    linhas: list[list[Ponto]] = []
    for p, q in pairwise(barra.pontos):
        t0, t1 = 0.0, 1.0
        for eixo, c, lado in regiao:
            dp, dq = lado * (p[eixo] - c), lado * (q[eixo] - c)
            if dp < 0 and dq < 0:
                t1 = -1.0
            elif dp < 0:
                t0 = max(t0, dp / (dp - dq))
            elif dq < 0:
                t1 = min(t1, dp / (dp - dq))
        if t1 - t0 <= 1e-9:
            continue
        a, b = (tuple(p[i] + (q[i] - p[i]) * t for i in range(3))
                for t in (t0, t1))
        if linhas and max(abs(linhas[-1][-1][i] - a[i]) for i in range(3)) < 1e-9:
            linhas[-1].append(b)
        else:
            linhas.append([a, b])
    return linhas


def _fatiar(linha: list[Ponto], tamanho: float) -> list[list[Ponto]]:
    """Divide a linha em trechos curtos sem separar as dobras."""
    saida, atual = [], [linha[0]]
    andado = 0.0
    for p, q in pairwise(linha):
        comp = sum((q[i] - p[i]) ** 2 for i in range(3)) ** 0.5
        pos = 0.0
        while comp - pos > 1e-9:
            passo = min(tamanho - andado, comp - pos)
            pos += passo
            andado += passo
            atual.append(tuple(p[i] + (q[i] - p[i]) * pos / comp
                               for i in range(3)))
            if andado >= tamanho - 1e-9 and comp - pos > 0.03:
                saida.append(atual)
                atual, andado = [atual[-1]], 0.0
            elif andado >= tamanho - 1e-9:
                andado = 0.0
    if len(atual) > 1:
        saida.append(atual)
    return saida


ALTURA_PILAR = 0.45         # do pilar mostrado na cena da armação, em metros
CORPO, MIUDO = ("Segoe UI Semibold", 10), ("Segoe UI", 9)


def detalhe_do_arranque(p: Peca) -> str:
    pe = p.m.get("pe_arranque")
    return (f"{p.embutido * 100:.0f} cm dentro da sapata"
            + (f", pé de {pe * 100:g} cm" if pe else ", sem pé"))


class CenaArmacao(Cena3D):
    """Só o aço, com o concreto em vidro. Cada posição tem a sua chamada e
    `separar` afasta as camadas para vê-las uma a uma."""

    @property
    def _lados(self) -> int:
        return 430 if self.opcoes["chamadas"] else 60

    def __init__(self, canvas) -> None:
        super().__init__(canvas)
        self.opcoes.update(solo=False, chamadas=True, X=True, Y=True,
                           arranque=True)
        self.separacao = 0.0
        self._medidores = {f: tkfont.Font(root=canvas, font=f)
                           for f in (CORPO, MIUDO)}

    def _montar_peca(self, m: dict) -> Peca:
        p = Peca(m)
        # O pilar inteiro deixaria a malha pequena: mostra-se o pé dele.
        p.z_pilar = min(p.z_pilar, p.z_topo + ALTURA_PILAR)
        p.pilar = tronco(m["ap"], m["bp"], p.z_topo, m["ap"], m["bp"], p.z_pilar,
                         p.pilar.cor, "pilar")
        topo = p.z_pilar + SOBRA_ARRANQUE
        p.barras = [b if b.grupo != "arranque" else Barra(
            (*b.pontos[:-1], (*b.pontos[-1][:2], topo)), b.phi, b.grupo)
            for b in p.barras]
        return p

    def separar(self, quanto: float) -> None:
        """`quanto` de 0 (na posição) a 1."""
        self.separacao = quanto
        self.enquadrar()
        self.desenhar()

    def _subida(self, grupo: str) -> float:
        passo = 0.26 * max(self.peca.a, self.peca.b) * self.separacao
        return {"X": 0.0, "Y": passo, "arranque": 2 * passo}[grupo]

    def _visiveis(self) -> list[Barra]:
        saida = []
        for b in self.peca.barras:
            if self.opcoes[b.grupo]:
                dz = self._subida(b.grupo)
                saida.append(b if not dz else Barra(
                    tuple((x, y, z + dz) for x, y, z in b.pontos), b.phi, b.grupo))
        return saida

    def _cantos(self) -> list[Ponto]:
        p = self.peca
        return [(i * p.a / 2, j * p.b / 2, z) for i in (-1, 1) for j in (-1, 1)
                for z in (p.z_base, p.z_aba + self._subida("Y"))] + [
            (0.0, 0.0, p.z_pilar + SOBRA_ARRANQUE + self._subida("arranque"))]

    def desenhar(self) -> None:
        if not self.peca:
            self.pool.iniciar()
            self.pool.finalizar()
            return
        self.pool.iniciar()
        self._olho_atual = self._olho()
        solidos = (*self.peca.concreto, self.peca.pilar)
        if self.opcoes["concreto"]:
            self._vidro(solidos, atras=True)
        barras = self._visiveis()
        trechos = []
        for b in barras:
            passo = PASSO_BARRA if b.grupo != "arranque" else 0.3
            for t in _fatiar(list(b.pontos), passo):
                pr = [self.projetar(q) for q in t]
                trechos.append((sum(q[2] for q in pr) / len(pr), pr, b))
        self._pintar_barras(trechos)
        if self.opcoes["concreto"]:
            self._vidro(solidos, atras=False)
        if self.opcoes["chamadas"]:
            self._chamadas(barras)
        self.pool.finalizar()

    def _vidro(self, solidos, atras: bool) -> None:
        """As faces de trás antes das barras; as da frente, por cima, quase
        transparentes."""
        olho = self._olho_atual
        for s in solidos:
            for f in s.faces:
                n = normal(f, s.centro)
                de_frente = sum(n[i] * (olho[i] - f[0][i]) for i in range(3)) > 0
                if de_frente == atras:
                    continue
                self.pool.poligono([v for q in f for v in self.projetar(q)[:2]],
                                   self._tom(COR_CONCRETO, n),
                                   "#B9C1BF" if atras else "#7F8B89", 1,
                                   alfa=0.55 if atras else 0.13)

    # ------------------------------------------------------------- chamadas
    def _textos(self) -> dict[str, tuple[str, str]]:
        m = self.peca.m
        textos = {}
        for n, x in enumerate(m["armaduras"], 1):
            textos[x["direcao"]] = (
                f"N{n}   {x['n']} Ø {x['phi_mm']:g} c/ {x['espacamento'] * 100:.0f} cm",
                f"direção {x['direcao']}, C = {x['comprimento']:.2f} m")
        textos["arranque"] = (f"Arranques Ø {m.get('phi_arranque_mm', 0):g}",
                              detalhe_do_arranque(self.peca))
        return textos

    def _chamadas(self, barras: list[Barra]) -> None:
        """Texto na margem e uma linha até a barra: N1 à direita, N2 à
        esquerda, arranques em cima."""
        largura, altura = self._dim()
        textos = self._textos()
        for grupo, lado in (("X", 1), ("Y", -1), ("arranque", 1)):
            pontos = [self.projetar(q)[:2] for b in barras if b.grupo == grupo
                      for q in (b.pontos if grupo != "arranque" else b.pontos[-1:])]
            if not pontos:
                continue
            x, y = max(pontos, key=lambda q: lado * q[0])
            titulo, detalhe = textos[grupo]
            w = max(self._medidores[CORPO].measure(titulo),
                    self._medidores[MIUDO].measure(detalhe))
            # Fica junto do desenho, sem sair da tela.
            x1 = x + lado * 34
            x1 = min(x1, largura - w - 14) if lado > 0 else max(x1, w + 14)
            y1 = min(max(y - 20, 22), altura - 24)
            cor = CORES_ARMADURA[grupo]
            self.pool.polilinha([x, y, x1, y1, x1 + lado * w, y1], cor, 1.2)
            r = 3.2
            self.pool.poligono([v for k in range(12) for v in (
                x + r * math.cos(k * math.pi / 6), y + r * math.sin(k * math.pi / 6))],
                cor, "#ffffff")
            ancora = "w" if lado > 0 else "e"
            self.pool.texto(x1, y1 - 9, titulo, misturar(cor, "#000000", 0.25),
                            CORPO, ancora)
            self.pool.texto(x1, y1 + 9, detalhe, tema.TEXTO_FRACO, MIUDO, ancora)
