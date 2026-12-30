"""Módulo Geotecnia: uma página por modelo, com os números do núcleo."""
from __future__ import annotations

import tkinter as tk
from dataclasses import replace
from unittest import mock

import pytest

from calc_core.sapata_isolada.acoes import CasoCarga, Esforcos, gerar_combinacoes
from calc_core.sapata_isolada.sapata import GeometriaImposta, Sapata
from calc_core.sapata_isolada.solo_mef import analisar_solo, conferir_com_boussinesq
from ui.completo import elementos_finitos as mef
from ui.completo import geotecnia
from ui.completo.cena_pressao import ULTIMA, CenaPressao
from ui.completo.conferencia import aprovado, dimensionar
from ui.completo.leitura import comparacao_de_momentos
from ui.completo.memorial_opcoes import OpcoesMemorial, gerar
from ui.completo.pagina import OCULTAR
from ui.completo.texto_numeros import combinacao, n


@pytest.fixture
def app():
    from ui.completo.app import AppSapataCompleto
    try:
        janela = AppSapataCompleto()
    except tk.TclError:
        pytest.skip("sem display")
    janela.geometry("1240x700")
    janela._carregar_exemplo()
    janela._calcular()
    janela.update()
    yield janela
    janela.destroy()


def _escritos(pool, desenhar) -> str:
    textos: list[str] = []
    original = pool.texto
    with mock.patch.object(pool, "texto", side_effect=lambda *a, **k: (
            textos.append(str(a[2])), original(*a, **k))):
        desenhar()
    return " | ".join(textos)


def test_uma_pagina_por_modelo_sem_escolha_dentro_da_pagina(app):
    g = app.geotecnia
    assert [g.tab(i, "text") for i in g.tabs()] == [
        "Placa rígida", "Molas de Winkler", "Grelha", "Solo em blocos",
        "Elementos finitos", "Perfil do solo"]
    v = app.visualizacao
    assert [v.tab(i, "text") for i in v.tabs()] == [
        "Armação 3D", "Modelo 3D", "Cortes", "Momentos"]


def test_placa_rigida_e_grelha_mostram_cada_uma_a_sua_pressao(app):
    g, res = app.geotecnia, app._resultado
    p = geotecnia.pressoes(app._sapata, res)
    rigida, da_grelha = p["rigida"].grade, p["grelha"].grade
    assert da_grelha.valores is res.grelha.pressao
    for nome, pagina, grade in (("rigida", g.aba_rigida, rigida),
                                ("grelha", g.aba_grelha, da_grelha)):
        app._mostrar_desenho(nome)
        app.update()
        extremos = [n(f(map(f, grade.valores)), 1) for f in (min, max)]
        assert all(e in pagina.linha.cget("text") for e in extremos)
        tudo = _escritos(pagina.cena.pool, pagina.cena.desenhar)
        assert all(f"{e} kPa" in tudo for e in extremos)
    assert g.aba_rigida.linha.cget("text") != g.aba_grelha.linha.cget("text")


@pytest.mark.parametrize("armadura", ["bielas", "flexao"])
@pytest.mark.parametrize(("reacao", "winkler", "grelha"), [
    ("rigido", False, False), ("elastico", True, False),
    ("grelha", False, True), ("envoltoria", True, True)])
def test_cada_pagina_diz_se_o_calculo_usa_o_modelo(app, reacao, winkler, grelha,
                                                   armadura):
    """REQ-UI-REACAO-01, textos exatos."""
    app._sapata.op.modelo_reacao = reacao
    app._sapata.op.modelo_armadura_rigida = armadura
    res = app._sapata.dimensionar()
    assert {a.modelo for a in res.armaduras} == {armadura}
    app.geotecnia.atualizar(app._sapata, res, app._modelo)
    fim = "\nA armadura desta sapata vem das bielas, com a pressão da placa rígida." * (
        armadura == "bielas")
    usa = "Em uso na flexão, junto com a placa rígida: vale o maior momento."
    nao = "Só para comparar. O cálculo não usa este modelo."
    g = app.geotecnia
    assert g.aba_rigida.uso.cget("text") == (
        "Em uso no cálculo, em todas as combinações últimas." + fim)
    for pagina, em_uso in ((g.aba_winkler, winkler), (g.aba_grelha, grelha)):
        esperado = usa if em_uso and armadura == "flexao" else nao
        assert pagina.uso.cget("text") == esperado + fim
        assert (f"{combinacao(res.combinacao_do_modelo)}, {ULTIMA}"
                in pagina.linha.cget("text"))
    assert "não comparar com a tensão admissível" in g.aba_rigida.linha.cget("text")
    frases = comparacao_de_momentos(res)
    assert any(f.endswith("Só comparação: a armadura vem das bielas.")
               for f in frases) == (armadura == "bielas" and reacao != "rigido")


