"""Camadas sob a sapata e cunha de solo (REQ-MELHORA-01 a 08)."""
import ast
import copy
import io
import math
import random
import re
import zipfile
from dataclasses import replace
from pathlib import Path

import openpyxl
import pytest

from calc_core.sapata_isolada import (
    Aco,
    Camada,
    Concreto,
    Esforcos,
    GeometriaImposta,
    OpcoesProjeto,
    PerfilGeotecnico,
    Pilar,
    Sapata,
    Solo,
    gerar_memorial_pdf,
    memorial,
    para_json,
)
from calc_core.sapata_isolada import melhoramento as mel
from calc_core.sapata_isolada.acoes import Combinacao, TipoCombinacao
from calc_core.sapata_isolada.geotecnia import acrescimo_tensao_centro
from calc_core.sapata_isolada.melhoramento import (
    ATENDE,
    ATENDE_COM_ESCOLHAS,
    NAO_ATENDE,
    NAO_VERIFICADO,
    CamadaMelhoramento,
    EntradaInvalida,
    EntradaMelhoramento,
    calcular,
    espessura_minima,
    texto_da_espessura,
    texto_da_falha,
)
from calc_core.sapata_isolada.pressoes import plano_sem_tracao
from ui.completo.excel_export import exportar_relatorio_excel
from ui.completo.memorial_opcoes import OpcoesMemorial, gerar
from ui.completo.modelo import construir_modelo_visual

NUCLEO = Path(mel.__file__).parent
H = 0.5         # altura da base e da aba: com hf = 1,5, sobra 1,0 m de terra
TODAS = frozenset(mel.DECLARACOES_DA_CUNHA)


def calculada(*na_base, a=2.0, b=3.0, hf=1.5, sigma_adm=300.0, perfil=None,
              balanco=0.6):
    """Sapata em que cada carga (N, Mx, My, Hx, Hy) é a total na base. O balanço curto
    deixa as verificações de concreto passarem."""
    combs = [Combinacao("ELU", TipoCombinacao.ELU, Esforcos(N=900.0))]
    for i, carga in enumerate(na_base, 1):
        N, Mx, My, Hx, Hy = (*carga, *[0.0] * (5 - len(carga)))
        combs.append(Combinacao(f"S{i}", TipoCombinacao.ELS_RARA, Esforcos(
            N, Mx - Hy * H, My - Hx * H, Hx, Hy)))
    s = Sapata(Pilar(a - 2.0 * balanco, b - 2.0 * balanco),
               Solo(sigma_adm=sigma_adm, hf=hf, perfil=perfil), Concreto(30.0),
               Aco(500.0), combs, 0.05, OpcoesProjeto(
                   geometria_imposta=GeometriaImposta(a, b, H, H),
                   verificar_recalque=False))
    s._peso_proprio = lambda *_: 0.0
    return s, s.dimensionar()


def brita(*espessuras, sigma=400.0, **outros):
    return tuple(CamadaMelhoramento("brita", h, 20.0, sigma, **outros)
                 for h in espessuras)


def entrada(*camadas, natural=400.0, **outros):
    """Tudo declarado; o que o teste quer mudar vai em `outros`."""
    lastro = replace(mel.LASTRO_PADRAO, sigma_adm=2000.0,
                     **({"angulo": outros.pop("angulo_do_lastro")}
                        if "angulo_do_lastro" in outros else {}))
    return EntradaMelhoramento(**{
        "usar_camadas": True, "camadas": (lastro, *camadas),
        "sigma_adm_natural": natural, "tipo_da_sigma": "TOTAL", "espaco_livre": True,
        "sigma_considera_agua": True, **outros})


def so_cunha(lado, **outros):
    return EntradaMelhoramento(cunha=lado, **{"angulo_da_cunha": 60.0, **outros})


def sigmas(r):
    return [t.pior.sigma for t in r.topos]


def perto(valor, tol=0.05001):
    return pytest.approx(valor, abs=tol)


C1, C2 = (900.0,), (600.0, 0.0, 150.0, 60.0)
C3 = (600.0, 120.0, 240.0, 30.0, -20.0)


# --------------------------------------------------------------------------- #
#  Casos de aceite
# --------------------------------------------------------------------------- #
def test_c1_carga_centrada():
    r = calcular(*calculada(C1), entrada(*brita(0.85)))
    assert sigmas(r) == [perto(150.0), perto(146.2), perto(110.5)]
    t = r.topos[-1].pior
    assert (t.pico, t.terra_em_volta, t.peso_das_camadas) == (
        perto(79.6), perto(12.7), perto(18.2))
    assert (r.topos[-1].z, r.topos[-1].a_z, r.topos[-1].b_z) == pytest.approx(
        (0.90, 2.90, 3.90))
    assert r.veredito == ATENDE_COM_ESCOLHAS
    assert r.falhas == r.faltam == ()


@pytest.mark.parametrize("camadas, esperado", [
    (brita(0.95), (175.0, 169.9, 118.7)),
    (brita(0.50, 0.45), (175.0, 169.9, None, 118.7))])
def test_c2_a_horizontal_soma_momento_e_partir_a_camada_nao_muda(camadas, esperado):
    r = calcular(*calculada(C2), entrada(*camadas))
    for valor, certo in zip(sigmas(r), esperado, strict=True):
        assert certo is None or valor == perto(certo)
    t = r.topos[-1].pior
    assert (t.pico, t.terra_em_volta, t.peso_das_camadas) == (
        perto(85.0), perto(13.5), perto(20.2))
    assert t.My == pytest.approx(150.0 + 60.0 * 1.0)


def test_c2_um_angulo_por_camada():
    camadas = brita(0.95, angulo=45.0)
    r = calcular(*calculada(C2), entrada(
        *camadas, espalhamento=mel.ESPALHA_POR_CAMADA,
        angulo_do_lastro=math.degrees(math.atan(0.5))))
    assert sigmas(r)[-1] == perto(85.9)
    assert not r.espalhamento_tem_fonte


def test_c3_flexao_nas_duas_direcoes():
    s, res = calculada(C3)
    r = calcular(s, res, entrada(*brita(0.95)))
    assert sigmas(r) == [perto(270.8), perto(257.7), perto(141.3)]
    assert [t.pior.parte_comprimida for t in r.topos] == [
        perto(0.872, 6e-4), perto(0.883, 6e-4), perto(0.987, 6e-4)]
    assert res.tensoes[0].area_comprimida / 6.0 == perto(0.52, 6e-3)
    assert r.veredito == NAO_ATENDE
    assert [f.chave for f in r.falhas] == ["sapata"]


def test_c4_trocar_x_por_y_nao_muda_numero():
    r = calcular(*calculada(C3), entrada(*brita(0.95), cunha="+x", angulo_da_cunha=60.0))
    t = calcular(*calculada((600.0, 240.0, 120.0, -20.0, 30.0), a=3.0, b=2.0),
                 entrada(*brita(0.95), cunha="+y", angulo_da_cunha=60.0))
    assert sigmas(t) == pytest.approx(sigmas(r))
    sem = calcular(*calculada((600.0, 240.0, 120.0, -20.0, 30.0), a=3.0, b=2.0),
                   entrada(*brita(0.95)))
    assert sigmas(sem) == [perto(270.8), perto(257.7), perto(141.3)]
    assert (t.topos[-1].a_z, t.topos[-1].b_z) == (r.topos[-1].b_z, r.topos[-1].a_z)
    troca = {"tombamento_x": "tombamento_y", "tombamento_y": "tombamento_x",
             "deslizamento": "deslizamento"}
    assert {troca[f.verificacao]: (f.sem, f.com) for f in t.cunha.fatores} == {
        f.verificacao: pytest.approx((f.sem, f.com)) for f in r.cunha.fatores}


