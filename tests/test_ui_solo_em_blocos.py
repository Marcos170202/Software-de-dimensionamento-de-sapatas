"""Página "Solo em blocos": mostra o que `solo_blocos` calculou, sem veredito."""
from __future__ import annotations

import re
import tkinter as tk
from dataclasses import asdict, replace
from types import SimpleNamespace
from unittest import mock

import pytest

from calc_core.sapata_isolada.sapata import Sapata
from ui.completo import exemplo
from ui.completo.memorial_opcoes import OpcoesMemorial, gerar
from ui.completo.modelo import construir_modelo_visual
from ui.completo.solo_em_blocos import (
    COLUNAS,
    ENVOLTORIA,
    MOVE,
    NOME_ENVOLTORIA,
    PARADA,
    TEXTOS,
    Instante,
    SoloEmBlocos,
    duracao,
    linhas_por_camada,
    no_instante,
)
from ui.completo.texto_numeros import n

GRANDEZAS_TODAS = ("dsigma", "sigma_v0", "sigma_v")
PROIBIDAS = re.compile(r"\b(passa|atende|aprovad|verificad[ao]s?\b(?! só)|segur)",
                       re.IGNORECASE)


@pytest.fixture(scope="module")
def calculo():
    from calc_core.sapata_isolada.acoes import gerar_combinacoes
    pilar, solo, concreto, aco, cobrimento, casos = exemplo.dados()
    s = Sapata(pilar, solo, concreto, aco, gerar_combinacoes(casos),
               cobrimento=cobrimento)
    return s, s.dimensionar(), casos


@pytest.fixture(scope="module")
def solo(calculo):
    return SoloEmBlocos(*calculo[:2])


@pytest.fixture(autouse=True)
def erro_em_janela_falha():
    """Um erro num botão abriria uma janela e travaria a suíte."""
    from tkinter import messagebox
    with mock.patch.object(messagebox, "showerror",
                           side_effect=lambda t, m: erros.append(m)):
        erros: list[str] = []
        yield
    assert not erros, erros[0]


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
    janela._mostrar_desenho("blocos")
    janela.update()
    yield janela
    janela.destroy()


# ------------------------------------------------------------- sem janela
def test_abre_na_combinacao_de_maior_acrescimo(solo):
    maior = max(max(c.dsigma) for c in solo.campos)
    assert max(solo.campos[solo.inicial].dsigma) == maior


def test_escala_de_cores_serve_a_todas_as_combinacoes(solo):
    assert solo.escalas["dsigma"] >= max(max(c.dsigma) for c in solo.campos)
    assert not any(solo._acima_da_escala(q, g) for q in (*solo.validas, ENVOLTORIA)
                   for g in solo.grandezas)


def _com_esforcos(*esforcos):
    """Sapata 3 x 2 do exemplo com estas combinações de serviço (N, Mx, My)."""
    from calc_core.sapata_isolada import solo_blocos
    pilar, solo, concreto, aco, cobrimento, casos = exemplo.dados()
    from calc_core.sapata_isolada.acoes import gerar_combinacoes
    s = Sapata(pilar, solo, concreto, aco, gerar_combinacoes(casos),
               cobrimento=cobrimento)
    r = replace(s.dimensionar(), a=3.0, b=2.0)
    cargas = [solo_blocos.CargaServico(f"C{i}", solo_blocos.TipoCombinacao.ELS_RARA,
                                       *e) for i, e in enumerate(esforcos, 1)]
    with mock.patch.object(solo_blocos, "cargas_de_servico", return_value=cargas):
        return SoloEmBlocos(s, r)


def test_combinacao_com_a_base_descolada_nao_apaga_as_outras():
    s = _com_esforcos((1000, 100, 150), (1000, 900, 1350))
    assert [c.pressao.fracao_comprimida >= 2 / 3 for c in s.campos] == [True, False]
    for g in ("dsigma", "sigma_v"):
        fim, maiores = s.escalas[g], [s._maior_bloco(c, g) for c in s.campos]
        assert maiores[0] <= fim < maiores[1]
        aviso = TEXTOS["acima_da_escala"].format(v=n(fim, 0), m=n(maiores[1], 1))
        assert aviso not in s.avisos(0, grandeza=g)
        assert aviso in s.avisos(1, grandeza=g)
        assert aviso in s.avisos(ENVOLTORIA, grandeza=g)
        assert aviso not in s.avisos(Instante(0, 1, 0.5), grandeza=g)