def test_base_que_levanta_avisa_nos_tres_modelos(app):
    """Placa rígida: quanto da base encosta. Molas e grelha: puxam a sapata."""
    s = app._sapata
    s.op.geometria_imposta = GeometriaImposta(2.0, 2.0, 0.6, 0.6)
    s.combinacoes = gerar_combinacoes([
        CasoCarga("G", Esforcos(300.0, 0.0, 180.0, 0.0, 0.0))])
    s = Sapata(s.pilar, s.solo, s.concreto, s.aco, s.combinacoes,
               cobrimento=s.cobrimento, opcoes=s.op)
    p = geotecnia.pressoes(s, s.dimensionar())
    # e/a = 0,30: em uma direção encostam 3·(0,5 − 0,3) = 60 %.
    assert ("Só 60,0 % da base encosta no solo. A pressão foi refeita sem tração."
            in p["rigida"].resultado)
    assert geotecnia.PUXAM in p["winkler"].resultado
    assert geotecnia.PUXAM in p["grelha"].resultado


@pytest.mark.parametrize("w, reprova", [(-150.0, True), (-50.0, False)])
def test_placa_rigida_diz_que_ha_combinacao_sem_pressao(app, w, reprova):
    s = app._sapata
    s.op.geometria_imposta = GeometriaImposta(2.0, 2.0, 0.6, 0.6)
    s = Sapata(s.pilar, s.solo, s.concreto, s.aco, gerar_combinacoes([
        CasoCarga("G", Esforcos(200.0, 0.0, 0.0, 0.0, 0.0)),
        CasoCarga.vento("W", Esforcos(w, 0.0, 0.0, 0.0, 0.0))]),
        cobrimento=s.cobrimento, opcoes=s.op)
    p = geotecnia.pressoes(s, s.dimensionar())["rigida"]
    assert p.grade is not None
    assert (geotecnia.SEM_COMPRESSAO in p.resultado) is reprova
    assert p.uso.startswith("Em uso no cálculo, nas combinações últimas que o solo "
                            "equilibra." if reprova else
                            "Em uso no cálculo, em todas as combinações últimas.")


def test_sem_nenhuma_pressao_as_tres_paginas_ficam_sem_resultado(app):
    s = app._sapata
    s.op.geometria_imposta = GeometriaImposta(1.4, 1.4, 0.6, 0.6)
    s = Sapata(s.pilar, s.solo, s.concreto, s.aco, gerar_combinacoes([
        CasoCarga("G", Esforcos(-300.0, 0.0, 0.0, 0.0, 0.0))]),
        cobrimento=s.cobrimento, opcoes=s.op)
    p = geotecnia.pressoes(s, s.dimensionar())
    assert [(x.resultado, x.grade) for x in p.values()] == [
        (geotecnia.SEM_RESULTADO, None)] * 3


def test_sem_grelha_a_pagina_diz_e_nao_mostra_outro_modelo(app):
    app._mostrar_desenho("grelha")
    app.update()
    pagina = app.geotecnia.aba_grelha
    app.geotecnia.atualizar(app._sapata, replace(app._resultado, grelha=None),
                            app._modelo)
    app.update()
    assert pagina.linha.cget("text") == geotecnia.SEM_RESULTADO
    assert not _escritos(pagina.cena.pool, pagina.cena.desenhar)


def test_superficie_sobe_com_a_pressao_e_nao_passa_da_base(app):
    cena = app.geotecnia.aba_rigida.cena
    assert isinstance(cena, CenaPressao)
    piso = cena._bloco()[2]
    assert cena._z(0.0) == piso
    assert piso < cena._z(cena.maximo / 2) < cena._z(cena.maximo) < cena.peca.z_base
    # Pressão para cima (a base levanta) se desenha para o outro lado do plano.
    assert cena._z(-cena.maximo / 2) < piso
    # As bordas da base estão na malha desenhada.
    xs = [cena.grade.x[i] for i in cena.indices[0]]
    assert xs[0] == pytest.approx(-app._resultado.a / 2)
    assert xs[-1] == pytest.approx(app._resultado.a / 2)