def test_c5_solo_no_lugar_da_sapata_nao_muda_o_terreno():
    r = calcular(*calculada((162.0,)), entrada(*brita(0.95)))
    t = r.topos[-1].pior
    assert t.sigma == perto(47.2)
    assert t.pico + t.terra_em_volta == pytest.approx(27.0)
    assert t.peso_das_camadas == perto(20.2)


@pytest.mark.parametrize("carga, natural, bruta, arredondada, sigma", [
    (C1, 110.0, 0.88, 0.90, 109.5), (C1, 120.0, 0.50, 0.50, None),
    (C2, 110.0, 1.63, 1.65, None), (C1, 100.0, None, None, None)])
def test_c6_espessura_minima(carga, natural, bruta, arredondada, sigma):
    s, res = calculada(carga)
    ent = entrada(*brita(None), natural=natural)
    e = espessura_minima(s, res, ent)
    assert (e.bruta, e.arredondada) == (bruta, arredondada)
    assert e.ate == 4.0
    if bruta is None:
        assert texto_da_espessura(e) == (
            "Até 4,00 m de camadas (2 vezes o menor lado da sapata), nenhuma espessura "
            "atende. Aumente a base ou reveja a solução.")
        return
    assert sigma is None or e.sigma == perto(sigma)
    assert texto_da_espessura(e) == (
        "Espessura mínima pela tensão no solo natural: "
        f"{arredondada:.2f} m. Não considera o recalque nem a resistência das camadas."
        .replace(f"{arredondada:.2f}", f"{arredondada:.2f}".replace(".", ",")))

    def no_solo(h):
        return calcular(s, res, replace(ent, camadas=(ent.camadas[0], *brita(h)))
                        ).topos[-1].pior
    assert no_solo(arredondada).sigma == pytest.approx(e.sigma)
    assert no_solo(bruta).situacao == ATENDE
    assert no_solo(bruta - 0.01).situacao == NAO_ATENDE


def test_c7_folga_e_volumes():
    r = calcular(*calculada(C1), entrada(*brita(0.90)))
    x = r.escavacao
    assert (x.folga_minima, x.folga_proposta, x.folga_usada) == pytest.approx(
        (0.475, 0.50, 0.50))
    assert (x.lado_x, x.lado_y, x.abaixo_da_base, x.acima_da_base) == pytest.approx(
        (3.0, 4.0, 11.40, 18.00))
    assert [c.volume for c in r.camadas] == pytest.approx([0.60, 10.80])
    assert sum(c.volume for c in r.camadas) == pytest.approx(x.abaixo_da_base)


def test_cunha_do_caso_de_aceite():
    lado, = calcular(*calculada((600.0, 0.0, 150.0)), so_cunha("+x")).cunha.lados
    assert (lado.hs, lado.p, lado.volume, lado.W, lado.d, lado.dMy, lado.dMx) == (
        1.0, perto(0.577, 6e-4), perto(0.866, 6e-4), perto(15.59, 6e-3),
        perto(1.192, 6e-4), perto(18.59, 6e-3), 0.0)


@pytest.mark.parametrize("lado, com, vale", [
    ("+x", 186.9, 186.9), ("-x", 168.3, 175.0), ("x", 180.2, 180.2)])
def test_c8_pressao_com_a_cunha(lado, com, vale):
    r = calcular(*calculada((600.0, 0.0, 150.0)), so_cunha(lado))
    b = r.cunha.pior_pico
    assert (b.valor_sem, b.valor_com) == (perto(175.0), perto(com))
    assert b.valor == perto(vale)


def test_c8_so_com_a_cunha_a_pressao_nao_passa():
    s, res = calculada((600.0, 0.0, 150.0), sigma_adm=180.0)
    r = calcular(s, res, so_cunha("+x"))
    assert res.aprovado and r.veredito == NAO_ATENDE
    f, = r.falhas
    assert (f.chave, f.com_cunha) == ("base_com_cunha", True)
    assert texto_da_falha(f) == (
        "Pressão na base da sapata: 186,9 kPa contra 180,0 kPa (S1, com a cunha).")
    assert calcular(s, res, so_cunha("-x")).veredito == ATENDE_COM_ESCOLHAS


def fator(r, chave):
    return next(f for f in r.cunha.piores_fatores if f.verificacao == chave)


@pytest.mark.parametrize("lado, com, decide", [
    ("+x", 3.92, 3.92), ("-x", 4.19, 4.00), ("x", 4.11, 4.00)])
def test_c9_tombamento_decide_o_menor(lado, com, decide):
    f = fator(calcular(*calculada((600.0, 0.0, 150.0)), so_cunha(lado)), "tombamento_x")
    assert (f.sem, f.com, f.valor) == (perto(4.0, 6e-3), perto(com, 6e-3),
                                       perto(decide, 6e-3))
    assert (f.ok, f.situacao) == (True, ATENDE)


def test_c10_nao_arredonda_antes_de_comparar():
    s, res = calculada((600.0, 0.0, 420.0), sigma_adm=2000.0)
    r = calcular(s, res, so_cunha("-x", contar_cunha=True, declaracoes_da_cunha=TODAS))
    f = fator(r, "tombamento_x")
    assert (f.sem, f.com) == (perto(1.4286, 1e-4), perto(1.496, 6e-4))
    assert r.cunha.conta and f.decide == "com"
    assert (f.ok, f.situacao) == (False, NAO_ATENDE)


@pytest.mark.parametrize("lado, com, com_a_opcao", [
    ("+x", 1.487, NAO_ATENDE), ("x", 1.519, mel.ATENDE_CONTANDO)])
def test_c11_deslizamento(lado, com, com_a_opcao):
    # H no topo da base, sem momento: só o deslizamento
    s, res = calculada((600.0, 0.0, 0.0, 150.0))
    f = fator(calcular(s, res, so_cunha(lado)), "deslizamento")
    assert (f.sem, f.com, f.valor) == (perto(1.456, 6e-4), perto(com, 6e-4),
                                       perto(1.456, 6e-4))
    assert f.situacao == NAO_ATENDE
    r = calcular(s, res, so_cunha(lado, contar_cunha=True, declaracoes_da_cunha=TODAS))
    assert fator(r, "deslizamento").situacao == com_a_opcao
    # a sapata reprovada continua reprovada
    assert r.veredito == NAO_ATENDE and r.falhas[0].chave == "sapata"


@pytest.mark.parametrize("outro, geometria, lado", [
    ((600.0, 0.0, -150.0), {}, "-x"),
    ((600.0, 150.0, 0.0), {"a": 3.0, "b": 2.0}, "+y"),
    ((600.0, -150.0, 0.0), {"a": 3.0, "b": 2.0}, "-y")])
def test_c12_espelho_e_troca_de_eixo(outro, geometria, lado):
    def numeros(r):
        b = r.cunha.pior_pico
        return ([b.valor_sem, b.valor_com, r.cunha.pior_area.valor_com]
                + sorted(f.com for f in r.cunha.fatores) + sigmas(r))
    um = calcular(*calculada((600.0, 0.0, 150.0)),
                  entrada(*brita(0.95), cunha="+x", angulo_da_cunha=60.0))
    dois = calcular(*calculada(outro, **geometria),
                    entrada(*brita(0.95), cunha=lado, angulo_da_cunha=60.0))
    assert numeros(dois) == pytest.approx(numeros(um))


