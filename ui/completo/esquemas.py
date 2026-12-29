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
        if yb - ya >= 15:
            nspt = "" if camada.nspt is None else f"   N_SPT {camada.nspt:g}"
            c.create_text(x0 + 12, (ya + yb) / 2, anchor="w", fill=tema.TEXTO,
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
        c.create_text(cx + 90, y, anchor="w", fill=tema.PETROLEO_ESCURO,
                      text=f"base em h_f = {hf:g} m", font=tema.FONTE_SECAO)
    c.create_text(x0, 10, anchor="w", fill=tema.TEXTO_FRACO,
                  font=tema.FONTE_PEQUENA,
                  text="Profundidades em escala; a sapata é só ilustrativa.")
