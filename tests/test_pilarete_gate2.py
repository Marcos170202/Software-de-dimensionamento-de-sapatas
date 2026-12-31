"""Pilarete: o que o GATE 2 reprovou em robustez, e a normal com γf = 1,0 (D8).

Cada teste segura um defeito medido ou um erro plantado que os outros não viam.
"""
import ast
import itertools
import math
import re
from dataclasses import fields, replace
from pathlib import Path

import pytest

from calc_core.estrutural.dominio import RecusaForaDeDominio, numero, por_extenso
from calc_core.estrutural.pilarete import torcao as tc
from calc_core.estrutural.pilarete.elemento import DadosDoPilarete, verificar_pilarete
from calc_core.estrutural.pilarete.entradas import LIMITES_DE_ENTRADA
from calc_core.estrutural.pilarete.escolha import (
    CAMPOS_DA_ARMADURA,
    CriteriosDaBusca,
    barras_no_contorno,
    escolher_armaduras,
)
from calc_core.estrutural.pilarete.ligacao import (
    COM_EMENDA,
    SEM_EMENDA,
    comprimento_de_traspasse,
)
from calc_core.estrutural.pilarete.secao import SecaoRetangular
from calc_core.estrutural.pilarete.trechos import TOPO
from calc_core.sapata_isolada.materiais import Aco, Concreto
from tests import test_pilarete_elemento_memorial as faixa_a
from tests.test_pilarete_torcao_e_estribos import (
    ARMADURA_1,
    CASO_1,
    COMUNS,
    caso,
    dados,
    exigencia,
    perto,
)

ENTRADA_1 = {**COMUNS, **CASO_1}
FENDILHAMENTO = dict(tipo_de_topo="PLACA_METALICA", F_fend_x_d=100.0,
                     F_fend_y_d=50.0, h_fend=0.40, fonte_fend="modelo")
QUADRADO = dict(h_secao=0.40, b_secao=0.40, ell=0.80, N_d=500.0, M_Sd_x=20.0,
                H_x=0.0)


# --- D1: o grampo entre barras encostadas ------------------------------------

ESTREITO = dict(h_secao=0.16, b_secao=0.40, ell=0.80, N_d=150.0, M_Sd_x=2.0,
                H_x=0.0)


def test_grampo_sem_lugar_e_recusa_na_verificacao():
    with pytest.raises(RecusaForaDeDominio) as erro:
        caso(ESTREITO, dict(em_h=2, em_b=5, phi=25.0, phi_t=8.0, s=100.0,
                            recuo=True))
    assert erro.value.parametro == "barras"
    assert erro.value.valor == 29.0 and "33,0 mm" in erro.value.intervalo


def test_grampo_sem_lugar_e_tentativa_descartada_na_busca():
    escolha = escolher_armaduras({**COMUNS, **ESTREITO})
    assert dict(escolha.eliminacoes)["Lugar para o grampo entre as barras"] == 1


def test_varredura_so_da_resultado_ou_recusa():
    """Lados de 14 a 100 cm, bitolas, cobrimentos, um e dois estribos."""
    recusadas = verificadas = 0
    for h, b, phi, phi_t, c, ramos, (em_h, em_b) in itertools.product(
            (0.14, 0.16, 0.25, 0.40, 1.00), (0.14, 0.16, 0.30, 1.00),
            (10.0, 16.0, 25.0, 40.0), (5.0, 10.0), (25.0, 60.0), (2, 4),
            ((2, 2), (2, 5), (4, 4))):
        if min(h, b) * 500.0 <= c + phi_t + phi / 2.0 + 0.5:
            continue
        entrada = dados(
            dict(h_secao=h, b_secao=b, ell=3.0 * max(h, b), N_d=300.0,
                 M_Sd_x=5.0, H_x=10.0, T_d=1.0), em_h=em_h, em_b=em_b, phi=phi,
            phi_t=phi_t, s=100.0, recuo=False, numero_de_ramos=ramos,
            cobrimento_declarado_mm=c)
        try:
            verificar_pilarete(entrada).memorial()
            verificadas += 1
        except RecusaForaDeDominio:
            recusadas += 1
    assert verificadas > 100 and recusadas > 100


