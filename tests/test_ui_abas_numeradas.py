"""Testes da janela em abas numeradas (`ui/completo/app.py`)."""
from __future__ import annotations

from dataclasses import replace
from unittest import mock

import pytest

from tests.apoio_memorial import texto_das_folhas
from ui.completo.simbolos import Rotulo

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
    for nome in app.visualizacao.ORDEM:
        app._mostrar_desenho(nome)
        app.update()
    return [sum(1 for item in c.find_all()
                if c.itemcget(item, "state") != "hidden")
            for c in app.visualizacao._canvases()]


def test_abas_na_ordem_de_trabalho(app):
    titulos = [app.formulario.tab(i, "text") for i in app.formulario.tabs()]
    assert titulos == ["1. Geometria", "2. Cargas", "3. Solo", "4. Armaduras",
                       "5. Resultados", "6. Geotecnia", "7. Desenhos",
                       "8. Memorial", "Critérios", "Pilarete", "Melhoramento"]


@pytest.mark.parametrize("etapa", range(9))
def test_calcular_nao_troca_de_tela(app, etapa):
    app.formulario.select(etapa)
    app._carregar_exemplo()
    assert app._resultado is None
    app._calcular()
    app.update()
    assert app._resultado is not None
    assert app._resultado.recalques is not None
    assert app.formulario.index("current") == etapa


def test_desenhos_voltam_ao_recalcular_depois_de_limpar(app):
    app._carregar_exemplo()
    app._calcular()
    antes = _visiveis(app)
    assert min(antes) > 5
    app._carregar_exemplo()
    assert len(app.visualizacao._coberturas) == len(
        app.visualizacao._canvases())
    app._calcular()
    assert _visiveis(app) == antes
    assert app.visualizacao._coberturas == []


def test_modelo_3d_se_reenquadra_ao_mudar_o_tamanho(app):
    app._carregar_exemplo()
    app._calcular()
    app._mostrar_desenho("modelo3d")
    app.update()
    vis = app.visualizacao.aba_3d.visualizador
    focal = vis.focal
    app.geometry("1240x700")
    app.update()
    lado = min(vis.canvas.winfo_width(), vis.canvas.winfo_height())
    assert vis.focal != focal
    assert vis.focal == pytest.approx(lado * 3.2)


def _lugares(app) -> dict[str, tuple[int, int]]:
    """Onde está cada botão, aba e quadro à vista."""
    lugares, fila = {}, [app]
    while fila:
        w = fila.pop()
        fila += w.winfo_children()
        if w.winfo_viewable() and w.winfo_class() in (
                "TButton", "TCheckbutton", "TNotebook", "TLabelframe", "Canvas"):
            lugares[str(w)] = (w.winfo_rootx(), w.winfo_rooty())
    return lugares


@pytest.mark.parametrize("tela", range(4, 8))
@pytest.mark.parametrize("tamanho", ["1240x700", "1360x860"])
def test_nada_muda_de_lugar_quando_os_dados_mudam(app, tela, tamanho):
    """Aviso, veredito, alertas: tudo aparece sem empurrar o que está na tela."""
    app.geometry(tamanho)
    app._carregar_exemplo()
    app._calcular()
    app.formulario.select(tela)
    app.update()
    antes = _lugares(app)
    assert len(antes) > 10
    app.formulario.v_G["N"].set("900")
    app.update()
    assert "Os dados mudaram" in app.estado.texto
    assert _lugares(app) == antes
    app.formulario.v_sigma_adm.set("1.e")
    assert app._refazer() is None
    app.update()
    assert _lugares(app) == antes
    app.formulario.v_sigma_adm.set("300")
    app._calcular()
    app.update()
    assert "Em dia" in app.estado.texto
    assert _lugares(app) == antes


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


@pytest.mark.parametrize("abertura", ["1240x700", "1360x860"])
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
        app._mostrar_desenho("modelo3d")
        app.update()
        app.geometry("1240x700")
        app.update()
        assert app.winfo_width() == 1240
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


