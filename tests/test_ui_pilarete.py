"""O módulo Pilarete (REQ-UI-PILARETE-01 a 14): textos, campos e regras em
`ui/completo/pilarete.py`, a janela de mesa e a ponte da web. As contas são do núcleo
e têm os testes delas."""
from __future__ import annotations

import ast
import json
import pathlib
import re
import subprocess
import sys
import tkinter as tk
from dataclasses import fields, replace
from unittest import mock

import pytest

from calc_core.estrutural.pilarete import (
    cortante,
    esbeltez,
    fendilhamento,
    geometria,
    ligacao,
)
from calc_core.estrutural.pilarete.elemento import DIGITADAS, DO_PROGRAMA
from tests.apoio_exemplo import carregar_so_a_sapata
from ui.completo import pilarete as p
from ui.completo.desenho_pilarete import desenhar, legenda
from ui.completo.moldura import ETAPAS, PILARETE, SEPARADA

RAIZ = pathlib.Path(__file__).resolve().parents[1]
FONTES = [RAIZ / "ui" / "completo" / n for n in (
    "pilarete.py", "painel_pilarete.py", "desenho_pilarete.py")]
DADOS = {
    "h_secao": "0,30", "b_secao": "0,30", "ell": "1,20",
    "vinculacao": esbeltez.ENGASTADO_BASE_LIVRE_TOPO, "secao_constante": p.SIM,
    "armadura_constante": p.SIM, "f_ck_MPa": "25", "f_yk_longitudinal_MPa": "500",
    "f_yk_estribo_MPa": "500", "condicoes_desfavoraveis_de_execucao": p.NAO,
    "idade_maior_ou_igual_28_dias": p.SIM, "classe_de_agressividade": "II",
    "d_agregado_mm": "19", "cobrimento_declarado_mm": "45", "N_d": "400",
    "M_Sd_x": "20", "M_Sd_y": "0", "H_x": "15", "H_y": "0",
    "tipo_de_junta": ligacao.MONOLITICO, "boa_aderencia": p.SIM,
    "armadura_tracionada_em_alguma_combinacao": p.NAO,
    "modelo_de_calculo": cortante.MODELO_I, "numero_de_ramos": "2",
}


def preenchido(**outros: str) -> p.Pilarete:
    m = p.Pilarete()
    for chave, valor in {**DADOS, **outros}.items():
        m.mudar(chave, valor)
    return m


def verificado(**outros: str) -> p.Pilarete:
    m = preenchido(**outros)
    m.escolher()
    assert m.escolha is not None and m.escolha.opcoes, (m.falta, m.recusa)
    m.usar(0)
    assert m.resultado is not None, (m.falta, m.recusa)
    return m


def linhas(m: p.Pilarete) -> dict[str, p.LinhaDoResultado]:
    return {x.nome: x for x in p.quadro(m.entrada, m.resultado).linhas}


# ------------------------------------------------------------------- campos
def test_modulo_recem_aberto_nao_responde_nada_pelo_engenheiro():
    estado = p.novo()
    escritos = {c.chave: estado[c.chave] for c in p.CAMPOS if estado[c.chave]
                and c.tipo != "lista"}
    assert escritos == {"gamma_c_base": "1,4", "gamma_s": "1,15"}
    assert estado["barras"] == [] and estado["origem"] == DIGITADAS
    # As listas que já vêm escolhidas são as três do ruleset, nenhuma de projeto.
    assert {c.chave for c in p.CAMPOS if c.tipo == "lista" and estado[c.chave]} == {
        "emenda_na_base", "tipo_de_topo", "numero_de_ramos"} or not any(
        estado[c.chave] for c in p.CAMPOS if c.chave in (
            "vinculacao", "tipo_de_junta", "classe_de_agressividade"))


@pytest.mark.parametrize("chave, itens", [
    ("vinculacao", {esbeltez.ENGASTADO_BASE_LIVRE_TOPO,
                    esbeltez.VINCULADO_DOIS_EXTREMOS}),
    ("modelo_de_calculo", {cortante.MODELO_I, cortante.MODELO_II}),
    ("tipo_de_junta", {ligacao.MONOLITICO, ligacao.JUNTA_COM_ADERENCIA_DECLARADA,
                       ligacao.JUNTA_SEM_ADERENCIA_ASSEGURADA}),
    ("emenda_na_base", {ligacao.COM_EMENDA, ligacao.SEM_EMENDA}),
    ("tipo_de_topo", set(fendilhamento.TIPOS_DE_TOPO)),
    ("classe_de_agressividade", set(geometria.CLASSES_DE_AGRESSIVIDADE)),
    ("numero_de_ramos", {"2", "4"}),
])
def test_listas_tem_exatamente_os_itens_do_nucleo(chave, itens):
    assert {str(v) for v, _ in p.POR_CHAVE[chave].opcoes} == {str(i) for i in itens}


