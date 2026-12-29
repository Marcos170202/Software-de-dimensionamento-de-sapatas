"""
esquemas.py
-----------
Desenhos de apoio das abas de entrada: sentido positivo dos esforços e corte
do terreno. As únicas contas são de escala de tela; as cotas das camadas vêm
de `PerfilGeotecnico.limites()`, do núcleo.
"""
from __future__ import annotations

import math
import tkinter as tk

from calc_core.sapata_isolada.geotecnia import PerfilGeotecnico, TipoSubstrato

from . import tema

CORES_SOLO = {
    TipoSubstrato.GRANULAR: ("#EBD9AE", "#E2CB95"),
    TipoSubstrato.COESIVO: ("#CFA98A", "#C39A79"),
    TipoSubstrato.ROCHA: ("#B9BDBB", "#A9AEAC"),
    TipoSubstrato.ATERRO: ("#D9CDB8", "#CEC0A8"),
}
CONCRETO = "#C9CFCE"
AGUA = "#2E6E8E"


def desenhar_esforcos(c: tk.Canvas) -> None:
    """Sentidos positivos, pela convenção de `acoes.py`: N comprime; e_x =
    My/N e e_y = Mx/N; Hx soma em My e Hy soma em Mx."""
    c.delete("all")
    larg, alt = c.winfo_width(), c.winfo_height()
    if larg < 50:
        return
    k = max(1.0, min(1.7, larg / 900, (alt - 30) / 220))
    seta = {"arrow": "last", "width": 3, "arrowshape": (12, 14, 5)}
    for cx, eixo, h, m in ((larg * 0.27, "X", "Hx", "My"),
                           (larg * 0.73, "Y", "Hy", "Mx")):
        y = alt / 2 + 10 * k

        def p(*xy, cx=cx, y=y):
            return [(cx if i % 2 == 0 else y) + v * k for i, v in enumerate(xy)]

        c.create_text(cx, 14, text=f"Vista no plano {eixo}Z",
                      fill=tema.PETROLEO_ESCURO, font=tema.FONTE_SECAO)
        c.create_line(*p(-190, 62, 190, 62), fill=tema.BORDA, width=2)
        c.create_polygon(*p(-110, 62, 110, 62, 110, 40, 24, 0, -24, 0, -110, 40),
                         fill=CONCRETO, outline=tema.PETROLEO, width=2)
        c.create_line(*p(0, -78, 0, -2), fill=tema.PETROLEO, **seta)
        c.create_line(*p(28, 0, 104, 0), fill=tema.OURO_TEXTO, **seta)
        # Horário nesta vista: comprime mais o lado positivo do eixo.
        arco = [v for g in range(150, 25, -5) for v in (
            52 * math.cos(math.radians(g)), -52 * math.sin(math.radians(g)))]
        c.create_line(*p(*arco), fill=tema.VERMELHO, smooth=True, **seta)
        c.create_line(*p(140, 50, 180, 50), arrow="last",
                      fill=tema.TEXTO_FRACO, width=2)
        for texto, x, dy, lado, cor in (
                ("N", -7, -72, "e", tema.PETROLEO),
                (h, 110, 0, "w", tema.OURO_TEXTO),
                (m, 54, -38, "w", tema.VERMELHO),
                (f"+{eixo}", 184, 50, "w", tema.TEXTO_FRACO)):
            c.create_text(*p(x, dy), text=texto, anchor=lado, fill=cor,
                          font=tema.FONTE_SECAO)
    c.create_text(larg / 2, alt - 14, fill=tema.TEXTO_FRACO, text=(
        "N positivo comprime a sapata. My e Hx positivos carregam mais o lado "
        "+X; Mx e Hy positivos, o lado +Y."), width=larg - 40)


def _cota(c: tk.Canvas, x0: float, y0: float, x1: float, y1: float,
          texto: str, ativa: bool, a_esquerda: bool = False) -> None:
    """Linha de cota com setas; em destaque enquanto o campo é editado."""
    cor, esp = (tema.VERMELHO, 3) if ativa else (tema.PETROLEO, 1)
    fonte = ("Segoe UI", 12, "bold") if ativa else tema.FONTE_SECAO
    c.create_line(x0, y0, x1, y1, arrow="both", fill=cor, width=esp)
    if y0 == y1:
        c.create_text((x0 + x1) / 2, y0 + 12, text=texto, fill=cor, font=fonte)
    else:
        c.create_text(x0 + (-9 if a_esquerda else 9), (y0 + y1) / 2, text=texto,
                      fill=cor, font=fonte, anchor="e" if a_esquerda else "w")