def test_saidas_citam_a_nbr_6122_da_edicao_do_acervo(app):
    """O acervo é a edição de 2022; a de 2019 não existe nele."""
    from ui.completo import resultado

    app._carregar_exemplo()
    app._calcular()
    memorial = app.memorial
    memorial.v_pranchas.set(True)
    memorial.refazer()
    folhas = texto_das_folhas(memorial.memorial)
    assert "NBR 6122:2022" in folhas and "NBR 6118:2023" in folhas
    assert "6122:2019" not in folhas
    itens = [v for k, v in vars(resultado).items() if k.startswith("ITEM_")]
    assert itens and not [i for i in itens if "6122:2019" in i]


def test_desenhos_2d_nao_perdem_a_parte_de_baixo(app):
    """Na janela mínima o desenho inteiro está à vista, sem rolar."""
    app.geometry("1240x700")
    app.update()
    app._carregar_exemplo()
    app._calcular()
    v = app.visualizacao
    g = app.geotecnia
    for pintor in (v.aba_momentos.mapa2d, g.aba_winkler.painel, g.aba_perfil.painel):
        canvas = pintor.canvas
        _mostrar_abas_ate(canvas)
        app.update()
        assert canvas.bbox("all")[3] <= canvas.winfo_height()
        assert canvas.winfo_height() == canvas.master.winfo_height()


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
    assert linhas["Momento de cálculo [kN·m]"][0] == (f"{x.Md:.1f}", f"{y.Md:.1f}")
    assert linhas["Armadura mínima [cm²]"][0] == (f"{x.As_min*1e4:.2f}",
                                          f"{y.As_min*1e4:.2f}")
    assert linhas["Espaçamento"] == (("OK", "OK"), ("OK",))

    # Uma direção reprovada: a linha certa acusa, e só ela.
    ruim = replace(res, armaduras=[x, replace(y, espacamento_ok=False)])
    app.resultado._atualizar_armaduras(ruim)
    linhas = tabela()
    assert linhas["Espaçamento"] == (("OK", "NÃO OK"), ("NÃO OK",))
    assert linhas["Ancoragem"] == (("OK", "OK"), ("OK",))


def test_tabela_de_armaduras_mantem_a_rolagem_na_janela_minima(app):
    app.geometry("1240x700")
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


# ------------------------------------------------- moldura no padrão do painel
def _descendentes(widget):
    for filho in widget.winfo_children():
        yield filho
        yield from _descendentes(filho)


def _cortados(raiz) -> list[str]:
    """Textos e botões visíveis que não cabem no lugar que receberam."""
    ruins = []
    for w in _descendentes(raiz):
        if (w.winfo_class() not in ("TLabel", "TButton", "TCheckbutton", "Label")
                and not isinstance(w, Rotulo)
                or not w.winfo_viewable()):
            continue
        if (w.winfo_width() < w.winfo_reqwidth()
                or w.winfo_x() + w.winfo_width() > w.master.winfo_width()):
            ruins.append(str(w.cget("text")))
    return ruins


@pytest.mark.parametrize("tamanho", ["1240x700", "1359x700", "1360x860"])
def test_nenhum_texto_cortado_em_nenhuma_etapa(app, tamanho):
    app.geometry(tamanho)
    app.update()
    app._carregar_exemplo()
    app._calcular()
    for i in range(9):
        app.formulario.select(i)
        app.update()
        assert _cortados(app) == [], app.formulario.tab(i, "text")
        for aba in app.formulario.criterios.abas.tabs() if i == 7 else ():
            app.formulario.criterios.abas.select(aba)
            app.update()
            assert _cortados(app) == [], aba
        if i == 2:
            tree = app.formulario.tree_camadas
            assert sum(tree.column(c, "width") for c in tree["columns"]) <= (
                tree.winfo_width())