def test_todo_campo_do_nucleo_tem_lugar_na_tela():
    """Um dado novo no núcleo não pode entrar calado, com o padrão."""
    do_nucleo = {f.name for f in fields(p.DadosDoPilarete)}
    da_tela = {c.chave for c in p.CAMPOS} | {p.ACEITE.chave}
    assert da_tela <= do_nucleo
    # Os que a tela envia sem perguntar: as barras têm tabela própria.
    assert do_nucleo - da_tela == {
        "barras", "numero_de_barras", "origem_das_posicoes", "alpha_estribo_graus",
        "A_sw_por_s", "metodo_de_seguranca"}


def test_nomes_internos_nao_aparecem():
    textos = [t for c in p.CAMPOS for t in (c.nome, c.ajuda, c.nota,
                                            *(nome for _, nome in c.opcoes))]
    m = preenchido(H_y="10")
    m.escolher()
    textos.append(m.recusa)
    m = p.Pilarete()
    m.verificar()
    textos.append(m.falta)
    m = verificado()
    q = p.quadro(m.entrada, m.resultado)
    textos += [t for x in q.linhas for t in (x.nome, x.valor, x.limite, x.texto)]
    for nome in ("h_secao", "b_secao", "ell", "phi_", "_mm", "_MPa", "FAIXA_"):
        assert not [t for t in textos if nome in t], nome


def test_falta_diz_a_pagina_e_todos_os_campos_de_uma_vez():
    m = p.Pilarete()
    m.verificar()
    dados, armaduras = m.falta.splitlines()
    assert dados.startswith("Falta em Dados: Lado h, Lado b, ")
    assert "Força normal N_d" in dados and "Junta com a sapata" in dados
    assert armaduras.startswith("Falta em Armaduras: ")
    assert "Posições das barras" in armaduras
    m = preenchido()
    m.mudar("N_d", "quatrocentos")
    m.escolher()
    assert "Força normal N_d" in m.falta


# ------------------------------------------------------------ campos apagados
def test_trocar_o_vinculo_esvazia_o_que_nao_se_aplica():
    e = p.mudar(p.novo(), "vinculacao", esbeltez.VINCULADO_DOIS_EXTREMOS)
    assert not {"ell_e_declarado", "ell_0"} & p.apagados(e)[0]
    e = p.mudar(e, "ell_0", "2")
    e = p.mudar(e, "vinculacao", esbeltez.ENGASTADO_BASE_LIVRE_TOPO)
    assert e["ell_0"] == "" and {"ell_e_declarado", "ell_0"} <= p.apagados(e)[0]


def test_theta_so_no_modelo_II():
    m = preenchido(modelo_de_calculo=cortante.MODELO_II)
    m.mudar("theta_biela_graus", "35")
    assert m.estado["theta_biela_graus"] == "35"
    m.mudar("modelo_de_calculo", cortante.MODELO_I)
    assert m.estado["theta_biela_graus"] == ""


def test_pilarete_baixo_apaga_o_cortante_e_avisa():
    fora, aviso = p.apagados(preenchido(ell="0,80").estado)
    assert aviso == ("A altura é menor que 3 vezes o maior lado: cortante e torção não "
                     "são verificados.")
    assert {"modelo_de_calculo", "numero_de_ramos"} <= fora
    assert p.apagados(p.novo())[1] == ("Informe os lados e a altura para liberar o "
                                       "cortante.")
    assert p.apagados(preenchido().estado)[1] == ""


# -------------------------------------------------------- escolha e resultado
def test_usar_uma_opcao_da_os_numeros_da_tabela():
    m = preenchido()
    m.escolher()
    opcoes = m.escolha.opcoes
    assert 1 < len(opcoes) <= 4
    assert opcoes[0].A_s == min(o.A_s for o in opcoes)
    for i, linha in enumerate(p.linhas_das_opcoes(m.escolha)):
        m.usar(i)
        assert not m.recusa and m.resultado.atendido, m.recusa
        assert m.resultado.origem_das_posicoes == DO_PROGRAMA
        assert linhas(m)["Armadura longitudinal mínima"].valor == f"{linha[5]}\u00a0cm²"
        assert m.escolha.opcoes is opcoes           # a tabela continua na tela