def test_camada_sem_acrescimo(solo):
    m = SimpleNamespace(camada="Argila", z_topo=1.0, x=None, y=None, dsigma=None,
                        sigma_v0=30.0, sigma_v=None, combinacao="")
    assert linhas_por_camada([m]) == [
        ("Argila", "1,00", "30,0", "sem acréscimo", "—", "—", "—")]


def test_deformacao_nao_desenhada_tira_os_textos_dela(solo):
    guardado = solo.campos[0]
    solo.campos[0] = replace(guardado, afundamento=None, plano_sapata=None)
    try:
        assert "ampliada" not in " ".join(solo.notas(0))
        assert "ampliada" in " ".join(solo.notas(1))
        # Entre uma sem e outra com deformação, o desenho não a mostra.
        assert "ampliada" not in " ".join(solo.notas(Instante(0, 1, 0.5)))
        assert "ampliada" in " ".join(solo.notas(Instante(0, 1, 1.0)))
        assert "afundamento" in solo.leitura(Instante(0, 1, 1.0), (9, 8, 0))
    finally:
        solo.campos[0] = guardado


def test_tabela_traz_os_numeros_do_nucleo(solo):
    for qual in (solo.inicial, ENVOLTORIA):
        maximos = solo.fonte(qual).maximos
        linhas = solo.camadas(qual)
        assert len(linhas) == len(maximos) and len(linhas[0]) == len(COLUNAS)
        for linha, m in zip(linhas, maximos, strict=True):
            assert linha[3] == n(m.dsigma, 1) and linha[4] == n(m.sigma_v, 1)


def test_animacao_para_em_cada_combinacao():
    ordem = [3, 5]
    assert no_instante(ordem, 0) == Instante(None, 3, 0.0)
    assert no_instante(ordem, MOVE + PARADA / 2) == Instante(None, 3, 1.0)
    assert no_instante(ordem, MOVE + PARADA + MOVE / 2).de == 3
    assert no_instante(ordem, duracao(ordem) + 9) == Instante(3, 5, 1.0)


def test_transicao_nao_mostra_numeros(solo):
    indo = Instante(0, 1, 0.5)
    assert solo.titulo(indo) == TEXTOS["transicao"]
    assert solo.camadas(indo) == [] and solo.leitura(indo, (9, 8, 0)) == ""
    assert solo.avisos(indo) == []
    assert not any("kPa" in t or "mm" in t for t in solo.notas(indo))
    parado = Instante(0, 1, 1.0)
    assert solo.camadas(parado) == solo.camadas(1)
    assert solo.titulo(parado) == solo.nomes[1]
    virada = no_instante([0, 1], MOVE + PARADA)
    assert virada == Instante(0, 1, 0.0)
    assert solo.titulo(virada) == solo.nomes[0]
    assert solo.camadas(virada) == solo.camadas(0) != solo.camadas(1)
    assert solo.fonte(virada) is solo.campos[0]


def test_nenhum_texto_da_veredito(solo):
    textos = [*TEXTOS.values(), *COLUNAS]
    for qual in (*solo.validas, ENVOLTORIA):
        textos += solo.avisos(qual) + solo.notas(qual) + [solo.leitura(qual, (9, 8, 0))]
    for t in textos:
        assert not PROIBIDAS.search(t), t
        assert "σ_adm" not in t


def test_avisos_fixos_estao_sempre_a_vista(solo):
    for qual in (solo.inicial, ENVOLTORIA, Instante(0, 1, 0.3)):
        junto = " ".join(solo.notas(qual))
        for chave in ("tensoes", "metodo", "topo"):
            assert TEXTOS[chave] in junto
    assert "ampliada 50 vezes" in " ".join(solo.notas(0))
    assert "ampliada" not in " ".join(solo.notas(ENVOLTORIA) + solo.notas(0, False))


