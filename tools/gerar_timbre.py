"""Embute o timbre da Veiga em ui/completo/timbre_dados.py.

O memorial leva o brasão no cabeçalho e a marca-d'água no fundo da folha. As
duas imagens (paleta de cores, fundo branco, sem transparência, para entrarem
direto no PDF) ficam em ui/completo/arte. Só é preciso rodar ao trocá-las:
    python tools/gerar_timbre.py
"""
from __future__ import annotations

import base64
import textwrap
from pathlib import Path

PASTA = Path(__file__).resolve().parents[1] / "ui" / "completo"

saida = ['"""Gerado por tools/gerar_timbre.py — não editar à mão."""', "",
         "DADOS: dict[str, str] = {"]
for nome in ("brasao", "marca"):
    b64 = base64.b64encode((PASTA / "arte" / f"timbre-{nome}.png").read_bytes())
    saida += [f'    "{nome}": (',
              *(f'        "{x}"' for x in textwrap.wrap(b64.decode(), 72)), "    ),"]
(PASTA / "timbre_dados.py").write_text("\n".join([*saida, "}", ""]), "utf-8")