def test_mexer_num_dado_apaga_as_respostas_e_avisa_das_posicoes():
    m = verificado()
    assert m.nota_das_posicoes == ("Posições escolhidas pelo programa a partir do "
                                   "cobrimento.")
    m.mudar("cobrimento_declarado_mm", "50")
    assert (m.resultado, m.escolha, m.entrada) == (None, None, None)
    assert m.nota_das_posicoes == (
        "Os dados mudaram depois da escolha. Escolha de novo ou confira as posições.")
    m.mudar("barras", [["0,06", "0,06"], *m.estado["barras"][1:]])
    assert m.estado["origem"] == DIGITADAS and m.nota_das_posicoes == ""


def test_barras_fora_do_cobrimento_declarado_recusam():
    m = verificado()
    m.mudar("barras", [[str(0.043 if h == min(q[0] for q in m.estado["barras"])
                            else h).replace(".", ","), b]
                       for h, b in m.estado["barras"]])
    m.verificar()
    assert m.resultado is None and "Fonte do limite:" in m.recusa


def test_linhas_que_nao_atendem_vem_primeiro():
    m = verificado()
    m.mudar("M_Sd_x", "60")
    m.verificar()
    q = p.quadro(m.entrada, m.resultado)
    assert not q.atendido and q.linhas[0].situacao == p.NAO_ATENDE
    situacoes = [x.situacao for x in q.linhas]
    corte = situacoes.index(p.ATENDE)
    assert not {p.NAO_ATENDE, p.NAO_VERIFICADO} & set(situacoes[corte:])
    assert m.situacao[0] == "erro"


def test_veredito_e_literal_e_nada_vira_aprovado():
    m = verificado()
    q = p.quadro(m.entrada, m.resultado)
    assert q.veredito == m.resultado.nome_do_veredito
    assert "NBR 6118:2023, 17.2.1" in q.veredito
    tudo = json.dumps([q.veredito, q.notas, q.destaques, m.situacao],
                      ensure_ascii=False).lower()
    assert "aprovad" not in tudo and "liberad" not in tudo
    assert m.situacao == ("neutro", "Verificado", "Veja o Resultado")


def test_o_que_nao_foi_verificado_tem_linha():
    r = linhas(verificado())
    assert r["Torção"].situacao == p.NAO_VERIFICADO
    assert r["Torção"].texto == "Não informada: não verificada."
    assert r["Fendilhamento no topo"].situacao == p.NAO_VERIFICADO
    r = linhas(verificado(T_d="0",
                          tipo_de_topo=fendilhamento.TOPO_PILAR_MESMA_SECAO))
    assert r["Torção"].situacao == p.NAO_SE_APLICA
    assert r["Fendilhamento no topo"].texto == (
        "Não se aplica: a carga entra pela seção inteira, conforme informado.")


def test_placa_sem_forca_nao_mostra_numero():
    r = linhas(verificado(tipo_de_topo=fendilhamento.TOPO_PLACA_METALICA))
    x = r["Fendilhamento no topo"]
    assert x.situacao == p.NAO_VERIFICADO and not x.valor and not x.limite
    assert x.texto.startswith("Não verificado: falta informar a força, a altura ou a "
                              "fonte.")
    assert "Os chumbadores, a borda e a pressão sob a placa não são verificados" in (
        x.texto)


def test_torcao_mostra_a_soma():
    x = linhas(verificado(T_d="3"))["Cortante com torção"]
    assert x.texto.endswith("(limite 1,00)") and " + " in x.texto
    assert x.situacao == p.ATENDE


def test_pilarete_baixo_mostra_as_duas_frases_e_nao_o_cortante():
    m = verificado(ell="0,80", H_x="0")
    q = p.quadro(m.entrada, m.resultado)
    r = linhas(m)
    assert r["Cortante"].situacao == p.NAO_VERIFICADO
    assert not [n for n in r if n.startswith("Cortante,")]
    for frase in p.frases_obrigatorias_da_faixa_B(m.resultado.classificacao):
        assert frase in q.destaques
    m = preenchido(ell="0,80")
    m.escolher()
    assert "O programa não escolhe armaduras para este pilarete" in m.recusa
    assert m.pediu_escolha and m.no_lugar_das_opcoes == (m.recusa, True)
    assert m.no_lugar_do_resultado == ("", p.SEM_RESULTADO)


def test_recusa_mostra_tudo_com_o_nome_da_tela():
    m = preenchido(H_y="10")
    m.verificar()
    m = verificado()
    m.mudar("H_y", "10")
    m.verificar()
    assert "Cortantes H_x e H_y = (15; 10)" in m.recusa and "Fonte do limite: " in m.recusa
    m = verificado()
    m.mudar("secao_constante", p.NAO)
    m.verificar()
    assert "A seção é igual em toda a altura" in m.recusa
    assert m.no_lugar_do_resultado[0] == "Fora do que o programa verifica"


