"""Testes da janela em abas numeradas (`ui/completo/app.py`)."""
from __future__ import annotations

import re
import zlib
from dataclasses import replace
from unittest import mock

import pytest

tk = pytest.importorskip("tkinter")


@pytest.fixture
def app():
    from ui.completo.app import AppSapataCompleto
    try:
        janela = AppSapataCompleto()
    except tk.TclError:
        pytest.skip("sem display")
    janela.geometry("1360x860")
    janela.update()
    yield janela
    janela.destroy()


def _visiveis(app) -> list[int]:
    """Itens visíveis em cada canvas, passando por todas as abas de desenho."""
    for i in range(4):
        app._mostrar_desenho(i)
        app.update()
    return [sum(1 for item in c.find_all()
                if c.itemcget(item, "state") != "hidden")
            for c in app.visualizacao._canvases()]


def test_abas_na_ordem_de_trabalho(app):
    titulos = [app.formulario.tab(i, "text") for i in app.formulario.tabs()]
    assert [t[:2] for t in titulos] == ["1.", "2.", "3.", "4.", "5."]
    assert "Resultados" in titulos[-1]


def test_exemplo_calcula_e_abre_a_aba_de_resultados(app):
    app._carregar_exemplo()
    assert app._resultado is None
    app._calcular()
    app.update()
    assert app._resultado is not None
    assert app._resultado.recalques is not None
    assert app.formulario.select() == str(app.resultado)


def test_desenhos_voltam_ao_recalcular_depois_de_limpar(app):
    app._carregar_exemplo()
    app._calcular()
    antes = _visiveis(app)
    assert min(antes) > 5
    app._carregar_exemplo()
    assert len(app.visualizacao._coberturas) == 6
    app._calcular()
    assert _visiveis(app) == antes
    assert app.visualizacao._coberturas == []


def test_modelo_3d_se_reenquadra_ao_mudar_o_tamanho(app):
    app._carregar_exemplo()
    app._calcular()
    app.update()
    vis = app.visualizacao.aba_3d.visualizador
    focal = vis.focal
    app.geometry("1180x700")
    app.update()
    lado = min(vis.canvas.winfo_width(), vis.canvas.winfo_height())
    assert vis.focal != focal
    assert vis.focal == pytest.approx(lado * 3.2)


def test_editar_entrada_avisa_que_o_resultado_ficou_antigo(app):
    app._carregar_exemplo()
    app._calcular()
    app.update()
    assert not app.resultado.aviso_obsoleto.winfo_ismapped()
    app.formulario.v_G["N"].set("900")
    app.update()
    assert app.resultado.aviso_obsoleto.winfo_ismapped()
    app._calcular()
    app.update()
    assert not app.resultado.aviso_obsoleto.winfo_ismapped()


def test_exemplo_nao_apaga_dados_digitados_sem_perguntar(app):
    app.formulario.v_fck.set("40")
    with mock.patch("ui.completo.app.messagebox.askyesno",
                    return_value=False) as pergunta:
        app._carregar_exemplo()
    pergunta.assert_called_once()
    assert app.formulario.v_fck.get() == "40"


def _mostrar_abas_ate(widget):
    """Seleciona, em cada notebook acima do widget, a aba que o contém.
    Devolve a mais interna, cujo primeiro filho é a barra de botões."""
    interna = None
    while widget.master is not None:
        if widget.master.winfo_class() == "TNotebook":
            widget.master.select(widget)
            interna = interna or widget
        widget = widget.master
    return interna


def _larguras_das_abas(notebook) -> dict[str, int]:
    larguras: dict[str, int] = {}
    for x in range(notebook.winfo_width()):
        try:
            aba = notebook.tab(notebook.index(f"@{x},12"), "text")
        except tk.TclError:
            continue
        larguras[aba] = larguras.get(aba, 0) + 1
    return larguras


@pytest.mark.parametrize("abertura", ["1180x700", "1360x860"])
def test_nada_sai_cortado_na_janela_minima(abertura):
    """Mede ANTES de alargar: a divisão guarda a proporção com que nasceu.
    A referência é a janela larga, em que tudo cabe — não depende da fonte."""
    from ui.completo.app import AppSapataCompleto
    try:
        app = AppSapataCompleto()
    except tk.TclError:
        pytest.skip("sem display")
    try:
        app.geometry(abertura)
        app.update()
        app._carregar_exemplo()
        app._calcular()
        app.update()
        app.geometry("1180x700")
        app.update()
        assert app.winfo_width() == 1180
        livros = (app.resultado.abas, app.visualizacao)
        apertadas = [_larguras_das_abas(n) for n in livros]
        for canvas in app.visualizacao._canvases():
            barra = _mostrar_abas_ate(canvas).winfo_children()[0]
            app.update()
            for item in barra.winfo_children():
                if item.winfo_class() != "TSeparator":
                    assert item.winfo_width() >= item.winfo_reqwidth(), (
                        item.cget("text"))
        app.geometry("1900x860")
        app.update()
        assert apertadas == [_larguras_das_abas(n) for n in livros]
    finally:
        app.destroy()


