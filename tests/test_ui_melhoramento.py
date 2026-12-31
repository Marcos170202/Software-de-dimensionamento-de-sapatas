"""O módulo Melhoramento (REQ-UI-MELHORA-01 a 03): textos e regras em
`ui/completo/melhoramento.py`, a janela de mesa, o desenho e a ponte da web. As contas
são do núcleo e têm os testes delas."""
from __future__ import annotations

import ast
import json
import pathlib
import re
import subprocess
import sys
import tkinter as tk
from dataclasses import fields
from functools import cache
from unittest import mock

import pytest

from calc_core.sapata_isolada import OpcoesProjeto, Sapata, gerar_combinacoes
from calc_core.sapata_isolada import melhoramento as nucleo
from tests.apoio_exemplo import carregar_so_a_sapata
from ui.completo import exemplo
from ui.completo import melhoramento as m
from ui.completo.desenho_melhoramento import CORES, desenhar, legenda
from ui.completo.moldura import ETAPAS, MELHORAMENTO, SEPARADA
from ui.completo.pilarete import NAO, SIM

RAIZ = pathlib.Path(__file__).resolve().parents[1]
FONTES = [RAIZ / "ui" / "completo" / n for n in (
    "melhoramento.py", "painel_melhoramento.py", "desenho_melhoramento.py",
    "painel_modulo.py")]
CAMADAS = {"usar_camadas": SIM, "tipo_da_sigma": nucleo.TOTAL, "sigma_adm_natural": "150",
           "folga": "0,60", "espaco_livre": SIM, "sigma_considera_agua": SIM}
CUNHA = {"quantas": "dois", "lado": "x", "angulo_da_cunha": "60", "contar_cunha": SIM,
         **dict.fromkeys(nucleo.DECLARACOES_DA_CUNHA, SIM)}
RACHAO = {"tipo": "rachao", "espessura": "0,40", "compactar_a_cada": "0,20",
          "gamma": "20", "sigma_adm": "400"}


@cache
def do_exemplo():
    pilar, solo, concreto, aco, cobrimento, casos = exemplo.dados()
    sapata = Sapata(pilar, solo, concreto, aco, gerar_combinacoes(casos),
                    cobrimento=cobrimento, opcoes=OpcoesProjeto())
    return sapata, sapata.dimensionar()


def preenchido(dados=None, sapata=do_exemplo, **outros) -> m.Melhoramento:
    x = m.Melhoramento(sapata)
    for chave, valor in {**(CAMADAS if dados is None else dados), **outros}.items():
        x.mudar(chave, valor)
    if x.estado["usar_camadas"]:
        x.mudar_camada(0, "sigma_adm", "1000")
        x.acrescentar()
        for chave, valor in RACHAO.items():
            x.mudar_camada(1, chave, valor)
    return x


def calculado(*args, **outros) -> m.Melhoramento:
    x = preenchido(*args, **outros)
    x.calcular()
    assert x.resultado is not None, x.problema
    return x


# ------------------------------------------------------------------- campos
def test_modulo_recem_aberto_nao_responde_nada_pelo_engenheiro():
    estado = m.novo()
    camadas = estado.pop("camadas")
    assert {k: v for k, v in estado.items() if v} == {"espalhamento": "1H:2V"}
    assert [{k: v for k, v in c.items() if v} for c in camadas] == [
        {"tipo": "lastro", "espessura": "0,05", "gamma": "24"}]
    assert not m.ligado(m.novo())
    assert m.Melhoramento().linha_na_sapata == ""


def test_todo_campo_do_nucleo_tem_lugar_na_tela():
    """Um dado novo no núcleo não pode entrar calado, com o padrão."""
    do_nucleo = {f.name for f in fields(nucleo.EntradaMelhoramento)}
    da_tela = {c.chave for c in m.CAMPOS} - set(nucleo.DECLARACOES_DA_CUNHA)
    assert da_tela - do_nucleo == {"quantas", "lado"}
    assert do_nucleo - da_tela == {"camadas", "cunha", "declaracoes_da_cunha"}
    assert {k for k, _ in m.COLUNAS_DAS_CAMADAS} == {
        f.name for f in fields(nucleo.CamadaMelhoramento)}
    assert set(CORES) == set(nucleo.NOMES_DO_TIPO)