def test_memorial_e_exatamente_o_do_nucleo():
    m = verificado()
    assert p.quadro(m.entrada, m.resultado).memorial == "\n".join(m.resultado.memorial())


def test_gamma_n_mostra_os_dois_numeros():
    m = verificado(h_secao="0,25", b_secao="0,18", ell="0,80", N_d="200", M_Sd_x="5",
                   H_x="5")
    assert m.resultado.gamma_n_aplicado
    textos = " ".join(p.quadro(m.entrada, m.resultado).notas)
    assert "γ_n = 1,95 − 0,05·b = 1,05" in textos and "N_d 200,0 → 210,0 kN" in textos
    assert "H_x 5,0 → 5,2 kN" in textos or "H_x 5,0 → 5,3 kN" in textos


def test_usar_apaga_a_area_calculada_e_diz():
    """GATE 2, D3: a área digitada valia para as barras de antes e fazia a opção
    anunciada como "atende" reprovar."""
    m = preenchido(h_secao="0,40", b_secao="0,40", ell="1,30", N_d="500", M_Sd_x="60",
                   H_x="40", A_s_calculada="0,0005")
    m.escolher()
    for i in range(len(m.escolha.opcoes)):
        m.mudar("A_s_calculada", "0,0005")
        m.escolher()
        m.usar(i)
        assert m.resultado.atendido, i
        assert m.estado["A_s_calculada"] == "" and p.AREA_APAGADA in m.nota_das_posicoes
    m.mudar("s_estribo_mm", "100")
    assert p.AREA_APAGADA not in m.nota_das_posicoes


def test_linha_da_torcao_reprova_com_o_estribo_dela():
    """GATE 2, D4."""
    m = verificado(h_secao="0,40", b_secao="0,40", ell="1,30", N_d="500", M_Sd_x="120",
                   H_x="115", T_d="20", emenda_na_base=ligacao.SEM_EMENDA)
    assert linhas(m)["Torção"].situacao == p.ATENDE
    for chave, valor in (("s_estribo_mm", "150"), ("s_estribo_base_mm", ""),
                         ("s_estribo_topo_mm", "")):
        m.mudar(chave, valor)
    m.verificar()
    r = linhas(m)
    assert any(x.situacao == p.NAO_ATENDE for nome, x in r.items()
               if nome.startswith("Ramo do estribo"))
    assert r["Torção"].situacao == p.NAO_ATENDE


@pytest.mark.parametrize("campo, valor", [
    ("f_yk_longitudinal_MPa", "50"), ("f_yk_longitudinal_MPa", "400"),
    ("gamma_c_base", "0"), ("gamma_s", "0"), ("f_ck_MPa", "-25"), ("cobrimento_declarado_mm", "900"),
    ("h_secao", "0"), ("N_d", "1e300")])
def test_dado_absurdo_sempre_da_resposta(campo, valor):
    """GATE 2, D2: a exceção subia e, na web, o botão não fazia nada."""
    m = verificado()
    m.mudar(campo, valor)
    m.verificar()
    assert m.falta or m.recusa or not m.resultado.atendido
    m.escolher()
    assert m.falta or m.recusa or not m.escolha.opcoes


def test_excecao_nao_prevista_vira_recusa():
    m = preenchido()
    with mock.patch.object(p, "escolher_armaduras", side_effect=ValueError("math")):
        m.escolher()
    assert m.no_lugar_das_opcoes == (p.FALHOU, True)
    with mock.patch.object(p, "escolher_armaduras", side_effect=ZeroDivisionError):
        m.escolher()
    assert m.recusa == p.FALHOU


def test_falta_decidir_nao_vira_atende():
    """GATE 2, D12: um erro plantado aqui passava."""
    v = p.Verificacao("Compressão com torção", "17.7.1.4", 14.0, 13.0, "MPa", True, True)
    assert p._linha([v], True).situacao == p.FALTA_DECIDIR
    assert p._linha([v], False).situacao == p.ATENDE


def test_avisos_do_nucleo_ficam_a_vista():
    m = verificado()
    r = replace(m.resultado, avisos=("Um aviso.",))
    lista = "Não foi verificado: " + "; ".join(r.nao_verificados) + "."
    assert r.nao_verificados
    assert tuple(p.quadro(m.entrada, r).destaques[-2:]) == (lista, "Um aviso.")