def test_combinacao_recusada_diz_o_motivo(solo):
    falso = SimpleNamespace(motivo="a base perde o contato", avisos=[])
    guardado, solo.campos[1] = solo.campos[1], falso
    try:
        assert solo.fonte(1) is None and solo.camadas(1) == []
        assert solo.leitura(1, None) == ""
        assert solo.avisos(1) == [TEXTOS["recusada"].format(
            combinacao=solo.nomes[1], motivo=falso.motivo)]
        assert 1 not in solo.validas
    finally:
        solo.campos[1] = guardado


def test_escala_ignora_combinacao_que_so_alivia():
    s = _com_esforcos((120, 0, 0), (1000, 900, 1350))
    assert max(s.campos[0].dsigma) <= 0
    assert s.escalas["dsigma"] >= s._maior_bloco(s.campos[1], "dsigma")
    assert s._acima_da_escala(1, "dsigma") == ""


def test_escala_deixa_de_fora_so_quem_tem_menos_de_dois_tercos():
    s = _com_esforcos((1000, 100, 150), (1000, 0, 750))         # 75 % comprimida
    assert s.campos[1].pressao.fracao_comprimida == pytest.approx(0.75)
    assert s.escalas["dsigma"] >= s._maior_bloco(s.campos[1], "dsigma")


def test_andamento_do_calculo(calculo):
    visto = []
    s = SoloEmBlocos(*calculo[:2], progresso=lambda i, n: visto.append((i, n)))
    total = len(s.campos)
    assert visto == [(i, total) for i in range(1, total + 1)]


def test_aviso_da_base_descolada_vem_primeiro():
    s = _com_esforcos((1000, 300, 900), (1000, 0, 0))
    assert re.match(r"Só \d+,\d % da base", s.avisos(0)[0])
    assert re.search(r"\d\.\d", " ".join(s.avisos(0))) is None


def test_leitura_do_bloco_traz_cada_numero_no_seu_lugar(solo):
    bloco, campo = (9, 8, 0), solo.campos[0]
    b = solo.analise.bloco(campo, *bloco)
    texto = solo.leitura(0, bloco)
    for simbolo, chave in (("Δσ_z", "dsigma"), ("σ'_v0", "sigma_v0"),
                           ("σ'_v", "sigma_v")):
        assert f"{simbolo} = {n(b[chave], 1)}\u00a0kPa" in texto
    assert len({round(b[c], 1) for c in ("dsigma", "sigma_v0", "sigma_v")}) == 3
    assert f"afundamento {n(b['afundamento'] * 1000, 1)}\u00a0mm" in texto
    assert f"x de {n(b['x0'])} a {n(b['x1'])}" in texto
    assert solo.leitura(0, None).startswith("Toque")


def test_aviso_da_deformacao_so_com_ela_desenhada(solo):
    with mock.patch.object(solo.analise, "avisos_deformacao", ["Só do desenho."]):
        assert "Só do desenho." in solo.notas(0)
        assert "Só do desenho." not in solo.notas(0, False) + solo.avisos(0)
        assert "Só do desenho." not in solo.notas(ENVOLTORIA)


def test_onde_traz_x_e_depois_y():
    m = SimpleNamespace(camada="A", z_topo=1.0, x=0.5, y=-0.25, dsigma=10.0,
                        sigma_v0=30.0, sigma_v=40.0, combinacao="C")
    assert linhas_por_camada([m])[0][5] == "(0,50; −0,25)"


def test_avisos_do_nucleo_na_tela():
    s = _com_esforcos((1000, 300, 900), (1000, 0, 2000), (1000, 0, 0))
    with mock.patch.object(s.analise, "avisos", ["N.A. a 0.5 m."]):
        for qual in (0, ENVOLTORIA):
            assert "N.A. a 0,5 m." in s.avisos(qual)
        assert s.avisos(0).index("N.A. a 0,5 m.") < s.avisos(0).index(
            f"{s.alivio} {TEXTOS['cinza']}")
    assert s.fora and set(s.fora) <= set(s.avisos(ENVOLTORIA))
    assert "" not in s.avisos(0) + s.avisos(2)


def test_motivo_de_nao_haver_deformacao(solo):
    with mock.patch.object(solo, "sem_deformacao", "Sem Es."):
        assert solo.notas(0)[-1] == "Sem Es."
        assert "ampliada" not in " ".join(solo.notas(0))