# --- D2: todo campo numérico -------------------------------------------------

ABSURDOS = (0.0, -1.0, 1.0e-300, 1.0e300, 10 ** 400, math.inf, -math.inf,
            math.nan, True, "3")


def test_todo_campo_numerico_tem_limite():
    numericos = {campo.name for campo in fields(DadosDoPilarete)
                 if re.search(r"\b(float|int)\b", str(campo.type))}
    assert numericos == set(LIMITES_DE_ENTRADA)


@pytest.mark.parametrize("campo", LIMITES_DE_ENTRADA)
def test_valor_absurdo_so_da_resultado_ou_recusa(campo):
    base = dados(CASO_1, **ARMADURA_1)
    for valor in ABSURDOS:
        for funcao, entrada in (
                (verificar_pilarete, replace(base, **{campo: valor})),
                (escolher_armaduras, {**ENTRADA_1, campo: valor})):
            if funcao is escolher_armaduras and campo in CAMPOS_DA_ARMADURA:
                continue
            nao_e_numero = isinstance(valor, (bool, str)) or not (
                -1.0e300 < valor < 1.0e300)
            try:
                funcao(entrada)
            except RecusaForaDeDominio as recusa:
                if nao_e_numero:
                    assert recusa.parametro == campo
                assert recusa.intervalo and str(recusa)
            else:
                assert not nao_e_numero, valor


@pytest.mark.parametrize("campo, valor, limite", [
    ("f_yk_longitudinal_MPa", 50.0, "250, 500 ou 600 MPa"),
    ("f_yk_longitudinal_MPa", 400.0, "250, 500 ou 600 MPa"),
    ("f_yk_estribo_MPa", 400.0, "250, 500 ou 600 MPa"),
    ("gamma_c_base", 0.0, "de 1 até 3"), ("gamma_s", 0.0, "de 1 até 3")])
def test_recusa_diz_campo_valor_e_limite(campo, valor, limite):
    for funcao, entrada in (
            (verificar_pilarete,
             replace(dados(CASO_1, **ARMADURA_1), **{campo: valor})),
            (escolher_armaduras, {**ENTRADA_1, campo: valor})):
        with pytest.raises(RecusaForaDeDominio) as erro:
            funcao(entrada)
        assert (erro.value.parametro, erro.value.valor) == (campo, valor)
        assert limite in erro.value.intervalo


def test_duas_barras_no_mesmo_ponto():
    base = dados(CASO_1, **ARMADURA_1)
    with pytest.raises(RecusaForaDeDominio, match="duas barras no mesmo lugar"):
        verificar_pilarete(replace(
            base, barras=(*base.barras, base.barras[0]),
            numero_de_barras=len(base.barras) + 1))


@pytest.mark.parametrize("campo", ["pos_h", "pos_b", "area"])
def test_barra_com_valor_absurdo(campo):
    base = dados(CASO_1, **ARMADURA_1)
    for valor in ABSURDOS:
        barras = (replace(base.barras[0], **{campo: valor}), *base.barras[1:])
        with pytest.raises(RecusaForaDeDominio):
            verificar_pilarete(replace(base, barras=barras))


@pytest.mark.parametrize("campo", [campo.name for campo in fields(CriteriosDaBusca)
                                   if campo.name != "estribo_duplo"])
def test_criterio_da_busca_absurdo(campo):
    for valor in ABSURDOS:
        with pytest.raises(RecusaForaDeDominio):
            CriteriosDaBusca(**{
                campo: valor if campo == "maximo_de_opcoes" else (valor,)})