def _documentos(s, res, pasta):
    """Texto, JSON e o conteúdo de PDF, Word e Excel da sapata."""
    modelo = construir_modelo_visual(s, res)
    gerar_memorial_pdf(str(pasta / "m.pdf"), s, res, modelo)
    exportar_relatorio_excel(pasta / "m.xlsx", s, res)
    word = gerar(OpcoesMemorial(), s, res, modelo).docx()
    with zipfile.ZipFile(io.BytesIO(word)) as z:
        corpo = z.read("word/document.xml")
    pdf = re.sub(rb"/(CreationDate|ModDate) ?\(.*?\)", b"", (pasta / "m.pdf").read_bytes())
    return (memorial(res, s), para_json(res), pdf, corpo,
            [[c.value for c in linha] for linha in
             openpyxl.load_workbook(pasta / "m.xlsx").active])


def test_c13_a_sapata_nao_muda(tmp_path):
    s, _ = calculada(C2, C3)
    del s._peso_proprio
    res = s.dimensionar()
    antes = copy.deepcopy((res, vars(s)))
    papeis = _documentos(s, res, tmp_path)
    ent = entrada(*brita(0.95), cunha="x", angulo_da_cunha=60.0, contar_cunha=True,
                  declaracoes_da_cunha=TODAS)
    r = calcular(s, res, ent)
    mel.memorial(r, espessura_minima(s, res, ent))
    assert res == antes[0]
    assert repr(vars(s)) == repr(antes[1])
    assert _documentos(s, res, tmp_path) == papeis


def test_c13_nada_do_calculo_importa_o_modulo():
    for caminho in NUCLEO.glob("*.py"):
        if caminho.name in ("melhoramento.py", "__init__.py"):
            continue
        for no in ast.walk(ast.parse(caminho.read_text(encoding="utf-8"))):
            if isinstance(no, (ast.Import, ast.ImportFrom)):
                nomes = [getattr(no, "module", None) or "", *(a.name for a in no.names)]
                assert not any("melhoramento" in n for n in nomes), caminho.name


def test_c13_recem_aberto_esta_tudo_desligado():
    e = EntradaMelhoramento()
    assert not e.usar_camadas and e.cunha == mel.SEM_CUNHA and not e.contar_cunha
    assert e.camadas == (CamadaMelhoramento("lastro", 0.05, 24.0),)
    assert e.espalhamento == "1H:2V" and e.angulo_da_cunha is None
    assert e.sigma_adm_natural is e.espaco_livre is e.sigma_considera_agua is None
    with pytest.raises(EntradaInvalida, match="Usar camadas sob a sapata"):
        calcular(*calculada(C1), e)


def test_c14_sapata_reprovada_nao_e_salva_pelo_modulo():
    s, res = calculada(C1, balanco=0.8)
    assert not res.aprovado
    r = calcular(s, res, entrada(*brita(0.85), cunha="x", angulo_da_cunha=60.0))
    assert r.veredito == NAO_ATENDE
    assert [f.chave for f in r.falhas] == ["sapata"]
    assert r.falhas[0].motivos == tuple(res.reprovacoes)


@pytest.mark.parametrize("natural, veredito", [
    (120.0, NAO_VERIFICADO), (110.0, NAO_ATENDE)])
def test_c15_sigma_adm_vazia(natural, veredito):
    r = calcular(*calculada(C1), entrada(*brita(0.85, sigma=None), natural=natural))
    assert r.veredito == veredito
    assert r.faltam == ("σ_adm de Brita",)
    assert r.topos[1].pior.situacao == NAO_VERIFICADO
    assert r.topos[1].pior.motivos == ("sigma_adm_vazia",)


def acrescimo(*camadas, retirado=18.0, **outros):
    return entrada(*camadas, **{"tipo_da_sigma": "ACRESCIMO", "gamma_retirado": retirado,
                                **outros})


@pytest.mark.parametrize("retirado, natural", [(18.0, 67.3), (15.0, 70.0)])
def test_c16_so_o_acrescimo(retirado, natural):
    s, res = calculada(C1)
    r = calcular(s, res, acrescimo(*brita(0.85), retirado=retirado))
    comparadas = [t.pior.comparada for t in r.topos]
    assert comparadas[::2] == [perto(123.0), perto(natural)]
    if retirado == 18.0:
        assert comparadas[1] == perto(118.3)
    # a tensão continua a mesma; muda só o que se compara
    assert sigmas(r) == [perto(150.0), perto(146.2), perto(110.5)]
    assert r.topos[-1].sigma_v0 == pytest.approx(27.0 + retirado * 0.90)
    for sigma_adm, passa in ((natural + 0.1, True), (natural - 0.1, False)):
        r = calcular(s, res, acrescimo(*brita(0.85), retirado=retirado,
                                       natural=sigma_adm))
        assert r.veredito == (ATENDE_COM_ESCOLHAS if passa else NAO_ATENDE)
    f, = r.falhas
    assert (f.valor, f.limite) == (perto(natural), pytest.approx(natural - 0.1))
    assert f.acrescimo and texto_da_falha(f).startswith("Solo natural: acréscimo de ")


@pytest.mark.parametrize("retirado, sigma_adm, bruta, arredondada, sigma", [
    (18.0, 80.0, 0.56, 0.60, 77.8), (18.0, 100.0, 0.23, 0.25, 98.0),
    (15.0, 80.0, 0.60, 0.60, None), (15.0, 100.0, 0.24, 0.25, None)])
def test_c17_espessura_minima_no_acrescimo(retirado, sigma_adm, bruta, arredondada, sigma):
    s, res = calculada(C1)
    ent = acrescimo(*brita(None), retirado=retirado, natural=sigma_adm)
    e = espessura_minima(s, res, ent)
    assert (e.bruta, e.arredondada, e.acrescimo) == (bruta, arredondada, True)
    assert sigma is None or e.sigma == perto(sigma)
    total = espessura_minima(s, res, replace(ent, tipo_da_sigma="TOTAL"))
    assert (total.motivo, total.ate) == ("nenhuma", 4.0)


def test_c18_sem_dizer_o_que_a_sigma_inclui():
    s, res = calculada(C1)
    lastro = replace(mel.LASTRO_PADRAO, sigma_adm=10.0)
    ent = replace(entrada(natural=10.0, tipo_da_sigma=""),
                  camadas=(lastro, *brita(0.85, sigma=10.0)))
    r = calcular(s, res, ent)
    assert (r.veredito, r.falhas, r.faltam) == (NAO_VERIFICADO, (), ("tipo das σ_adm",))
    assert r.avisos == (mel.AVISO_DO_TIPO,)
    assert [t.pior.comparada for t in r.topos] == sigmas(r) == [
        perto(150.0), perto(146.2), perto(110.5)]
    for t in r.topos:
        assert (t.sigma_adm, t.limite, t.sigma_v0) == (10.0, None, None)
        assert (t.pior.situacao, t.pior.motivos) == (
            NAO_VERIFICADO, ("tipo_da_sigma_vazio",))
    texto = mel.memorial(r)
    assert "σ_adm não comparada: NÃO VERIFICADO." in texto
    assert "σ_adm digitadas: não respondido se são totais ou só o acréscimo." in texto
    with pytest.raises(EntradaInvalida, match="Falta em Camadas: As σ_adm digitadas são"):
        espessura_minima(s, res, ent)
    # o que não depende da σ_adm continua reprovando
    assert calcular(s, res, replace(ent, folga=0.1)).veredito == NAO_ATENDE


@pytest.mark.parametrize("campo, veredito, falta", [
    ({"espaco_livre": False}, NAO_ATENDE, ()),
    ({"espaco_livre": None}, NAO_VERIFICADO, ("espaço livre para o espalhamento",)),
    ({"sigma_considera_agua": False}, NAO_VERIFICADO, ("água considerada nas σ_adm",))])