# ----------------------------------------------------------------- gravação
def test_bloco_do_projeto_vai_e_volta():
    assert p.para_projeto(p.novo()) is None
    m = verificado(T_d="3")
    bloco = json.loads(json.dumps(p.para_projeto(m.estado)))
    estado, aviso = p.do_projeto(bloco)
    assert aviso == "" and estado == {**m.estado, p.ACEITE.chave: ""}
    assert "atendido" not in json.dumps(bloco)
    outro = p.Pilarete()
    assert outro.abrir(bloco) == "" and outro.resultado is None
    outro.verificar()
    assert outro.resultado.memorial() == m.resultado.memorial()


@pytest.mark.parametrize("bloco", [3, [], {"versao": 1}, {"campos": 5}, "x"])
def test_bloco_ilegivel_abre_vazio(bloco):
    estado, aviso = p.do_projeto(bloco)
    assert estado == p.novo()
    assert aviso == ("Os dados do pilarete deste arquivo não puderam ser lidos. O módulo "
                     "abriu vazio.")


def test_item_de_lista_desconhecido_volta_vazio_com_aviso():
    bloco = p.para_projeto(preenchido().estado)
    bloco["campos"]["vinculacao"] = "SOLTO"
    estado, aviso = p.do_projeto(bloco)
    assert estado["vinculacao"] == "" and "Vínculo" in aviso
    assert estado["N_d"] == "400"


# ------------------------------------------------------------------- regras
def test_a_tela_nao_calcula():
    """As únicas idas ao núcleo são as cinco da lista do ruleset, e nenhum arquivo do
    módulo fala com a sapata."""
    for fonte in FONTES:
        texto = fonte.read_text(encoding="utf-8")
        nomes = {n for no in ast.walk(ast.parse(texto)) if isinstance(no, ast.Import)
                 for n in (a.name for a in no.names)}
        modulos = {no.module or "" for no in ast.walk(ast.parse(texto))
                   if isinstance(no, ast.ImportFrom)}
        assert "math.pi" not in texto, fonte.name
        assert not [x for x in modulos if "geotecni" in x or x.endswith(".sapata")
                    or x in ("formulario", "conferencia")], fonte.name
        assert "numpy" not in nomes
    codigo = FONTES[0].read_text(encoding="utf-8")
    chamadas = {no.func.id for no in ast.walk(ast.parse(codigo))
                if isinstance(no, ast.Call) and isinstance(no.func, ast.Name)}
    importadas = {a.asname or a.name for no in ast.walk(ast.parse(codigo))
                  if isinstance(no, ast.ImportFrom)
                  and (no.module or "").startswith("calc_core") for a in no.names}
    assert {c for c in chamadas & importadas if c[0].islower()} == {
        "verificar_pilarete", "escolher_armaduras", "classificar_faixa", "area_barra",
        "frases_obrigatorias_da_faixa_B"}


# --------------------------------------------------------------------- mesa
@pytest.fixture
def app():
    from ui.completo.app import AppSapataCompleto
    try:
        janela = AppSapataCompleto()
    except tk.TclError:
        pytest.skip("sem display")
    janela.geometry("1240x700")
    janela.update()
    yield janela
    janela.destroy()


def abrir(app):
    app.formulario.select(PILARETE)
    app.update()
    return app.pilarete


def preencher(painel, **outros):
    for chave, valor in {**DADOS, **outros}.items():
        painel.vars[chave].set(valor)


def a_mostra(widget) -> str:
    achados = []
    for w in widget.winfo_children():
        if w.winfo_ismapped():
            if "text" in w.configure():
                achados.append(str(w.cget("text")))
            achados.append(a_mostra(w))
    return "\n".join(achados)


def test_modulo_no_menu_com_as_quatro_paginas(app):
    assert ETAPAS[PILARETE][1] == "Pilarete" and SEPARADA < PILARETE
    painel = abrir(app)
    assert [painel.abas.tab(i, "text") for i in painel.abas.tabs()] == list(p.PAGINAS)
    assert painel.ajuda.balao is None


def test_botoes_f5_e_situacao_sao_do_modulo_aberto(app):
    app._carregar_exemplo()
    app._calcular()
    antes = app._resultado
    painel = abrir(app)
    assert "Verificar pilarete (F5)" in app.faixa.botoes["calcular"].cget("text")
    assert app.estado.botao.cget("text") == "Escolher armaduras"
    assert "Não verificado" in app.lateral._outra
    assert not app.status_esquerda.winfo_ismapped()
    assert not app.estado._selo.winfo_ismapped()
    preencher(painel)
    app.estado.botao.invoke()
    painel.usar(0)
    app.event_generate("<F5>")
    app.update()
    assert painel.modelo.resultado is not None
    assert app._resultado is antes                      # a sapata não foi tocada
    app.formulario.select(0)
    app.update()
    assert app.lateral._outra is None
    assert "Processar (F5)" in app.faixa.botoes["calcular"].cget("text")
    assert app.status_esquerda.winfo_ismapped()
    # E o contrário: processar a sapata não mexe no pilarete.
    guardado = painel.modelo.resultado
    app.formulario.v_hf.set("1.8")
    app._calcular()
    assert painel.modelo.resultado is guardado