def test_a_busca_recusa_secao_que_levaria_minutos():
    with pytest.raises(RecusaForaDeDominio, match="digite a armadura"):
        escolher_armaduras({**ENTRADA_1, "h_secao": 2.5, "b_secao": 2.5,
                            "ell": 7.5})


# --- D3, D5, D6, D7 e D10 ----------------------------------------------------

def test_a_busca_ignora_a_area_calculada():
    opcoes = escolher_armaduras(ENTRADA_1).opcoes
    assert opcoes and all(o.dados.A_s_calculada is None for o in opcoes)


@pytest.mark.parametrize("em_h, em_b", [(4, 4), (4, 5), (5, 4)])
def test_direcao_dos_ramos_nao_depende_da_orientacao(em_h, em_b):
    """60 x 50 pedia 2 grampos; o mesmo pilarete girado, nenhum."""
    def grampos(h, b, por_h, por_b):
        r = caso(dict(h_secao=h, b_secao=b, ell=1.80, N_d=1500.0, M_Sd_x=0.0,
                      H_x=0.0, emenda_na_base=SEM_EMENDA),
                 dict(em_h=por_h, em_b=por_b, phi=10.0, phi_t=8.0, s=100.0,
                      numero_de_ramos=4))
        return len(r.grampos), r.ramos.distancia_mm, r.exigencias_nao_atendidas
    assert grampos(0.60, 0.50, em_h, em_b) == grampos(0.50, 0.60, em_b, em_h)


@pytest.mark.parametrize("h, b", [(0.25, 0.40), (0.40, 0.25)])
def test_so_com_torcao_a_soma_alta_usa_a_menor_altura_util(h, b):
    """4 φ 20 com soma 0,673 saía a cada 75 mm, e o aviso dizia 57."""
    entrada = {**COMUNS, "h_secao": h, "b_secao": b, "ell": 1.22,
               "f_ck_MPa": 20.0, "N_d": 484.5, "M_Sd_x": 27.25, "H_x": 0.0,
               "T_d": 12.02, "emenda_na_base": SEM_EMENDA}
    opcoes = escolher_armaduras(entrada).opcoes
    assert opcoes
    assert all(o.resultado.torcao.soma <= 0.67 for o in opcoes)
    com_50 = escolher_armaduras(entrada, CriteriosDaBusca(
        bitolas_das_barras_mm=(20.0,), bitolas_dos_estribos_mm=(6.3,),
        espacamentos_mm=(50.0, 75.0))).opcoes
    assert com_50[0].resultado.torcao.soma > 0.67
    assert com_50[0].dados.s_estribo_mm == 50.0


def _colocados(r, inicio):
    return sum(z >= inicio - 1.0e-9 for e in r.armadura_posicionada.estribos
               for z in e.cotas)


def test_ancoragem_so_conta_estribo_dentro_do_pilarete():
    """ell_b,nec de 60,3 cm em 50 cm de altura contava 6; cabem 5."""
    r = caso(dict(h_secao=0.16, b_secao=0.40, ell=0.50, N_d=300.0, M_Sd_x=2.0,
                  H_x=0.0),
             dict(em_h=2, em_b=3, phi=16.0, phi_t=5.0, s=100.0))
    assert r.ell_b_nec_na_sapata == perto(0.603)
    conta = exigencia(r, TOPO, "Estribos na ancoragem das barras")
    assert conta.adotado == perto(5 * math.pi * 0.25 ** 2, 1.0e-6)


