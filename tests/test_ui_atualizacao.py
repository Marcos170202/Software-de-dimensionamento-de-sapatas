"""Atualização entre as etapas, conferência de valores, envio para o memorial e
combinações ocultas (`ui.completo`)."""
from __future__ import annotations

import time
import tkinter as tk
from dataclasses import replace
from unittest import mock

import pytest

pytest.importorskip("tkinter")

from ui.completo import app as modulo_app
from ui.completo import projeto


@pytest.fixture
def app(monkeypatch):
    monkeypatch.setattr(modulo_app, "ESPERA_MS", 40)
    try:
        janela = modulo_app.AppSapataCompleto()
    except tk.TclError:
        pytest.skip("sem display")
    janela._carregar_exemplo()
    with mock.patch.object(modulo_app, "messagebox") as caixas:
        janela.caixas = caixas
        yield janela
    janela.destroy()


def _esperar(app, segundos: float = 0.6) -> None:
    fim = time.time() + segundos
    while time.time() < fim:
        app.update()
        time.sleep(0.01)


def _memorial(app) -> str:
    return app.resultado.texto_memorial.get("1.0", "end")


# ------------------------------------------------------------------ atualização
def test_mudar_um_dado_atualiza_tudo_sem_trocar_de_tela(app):
    app._calcular()
    app.formulario.select(1)
    antes = app._resultado.a
    app.formulario.v_G["N"].set("1500")
    assert app._desatualizado and "Desatualizado" in app.estado.texto
    _esperar(app)
    assert not app._desatualizado
    assert "Em dia" in app.estado.texto
    assert app.formulario.index("current") == 1
    novo = app._resultado
    assert novo.a > antes
    # Cabeçalho, memorial, 3D e cortes são todos do mesmo cálculo.
    medida = f"{novo.a:.2f}"
    assert medida in app.resultado.dims.cget("text")
    assert f"a (direção X) ....... {medida} m" in _memorial(app)
    v = app.visualizacao
    assert v.aba_3d.visualizador.peca.a == novo.a
    assert v.aba_cortes.desenhos["X"].peca.a == novo.a
    app.caixas.showerror.assert_not_called()


def test_dado_incompleto_nao_abre_caixa_e_diz_o_motivo(app):
    app._calcular()
    velho = app._resultado
    app.formulario.v_ap.set("")
    _esperar(app)
    assert app._desatualizado and app._resultado is velho
    assert "a_p" in app.estado.texto or "ap" in app.estado.texto
    app.caixas.showerror.assert_not_called()
    app.formulario.v_ap.set("0.30")
    _esperar(app)
    assert not app._desatualizado


def test_nao_calcula_sozinho_antes_do_primeiro_pedido_nem_desligado(app):
    app.formulario.v_G["N"].set("900")
    _esperar(app, 0.3)
    assert app._resultado is None
    app._calcular()
    velho = app._resultado
    app.v_automatico.set(False)
    app.formulario.v_G["N"].set("1500")
    _esperar(app, 0.3)
    assert app._resultado is velho and app._desatualizado
    app.v_automatico.set(True)      # religar põe em dia
    _esperar(app)
    assert not app._desatualizado


def test_abrir_outro_projeto_cancela_a_atualizacao_pendente(app):
    app._calcular()
    app.formulario.v_G["N"].set("1500")
    app._invalidar_resultado("outro projeto")
    _esperar(app, 0.3)
    assert app._resultado is None


def test_verificar_valores_diz_o_que_mudou(app):
    app._calcular()
    app._verificar_valores()
    assert "Tudo em dia" in app.caixas.showinfo.call_args.args[1]
    app.v_automatico.set(False)
    app.formulario.v_sigma_adm.set("120")
    app._verificar_valores()
    texto = app.caixas.showinfo.call_args.args[1]
    assert "desatualizados" in texto and "Dimensões: 2.10 × 2.05" in texto
    app.formulario.v_ap.set("")
    app._verificar_valores()
    app.caixas.showwarning.assert_called_once()


@pytest.mark.parametrize("metodo", ["_exportar_pdf", "_exportar_excel"])
def test_nunca_exporta_resultado_vencido(app, metodo):
    app._calcular()
    app.v_automatico.set(False)
    app.formulario.v_sigma_adm.set("120")
    with mock.patch.object(modulo_app.filedialog, "asksaveasfilename",
                           return_value="") as salvar:
        getattr(app, metodo)()
        assert not app._desatualizado and salvar.called     # refez antes
        salvar.reset_mock()
        app.formulario.v_ap.set("")
        getattr(app, metodo)()
        assert not salvar.called
        app.caixas.showerror.assert_called_once()


