"""O método do momento segundo Bastos na tela, no arquivo do projeto, no
memorial e na planilha (REQ-UI-BASTOS-01 a 03)."""
from __future__ import annotations

import json
from dataclasses import replace

import pytest

pytest.importorskip("tkinter")
openpyxl = pytest.importorskip("openpyxl")

from calc_core.sapata_isolada.acoes import CasoCarga, Esforcos, gerar_combinacoes
from calc_core.sapata_isolada.momentos_bastos import NOMES_METODO
from calc_core.sapata_isolada.sapata import GeometriaImposta, OpcoesProjeto, Sapata
from tests.test_momentos_bastos import EX1, EX3, sapata
from ui.completo import conferencia, exemplo, leitura, projeto
from ui.completo.documento import Conta, Contas, Identificacao, Lista, Paragrafo
from ui.completo.excel_export import exportar_relatorio_excel
from ui.completo.formulario import MODELOS_MOMENTO, PainelEntrada, ajuda_do_momento
from ui.completo.memorial_conteudo import montar
from ui.completo.texto_numeros import n

FACE = "Calculado na face do pilar: o método escolhido não foi aplicado"


def _calcular(caso, h, metodo, **op):
    s = sapata(caso, h, metodo, **op)
    return s, conferencia.dimensionar(s)


def _textos(s, res) -> str:
    doc = montar(Identificacao(), s, res)
    return repr(doc)


def test_padrao_vem_primeiro_e_os_nomes_sao_os_do_nucleo():
    assert list(MODELOS_MOMENTO) == list(NOMES_METODO)
    assert next(iter(MODELOS_MOMENTO)) == OpcoesProjeto().metodo_momento


def test_ajuda_conforme_a_escolha():
    flexivel = ("Só para sapata flexível, com a geometria imposta e "
                "excentricidade em no máximo uma direção.")
    assert ajuda_do_momento("bastos_retangulos", "flexao") == flexivel
    assert ajuda_do_momento("bastos_trapezios", "bielas") == flexivel
    assert ajuda_do_momento("bastos_ceb70", "bielas") == (
        "Com bielas e tirantes, este momento é só comparação.")
    assert ajuda_do_momento("bastos_ceb70", "flexao") == ""
    assert ajuda_do_momento("face_pilar", "bielas") == ""


def test_formulario_le_o_que_preencheu_e_a_ajuda_nao_empurra_nada():
    import tkinter as tk
    try:
        raiz = tk.Tk()
    except tk.TclError:
        pytest.skip("sem tela")
    try:
        form = PainelEntrada(raiz)
        form.pack()
        raiz.update()
        altura = form.ajuda_momento.winfo_reqheight()
        for metodo in MODELOS_MOMENTO:
            form.preencher_opcoes(OpcoesProjeto(metodo_momento=metodo))
            raiz.update()
            assert form.ler_opcoes().metodo_momento == metodo
            assert form.ajuda_momento.winfo_reqheight() == altura
            assert form.ajuda_momento.cget("text") == ajuda_do_momento(metodo, "bielas")
    finally:
        raiz.destroy()


@pytest.fixture
def salvo(tmp_path):
    pilar, solo, concreto, aco, cobrimento, casos = exemplo.dados()
    arquivo = tmp_path / "p.s7proj"
    projeto.salvar_projeto(arquivo, pilar, solo, concreto, aco, cobrimento, casos,
                           OpcoesProjeto(metodo_momento="bastos_ceb70"))
    return arquivo


def test_projeto_guarda_o_metodo(salvo):
    assert projeto.carregar_projeto(salvo)["opcoes"].metodo_momento == "bastos_ceb70"


def test_projeto_antigo_abre_com_a_face_e_metodo_desconhecido_e_erro(salvo):
    dados = json.loads(salvo.read_text("utf-8"))
    del dados["opcoes"]["metodo_momento"]
    salvo.write_text(json.dumps(dados), "utf-8")
    assert projeto.carregar_projeto(salvo)["opcoes"].metodo_momento == "face_pilar"
    dados["opcoes"]["metodo_momento"] = "bastos"
    salvo.write_text(json.dumps(dados), "utf-8")
    with pytest.raises(ValueError, match=r"metodo_momento.*'bastos'"):
        projeto.carregar_projeto(salvo)