def test_c19_espaco_livre_e_agua(campo, veredito, falta):
    r = calcular(*calculada(C1), entrada(*brita(0.85), **campo))
    assert (r.veredito, r.faltam) == (veredito, falta)
    if veredito == NAO_ATENDE:
        f, = r.falhas
        assert f.chave == "espaco_livre"
        assert texto_da_falha(f) == (
            "Sem espaço livre para o espalhamento: a área alargada não existe inteira.")
    else:
        assert r.falhas == ()


@pytest.mark.parametrize("M, lado, com", [
    (0.0, "+x", 6.67), (1e-5, "+x", 6.67), (-1e-5, "+x", 6.67), (5.0, "+x", 4.29),
    (-5.0, "+x", 6.67), (-12.0, "+x", 6.67), (0.0, "x", 12.5),
    (0.0, "-x", 6.67), (-5.0, "-x", 4.29)])
def test_c20_a_cunha_tomba_a_sapata_sem_momento_da_carga(M, lado, com):
    r = calcular(*calculada((60.0, 0.0, M)), so_cunha(lado, angulo_da_cunha=45.0))
    f = fator(r, "tombamento_x")
    assert f.com == perto(com, 6e-3)
    if M == 0.0:
        assert f.sem == math.inf and f.decide == "com"
        assert "Tombamento em x (S1): sem cunha sem solicitação; com cunha" in (
            mel.memorial(r))


def test_c20_cada_aresta():
    """M = −5: a aresta −x dá 22,5 e não decide."""
    W, d = 27.0, 1.0 + 1.0 / 3.0
    assert (60.0 + W / 1.2 * (1.0 + d)) / 5.0 == pytest.approx(22.5)
    assert mel.tombamento_com_cunha(60.0, -5.0, 2.0, [(W, d)], 1.2) == perto(6.667, 1e-3)
    assert mel.tombamento_com_cunha(60.0, 1e-7, 2.0, [], 1.2) == math.inf
    assert mel.tombamento_com_cunha(60.0, 1e-5, 2.0, [], 1.2) == pytest.approx(6e6)


def test_c21_cunha_perpendicular_ao_giro():
    f = fator(calcular(*calculada((600.0, 150.0)), so_cunha("+x")), "tombamento_y")
    assert (f.sem, f.com) == (perto(6.0, 6e-3), perto(6.13, 6e-3))


# --------------------------------------------------------------------------- #
#  Propriedades
# --------------------------------------------------------------------------- #
def test_equilibrio_e_escolha_da_pior():
    """Cada σ_z sai de um plano que devolve N, Mx + Hy·z e My + Hx·z."""
    rng = random.Random(7)
    for _ in range(150):
        N = rng.uniform(200, 1500)
        cargas = [(N * rng.uniform(0.5, 1), rng.uniform(-0.6, 0.6) * N,
                   rng.uniform(-0.4, 0.4) * N, rng.uniform(-0.1, 0.1) * N,
                   rng.uniform(-0.1, 0.1) * N) for _ in range(2)]
        s, res = calculada(*cargas)
        lado = rng.choice(["+x", "-x", "+y", "-y", "x", "y"])
        r = calcular(s, res, entrada(*brita(rng.uniform(0.1, 2)), cunha=lado,
                                     angulo_da_cunha=rng.uniform(45, 85)))
        for topo in r.topos:
            assert len(topo.tensoes) == 4
            for t, c in zip(topo.tensoes, [x for x in cargas for _ in (0, 1)],
                            strict=True):
                W, dMx, dMy = ((r.cunha.W, r.cunha.dMx, r.cunha.dMy) if t.com_cunha
                               else (0, 0, 0))
                assert (t.N, t.Mx, t.My) == pytest.approx(
                    (c[0] + W, c[1] + dMx + c[4] * topo.z, c[2] + dMy + c[3] * topo.z))
                p = plano_sem_tracao(t.N, t.Mx, t.My, topo.a_z, topo.b_z)
                if p is None:
                    assert t.motivos == ("sem_equilibrio",)
                    continue
                assert t.sigma == pytest.approx(p.pico(topo.a_z, topo.b_z)
                                                + t.terra_em_volta + t.peso_das_camadas)
            pior = [t for t in topo.tensoes if t.situacao == NAO_ATENDE] or topo.tensoes
            assert topo.pior.sigma == max(t.sigma for t in pior)


def test_dois_lados_somam_peso_e_anulam_momento():
    for eixo in "xy":
        c = calcular(*calculada(C1), so_cunha(eixo)).cunha
        assert c.W == pytest.approx(2.0 * c.lados[0].W)
        assert c.dMx == c.dMy == 0.0
        assert [x.lado for x in c.lados] == [f"+{eixo}", f"-{eixo}"]


def test_a_cunha_nao_segura_arranque():
    s, res = calculada((-10.0, 0.0, 5.0, 3.0))
    r = calcular(s, res, entrada(*brita(0.5), cunha="x", angulo_da_cunha=45.0,
                                 contar_cunha=True, declaracoes_da_cunha=TODAS))
    assert all(f.com == 0.0 and not f.ok for f in r.cunha.fatores)
    assert r.topos[0].tensoes[0].motivos == ("sem_compressao",)
    resto = calcular(*calculada((1e-7,)), entrada(*brita(0.5)))
    assert resto.topos[0].pior.motivos == ("sem_compressao",)
    assert r.veredito == NAO_ATENDE


# --------------------------------------------------------------------------- #
#  Situação de cada topo
# --------------------------------------------------------------------------- #
def test_sem_equilibrio_e_menos_de_dois_tercos():
    r = calcular(*calculada((600.0, 0.0, 700.0)), entrada(*brita(0.5)))
    t = r.topos[0].pior
    assert (t.motivos, t.sigma, t.parte_comprimida) == (("sem_equilibrio",), math.inf, 0)
    assert "a carga cai fora da área" in texto_da_falha(r.falhas[1])
    # e = 0,6 com lado 2: comprime 1,2 m, 60 %
    r = calcular(*calculada((60.0, 0.0, 36.0)), entrada(*brita(0.5)))
    t = r.topos[0].pior
    assert t.parte_comprimida == pytest.approx(0.6)
    assert (t.situacao, t.motivos) == (NAO_ATENDE, ("parte_comprimida",))
    assert "60,0 % da área comprimida contra 66,7 % exigidos" in texto_da_falha(
        next(f for f in r.falhas if f.chave == "tensao"))


def test_a_que_falha_vale_mesmo_com_tensao_menor():
    r = calcular(*calculada((60.0, 0.0, 36.0), C1), entrada(*brita(0.5)))
    assert r.topos[0].pior.combinacao == "S1"
    assert r.topos[0].pior.sigma < r.topos[0].tensoes[1].sigma


def test_a_camada_nao_aceita_o_1_2_da_borda():
    s, res = calculada((600.0, 0.0, 240.0), sigma_adm=200.0)
    sigma = res.tensoes[0].sigma_max
    assert 200.0 < sigma < 240.0 and res.aprovado
    lastro = replace(mel.LASTRO_PADRAO, sigma_adm=200.0)
    ent = replace(entrada(*brita(0.9)), camadas=(lastro, *brita(0.9)))
    r = calcular(s, res, ent)
    assert r.veredito == NAO_ATENDE and r.falhas[0].nome == "Lastro de concreto magro"
    assert r.avisos == ("A sapata aceita 1,2·σ_adm na borda; a camada, não.",)
    # com a sapata também reprovada, a frase não cabe
    s2, res2 = calculada((600.0, 0.0, 240.0), sigma_adm=150.0)
    assert not res2.aprovado and calcular(s2, res2, ent).avisos == ()
    um_e_dois = mel.PADROES._replace(coef_pico_nas_camadas=1.2)
    assert calcular(s, res, ent, um_e_dois).veredito == ATENDE_COM_ESCOLHAS