def test_nomes_internos_nao_aparecem():
    x = calculado({**CAMADAS, **CUNHA})
    x.procurar_espessura()
    q = m.quadro(x.resultado, x.espessura)
    textos = [t for c in m.CAMPOS for t in (c.nome, x.ajuda(c), c.nota,
                                            *(nome for _, nome in c.opcoes))]
    textos += [q.memorial, q.falta, q.comparacoes, q.folga, *q.falhas, *q.avisos,
               *(v for linha in (*q.topos, *q.cunha, *q.volumes) for v in linha),
               *(t for _, t in legenda(x.resultado)), x.da_espessura[0]]
    for t in textos:
        assert not re.search(r"[a-z]{3,}_[a-z]|None|nan|inf\b|permite", t.replace(
            "σ_adm", "")), t


@pytest.mark.parametrize("mudar, apagados, acesos", [
    ({}, {"camadas", "sigma_adm_natural", "folga", "angulo_da_cunha", "reaterro"},
     {"usar_camadas", "quantas"}),
    (CAMADAS, {"gamma_retirado", "angulo", "camadas.angulo", "lado"},
     {"camadas", "tipo_da_sigma", "folga"}),
    ({**CAMADAS, "tipo_da_sigma": nucleo.ACRESCIMO}, set(), {"gamma_retirado"}),
    ({**CAMADAS, "espalhamento": nucleo.ESPALHA_POR_CAMADA}, {"angulo"},
     {"camadas.angulo"}),
    ({**CAMADAS, "espalhamento": nucleo.ESPALHA_ANGULO}, {"camadas.angulo"}, {"angulo"}),
    ({"quantas": "um"}, {"reaterro", "camadas"}, {"lado", "contar_cunha"}),
    ({"quantas": "um", "contar_cunha": SIM}, set(), {"reaterro", "agua"}),
])
def test_o_que_nao_se_aplica_fica_apagado(mudar, apagados, acesos):
    estado = {**m.novo(), **mudar}
    fora = m.apagados(estado)
    assert apagados <= fora and not acesos & fora


def test_lado_da_cunha_acompanha_o_numero_de_lados():
    x = m.Melhoramento()
    x.mudar("quantas", "um")
    assert [k for k, _ in m.opcoes_de(x.estado, m.POR_CHAVE["lado"])] == [
        "+x", "-x", "+y", "-y"]
    x.mudar("lado", "-y")
    x.mudar("quantas", "dois")
    assert x.estado["lado"] == ""
    assert [k for k, _ in m.opcoes_de(x.estado, m.POR_CHAVE["lado"])] == ["x", "y"]


@pytest.mark.parametrize("lado, quantas", [
    ("+x", "um"), ("-x", "um"), ("+y", "um"), ("-y", "um"), ("x", "dois"), ("y", "dois")])
def test_lado_escolhido_e_o_lado_calculado(lado, quantas):
    x = calculado({**CUNHA, "quantas": quantas, "lado": lado})
    lados = {y.lado for y in x.resultado.cunha.lados}
    assert lados == ({lado} if quantas == "um" else {"+" + lado, "-" + lado})


# --------------------------------------------------------------- respostas
def test_precisa_da_sapata_processada():
    x = preenchido(sapata=lambda: None)
    x.calcular()
    assert x.resultado is None and x.no_lugar_do_resultado == (m.PROCESSE_ANTES, True)
    assert m.PROCESSE_ANTES == "Processe a sapata antes."
    x.procurar_espessura()
    assert x.da_espessura == (m.PROCESSE_ANTES, True) and not x.pode_usar


def test_falta_diz_a_pagina_e_o_campo():
    x = preenchido({**CAMADAS, "quantas": "um", "folga": "abc"})
    x.mudar_camada(1, "espessura", "")
    x.calcular()
    assert x.resultado is None
    assert "Falta em Camadas: Espessura da camada 2." in x.problema
    assert "Não é número em Camadas: Folga em planta." in x.problema
    assert "Falta em Cunha: Lado, Ângulo com a horizontal." in x.problema


