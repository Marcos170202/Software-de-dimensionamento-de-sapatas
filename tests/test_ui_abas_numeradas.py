"""Testes da janela em abas numeradas (`ui/completo/app.py`)."""
from __future__ import annotations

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