def desenhar_geometria(c: tk.Canvas, medidas: dict[str, float | None],
                       imposta: bool, ativa: str | None) -> None:
    """Planta e corte. Sem as medidas da sapata o contorno sai tracejado e só
    com os símbolos, porque quem as define é o cálculo."""
    c.delete("all")
    larg, alt = c.winfo_width(), c.winfo_height()
    if larg < 50:
        return
    ap, bp = medidas["a_p"], medidas["b_p"]
    if not ap or not bp:
        c.create_text(larg / 2, alt / 2, fill=tema.TEXTO_FRACO,
                      text="Informe os dois lados do pilar para ver o croqui.")
        return

    def texto(cota: str, simbolo: str) -> str:
        valor = medidas.get(cota)
        return f"{simbolo} = {valor:g} m" if valor else simbolo

    a, b, h, h0 = (medidas.get(k) for k in ("a", "b", "h", "h0"))
    real = bool(imposta and a and b)
    if not real:
        a, b = 4.2 * max(ap, bp), 4.2 * max(ap, bp)
    traco = {} if real else {"dash": (6, 4)}
    fundo = tema.PETROLEO_FUNDO if real else tema.FUNDO_PAINEL
    # Lado a lado; em tela estreita, a planta em cima e o corte embaixo.
    if larg < 560:
        meia, divisa = larg, alt * 0.55
        cx, cx_corte, fim, comeco = larg / 2 - 10, larg / 2, divisa, divisa
    else:
        meia = larg * 0.5
        cx, cx_corte, fim, comeco = larg * 0.25, larg * 0.74, alt, 0
    c.create_text(cx, 13, text="Planta", font=tema.FONTE_SECAO,
                  fill=tema.PETROLEO_ESCURO)
    c.create_text(cx_corte, comeco + 13, text="Corte na direção X",
                  font=tema.FONTE_SECAO, fill=tema.PETROLEO_ESCURO)

    # planta
    cy = fim / 2
    k = min((meia - 200) / max(a, ap), (fim - 100) / max(b, bp))
    dx, dy, px, py = a * k / 2, b * k / 2, ap * k / 2, bp * k / 2
    c.create_rectangle(cx - dx, cy - dy, cx + dx, cy + dy, fill=fundo,
                       outline=tema.PETROLEO, width=2, **traco)
    c.create_rectangle(cx - px, cy - py, cx + px, cy + py, fill="#9AA5A4",
                       outline=tema.PETROLEO_ESCURO, width=2)
    _cota(c, cx - dx, cy + dy + 12, cx + dx, cy + dy + 12, texto("a", "a"),
          ativa == "a")
    _cota(c, cx + dx + 12, cy - dy, cx + dx + 12, cy + dy, texto("b", "b"),
          ativa == "b")
    _cota(c, cx - px, cy + py + 8, cx + px, cy + py + 8, texto("a_p", "a_p"),
          ativa == "a_p")
    _cota(c, cx + px + 8, cy - py, cx + px + 8, cy + py,
          texto("b_p", "b_p") if dx - px > 100 else "b_p",
          ativa == "b_p")
    ox, oy = 26, fim - 26
    c.create_line(ox, oy, ox + 34, oy, arrow="last", fill=tema.TEXTO_FRACO,
                  width=2)
    c.create_line(ox, oy, ox, oy - 34, arrow="last", fill=tema.TEXTO_FRACO,
                  width=2)
    c.create_text(ox + 42, oy, text="X", fill=tema.TEXTO_FRACO)
    c.create_text(ox, oy - 43, text="Y", fill=tema.TEXTO_FRACO)

    # corte
    cx, base = cx_corte, alt - 46
    altura = h if real and h else 0.28 * a
    aba = h0 if real and h0 and h0 < altura else altura * 0.42
    k = min((meia - 220) / a, (alt - comeco - 120) / (altura * 1.5))
    dx, px = a * k / 2, min(ap, a) * k / 2
    topo, meio = base - altura * k, base - aba * k
    c.create_rectangle(cx - px, comeco + 28, cx + px, topo, fill="#9AA5A4",
                       outline=tema.PETROLEO_ESCURO, width=2)
    ombro = min(px + 6, dx)
    c.create_polygon(cx - dx, base, cx + dx, base, cx + dx, meio, cx + ombro,
                     topo, cx - ombro, topo, cx - dx, meio, fill=fundo,
                     outline=tema.PETROLEO, width=2, **traco)
    _cota(c, cx - dx, base + 12, cx + dx, base + 12, texto("a", "a"),
          ativa == "a")
    _cota(c, cx + dx + 14, meio, cx + dx + 14, base, texto("h0", "h_0"),
          ativa == "h0")
    _cota(c, cx - dx - 14, topo, cx - dx - 14, base, texto("h", "h"),
          ativa == "h", a_esquerda=True)
    c.create_line(cx - dx - 20, topo, cx - ombro, topo, fill=tema.BORDA,
                  dash=(3, 3))
    if not real:
        c.create_text(larg / 2, alt - 9, fill=tema.TEXTO_FRACO, text=(
            "Preencha a, b e h para ver a sapata em escala." if imposta else
            "Tracejado: a, b, h e h_0 saem do dimensionamento (F5)."))


