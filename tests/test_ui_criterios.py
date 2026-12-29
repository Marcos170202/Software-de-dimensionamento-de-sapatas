"""Etapa Critérios (`ui/completo/criterios.py`) e entrada de geometria."""
from __future__ import annotations

from unittest import mock

import pytest

from calc_core.sapata_isolada.materiais import Aco, Concreto

tk = pytest.importorskip("tkinter")
criterios = pytest.importorskip("ui.completo.criterios")
from tests.apoio_memorial import texto_das_folhas


@pytest.fixture
def app():
    from ui.completo.app import AppSapataCompleto
    try:
        janela = AppSapataCompleto()
    except tk.TclError:
        pytest.skip("sem display")
    janela.geometry("1360x860")
    janela._carregar_exemplo()
    janela.update()
    yield janela
    janela.destroy()


def _entradas(widget):
    for filho in widget.winfo_children():
        if filho.winfo_class() == "TEntry":
            yield filho
        yield from _entradas(filho)


def _destravar(trava, resposta=True):
    with mock.patch("ui.completo.criterios.messagebox.askyesno",
                    return_value=resposta) as pergunta:
        trava.botao.invoke()
    return pergunta


def test_nasce_travado_e_so_abre_com_confirmacao(app):
    c = app.formulario.criterios
    app.formulario.select(7)
    app.update()
    assert c.trava.travado
    assert {str(w.cget("state")) for w, _ in c._controles} == {
        "readonly", "disabled"}
    assert len(c._controles) == (len(criterios.CRITERIOS) + len(criterios.SIM_NAO)
                                 + 5)      # f_ck, agregado, cobrimento, f_yk, arranque
    _destravar(c.trava, resposta=False)
    assert c.trava.travado
    _destravar(c.trava).assert_called_once()
    assert [str(w.cget("state")) for w, _ in c._controles] == [
        livre for _, livre in c._controles]


def test_teclado_nao_altera_criterio_travado(app):
    c = app.formulario.criterios
    app.formulario.select(7)
    app.update()
    entrada = next(w for w, _ in c._controles if str(w.cget("textvariable"))
                   == str(c.vars["concreto.gamma_c"]))
    entrada.focus_force()
    entrada.event_generate("<Key-9>")
    app.update()
    assert c.vars["concreto.gamma_c"].get() == "1.4"
    _destravar(c.trava)
    entrada.insert("end", "5")
    assert c.vars["concreto.gamma_c"].get() == "1.45"


def test_trocar_de_etapa_trava_de_novo(app):
    app.formulario.select(7)
    app.update()
    _destravar(app.formulario.criterios.trava)
    app.formulario.select(0)
    app.update()
    assert app.formulario.criterios.trava.travado


def test_padroes_reproduzem_os_do_nucleo_sem_arredondar(app):
    """0.6667 na tela tem de chegar ao núcleo como 2/3 exato."""
    from calc_core.sapata_isolada.sapata import OpcoesProjeto
    f = app.formulario
    op = f.ler_opcoes()
    for c in criterios.CRITERIOS:
        if c.objeto == "opcoes":
            assert getattr(op, c.campo) == getattr(OpcoesProjeto(), c.campo)
    assert op.area_comprimida_minima == 2.0 / 3.0
    assert f.ler_solo_completo().fator_atrito_base == 2.0 / 3.0
    concreto, aco, _ = f.ler_materiais()
    assert (concreto.gamma_c, aco.gamma_s) == (Concreto().gamma_c, Aco().gamma_s)
    assert f.criterios.alterados() == []


@pytest.mark.parametrize("c", criterios.CRITERIOS, ids=lambda c: c.chave)
def test_cada_criterio_chega_ao_nucleo(app, c):
    f = app.formulario
    novo = c.padrao + 0.25
    f.criterios.vars[c.chave].set(f"{novo:.10g}".replace(".", ","))
    concreto, aco, _ = f.ler_materiais()
    casos = {caso.nome: caso for caso in f.ler_casos()}
    destino = {"concreto": concreto, "aco": aco, "solo": f.ler_solo_completo(),
               "opcoes": f.ler_opcoes(), **casos}[c.objeto]
    assert getattr(destino, c.campo) == pytest.approx(novo)
    assert len(f.criterios.alterados()) == 1
    assert c.rotulo in f.criterios.alterados()[0]


