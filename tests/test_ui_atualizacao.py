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
from ui.completo import memorial_opcoes, projeto
from ui.completo.folhas import Texto


@pytest.fixture
def app(monkeypatch, tmp_path):
    monkeypatch.setattr(modulo_app, "ESPERA_MS", 40)
    monkeypatch.setattr(memorial_opcoes, "ARQUIVO_DO_PROFISSIONAL",
                        tmp_path / "responsavel.json")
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
    """O texto das folhas que a prévia mostra."""
    folhas = app.memorial.memorial.folhas.paginas
    return "\n".join("".join(t.texto for t in i.trechos) for f in folhas
                     for i in f.itens if isinstance(i, Texto)).replace(
        "\u00a0", " ")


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
    assert medida.replace(".", ",") + " m" in _memorial(app)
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
    assert "Anexo" not in inteiro
    for i in range(5):
        app.formulario.select(i)
        app.update()
        app.cabecalho.botao_enviar.invoke()
    texto = _memorial(app)
    for letra, titulo in zip("ABCDE", ("Geometria", "Cargas", "Solo", "Armaduras",
                                       "Resultados")):
        assert f"Anexo {letra}  {titulo}" in texto
    # Os capítulos continuam os mesmos na frente dos anexos.
    documento = app.memorial.memorial.documento
    assert len(documento.capitulos) == 11
    combinacoes = sum(len(b.linhas) for b in documento.anexos[1].blocos
                      if getattr(b, "legenda", "").startswith("Combinações"))
    assert combinacoes == len(app._sapata.combinacoes)
    app.formulario.v_G["N"].set("987")
    _esperar(app)
    assert "987,0" in _memorial(app).split("ANEXO B  CARGAS")[1]
    app.formulario.select(1)
    app.update()
    assert "✓ No memorial" in app.cabecalho.botao_enviar.cget("text")
    app.cabecalho.botao_enviar.invoke()
    assert "CARGAS" not in _memorial(app)
    assert "Anexo D  Resultados" in _memorial(app)
    assert not app.memorial.enviados["Cargas"].get()


def test_criterios_nao_tem_botao_de_envio(app):
    app.formulario.select(7)
    app.update()
    assert not app.cabecalho.botao_enviar.winfo_ismapped()
    app.formulario.select(0)
    app.update()
    assert app.cabecalho.botao_enviar.winfo_ismapped()


@pytest.mark.parametrize("formato", ["pdf", "docx"])
def test_exportar_sugere_nome_e_grava_o_que_a_previa_mostra(app, tmp_path,
                                                            formato):
    app._exportar_memorial(formato)
    app.caixas.showinfo.assert_called_once()       # ainda não calculado
    app._calcular()
    app.memorial.campos["elemento"].set("S1")
    destino = tmp_path / f"m.{formato}"
    with mock.patch.object(modulo_app.filedialog, "asksaveasfilename",
                           return_value=str(destino)) as salvar:
        app._exportar_memorial(formato)
    assert salvar.call_args.kwargs["initialfile"] == "Memorial de cálculo - S1"
    assert destino.read_bytes()[:4] == {"pdf": b"%PDF", "docx": b"PK\3\4"}[formato]
    app.caixas.showerror.assert_not_called()


def test_identificacao_entra_no_memorial_e_fica_guardada(app):
    app._calcular()
    painel = app.memorial
    assert "10 campos" in painel.lbl_falta.cget("text")
    painel.campos["obra"].set("Residência")
    painel.campos["responsavel"].set("Fulano de Tal")
    painel._guardar()
    # Quem exporta logo depois de digitar leva o que digitou.
    assert painel.pronto().opcoes.identificacao.obra == "Residência"
    assert "Residência" in _memorial(app) and "Fulano de Tal" in _memorial(app)
    assert "8 campos" in painel.lbl_falta.cget("text")
    guardado = memorial_opcoes.ARQUIVO_DO_PROFISSIONAL.read_text(encoding="utf-8")
    assert "Fulano de Tal" in guardado and "Residência" not in guardado


def test_previa_desenha_so_a_folha_a_vista_e_guarda_o_lugar(app):
    app._calcular()
    app.formulario.select(app.memorial)
    app.update()
    previa = app.memorial.previa
    total = len(previa.folhas.paginas)
    assert 0 in previa._prontas and len(previa._prontas) < total
    previa.ir_para(4)
    app.update()
    assert "Página 4 de" in app.memorial.lbl_pagina.cget("text")
    app.memorial.capitulos["recalques"].set(False)
    app.memorial.refazer()
    app.update()
    assert "Página 4 de" in app.memorial.lbl_pagina.cget("text")
    assert "RECALQUES" not in _memorial(app)
    app.memorial.limpar("vazio")
    app.update()
    assert not previa._posicoes


def test_pdf_leva_as_etapas_enviadas(app, tmp_path):
    pymupdf = pytest.importorskip("pymupdf")
    app._calcular()
    app.memorial.enviados["Solo"].set(True)
    pdf = str(tmp_path / "m.pdf")
    with mock.patch.object(modulo_app.filedialog, "asksaveasfilename",
                           return_value=pdf):
        app._exportar_pdf()
    texto = "".join(p.get_text() for p in pymupdf.open(pdf))
    assert "ANEXO A  SOLO" in texto and "Areia compacta" in texto


def test_projeto_guarda_as_etapas_enviadas(app, tmp_path):
    arq = str(tmp_path / "p.s7proj")
    app.memorial.enviados["Cargas"].set(True)
    app.memorial.campos["obra"].set("Obra guardada")
    app.memorial.capitulos["bielas"].set(False)
    with mock.patch.object(modulo_app.filedialog, "asksaveasfilename",
                           return_value=arq):
        app._salvar_projeto()
    app.memorial.enviados["Cargas"].set(False)
    app.memorial.enviados["Solo"].set(True)
    app.memorial.campos["obra"].set("Outra")
    app.memorial.capitulos["bielas"].set(True)
    with mock.patch.object(modulo_app.filedialog, "askopenfilename",
                           return_value=arq):
        app._abrir_projeto()
    assert [m for m, v in app.memorial.enviados.items() if v.get()] == ["Cargas"]
    assert app.memorial.identificacao.obra == "Obra guardada"
    assert app.memorial.opcoes().retirados == {"bielas"}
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
    app.formulario.select(r)
    r.v_todas.set(todas)
    r._mudar_combinacoes()
    app.update()
    fundo = r.winfo_rooty() + r.winfo_height()
    for pagina, arv in ((1, r.tab_tensoes), (1, r.tab_estabilidade),
                        (2, r.tab_puncao)):
        r.abas.select(pagina)
        app.update()
        colunas = arv["columns"] if todas else arv["displaycolumns"]
        assert sum(arv.column(c, "width") for c in colunas) <= arv.winfo_width()
        assert arv.winfo_rooty() + arv.winfo_height() <= fundo
        if not todas:       # todas as linhas à vista, sem rolar
            assert all(arv.bbox(i) for i in arv.get_children())