def test_aviso_de_sigma_adm_da_sapata_maior():
    lastro = replace(mel.LASTRO_PADRAO, sigma_adm=250.0)
    r = calcular(*calculada(C1), replace(entrada(), camadas=(lastro,)))
    assert r.avisos == (
        "A σ_adm da sapata (300 kPa) é maior que a da primeira camada (250 kPa).",)
    lastro = replace(mel.LASTRO_PADRAO, sigma_adm=300.0)
    assert calcular(*calculada(C1), replace(entrada(), camadas=(lastro,))).avisos == ()


@pytest.mark.parametrize("sigma_adm, avisa", [(272.9, True), (273.0, False)])
def test_aviso_no_acrescimo_soma_a_terra(sigma_adm, avisa):
    s, res = calculada(C1)
    lastro = replace(mel.LASTRO_PADRAO, sigma_adm=sigma_adm)
    ent = replace(acrescimo(), camadas=(lastro,))
    assert bool(calcular(s, res, ent).avisos) is avisa
    assert calcular(s, res, replace(ent, tipo_da_sigma="")).avisos == (mel.AVISO_DO_TIPO,)
    ent = replace(ent, camadas=(replace(lastro, sigma_adm=200.0),))
    assert calcular(s, res, ent).avisos == (
        "A σ_adm da sapata (300 kPa) é maior que a da primeira camada (227 kPa).",)


@pytest.mark.parametrize("carga, sigma_adm, lado, pico, area", [
    ((600.0, 0.0, 150.0), 180.0, "+x", ("com", False), ("sem", True)),
    ((600.0, 0.0, 150.0), 300.0, "-x", ("sem", True), ("sem", True)),
    ((600.0, 0.0, 350.0), 900.0, "-x", ("sem", True), ("sem", False)),
    ((600.0, 0.0, 330.0), 900.0, "+x", ("com", True), ("com", False))])
def test_qual_decide_na_base(carga, sigma_adm, lado, pico, area):
    s, res = calculada(carga, sigma_adm=sigma_adm)
    r = calcular(s, res, so_cunha(lado))
    c = r.cunha
    assert (c.pior_pico.decide, c.pior_pico.ok) == pico
    assert (c.pior_area.decide, c.pior_area.ok) == area
    assert c.pior_area.limite == pytest.approx(200.0 / 3.0)
    assert ("area_com_cunha" in [f.chave for f in r.falhas]) is not area[1]


def test_a_de_menor_pressao_pode_ser_a_que_reprova():
    """Com a base levantada a sapata aceita 1,2·σ_adm na borda; a cunha do outro lado
    encosta a base, baixa a pressão e baixa mais ainda o limite."""
    s, res = calculada((600.0, 0.0, 215.0), sigma_adm=182.0)
    assert res.aprovado
    r = calcular(s, res, so_cunha("-x"))
    x = r.cunha.pior_pico
    assert x.valor_com < x.valor_sem < 1.2 * 182.0
    assert (x.decide, x.ok, x.valor) == ("com", False, x.valor_com)
    assert x.limite == pytest.approx(182.0)
    f, = r.falhas
    assert f.com_cunha and (f.valor, f.limite) == (x.valor_com, x.limite)
    assert "máximo 182,0 kPa. Decide a situação com cunha: NÃO ATENDE." in mel.memorial(r)


def test_pressao_e_area_tem_cada_uma_a_sua_combinacao():
    r = calcular(*calculada((1500.0,), (300.0, 0.0, 95.0), sigma_adm=900.0),
                 so_cunha("+x"))
    assert (r.cunha.pior_pico.combinacao, r.cunha.pior_area.combinacao) == ("S1", "S2")


def test_a_combinacao_que_reprova_vem_antes_da_de_maior_pressao():
    # S1: base levantada, até 1,2·σ_adm; S2: base inteira, até σ_adm
    r = calcular(*calculada((600.0, 0.0, 260.0), (1180.0,), sigma_adm=200.0),
                 so_cunha("-x"))
    x = r.cunha.pior_pico
    assert (x.combinacao, x.ok) == ("S2", False)
    assert x.valor < r.cunha.pressao[0].valor_sem


def test_sem_equilibrio_so_sem_a_cunha():
    r = calcular(*calculada((600.0, 0.0, 610.0)), so_cunha("-x"))
    x = r.cunha.pior_area
    assert (x.decide, x.ok, x.valor_sem) == ("sem", False, 0.0) and x.valor_com > 0.0


def test_falha_so_de_area_no_acrescimo_e_em_por_cento():
    r = calcular(*calculada((60.0, 0.0, 36.0)), acrescimo(*brita(0.5)))
    f = next(f for f in r.falhas if f.chave == "tensao")
    assert (f.unidade, f.acrescimo, f.valor) == ("%", False, pytest.approx(60.0))


def test_comparacoes_no_acrescimo():
    s, res = calculada(C2)
    a, b = (calcular(s, res, f(*brita(0.95))).comparacoes for f in (entrada, acrescimo))
    assert a.carga_centrada - b.carga_centrada == pytest.approx(45.0)
    assert a.boussinesq - b.boussinesq == pytest.approx(45.0)


def test_comparacoes_no_topo_do_solo_natural():
    r = calcular(*calculada(C2), entrada(*brita(0.95)))
    t, k = r.topos[-1].pior, r.comparacoes
    assert k.carga_centrada == pytest.approx(
        600.0 / 12.0 + t.terra_em_volta + t.peso_das_camadas)
    assert k.boussinesq == pytest.approx(
        acrescimo_tensao_centro(100.0 - 27.0, 2.0, 3.0, 1.0) + 27.0 + 20.2)
    # comparam e só: com a σ_adm entre as duas e a que decide, quem vale é a que decide
    assert k.carga_centrada < 110.0 < t.sigma
    assert calcular(*calculada(C2), entrada(*brita(0.95), natural=110.0)
                    ).veredito == NAO_ATENDE


# --------------------------------------------------------------------------- #
#  Declarações, folga, compactação
# --------------------------------------------------------------------------- #
def perfil(agua, espessura=10.0):
    return PerfilGeotecnico([Camada("Areia", espessura)], agua)


@pytest.mark.parametrize("p, pede", [
    (None, True), (perfil(None), False), (perfil(2.39), True), (perfil(2.40), False)])
def test_declaracao_da_agua_so_quando_ela_conta(p, pede):
    s, res = calculada(C1, perfil=p)
    r = calcular(s, res, entrada(*brita(0.85), sigma_considera_agua=None))
    assert r.pede_agua is pede
    assert r.faltam == (("água considerada nas σ_adm",) if pede else ())
    assert r.veredito == (NAO_VERIFICADO if pede else ATENDE_COM_ESCOLHAS)


def test_sem_a_sigma_do_solo_natural():
    r = calcular(*calculada(C1), entrada(*brita(0.85), natural=None))
    assert (r.veredito, r.faltam) == (NAO_VERIFICADO, ("σ_adm do solo natural",))


@pytest.mark.parametrize("folga, veredito", [
    (0.475, ATENDE_COM_ESCOLHAS), (0.47, NAO_ATENDE), (0.80, ATENDE_COM_ESCOLHAS)])
def test_folga_digitada(folga, veredito):
    r = calcular(*calculada(C1), entrada(*brita(0.90), folga=folga))
    assert r.veredito == veredito
    assert r.escavacao.lado_x == pytest.approx(2.0 + 2.0 * folga)
    if veredito == NAO_ATENDE:
        assert texto_da_falha(r.falhas[0]) == (
            "Folga em planta: 0,47 m contra 0,475 m do espalhamento.")


@pytest.mark.parametrize("passo, vezes", [(None, None), (0.20, 5), (0.05, 17), (1.0, 1)])
def test_vezes_que_se_compacta(passo, vezes):
    r = calcular(*calculada(C1), entrada(*brita(0.85, compactar_a_cada=passo)))
    assert r.camadas[1].vezes == vezes


