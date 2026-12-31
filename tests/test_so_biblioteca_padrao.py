"""O programa só importa o que o navegador tem.

A versão web roda com a biblioteca padrão do Python e mais nada: um import de
fora impede o programa inteiro de abrir, mesmo que a conta não seja usada.
"""
import ast
import re
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
DO_PROGRAMA = {"calc_core", "ui"}
PODEM = {
    ("openpyxl", "ui/completo/excel_export.py"),
    ("openpyxl", "ui/completo/excel_import.py"),
    # Dentro da função que só a planilha chama.
    ("openpyxl", "ui/completo/simbolos.py"),
    # Dentro de um try: sem a biblioteca, desenha do modo simples.
    ("PIL", "ui/completo/pintura_suave.py"),
}
# tools/montar_web.py não leva estas partes da biblioteca padrão; tkinter tem um
# substituto em ui/web/tk_falso. ssl e lzma não vêm no Pyodide.
_MONTAR = (RAIZ / "tools" / "montar_web.py").read_text(encoding="utf-8")
SEM_USO = re.compile("".join(re.findall(
    r'r"([^"]*)"', _MONTAR.split("SEM_USO = re.compile(")[1].split('")\n')[0] + '"')))
FALTAM_NO_PYODIDE = {"ssl", "lzma"}


def _importados(codigo: str) -> set[str]:
    nomes = set()
    for no in ast.walk(ast.parse(codigo)):
        if isinstance(no, ast.Import):
            nomes |= {apelido.name.split(".")[0] for apelido in no.names}
        elif isinstance(no, ast.ImportFrom) and no.level == 0:
            nomes.add(no.module.split(".")[0])
        elif (isinstance(no, ast.Call) and no.args
              and isinstance(no.args[0], ast.Constant)
              and isinstance(no.args[0].value, str)
              and getattr(no.func, "attr", getattr(no.func, "id", ""))
              in ("import_module", "__import__")
              and not no.args[0].value.startswith(".")):
            nomes.add(no.args[0].value.split(".")[0])
    return nomes


def _faltam_no_navegador(codigo: str) -> set[str]:
    return {nome for nome in _importados(codigo) - DO_PROGRAMA
            if nome not in sys.stdlib_module_names or nome in FALTAM_NO_PYODIDE
            or (nome != "tkinter" and SEM_USO.match(nome + ".py"))}


def test_nenhum_modulo_importa_o_que_o_navegador_nao_tem():
    arquivos = [caminho for pasta in sorted(DO_PROGRAMA)
                for caminho in sorted((RAIZ / pasta).rglob("*.py"))]
    assert len(arquivos) > 50
    achados = {(nome, caminho.relative_to(RAIZ).as_posix()) for caminho in arquivos
               for nome in _faltam_no_navegador(caminho.read_text(encoding="utf-8"))}
    assert achados - PODEM == set()


@pytest.mark.parametrize("codigo, falta", [
    ("import numpy as np", {"numpy"}),
    ("def f():\n    from numpy.linalg import solve", {"numpy"}),
    ("try:\n    import numpy\nexcept ImportError:\n    pass", {"numpy"}),
    ("import importlib\nimportlib.import_module('numpy')", {"numpy"}),
    ("import sqlite3", {"sqlite3"}),
    ("import math, tkinter as tk\nfrom calc_core import a\nfrom . import b", set())])
def test_o_teste_acha_o_import_onde_ele_estiver(codigo, falta):
    assert _faltam_no_navegador(codigo) == falta