def test_barra_lateral_navega_e_acompanha_a_etapa(app):
    for i, botao in enumerate(app.lateral.botoes):
        botao.invoke()
        app.update()
        assert app.formulario.index("current") == i
        assert str(botao.cget("style")).startswith("NavAtiva")
        assert sum(str(b.cget("style")).startswith("NavAtiva")
                   for b in app.lateral.botoes) == 1
    app.formulario.select(1)      # troca vinda de fora da barra
    app.update()
    assert str(app.lateral.botoes[1].cget("style")).startswith("NavAtiva")


def test_barra_lateral_compacta_em_janela_estreita(app):
    assert app.lateral.compacta is False
    larga = app.lateral.winfo_width()
    app.geometry("1240x700")
    app.update()
    assert app.lateral.compacta is True
    assert app.lateral.winfo_width() < larga / 1.5


def test_situacao_na_barra_lateral_segue_o_calculo(app):
    def titulo():
        return app.lateral._situacao[1]

    assert titulo() == "Não calculado"
    app._carregar_exemplo()
    app._calcular()
    assert titulo() == ("APROVADA" if app._resultado.aprovado else "REPROVADA")
    app.formulario.v_sigma_adm.set("40")
    app.update()
    assert titulo() == "Desatualizado"
    app._resultado = replace(app._resultado)
    app._atualizar_status(app._sapata, mock.Mock(
        wraps=app._resultado, aprovado=False, reprovacoes=["tensão"],
        a=1.0, b=1.0, h=0.5, tensoes=[]))
    assert titulo() == "REPROVADA"
    app._invalidar_resultado("outro projeto")
    assert titulo() == "Não calculado"


def test_aviso_de_escopo_visivel_em_todas_as_etapas(app):
    for tamanho in ("1240x700", "1360x860"):
        app.geometry(tamanho)
        for i in range(9):
            app.formulario.select(i)
            app.update()
            assert app._banner.winfo_viewable()
            assert app._banner.winfo_height() >= app._banner.winfo_reqheight()
            assert "PARCIALMENTE EM CONFERÊNCIA" in app._banner.cget("text")


def test_cabecalho_mostra_as_paginas_do_modulo_no_mesmo_lugar(app):
    app._carregar_exemplo()
    app._calcular()
    c = app.cabecalho
    alturas, inicios = set(), set()
    for i in range(9):
        app.formulario.select(i)
        app.update()
        alturas.add((c.winfo_rooty(), c.winfo_height()))
        inicios.add(c._paginas.winfo_x())
        assert c.titulo.cget("text") in app.formulario.tab(i, "text")
    assert len(alturas) == len(inicios) == 1

    app.formulario.select(app.resultado)
    app.update()
    assert [b.cget("text") for b in c.botoes] == [
        "Resumo", "Solo e estabilidade", "Punção e cisalhamento", "Armaduras",
        "Recalques", "Alertas"]
    c.botoes[3].invoke()
    app.update()
    assert app.resultado.abas.index("current") == 3
    assert [b.cget("style").startswith("PaginaAtiva") for b in c.botoes] == [
        i == 3 for i in range(6)]


def test_resumo_mostra_todas_as_verificacoes_com_os_valores_do_nucleo(app):
    app._carregar_exemplo()
    app._calcular()
    res = app._resultado
    linhas = app.resultado.linhas
    assert list(dict.fromkeys(x.grupo for x in linhas)) == [
        "Tensão no solo", "Estabilidade", "Rigidez", "Punção e cisalhamento",
        "Flexão", "Ancoragem das barras", "Recalque"]
    por = {(x.grupo, x.nome): x for x in linhas}
    pior = max(res.tensoes, key=lambda t: t.sigma_max / t.limite)
    tensao = por["Tensão no solo", "Pior combinação"]
    assert tensao.valor == f"{pior.sigma_max:.4g} kPa" and tensao.ok == pior.ok
    assert por["Flexão", "Barras na direção X"].valor.startswith(
        f"{res.armaduras[0].n_barras} Ø")
    ruim = replace(res, armaduras=[replace(res.armaduras[0], as_suficiente=False),
                                   res.armaduras[1]])
    app.resultado._atualizar_resumo(ruim)
    assert [x.nome for x in app.resultado.linhas if x.ok is False] == [
        "Barras na direção X"]


