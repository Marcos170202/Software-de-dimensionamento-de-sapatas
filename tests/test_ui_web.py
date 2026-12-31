"""Versão web (`ui/web`): os mesmos números e desenhos da versão de mesa.

A ponte troca o `tkinter` por um que só anota, então roda num processo à parte.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from calc_core.sapata_isolada.acoes import gerar_combinacoes
from calc_core.sapata_isolada.sapata import OpcoesProjeto, Sapata

RAIZ = Path(__file__).resolve().parents[1]
ROTEIRO = '''
import json, sys
_ler = json.loads
def _nao_e_json(nome): raise ValueError(nome + " não existe em JSON: o navegador recusa")
json.loads = lambda t: _ler(t, parse_constant=_nao_e_json)
from ui.web import ponte as p
assert "tk_falso" in sys.modules["tkinter"].__file__
s = {"inicio": json.loads(p.iniciar())}
projeto = s["inicio"]["exemplo"]
s["res"] = json.loads(p.calcular(json.dumps(projeto)))
s["desenhos"] = {}
for nome in p._CRIAR:
    pedido = {"nome": nome, "w": 760, "h": 560}
    if nome == "croqui":
        pedido["dados"] = {"medidas": {"a_p": .2, "b_p": .5}, "imposta": False}
    if nome == "terreno":
        pedido["dados"] = {"camadas": projeto["solo"]["perfil"]["camadas"],
                           "na": None, "hf": 1.5}
    antes = p.desenho(json.dumps(pedido))
    s["desenhos"][nome] = json.loads(antes)
    if nome == "blocos":
        s["blocos"] = s["desenhos"][nome]["estado"]
        s["desenhos"][nome] = s["desenhos"][nome]["formas"]
        s["filme"] = [json.loads(p.desenho(json.dumps({**pedido, "opcoes": {
            "ordem": s["blocos"]["validas"][:2], "segundos": t}})))["estado"]
            for t in (0.5, 2.0, 99)]
        s["descida"] = [json.loads(p.desenho(json.dumps({**pedido, "opcoes": {
            "descendo": True, "animar": "espalhamento", "segundos": t}})))["estado"]
            for t in (0, 3, 99)]
        s["espalhado"] = [json.loads(p.desenho(json.dumps({**pedido, "opcoes": {
            "espalhar": e}})))["estado"] for e in ("bulbo", "tronco")]
        s["envoltoria"] = json.loads(p.desenho(json.dumps({**pedido, "opcoes": {
            "nome": s["blocos"]["envoltoria"], "descendo": True}})))["estado"]
        s["tocado"] = json.loads(p.desenho(json.dumps(
            {**pedido, "toque": [380, 330]})))["estado"]
        s["sem_deformar"] = json.loads(p.desenho(json.dumps(
            {**pedido, "opcoes": {"deformar": False}})))["estado"]
        s["mais_fundo"] = [json.loads(p.desenho(json.dumps(
            {**pedido, "opcoes": {"vezes": v}})))["formas"] for v in (2, 4)]
    elif isinstance(s["desenhos"][nome], dict):
        s.setdefault("estados", {})[nome] = s["desenhos"][nome]["estado"]
        s["desenhos"][nome] = s["desenhos"][nome]["formas"]
    if nome in ("armacao", "modelo3d", "rigida", "grelha"):
        giro = p.desenho(json.dumps({**pedido, "gesto": [40, 5, 1]}))
        s["girou_" + nome] = giro != antes
s["mef_desviadora"] = json.loads(p.desenho(json.dumps({"nome": "mef", "w": 760, "h": 560,
    "opcoes": {"grandeza": "desviadora"}})))["estado"]
s["reto"] = json.loads(p.calcular(json.dumps({**projeto, "pe_arranque": None})))
s["mem"] = json.loads(p.memorial(json.dumps(
    {"documento": projeto["documento"], "enviados": []})))
s["folhas"] = [len(json.loads(p.folha(i))) for i in range(len(s["mem"]["folhas"]))]
s["pdf"], s["docx"] = p.arquivo("pdf")[:5].decode(), p.arquivo("docx")[:2].decode()
s["ruim"] = json.loads(p.calcular(json.dumps({**projeto, "cobrimento": -1})))
s["volta"] = json.loads(p.abrir(json.dumps(projeto)))["projeto"] == projeto
s["nao_abre"] = json.loads(p.abrir("{}"))
p.calcular(json.dumps(projeto))
s["folha_velha"] = p.folha(0)
sem_es = json.loads(json.dumps(projeto))
for c in sem_es["solo"]["perfil"]["camadas"]:
    c.update(Es=None, nspt=None, tipo="coesivo", Cc=.3, Cs=.05, e0=.9)
p.calcular(json.dumps(sem_es))
s["mef_sem_es"] = json.loads(p.desenho(json.dumps(
    {"nome": "mef", "w": 760, "h": 560})))["estado"]["fixos"]
s["extremos"] = []
imposta = {**projeto["opcoes"], "geometria_imposta": {
    "a": 1.4, "b": 1.4, "h": .6, "h0": .6}}
for cargas, op in [(c, o) for c in ({"N": 120, "My": 200}, {"N": -300, "My": 0})
                   for o in (imposta, projeto["opcoes"])]:
    r = json.loads(p.calcular(json.dumps({**projeto, "opcoes": op, "casos": [
        {**projeto["casos"][0], "Mx": 0, **cargas}]})))
    for nome in p._CRIAR:
        if nome not in ("croqui", "terreno"):
            json.loads(p.desenho(json.dumps({"nome": nome, "w": 760, "h": 560})))
    m = json.loads(p.memorial(json.dumps(
        {"documento": projeto["documento"], "enviados": []})))
    [json.loads(p.folha(i)) for i in range(len(m["folhas"]))]
    s["extremos"].append([r["aprovada"], r["reprovacoes"], json.loads(p.desenho(
        json.dumps({"nome": "rigida", "w": 760, "h": 560})))["estado"]["resultado"],
        p.arquivo("pdf")[:5].decode(), str(r["tabelas"])])
p.calcular(json.dumps(projeto))
from ui.web.pintor import decimal
s["decimal"] = [decimal(t) for t in (
    "NBR 6118, 20.1: h = 0.65 m", "Tabela 8.2", "1.4G + 0.6*Q", "22.6.3",
    "γ_c = 1.2 (padrão 1.4; NBR 6118:2023, 12.1)")]
print(json.dumps(s))
'''


@pytest.fixture(scope="module")
def web() -> dict:
    ambiente = {"PYTHONPATH": f"{RAIZ / 'ui/web/tk_falso'}:{RAIZ}",
                "PATH": "/usr/bin:/bin"}
    r = subprocess.run([sys.executable, "-c", ROTEIRO], cwd=RAIZ, env=ambiente,
                       capture_output=True, text=True, timeout=60, check=False)
    assert r.returncode == 0, r.stderr[-2000:]
    return json.loads(r.stdout)


def test_carga_sem_apoio_nao_trava_nenhuma_pagina(web):
    """Imposta e automática, com leitura de JSON tão estrita quanto a do navegador."""
    assert len(web["extremos"]) == 4
    for aprovada, motivos, resultado, pdf, tabelas in web["extremos"]:
        assert not aprovada and motivos and "inf" not in tabelas
        assert pdf == "%PDF-"
    for i in (0, 2):
        assert web["extremos"][i][2] == (
            "Sem resultado nesta sapata. Veja os alertas em Resultados.")
        assert "sem equilíbrio" in web["extremos"][i][4]


def test_faixa_de_vencido_se_confere_ao_trocar_de_tela():
    """REQ-UI-PROCESSAR-01: toda troca de módulo passa por `mostrar`."""
    fonte = (RAIZ / "ui/web/pagina/app.js").read_text(encoding="utf-8")
    corpo = fonte[(i := fonte.index("function mostrar(")):fonte.index("\n}", i)]
    assert "marcarVencido();" in corpo
    assert "modulo(m) { modulo = m; travadoPil = true; mostrar();" in fonte


def test_numeros_sao_os_do_nucleo(web):
    from ui.completo import exemplo
    pilar, solo, concreto, aco, cobrimento, casos = exemplo.dados()
    res = Sapata(pilar, solo, concreto, aco, gerar_combinacoes(casos),
                 cobrimento=cobrimento, opcoes=OpcoesProjeto()).dimensionar()
    g = web["res"]["geometria"]
    assert (g["a"], g["b"], g["h"], g["h0"]) == (res.a, res.b, res.h, res.h0)
    for ar in res.armaduras:
        assert web["res"]["armaduras"][ar.direcao] == {
            "phi_mm": ar.phi_mm, "n_barras": ar.n_barras,
            "espacamento": ar.espacamento}
    assert web["res"]["medidas"] == (
        f"{res.a:.2f} × {res.b:.2f} × {res.h:.2f} m".replace(".", ","))


def test_todo_desenho_sai_e_o_3d_gira(web):
    # O do pilarete só existe depois de verificado (tests/test_ui_pilarete.py).
    assert web["desenhos"].pop("pilarete") == []
    assert web["desenhos"].pop("melhoramento") == []    # tests/test_ui_melhoramento.py
    assert all(len(formas) > 5 for formas in web["desenhos"].values())
    assert all(web["girou_" + n] for n in ("armacao", "modelo3d", "rigida", "grelha"))
    assert sum(f[0] == "b" for f in web["desenhos"]["armacao"]) > 30


def test_solo_em_blocos_na_pagina(web):
    b, (indo, parado, fim) = web["blocos"], web["filme"]
    assert b["titulo"] == b["atual"] in b["validas"] and len(b["camadas"]) == 2
    assert indo["titulo"] == "Indo para " + b["validas"][0]
    assert not re.search("kPa|kN|mm", str(indo["avisos"]) + indo["leitura"]
                         + indo["linha"] + str(indo["camadas"]))
    assert "ampliada" in str(b["avisos"]) and "ampliada" in str(b["sobre"])
    sem = web["sem_deformar"]
    assert "ampliada" not in str(sem["avisos"]) + str(sem["sobre"])
    assert web["mais_fundo"][0] != web["mais_fundo"][1]
    assert parado["titulo"] == b["validas"][0] and parado["camadas"][0][2]
    assert [q["feito"] == 1 for q in web["filme"]] == [False, False, True]
    assert fim["titulo"] == fim["atual"] == b["validas"][1]
    assert "Δσ<sub>z</sub> = " in web["tocado"]["leitura"]


def test_cada_modelo_de_geotecnia_escreve_os_seus_numeros(web):
    e = web["estados"]
    assert set(e) == {"rigida", "winkler", "grelha", "mef"}
    assert e["rigida"]["resultado"] != e["grelha"]["resultado"]
    for modelo in ("rigida", "grelha"):
        assert "não comparar com a tensão admissível" in e[modelo]["resultado"]
    assert "não comparar com a tensão admissível" in e["winkler"]["resultado"]
    assert e["rigida"]["uso"].startswith("Em uso no cálculo, em todas as")
    for modelo in ("grelha", "winkler"):
        assert e[modelo]["uso"].startswith("Só para comparar.")
    assert "só neste modelo: 4,6 mm" in e["mef"]["resultado"]
    assert "em conferência" in e["mef"]["fixos"] == web["inicio"]["fixos_mef"]
    assert "E<sub>s</sub>" in e["mef"]["sobre"]
    assert web["mef_sem_es"].endswith(web["inicio"]["fixos_mef"])
    assert "Areia média" in web["mef_sem_es"]
    assert "Cinza: " in e["mef"]["sobre"]
    assert "Cinza: " not in web["mef_desviadora"]["sobre"]


def test_na_pagina_so_o_botao_calcula():
    """Nenhum caminho além do botão Processar (e do "Processar e exportar",
    que pergunta antes) chama o cálculo."""
    fonte = (RAIZ / "ui/web/pagina/app.js").read_text(encoding="utf-8")
    chamadas = [linha.strip() for linha in fonte.splitlines()
                if re.search(r"(?<!b-)\bcalcular\b", linha)
                and not linha.lstrip().startswith("//")]
    assert chamadas == [
        "async function calcular() {",
        ("try { r = JSON.parse(await chamar('calcular', texto)); } catch (e) "
         "{ r = { erro: esc(e.message) }; }"),
        "if (pendente) { pendente = false; return calcular(); }",
        # A conta do módulo Melhoramento, que lê a sapata e não a processa.
        ("try { await melhorar('calcular'); } catch (e) { return avisar(`A conta não "
         "terminou: ${e.message}`, 'erro', false, 'melhoramento'); }"),
        "processar() { calcular(); },",
        "await calcular();",
        ("$('#b-calcular').onclick = () => modulo === 'pilarete' ? "
         "verificarPilarete() : modulo === 'melhoramento' ? calcularMelhoramento() : "
         "calcular();")]


def test_espalhamento_da_carga_na_pagina(web):
    base, meio, fim = web["descida"]
    assert base["linha"].startswith("Na base: ") and base["feito"] == 0
    assert re.match(r"A \d,\d m da base: ", meio["linha"]) and meio["feito"] == 0.5
    assert fim["feito"] == 1 and fim["titulo"].startswith("Espalhamento da carga: ")
    bulbo, tronco = web["espalhado"]
    assert bulbo["linha"].startswith("100 % = ") and not bulbo["cabe_deformar"]
    assert "2V:1H" in str(tronco["avisos"]) and "2V:1H" not in str(bulbo["avisos"])
    env = web["envoltoria"]
    assert env["titulo"] == env["atual"] == env["envoltoria"] and env["feito"] == 0
    assert not env["pode_descer"] and not env["pode_espalhar"]


def test_pe_dos_arranques_na_legenda_e_no_projeto(web):
    assert web["inicio"]["exemplo"]["pe_arranque"] == 0.15
    assert "pé de 15 cm" in str(web["res"]["legenda"])
    assert "pé de" not in str(web["reto"]["legenda"])
    assert web["reto"]["geometria"] == web["res"]["geometria"]


def test_memorial_e_arquivos(web):
    assert len(web["folhas"]) == len(web["mem"]["folhas"]) > 3
    assert all(web["folhas"])
    assert (web["pdf"], web["docx"]) == ("%PDF-", "PK")
    assert web["folha_velha"] == "[]"


def test_dado_ruim_vira_mensagem(web):
    assert "cobrimento" in web["ruim"]["erro"]
    assert web["volta"]
    assert "erro" in web["nao_abre"]


def test_aviso_de_escopo_vai_para_a_pagina(web):
    assert "ESCOPO AMPLO" in web["inicio"]["aviso"]


def test_virgula_decimal_nao_mexe_em_item_de_norma(web):
    assert web["decimal"] == [
        "NBR 6118, 20.1: h = 0,65 m", "Tabela 8.2", "1,4G + 0,6*Q", "22.6.3",
        "γ_c = 1,2 (padrão 1,4; NBR 6118:2023, 12.1)"]


ROTEIRO_VENCIDO = """
const src = require('fs').readFileSync(process.argv[1], 'utf8');
const corta = (ini, fim) => { const i = src.indexOf(ini); if (i < 0) throw new Error(ini);
  return src.slice(i, src.indexOf(fim, i) + fim.length); };
