"""Índices de verdade em toda a interface, aço por elemento e armadura de punção."""
from __future__ import annotations

import tkinter as tk
from dataclasses import replace
from tkinter import ttk
from unittest import mock

import pytest

from calc_core.sapata_isolada.sapata import VerificacaoPuncao
from ui.completo import conferencia, projeto, simbolos
from ui.completo.resultado import armadura_transversal


@pytest.fixture
def app():
    from ui.completo.app import AppSapataCompleto
    try:
        janela = AppSapataCompleto()
    except tk.TclError:
        pytest.skip("sem display")
    janela.geometry("1240x860")
    janela._carregar_exemplo()
    janela.update()
    yield janela
    janela.destroy()


@pytest.mark.parametrize("texto, esperado", [
    ("γ_c", [("γ", 0), ("c", -1)]),
    ("A_s,mín [cm²]", [("A", 0), ("s,mín", -1), (" [cm²]", 0)]),
    ("fcd e fctd", [("f", 0), ("cd", -1), (" e ", 0), ("f", 0), ("ctd", -1)]),
    ("gamma_solo", [("γ", 0), ("solo", -1)]),
    ("8 phi 12.5", [("8 ", 0), ("Ø", 0), (" 12.5", 0)]),
    ("phi' = 30", [("φ", 0), ("' = 30", 0)]),
    ("(x)^{1/3}", [("(x)", 0), ("1/3", 1)]),
    ("Mx", [("M", 0), ("x", -1)]),
    ("s_max", [("s", 0), ("máx", -1)]),
])
def test_divide_o_texto_em_normal_subscrito_e_sobrescrito(texto, esperado):
    assert [(p.texto, p.nivel) for p in simbolos.partes(texto)] == esperado
    assert "".join(p.bruto for p in simbolos.partes(texto)) == texto


@pytest.mark.parametrize("texto", [
    "escopo_amplo_em_conferencia", "VINCULADO_DOIS_EXTREMOS", "NBR 6118:2023",
    "ruleset.yaml", "alfabeto", "C' (2d)", "Medidas"])
def test_nao_mexe_no_que_nao_e_simbolo(texto):
    assert not simbolos.tem_simbolo(texto)
    assert simbolos.plano(texto) == texto


# ------------------------------------------------------------ varredura da tela
def _descendentes(w):
    for filho in w.winfo_children():
        yield filho
        yield from _descendentes(filho)


def _crus(raiz) -> list[str]:
    """Todo texto que chega à tela ainda com símbolo escrito por extenso."""
    achados = []
    for w in _descendentes(raiz):
        if isinstance(w, tk.Canvas):
            vistos = [w.tk.call(str(w), "itemcget", i, "-text")
                      for i in w.find_all() if w.type(i) == "text"]
        elif isinstance(w, ttk.Treeview):
            vistos = [w.heading(c, "text") for c in w["columns"]]
            vistos += [v for i in w.get_children() for v in w.item(i, "values")]
        elif isinstance(w, tk.Text):
            vistos = w.get("1.0", "end").split() if not w.tag_ranges(
                "oculto") else []
        elif isinstance(w, ttk.Notebook):
            vistos = [w.tab(i, "text") for i in range(w.index("end"))]
        elif "text" in w.configure() or isinstance(w, simbolos.Rotulo):
            vistos = [w.cget("text")]
        else:
            continue
        achados += [str(v) for v in vistos if "_" in str(v)
                    and simbolos.tem_simbolo(str(v))]
    return achados


def test_nenhum_simbolo_por_extenso_na_janela_principal(app):
    app.formulario.criterios.vars["concreto.gamma_c"].set("1.5")
    app._calcular()
    for i in range(app.formulario.index("end")):
        app.formulario.select(i)
        app.update()
    assert _crus(app) == []


def test_nenhum_simbolo_por_extenso_no_pilarete_e_no_spt(app):
    from ui.completo.dialogo_sigma_adm import DialogoSigmaAdm
    app._abrir_janela_pilarete()
    app.update()
    assert _crus(app.janela_pilarete) == []
    with mock.patch.object(DialogoSigmaAdm, "wait_window", create=True):
        dialogo = DialogoSigmaAdm(app)
    app.update()
    assert _crus(dialogo) == []
    dialogo.destroy()