def test_ajuda_e_uma_so_e_nao_empurra(app):
    painel = abrir(app)
    botoes = [w for w in _todos(painel) if hasattr(w, "ajuda") and w is not painel
              and isinstance(w, tk.Widget) and w.winfo_class() == "TButton"]
    # Como o usuário veria: posições dos campos antes e depois.
    campo = painel.controles["N_d"][0][0]
    antes = campo.winfo_rooty()
    botoes[0].invoke()
    app.update()
    primeiro = painel.ajuda.balao
    assert primeiro.winfo_ismapped() and campo.winfo_rooty() == antes
    botoes[1].invoke()
    app.update()
    assert not primeiro.winfo_exists() and painel.ajuda.balao.winfo_ismapped()
    botoes[1].invoke()
    assert painel.ajuda.balao is None


def _todos(widget):
    for w in widget.winfo_children():
        yield w
        yield from _todos(w)


def test_nada_muda_de_lugar_ao_trocar_as_escolhas(app):
    painel = abrir(app)
    preencher(painel)
    app.update()

    def lugares():
        app.update()
        return {k: (c[0][0].winfo_rootx(), c[0][0].winfo_rooty())
                for k, c in painel.controles.items()}
    antes = lugares()
    for chave, valor in (("vinculacao", esbeltez.VINCULADO_DOIS_EXTREMOS),
                         ("ell", "0,80"), ("ell", ""), ("ell", "1,20"),
                         ("modelo_de_calculo", cortante.MODELO_II),
                         ("tipo_de_topo", fendilhamento.TOPO_PLACA_METALICA),
                         ("emenda_na_base", ligacao.SEM_EMENDA)):
        painel.vars[chave].set(valor)
        agora = lugares()
        assert {k: v for k, v in agora.items() if v != antes[k]} == {}, chave


def test_coeficientes_travados_ate_confirmar(app):
    painel = abrir(app)

    def estados():
        return {str(painel.controles[k][0][0].cget("state")) for k in p.TRAVADOS}
    assert p.TRAVADOS == {"gamma_c_base", "gamma_s"} and estados() == {"readonly"}
    with mock.patch("ui.completo.criterios.messagebox.askyesno",
                    return_value=True) as pergunta:
        painel.trava.botao.invoke()
    pergunta.assert_called_once()
    assert estados() == {"normal"}
    painel.abas.select(1)
    app.update()
    assert painel.trava.travado and estados() == {"readonly"}


def test_opcoes_resultado_e_desenho(app):
    painel = abrir(app)
    assert p.SEM_DESENHO == painel.vazio.cget("text")
    preencher(painel)
    painel.escolher()
    app.update()
    assert painel.abas.index("current") == 1
    texto = a_mostra(painel)
    assert "Menor área de aço" in texto and p.RODAPE_DA_ESCOLHA in texto
    painel.usar(0)
    app.update()
    assert painel.abas.index("current") == 2
    # O campo mostra até quatro casas; o estado guarda a posição inteira.
    inteira = painel.modelo.estado["barras"][0][0]
    mostrada = painel._posicoes_v[0].get()
    assert len(mostrada) < len(inteira) and mostrada == p.curto(inteira)
    assert painel.caixa.get("1.0", "end").strip()
    painel.abas.select(3)
    app.update()
    assert painel.canvas.winfo_ismapped() and painel.canvas.find_all()
    painel.vars["N_d"].set("410")
    app.update()
    assert not painel.canvas.winfo_ismapped() and painel.vazio.winfo_ismapped()
    assert painel.modelo.nota_das_posicoes == p.DADOS_MUDARAM


def test_criterio_da_busca_invalido_avisa_em_armaduras(app):
    painel = abrir(app)
    preencher(painel)
    painel.v_busca["espacamentos_mm"].set("10; x")
    painel.escolher()
    assert "Espaçamentos (cm)" in painel.modelo.falta
    painel.v_busca["espacamentos_mm"].set("7,5")
    painel.escolher()
    assert {e.s_mm for e in painel.modelo.escolha.opcoes[0].resultado
            .armadura_posicionada.estribos} == {75.0}