@pytest.mark.parametrize("cobrimento", [50.0, 55.0, 60.0])
@pytest.mark.parametrize("emenda", [COM_EMENDA, SEM_EMENDA])
def test_fendilhamento_so_conta_estribo_colocado(cobrimento, emenda):
    """s 50 em 40 cm: contava 8 e colocava 7 (φ 16, φt 5, estribo duplo)."""
    r = caso(QUADRADO, dict(em_h=4, em_b=4, phi=16.0, phi_t=5.0, s=50.0),
             numero_de_ramos=4, cobrimento_declarado_mm=cobrimento,
             emenda_na_base=emenda, **FENDILHAMENTO)
    colocados = _colocados(r, 0.40)
    for conta in r.fendilhamento.direcoes:
        assert conta.area_existente == perto(
            min(8, colocados) * 2.0 * math.pi * 0.0025 ** 2, 1.0e-6)
    if (cobrimento, emenda) == (50.0, SEM_EMENDA):
        assert colocados == 7


def test_resultado_traz_H_majorado_e_o_memorial_tambem():
    """Menor lado de 18 cm: γn = 1,05."""
    r = caso(dict(h_secao=0.18, b_secao=0.28, ell=0.85, N_d=300.0, M_Sd_x=5.0,
                  H_x=0.0, T_d=2.0),
             dict(em_h=2, em_b=2, phi=12.5, phi_t=6.3, s=100.0), H_y=20.0)
    assert (r.H_x_majorado, r.H_y_majorado) == (0.0, pytest.approx(21.0))
    frase = next(x for x in r.memorial() if "APLICADO aos esforços" in x)
    assert "H_x = 0,00 kN, H_y = 21,00 kN, T = 2,10 kN·m)" in frase


# --- D8: a normal com γf = 1,0 contra N_d (REQ-PILARETE-18, v27.4) -----------

def _com_normal(N_1, **outros):
    base = dict(N_d=500.0, M_Sd_x=60.0, M_Sd_y=10.0, H_x=110.0, N_gamma_f_1=N_1)
    return verificar_pilarete(faixa_a.dados(**{**base, **outros}))


def _aviso(r):
    return [a for a in r.avisos if a.startswith("A normal com γf = 1,0")]


AVISO_1 = ("A normal com γf = 1,0 ({}) é maior que N_d ({}). V_c não foi "
           "aumentado pela compressão. Confira se os dois valores são da mesma "
           "combinação.")
AVISO_2 = ("A normal com γf = 1,0 ({}) passa de N_d/1,4. Só está certo se "
           "alguma ação entrou em N_d com γf menor que 1,4, ou se alguma ação "
           "traciona o pilarete.")


@pytest.mark.parametrize("N_1, V_c, aviso", [
    (None, 55.86, None), (0.0, 55.86, None), (357.0, 72.48, None),
    (400.0, 74.49, AVISO_2.format("400,0 kN")),
    (500.0, 79.14, AVISO_2.format("500,0 kN")),
    (501.0, 55.86, AVISO_1.format("501,0 kN", "500,0 kN")),
    (5000.0, 55.86, AVISO_1.format("5000,0 kN", "500,0 kN"))])
def test_normal_com_gama_f_1(N_1, V_c, aviso):
    r = _com_normal(N_1)
    assert r.elu_cortante.V_c_valor == perto(V_c, 1.0e-4)
    assert r.elu_cortante.V_sw_valor == perto(29.75, 1.0e-4)
    assert r.elu_cortante.atendido is False
    assert _aviso(r) == ([aviso] if aviso else [])
    memorial = "\n".join(r.memorial())
    if aviso:
        assert aviso in memorial
    trocada = (f"N_(gamma_f=1,0) = {numero(N_1, '.1f')} kN é maior que N_d = "
               "500,0 kN: a majoração de V_c pela compressão NÃO foi aplicada."
               if N_1 and N_1 > 500.0 else None)
    assert (trocada is None) or trocada in memorial
    assert ("NÃO foi declarado, portanto" in memorial) is (N_1 is None)


def test_normal_maior_que_N_d_e_igual_ao_campo_vazio_tambem_na_dispensa():
    vazio, maior = (_com_normal(n, H_x=20.0).elu_cortante for n in (None, 5000.0))
    assert replace(maior, N_gamma_f_1=None) == vazio