# ---------------------------------------------------------------- desenho e texto
def test_canvas_acompanha_mover_esconder_mudar_e_apagar(app):
    topo = tk.Toplevel(app)
    c = simbolos.com_simbolos(tk.Canvas(topo, width=200, height=80))
    c.pack()
    item = c.create_text(20, 20, text="h_f = 1", anchor="w", fill="black",
                         font=("Segoe UI", 9))

    def visiveis():
        return [t for i in c.find_all()
                if (t := c.tk.call(str(c), "itemcget", i, "-text"))]

    assert visiveis() == ["h", "f", "=", "1"]
    assert c.itemcget(item, "text") == "h_f = 1"
    antes = c.bbox(item)
    c.coords(item, 60, 20)
    assert c.bbox(item)[0] - antes[0] == 40
    c.itemconfigure(item, state="hidden")
    assert visiveis() == []
    c.itemconfigure(item, state="normal", text="sem")
    assert visiveis() == ["sem"]
    c.itemconfigure(item, text="k_v")
    c.delete(item)
    assert c.find_all() == ()


def test_rotulo_guarda_o_texto_e_quebra_linha(app):
    r = simbolos.rotular(app, text="γ_c")
    assert r.cget("text") == "γ_c"
    r.configure(text="τ_Sd ≤ τ_Rd1 em C' na seção", wraplength=60)
    assert r.winfo_reqheight() > 0 and int(r["width"]) <= 90
    assert isinstance(simbolos.rotular(app, text="Aço"), ttk.Label)


def test_colunas_do_memorial_nao_andam(app):
    caixa = tk.Text(tk.Toplevel(app), font=("DejaVu Sans Mono", 9), wrap="none",
                    width=60)
    caixa.pack()
    simbolos.inserir(caixa, "A_s,calc ....... 12 cm\nxxxxxxxx ....... 12 cm")
    app.update()
    a, b = (caixa.bbox(caixa.search("12", f"{n}.0"))[0] for n in (1, 2))
    assert abs(a - b) <= 1


def test_memorial_literal_conserva_cada_caractere(app):
    texto = "gamma_n = 1,00\nA_s,min = 3 cm² ; f_ck^2"
    caixa = tk.Text(app)
    simbolos.inserir(caixa, texto, literal=True)
    assert caixa.get("1.0", "end-1c") == texto


# --------------------------------------------------------------- PDF e Excel
def test_pdf_tem_indices_e_as_mesmas_folhas_do_nucleo(app, tmp_path):
    pymupdf = pytest.importorskip("pymupdf")
    from calc_core.sapata_isolada import pranchas
    app._calcular()
    args = (app._sapata, app._resultado, app._modelo)
    novo = pymupdf.open(simbolos.gerar_memorial_pdf(str(tmp_path / "n.pdf"), *args))
    velho = pymupdf.open(pranchas.gerar_memorial_pdf(str(tmp_path / "v.pdf"), *args))
    assert len(novo) == len(velho)
    texto = "".join(p.get_text() for p in novo)
    assert "f_cd" not in texto and "gamma" not in texto and "ØC" not in texto
    spans = [s for p in novo for b in p.get_text("dict")["blocks"]
             for ln in b.get("lines", ()) for s in ln["spans"]]
    assert any(s["text"].strip() == "cd" and s["size"] < 5.5 for s in spans)