def desenhar_terreno(c: tk.Canvas, perfil: PerfilGeotecnico,
                     hf: float | None) -> None:
    c.delete("all")
    larg, alt = c.winfo_width(), c.winfo_height()
    if larg < 50:
        return
    if not perfil.camadas:
        c.create_text(larg / 2, alt / 2, fill=tema.TEXTO_FRACO, text=(
            "Adicione as camadas do perfil para ver o corte do terreno."))
        return
    topo, x0, x1 = 34, 64, larg - 24
    na = perfil.nivel_agua
    fundo = max(perfil.profundidade_total, hf or 0.0)
    escala = (alt - topo - 14) / fundo
    for i, (z0, z1, camada) in enumerate(perfil.limites()):
        ya, yb = topo + z0 * escala, topo + z1 * escala
        c.create_rectangle(x0, ya, x1, yb, outline=tema.BORDA,
                           fill=CORES_SOLO[camada.tipo][i % 2])
        c.create_text(x0 - 8, yb, text=f"{z1:.2f}", anchor="e",
                      fill=tema.TEXTO_FRACO, font=tema.FONTE_PEQUENA)
        if yb - ya >= 11:       # camada fina: letra menor, mas com nome
            nspt = "" if camada.nspt is None else f"   N_SPT {camada.nspt:g}"
            c.create_text(x0 + 12, (ya + yb) / 2, anchor="w", fill=tema.TEXTO,
                          font=tema.FONTE if yb - ya >= 15 else ("Segoe UI", 7),
                          text=f"{camada.nome}  ({camada.tipo.value}){nspt}")
    c.create_line(x0 - 6, topo, x1 + 6, topo, fill=tema.PETROLEO_ESCURO, width=3)
    c.create_text(x0 - 8, topo, text="0.00 m", anchor="e",
                  fill=tema.TEXTO_FRACO, font=tema.FONTE_PEQUENA)
    if na is not None and 0 <= na <= fundo:
        y = topo + na * escala
        c.create_line(x0, y, x1, y, fill=AGUA, width=2, dash=(7, 4))
        c.create_text(x1 - 8, y - 9, anchor="e", fill=AGUA,
                      text=f"N.A. {na:g} m", font=tema.FONTE_SECAO)
    if hf:
        y, cx = topo + hf * escala, larg / 2 + 40
        aba, alto = min(9, y - topo), min(26, y - topo)
        c.create_rectangle(cx - 13, topo - 16, cx + 13, y - alto,
                           fill=CONCRETO, outline=tema.PETROLEO, width=2)
        c.create_polygon(cx - 80, y, cx + 80, y, cx + 80, y - aba, cx + 20,
                         y - alto, cx - 20, y - alto, cx - 80, y - aba,
                         fill=CONCRETO, outline=tema.PETROLEO, width=2)
        estreito = larg < 520       # sem lugar ao lado: o texto vai para baixo
        c.create_text(cx if estreito else cx + 90, y + (11 if estreito else 0),
                      anchor="center" if estreito else "w",
                      fill=tema.PETROLEO_ESCURO,
                      text=f"base em h_f = {hf:g} m", font=tema.FONTE_SECAO)
    c.create_text(x0, 10, anchor="w", fill=tema.TEXTO_FRACO,
                  font=tema.FONTE_PEQUENA,
                  text="Profundidades em escala; a sapata é só ilustrativa.")