def test_memorial_traz_os_tres_momentos_na_ordem():
    s, res = _calcular(EX3, 0.70, "bastos_ceb70")
    doc = montar(Identificacao(), s, res)
    blocos = [b for c in doc.capitulos for b in c.blocos]
    contas = [b.linhas for b in blocos if isinstance(b, Contas)
              and any(x.simbolo == "M_método" for x in b.linhas)]
    assert len(contas) == 2
    y = contas[1][:3]
    assert [(c.simbolo, c.resultado.split("\xa0")[0], c.comparacao) for c in y] == [
        ("M_método", "540,1", "Bastos, eq. 1.27"),
        ("M_face", "572,7", "critério do software"),
        ("M_d", "572,7", "governa a face do pilar")]
    texto = repr(doc)
    assert "segundo Bastos (2023)" in texto
    assert "BASTOS, P. S. Sapatas de fundação. Bauru: UNESP, out. 2023." in texto
    # a conta de A_s usa a altura útil da flexão
    for linhas, ar in zip(contas, res.armaduras, strict=True):
        conta: Conta = next(c for c in linhas if c.simbolo == "A_s")
        assert f"[{ar.d_flexao * 100:.1f}".replace(".", ",") in conta.substituicao
    listas = [t for b in blocos if isinstance(b, Lista) for t in b.itens]
    assert any("Foi adotado o da face" in t for t in listas)


@pytest.mark.parametrize("metodo", ["bastos_retangulos", "bastos_trapezios"])
def test_recusa_aparece_no_memorial_na_tela_e_na_planilha(metodo, tmp_path):
    s, res = _calcular(EX1, 0.65, metodo)           # sapata rígida: recusa
    assert not conferencia.aprovado(res)
    texto = _textos(s, res)
    assert FACE in texto and "a sapata é rígida" in texto
    assert "BASTOS, P. S." not in texto and "M_método" not in texto
    assert leitura.metodo_do_momento(res) == FACE
    assert leitura.nota_do_mapa(res) == ""
    rotulos = [x.rotulo for x in leitura.quadro_de_armaduras(res)]
    assert "Momento do método [kN·m]" not in rotulos
    assert FACE in rotulos
    exportar_relatorio_excel(tmp_path / "r.xlsx", s, res)
    celulas = [str(c.value) for linha in openpyxl.load_workbook(
        tmp_path / "r.xlsx").active for c in linha]
    assert FACE in celulas
    assert any(t.startswith("Método de momento") for t in celulas)


def test_sem_o_metodo_nada_muda_no_memorial():
    s, res = _calcular(EX1, 0.65, None)
    texto = _textos(s, res)
    assert "Bastos" not in texto and "M_método" not in texto
    assert leitura.nota_do_mapa(res) == leitura.metodo_do_momento(res) == ""


def test_sapata_flexivel_diz_por_que_nao_e_aprovada():
    _, res = _calcular(EX3, 0.45, "bastos_trapezios")
    assert res.momento_bastos.aplicado and not res.rigida
    assert not conferencia.aprovado(res)
    assert [r for r in res.reprovacoes if "flexível" in r] == [
        "Sapata flexível: a altura de 0,45 m é menor que os 0,67 m da sapata rígida."]
    assert not any("só dá como aprovada" in a for a in res.alertas)
    assert not any("flexível" in a for a in _calcular(EX1, 0.65, None)[1].reprovacoes)


def test_com_bielas_o_texto_diz_que_e_comparacao():
    s, res = _calcular(EX1, 0.65, "bastos_ceb70", modelo_armadura_rigida="bielas")
    doc = montar(Identificacao(), s, res)
    assert any(isinstance(b, Paragrafo) and "momento fletor serve de comparação" in b.texto
               for c in doc.capitulos for b in c.blocos)
    assert replace(res.momento_bastos).aplicado


@pytest.mark.parametrize("modelo", ["rigido", "elastico", "grelha", "envoltoria"])
def test_modelo_do_solo_nao_reduz_o_momento_e_o_texto_diz_quem_governa(modelo):
    """REQ-UI-BASE-01."""
    _, res = _calcular(EX3, 0.45, None, modelo_reacao=modelo)
    assert not any("contra a segurança" in a for a in res.alertas)
    frases = leitura.comparacao_de_momentos(res)
    if modelo == "rigido":
        assert frases == [] and leitura.nota_do_mapa(res) == ""
        return
    for ar, frase in zip(res.armaduras, frases, strict=False):
        assert ar.Md == max(ar.Md_linear, ar.Md_modelo)
        assert n(ar.Md_linear, 1) in frase and n(ar.Md_modelo, 1) in frase
        assert ("o modelo não reduz a armadura" in frase) == (
            ar.Md_linear >= ar.Md_modelo)
        assert ("Só comparação" in frase) == (ar.modelo == "bielas")
    assert "foi resolvido só na combinação" in frases[-1]
    assert (leitura.nota_do_mapa(res) == leitura.NOTA_DO_MAPA) == any(
        ar.Md_modelo > ar.Md_linear for ar in res.armaduras)