def test_alivio_do_vento_nao_e_recusado():
    """G 500 com 1,0 e vento −100 com 1,4: N_d 360 e N1 400."""
    r = _com_normal(400.0, N_d=360.0)
    assert r.elu_cortante.majoracao_aplicada is False
    assert _aviso(r) == [AVISO_1.format("400,0 kN", "360,0 kN")]


@pytest.mark.parametrize("ell", [1.00, 0.80])
@pytest.mark.parametrize("compressao", [True, False])
def test_normal_negativa_e_recusa_nas_duas_faixas(ell, compressao):
    with pytest.raises(RecusaForaDeDominio) as erro:
        _com_normal(-357.0, ell=ell,
                    normal_de_compressao_em_todas_as_combinacoes=compressao)
    assert erro.value.parametro == "N_gamma_f_1"
    assert erro.value.sugestao == (
        "Normal com γf = 1,0 negativa (-357,0 kN). Aqui a compressão é "
        "positiva. O programa não verifica pilarete tracionado."
        + (" O valor contraria a declaração de compressão em todas as "
           "combinações." if compressao else ""))


def test_a_comparacao_e_com_os_valores_digitados():
    """γn = 1,15: N_d 400 vira 460. N1 de 430 passa do digitado: não vale."""
    base = faixa_a._dados_com_gamma_n()
    r = verificar_pilarete(replace(base, N_gamma_f_1=430.0))
    assert r.N_d_majorado == pytest.approx(460.0)
    assert r.elu_cortante.N_gamma_f_1 is None
    assert _aviso(r) == [AVISO_1.format("430,0 kN", "400,0 kN")]


def test_o_aviso_da_normal_so_sai_na_faixa_A_com_cortante():
    assert _aviso(_com_normal(5000.0, H_x=0.0)) == []
    assert _aviso(_com_normal(5000.0, ell=0.80)) == []


def test_a_busca_confere_a_normal_uma_vez():
    with pytest.raises(RecusaForaDeDominio) as erro:
        # Com este cobrimento nenhuma armadura chega a ser verificada.
        escolher_armaduras({**ENTRADA_1, "N_gamma_f_1": -1.0,
                            "cobrimento_declarado_mm": 200.0})
    assert erro.value.parametro == "N_gamma_f_1"
    sem, com = (escolher_armaduras({**ENTRADA_1, "N_gamma_f_1": n})
                for n in (None, 5000.0))
    assert [o.dados.barras for o in com.opcoes] == [
        o.dados.barras for o in sem.opcoes]
    assert all(_aviso(o.resultado) for o in com.opcoes)


# --- D9: vírgula decimal e nenhum nome do código no texto --------------------

NOME_INTERNO = re.compile(
    r"\b[a-z]\w*_(?:mm|cm2|MPa|graus)\b|\b[A-Z]{3,}\w*_\w+|\beps_|\bc_nom\b"
    r"|\b(?:None|True|False|tupla)\b|len\(|\barranjo_de_armadura\b"
    r"|\bdimensao_no_\w+|\b(?:numero|theta|alpha)_(?:de|biela|estribo|inter)\w*")
MARCA = re.compile(r"\[(?:rule|deriv|req|pratica)[^\]]*\]")
DECIMAL_COM_PONTO = re.compile(
    r"(?:[=(;] ?|<= |>= |contra |de )\d+\.\d+(?![\d.])(?= ?(?:mm|cm|m\b|kN|MPa|\)|;|°))")


def _textos_do_memorial():
    for esforcos, outros in (
            (CASO_1, FENDILHAMENTO), ({**CASO_1, "ell": 0.80}, {}),
            ({**CASO_1, "T_d": None}, dict(modelo_de_calculo="MODELO_II",
                                           theta_biela_graus=38.5)),
            ({**CASO_1, "emenda_na_base": SEM_EMENDA, "H_x": 0.0},
             dict(N_gamma_f_1=300.0))):
        r = caso(esforcos, ARMADURA_1, **outros)
        yield from r.memorial()
        yield from r.avisos
        yield from (linha.texto for linha in r.verificacoes)