def test_resto_de_conta_nao_soma_uma_vez():
    assert 1.05 / 0.15 > 7.0
    r = calcular(*calculada(C1), entrada(*brita(1.05, compactar_a_cada=0.15)))
    assert r.camadas[1].vezes == 7


def test_1h_1v_abre_a_altura_inteira():
    r = calcular(*calculada(C1), entrada(*brita(0.95), espalhamento=mel.ESPALHA_1H_1V))
    assert (r.topos[-1].a_z, r.topos[-1].b_z) == pytest.approx((4.0, 5.0))
    assert r.camadas[1].angulo == pytest.approx(45.0)
    assert not r.espalhamento_tem_fonte


# --------------------------------------------------------------------------- #
#  Contar o peso da cunha
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("falta", sorted(TODAS))
def test_faltando_uma_declaracao_a_opcao_nao_vale(falta):
    s, res = calculada((600.0, 0.0, 150.0))
    r = calcular(s, res, so_cunha("-x", contar_cunha=True,
                                  declaracoes_da_cunha=TODAS - {falta}))
    assert not r.cunha.conta and r.cunha.declaracoes_que_faltam == (falta,)
    assert fator(r, "tombamento_x").valor == pytest.approx(4.0)
    assert mel.DECLARACOES_DA_CUNHA[falta] in mel.memorial(r)
    # sem a opção, nada é cobrado
    assert calcular(s, res, so_cunha("-x")).cunha.declaracoes_que_faltam == ()


@pytest.mark.parametrize("agua, conta", [(1.49, False), (1.5, True), (None, True)])
def test_agua_do_perfil_acima_da_base_recusa_a_opcao(agua, conta):
    s, res = calculada((600.0, 0.0, 150.0), perfil=perfil(agua))
    r = calcular(s, res, so_cunha("-x", contar_cunha=True, declaracoes_da_cunha=TODAS))
    assert (r.cunha.conta, r.cunha.agua_impede) == (conta, not conta)
    f = fator(r, "tombamento_x")
    assert f.decide == ("com" if conta else "sem")
    assert f.situacao == (mel.ATENDE_CONTANDO if conta else ATENDE)


def test_contando_a_cunha_do_lado_que_tomba_vale_o_pior():
    s, res = calculada((600.0, 0.0, 150.0))
    r = calcular(s, res, so_cunha("+x", contar_cunha=True, declaracoes_da_cunha=TODAS))
    assert fator(r, "tombamento_x").valor == perto(3.92, 6e-3)


def test_a_cunha_pode_reprovar_sozinha():
    # sem 1,504; a cunha do lado que tomba leva a menos de 1,5
    s, res = calculada((600.0, 0.0, 399.0), sigma_adm=2000.0)
    assert res.estabilidade[0].ok
    f = fator(calcular(s, res, so_cunha("+x")), "tombamento_x")
    assert f.sem > 1.5 > f.com and not f.ok and f.decide == "com"


# --------------------------------------------------------------------------- #
#  Espessura mínima
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("p, ate, limite", [
    (perfil(2.0), 0.5, "agua"), (perfil(None, 2.2), 0.7, "perfil"),
    (perfil(9.0), 4.0, "largura")])
def test_onde_a_procura_para(p, ate, limite):
    s, res = calculada(C1, perfil=p)
    e = espessura_minima(s, res, entrada(*brita(None), natural=110.0))
    assert (e.ate, e.limite) == (pytest.approx(ate), limite)
    assert e.arredondada == (None if ate < 1 else 0.9)


def test_espessura_sem_resposta_diz_por_que():
    s, res = calculada(C1)
    e = espessura_minima(s, res, entrada(natural=110.0))
    assert (e.motivo, texto_da_espessura(e)) == (
        "so_lastro", "Acrescente uma camada abaixo do lastro.")
    assert mel.NOMES_DO_TIPO["cascalho"] == "Cascalho"
    e = espessura_minima(s, res, entrada(*brita(None), natural=300.0))
    assert (e.bruta, e.arredondada, e.motivo) == (0.0, 0.0, "sem_camada")
    assert texto_da_espessura(e) == (
        "O solo natural já atende sem a última camada. Não considera o recalque nem a "
        "resistência das camadas.")
    # 0,88 cabe em 0,93; 0,90 não
    s, res = calculada(C1, perfil=perfil(2.44))
    e = espessura_minima(s, res, entrada(*brita(None), natural=110.0))
    assert (e.bruta, e.arredondada, e.motivo) == (0.88, None, "arredondada")
    s, res = calculada(C1, perfil=perfil(1.2))
    e = espessura_minima(s, res, entrada(*brita(None), natural=110.0))
    assert e.motivo == "sem_espaco" and "nível d'água" in texto_da_espessura(e)
    with pytest.raises(EntradaInvalida, match="σ_adm do solo natural"):
        espessura_minima(s, res, entrada(*brita(None), natural=None))


def test_a_espessura_arredondada_e_conferida():
    """Camada pesada e pouco aberta: 0,38 m atende, 0,40 já pesa demais."""
    s, res = calculada(C1)
    pesada = CamadaMelhoramento("outro", None, 30.0, 400.0)
    e = espessura_minima(s, res, entrada(pesada, natural=148.431, angulo=10.0,
                                         espalhamento=mel.ESPALHA_ANGULO))
    assert (e.bruta, e.arredondada, e.sigma) == (0.38, None, None)
    assert "nenhuma espessura arredondada a 5 cm atende" in texto_da_espessura(e)


def test_espessura_considera_a_cunha():
    s, res = calculada((600.0, 0.0, 150.0))
    ent = entrada(*brita(None), natural=110.0)
    sem = espessura_minima(s, res, ent)
    com = espessura_minima(s, res, replace(ent, cunha="+x", angulo_da_cunha=45.0))
    assert com.bruta > sem.bruta and com.com_cunha


# --------------------------------------------------------------------------- #
#  Recusas
# --------------------------------------------------------------------------- #
def mudada(**campos):
    return entrada(replace(brita(0.85)[0], **campos))


@pytest.mark.parametrize("ent, campo", [
    (mudada(espessura=None), "Espessura de Brita"),
    (mudada(espessura=0.0), "Espessura de Brita"),
    (mudada(espessura=math.nan), "Espessura de Brita"),
    (mudada(gamma=None), "Peso de Brita"),
    (mudada(gamma=9.9), "Peso de Brita"), (mudada(gamma=30.1), "Peso de Brita"),
    (mudada(sigma_adm=0.0), "σ_adm de Brita"),
    (mudada(compactar_a_cada=0.0), "Compactar a cada, de Brita"),
    (acrescimo(retirado=None), "Peso do solo retirado"),
    (acrescimo(retirado=9.9), "Peso do solo retirado"),
    (acrescimo(retirado=30.1), "Peso do solo retirado"),
    (entrada(tipo_da_sigma="LIQUIDA"), "As σ_adm digitadas são"),
    (mudada(tipo="lastro"), "Lastro de concreto magro"), (mudada(tipo="gelo"), "Camada 2"),
    (entrada(natural=0.0), "σ_adm do solo natural"),
    (entrada(folga=-0.1), "Folga em planta"),
    (entrada(espalhamento="3H:1V"), "Espalhamento"),
    (entrada(espalhamento=mel.ESPALHA_ANGULO), "Ângulo do espalhamento"),
    (entrada(espalhamento=mel.ESPALHA_ANGULO, angulo=45.1), "Ângulo do espalhamento"),
    (entrada(espalhamento=mel.ESPALHA_POR_CAMADA), "Ângulo de Lastro de concreto magro"),
    (replace(entrada(), camadas=brita(1.0)), "Camada 1"),
    (replace(entrada(), camadas=()), "Camada 1"),
    (replace(entrada(), camadas=(replace(mel.LASTRO_PADRAO, espessura=0.04),)),
     "Espessura de Lastro de concreto magro"),
    (so_cunha("+z"), "Cunha de solo"),
    (so_cunha("+x", angulo_da_cunha=None), "Ângulo com a horizontal"),
    (so_cunha("+x", angulo_da_cunha=44.9), "Ângulo com a horizontal"),
    (so_cunha("+x", angulo_da_cunha=90.0), "Ângulo com a horizontal"),
    (so_cunha("+x", declaracoes_da_cunha=frozenset({"x"})), "Declarações")])