# --------------------------------------------------------------------- memorial
def test_cada_etapa_vai_para_o_memorial_e_acompanha_os_dados(app):
    app._calcular()
    inteiro = _memorial(app)
    assert "ANEXO" not in inteiro
    for i in range(5):
        app.formulario.select(i)
        app.update()
        app.estado.botao_enviar.invoke()
    texto = _memorial(app)
    for titulo in ("A1. GEOMETRIA", "A2. CARGAS", "A3. SOLO", "A4. ARMADURAS",
                   "A5. RESULTADOS"):
        assert titulo in texto
    # O memorial do núcleo continua inteiro na frente do anexo.
    assert texto.startswith(inteiro.rstrip())
    assert all(c.nome[:25] in texto for c in app._sapata.combinacoes)
    app.formulario.v_G["N"].set("987")
    _esperar(app)
    assert "987.0" in _memorial(app).split("A2. CARGAS")[1]
    app.formulario.select(1)
    app.update()
    assert "✓ Cargas" in app.estado.botao_enviar.cget("text")
    app.estado.botao_enviar.invoke()
    assert "CARGAS" not in _memorial(app)
    assert not app.resultado.enviados["Cargas"].get()


def test_criterios_nao_tem_botao_de_envio(app):
    app.formulario.select(5)
    app.update()
    assert not app.estado.botao_enviar.winfo_ismapped()
    app.formulario.select(0)
    app.update()
    assert app.estado.botao_enviar.winfo_ismapped()


def test_pdf_leva_as_etapas_enviadas(app, tmp_path):
    pymupdf = pytest.importorskip("pymupdf")
    app._calcular()
    app.resultado.enviados["Solo"].set(True)
    pdf = str(tmp_path / "m.pdf")
    with mock.patch.object(modulo_app.filedialog, "asksaveasfilename",
                           return_value=pdf):
        app._exportar_pdf()
    texto = "".join(p.get_text() for p in pymupdf.open(pdf))
    assert "A1. SOLO" in texto and "Areia compacta" in texto


def test_projeto_guarda_as_etapas_enviadas(app, tmp_path):
    arq = str(tmp_path / "p.s7proj")
    app.resultado.enviados["Cargas"].set(True)
    with mock.patch.object(modulo_app.filedialog, "asksaveasfilename",
                           return_value=arq):
        app._salvar_projeto()
    app.resultado.enviados["Cargas"].set(False)
    app.resultado.enviados["Solo"].set(True)
    with mock.patch.object(modulo_app.filedialog, "askopenfilename",
                           return_value=arq):
        app._abrir_projeto()
    assert [m for m, v in app.resultado.enviados.items() if v.get()] == ["Cargas"]
    import json
    import pathlib
    dados = json.loads(pathlib.Path(arq).read_text(encoding="utf-8"))
    dados["memorial"] = ["Outra coisa"]
    pathlib.Path(arq).write_text(json.dumps(dados), encoding="utf-8")
    with pytest.raises(ValueError, match="memorial"):
        projeto.carregar_projeto(arq)


# ----------------------------------------------------------- combinações ocultas
def test_combinacoes_ocultas_mostram_a_pior_e_as_que_nao_atendem(app):
    app._calcular()
    r, res = app.resultado, app._resultado

    def linhas(arv):
        return [arv.item(i, "values") for i in arv.get_children()]

    assert len(linhas(r.tab_tensoes)) == 1
    pior = max(res.tensoes, key=lambda t: t.sigma_max / t.limite)
    assert linhas(r.tab_tensoes)[0][0] == pior.combinacao
    assert "Combinação" not in r.tab_tensoes["displaycolumns"]
    contornos = {p.contorno for p in res.puncao}
    assert len(linhas(r.tab_puncao)) == len(contornos)

    # Uma combinação que não atende nunca fica escondida.
    outra = next(t for t in res.tensoes if t is not pior)
    ruim = replace(res, tensoes=[replace(t, ok=t is not outra)
                                 for t in res.tensoes])
    r._atualizar_verificacoes(ruim)
    assert {x[0] for x in linhas(r.tab_tensoes)} == {pior.combinacao,
                                                     outra.combinacao}
    r.v_todas.set(True)
    r._mudar_combinacoes()
    assert len(linhas(r.tab_tensoes)) == len(res.tensoes)
    assert len(linhas(r.tab_puncao)) == len(res.puncao)


@pytest.mark.parametrize("todas", [False, True])
def test_verificacoes_cabem_na_janela_minima(app, todas):
    app.geometry("1240x700")
    app._calcular()
    r = app.resultado
    r.abas.select(2)
    r.v_todas.set(todas)
    r._mudar_combinacoes()
    app.update()
    fundo = r._aba_verificacoes.winfo_rooty() + r._aba_verificacoes.winfo_height()
    for arv in (r.tab_tensoes, r.tab_estabilidade, r.tab_puncao):
        colunas = arv["columns"] if todas else arv["displaycolumns"]
        assert sum(arv.column(c, "width") for c in colunas) <= arv.winfo_width()
        assert arv.winfo_rooty() + arv.winfo_height() <= fundo
    if not todas:       # todas as linhas à vista, sem rolar
        for arv in (r.tab_tensoes, r.tab_estabilidade, r.tab_puncao):
            assert all(arv.bbox(i) for i in arv.get_children())