def test_alteracao_aparece_nos_alertas_no_memorial_e_no_calculo(app):
    app._calcular()
    antes = app._sapata.concreto.fcd
    assert not any("Critério alterado" in a for a in app._resultado.alertas)
    app.formulario.criterios.vars["concreto.gamma_c"].set("1.6")
    app.update()
    assert app.lateral._situacao[1] == "Desatualizado"
    app._calcular()
    assert app._sapata.concreto.fcd == pytest.approx(antes * 1.4 / 1.6)
    assert "γc do concreto = 1.6 (padrão 1.4" in (
        app.resultado.texto_alertas.get("1.0", "end"))
    conclusao = app.memorial.memorial.documento.capitulos[-1]
    assert any("γ_c do concreto = 1,6 (padrão 1,4" in item.replace("\u00a0", " ")
               for b in conclusao.blocos for item in getattr(b, "itens", ()))


@pytest.mark.parametrize("texto", ["", "abc", "0.9", "-1", "inf", "nan"])
def test_valor_invalido_recusa_o_calculo_dizendo_o_campo(app, texto):
    app.formulario.criterios.vars["concreto.gamma_c"].set(texto)
    with mock.patch("ui.completo.app.messagebox.showerror") as erro:
        app._calcular()
    assert app._resultado is None
    assert "γc do concreto" in erro.call_args[0][1]


def test_situacao_avisa_quando_fica_menos_seguro(app):
    c = app.formulario.criterios
    rotulo = c._situacoes["concreto.gamma_c"]
    assert rotulo.cget("text") == "padrão"
    c.vars["concreto.gamma_c"].set("1.2")
    assert "menos seguro" in rotulo.cget("text")
    c.vars["concreto.gamma_c"].set("1.5")
    assert rotulo.cget("text") == "alterado (padrão 1.4)"
    c.vars["opcoes.espacamento_max"].set("0.3")
    assert "menos seguro" in c._situacoes["opcoes.espacamento_max"].cget("text")


def test_uso_da_edificacao_preenche_os_psi_da_tabela_11_2(app):
    c = app.formulario.criterios
    c.uso.set("Residencial")
    c._aplicar_uso()
    q = next(x for x in app.formulario.ler_casos() if x.nome == "Q")
    assert (q.psi0, q.psi1, q.psi2) == (0.5, 0.4, 0.3)
    c.restaurar()
    assert c.alterados() == []


def test_projeto_salvo_devolve_os_criterios(app, tmp_path):
    f = app.formulario
    escolhas = {"concreto.gamma_c": "1.5", "solo.fs_tombamento": "2",
                "Q.psi1": "0.4", "opcoes.limite_recalque_mm": "20"}
    for chave, valor in escolhas.items():
        f.criterios.vars[chave].set(valor)
    caminho = str(tmp_path / "criterios.s7proj")
    with mock.patch("ui.completo.app.filedialog.asksaveasfilename",
                    return_value=caminho), \
         mock.patch("ui.completo.app.messagebox.showinfo"):
        app._salvar_projeto()
    f.criterios.restaurar()
    with mock.patch("ui.completo.app.filedialog.askopenfilename",
                    return_value=caminho), \
         mock.patch("ui.completo.app.messagebox.showinfo") as info:
        app._abrir_projeto()
    assert {k: f.criterios.vars[k].get() for k in escolhas} == escolhas
    assert "critérios diferentes do padrão" in info.call_args[0][1]
    assert len(f.criterios.alterados()) == len(escolhas)


# --------------------------------------------------------- dados da geometria
@pytest.mark.parametrize("campo,nome", [
    ("v_ap", "lado ap"), ("v_bp", "lado bp"), ("v_fck", "fck"),
    ("v_cobrimento", "cobrimento"), ("v_sigma_adm", "σadm"), ("v_hf", "hf")])
