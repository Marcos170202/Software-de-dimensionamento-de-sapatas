"""O exemplo completo: sapata, pilarete e melhoramento têm de funcionar juntos."""
from __future__ import annotations

import json
import pathlib
import subprocess
import sys
import tkinter as tk

import pytest

from calc_core.sapata_isolada.acoes import TipoCombinacao, gerar_combinacoes
from ui.completo import conferencia, exemplo

RAIZ = pathlib.Path(__file__).resolve().parents[1]


def test_mesa_abre_e_calcula_os_tres_modulos():
    from ui.completo.app import AppSapataCompleto
    try:
        app = AppSapataCompleto()
    except tk.TclError:
        pytest.skip("sem display")
    try:
        app._carregar_exemplo()
        app._calcular()
        assert conferencia.aprovado(app._resultado), app._resultado.reprovacoes
        pilarete, melhoramento = app.pilarete.modelo, app.melhoramento.modelo
        pilarete.escolher()
        pilarete.usar(0)
        assert pilarete.resultado is not None, (pilarete.falta, pilarete.recusa)
        melhoramento.calcular()
        assert melhoramento.resultado is not None, melhoramento.problema
    finally:
        app.destroy()


def test_esforcos_do_pilarete_sao_os_da_combinacao_do_vento():
    """Digitados no exemplo: têm de continuar iguais aos das cargas dele."""
    casos = exemplo.completo()[-1]
    pior = max((c.esforcos for c in gerar_combinacoes(casos)
                if c.tipo is TipoCombinacao.ELU), key=lambda e: abs(e.My))
    campos = exemplo.modulos()["pilarete"]["campos"]
    assert [float(campos[k].replace(",", ".")) for k in ("N_d", "M_Sd_x", "H_x")] == [
        pytest.approx(v) for v in (pior.N, pior.My, pior.Hx)]


def test_web_abre_o_exemplo_completo():
    roteiro = '''
import json
from ui.web import ponte as w
e = json.loads(w.iniciar())["exemplo_completo"]
blocos = [e.pop("pilarete"), e.pop("melhoramento")]
r = json.loads(w.calcular(json.dumps(e)))
p = json.loads(w.pilarete(json.dumps({"acao": "abrir", "bloco": blocos[0]})))
w.melhoramento(json.dumps({"acao": "abrir", "em_dia": True, "bloco": blocos[1]}))
m = json.loads(w.melhoramento(json.dumps({"acao": "calcular", "em_dia": True})))
print(json.dumps([r["aprovada"], p["aviso"], p["campos"]["N_d"], m["calculado"]]))
'''
    saida = subprocess.run(
        [sys.executable, "-c", roteiro], cwd=RAIZ, capture_output=True, text=True,
        timeout=100, check=False,
        env={"PYTHONPATH": f"{RAIZ}/ui/web/tk_falso:{RAIZ}", "PATH": ""})
    assert saida.returncode == 0, saida.stderr[-2000:]
    assert json.loads(saida.stdout) == [True, "", "446,6", True]