def test_escala_da_tensao_final_soma_a_inicial(solo):
    a, m = solo.analise, solo.analise.malha
    maior = max(a.bloco(solo.campos[q], i, j, 0)["sigma_v"] for q in solo.validas
                for i in range(len(m.xs) - 1) for j in range(len(m.ys) - 1))
    assert solo._maior_bloco(solo.envoltoria, "sigma_v") == pytest.approx(maior)
    assert solo.escalas["sigma_v"] >= maior > max(solo.envoltoria.dsigma)


# ----------------------------------------------------------------- desenho
@pytest.fixture
def cena(calculo, solo):
    from ui.completo.cena_blocos import CenaBlocos
    try:
        raiz = tk.Tk()
    except tk.TclError:
        pytest.skip("sem display")
    canvas = tk.Canvas(raiz, width=800, height=500)
    canvas.pack()
    raiz.update()
    c = CenaBlocos(canvas)
    c.definir(construir_modelo_visual(*calculo[:2]), solo.analise.malha)
    yield c
    raiz.destroy()


def _textos(cena):
    c = cena.canvas
    return [c.itemcget(i, "text") for i in c.find_all()
            if c.type(i) == "text" and c.itemcget(i, "state") != "hidden"]


def test_cada_bloco_recebe_a_tensao_dele(cena, solo):
    m = solo.analise.malha
    for grandeza in GRANDEZAS_TODAS:
        solo.pintar(cena, 1, grandeza)
        for i, j, k in ((0, 0, 0), (9, 8, 0), (3, 7, 2), (len(m.xs) - 2, 1, 1)):
            assert cena.tensao(i, j, k) == pytest.approx(
                solo.analise.bloco(solo.campos[1], i, j, k)[grandeza])


def test_alivio_em_cinza():
    from ui.completo.cena_blocos import cor_da_tensao
    r, g, b = (int(cor_da_tensao(-5.0, 100.0)[i:i + 2], 16) for i in (1, 3, 5))
    assert max(r, g, b) - min(r, g, b) < 12
    assert cor_da_tensao(-5.0, 100.0) == cor_da_tensao(-90.0, 100.0)
    assert cor_da_tensao(-5.0, 100.0) != cor_da_tensao(0.0, 100.0)


def test_sapata_e_solo_descem_ampliados(cena, solo):
    solo.pintar(cena, 1, "dsigma")
    campo, m = solo.campos[1], solo.analise.malha
    c0, cx, cy = campo.plano_sapata
    assert cx != pytest.approx(cy) and solo.fator > 1
    for s, parado in zip([*cena.peca.concreto, cena.peca.pilar],
                         [*cena._parado[0], cena._parado[1]], strict=True):
        for f, g in zip(s.faces, parado.faces, strict=True):
            for (x, y, z), (_, _, z0) in zip(f, g, strict=True):
                assert z0 - z == pytest.approx(solo.fator * (c0 + cx * x + cy * y))
    i, j = len(m.xs) // 2, len(m.ys) // 2 + 1
    cena._projetados.clear()
    with mock.patch.object(cena, "projetar", side_effect=lambda p: p):
        x, y, z = cena._vertice(i, j, 0)
    cena._projetados.clear()
    desce = campo.afundamento[j * len(m.xs) + i]
    assert desce > 0 and (x, y) == (m.xs[i], m.ys[j])
    assert cena.peca.z_base - m.zs[0] - z == pytest.approx(solo.fator * desce)


def test_sem_a_caixa_a_deformacao_nao_e_desenhada(cena, solo):
    solo.pintar(cena, 1, "dsigma")
    assert cena.afundamento is not None and cena.plano is not None
    solo.pintar(cena, 1, "dsigma", deformar=False)
    assert cena.afundamento is None and cena.plano is None


def test_combinacao_recusada_nao_tem_barra_de_cores(cena, solo):
    solo.pintar(cena, 0, "dsigma")
    assert any("Δσ" in t for t in _textos(cena))
    guardado = solo.campos[0]
    solo.campos[0] = SimpleNamespace(motivo="x", avisos=[])
    try:
        solo.pintar(cena, 0, "dsigma")
        assert _textos(cena) == []
    finally:
        solo.campos[0] = guardado