def test_acrescentar_e_tirar_barra(app):
    painel = abrir(app)
    painel.acrescentar_barra()
    painel.acrescentar_barra()
    painel._posicoes_v[0].set("0,06")
    assert painel.modelo.estado["barras"] == [["0,06", ""], ["", ""]]
    painel.tirar_barra(0)
    assert painel.modelo.estado["barras"] == [["", ""]]


def test_projeto_leva_o_pilarete(app, tmp_path):
    carregar_so_a_sapata(app)

    def salvar(nome):
        with mock.patch("ui.completo.app.filedialog.asksaveasfilename",
                        return_value=str(tmp_path / nome)), mock.patch(
                "ui.completo.app.messagebox"):
            app._salvar_projeto()
        return (tmp_path / nome).read_text(encoding="utf-8")

    def abrir_arquivo(nome):
        with mock.patch("ui.completo.app.filedialog.askopenfilename",
                        return_value=str(tmp_path / nome)), mock.patch(
                "ui.completo.app.messagebox"):
            app._abrir_projeto()
    sem = salvar("sem.s7proj")
    assert "pilarete" not in sem
    painel = abrir(app)
    preencher(painel, T_d="3")
    painel.escolher()
    painel.usar(0)
    estado = dict(painel.modelo.estado)
    com = json.loads(salvar("com.s7proj"))
    bloco = com.pop("pilarete")
    assert com == json.loads(sem)
    abrir_arquivo("sem.s7proj")
    assert painel.modelo.estado == p.novo()             # o do projeto anterior sai
    assert painel.vars["N_d"].get() == ""
    abrir_arquivo("com.s7proj")
    assert painel.modelo.estado == estado and painel.modelo.resultado is None
    assert bloco["campos"]["N_d"] == "400"


def test_desenho_em_janela_estreita_e_larga(app):
    m = verificado()
    c = tk.Canvas(app)
    for largura in (380, 900):
        c.place(x=0, y=0, width=largura, height=600)
        app.update()
        desenhar(c, m.entrada, m.resultado)
        textos = [c.itemcget(i, "text") for i in c.find_all() if c.type(i) == "text"]
        assert "Elevação" in textos and "Seção (base)" in textos
        assert "ℓ = 1,20 m" in textos
        for trecho in ("Base", "Meio", "Topo"):
            assert any(t.startswith(f"{trecho}: ") for t in textos), trecho
        assert len({t for t in textos if t == "6,0 cm"}) == 1
        assert textos.count("6,0 cm") == 2              # o eixo da barra nas duas direções
        for i in c.find_all():
            x0, y0, x1, y1 = c.bbox(i)
            assert x0 >= -4 and y0 >= -4 and x1 <= largura + 4 and y1 <= 604
    assert next(t for _, t in legenda(m.entrada, m.resultado)).endswith("barras φ 10")
    c.destroy()


def test_desenho_do_estribo_duplo_tem_dois_estribos(app):
    m = verificado(h_secao="0,40", b_secao="0,40", ell="1,50", N_d="1200", M_Sd_x="60",
                   H_x="120")
    assert m.estado["numero_de_ramos"] == "4"
    c = tk.Canvas(app)
    simples = replace(m.resultado, armadura_posicionada=replace(
        m.resultado.armadura_posicionada, estribos=tuple(
            replace(e, interno=None)
            for e in m.resultado.armadura_posicionada.estribos)))
    desenhar(c, m.entrada, simples)
    antes = len(c.find_all())
    desenhar(c, m.entrada, m.resultado)
    assert len(c.find_all()) == antes + 6               # contorno e dois ganchos, com sombra
    assert "estribos duplos" in legenda(m.entrada, m.resultado)[2][1]


# ---------------------------------------------------------------------- web
ROTEIRO = '''
import json, sys
from ui.web import ponte as w
def agir(acao, **d): return json.loads(w.pilarete(json.dumps({"acao": acao, **d})))
inicio = json.loads(w.iniciar())
v = agir("abrir", bloco=None)
for k, x in json.loads(sys.stdin.read()).items(): v = agir("mudar", chave=k, valor=x)
s = {"campos": v, "antes": json.loads(w.desenho(json.dumps(
    {"nome": "pilarete", "w": 700, "h": 600})))}
s["escolha"] = agir("escolher", busca={k: x for k, _, x in inicio["pilarete"]["busca"]})
s["usou"] = agir("usar", indice=0)
s["desenho"] = json.loads(w.desenho(json.dumps({"nome": "pilarete", "w": 700, "h": 600})))
s["igual"] = agir("posicao", barra=0, eixo=0, valor=s["usou"]["barras"][0][0])["verificado"]
s["editou"] = agir("posicao", barra=0, eixo=0, valor="0,07")
s["duas"] = agir("por_barra")["barras"]
s["tirou"] = agir("tirar_barra", barra=0)["barras"]
projeto = {**inicio["exemplo"], "pilarete": s["usou"]["guardar"]}
s["aberto"] = json.loads(w.abrir(json.dumps(projeto)))["projeto"]["pilarete"]
s["sem"] = "pilarete" in json.loads(w.abrir(json.dumps(inicio["exemplo"])))["projeto"]
s["ilegivel"] = agir("abrir", bloco=5)["aviso"]
s["fora"] = sorted({m.split(".")[0] for m in sys.modules} & {"numpy", "yaml", "openpyxl"})
print(json.dumps(s))
'''