def test_memorial_sem_nome_interno_e_sem_ponto_decimal():
    for texto in _textos_do_memorial():
        limpo = MARCA.sub("", texto)
        assert not NOME_INTERNO.search(limpo), texto
        assert not DECIMAL_COM_PONTO.search(limpo), texto


def test_recusas_sem_nome_interno_no_texto_livre():
    """Lê do código todo texto de intervalo, fonte e sugestão."""
    lidos = 0
    for arquivo in [*Path("calc_core/estrutural/pilarete").glob("*.py"),
                    Path("calc_core/estrutural/materiais_6118.py")]:
        for no in ast.walk(ast.parse(arquivo.read_text(encoding="utf-8"))):
            if not (isinstance(no, ast.keyword)
                    and no.arg in ("intervalo", "fonte", "sugestao")):
                continue
            for parte in ast.walk(no.value):
                if isinstance(parte, ast.Constant) and isinstance(parte.value, str):
                    lidos += 1
                    assert not NOME_INTERNO.search(parte.value), (
                        arquivo.name, parte.lineno, parte.value)
                if (isinstance(parte, ast.FormattedValue)
                        and parte.format_spec is not None):
                    raise AssertionError(
                        f"{arquivo.name}:{parte.lineno}: número sem a vírgula")
    assert lidos > 200


def test_numero_e_rotulo_por_extenso():
    assert numero(0.5) == "0,5" and numero(1234.5, ".2f") == "1234,50"
    assert por_extenso((1.5, None, True, "PLANO_DE_H")) == (
        "(1,5; não informado; sim; plano de h)")


# --- D12: erros plantados que passavam ---------------------------------------

LARGO = dict(em_h=4, em_b=4, phi=16.0, phi_t=10.0, s=75.0)
SEM = {**CASO_1, "emenda_na_base": SEM_EMENDA}


def test_a_soma_e_do_cortante_com_a_torcao():
    """Cada parcela passa sozinha (0,34 e 0,66); juntas, não."""
    r = caso({**SEM, "H_x": 200.0, "T_d": 40.5}, LARGO)
    t = r.torcao
    assert max(t.parcela_do_cortante, t.parcela_da_torcao) < 0.70
    assert t.soma == pytest.approx(200.0 / t.V_Rd2_valor + 40.5 / t.T_Rd2_valor)
    assert t.soma > 1.0 and "Cortante com torção" in r.exigencias_nao_atendidas


def test_torcao_pequena_pede_a_armadura_minima():
    t = caso({**SEM, "T_d": 3.0}, LARGO).torcao
    assert t.A_sl_calculada < 0.5 * t.A_sl_minima
    assert t.A_sl == t.A_sl_minima
    assert sum(t.delta_A_sl) == pytest.approx(t.A_sl_minima)


def test_barras_a_mais_de_35_cm_reprovam_com_torcao():
    esforcos = dict(h_secao=0.50, b_secao=0.50, ell=1.60, N_d=800.0,
                    M_Sd_x=20.0, H_x=0.0, emenda_na_base=SEM_EMENDA)
    armadura = dict(em_h=2, em_b=2, phi=25.0, phi_t=6.3, s=100.0)
    com, sem = (caso({**esforcos, "T_d": T}, armadura) for T in (5.0, 0.0))
    assert com.torcao.maior_distancia_no_contorno == perto(0.3724)
    assert com.exigencias_nao_atendidas == (
        "Distância máxima entre as barras, com torção",)
    assert com.atendido is com.torcao.atendido is False
    assert sem.atendido is True