def test_numeros_da_tela_sao_os_do_nucleo():
    x = calculado({**CAMADAS, **CUNHA})
    r = nucleo.calcular(*do_exemplo(), x.resultado.entrada)
    assert r == x.resultado
    q = m.quadro(r)
    for linha, t in zip(q.topos, r.topos, strict=True):
        assert linha[0] == t.nome and linha[4] == t.pior.situacao
        assert float(linha[1].replace(",", ".")) == pytest.approx(t.pior.comparada,
                                                                  abs=0.05)
    assert [linha[0] for linha in q.cunha] == [
        "Pressão na base (kPa)", "Base comprimida (%)", "Tombamento em x",
        "Tombamento em y", "Deslizamento"]
    assert all(len(linha) == len(m.COLUNAS_DA_CUNHA) for linha in q.cunha)
    assert {linha[4] for linha in q.cunha} <= {"sem", "com"}
    assert q.cunha[0][3].startswith("máx. ") and q.cunha[1][3].startswith("mín. ")
    assert q.memorial == nucleo.memorial(r)


def test_situacoes_que_nao_verificam():
    x = preenchido()
    x.mudar("tipo_da_sigma", "")
    x.calcular()
    q = m.quadro(x.resultado)
    assert [linha[2] for linha in q.topos] == ["1000,0", "400,0", "150,0"]
    assert {linha[4] for linha in q.topos} == {nucleo.NAO_VERIFICADO}
    assert not q.atende and nucleo.AVISO_DO_TIPO in q.avisos
    x = preenchido()
    x.mudar_camada(1, "sigma_adm", "")
    x.calcular()
    assert m.quadro(x.resultado).topos[1][2:] == (
        "não informada", x.resultado.topos[1].pior.combinacao, nucleo.NAO_VERIFICADO)


def test_acrescimo_troca_a_coluna():
    x = calculado(tipo_da_sigma=nucleo.ACRESCIMO, gamma_retirado="18")
    q = m.quadro(x.resultado)
    assert q.colunas_dos_topos[1] == "Acréscimo (kPa)"
    assert x.resultado.topos[-1].pior.comparada < x.resultado.topos[-1].pior.sigma


def test_espessura_minima_e_usar():
    x = preenchido()
    x.mudar_camada(1, "espessura", "")               # é o que se procura
    x.procurar_espessura()
    assert x.pode_usar, x.da_espessura
    achada = x.espessura.arredondada
    x.usar_espessura()
    assert float(x.estado["camadas"][1]["espessura"].replace(",", ".")) == achada
    x.mudar("sigma_adm_natural", "160")
    assert not x.pode_usar and x.da_espessura == (m.SEM_PROCURA, False)


def test_nunca_verde_e_reprova_na_barra():
    assert calculado().situacao[0] == "erro"
    x = calculado(sigma_adm_natural="900")
    assert x.resultado.veredito == nucleo.ATENDE_COM_ESCOLHAS
    assert x.situacao == ("neutro", "Atende", "com as escolhas")
    assert x.linha_na_sapata == f"Melhoramento: {nucleo.ATENDE_COM_ESCOLHAS}."


def test_sapata_que_muda_apaga_a_resposta():
    x = calculado()
    x.procurar_espessura()
    assert x.sapata_mudou() and x.resultado is None and x.espessura is None
    assert x.no_lugar_do_resultado == (m.SAPATA_MUDOU, True)
    assert x.estado["sigma_adm_natural"] == "150"        # o digitado fica
    assert not m.Melhoramento(do_exemplo).sapata_mudou()


# ----------------------------------------------------------------- gravação
def test_bloco_do_projeto_vai_e_volta():
    assert m.para_projeto(m.novo()) is None
    x = calculado({**CAMADAS, **CUNHA})
    bloco = json.loads(json.dumps(m.para_projeto(x.estado)))
    assert "ATENDE" not in json.dumps(bloco) and "1H:2V" in json.dumps(bloco)
    outro = m.Melhoramento(do_exemplo)
    assert outro.abrir(bloco) == "" and outro.estado == x.estado
    assert outro.resultado is None
    outro.calcular()
    assert outro.resultado == x.resultado


@pytest.mark.parametrize("bloco", [
    3, [], {"versao": 1}, {"campos": 5}, "x", {"versao": 1, "campos": {}, "camadas": 3},
    {"versao": 1, "campos": {}, "camadas": [7]}])
def test_bloco_ilegivel_nao_impede_abrir(bloco):
    estado, aviso = m.do_projeto(bloco)
    assert estado == m.novo() and aviso


# ------------------------------------------------------------------- regras
def test_a_tela_nao_calcula():
    for fonte in FONTES:
        arvore = ast.parse(fonte.read_text(encoding="utf-8"))
        do_nucleo = {no.func.attr for no in ast.walk(arvore)
                     if isinstance(no, ast.Call) and isinstance(no.func, ast.Attribute)
                     and isinstance(no.func.value, ast.Name)
                     and no.func.value.id == "nucleo"}
        assert do_nucleo <= ({"calcular", "espessura_minima", "memorial",
                              "texto_da_falha", "texto_da_espessura"}
                             if fonte.name == "melhoramento.py" else set()), fonte.name


