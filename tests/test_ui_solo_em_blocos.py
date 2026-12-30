"""Página "Tensões no solo", desenho em blocos: mostra o que `solo_blocos` calculou, sem veredito."""
from __future__ import annotations

import re
import tkinter as tk
import tkinter.ttk
from dataclasses import asdict, replace
from itertools import pairwise
from types import SimpleNamespace
from unittest import mock

import pytest

from calc_core.sapata_isolada.sapata import Sapata
from ui.completo import exemplo
from ui.completo.memorial_opcoes import OpcoesMemorial, gerar
from ui.completo.modelo import construir_modelo_visual
from ui.completo.solo_em_blocos import (
    COLUNAS,
    DESCIDA,
    ENVOLTORIA,
    MOVE,
    NOME_ENVOLTORIA,
    PADRAO,
    PARADA,
    TEXTOS,
    Descida,
    Escolhas,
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
    janela._mostrar_desenho("solo")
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
        assert aviso not in s.avisos(0, Escolhas(g))
        assert aviso in s.avisos(1, Escolhas(g))
        assert aviso in s.avisos(ENVOLTORIA, Escolhas(g))
        assert aviso not in s.avisos(Instante(0, 1, 0.5), Escolhas(g))


def test_camada_sem_acrescimo(solo):
    m = SimpleNamespace(camada="Argila", z_topo=1.0, x=None, y=None, dsigma=None,
                        sigma_v0=30.0, sigma_v=None, combinacao="")
    assert linhas_por_camada([m]) == [
        ("Argila", "1,00", "30,0", "sem acréscimo", "—", "—", "—")]


def _tudo(s, qual, e=PADRAO):
    t = s.tela(qual, e)
    return " ".join((t.titulo, t.linha, t.leitura, *t.avisos, *t.sobre))


def test_deformacao_nao_desenhada_tira_os_textos_dela(solo):
    guardado = solo.campos[0]
    solo.campos[0] = replace(guardado, afundamento=None, plano_sapata=None)
    try:
        assert "ampliada" not in _tudo(solo, 0)
        assert "ampliada" in _tudo(solo, 1)
        # Entre uma sem e outra com deformação, o desenho não a mostra.
        assert "ampliada" not in _tudo(solo, Instante(0, 1, 0.5))
        assert "ampliada" in _tudo(solo, Instante(0, 1, 1.0))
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
    assert solo.titulo(indo) == f"Indo para {solo.nomes[1]}"
    assert solo.leitura(indo, (9, 8, 0)) == ""
    for espalhar in ("", "bulbo", "tronco"):
        t = solo.tela(indo, Escolhas(espalhar=espalhar))
        assert t.linha == ""
        assert not re.search(r"kPa|kN|mm", " ".join(t.avisos))
    # A tabela aberta fica no lugar, só com nome e profundidade das camadas.
    for linha, cheia in zip(solo.camadas(indo), solo.camadas(1), strict=True):
        assert linha[:2] == cheia[:2] and set(linha[2:]) == {""}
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
    for qual in (*solo.validas, ENVOLTORIA, Descida(0, 1.0)):
        for espalhar in ("", "bulbo", "tronco"):
            textos.append(_tudo(solo, qual, Escolhas(espalhar=espalhar)))
    for t in textos:
        assert not PROIBIDAS.search(t), t
        assert "σ_adm" not in t and "q_i" not in t and "B_eq" not in t


def test_o_que_a_explicacao_traz_e_em_que_ordem(solo):
    cheio = solo.sobre(0)
    assert cheio[:3] == [TEXTOS["tensoes"], TEXTOS["metodo"], solo.alivio]
    ordem = [TEXTOS[c].split(" {F}")[0] for c in (
        "explica_carga_liquida", "explica_tronco", "explica_bulbo",
        "explica_descida", "explica_cotas")]
    assert cheio[3:8] == ordem
    assert cheio[8] == TEXTOS["deformacao"].format(F=solo.fator)
    assert cheio[9:11] == [TEXTOS["fora_da_base"], TEXTOS["sapata"]]
    assert TEXTOS["explica_cotas"] not in solo.sobre(0, Escolhas(cotas=False))
    for qual, e in ((ENVOLTORIA, Escolhas()), (0, Escolhas("sigma_v"))):
        assert TEXTOS["explica_tronco"] not in solo.sobre(qual, e)
    solo.campos[0].notas.append("Nota do núcleo, 1.5 m.")
    try:
        assert solo.sobre(0)[-1] == "Nota do núcleo, 1,5 m."
        assert "Nota do núcleo" not in " ".join(solo.avisos(0))
    finally:
        solo.campos[0].notas.pop()


def test_a_vista_so_o_essencial(solo):
    curta = TEXTOS["deformacao_curta"].format(F=50)
    assert solo.avisos(0) == [curta]
    assert solo.avisos(0, Escolhas(deformar=False)) == []
    assert solo.avisos(ENVOLTORIA) == [
        TEXTOS["envoltoria"].format(n=len(solo.validas))]


def test_combinacao_recusada_diz_o_motivo(solo):
    falso = SimpleNamespace(motivo="a base perde o contato", avisos=[])
    guardado, solo.campos[1] = solo.campos[1], falso
    try:
        assert solo.fonte(1) is None and solo.camadas(1) == []
        assert solo.leitura(1, None) == ""
        assert solo.motivo_de_nao_descer(1) is not None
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


def test_aviso_da_base_descolada_fica_no_alto():
    s = _com_esforcos((1000, 300, 900), (1000, 0, 0))
    assert re.match(r"Só \d+,\d % da base", s.avisos(0)[1])
    assert re.search(r"\d\.\d", " ".join(s.avisos(0))) is None


def test_envoltoria_diz_quem_governa_com_a_base_descolada():
    s = _com_esforcos((1500, 0, 0), (1500, 0, 1125))        # 75 % da base
    aviso = TEXTOS["governa_descolada"].format(combinacao="C2", p="75,0")
    assert s.descoladas == [aviso] and aviso in s.avisos(ENVOLTORIA)
    assert aviso not in s.avisos(0) + s.avisos(1)
    # A mesma porcentagem que o núcleo escreve no aviso da combinação.
    with mock.patch.object(s.envoltoria, "descoladas", [("C2", 0.97779)]):
        assert "só 97,8 %" in s.descoladas[0]
    with mock.patch.object(s.envoltoria, "descoladas", [("C2", 0.99999)]):
        assert "só 99,9 %" in s.descoladas[0]


# ---------------------------------------------------- espalhamento da carga
def _numeros(texto):
    return [float(x.replace(",", ".")) for x in re.findall(r"\d+(?:,\d+)?", texto)]


def test_descida_escreve_os_numeros_do_nucleo_na_mesma_profundidade(solo):
    a, prof = solo.analise, solo.analise.profundidade_do_tronco
    for frente, z in ((0.0, 0.0), (0.04, 0.0), (0.99, 0.9), (1.0, 1.0), (2.37, 2.3),
                      (prof - 1e-4, None), (prof, prof), (prof + 0.5, prof)):
        if z is None:
            z = int((prof - 1e-4) * 10) / 10
        e = a.espalhamento(0, z)
        lidos = _numeros(solo.linha(Descida(0, frente), Escolhas()))
        esperado = [round(v, c) for v, c in (
            (e.a_eq, 2), (e.b_eq, 2), (e.dsigma_area, 1), (e.carga, 0))]
        assert lidos == pytest.approx(([z] if z else []) + esperado, abs=0.0501)
    assert solo.linha(Descida(0, 0.0), Escolhas()).startswith("Na base: ")
    assert "em média" in solo.linha(Descida(0, 1.0), Escolhas())


def test_descida_dura_seis_segundos_com_velocidade_constante(solo):
    fundo = solo.analise.malha.zs[-1]
    assert solo.descida(2, 0) == Descida(2, 0.0)
    assert solo.descida(2, DESCIDA / 4).z == pytest.approx(fundo / 4)
    assert solo.descida(2, 99) == Descida(2, fundo)


def test_espalhamento_so_no_acrescimo_de_uma_combinacao(solo):
    assert solo.pode_espalhar(0)
    assert not solo.pode_espalhar(ENVOLTORIA)
    assert not solo.pode_espalhar(0, "sigma_v")
    for e in (Escolhas("sigma_v", espalhar="bulbo"), Escolhas(espalhar="")):
        assert solo.linha(0, e) == ""
    assert solo.linha(ENVOLTORIA, Escolhas(espalhar="tronco")) == ""


def test_dois_metodos_so_com_o_tronco(solo):
    dois = TEXTOS["dois_metodos"]
    assert dois in solo.avisos(0, Escolhas(espalhar="tronco"))
    assert dois in solo.avisos(Descida(0, 1.0))
    assert dois not in solo.avisos(0, Escolhas(espalhar="bulbo")) + solo.avisos(0)


def test_com_linhas_do_espalhamento_nao_ha_deformacao(solo):
    for espalhar in ("bulbo", "tronco"):
        e = Escolhas(espalhar=espalhar)
        assert not solo.deformado(0, e) and not solo.cabe_deformar(0, e)
        assert "ampliada" not in _tudo(solo, 0, e)
    assert solo.deformado(0, Escolhas()) and solo.cabe_deformar(0, Escolhas())
    assert not solo.cabe_deformar(ENVOLTORIA, Escolhas())
    assert not solo.deformado(Descida(0, 1.0), Escolhas())


def test_base_descolada_nao_tem_tronco_mas_tem_bulbo():
    s = _com_esforcos((1500, 0, 1125))
    motivo = s.analise.motivo_sem_espalhamento(0)
    assert motivo and s.linha(0, Escolhas(espalhar="tronco")) == motivo
    assert s.linha(Descida(0, 1.0), Escolhas()) == motivo
    assert TEXTOS["dois_metodos"] not in s.avisos(Descida(0, 1.0))
    q = n(s.analise.q_liquida_media(0), 1)
    assert s.linha(0, Escolhas(espalhar="bulbo")) == TEXTOS[
        "bulbo_legenda"].format(q=q)
    assert s.motivo_de_nao_descer(0) == ""


def test_sem_carga_liquida_nao_ha_descida():
    s = _com_esforcos((120, 0, 0), (1500, 0, 0))
    motivo = s.analise.motivo_sem_espalhamento(0)
    assert motivo and s.motivo_de_nao_descer(0) == motivo
    assert s.linha(0, Escolhas(animar="espalhamento")) == motivo
    assert s.linha(0, Escolhas()) == ""
    for espalhar in ("bulbo", "tronco"):
        assert s.linha(0, Escolhas(espalhar=espalhar)) == motivo
    assert s.motivo_de_nao_descer(1) == ""
    assert TEXTOS["cinza"] in s.avisos(0)
    assert TEXTOS["cinza"] not in s.avisos(0, Escolhas("sigma_v"))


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
        assert "Só do desenho." in solo.sobre(0)
        assert "Só do desenho." not in _tudo(solo, 0, Escolhas(deformar=False))
        assert "Só do desenho." not in _tudo(solo, ENVOLTORIA)


def test_onde_traz_x_e_depois_y():
    m = SimpleNamespace(camada="A", z_topo=1.0, x=0.5, y=-0.25, dsigma=10.0,
                        sigma_v0=30.0, sigma_v=40.0, combinacao="C")
    assert linhas_por_camada([m])[0][5] == "(0,50; −0,25)"


def test_avisos_do_nucleo_na_tela():
    s = _com_esforcos((1000, 300, 900), (1000, 0, 2000), (1000, 0, 0))
    with mock.patch.object(s.analise, "avisos", ["N.A. a 0.5 m."]):
        for qual in (0, ENVOLTORIA):
            assert "N.A. a 0,5 m." in s.avisos(qual)
    assert s.fora and set(s.fora) <= set(s.avisos(ENVOLTORIA))
    assert "" not in s.avisos(0) + s.avisos(2)


def test_motivo_de_nao_haver_deformacao(solo):
    with mock.patch.object(solo, "sem_deformacao", "Sem Es."):
        assert solo.avisos(0)[0] == "Sem Es."
        assert solo.avisos(Instante(0, 1, 0.5)) == ["Sem Es."]
        assert not solo.cabe_deformar(0, Escolhas())


def test_motivo_de_nao_deformar_aparece_com_a_caixa_desmarcada(solo):
    with mock.patch.object(solo, "sem_deformacao", "Sem Es."):
        assert "Sem Es." in solo.avisos(0, Escolhas(deformar=False))


def test_caixa_da_deformacao_desligada_onde_nada_mudaria():
    s = _com_esforcos((1000, 0, 100), (1000, 0, 1440))
    assert s.cabe_deformar(0, Escolhas())
    recusada, sem_afundamento = _com_esforcos((1000, 0, 3000)), s
    assert recusada.campos[0].motivo
    assert not recusada.cabe_deformar(0, Escolhas())
    with mock.patch.object(sem_afundamento.campos[1], "afundamento", None):
        assert not sem_afundamento.cabe_deformar(1, Escolhas())


def test_profundidade_que_nao_e_multipla_de_dez_centimetros_sai_inteira(solo):
    a = solo.analise
    with mock.patch.object(a, "profundidade_do_tronco", 4.14):
        e = a.espalhamento(0, 4.14)
        texto = solo.linha(0, Escolhas(espalhar="tronco"))
    assert "4,14" in texto and n(e.a_eq) in texto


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
    c.definir(construir_modelo_visual(*calculo[:2]), solo.analise.malha, solo.cotas)
    yield c
    raiz.destroy()


def _textos(cena):
    c = cena.canvas
    return [c.itemcget(i, "text") for i in c.find_all()
            if c.type(i) == "text" and c.itemcget(i, "state") != "hidden"]


def test_cada_bloco_recebe_a_tensao_dele(cena, solo):
    m = solo.analise.malha
    for grandeza in GRANDEZAS_TODAS:
        solo.pintar(cena, 1, Escolhas(grandeza))
        for i, j, k in ((0, 0, 0), (9, 8, 0), (3, 7, 2), (len(m.xs) - 2, 1, 1)):
            assert cena.quadro.tensao(i, j, k) == pytest.approx(
                solo.analise.bloco(solo.campos[1], i, j, k)[grandeza])


def test_alivio_em_cinza():
    from ui.completo.cena_blocos import cor_da_tensao
    r, g, b = (int(cor_da_tensao(-5.0, 100.0)[i:i + 2], 16) for i in (1, 3, 5))
    assert max(r, g, b) - min(r, g, b) < 12
    assert cor_da_tensao(-5.0, 100.0) == cor_da_tensao(-90.0, 100.0)
    assert cor_da_tensao(-5.0, 100.0) != cor_da_tensao(0.0, 100.0)


def test_sapata_e_solo_descem_ampliados(cena, solo):
    solo.pintar(cena, 1)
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
    solo.pintar(cena, 1)
    assert cena.quadro.afundamento is not None and cena.quadro.plano is not None
    solo.pintar(cena, 1, Escolhas(deformar=False))
    assert cena.quadro.afundamento is None and cena.quadro.plano is None


def test_combinacao_recusada_nao_tem_barra_de_cores(cena, solo):
    solo.pintar(cena, 0)
    assert any("Δσ" in t for t in _textos(cena))
    guardado = solo.campos[0]
    solo.campos[0] = SimpleNamespace(motivo="x", avisos=[])
    try:
        solo.pintar(cena, 0)
        assert not any("Δσ" in t for t in _textos(cena))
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


def test_memorial_diz_onde_governa_uma_base_descolada(calculo):
    from ui.completo import memorial_conteudo
    s = _com_esforcos((1500, 0, 0), (1500, 0, 1125))
    with mock.patch.object(memorial_conteudo, "SoloEmBlocos", return_value=s):
        texto = " ".join(map(str, memorial_conteudo._camadas(*calculo[:2])))
    assert s.descoladas[0] in texto


def test_escolher_outra_combinacao_com_a_animacao_rodando(app):
    p = app.visualizacao.aba_blocos
    p.alternar()
    p.lista.set(p.solo.nomes[1])
    p._escolher(None)
    assert p._relogio is None
    assert p._qual == 1 and p.lista.get() == p.solo.nomes[1]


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


def test_frente_deixa_sem_cor_o_que_ainda_nao_alcancou(cena, solo):
    m, pintados = solo.analise.malha, []
    with mock.patch.object(cena.pool, "poligono",
                           lambda _p, cor, *_a, **_k: pintados.append(cor)):
        solo.pintar(cena, Descida(0, 0.0))
        assert pintados.count("#ffffff") == len(cena._faces_da_tela)
        pintados.clear()
        meio = (m.zs[2] + m.zs[3]) / 2
        solo.pintar(cena, Descida(0, meio + 1e-6))
        sem_cor = sum(b[2] > 2 for _, b in cena._faces_da_tela)
        assert 0 < pintados.count("#ffffff") == sem_cor
        pintados.clear()
        solo.pintar(cena, Descida(0, m.zs[-1]))
        assert "#ffffff" not in pintados


def test_tronco_e_bulbo_vem_do_nucleo_no_plano_do_corte(cena, solo):
    a = solo.analise
    solo.pintar(cena, 0, Escolhas(espalhar="tronco"))
    fundo = a.profundidade_do_tronco
    assert cena.quadro.tronco == a.espalhamento(0, fundo)
    for eixo, nome in enumerate("xy"):
        assert cena.quadro.curvas(eixo, 0.0) == [
            ("", (a.contorno_do_tronco(0, nome, 0.0, fundo),))]
    solo.pintar(cena, Descida(0, 1.3))
    assert cena.quadro.tronco == a.espalhamento(0, 1.3)
    assert cena.quadro.frente == 1.3
    solo.pintar(cena, 0, Escolhas(espalhar="bulbo"))
    assert cena.quadro.tronco is None and cena.quadro.frente is None
    assert cena.quadro.curvas(1, 0.0) == [
        (f"{c.nivel * 100:.0f} %", c.curvas) for c in a.isobaras(0, "y", 0.0)]
    assert "80 %" in _textos(cena)
    solo.pintar(cena, Instante(0, 1, 0.5), Escolhas(espalhar="bulbo"))
    assert cena.quadro.curvas is None and "80 %" not in _textos(cena)


def test_fundo_do_tronco_em_planta_tem_as_medidas_do_nucleo():
    """Sapata 3 x 2: trocar a por b apareceria."""
    from ui.completo.cena_blocos import CenaBlocos
    s = _com_esforcos((1500, 0, 0))
    fundo = s.analise.espalhamento(0, 1.0)
    linhas = []
    falsa = mock.Mock(quadro=mock.Mock(tronco=fundo), projetar=lambda p: p)
    falsa.pool.polilinha = lambda pontos, *_: linhas.append(pontos)
    CenaBlocos._tronco_em_planta(falsa)
    assert fundo.a_eq == 4.0 and fundo.b_eq == 3.0
    assert max(linhas[0][::2]) == 2.0 and max(linhas[0][1::2]) == 1.5
    linhas.clear()
    falsa.peca = mock.Mock(a=3.0, b=2.0, z_base=0.0)
    CenaBlocos._canto_do_tronco(falsa, 0.0, 0.0, 1, 1)
    assert linhas[-1] == [1.5, 1.0, 2.0, 1.5]       # da base ao fundo


def test_bulbo_nao_sai_da_parede_do_corte(cena, solo):
    """No corte aberto cada parede vai do plano até a borda do bloco."""
    solo.pintar(cena, 0, Escolhas(espalhar="bulbo"))
    m, linhas = cena.malha, []
    for eixo, hs in ((1, m.xs), (0, m.ys)):
        meio = len(hs) // 2
        with mock.patch.object(cena, "_parede"), \
                mock.patch.object(cena, "projetar", side_effect=lambda p: p), \
                mock.patch.object(cena, "_linha_com_borda",
                                  side_effect=lambda t, _cor: linhas.append(t)):
            cena._corte_aberto(eixo, len(m.ys if eixo else m.xs) // 2,
                        range(meio, len(hs) - 1))
        lidos = [v for t in linhas for v in t[1 - eixo::2]]
        assert min(lidos) == pytest.approx(hs[meio]) and max(lidos) <= hs[-1]
        linhas.clear()


def test_cotas_das_camadas_nao_se_encostam(cena, solo):
    """Camadas finas demais para o texto: a cota que encostaria não sai."""
    finas = [(0.1 * k, 0.1 * (k + 1), f"Camada {k}: 0,10 m") for k in range(12)]
    cena.cotas = solo.cotas._replace(trechos=finas)
    solo.pintar(cena, 0)
    c = cena.canvas
    caixas = [c.bbox(i) for i in c.find_all() if c.type(i) == "text"
              and c.itemcget(i, "state") != "hidden"
              and ("Camada" in c.itemcget(i, "text") or "0,10" in c.itemcget(i, "text"))]
    alturas = sorted((k[1], k[3]) for k in caixas)
    assert 1 < len(alturas) < 24
    assert all(b[0] >= a[1] - 3 for a, b in pairwise(alturas))


def test_curva_e_aparada_no_trecho_visivel():
    from ui.completo.cena_blocos import recortar
    curva = [(-2.0, 0.0), (-1.0, 1.0), (1.0, 1.0), (2.0, 0.0)]
    assert recortar(curva, -3, 3) == [curva]
    assert recortar(curva, 0.0, 3.0) == [[(0.0, 1.0), (1.0, 1.0), (2.0, 0.0)]]
    assert recortar(curva, -3.0, -1.5) == [[(-2.0, 0.0), (-1.5, 0.5)]]
    volta = [(0.0, 0.0), (2.0, 1.0), (0.0, 2.0)]
    assert recortar(volta, 0.0, 1.0) == [[(0.0, 0.0), (1.0, 0.5)],
                                         [(1.0, 1.5), (0.0, 2.0)]]
    assert recortar([(0.5, 0.0), (0.5, 1.0)], 0.6, 1.0) == []


def test_cotas_reais_e_iguais_durante_a_animacao(cena, solo):
    r, fundo = solo.cotas, solo.analise.malha.zs[-1]
    assert r.a == f"a = {n(solo.a)} m" and r.b == f"b = {n(solo.b)} m"
    assert r.profundidade == f"{n(fundo)} m abaixo da base"
    assert (r.trechos[0][0], r.trechos[-1][1]) == (0.0, fundo)
    for (z0, z1, texto), t in zip(r.trechos, solo.analise.trechos, strict=True):
        assert (z0, z1) == (t.z0, t.z1)
        assert texto == (f"{t.camada}: " + ("" if t.inteira else "trecho de ")
                         + f"{n(z1 - z0)} m")

    def cotas():
        solta = [t for t in _textos(cena) if t.endswith((" m", "da base"))]
        return sorted(solta), cena.dist, list(cena.alvo)
    solo.pintar(cena, 0)
    antes = cotas()
    assert {r.a, r.b} <= set(antes[0])
    assert any(r.trechos[0][2].endswith(t) for t in antes[0] if "trecho" in t)
    for qual in (Instante(0, 1, 0.5), 1, Descida(0, 1.0)):
        solo.pintar(cena, qual)
        assert cotas() == antes
    cena.alternar("cotas", False)
    assert cotas()[0] == []


def test_sem_perfil_a_cota_nao_inventa_camada(solo):
    with mock.patch.object(solo.analise, "sigma_v0", None):
        assert solo.cotas.trechos == [] and solo.cotas.a


@pytest.mark.parametrize("vista", ["iso", "topo", "frente", "lado"])
def test_todas_as_vistas_com_todos_os_espalhamentos(cena, solo, vista):
    cena.vista(vista)
    for qual, espalhar in ((0, ""), (0, "bulbo"), (0, "tronco"), (Descida(0, 1.0), "")):
        solo.pintar(cena, qual, Escolhas(espalhar=espalhar))
        assert len(cena._faces_da_tela) > 50


# ------------------------------------------------------------------- tela
def _lugares(pagina):
    return [(w.winfo_rootx(), w.winfo_rooty(), w.winfo_width(), w.winfo_height())
            for w in (pagina.titulo.master, pagina.canvas, pagina.b_rodar,
                      pagina.andamento, pagina.leitura.master, pagina.avisos,
                      pagina.tabela, pagina.lista)]


def test_pagina_mostra_tabela_leitura_e_nao_pula(app):
    p = app.visualizacao.aba_blocos
    p.abrir("abre_tabela")
    app.update()
    lugares = _lugares(p)
    assert len(p.tabela.get_children()) == 2
    c = p.canvas
    p._pressionar(SimpleNamespace(x=c.winfo_width() / 2, y=c.winfo_height() / 2))
    p._soltar(SimpleNamespace(x=c.winfo_width() / 2, y=c.winfo_height() / 2))
    assert p.cena.tocado is not None
    assert "Δσ_z = " in p.leitura.cget("text")
    for qual in (Instante(0, 1, 0.5), ENVOLTORIA, Descida(0, 1.0), 0):
        p._qual = qual
        p._desenhar()
        app.update()
        assert _lugares(p) == lugares


def test_tabela_e_explicacao_comecam_fechadas(app):
    p = app.visualizacao.aba_blocos
    assert not p.tabela.winfo_ismapped() and not p.sobre.winfo_ismapped()
    p.abrir("abre_sobre")
    app.update()
    assert p.sobre.winfo_ismapped() and not p.tabela.winfo_ismapped()
    p.abrir("abre_tabela")
    app.update()
    assert p.tabela.winfo_ismapped() and not p.sobre.winfo_ismapped()
    p.abrir("abre_tabela")
    app.update()
    assert not p.tabela.winfo_ismapped() and not p._gaveta.winfo_ismapped()


def test_opcoes_e_linha_fixa_cabem_na_janela_pequena(app):
    p = app.visualizacao.aba_blocos
    fim = p.opcoes.winfo_height()
    assert all(f.winfo_y() + f.winfo_height() <= fim
               for f in p.opcoes.winfo_children())
    linha = next(w for w in p._cliques["abre_sobre"][0].master.winfo_children()
                 if w.cget("text") == TEXTOS["linha_fixa"])
    assert linha.winfo_width() >= linha.winfo_reqwidth() and linha.winfo_viewable()


def test_um_botao_reproduz_e_pausa(app):
    p = app.visualizacao.aba_blocos

    def botao():
        return p.b_rodar.cget("text"), str(p.b_rodar.cget("state"))
    assert p._relogio is None and botao() == ("Reproduzir", "normal")
    p.alternar()
    assert isinstance(p._qual, Instante) and botao() == ("Pausar", "normal")
    # A lista e o título dizem a mesma combinação.
    assert p.titulo.cget("text") == f"Indo para {p.lista.get()}"
    p._inicio -= 1.0
    p.alternar()
    assert p._relogio is None and botao() == ("Reproduzir", "normal")
    parado = p._decorrido
    p.alternar()                            # continua de onde parou
    assert p._decorrido == pytest.approx(parado, abs=0.3)
    p.alternar()
    for v in p.v_entram:
        v.set(False)
    p._mudar_opcao()
    assert isinstance(p._qual, int) and p._decorrido == 0.0
    assert botao() == ("Reproduzir", "disabled")
    for v in p.v_entram:
        v.set(True)
    p._mudar_opcao()
    p.alternar()
    app._mostrar_desenho("cortes")
    app.update()
    assert p._relogio is None


def test_descida_na_pagina(app):
    p = app.visualizacao.aba_blocos
    p.v_grandeza.set("sigma_v")
    p.v_animar.set("espalhamento")
    p._mudar_opcao()
    assert str(p.menu.cget("state")) == "disabled"
    p.alternar()
    assert isinstance(p._qual, Descida) and p.v_grandeza.get() == "dsigma"
    p.after_cancel(p._relogio)
    p._inicio -= DESCIDA
    p._quadro()
    assert p._relogio is None and p._qual.z == p.solo.analise.malha.zs[-1]
    assert float(p.andamento.cget("value")) == 1.0
    assert p.titulo.cget("text").startswith("Espalhamento da carga: ")
    p.alternar()                            # recomeça da base
    assert p._qual.z < 0.5
    p.lista.set(NOME_ENVOLTORIA)
    p._escolher(None)
    assert p._relogio is None and p._qual == ENVOLTORIA
    assert str(p.b_rodar.cget("state")) == "disabled"
    assert p.linha.cget("text").startswith("Escolha uma combinação")
    assert str(p._escolha_espalhar.cget("state")) == "disabled"


def test_um_desenho_por_vez_cada_um_com_suas_opcoes(app):
    aba = app.visualizacao.aba_solo
    app.update()
    assert aba.blocos.winfo_ismapped() and not aba.perfil.winfo_ismapped()
    aba.blocos.alternar()
    aba.v_desenho.set("perfil")
    aba.trocar()
    app.update()
    assert aba.perfil.winfo_ismapped() and not aba.blocos.winfo_ismapped()
    assert aba.blocos._relogio is None
    textos = [w.cget("text") for w in aba.perfil.area.winfo_children()
              if isinstance(w, tk.ttk.Label)]
    assert TEXTOS["perfil_em_corte"] in textos


def test_animacao_termina_na_ultima_combinacao(app):
    p = app.visualizacao.aba_blocos
    p.alternar()
    p.after_cancel(p._relogio)
    p._inicio -= duracao(p._ordem)
    p._quadro()
    assert p._relogio is None and p._qual == p._ordem[-1]
    assert p.titulo.cget("text") == p.lista.get() == p.solo.nomes[p._qual]
    assert float(p.andamento.cget("value")) == 1.0
    p.alternar()                            # recomeça da primeira
    assert p._qual.para == p._ordem[0] and p._decorrido < 0.5


def test_mudar_profundidade_corte_e_dados_redesenha(app):
    p = app.visualizacao.aba_blocos
    p.lista.set(NOME_ENVOLTORIA)
    p._escolher(None)
    p._qual = 0
    p._desenhar()
    for vezes in (4, 3, 2):
        p.alternar()
        p._inicio -= 1.0
        p.alternar()
        assert p._decorrido > 0
        p.v_vezes.set(vezes)
        p._recalcular()
        assert p._decorrido == 0.0 and float(p.andamento.cget("value")) == 0.0
        assert len(p.cena._faces_da_tela) > 100
    app.visualizacao.planos.x.set(0.5)
    assert p.cena.corte[0] == 0.5
    app.formulario.v_sigma_adm.set("250")
    app._calcular()
    app.update()
    assert p.solo is not None and p.solo.analise.cargas
    p.lista.set(NOME_ENVOLTORIA)
    p._escolher(None)
    assert str(p.c_deformar.cget("state")) == "disabled"
    p.lista.set(p.solo.nomes[0])
    p._escolher(None)
    assert str(p.c_deformar.cget("state")) == "normal"
    p._decorrido = 1.0
    p.limpar()
    assert p._decorrido == 0.0 and str(p.c_deformar.cget("state")) == "disabled"
    assert not p.tabela.get_children()


def test_nao_calcula_com_a_pagina_fechada(app):
    p = app.visualizacao.aba_blocos
    app._mostrar_desenho("cortes")
    app.update()
    p.atualizar(*p._dados)
    assert p.solo is None
    app._mostrar_desenho("solo")
    app.update()
    assert p.solo is not None


def test_avisos_da_combinacao_cabem_na_area_visivel(app):
    p = app.visualizacao.aba_blocos
    app.geometry("1240x700")
    app.update()
    p.solo = _com_esforcos((1000, 300, 900))
    p._qual, p.v_entram = 0, p.v_entram[:1]
    p._desenhar()
    app.update()
    fim = p.avisos.dlineinfo(f"2.0 + {len(p.solo.avisos(0)[1])}c")
    assert fim is not None and fim[1] + fim[3] <= p.avisos.winfo_height()


def test_textos_seguem_a_caixa_e_a_cor(app):
    p = app.visualizacao.aba_blocos

    def escrito():
        return p.avisos.get("1.0", "end") + p.sobre.get("1.0", "end")
    assert "ampliada" in p.avisos.get("1.0", "end")
    assert "ampliada" in p.sobre.get("1.0", "end")
    p.v_deformar.set(False)
    p.solo = _com_esforcos((1000, 100, 150), (1000, 900, 1350))
    p._qual = 1
    p.v_grandeza.set("sigma_v")
    p.v_entram = p.v_entram[:2]
    p._desenhar()
    assert "ampliada" not in escrito()
    assert p.solo._acima_da_escala(1, "sigma_v") in p.avisos.get("1.0", "end")
    assert p.solo._acima_da_escala(1, "dsigma") not in p.avisos.get("1.0", "end")
    p.limpar()
    assert not escrito().strip()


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
        assert p.solo.sem_deformacao in p.avisos.get("1.0", "end")
    finally:
        sapata.solo.perfil = guardado