const f = ini => corta(ini, '\\n}');
const nos = {}, chamados = [], avisos = [];
const no = () => ({ set textContent(v) { this.t = v; }, get textContent() { return this.t; },
  set innerHTML(v) { this.t = v; }, get innerHTML() { return this.t; } });
const env = { $: s => nos[s] ??= no(), esc: t => t, PARADO: {}, NOMES: {}, DE_RESULTADO: ['resultados'],
  faltas: () => [], montar: () => dados, receber: p => { dados.nome = p; }, mostrar() {}, ligarCopias() {}, abrirPilarete() {},
  A_PARTE: ['pilarete', 'melhoramento'], M: {}, abrirMelhoramento() {}, melhorar: async a => { avisos.push(a); },
  perguntar: async t => { chamados.push('pergunta'); return aceita; },
  montarMemorial: async () => ({ arquivo: 'm' }),
  baixar: { save: async a => chamados.push('salvou ' + a.filename) },
  chamar: async (n) => { chamados.push(n); return n === 'calcular' ? JSON.stringify(resposta) : ''; } };
let dados = { nome: 'A' }, aceita = false, resposta = { combinacoes: 1, aprovada: true, medidas: '2 × 2' };
const p = new Function('env', 'dados', `with (env) {
  let R = null, E = {}, atual = false, calculando = false, pendente = false, memorial = null, filme = {}, modulo = 'resultados';
  ${f('function mudou')}${f('async function calcular')}${corta('const recados', '\\n')}${corta('const deQuem', '\\n')}
  ${f('function avisar')}${f('function mostrarRecado')}${f('function situar()')}
  ${corta('function marcarVencido', '\\n')}${corta('const FALTA_PROCESSAR', '\\n')}${f('function trocarProjeto')}
  ${f('async function salvar')}
  const ACOES = { ${corta('async exportar(', '\\n  },')} };
  return { calcular, mudou, salvar, trocarProjeto, exportar: t => ACOES.exportar(t, { textContent: '' }),
    ve: () => [$('#estado').className, $('#estado').t, !$('#vencido').hidden, $('#situacao').t.includes('Aprovada'), !!R, !!E.automatico] }; }`)(env, dados);