# ------------------------------------------------------------------ desenho
@pytest.fixture
def app():
    from ui.completo.app import AppSapataCompleto
    try:
        janela = AppSapataCompleto()
    except tk.TclError:
        pytest.skip("sem display")
    janela.geometry("1240x760")
    janela.update()
    yield janela
    janela.destroy()


def _textos(c):
    return {i: c.itemcget(i, "text") for i in c.find_all() if c.type(i) == "text"}


@pytest.mark.parametrize("largura", [380, 900])
@pytest.mark.parametrize("dados, eixo, esperados", [
    ({**CAMADAS, **CUNHA}, "x", ("Corte em x", "+x", "0,40 m", "0,05 m", "a_z = 2,55 m",
                                 "folga 0,60 m")),
    ({**CAMADAS, **CUNHA}, "y", ("Corte em y", "+y", "b_z = 2,50 m")),
    ({**CUNHA, "quantas": "um", "lado": "-y"}, "y", ("Corte em y", "+y")),
])
def test_desenho_cabe_e_nada_se_cruza(app, largura, dados, eixo, esperados):
    r = calculado(dados).resultado
    c = tk.Canvas(app)
    c.place(x=0, y=0, width=largura, height=600)
    app.update()
    desenhar(c, r, eixo)
    textos = _textos(c)
    for t in esperados:
        assert t in textos.values(), (t, textos.values())
    caixas = {i: c.bbox(i) for i in textos}
    for i, (x0, y0, x1, y1) in caixas.items():
        assert x0 >= 0 and y0 >= 0 and x1 <= largura and y1 <= 600, textos[i]
        for j, (a0, b0, a1, b1) in caixas.items():
            assert i >= j or x1 <= a0 + 2 or a1 <= x0 + 2 or y1 <= b0 + 4 or b1 <= y0 + 4, (
                textos[i], textos[j])
    c.destroy()


def test_cunha_desenhada_do_lado_certo(app):
    c = tk.Canvas(app)
    c.place(x=0, y=0, width=900, height=600)
    app.update()
    for lado in ("+x", "-x"):
        desenhar(c, calculado({**CUNHA, "quantas": "um", "lado": lado}).resultado, "x")
        textos = _textos(c)
        hs = next(c.bbox(i)[0] for i, t in textos.items() if t.startswith("p "))
        meio = sum(c.bbox("all")[::2]) / 2
        assert (hs > meio) == (lado == "+x")
    c.destroy()


def test_sem_sigma_adm_nao_ha_verde(app):
    from ui.completo import tema
    x = preenchido()
    x.mudar_camada(1, "sigma_adm", "")
    x.calcular()
    c = tk.Canvas(app)
    c.place(x=0, y=0, width=900, height=600)
    app.update()
    desenhar(c, x.resultado, "x")
    item = next(i for i, t in _textos(c).items() if t.startswith("Rachão"))
    assert "não verificada" in c.itemcget(item, "text")
    assert c.itemcget(item, "fill") == tema.AMARELO
    c.destroy()


# --------------------------------------------------------------------- mesa
def abrir(app):
    app.formulario.select(MELHORAMENTO)
    app.update()
    return app.melhoramento


def preencher(painel, dados):
    for chave, valor in dados.items():
        painel._editar(chave, valor)
    if dados.get("usar_camadas"):
        painel.acrescentar()
        for chave, valor in RACHAO.items():
            painel._editar_camada(1, chave, valor)


def test_modulo_no_menu_com_as_quatro_paginas(app):
    assert ETAPAS[MELHORAMENTO][1] == "Melhoramento" and SEPARADA < MELHORAMENTO
    painel = abrir(app)
    assert [painel.abas.tab(i, "text") for i in painel.abas.tabs()] == [
        "Camadas", "Cunha", "Resultado", "Desenho"]
    assert "Calcular melhoramento (F5)" in app.faixa.botoes["calcular"].cget("text")
    assert not app.estado.botao.winfo_ismapped()
    assert not app.estado._selo.winfo_ismapped()
    app.formulario.select(0)
    app.update()
    assert app.estado.botao.winfo_ismapped()
    assert app.estado.botao.cget("text") == "Verificar valores"