def test_momento_limitado_avisa_no_mapa_e_nos_alertas():
    """REQ-BASE-02 (v26), com os números de REQ-BASE-07."""
    pilar, solo, concreto, aco, cob, _ = exemplo.dados()
    solo.sigma_adm = 5000.0
    pilar.ap = pilar.bp = 0.4
    s = Sapata(pilar, solo, concreto, aco, gerar_combinacoes(
        [CasoCarga("G", Esforcos(1000 / 1.4, 600 / 1.4, 900 / 1.4, 0.0, 0.0))]),
        cobrimento=cob, opcoes=OpcoesProjeto(
            geometria_imposta=GeometriaImposta(3.0, 2.0, 0.9, 0.9)))
    res = conferencia.dimensionar(s)
    assert res.rigida and all(a.Md_linear < a.Md_faixa for a in res.armaduras)
    assert leitura.nota_do_mapa(res) == leitura.NOTA_DO_MAPA
    assert sum("O momento foi limitado a" in a for a in res.alertas) == 2


BLOCO = (1500, 0, 0, 1.60, 1.60, 0.60, 0.60)
"""Pilar largo e sapata alta: a altura útil da flexão fica abaixo de d."""


def test_quadro_da_tela_traz_os_numeros_do_nucleo(tmp_path):
    s, res = _calcular(EX3, 0.70, "bastos_ceb70")
    mb = res.momento_bastos
    linhas = {x.rotulo: x.valores for x in leitura.quadro_de_armaduras(res)}
    dirs = [mb.direcoes[a.direcao] for a in res.armaduras]
    assert dirs[1].M_metodo != pytest.approx(dirs[1].M_padrao, rel=0.01)
    assert linhas["Momento do método [kN·m]"] == tuple(f"{m.M_metodo:.1f}" for m in dirs)
    assert linhas["Momento na face do pilar [kN·m]"] == tuple(
        f"{m.M_padrao:.1f}" for m in dirs)
    assert linhas["Quem governa"][1] == "a face do pilar"
    assert "Altura útil na flexão [m]" not in linhas
    assert leitura.nota_do_mapa(res) == leitura.NOTA_DO_MAPA
    exportar_relatorio_excel(tmp_path / "r.xlsx", s, res)
    celulas = [str(c.value) for linha in openpyxl.load_workbook(
        tmp_path / "r.xlsx").active for c in linha]
    m = dirs[1]
    assert any(t.startswith(f"{m.M_metodo:.1f} / {m.M_padrao:.1f} / {m.M_d:.1f} ")
               for t in celulas)


def test_altura_util_da_flexao_quando_o_metodo_a_limita():
    s, res = _calcular(BLOCO, 0.90, "bastos_ceb70")
    assert res.momento_bastos.aplicado
    assert all(a.d_flexao < a.d - 0.05 for a in res.armaduras)
    linhas = {x.rotulo: x.valores for x in leitura.quadro_de_armaduras(res)}
    assert linhas["Altura útil na flexão [m]"] == tuple(
        f"{a.d_flexao:.3f}" for a in res.armaduras)
    doc = montar(Identificacao(), s, res)
    contas = [c for cap in doc.capitulos for b in cap.blocos if isinstance(b, Contas)
              for c in b.linhas if c.simbolo == "A_s"]
    for conta, ar in zip(contas, res.armaduras, strict=True):
        assert f"[{ar.d_flexao * 100:.1f}".replace(".", ",") in conta.substituicao


def test_carimbo_do_pdf_do_nucleo_conta_todas_as_folhas(tmp_path):
    fitz = pytest.importorskip("fitz")
    from calc_core.sapata_isolada.pranchas import gerar_memorial_pdf
    from ui.completo.modelo import construir_modelo_visual
    s, res = _calcular(EX1, 0.65, "bastos_trapezios")       # recusa: texto longo
    gerar_memorial_pdf(tmp_path / "m.pdf", s, res, construir_modelo_visual(s, res))
    with fitz.open(tmp_path / "m.pdf") as pdf:
        for i, pagina in enumerate(pdf, 1):
            assert f"{i}/{len(pdf)}" in pagina.get_text()