# --------------------------------------------------------------- memorial
def test_memorial_traz_as_excluidas_e_as_ressalvas(calculo):
    from ui.completo import memorial_conteudo
    s = _com_esforcos((1000, 0, 0), (1000, 0, 2000))
    assert len(s.validas) == 1
    s.analise.avisos.append("N.A. a 0.5 m.")
    s.analise.avisos_deformacao.append("Só do desenho.")
    with mock.patch.object(memorial_conteudo, "SoloEmBlocos", return_value=s):
        texto = " ".join(map(str, memorial_conteudo._camadas(*calculo[:2])))
    assert s.fora and s.fora[0] in texto and s.alivio in texto
    assert "N.A. a 0,5 m." in texto and "Só do desenho." not in texto
    assert TEXTOS["cinza"] not in texto


def test_memorial_so_traz_as_tensoes_a_pedido(calculo, solo):
    s, r, casos = calculo
    modelo = construir_modelo_visual(s, r)
    sem = gerar(OpcoesMemorial(), s, r, modelo, casos).documento
    com = gerar(OpcoesMemorial(tensoes_por_camada=True), s, r, modelo, casos)
    assert "camadas" not in [c.chave for c in sem.capitulos]
    cap = next(c for c in com.documento.capitulos if c.chave == "camadas")
    texto = " ".join(str(b) for b in cap.blocos)
    for chave in ("tensoes", "metodo", "topo"):
        assert TEXTOS[chave] in texto
    assert solo.camadas(ENVOLTORIA)[0][3] in texto
    assert "Veredito" not in texto and "NBR" not in texto
    assert "afundamento" not in texto and "Deformação" not in texto
    fim = [c for c in com.documento.capitulos if c.chave == "conclusao"]
    antes = [c for c in sem.capitulos if c.chave == "conclusao"]
    assert str(fim[0].blocos) == str(antes[0].blocos)
    assert com.pdf()[:5] == b"%PDF-" and com.docx()[:2] == b"PK"


def test_opcao_do_memorial_vai_no_projeto():
    o = OpcoesMemorial(tensoes_por_camada=True)
    assert OpcoesMemorial.de_dict(o.para_dict()) == o
    velho = o.para_dict()
    del velho["tensoes_por_camada"]
    assert OpcoesMemorial.de_dict(velho).tensoes_por_camada is False
    assert asdict(OpcoesMemorial())["tensoes_por_camada"] is False


# ------------------------------------------------------------------- tela
def _lugares(pagina):
    return [(w.winfo_rootx(), w.winfo_rooty(), w.winfo_width(), w.winfo_height())
            for w in (pagina.titulo, pagina.canvas, pagina.tabela, pagina.avisos,
                      pagina.notas,
                      pagina.lista, pagina.b_reproduzir, pagina.entram)]


def test_pagina_mostra_tabela_leitura_e_nao_pula(app):
    p = app.visualizacao.aba_blocos
    lugares = [x[1:] if i else x[1:2] for i, x in enumerate(_lugares(p))]
    assert len(p.tabela.get_children()) == 2
    c = p.canvas
    p._pressionar(SimpleNamespace(x=c.winfo_width() / 2, y=c.winfo_height() / 2))
    p._soltar(SimpleNamespace(x=c.winfo_width() / 2, y=c.winfo_height() / 2))
    assert p.cena.tocado is not None
    assert "Δσ_z = " in p.leitura.cget("text")
    for qual in (Instante(0, 1, 0.5), ENVOLTORIA, 0):
        p._qual = qual
        p._desenhar()
        app.update()
        assert [x[1:] if i else x[1:2] for i, x in enumerate(_lugares(p))] == lugares


def test_animacao_comeca_parada_e_pausa(app):
    p = app.visualizacao.aba_blocos
    assert p._relogio is None and str(p.b_pausar.cget("state")) == "disabled"
    p.reproduzir()
    assert isinstance(p._qual, Instante)
    assert str(p.b_reproduzir.cget("state")) == "disabled"
    p.pausar()
    assert p._relogio is None and str(p.b_reproduzir.cget("state")) == "normal"
    p.entram.selection_clear(0, "end")
    p._situar_botoes()
    assert str(p.b_reproduzir.cget("state")) == "disabled"
    p.entram.selection_set(0, "end")
    p.reproduzir()
    app._mostrar_desenho("cortes")
    app.update()
    assert p._relogio is None


