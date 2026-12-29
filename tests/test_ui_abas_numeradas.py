"""Testes da janela em abas numeradas (`ui/completo/app.py`)."""
from __future__ import annotations

import re
import zlib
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


def _mostrar_abas_ate(widget) -> None:
    """Seleciona, em cada notebook acima do widget, a aba que o contém."""
    while widget.master is not None:
        if widget.master.winfo_class() == "TNotebook":
            widget.master.select(widget)
        widget = widget.master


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
            barra = canvas.master.winfo_children()[0]
            _mostrar_abas_ate(canvas)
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