def test_campo_em_branco_recusa_em_vez_de_inventar_valor(app, campo, nome):
    getattr(app.formulario, campo).set("")
    with mock.patch("ui.completo.app.messagebox.showerror") as erro:
        app._calcular()
    assert app._resultado is None
    assert nome in erro.call_args[0][1]


def test_campo_invalido_fica_vermelho_e_volta(app):
    f = app.formulario
    entrada = next(e for e in _entradas(f)
                   if str(e.cget("textvariable")) == str(f.v_ap))
    f.v_ap.set("abc")
    assert str(entrada.cget("style")) == "Invalido.TEntry"
    f.v_ap.set("0,30")
    assert str(entrada.cget("style")) == "TEntry"


def test_croqui_mostra_e_destaca_as_medidas(app):
    f = app.formulario

    def textos():
        return [f.croqui.itemcget(i, "text") for i in f.croqui.find_all()
                if f.croqui.type(i) == "text"]

    f.select(0)
    app.update()
    assert "a_p = 0.2 m" in textos()
    assert any("saem do dimensionamento" in t for t in textos())
    f.modo_verificacao.set(True)
    for var, valor in ((f.v_geo_a, "2.2"), (f.v_geo_b, "2"), (f.v_geo_h, "0.6"),
                       (f.v_geo_h0, "0.3")):
        var.set(valor)
    assert {"a = 2.2 m", "b = 2 m", "h = 0.6 m", "h_0 = 0.3 m"} <= set(textos())
    f._destacar_cota("h")
    grossas = [i for i in f.croqui.find_all() if f.croqui.type(i) == "line"
               and float(f.croqui.itemcget(i, "width")) == 3]
    assert len(grossas) == 1


# ------------------------------------------------------------------- pilarete
def test_pilarete_tem_os_coeficientes_em_aba_travada(app):
    app._abrir_janela_pilarete()
    j = app.janela_pilarete
    j.update()
    entradas = list(_entradas(j._aba_criterios))
    assert {str(e.cget("textvariable")) for e in entradas} == {
        str(j.v_gamma_c), str(j.v_gamma_s)}
    assert {str(e.cget("state")) for e in entradas} == {"readonly"}
    j.abas.select(1)
    j.update()
    _destravar(j.trava)
    assert {str(e.cget("state")) for e in entradas} == {"normal"}
    j.abas.select(0)
    j.update()
    assert j.trava.travado


def test_alteracao_chega_ao_pdf_e_ao_excel(app, tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    app.formulario.criterios.vars["solo.fs_tombamento"].set("2")
    app._calcular()
    pdf, xlsx = tmp_path / "m.pdf", tmp_path / "m.xlsx"
    for destino, exportar in ((pdf, app._exportar_pdf),
                              (xlsx, app._exportar_excel)):
        with mock.patch("ui.completo.app.filedialog.asksaveasfilename",
                        return_value=str(destino)), \
             mock.patch("ui.completo.app.messagebox.showinfo"):
            exportar()
    assert pdf.read_bytes().startswith(b"%PDF")
    assert "FS ao tombamento = 2" in texto_das_folhas(app.memorial.memorial)
    celulas = [str(v) for ws in openpyxl.load_workbook(xlsx)
               for linha in ws.iter_rows(values_only=True) for v in linha if v]
    assert any("FS ao tombamento = 2" in v for v in celulas)


def test_planilha_de_cargas_nao_mexe_nos_psi(app):
    app.formulario.criterios.vars["Q.psi0"].set("0.8")
    app.formulario.preencher_casos(app.formulario.ler_casos()[:1],
                                   com_criterios=False)
    assert app.formulario.criterios.vars["Q.psi0"].get() == "0.8"
    app.formulario.preencher_casos(app.formulario.ler_casos()[:1])
    assert app.formulario.criterios.vars["Q.psi0"].get() == "0.7"
