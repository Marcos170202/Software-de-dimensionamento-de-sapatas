"""
Monta a versão web do SAPATA-7 numa pasta, pronta para publicar.

    python tools/montar_web.py SAIDA --pyodide PASTA

PASTA é a do pacote npm `pyodide` 0.29.3 (`npm pack pyodide@0.29.3`). Os
arquivos dele não ficam no repositório.

A página recebe o código do programa e a biblioteca padrão do Python como
texto, em JSON: onde ela é publicada, arquivo .zip não é servido.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
import zipfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
PAGINA = RAIZ / "ui" / "web" / "pagina"
DO_PYODIDE = ("pyodide.js", "pyodide.asm.js", "pyodide.asm.wasm",
              "pyodide-lock.json")
PROGRAMA = ("calc_core/**/*.py",
            "ui/completo/**/*.py", "ui/web/*.py",
            "ui/web/tk_falso/**/*.py")
# Partes da biblioteca padrão que o programa não usa.
SEM_USO = re.compile(
    r"^(test|idlelib|lib2to3|ensurepip|venv|turtledemo|tkinter|curses|sqlite3|"
    r"distutils|multiprocessing|unittest|wsgiref|xmlrpc|"
    r"dbm|pydoc_data|_pyrepl|turtle\.py|pydoc\.py|doctest\.py|pdb\.py|"
    r"mailbox\.py|imaplib\.py|smtplib\.py|ftplib\.py|poplib\.py|"
    r"cProfile\.py|profile\.py|pstats\.py)")


def _json(registros: list[tuple[str, str]]) -> str:
    return "[\n" + ",\n".join(json.dumps(r, ensure_ascii=False)
                              for r in registros) + "\n]\n"


def programa() -> list[tuple[str, str]]:
    caminhos = sorted({c for padrao in PROGRAMA for c in RAIZ.glob(padrao)})
    return [(c.relative_to(RAIZ).as_posix(), c.read_text(encoding="utf-8"))
            for c in caminhos]


def biblioteca(pyodide: Path) -> list[tuple[str, str]]:
    with zipfile.ZipFile(pyodide / "python_stdlib.zip") as z:
        return [(n, z.read(n).decode("utf-8")) for n in sorted(z.namelist())
                if n.endswith(".py") and not SEM_USO.match(n)]


def montar(saida: Path, pyodide: Path) -> None:
    saida.mkdir(parents=True, exist_ok=True)
    for origem in (*PAGINA.iterdir(), *(pyodide / n for n in DO_PYODIDE)):
        shutil.copy(origem, saida / origem.name)
    (saida / "programa.json").write_text(_json(programa()), encoding="utf-8")
    (saida / "biblioteca.json").write_text(_json(biblioteca(pyodide)),
                                           encoding="utf-8")
    tamanhos = {n: (saida / n).stat().st_size for n in (
        "pyodide.asm.wasm", "biblioteca.json", "programa.json")}
    (saida / "tamanhos.json").write_text(json.dumps(tamanhos) + "\n",
                                         encoding="utf-8")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("saida", type=Path)
    ap.add_argument("--pyodide", type=Path, required=True)
    a = ap.parse_args()
    montar(a.saida, a.pyodide)
    sys.stdout.write("".join(f"{f.stat().st_size:>10} {f.name}\n"
                             for f in sorted(a.saida.iterdir())))