# ------------------------------------------------------------- elementos finitos
def test_elementos_finitos_so_calculam_ao_abrir_a_pagina(app):
    with mock.patch.object(mef, "resolver", wraps=mef.resolver) as resolver:
        app._calcular()
        app.update()
        assert not resolver.called
        app._mostrar_desenho("mef")
        app.update()
        assert resolver.call_count == 1
        app._mostrar_desenho("cortes")
        app._mostrar_desenho("mef")
        app.update()
        assert resolver.call_count == 1     # o mesmo resultado não se refaz
        app._calcular()
        app.update()
        assert resolver.call_count == 2


def test_elementos_finitos_mostram_os_numeros_do_nucleo(app):
    res, solo = app._resultado, app._sapata.solo
    app._mostrar_desenho("mef")
    app.update()
    pagina = app.geotecnia.aba_mef
    malha = analisar_solo(solo.perfil, res.a, res.b, solo.hf, res.recalques.q_liquido)
    d = pagina.cena.dados
    assert d.malha.dsigma_z == malha.dsigma_z
    for z, valor, teoria in d.curva:
        [(_, no_nucleo, boussinesq)] = conferir_com_boussinesq(malha, [z])
        assert (valor, teoria) == (-no_nucleo, -boussinesq)
    texto = pagina.resultado.cget("text")
    assert n(malha.q_liquido, 1) in texto
    assert n(malha.recalque_superficie * 1000, 1) in texto
    for _, grandeza in mef.GRANDEZAS:
        pagina.v_grandeza.set(grandeza)
        pagina.cena.alternar("grandeza", grandeza)
        maior = max(pagina.cena._valor(grandeza, j, i)
                    for j in range(len(malha.z) - 1) for i in range(len(malha.r) - 1))
        assert maior <= pagina.cena.escalas[grandeza]
    # Compressão positiva na cor; desviadora do núcleo; afundamento em mm.
    cena = pagina.cena
    assert cena._valor("dsigma", 0, 0) == -malha.dsigma_z[0][0] > 0
    assert cena._valor("desviadora", 1, 0) == malha.desviadora(1, 0)
    assert cena._valor("recalque", 0, 0) == malha.recalque[0][0] * 1000
    assert f"a {n(malha.z[-1] - malha.z[0], 1)} m da base" in pagina.sobre.cget("text")


def test_cada_curva_do_grafico_e_desenhada_com_o_seu_calculo(app):
    app._mostrar_desenho("mef")
    app.update()
    cena = app.geotecnia.aba_mef.cena
    linhas: dict[tuple, list[float]] = {}
    original = cena.pool.polilinha
    with mock.patch.object(cena.pool, "polilinha", side_effect=lambda *a, **k: (
            linhas.setdefault(tuple(a[1:]), a[0]), original(*a, **k))):
        cena.desenhar()
    curva = cena.dados.curva
    xs = [linhas[cor, 2.2, traco][::2] for _, cor, traco in mef.CURVAS]
    # A mesma escala nas duas: x − x0 é proporcional ao valor.
    i = max(range(len(curva)), key=lambda k: curva[k][1])
    j = min(range(len(curva)), key=lambda k: curva[k][1])
    por_kpa = (xs[0][i] - xs[0][j]) / (curva[i][1] - curva[j][1])
    for coluna, x in enumerate(xs, 1):
        assert x[i] - x[j] == pytest.approx(
            por_kpa * (curva[i][coluna] - curva[j][coluna]), abs=0.01)
    assert xs[0] != xs[1]


def test_cinza_so_se_explica_na_cor_do_acrescimo(app):
    app._mostrar_desenho("mef")
    app.update()
    pagina = app.geotecnia.aba_mef
    malha = pagina.cena.dados.malha
    malha.dsigma_z[-1][-1] = 1.0        # um elemento aliviado
    for grandeza, explica in (("dsigma", True), ("recalque", False),
                              ("desviadora", False), ("dsigma", True)):
        pagina.v_grandeza.set(grandeza)
        pagina._mudar_grandeza()
        assert (mef.TEXTOS["cinza"] in pagina.sobre.cget("text")) == explica