def test_animacao_termina_na_ultima_combinacao(app):
    p = app.visualizacao.aba_blocos
    p.reproduzir()
    p.after_cancel(p._relogio)
    p._inicio -= duracao(p._ordem)
    p._quadro()
    assert p._decorrido == 0.0              # reproduzir de novo começa do início
    assert p._relogio is None and p._qual == p._ordem[-1]
    assert p.titulo.cget("text") == p.lista.get() == p.solo.nomes[p._qual]


def test_mudar_profundidade_corte_e_dados_redesenha(app):
    p = app.visualizacao.aba_blocos
    p.lista.set(NOME_ENVOLTORIA)
    p._escolher(None)
    p._qual = 0
    p._desenhar()
    for vezes in (4, 3, 2):
        p.v_vezes.set(vezes)
        p._recalcular()
        assert len(p.cena._faces_da_tela) > 100
    app.visualizacao.planos.x.set(0.5)
    assert p.cena.corte[0] == 0.5
    app.formulario.v_sigma_adm.set("250")
    app._calcular()
    app.update()
    assert p.solo is not None and p.solo.analise.cargas
    p.limpar()
    assert not p.tabela.get_children()


def test_nao_calcula_com_a_pagina_fechada(app):
    p = app.visualizacao.aba_blocos
    app._mostrar_desenho("cortes")
    app.update()
    p.atualizar(*p._dados)
    assert p.solo is None
    app._mostrar_desenho("blocos")
    app.update()
    assert p.solo is not None


def test_avisos_da_combinacao_cabem_na_area_visivel(app):
    p = app.visualizacao.aba_blocos
    app.geometry("1240x760")
    app.update()
    p.solo = _com_esforcos((1000, 300, 900))
    p._qual = 0
    p._desenhar()
    app.update()
    fim = p.avisos.dlineinfo(f"1.0 + {len(p.solo.avisos(0)[0])}c")
    assert fim is not None and fim[1] + fim[3] <= p.avisos.winfo_height()


def test_textos_seguem_a_caixa_e_a_cor(app):
    p = app.visualizacao.aba_blocos
    assert "ampliada" in p.notas.get("1.0", "end")
    p.v_deformar.set(False)
    p.solo = _com_esforcos((1000, 100, 150), (1000, 900, 1350))
    p._qual = 1
    p.v_grandeza.set("sigma_v")
    p._desenhar()
    assert "ampliada" not in p.notas.get("1.0", "end")
    assert p.solo._acima_da_escala(1, "sigma_v") in p.avisos.get("1.0", "end")
    assert p.solo._acima_da_escala(1, "dsigma") not in p.avisos.get("1.0", "end")
    p.limpar()
    assert not (p.avisos.get("1.0", "end") + p.notas.get("1.0", "end")).strip()


def test_andamento_so_em_calculo_demorado(app):
    from ui.completo import pagina_blocos
    p, visto = app.visualizacao.aba_blocos, []
    guardar = p.titulo.configure

    def configure(**k):
        visto.append(k.get("text", ""))
        guardar(**k)
    with mock.patch.object(p.titulo, "configure", configure):
        p._recalcular()
        assert not any(t.startswith("Calculando") for t in visto)
        with mock.patch.object(pagina_blocos, "ESPERA", -1.0):
            p._recalcular()
    total = len(p.solo.campos)
    assert TEXTOS["em_calculo"].format(feitas=1, total=total) in visto
    assert not visto[-1].startswith("Calculando")


def test_sem_perfil_so_ha_o_acrescimo(app):
    p = app.visualizacao.aba_blocos
    sapata, res, modelo = p._dados
    p.v_grandeza.set("sigma_v")
    guardado, sapata.solo.perfil = sapata.solo.perfil, None
    try:
        p.atualizar(sapata, res, modelo)
        app.update()
        assert p.v_grandeza.get() == "dsigma"
        assert str(p._botoes_grandeza["sigma_v"].cget("state")) == "disabled"
        assert p.solo.camadas(p._qual)[0][2] == "—"
        assert p.motivo.cget("text")
    finally:
        sapata.solo.perfil = guardado