(async () => {
  const s = {};
  await p.calcular(); s.processado = p.ve();
  dados.x = 1; avisos.length = 0; p.mudou(); p.mudou(); s.mudou = p.ve(); s.avisou = [...avisos];
  await p.salvar('a.json', ''); s.salvo = p.ve();
  chamados.length = 0; await p.exportar('pdf'); s.recusou = [...chamados];
  aceita = true; resposta = { erro: 'motivo' }; chamados.length = 0;
  await p.exportar('pdf'); s.falhou = [[...chamados], p.ve()];
  resposta = { combinacoes: 1, aprovada: true, medidas: '3 × 3' }; chamados.length = 0;
  await p.exportar('pdf'); s.aceitou = [[...chamados], p.ve()];
  p.trocarProjeto('B'); s.trocou = p.ve();
  console.log(JSON.stringify(s));
})().catch(e => { console.error(e); process.exit(1); });
"""


def test_resultado_vencido_fica_marcado_e_nao_se_exporta():
    """REQ-UI-PROCESSAR-01, com as funções da página rodando."""
    if not shutil.which("node"):
        pytest.skip("sem node")
    r = subprocess.run(["node", "-e", ROTEIRO_VENCIDO,
                        str(RAIZ / "ui/web/pagina/app.js")], capture_output=True,
                       text=True, timeout=30, check=False)
    assert r.returncode == 0, r.stderr[-1500:]
    s = json.loads(r.stdout)
    mudaram = "Os dados mudaram: toque em Processar"
    assert s["processado"] == ["ok", "Processado", False, True, True, True]
    assert s["mudou"] == ["alerta", mudaram, True, False, True, True]
    # O módulo Melhoramento, que lê a sapata, fica sabendo uma vez.
    assert s["avisou"] == ["sapata_mudou"]
    # Salvar o projeto não apaga a marca.
    assert s["salvo"] == ["alerta", f"a.json salvo. {mudaram}", True, False, True, True]
    assert s["recusou"] == ["pergunta"]
    assert s["falhou"] == [["pergunta", "calcular"],
                           ["erro", "motivo", True, False, True, True]]
    assert s["aceitou"][0] == ["pergunta", "calcular", "arquivo", "salvou m.pdf"]
    assert s["aceitou"][1][2:4] == [False, True]
    assert s["trocou"] == ["alerta", "Ainda não processado", False, False, False, False]


ROTEIRO_TITULO = """
const src = require('fs').readFileSync(process.argv[1], 'utf8');
const pega = ini => { const i = src.indexOf(ini); return src.slice(i, src.indexOf('\\n}', i) + 2); };
const el = {dataset: {}, t: '', set innerHTML(v) { this.t = v; }, set textContent(v) { this.t = v; }};
const oSolo = {titulo: 'G + Q'}, vistos = [];
let demora = 0, falha = false;
const div = {clientWidth: 900, clientHeight: 500, isConnected: true, dataset: {desenho: 'blocos'}, firstElementChild: {}};
const env = {$: () => el, pintar() {}, opcoesDe: () => ({}), dadosDe() {}, avisar() {}, esc: t => t,
  requestAnimationFrame() {}, D: {}, oSolo, pedir: () => new Promise((ok, no) => setTimeout(() => {
    vistos.push(el.t); falha ? no(new Error('x')) : ok({formas: [], estado: oSolo}); }, demora))};
const proximo = new Function(...Object.keys(env), pega('function escreverBloco') + pega('async function proximo')
  + ";function estadoDosBlocos(s) { escreverBloco('#bl-titulo', s.titulo); } return proximo;")(...Object.values(env));
(async () => {
  for (const [d, f] of [[0, false], [400, false], [400, true]]) {
    demora = d; falha = f;
    await proximo(div, {ocupado: false, junto: {}});
    vistos.push(el.t);
  }
  console.log(JSON.stringify(vistos));
})();
"""


def test_titulo_volta_depois_de_calculando():
    """Resposta lenta ou com erro: "Calculando…" não fica preso no título."""
    if not shutil.which("node"):
        pytest.skip("sem node")
    r = subprocess.run(["node", "-e", ROTEIRO_TITULO,
                        str(RAIZ / "ui/web/pagina/app.js")], capture_output=True,
                       text=True, timeout=30, check=False)
    assert r.returncode == 0, r.stderr[-1500:]
    assert json.loads(r.stdout)[1:] == ["G + Q", "Calculando…", "G + Q",
                                        "Calculando…", "G + Q"]