def test_web_da_o_mesmo_que_a_mesa():
    saida = subprocess.run(
        [sys.executable, "-c", ROTEIRO], cwd=RAIZ, capture_output=True, text=True,
        input=json.dumps(DADOS), timeout=100, check=False,
        env={"PYTHONPATH": f"{RAIZ}/ui/web/tk_falso:{RAIZ}", "PATH": ""})
    assert saida.returncode == 0, saida.stderr[-2000:]
    s = json.loads(saida.stdout)
    m = verificado()
    assert s["usou"]["resultado"]["texto_do_memorial"] == "\n".join(m.resultado.memorial())
    assert s["escolha"]["opcoes"] == [list(x) for x in p.linhas_das_opcoes(m.escolha)]
    assert [x["situacao"] for x in s["usou"]["resultado"]["linhas"]] == [
        x.situacao for x in p.quadro(m.entrada, m.resultado).linhas]
    assert s["antes"] == [] and len(s["desenho"]) > 30
    # Devolver o que o campo mostra não é edição; outro valor é.
    assert s["igual"] is True and s["editou"]["verificado"] is False
    assert s["editou"]["das_posicoes"] == ""
    assert len(s["duas"]) == len(s["tirou"]) + 1
    assert s["aberto"] == s["usou"]["guardar"] == p.para_projeto(m.estado)
    assert s["sem"] is False and s["ilegivel"] == p.BLOCO_ILEGIVEL
    assert s["fora"] == [], "o navegador só tem a biblioteca padrão"


@pytest.mark.parametrize("mudar", [
    {"f_ck_MPa": "1"}, {"h_secao": "0,01"}, {"ell": "99"}, {"numero_de_ramos": "4"},
    {"cobrimento_declarado_mm": "0"}, {"f_yk_longitudinal_MPa": "50"},
    {"N_d": "-1"}, {"H_x": "99999"}, {"gamma_s": "0,15"}])
def test_recusa_nao_mostra_nome_de_codigo(mudar):
    m = preenchido()
    m.escolher()
    m.usar(0)
    for chave, valor in mudar.items():
        m.mudar(chave, valor)
    m.verificar()
    assert m.resultado is not None or m.recusa or m.falta
    assert not re.search(r"[a-z]{3,}_\w|len\(|\w_[a-z]{4,}", m.recusa.replace(
        "s_mín", "").replace("s_máx", "")), m.recusa


@pytest.mark.parametrize("composto", p._COMPOSTOS)
def test_recusa_composta_tem_nome_legivel(composto):
    assert not re.search(r"[a-z]{3,}_\w|len\(|_MPa|_mm", p._COMPOSTOS[composto])


def test_barras_repetidas_e_cobrimento_incoerente_se_leem():
    m = verificado()
    m.mudar("cobrimento_declarado_mm", "60")
    m.verificar()
    if m.recusa:
        assert "Cobrimento e posição das barras" in m.recusa and "phi" not in m.recusa
    m = verificado()
    m.estado = {**m.estado, "barras": [m.estado["barras"][0]] * 2 + m.estado["barras"][2:]}
    m.verificar()
    assert m.recusa and not m.recusa.startswith("barras") and "_mm" not in m.recusa


def test_tabela_de_opcoes_na_ordem_dos_trechos():
    """Base, meio e topo com espaçamentos diferentes caem cada um na sua coluna."""
    escolha = verificado().escolha
    r = escolha.opcoes[0].resultado
    vaos = {p.BASE: 70.0, p.CORRENTE: 150.0, p.TOPO: 50.0}
    opcao = replace(escolha.opcoes[0], resultado=replace(r, trechos=tuple(
        replace(t, s_mm=vaos[t.nome]) for t in r.trechos)))
    linha = p.linhas_das_opcoes(replace(escolha, opcoes=(opcao,)))[0]
    assert [x.split("c/ ")[1] for x in linha[1:4]] == ["7 cm", "15 cm", "5 cm"]