def test_recusa_diz_o_campo(ent, campo):
    with pytest.raises(EntradaInvalida) as erro:
        calcular(*calculada(C1), ent)
    assert erro.value.campos == (campo,)
    assert campo in str(erro.value)


def test_campos_vazios_saem_juntos_e_com_a_pagina():
    vazias = (CamadaMelhoramento("brita"), CamadaMelhoramento("brita", 0.3))
    with pytest.raises(EntradaInvalida) as erro:
        calcular(*calculada(C1), entrada(*vazias))
    assert erro.value.vazio
    assert str(erro.value) == ("Falta em Camadas: Espessura de Brita (camada 2), Peso de "
                               "Brita (camada 2), Peso de Brita (camada 3).")


def test_nos_limites_aceita():
    for alfa in (45.0, 89.9):
        assert calcular(*calculada(C1), so_cunha("+x", angulo_da_cunha=alfa)).cunha
    for angulo in (0.0, 45.0):
        r = calcular(*calculada(C1), entrada(
            *brita(0.5), espalhamento=mel.ESPALHA_ANGULO, angulo=angulo))
        assert r.topos[-1].a_z == pytest.approx(2.0 + (1.1 if angulo else 0.0))
    for gamma in (10.0, 30.0):
        assert calcular(*calculada(C1), mudada(gamma=gamma)).camadas


def test_folga_zero_e_aceita_e_comparada():
    # 0,05·0 + 0,5·0: sem espalhamento, a folga zero basta
    r = calcular(*calculada(C1), entrada(
        *brita(0.5), espalhamento=mel.ESPALHA_ANGULO, angulo=0.0, folga=0.0))
    assert (r.escavacao.folga_usada, r.escavacao.folga_ok) == (0.0, True)
    assert r.escavacao.lado_x == 2.0
    # e, com espalhamento, zero é a folga digitada, e não a proposta
    r = calcular(*calculada(C1), entrada(*brita(0.5), folga=0.0))
    assert r.escavacao.folga_usada == 0.0
    assert [f.chave for f in r.falhas] == ["folga"]


def test_fator_igual_ao_minimo_atende():
    # 600·(2/2)/400 = 1,5 exato; a cunha do outro lado só aumenta, e não decide
    f = fator(calcular(*calculada((600.0, 0.0, 400.0), sigma_adm=9e3), so_cunha("-x")),
              "tombamento_x")
    assert (f.valor, f.minimo, f.decide) == (1.5, 1.5, "sem")
    assert (f.ok, f.situacao) == (True, ATENDE)
    f = fator(calcular(*calculada((600.0, 0.0, 400.001), sigma_adm=9e3), so_cunha("-x")),
              "tombamento_x")
    assert (f.ok, f.situacao) == (False, NAO_ATENDE)


@pytest.mark.parametrize("M, lado, com_cunha", [(330.0, "+x", True), (350.0, "-x", False)])
def test_falha_de_area_diz_a_situacao_e_o_exigido_em_por_cento(M, lado, com_cunha):
    s, res = calculada((600.0, 0.0, M), sigma_adm=900.0)
    r = calcular(s, res, so_cunha(lado))
    x = r.cunha.pior_area
    f = next(f for f in r.falhas if f.chave == "area_com_cunha")
    assert (f.com_cunha, f.unidade) == (com_cunha, "%")
    assert (f.valor, f.limite) == (x.valor, pytest.approx(200.0 / 3.0))
    assert [b.limite for b in r.cunha.area] == [pytest.approx(200.0 / 3.0)]
    # base levantada em x: comprime 3·(a/2 − e) de a = 2
    assert x.valor_sem == pytest.approx(100.0 * 3.0 * (1.0 - M / 600.0) / 2.0)
    fim = ", com a cunha)." if com_cunha else "(S1)."
    assert texto_da_falha(f).endswith("contra 66,7 % exigidos " + (
        "(S1" + fim if com_cunha else fim))


def test_sem_terra_acima_da_aba():
    with pytest.raises(EntradaInvalida, match=re.escape(
            "Não há terra acima da aba: a cunha não existe.")):
        calcular(*calculada(C1, hf=H), so_cunha("+x"))


def test_resultado_de_outra_sapata_e_recusado():
    with pytest.raises(ValueError, match="não é desta sapata"):
        calcular(calculada(C1, C2)[0], calculada(C1)[1], so_cunha("+x"))
    for outra in (calculada(C1, a=2.5), calculada((901.0,)), calculada(C1, sigma_adm=9e2)):
        with pytest.raises(ValueError, match="não é desta sapata"):
            calcular(calculada(C1)[0], outra[1], so_cunha("+x"))


# --------------------------------------------------------------------------- #
#  Desenho e memorial
# --------------------------------------------------------------------------- #
def test_posicoes_do_corte():
    r = calcular(*calculada(C1), entrada(*brita(0.90), cunha="-x", angulo_da_cunha=45.0))
    x, y = r.cortes
    assert (x.eixo, y.eixo, x.terreno) == ("x", "y", -1.5)
    assert x.sapata[:3] == ((-1.0, 0.0), (1.0, 0.0), (1.0, -0.5))
    assert x.pilar[0] == (-0.4, -0.5) and y.pilar[0] == (-0.9, -0.5)
    assert [n for n, _ in x.camadas] == ["Lastro de concreto magro", "Brita"]
    assert x.camadas[1][1][0] == pytest.approx((-1.5, 0.05))
    assert x.camadas[1][1][2] == pytest.approx((1.5, 0.95))
    assert x.tronco[2] == pytest.approx((1.475, 0.95))
    assert y.tronco[2] == pytest.approx((1.975, 0.95))
    assert [c for p in x.cava for c in p] == pytest.approx(
        [-1.5, -1.5, 1.5, -1.5, 1.5, 0.95, -1.5, 0.95])
    (lado, pontos), = x.cunhas
    assert lado == "-x" and y.cunhas == ()
    assert [c for p in pontos for c in p] == pytest.approx(
        [-1.0, -0.5, -1.0, -1.5, -2.0, -1.5])
    # contornos inteiros, na ordem do desenho
    assert x.pilar == ((-0.4, -0.5), (0.4, -0.5), (0.4, -1.5), (-0.4, -1.5))
    assert [c for p in x.tronco for c in p] == pytest.approx(
        [1.0, 0.0, 1.025, 0.05, 1.475, 0.95, -1.475, 0.95, -1.025, 0.05, -1.0, 0.0])
    assert [c for p in x.camadas[0][1] for c in p] == pytest.approx(
        [-1.5, 0.0, 1.5, 0.0, 1.5, 0.05, -1.5, 0.05])
    # o tronco cabe na cava
    assert all(abs(s) <= 1.5 for s, _ in x.tronco)


