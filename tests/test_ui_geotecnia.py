"""Módulo Geotecnia: uma página por modelo, com os números do núcleo."""
from __future__ import annotations

import tkinter as tk
from dataclasses import replace
from unittest import mock

import pytest

from calc_core.sapata_isolada.solo_mef import analisar_solo, conferir_com_boussinesq
from ui.completo import elementos_finitos as mef
from ui.completo import geotecnia
from ui.completo.cena_pressao import CenaPressao, resumo
from ui.completo.pagina import OCULTAR
from ui.completo.texto_numeros import n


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
    rigida, da_grelha = geotecnia.grades(app._sapata, res)
    assert da_grelha.valores is res.grelha.pressao
    for nome, pagina, grade in (("rigida", g.aba_rigida, rigida),
                                ("grelha", g.aba_grelha, da_grelha)):
        app._mostrar_desenho(nome)
        app.update()
        extremos = [n(f(map(f, grade.valores)), 1) for f in (min, max)]
        assert all(e in pagina.linha.cget("text") for e in extremos)
        tudo = _escritos(pagina.cena.pool, pagina.cena.desenhar)
        assert all(f"{e} kPa" in tudo for e in extremos)
        assert "distribuição linear" in pagina.em_uso.cget("text")
    assert g.aba_rigida.linha.cget("text") != g.aba_grelha.linha.cget("text")
    assert "não comparar com a tensão admissível" in resumo(rigida)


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


def test_aviso_de_que_esta_em_conferencia_fica_sempre_a_vista(app):
    app._mostrar_desenho("mef")
    app.update()
    aviso = app.geotecnia.aba_mef.fixos
    assert aviso.cget("text") == mef.TEXTOS["linha_fixa"]
    assert aviso.winfo_viewable() and aviso.winfo_width() >= aviso.winfo_reqwidth()
    assert "em conferência" in aviso.cget("text")


def test_sem_perfil_ou_sem_recalque_diz_o_motivo(app):
    s, res = app._sapata, app._resultado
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
    p.b_mais.invoke()
    app.update()
    assert p.menu.winfo_ismapped()
    fim = p.opcoes.winfo_rooty() + p.opcoes.winfo_height()
    assert p.menu.winfo_rooty() + p.menu.winfo_height() <= fim