def test_excel_grava_indice_de_verdade(app, tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    from ui.completo import excel_export
    app._calcular()
    caminho = str(tmp_path / "r.xlsx")
    with mock.patch("ui.completo.app.filedialog.asksaveasfilename",
                    return_value=caminho), mock.patch(
                        "ui.completo.app.messagebox"):
        app._exportar_excel()
    assert excel_export
    ws = openpyxl.load_workbook(caminho, rich_text=True).worksheets[0]
    ricos = [c.value for linha in ws.iter_rows() for c in linha
             if type(c.value).__name__ == "CellRichText"]
    assert any(getattr(p, "font", None) and p.font.vertAlign == "subscript"
               for v in ricos for p in v)


# ------------------------------------------------------------ aço por elemento
def test_aco_dos_arranques_muda_so_a_ancoragem_deles(app):
    app._calcular()
    base = app._resultado
    app.formulario.v_fyk_arranque.set("250")
    app._calcular()
    res = app._resultado
    assert (res.a, res.b, res.h) == (base.a, base.b, base.h)
    assert [x.As_adot for x in res.armaduras] == [
        x.As_adot for x in base.armaduras]
    assert (res.ancoragem_arranque["lb_necessario"]
            != base.ancoragem_arranque["lb_necessario"])
    assert any("Arranques do pilar em CA-25" in a for a in res.alertas)


def test_arranque_que_nao_ancora_reprova_na_tela_e_no_memorial(app):
    """O PDF dizia NÃO ATENDE e a tela, APROVADA."""
    app.formulario.criterios.vars["concreto.gamma_c"].set("1.5")
    app.formulario.v_fyk_arranque.set("250")
    app._calcular()
    res = app._resultado
    assert res.aprovado and res.reprovacoes
    assert not conferencia.aprovado(res)
    assert app.resultado.selo.cget("text") == "REPROVADA"
    assert "SITUAÇÃO GERAL: REPROVADA" in simbolos.texto_memorial(
        res, app._sapata)


def test_mesmo_aco_nos_arranques_nao_refaz_nada(app):
    app.formulario.v_fyk_arranque.set("500")
    with mock.patch.object(conferencia, "trocar_aco_do_arranque") as troca:
        app._calcular()
    troca.assert_not_called()


@pytest.mark.parametrize("fyk", [None, 250.0])
def test_projeto_guarda_o_aco_dos_arranques(app, tmp_path, fyk):
    f = app.formulario
    caminho = tmp_path / "p.s7proj"
    projeto.salvar_projeto(caminho, f.ler_pilar(), f.ler_solo_completo(),
                           *f.ler_materiais(), f.ler_casos(), f.ler_opcoes(), fyk)
    lido = projeto.carregar_projeto(caminho)
    assert lido["fyk_arranque"] == fyk
    f.v_fyk_arranque.set("600")
    f.preencher_materiais(lido["concreto"], lido["aco"], lido["cobrimento"],
                          lido["fyk_arranque"])
    assert f.criterios.fyk_arranque() == fyk


def test_projeto_recusa_aco_de_arranque_que_nao_existe(app, tmp_path):
    f = app.formulario
    caminho = tmp_path / "p.s7proj"
    projeto.salvar_projeto(caminho, f.ler_pilar(), f.ler_solo_completo(),
                           *f.ler_materiais(), f.ler_casos(), f.ler_opcoes(), 333.0)
    with pytest.raises(ValueError, match="333"):
        projeto.carregar_projeto(caminho)


# -------------------------------------------------- punção, cisalhamento, limites
def test_tabela_de_puncao_mostra_o_veredito_sem_cortar(app):
    app._calcular()
    app.resultado.abas.select(2)
    tabela = app.resultado.tab_puncao
    app.update()
    app.resultado.v_todas.set(True)     # vindo da tabela larga, sem combinações
    app.resultado._mudar_combinacoes()
    app.update()
    assert sum(tabela.column(c, "width") for c in tabela["columns"]) <= (
        tabela.winfo_width())
    assert len(tabela.get_children()) == len(app._resultado.puncao)


def test_diz_se_precisa_de_armadura_de_puncao(app):
    app._calcular()
    res = app._resultado
    assert "dispensada; sapata rígida" in armadura_transversal(res)

    def com(contorno, ok):
        return replace(res, rigida=False, puncao=[
            VerificacaoPuncao("ELU", contorno, 2.0, 1.0, 2.0, ok)])

    linha_c = "C' (a 2d da face) - tração diagonal"
    corte = "cisalhamento dir. X [kN/m]"
    assert "dispensada; τ_Sd ≤ τ_Rd1" in armadura_transversal(com(linha_c, True))
    assert "19.5.3.3" in armadura_transversal(com(linha_c, False))
    assert "dispensada; V_Sd ≤ V_Rd1" in armadura_transversal(com(corte, True))
    assert "19.4.2" in armadura_transversal(com(corte, False))


def test_avisa_os_limites_so_quando_pesam(app):
    def avisos():
        app._calcular()
        return "\n".join(conferencia.avisos(app._sapata, app._resultado))

    assert "sem o efeito do momento" in avisos()
    assert "armadura mínima" not in avisos() and "60 MPa" not in avisos()
    f = app.formulario
    for caso in (f.v_G, f.v_Q, f.v_W):
        for chave in ("Mx", "My", "Hx", "Hy"):
            caso[chave].set("0")
    assert avisos() == ""
    f.v_fyk.set("250")
    assert "armadura mínima" in avisos()
    f.v_fck.set("70")
    assert "60 MPa" in avisos()


def test_fck_e_aco_ficam_travados_em_criterios(app):
    c = app.formulario.criterios
    estados = {str(w.cget("textvariable")): str(w.cget("state"))
               for w, _ in c._controles}
    for var in (c.v_fck, c.v_fyk, c.v_fyk_arranque, c.v_agregado):
        assert estados[str(var)] == "disabled"
    assert estados[str(c.v_cobrimento)] == "readonly"


@pytest.mark.parametrize("campo", ["boa_aderencia",
                                   "considerar_excentricidade_puncao"])
def test_criterio_de_sim_ou_nao_chega_ao_nucleo(app, campo):
    f = app.formulario
    f.v_criterios[f"opcoes.{campo}"].set(False)
    assert getattr(f.ler_opcoes(), campo) is False
    assert any("= não" in a for a in f.criterios.alterados())
    f.preencher_opcoes(f.ler_opcoes())
    assert f.v_criterios[f"opcoes.{campo}"].get() is False
    f.criterios.restaurar()
    assert getattr(f.ler_opcoes(), campo) is True