def test_outro_projeto_nao_deixa_nada_da_sapata_anterior(app):
    app._mostrar_desenho("mef")
    app.update()
    g = app.geotecnia
    with mock.patch.object(g, "limpar", wraps=g.limpar) as limpar:
        app._invalidar_resultado("Projeto carregado")
        assert limpar.called
    app.update()
    for pagina in (g.aba_rigida, g.aba_winkler, g.aba_grelha):
        assert not (pagina.uso.cget("text") + pagina.linha.cget("text")).strip()
    assert g.aba_rigida.cena.grade is None and g.aba_mef.cena.dados is None


def test_aviso_de_que_esta_em_conferencia_fica_sempre_a_vista(app):
    app._mostrar_desenho("mef")
    app.update()
    aviso = app.geotecnia.aba_mef.fixos
    assert aviso.cget("text") == mef.TEXTOS["linha_fixa"]
    assert aviso.winfo_viewable() and aviso.winfo_width() >= aviso.winfo_reqwidth()
    assert "em conferência" in aviso.cget("text")


def test_sem_perfil_ou_sem_recalque_diz_o_motivo(app):
    s, res = app._sapata, app._resultado
    aliviada = replace(res, recalques=replace(res.recalques, q_liquido=0.0))
    assert mef.resolver(s, aliviada).motivo == mef.TEXTOS["sem_carga"]
    with mock.patch.object(mef, "analisar_solo", side_effect=ValueError("motivo")):
        assert mef.resolver(s, res).motivo == (
            "Os elementos finitos não puderam ser resolvidos: motivo")
    assert mef.resolver(s, replace(res, recalques=None)).motivo == (
        mef.TEXTOS["sem_recalque"])
    guardado, s.solo.perfil = s.solo.perfil, None
    try:
        app._mostrar_desenho("mef")
        app.geotecnia.aba_mef.atualizar(s, res)
        app.update()
        cena = app.geotecnia.aba_mef.cena
        assert mef.TEXTOS["sem_perfil"] in _escritos(cena.pool, cena.desenhar)
    finally:
        s.solo.perfil = guardado


def test_camada_sem_modulo_aparece_e_rocha_sem_modulo_nao_se_desenha(app):
    s, res = app._sapata, app._resultado
    guardadas = s.solo.perfil.camadas
    media, compacta = guardadas[1:]
    sem = {"Es": None, "nspt": None}
    try:
        s.solo.perfil.camadas = [guardadas[0], replace(media, **sem),
                                 replace(compacta, **sem)]
        d = mef.resolver(s, res)
        assert d.sem_modulo == (media.nome, compacta.nome)
        assert f"{media.nome}, {compacta.nome}" in mef.fixos(d)
        assert mef.TEXTOS["linha_fixa"] in mef.fixos(d)
        assert not any("15 MPa" in t for t in mef.textos(d))
        app._mostrar_desenho("mef")
        app.geotecnia.aba_mef.atualizar(s, res)
        app.update()
        aviso = app.geotecnia.aba_mef.fixos
        assert aviso.cget("text") == mef.fixos(d)
        # Nome longo quebra a linha: o "15 MPa" não pode sair da tela.
        s.solo.perfil.camadas = [guardadas[0], *(replace(
            media, **sem, nome=f"Argila siltosa com matéria orgânica {k}",
            espessura=1.0) for k in range(6)), compacta]
        app.geotecnia.aba_mef.atualizar(s, res)
        app.update()
        assert "orgânica 5" in aviso.cget("text")
        assert aviso.winfo_width() >= aviso.winfo_reqwidth()
        # Mesmo nome, acima e abaixo da base: decide a profundidade.
        s.solo.perfil.camadas = [replace(guardadas[0], **sem, nome="Areia"),
                                 replace(media, nome="Areia"), compacta]
        assert mef.resolver(s, res).sem_modulo == ()
        s.solo.perfil.camadas = [guardadas[0], replace(media, nu=0.5), compacta]
        assert mef.TEXTOS["sem_volume"] in mef.resolver(s, res).motivo
        s.solo.perfil.camadas = [*guardadas[:2], replace(
            compacta, **sem, tipo=type(compacta.tipo).ROCHA)]
        d = mef.resolver(s, res)
        assert d.malha is None and compacta.nome in d.motivo
    finally:
        s.solo.perfil.camadas = guardadas