def test_f5_calcula_so_o_modulo_e_a_sapata_o_vence(app):
    painel = abrir(app)
    preencher(painel, {**CAMADAS, **CUNHA})
    app.event_generate("<F5>")
    app.update()
    assert painel.modelo.problema == m.PROCESSE_ANTES and app._resultado is None
    app._carregar_exemplo()
    app._calcular()
    antes = app._resultado
    abrir(app)
    app.event_generate("<F5>")
    app.update()
    assert painel.modelo.resultado is not None and app._resultado is antes
    assert not app._desatualizado and painel.abas.index("current") == 2
    linha = app.resultado._melhoramento
    assert linha.cget("text") == f"Melhoramento: {painel.modelo.resultado.veredito}."
    painel.abas.select(3)
    app.update()
    assert painel.canvas.winfo_ismapped()
    app.formulario.v_hf.set("1.8")                      # a sapata mudou
    app.update()
    assert painel.modelo.resultado is None and not painel.canvas.winfo_ismapped()
    assert linha.cget("text") == "Melhoramento: não calculado."
    painel.calcular()
    assert painel.modelo.problema == m.PROCESSE_ANTES
    app._calcular()
    painel.calcular()
    assert painel.modelo.resultado is not None
    for chave in ("usar_camadas", "quantas"):
        painel._editar(chave, "")
    assert linha.cget("text") == "" and not linha.winfo_manager()


def test_nada_muda_de_lugar_ao_trocar_as_escolhas(app):
    painel = abrir(app)
    preencher(painel, {**CAMADAS, **CUNHA})

    def lugares():
        app.update()
        return {k: (c[0][0].winfo_rootx(), c[0][0].winfo_rooty())
                for k, c in painel.controles.items()} | {
            (i, k): (w.winfo_rootx(), w.winfo_rooty())
            for i, k, _, w in painel._celulas}
    antes = lugares()
    for chave, valor in (("espalhamento", nucleo.ESPALHA_POR_CAMADA),
                         ("espalhamento", "1H:2V"), ("tipo_da_sigma", nucleo.ACRESCIMO),
                         ("quantas", "um"), ("lado", "-x"), ("espaco_livre", NAO),
                         ("usar_camadas", ""), ("usar_camadas", SIM)):
        painel._editar(chave, valor)
        assert lugares() == antes, (chave, valor)
    painel.procurar()
    assert lugares() == antes


def test_projeto_leva_o_melhoramento(app, tmp_path):
    carregar_so_a_sapata(app)

    def salvar(nome):
        with mock.patch("ui.completo.app.filedialog.asksaveasfilename",
                        return_value=str(tmp_path / nome)), mock.patch(
                "ui.completo.app.messagebox"):
            app._salvar_projeto()
        return json.loads((tmp_path / nome).read_text(encoding="utf-8"))

    def abrir_arquivo(nome):
        with mock.patch("ui.completo.app.filedialog.askopenfilename",
                        return_value=str(tmp_path / nome)), mock.patch(
                "ui.completo.app.messagebox"):
            app._abrir_projeto()
    sem = salvar("sem.s7proj")
    assert "melhoramento" not in sem
    painel = abrir(app)
    preencher(painel, {**CAMADAS, **CUNHA})
    estado = painel.modelo.estado
    com = salvar("com.s7proj")
    com.pop("melhoramento")
    assert com == sem
    abrir_arquivo("sem.s7proj")
    assert painel.modelo.estado == m.novo() and len(painel._celulas) == 5
    abrir_arquivo("com.s7proj")
    assert painel.modelo.estado == estado
    assert painel.vars["folga"].get() == "0,60"