@pytest.mark.parametrize("N_d, M_que_passa, M_que_nao_passa", [
    (100.0, 40.6, 41.4),     # aço a 10 ‰: sem o limite, iria a 42,1
    (1500.0, 124.0, 128.0),  # concreto a 3,5 ‰: sem o limite, iria a 133,8
])
def test_tensao_media_respeita_as_deformacoes_ultimas(
        N_d, M_que_passa, M_que_nao_passa):
    secao = SecaoRetangular(
        h_secao=0.40, b_secao=0.40, concreto=Concreto(fck=25.0, gamma_c=1.4),
        aco=Aco(fyk=500.0, gamma_s=1.15),
        barras=barras_no_contorno(h_secao=0.40, b_secao=0.40, c1=0.06,
                                  por_face_h=2, por_face_b=2, phi_mm=10.0))
    def tensao(M):
        return tc.tensao_media_no_concreto(secao, N_d=N_d, M_Sd_x=M, M_Sd_y=0.0)
    assert tensao(M_que_passa) is not None
    assert tensao(M_que_nao_passa) is None


@pytest.mark.parametrize("girado", [False, True])
def test_fendilhamento_soma_a_torcao_nas_duas_direcoes(girado):
    """No plano do cortante: cortante e torção. No outro: a torção."""
    esforcos = {**SEM, "H_x": 130.0}
    if girado:
        esforcos.update(H_x=0.0, H_y=130.0, M_Sd_x=0.0, M_Sd_y=60.0)
    r = caso(esforcos, LARGO, **FENDILHAMENTO)
    e = r.exigencias_dos_estribos
    contas = {c.direcao: c for c in r.fendilhamento.direcoes}
    com_cortante, so_torcao = ("b", "h") if girado else ("h", "b")
    assert e.por_ramo > e.A90_por_s > 0.0
    assert contas[com_cortante].area_do_cortante_e_torcao == pytest.approx(
        2.0 * e.por_ramo * 0.40)
    assert contas[so_torcao].area_do_cortante_e_torcao == pytest.approx(
        2.0 * r.torcao.A90_por_s * 0.40)


def test_gamma_n_entra_na_forca_de_fendilhamento():
    r = caso(dict(h_secao=0.18, b_secao=0.28, ell=0.85, N_d=300.0, M_Sd_x=5.0,
                  H_x=0.0),
             dict(em_h=2, em_b=2, phi=12.5, phi_t=6.3, s=100.0), **FENDILHAMENTO)
    assert [c.F_d for c in r.fendilhamento.direcoes] == [
        pytest.approx(105.0), pytest.approx(52.5)]


def test_ancoragem_pede_um_quarto_da_forca_da_barra():
    """φ 16 com CA-50 nos dois aços: 0,25·2,011 = 0,503 cm² (9.4.2.6.1)."""
    r = caso({**ESTREITO, "ell": 0.50},
             dict(em_h=2, em_b=3, phi=16.0, phi_t=5.0, s=100.0))
    conta = exigencia(r, TOPO, "Estribos na ancoragem das barras")
    assert conta.exigido == perto(0.25 * 2.0106, 1.0e-3)


def test_barra_acima_de_32_nao_emenda_por_traspasse():
    """9.5.2, p. 44. O pilarete já para antes, em 9.4.2.6.2; esta é a da emenda."""
    def emenda(phi):
        return comprimento_de_traspasse(
            concreto=Concreto(fck=25.0, gamma_c=1.4),
            aco=Aco(fyk=500.0, gamma_s=1.15), phi_mm=phi, boa_aderencia=True,
            armadura_tracionada_em_alguma_combinacao=False,
            A_s_calculada=1.0e-3, A_s_efetiva=1.0e-3)
    assert emenda(32.0).ell_0 > 0.0
    with pytest.raises(RecusaForaDeDominio) as erro:
        emenda(40.0)
    assert (erro.value.parametro, erro.value.valor) == ("phi_mm", 40.0)
    assert erro.value.intervalo == "<= 32 mm"