def test_solo_homogeneo_da_os_valores_do_aceite():
    """2 × 2 m, uma camada de 40 m, E_s = 30 MPa, ν = 0,30 (REQ-UI-MEF-01)."""
    from types import SimpleNamespace

    from calc_core.sapata_isolada.geotecnia import (
        Camada,
        PerfilGeotecnico,
        TipoSubstrato,
    )
    camada = Camada("Areia", 40.0, TipoSubstrato.GRANULAR, gamma_nat=18.0,
                    Es=30000.0, nu=0.30)
    d = mef.resolver(
        SimpleNamespace(solo=SimpleNamespace(perfil=PerfilGeotecnico([camada]),
                                             hf=1.5)),
        SimpleNamespace(a=2.0, b=2.0, recalques=SimpleNamespace(q_liquido=100.0)))
    assert d.malha.raio_equivalente == pytest.approx(1.128, abs=5e-4)
    assert d.malha.recalque_superficie * 1000 == pytest.approx(6.24, abs=5e-3)
    for z, por_mef, teoria in ((1.0, 70.9, 70.8), (2.0, 34.0, 33.9)):
        [(_, a, b)] = conferir_com_boussinesq(d.malha, [z])
        assert (-a, -b) == (pytest.approx(por_mef, abs=0.05),
                            pytest.approx(teoria, abs=0.05))


# ----------------------------------------------------------------- coluna de opções
def test_coluna_de_opcoes_recolhe_em_todas_as_paginas(app):
    app._mostrar_desenho("blocos")
    app.update()
    p = app.geotecnia.aba_blocos
    antes = p.area.winfo_width()
    x = p.b_recolher.winfo_rootx()
    p.b_recolher.invoke()
    app.update()
    assert not p.opcoes.winfo_ismapped() and p.area.winfo_width() > antes + 200
    app._mostrar_desenho("modelo3d")
    app.update()
    outra = app.visualizacao.aba_3d
    assert not outra.opcoes.winfo_ismapped()
    outra.b_recolher.invoke()
    app._mostrar_desenho("blocos")
    app.update()
    assert p.opcoes.winfo_ismapped() and p.b_recolher.cget("text") == OCULTAR
    assert (p.area.winfo_width(), p.b_recolher.winfo_rootx()) == (antes, x)


def test_mais_opcoes_comeca_fechado_e_cabe_na_janela_pequena(app):
    app._mostrar_desenho("blocos")
    app.update()
    p = app.geotecnia.aba_blocos
    assert not p.menu.winfo_ismapped()
    # Grupo criado depois de "Mais opções" nasce lá dentro, e não à vista.
    assert p.grupo("Outro").master is p._mais
    p.b_mais.invoke()
    app.update()
    assert p.menu.winfo_ismapped()
    fim = p.opcoes.winfo_rooty() + p.opcoes.winfo_height()
    assert p.menu.winfo_rooty() + p.menu.winfo_height() <= fim


@pytest.mark.parametrize("cargas", [
    pytest.param((120.0, 0.0, 200.0, 0.0, 0.0), id="cai_fora_da_base"),
    pytest.param((-300.0, 0.0, 0.0, 0.0, 0.0), id="arranca_a_sapata")])
def test_carga_sem_apoio_nao_trava_nenhuma_tela(app, cargas):
    """O núcleo não resolve o caso; toda página, o PDF e o Word dizem isso."""
    s = app._sapata
    s.op.geometria_imposta = GeometriaImposta(1.4, 1.4, 0.6, 0.6)
    casos = [CasoCarga("G", Esforcos(*cargas))]
    s = Sapata(s.pilar, s.solo, s.concreto, s.aco, gerar_combinacoes(casos),
               cobrimento=s.cobrimento, opcoes=s.op)
    res = dimensionar(s)
    assert res.reprovacoes and not aprovado(res)
    erros: list[object] = []
    app.report_callback_exception = lambda *a: erros.append(a[1])
    app._aplicar(s, casos, res)
    for painel in (app.geotecnia, app.visualizacao):
        for nome in painel.ORDEM:
            app._mostrar_desenho(nome)
            app.update()
    assert app.geotecnia.aba_rigida.linha.cget("text") == geotecnia.SEM_RESULTADO
    for pranchas in (False, True):
        memorial = gerar(OpcoesMemorial(com_pranchas=pranchas), s, res, app._modelo,
                         casos, None, ())
        assert memorial.pdf() and memorial.docx()
    assert not erros