# ---------------------------------------------------------------------- web
ROTEIRO = '''
import json, sys
from ui.web import ponte as w
def agir(acao, em_dia=True, **d):
    return json.loads(w.melhoramento(json.dumps({"acao": acao, "em_dia": em_dia, **d})))
inicio = json.loads(w.iniciar())
campos, rachao = json.loads(sys.stdin.read())
agir("abrir", bloco=None)
for k, x in campos.items(): agir("mudar", chave=k, valor=x)
agir("camada", camada=0, chave="sigma_adm", valor="1000")
agir("acrescentar")
for k, x in rachao.items(): v = agir("camada", camada=1, chave=k, valor=x)
s = {"antes": agir("calcular")["resultado"]}
w.calcular(json.dumps(inicio["exemplo"]))
pedido = json.dumps({"nome": "melhoramento", "w": 700, "h": 600, "opcoes": {"eixo": "y"}})
s["velha"] = agir("calcular", em_dia=False)["resultado"]
s["feito"] = agir("calcular")
s["desenho"] = json.loads(w.desenho(pedido))
s["igual"] = agir("mudar", chave="folga", valor="0,60")["calculado"]
s["espessura"] = agir("procurar")
s["usou"] = agir("usar")
s["mudou"] = agir("calcular") and agir("sapata_mudou", em_dia=False)["resultado"]
s["sem_desenho"] = json.loads(w.desenho(pedido))
s["tirou"] = len(agir("tirar", camada=1)["camadas"])
projeto = {**inicio["exemplo"], "melhoramento": s["feito"]["guardar"]}
s["aberto"] = json.loads(w.abrir(json.dumps(projeto)))["projeto"]["melhoramento"]
s["sem"] = "melhoramento" in json.loads(w.abrir(json.dumps(inicio["exemplo"])))["projeto"]
s["ilegivel"] = agir("abrir", bloco=5)["aviso"]
s["fora"] = sorted({m.split(".")[0] for m in sys.modules} & {"numpy", "yaml", "openpyxl"})
print(json.dumps(s))
'''


def test_web_da_o_mesmo_que_a_mesa():
    saida = subprocess.run(
        [sys.executable, "-c", ROTEIRO], cwd=RAIZ, capture_output=True, text=True,
        input=json.dumps([{**CAMADAS, **CUNHA}, RACHAO]), timeout=100, check=False,
        env={"PYTHONPATH": f"{RAIZ}/ui/web/tk_falso:{RAIZ}", "PATH": ""})
    assert saida.returncode == 0, saida.stderr[-2000:]
    s = json.loads(saida.stdout)
    x = calculado({**CAMADAS, **CUNHA})
    q = m.quadro(x.resultado)
    feito = s["feito"]["resultado"]
    assert feito["veredito"] == q.veredito
    assert feito["texto_do_memorial"] == q.memorial
    assert feito["topos"] == [list(linha) for linha in q.topos]
    assert feito["cunha"] == [list(linha) for linha in q.cunha]
    for antes in (s["antes"], s["velha"]):
        assert antes == {"texto": m.PROCESSE_ANTES, "problema": True}
    assert s["mudou"] == {"texto": m.SAPATA_MUDOU, "problema": True}
    assert len(s["desenho"]) > 20 and s["sem_desenho"] == []
    assert s["igual"] is True and s["espessura"]["pode_usar"]
    assert s["usou"]["camadas"][1]["espessura"] != "0,40" and s["tirou"] == 1
    assert s["aberto"] == s["feito"]["guardar"] == m.para_projeto(x.estado)
    assert s["sem"] is False and s["ilegivel"] == m.BLOCO_ILEGIVEL
    assert s["fora"] == [], "o navegador só tem a biblioteca padrão"


def test_aviso_repetido_nao_apaga_o_resultado_vencido():
    x = calculado()
    assert x.sapata_mudou() and not x.sapata_mudou()
    assert x.no_lugar_do_resultado == (m.SAPATA_MUDOU, True)
    assert x.situacao[0] == "alerta"


def test_processar_a_sapata_tira_o_pedido_de_processar():
    x = preenchido(sapata=lambda: None)
    x.calcular()
    assert x.problema == m.PROCESSE_ANTES
    assert x.sapata_mudou() and x.no_lugar_do_resultado == (m.SEM_RESULTADO, False)


@pytest.mark.parametrize("chave, valor", [("espessura", "1e150"),
                                          ("compactar_a_cada", "1e-320")])
def test_valor_absurdo_vira_texto(chave, valor):
    x = preenchido()
    x.mudar_camada(1, chave, valor)
    x.calcular()
    x.procurar_espessura()
    assert x.resultado is None and x.problema
    assert isinstance(x.da_espessura[0], str)


def test_a_espessura_procurada_depois_entra_no_resultado(app):
    app._calcular()
    painel = abrir(app)
    preencher(painel, CAMADAS)
    painel.calcular()
    assert painel.modelo.resultado is not None
    with mock.patch.object(painel, "_mostrar_resultado") as mostrar:
        painel.procurar()
    assert painel.modelo.resultado is not None and mostrar.called