def test_botoes_da_faixa_acionam_cada_funcao(app):
    botoes = app.faixa.botoes
    botoes["exemplo"].invoke()
    botoes["calcular"].invoke()
    assert app._resultado is not None
    for modulo, painel in ((5, app.geotecnia), (6, app.visualizacao)):
        for i, nome in enumerate(painel.ORDEM):
            app.formulario.select(0)
            app._mostrar_desenho(nome)
            app.update()
            assert painel.index("current") == i
            assert app.formulario.index("current") == modulo
    with mock.patch.object(app.formulario, "_abrir_calculadora_sigma_adm") as spt:
        app._abrir_sigma_adm()
    spt.assert_called_once()
    app.formulario._abrir_pilarete()
    app.update()
    assert app.pilarete.winfo_ismapped()


def test_corte_do_terreno_segue_o_que_foi_digitado(app):
    def textos():
        c = app.formulario.corte_terreno
        return " ".join(c.itemcget(i, "text") for i in c.find_all()
                        if c.type(i) == "text")

    app.formulario.select(2)
    app.update()
    assert "Adicione as camadas" in textos()
    app._carregar_exemplo()
    app.formulario.v_hf.set("2.2")
    app.formulario.v_nivel_agua.set("3")
    app.update()
    assert "base em h_f = 2.2 m" in textos()
    assert "N.A. 3 m" in textos()
    for camada in app.formulario._camadas:
        assert camada.nome in textos()
    app.formulario.v_hf.set("1.e")     # digitação pela metade não derruba
    assert "base em" not in textos()


def test_sentidos_do_esquema_conferem_com_o_nucleo(app):
    """O desenho diz que My e Hx carregam +X, e Mx e Hy, +Y."""
    from calc_core.sapata_isolada.momentos import plano_tensoes

    _, kx, ky = plano_tensoes(100.0, 0.0, 10.0, 2.0, 2.0)
    assert kx > 0 and ky == 0
    _, kx, ky = plano_tensoes(100.0, 10.0, 0.0, 2.0, 2.0)
    assert kx == 0 and ky > 0

    app._carregar_exemplo()
    for momento, forca in (("My", "Hx"), ("Mx", "Hy")):
        sigma = {}
        for sinal in (1.0, -1.0):
            esforcos = {"N": 600.0, momento: 40.0, forca: sinal * 20.0}
            sigma[sinal] = _tensao_maxima(app, esforcos)
        assert sigma[1.0] > sigma[-1.0], forca

    app.formulario.select(1)
    app.update()
    c = app.formulario.esquema_esforcos
    texto = " ".join(c.itemcget(i, "text") for i in c.find_all()
                     if c.type(i) == "text")
    assert "My e Hx positivos carregam mais o lado +X" in texto
    assert "Mx e Hy positivos, o lado +Y" in texto


def _tensao_maxima(app, esforcos: dict[str, float]) -> float:
    from calc_core.sapata_isolada.acoes import CasoCarga, Esforcos, gerar_combinacoes
    from calc_core.sapata_isolada.sapata import GeometriaImposta, Sapata

    f = app.formulario
    casos = [CasoCarga("G", Esforcos(**esforcos))]
    concreto, aco, cobrimento = f.ler_materiais()
    opcoes = replace(f.ler_opcoes(), geometria_imposta=GeometriaImposta(
        a=2.0, b=2.0, h=0.6, h0=0.3))
    sapata = Sapata(f.ler_pilar(), f.ler_solo(), concreto, aco,
                    gerar_combinacoes(casos), cobrimento=cobrimento,
                    opcoes=opcoes)
    return max(t.sigma_max for t in sapata.dimensionar().tensoes)