def test_saidas_citam_a_nbr_6122_da_edicao_do_acervo(app, tmp_path):
    """O acervo é a edição de 2022; a de 2019 não existe nele."""
    from calc_core.sapata_isolada.pranchas import gerar_memorial_pdf
    from ui.completo import resultado

    app._carregar_exemplo()
    app._calcular()
    texto = app.resultado.texto_memorial.get("1.0", "end")
    assert "ABNT NBR 6122:2022" in texto
    assert "6122:2019" not in texto
    pdf = tmp_path / "memorial.pdf"
    gerar_memorial_pdf(str(pdf), app._sapata, app._resultado, app._modelo)
    folhas = b"".join(zlib.decompress(s) for s in re.findall(
        rb"stream\r?\n(.*?)\r?\nendstream", pdf.read_bytes(), re.DOTALL))
    assert b"NBR 6118:2023 / NBR 6122:2022" in folhas
    assert b"6122:2019" not in folhas
    itens = [v for k, v in vars(resultado).items() if k.startswith("ITEM_")]
    assert itens and not [i for i in itens if "6122:2019" in i]


def test_desenhos_2d_nao_perdem_a_parte_de_baixo(app):
    """Na janela mínima o desenho inteiro existe e se alcança rolando."""
    app.geometry("1180x700")
    app.update()
    app._carregar_exemplo()
    app._calcular()
    v = app.visualizacao
    for pintor in (v.aba_momentos.mapa2d, v.aba_reacao.painel,
                   v.aba_perfil.painel):
        canvas = pintor.canvas
        _mostrar_abas_ate(canvas)
        app.update()
        visor = canvas.master
        assert canvas.bbox("all")[3] <= canvas.winfo_height()
        assert visor.winfo_height() < canvas.winfo_height()
        canvas.event_generate("<Button-5>")
        for _ in range(20):
            visor.yview_scroll(1, "units")
        app.update()
        assert visor.yview()[1] == 1.0
        assert canvas.winfo_y() + canvas.winfo_height() == visor.winfo_height()


def test_armaduras_lado_a_lado_com_os_valores_do_nucleo(app):
    app._carregar_exemplo()
    app._calcular()
    res = app._resultado
    x, y = res.armaduras

    def tabela() -> dict:
        t = app.resultado.tab_armaduras
        return {t.item(i, "values")[0]: (t.item(i, "values")[1:],
                                         t.item(i, "tags"))
                for i in t.get_children()}

    linhas = tabela()
    assert linhas["M_d [kN·m]"][0] == (f"{x.Md:.1f}", f"{y.Md:.1f}")
    assert linhas["A_s,mín [cm²]"][0] == (f"{x.As_min*1e4:.2f}",
                                          f"{y.As_min*1e4:.2f}")
    assert linhas["Espaçamento"] == (("OK", "OK"), ("OK",))

    # Uma direção reprovada: a linha certa acusa, e só ela.
    ruim = replace(res, armaduras=[x, replace(y, espacamento_ok=False)])
    app.resultado._atualizar_armaduras(ruim)
    linhas = tabela()
    assert linhas["Espaçamento"] == (("OK", "NÃO OK"), ("NÃO OK",))
    assert linhas["Ancoragem"] == (("OK", "OK"), ("OK",))


def test_tabela_de_armaduras_mantem_a_rolagem_na_janela_minima(app):
    app.geometry("1180x700")
    app.update()
    app._carregar_exemplo()
    app._calcular()
    _mostrar_abas_ate(app.resultado.tab_armaduras)
    app.update()
    quadro = app.resultado.frame_armaduras
    barra = next(w for w in quadro.winfo_children()
                 if w.winfo_class() == "TScrollbar")
    assert barra.winfo_width() >= barra.winfo_reqwidth()
    assert barra.winfo_x() + barra.winfo_width() <= quadro.winfo_width()