def test_topo_da_sapata_inclinada_no_corte():
    s, _ = calculada(C1)
    s.op.geometria_imposta = GeometriaImposta(2.0, 3.0, 0.7, 0.3)
    res = s.dimensionar()
    x, y = calcular(s, res, so_cunha("+x")).cortes
    g = s._geometria_volumes(2.0, 3.0, 0.7, 0.3)
    assert x.sapata[2:4] == ((1.0, -0.3), (g["at"] / 2.0, -0.7))
    assert y.sapata[2:4] == ((1.5, -0.3), (g["bt"] / 2.0, -0.7))
    assert g["at"] < 2.0
    assert x.sapata == ((-1.0, 0.0), (1.0, 0.0), (1.0, -0.3), (g["at"] / 2.0, -0.7),
                        (-g["at"] / 2.0, -0.7), (-1.0, -0.3))


def test_posicoes_so_com_a_cunha():
    x, y = calcular(*calculada(C1), so_cunha("y")).cortes
    assert x.camadas == x.tronco == x.cava == x.cunhas == ()
    assert [lado for lado, _ in y.cunhas] == ["+y", "-y"]
    assert y.cunhas[0][1][0] == (1.5, -0.5) and y.cunhas[1][1][0] == (-1.5, -0.5)


INTERNOS = re.compile(r"[a-z]+_[a-z]{3,}|None|True|False|\binf\b|\bnan\b|[A-Z]{3,}_[A-Z]+")


def test_memorial():
    s, res = calculada(C2, C3)
    ent = entrada(*brita(0.95, sigma=None, compactar_a_cada=0.2), cunha="x",
                  angulo_da_cunha=60.0, contar_cunha=True, natural=130.0,
                  declaracoes_da_cunha=TODAS - {"vala"})
    texto = mel.memorial(calcular(s, res, ent), espessura_minima(s, res, ent))
    linhas = texto.splitlines()
    assert linhas[2] == mel.FAIXA
    assert linhas[4] == "Resultado: NÃO ATENDE."
    for trecho in (
            "a_z = 2,00 + 2·(0,05·0,500 + 0,95·0,500) = 3,000 m",
            "peso das camadas = 24,0·0,05 + 20,0·0,95 = 20,2 kPa",
            "lançada e compactada em 5 vezes", "falta declarar: Sem vala futura",
            "Sem vala futura: não.", "Reaterro compactado: sim.",
            "Escavação acima da base: 18,00 m³.", "ESPESSURA MÍNIMA",
            "σ_adm de Brita: não informada.", "Limite do pico nas camadas: 1,00·σ_adm.",
            "Cunha de solo: Em x, a 60,0° com a horizontal (sem fonte no programa",
            "divisor do peso 1,2", "Decide o menor dos dois.", "Cintra, Aoki e Albiero",
            "recalque, ruptura do conjunto, deslizamento entre camadas"):
        assert trecho in texto, trecho
    assert not re.search(r"\d\.\d", texto)
    assert not INTERNOS.search(texto.replace("a_z", "").replace("σ_adm", ""))
    assert "norma permite" not in texto and "—" not in texto


def test_memorial_usa_a_terceira_casa_quando_duas_nao_bastam():
    s, res = calculada(C1, a=2.125, hf=1.625)
    ent = acrescimo(*brita(0.125, None), natural=100.0)
    minima = espessura_minima(s, res, ent)
    texto = mel.memorial(calcular(s, res, acrescimo(*brita(0.125), folga=0.125,
                                                    cunha="+x", angulo_da_cunha=60.0)),
                         minima)
    for trecho in (
            "Sapata de 2,125 × 3,00 m, base a 1,625 m", "Brita: 0,125 m, 20,0 kN/m³.",
            "Lastro de concreto magro: 0,05 m,", "Topo de Solo natural, z = 0,175 m",
            "a_z = 2,125 + 2·(0,05·0,500 + 0,125·0,500) = 2,300 m",
            "peso das camadas = 24,0·0,05 + 20,0·0,125 = 3,7 kPa",
            "terra em volta = 18,0·1,625·[1 − 2,125·3,00/(2,300·3,175)] = 3,7 kPa",
            "terra que já existia = 18,0·1,625 + 18,0·0,175 = 32,4 kPa",
            "usada 0,125 m: ATENDE.", "Cava de 2,375 × 3,25 m", "altura 1,125 m,"):
        assert trecho in texto, trecho
    r = calcular(s, res, acrescimo(*brita(0.5), folga=0.125))
    assert texto_da_falha(r.falhas[-1]) == (
        "Folga em planta: 0,125 m contra 0,275 m do espalhamento.")
    assert "até 4,25 m de camadas" in texto_da_espessura(
        minima._replace(motivo="arredondada", bruta=0.1))
    assert "Até 4,125 m de camadas" in texto_da_espessura(
        minima._replace(motivo="nenhuma", ate=4.125))


def test_memorial_no_acrescimo():
    s, res = calculada(C1)
    ent = acrescimo(*brita(0.85), natural=80.0)
    texto = mel.memorial(calcular(s, res, ent), espessura_minima(s, res, ent))
    for trecho in (
            ("σ_adm digitadas: só o acréscimo, sem o peso da terra; solo retirado de 18,0 "
            "kN/m³."),
            "terra que já existia = 18,0·1,50 = 27,0 kPa",
            "terra que já existia = 18,0·1,50 + 18,0·0,90 = 43,2 kPa",
            "acréscimo = 110,5 − 43,2 = 67,3 kPa", "limite de 80,0 kPa: ATENDE.",
            "Conferida com 0,60 m: acréscimo de 77,8 kPa contra 80,0 kPa.",
            "no topo do solo natural, sem a terra que já existia:"):
        assert trecho in texto, trecho
    total = mel.memorial(calcular(s, res, entrada(*brita(0.85))))
    assert "σ_adm digitadas: totais, com o peso da terra." in total
    assert "já existia" not in total


def test_memorial_so_cita_o_livro_em_1h_2v():
    s, res = calculada(C1)
    outro = mel.memorial(calcular(s, res, entrada(
        *brita(0.85), espalhamento=mel.ESPALHA_1H_1V)))
    assert "Cintra" not in outro
    assert "Espalhamento: 1H:1V (sem fonte no programa, escolha do engenheiro)." in outro
    cunha = mel.memorial(calcular(s, res, so_cunha("+y")))
    assert "Cintra" not in cunha and "M_x muda" in cunha
    assert "TENSÃO NO TOPO" not in cunha and "sem solicitação" in cunha


def test_memorial_sem_equilibrio_nao_mostra_infinito():
    r = calcular(*calculada((600.0, 0.0, 700.0)), entrada(
        *brita(0.5), cunha="-x", angulo_da_cunha=60.0))
    texto = mel.memorial(r)
    assert "Base comprimida (S1): sem cunha 0,0 %; com cunha 0,0 %; mínimo 66,7 %. " in texto
    assert [f.chave for f in r.falhas].count("area_com_cunha") == 0
    assert "sem equilíbrio" in texto and not re.search(r"\binf\b|sem equilíbrio kPa", texto)


def test_padroes_num_lugar_so_e_no_resultado():
    r = calcular(*calculada(C1), entrada(*brita(0.85)))
    assert r.padroes == mel.PADROES == ("1H:2V", "NÃO VERIFICADO", "", "NENHUMA", None,
                                        False, 1.2, 2.0, True, 1.0)
    sem_divisor = mel.PADROES._replace(divisor_do_peso_da_cunha=1.0)
    s, res = calculada((600.0, 0.0, 420.0), sigma_adm=2000.0)
    f = fator(calcular(s, res, so_cunha("-x"), sem_divisor), "tombamento_x")
    assert f.com > 1.5
    s, res = calculada(C1)
    curta = mel.PADROES._replace(limite_da_espessura=0.4)
    assert espessura_minima(s, res, entrada(*brita(None), natural=110.0), curta
                            ).ate == pytest.approx(0.8)
