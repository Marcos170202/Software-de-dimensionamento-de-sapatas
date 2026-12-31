"""Pilarete com torção, estribos por trecho e fendilhamento (REQ-PILARETE-22 a 29).

Os números são do a2, que os calculou com programa próprio
(REQ-PILARETE-29): 0,5 % de tolerância, 2 % nas tensões. Aqui não se recalcula
nada: compara-se o que ``verificar_pilarete`` devolve.
"""
import itertools
import math
from dataclasses import replace

import pytest

from calc_core.estrutural.dominio import RecusaForaDeDominio, numero
from calc_core.estrutural.pilarete import fendilhamento as fd
from calc_core.estrutural.pilarete import torcao as tc
from calc_core.estrutural.pilarete.classificacao import classificar_faixa
from calc_core.estrutural.pilarete.cortante import MODELO_I, V_Rd2
from calc_core.estrutural.pilarete.detalhamento import (
    cantos_sem_barra,
    grampos_necessarios,
    recuo_pela_dobra_mm,
)
from calc_core.estrutural.pilarete.elemento import (
    DIGITADAS,
    DO_PROGRAMA,
    DadosDoPilarete,
    verificar_pilarete,
)
from calc_core.estrutural.pilarete.escolha import barras_no_contorno
from calc_core.estrutural.pilarete.ligacao import COM_EMENDA, SEM_EMENDA
from calc_core.estrutural.pilarete.secao import BarraLongitudinal
from calc_core.estrutural.pilarete.trechos import BASE, CORRENTE, TOPO
from calc_core.sapata_isolada.materiais import Aco, Concreto

COMUNS = dict(
    vinculacao="ENGASTADO_BASE_LIVRE_TOPO", secao_constante=True,
    armadura_constante=True, f_ck_MPa=25.0, gamma_c_base=1.4,
    condicoes_desfavoraveis_de_execucao=False, f_yk_longitudinal_MPa=500.0,
    f_yk_estribo_MPa=500.0, gamma_s=1.15, idade_maior_ou_igual_28_dias=True,
    classe_de_agressividade="II", d_agregado_mm=19.0,
    cobrimento_declarado_mm=45.0, M_Sd_y=0.0, H_y=0.0,
    tipo_de_junta="MONOLITICO", boa_aderencia=True,
    armadura_tracionada_em_alguma_combinacao=False,
    modelo_de_calculo=MODELO_I, alpha_estribo_graus=90.0)

CASO_1 = dict(h_secao=0.40, b_secao=0.40, ell=1.30, N_d=500.0, M_Sd_x=60.0,
              H_x=40.0, T_d=15.0)
CASO_2 = {**CASO_1, "M_Sd_x": 120.0, "H_x": 120.0, "T_d": 20.0,
          "emenda_na_base": SEM_EMENDA}
CASO_3 = dict(h_secao=0.30, b_secao=0.30, ell=0.95, N_d=400.0, M_Sd_x=20.0,
              H_x=20.0, T_d=5.0, emenda_na_base=SEM_EMENDA)

ARMADURA_1 = dict(em_h=2, em_b=4, phi=12.5, phi_t=6.3, s=125.0)
ARMADURA_2 = dict(em_h=2, em_b=3, phi=16.0, phi_t=6.3, s=75.0)
ARMADURA_3 = dict(em_h=2, em_b=2, phi=16.0, phi_t=6.3, s=125.0)
OITO_PHI_20 = dict(em_h=3, em_b=3, phi=20.0, phi_t=6.3, s=75.0)


def dados(esforcos, *, em_h, em_b, phi, phi_t, s, recuo=False, **outros):
    """Entrada completa, com a posição das barras tirada do cobrimento.

    ``recuo``: afasta as barras o que a dobra pede, como as do programa.
    """
    entrada = {**COMUNS, **esforcos, **outros}
    c1 = (entrada["cobrimento_declarado_mm"] + phi_t + phi / 2.0
          + (recuo_pela_dobra_mm(phi, phi_t, "CA-50") if recuo else 0.0)) / 1000.0
    barras = barras_no_contorno(
        h_secao=entrada["h_secao"], b_secao=entrada["b_secao"], c1=c1,
        por_face_h=em_h, por_face_b=em_b, phi_mm=phi)
    menor_passo = min(
        (entrada["h_secao"] - 2.0 * c1) / (em_h - 1),
        (entrada["b_secao"] - 2.0 * c1) / (em_b - 1)) * 1000.0
    return DadosDoPilarete(**{
        "phi_longitudinal_mm": phi, "numero_de_barras": len(barras),
        "espacamento_entre_eixos_mm": menor_passo, "barras": barras,
        "phi_t_mm": phi_t, "s_estribo_mm": s, "numero_de_ramos": 2, **entrada})


def caso(esforcos, armadura, **outros):
    return verificar_pilarete(dados(esforcos, **{**armadura, **outros}))


def exigencia(resultado, trecho, nome):
    return next(e for e in resultado.trecho(trecho).exigencias if e.nome == nome)


def perto(valor, tolerancia=0.005):
    return pytest.approx(valor, rel=tolerancia)


RAMO = "Ramo do estribo, cortante mais torção"
MINIMA = "Armadura transversal mínima, estribo externo"
TERCO = "Estribos em cada terço da emenda"
DISTANCIA = "Distância entre os ramos do estribo"


# --- REQ-PILARETE-23, item 6: a área do estribo sai do estribo --------------

def _trinta_por_trinta(**outros):
    """O pilarete do a2: H = 200 kN e estribo de 5,0 mm a cada 12,5 cm."""
    return dados(dict(h_secao=0.30, b_secao=0.30, ell=1.00, N_d=1000.0,
                      M_Sd_x=24.0, H_x=200.0, emenda_na_base=SEM_EMENDA),
                 **{**dict(em_h=2, em_b=2, phi=16.0, phi_t=5.0, s=125.0,
                           M_Sd_y=24.0, N_gamma_f_1=714.0,
                           normal_de_compressao_em_todas_as_combinacoes=True),
                    **outros})


def test_a_area_digitada_nao_vale_mais_que_o_estribo():
    """30 cm²/m com estribo de 3,14 cm²/m saía ATENDIDO, com V_Rd3 = 395,8 kN."""
    with pytest.raises(RecusaForaDeDominio) as erro:
        verificar_pilarete(_trinta_por_trinta(A_sw_por_s=30.0e-4))
    mensagem = str(erro.value)
    assert "A_sw_por_s = 0,003" in mensagem and "3,1416" in mensagem


@pytest.mark.parametrize("digitada", [None, 3.1416e-4, 3.16e-4])
def test_sem_area_digitada_ou_com_a_certa_vale_a_do_estribo(digitada):
    resultado = verificar_pilarete(_trinta_por_trinta(A_sw_por_s=digitada))
    assert resultado.A_sw_por_s == perto(3.1416e-4, 1e-4)
    assert resultado.elu_cortante.V_Rd3_valor == perto(141.5)
    assert resultado.atendido is False


def test_a_guarda_vale_tambem_no_pilarete_baixo():
    with pytest.raises(RecusaForaDeDominio):
        verificar_pilarete(_trinta_por_trinta(ell=0.80, A_sw_por_s=30.0e-4))


def test_numero_de_ramos_entra_na_area():
    dois = verificar_pilarete(_trinta_por_trinta())
    quatro = verificar_pilarete(_trinta_por_trinta(numero_de_ramos=4))
    assert verificar_pilarete(
        _trinta_por_trinta(numero_de_ramos=None)).numero_de_ramos == 2
    assert quatro.A_sw_por_s == pytest.approx(2.0 * dois.A_sw_por_s)


# --- REQ-PILARETE-29, casos 1 a 7 -------------------------------------------

def test_caso_1():
    r = caso(CASO_1, ARMADURA_1)
    t = r.torcao
    assert t.secao.c1 * 100 == perto(5.755)
    assert t.secao.he * 100 == perto(10.00)
    assert t.secao.Ae * 1e4 == perto(811.68)
    assert t.secao.ue * 100 == perto(113.96)
    assert t.T_Rd2_valor == perto(65.224)
    assert t.V_Rd2_valor == perto(594.395)
    assert t.soma == perto(0.2973)
    assert r.elu_cortante.V_c_valor == perto(105.405)
    assert r.exigencias_dos_estribos.A_sw_por_s_do_cortante == 0.0
    assert t.A90_por_s * 1e4 == perto(2.1252)
    minima = exigencia(r, BASE, MINIMA)
    assert minima.exigido == perto(4.1039) and minima.atende
    ramo = exigencia(r, BASE, RAMO)
    assert (ramo.exigido, ramo.adotado) == (perto(2.1252), perto(2.4938))
    assert ramo.atende
    assert t.A_sl_calculada * 1e4 == perto(2.4219)
    assert t.A_sl_minima * 1e4 == perto(1.1692)
    assert sorted({round(b.area * 1e4, 3) for b in t.barras_que_sobram}) == [
        perto(0.8235), perto(1.0254)]
    assert r.elu_normal.indice_A_par_solicitante == perto(0.4852)
    assert r.elu_normal.indice_B_envoltoria_minima == perto(0.1608)
    assert t.sigma_cmd_MPa == perto(4.51, 0.02)
    assert t.tau_Td_MPa == perto(0.924)
    assert t.sigma_1_MPa == perto(4.69, 0.02)
    assert r.traspasse.tracionada and r.traspasse.ell_0t * 100 == perto(94.17)
    terco = exigencia(r, BASE, TERCO)
    assert (terco.adotado, terco.exigido) == (perto(0.623), perto(0.614))
    assert r.atendido is True, r.exigencias_nao_atendidas
    assert r.nome_do_veredito == (
        "ELU de solicitações NORMAIS (NBR 6118:2023, 17.2.1), de FORÇA "
        "CORTANTE (NBR 6118:2023, 17.4.2.1) e de TORÇÃO (NBR 6118:2023, 17.5 "
        "e 17.7): ATENDIDO")


def test_caso_2():
    r = caso(CASO_2, ARMADURA_2)
    t = r.torcao
    assert t.secao.c1 * 100 == perto(5.93)
    assert t.T_Rd2_valor == perto(63.632)
    assert t.soma == perto(0.5172)
    assert r.elu_cortante.V_c_valor == perto(104.866)
    assert r.exigencias_dos_estribos.A_sw_por_s_do_cortante * 1e4 == perto(1.1352)
    assert t.A90_por_s * 1e4 == perto(2.9046)
    ramo = exigencia(r, CORRENTE, RAMO)
    assert (ramo.exigido, ramo.adotado) == (perto(3.472), perto(4.156))
    assert t.A_sl * 1e4 == perto(3.2694)
    assert r.elu_normal.indice_A_par_solicitante == perto(0.9130)
    assert t.sigma_1_MPa == perto(9.30, 0.02)
    assert t.f_cd2_MPa == perto(9.643)
    assert t.situacao_da_compressao == tc.COMPRESSAO_ATENDE
    assert len(r.grampos) == 1
    assert r.traspasse is None
    # v27.1: V_Sd = 120 passa de 0,20·V_Rd2 = 118,27 kN, e o limite cai.
    assert 0.20 * t.V_Rd2_valor == perto(118.27)
    distancia = exigencia(r, CORRENTE, DISTANCIA)
    assert (distancia.adotado, distancia.exigido) == (perto(303.7), perto(204.4))
    assert r.exigencias_nao_atendidas == (DISTANCIA,) and r.atendido is False


@pytest.mark.parametrize("s, adotado, atende", [
    (75.0, 4.156, True), (100.0, 3.117, False)])
def test_caso_2_A_logo_abaixo_do_limite(s, adotado, atende):
    r = caso(CASO_2, {**ARMADURA_2, "s": s}, H_x=115.0)
    assert r.torcao.soma == perto(0.5088)
    assert r.exigencias_dos_estribos.A_sw_por_s_do_cortante * 1e4 == perto(0.7601)
    assert exigencia(r, CORRENTE, DISTANCIA).exigido == perto(340.7)
    ramo = exigencia(r, CORRENTE, RAMO)
    assert (ramo.exigido, ramo.adotado) == (perto(3.285), perto(adotado))
    assert r.atendido is atende


def test_caso_2_B_quatro_ramos_pedem_quatro_barras():
    r = caso(CASO_2, ARMADURA_2, numero_de_ramos=4)
    assert "Quatro ramos pedem quatro barras na face" in r.exigencias_nao_atendidas
    assert r.ramos.barras_na_face == 3 and r.ramos.interno is None
    assert "há 3: NÃO ATENDE" in " ".join(r.memorial())


@pytest.mark.parametrize("numero", [1, 3, 5, 6])
def test_so_existem_dois_ou_quatro_ramos(numero):
    with pytest.raises(RecusaForaDeDominio) as erro:
        caso(CASO_2, ARMADURA_2, numero_de_ramos=numero)
    assert "numero_de_ramos" in str(erro.value)


@pytest.mark.parametrize("s, adotado", [(100.0, 3.117), (125.0, 2.494)])
def test_caso_2_a_torcao_pede_a_area_em_CADA_ramo(s, adotado):
    """Contando A90 com dois ramos, c/12,5 passaria (2,494 contra 2,020)."""
    r = caso(CASO_2, {**ARMADURA_2, "s": s})
    ramo = exigencia(r, CORRENTE, RAMO)
    assert ramo.adotado == perto(adotado) and ramo.atende is False
    assert RAMO in r.exigencias_nao_atendidas and r.atendido is False


def test_caso_3():
    r = caso(CASO_3, ARMADURA_3)
    t = r.torcao
    assert t.secao.he * 100 == perto(7.50)
    assert t.secao.Ae * 1e4 == perto(329.06)
    assert t.secao.ue * 100 == perto(72.56)
    assert t.T_Rd2_valor == perto(19.832)
    assert t.A90_por_s * 1e4 == perto(1.7474)
    assert t.A_sl * 1e4 == perto(1.2679)
    assert t.soma == perto(0.3160)
    assert r.elu_normal.indice_A_par_solicitante == perto(0.2951)


@pytest.mark.parametrize("theta, T_Rd2, A90, A_sl", [
    (30.0, 55.107, 1.2577, 4.2470), (45.0, 63.632, 2.1784, 2.4520)])
def test_caso_4_o_angulo_do_modelo_II_vale_na_torcao(theta, T_Rd2, A90, A_sl):
    t = caso(CASO_2, ARMADURA_2, T_d=15.0, modelo_de_calculo="MODELO_II",
             theta_biela_graus=theta).torcao
    assert t.T_Rd2_valor == perto(T_Rd2)
    assert t.A90_por_s * 1e4 == perto(A90)
    assert t.A_sl * 1e4 == perto(A_sl)


@pytest.mark.parametrize("modelo", [
    {}, {"modelo_de_calculo": "MODELO_II", "theta_biela_graus": 30.0}])
def test_caso_4_com_H_120_nao_atende_pela_distancia_entre_ramos(modelo):
    r = caso(CASO_2, ARMADURA_2, T_d=15.0, **modelo)
    assert DISTANCIA in r.exigencias_nao_atendidas


@pytest.mark.parametrize("h, b, c1, segunda, he, T_Rd2", [
    (0.40, 0.60, 0.0600, False, 12.00, 129.60),
    (0.40, 0.60, 0.0600, True, 12.00, 129.60),
    (0.50, 0.70, 0.0593, False, 11.86, 211.33),
    (0.50, 0.70, 0.0593, True, 14.58, 230.00)])
def test_caso_5_espessura_equivalente(h, b, c1, segunda, he, T_Rd2):
    s = tc.secao_equivalente(h_secao=h, b_secao=b, c1=c1,
                             segunda_tentativa=segunda)
    assert s.he * 100 == perto(he)
    assert tc.T_Rd2(f_ck_MPa=25.0, f_cd_MPa=25.0 / 1.4, Ae=s.Ae, he=s.he,
                    theta_biela_graus=45.0) == perto(T_Rd2)


@pytest.mark.parametrize("T_d, he", [(150.0, 11.86), (220.0, 14.58)])
def test_caso_5_a_espessura_so_sobe_quando_a_biela_nao_passa(T_d, he):
    r = caso(dict(h_secao=0.70, b_secao=0.50, ell=2.20, N_d=1000.0, M_Sd_x=50.0,
                  H_x=0.0, T_d=T_d, emenda_na_base=SEM_EMENDA),
             {**ARMADURA_2, "em_h": 4})
    assert r.torcao.secao.he * 100 == perto(he)
    assert r.torcao.atende_biela is True


@pytest.mark.parametrize("N_d, sigma_1, situacao", [
    (1700.0, 8.69, tc.COMPRESSAO_ATENDE),
    (2300.0, 11.46, tc.COMPRESSAO_DECISAO_DO_ENGENHEIRO)])
def test_caso_6_compressao_com_torcao(N_d, sigma_1, situacao):
    r = caso({**CASO_1, "emenda_na_base": SEM_EMENDA}, OITO_PHI_20,
             N_d=N_d, M_Sd_x=30.0)
    t = r.torcao
    assert t.sigma_1_MPa == perto(sigma_1, 0.02)
    assert t.situacao_da_compressao == situacao
    assert (t.f_cd2_MPa, t.f_cd1_MPa) == (perto(9.643), perto(13.661))
    assert t.atende_compressao is (situacao == tc.COMPRESSAO_ATENDE)


def test_a_faixa_do_meio_so_passa_com_motivo_escrito():
    def com(motivo):
        return caso({**CASO_1, "emenda_na_base": SEM_EMENDA}, OITO_PHI_20,
                    N_d=2300.0, M_Sd_x=30.0, aceite_compressao_com_torcao=motivo)
    assert com("").atendido is False and com("   ").atendido is False
    aceito = com("torção de ação breve")
    assert aceito.atendido is True, aceito.exigencias_nao_atendidas
    memorial = " ".join(aceito.memorial())
    assert "torção de ação breve" in memorial
    assert "9,643" in memorial and "13,661" in memorial


FENDILHAMENTO = dict(tipo_de_topo=fd.TOPO_PLACA_METALICA, F_fend_x_d=100.0,
                     F_fend_y_d=0.0, h_fend=0.40, fonte_fend="teste")


@pytest.mark.parametrize("s, existente, atende", [
    (100.0, 4.021, False), (75.0, 5.027, True)])
def test_caso_7_fendilhamento(s, existente, atende):
    # Só o topo muda: a base fica no espaçamento que passa nos dois casos.
    r = caso(CASO_1, {**ARMADURA_1, "phi_t": 8.0, "s": 75.0},
             s_estribo_topo_mm=s, **FENDILHAMENTO)
    na_direcao_de_h = r.fendilhamento.direcoes[0]
    assert na_direcao_de_h.F_d == 100.0
    assert na_direcao_de_h.area_do_fendilhamento * 1e4 == perto(2.300)
    assert na_direcao_de_h.area_do_cortante_e_torcao * 1e4 == perto(1.742)
    assert na_direcao_de_h.area_exigida * 1e4 == perto(4.042)
    assert na_direcao_de_h.area_existente * 1e4 == perto(existente)
    assert r.fendilhamento.atendido is atende
    assert r.atendido is atende
    memorial = " ".join(r.memorial())
    assert "Fonte: teste. A NBR 6118 não traz esses valores." in memorial
    assert "chumbadores" in memorial


@pytest.mark.parametrize("falta, vazio, nome", [
    ("F_fend_x_d", None, "a força na direção de h"),
    ("F_fend_y_d", None, "a força na direção de b"),
    ("h_fend", None, "a altura do trecho"),
    ("fonte_fend", None, "a fonte"), ("fonte_fend", "  ", "a fonte")])
def test_fendilhamento_sem_um_dado_nao_muda_o_resto(falta, vazio, nome):
    sem = caso(CASO_1, ARMADURA_1)
    r = caso(CASO_1, ARMADURA_1, **{**FENDILHAMENTO, falta: vazio})
    assert nome in r.fendilhamento.motivo and "_" not in r.fendilhamento.motivo
    assert r.fendilhamento.situacao == fd.FENDILHAMENTO_NAO_VERIFICADO
    assert r.fendilhamento.direcoes == ()
    assert r.atendido is sem.atendido is True
    assert r.trechos == sem.trechos
    assert any("endilhamento" in item for item in r.nao_verificados)


@pytest.mark.parametrize("campo, valor", [
    ("h_fend", 1.31), ("F_fend_x_d", -1.0), ("F_fend_y_d", -1.0)])
@pytest.mark.parametrize("fonte", ["teste", None])
def test_fendilhamento_impossivel_e_recusado(campo, valor, fonte):
    with pytest.raises(RecusaForaDeDominio) as erro:
        caso(CASO_1, ARMADURA_1,
             **{**FENDILHAMENTO, "fonte_fend": fonte, campo: valor})
    assert campo in str(erro.value)


def test_pilar_da_mesma_secao_nao_tem_fendilhamento():
    r = caso(CASO_1, ARMADURA_1, tipo_de_topo=fd.TOPO_PILAR_MESMA_SECAO)
    assert r.fendilhamento.situacao == fd.FENDILHAMENTO_NAO_SE_APLICA


# --- Memorial do projetista, pilar 140 x 140 --------------------------------

def test_memorial_do_projetista_pilar_140_x_140():
    """Só as funções de torção e de biela, com he = 35 cm imposto.

    Conta feita fora deste programa. O memorial usa he = A/u; a v27 começa em
    2·c1 e só sobe para A/u quando a biela não passa. Valores arredondados na
    última casa que o memorial mostra; 1 tf = 10 kN.
    """
    concreto, aco = Concreto(fck=25.0, gamma_c=1.4), Aco(fyk=500.0, gamma_s=1.15)
    T_Sd, V_Sd = 1.4 * 576.376, 1.4 * 81.44
    he, Ae, ue = 0.35, 1.1025, 4.20
    T_Rd2 = tc.T_Rd2(f_ck_MPa=25.0, f_cd_MPa=concreto.fcd, Ae=Ae, he=he,
                     theta_biela_graus=45.0)
    V_Rd2_valor = V_Rd2(
        modelo_de_calculo=MODELO_I, f_ck_MPa=25.0, f_cd_MPa=concreto.fcd,
        b_w_no_plano_do_cortante=1.40, d_util_no_plano_do_cortante=1.40 - 0.0455,
        alpha_estribo_graus=90.0, theta_biela_graus=None)
    assert T_Sd / 10 == pytest.approx(80.69, abs=0.01)
    assert V_Sd / 10 == pytest.approx(11.40, abs=0.01)
    assert T_Rd2 / 10 == pytest.approx(310.08, abs=0.01)
    assert V_Rd2_valor / 10 == pytest.approx(822.86, abs=0.01)
    assert 100 * (V_Sd / V_Rd2_valor + T_Sd / T_Rd2) == pytest.approx(27.41, abs=0.01)

    A_sl = tc.A_sl_de_T_Rd4(T_Sd=T_Sd, Ae=Ae, ue=ue, f_ywd_MPa=aco.fyd,
                            theta_biela_graus=45.0)
    A90 = tc.A90_por_s(T_Sd=T_Sd, Ae=Ae, f_ywd_MPa=aco.fyd, theta_biela_graus=45.0)
    taxa = tc.taxa_minima(concreto=concreto, f_ywk_MPa=500.0)
    assert A_sl / ue * 1e4 == pytest.approx(8.42, abs=0.01)
    assert A90 * 1e4 == pytest.approx(8.42, abs=0.01)
    assert taxa * 100 == pytest.approx(0.1026, abs=0.0001)
    assert taxa * he * ue * 1e4 == pytest.approx(15.08, abs=0.01)
    # O mínimo de 7,18 cm²/m do memorial é de UM ramo: b_w/2 = 70 cm.
    assert taxa * 1.40 / 2 * 1e4 == pytest.approx(7.18, abs=0.01)


def test_a_geometria_do_memorial_e_a_do_segundo_ramo():
    s = tc.secao_equivalente(h_secao=1.40, b_secao=1.40, c1=0.0455,
                             segunda_tentativa=True)
    assert (s.he, s.Ae, s.ue) == (pytest.approx(0.35), pytest.approx(1.1025),
                                  pytest.approx(4.20))


# --- Propriedades de REQ-PILARETE-29 ----------------------------------------

def _numeros(r):
    v = r.elu_cortante
    return (r.elu_normal.indice_A_par_solicitante,
            r.elu_normal.indice_B_envoltoria_minima, v.V_Rd2_valor, v.V_c_valor,
            v.V_Rd3_valor, r.traspasse.ell_0, r.atendido)


def test_torcao_zero_da_os_mesmos_numeros_que_sem_torcao():
    armadura = {**ARMADURA_1, "s": 75.0}
    sem = caso(CASO_1, armadura, T_d=None)
    zero = caso(CASO_1, armadura, T_d=0.0)
    assert _numeros(sem) == _numeros(zero)
    assert sem.torcao is None and zero.torcao is None
    assert "Torção não informada: não verificada." in sem.memorial()
    assert "Torção informada igual a zero." in zero.memorial()
    assert sem.situacao_da_torcao == tc.TORCAO_NAO_INFORMADA
    assert zero.situacao_da_torcao == tc.TORCAO_ZERO


@pytest.mark.parametrize("esforcos, armadura", [
    (CASO_1, ARMADURA_1), (CASO_2, ARMADURA_2),
    ({**CASO_2, "H_x": 0.0}, ARMADURA_2),
    (CASO_1, {**ARMADURA_1, "numero_de_ramos": 4, "s": 75.0})])
def test_girar_90_graus_troca_x_por_y_e_nada_mais(esforcos, armadura):
    um = caso(esforcos, armadura)
    outro = caso({**esforcos, "M_Sd_x": 0.0, "H_x": 0.0},
                 {**armadura, "em_h": armadura["em_b"], "em_b": armadura["em_h"]},
                 M_Sd_y=esforcos["M_Sd_x"], H_y=esforcos["H_x"])
    for campo in ("soma", "A90_por_s", "A_sl", "tau_Td_MPa"):
        assert getattr(outro.torcao, campo) == pytest.approx(
            getattr(um.torcao, campo), rel=1e-9)
    assert outro.torcao.sigma_1_MPa == pytest.approx(um.torcao.sigma_1_MPa, rel=1e-3)
    assert outro.elu_normal.indice_A_par_solicitante == pytest.approx(
        um.elu_normal.indice_A_par_solicitante, rel=1e-6)

    def folhas(r):
        return [(t.nome, e.nome, round(e.exigido, 6), round(e.adotado, 6))
                for t in r.trechos for e in t.exigencias]
    assert folhas(outro) == folhas(um)
    assert outro.atendido is um.atendido


def test_o_sinal_da_torcao_nao_importa():
    um, outro = caso(CASO_2, ARMADURA_2), caso(CASO_2, ARMADURA_2, T_d=-20.0)
    assert outro.torcao.soma == um.torcao.soma
    assert outro.torcao.A_sl == um.torcao.A_sl
    assert outro.trechos == um.trechos and outro.atendido is um.atendido


def test_torcao_em_pilarete_baixo_nao_tem_conta():
    """2,99 vezes o lado: a flexocompressão sai, a torção não, e o texto diz."""
    r = caso({**CASO_1, "ell": 2.99 * 0.40, "emenda_na_base": SEM_EMENDA},
             ARMADURA_1)
    assert r.torcao is None and r.situacao_da_torcao == tc.TORCAO_RECUSADA
    memorial = " ".join(r.memorial())
    assert "15" in memorial and "SEM a armadura que a torção pediria" in memorial
    with pytest.raises(RecusaForaDeDominio):
        tc.recusar_torcao_na_faixa_B(r.classificacao, 15.0)


def test_gamma_n_multiplica_a_torcao():
    """Menor lado de 18 cm: gamma_n = 1,05 (13.2.3)."""
    r = caso(dict(h_secao=0.24, b_secao=0.18, ell=0.80, N_d=150.0, M_Sd_x=3.0,
                  H_x=2.0, T_d=0.5, emenda_na_base=SEM_EMENDA),
             dict(em_h=2, em_b=2, phi=10.0, phi_t=5.0, s=75.0),
             d_agregado_mm=9.5)
    assert r.gamma_n == pytest.approx(1.05)
    assert r.T_d_majorado == pytest.approx(0.525)
    assert r.torcao.T_Sd == pytest.approx(0.525)


# --- REQ-PILARETE-25: trechos, emenda e grampos ------------------------------

@pytest.mark.parametrize("phi", [20.0, 25.0])
def test_emenda_maior_que_o_pilarete_nao_atende(phi):
    r = caso(CASO_1, dict(em_h=2, em_b=2, phi=phi, phi_t=8.0, s=75.0))
    assert r.traspasse.ell_0 > r.ell and r.cabe_a_emenda is False
    assert "Emenda na altura do pilarete" in r.exigencias_nao_atendidas
    memorial = " ".join(r.memorial())
    assert numero(r.traspasse.ell_0 * 100, ".1f") in memorial and "130,0" in memorial


@pytest.mark.parametrize("emenda", [COM_EMENDA, SEM_EMENDA])
def test_os_trechos_cobrem_a_altura_sem_buraco(emenda):
    r = caso(CASO_1, ARMADURA_1, emenda_na_base=emenda)
    partes = [t for t in r.trechos if t.comprimento > 0.0]
    assert partes[0].z_inicio == 0.0
    assert partes[-1].z_fim == pytest.approx(r.ell)
    for antes, depois in itertools.pairwise(partes):
        assert antes.z_fim == pytest.approx(depois.z_inicio)


def test_cada_trecho_tem_o_seu_espacamento_e_o_que_manda_nele():
    r = caso(CASO_1, ARMADURA_1, s_estribo_base_mm=100.0, s_estribo_topo_mm=75.0)
    assert r.trecho(BASE).s_mm == 100.0 and r.trecho(TOPO).s_mm == 75.0
    for trecho in r.trechos:
        assert trecho.governante.razao == max(e.razao for e in trecho.exigencias)


def test_estribo_a_4_phi_dentro_da_sapata_so_na_emenda_comprimida():
    comprimida = caso(CASO_1, {**ARMADURA_1, "s": 75.0}, T_d=None)
    tracionada = caso(CASO_1, ARMADURA_1)
    assert (comprimida.armadura_posicionada.estribos[0].cota_dentro_da_sapata
            == pytest.approx(-4 * 0.0125))
    assert (tracionada.armadura_posicionada.estribos[0].cota_dentro_da_sapata
            is None)


# --- Posições: o desenho 3D e a lista de aço --------------------------------

ARRANJOS = [
    (CASO_1, ARMADURA_1, {}), (CASO_2, ARMADURA_2, {}),
    (CASO_1, dict(em_h=4, em_b=4, phi=10.0, phi_t=6.3, s=100.0), {}),
    (CASO_1, dict(em_h=2, em_b=3, phi=16.0, phi_t=6.3, s=100.0), {}),
    (CASO_1, dict(em_h=3, em_b=2, phi=16.0, phi_t=10.0, s=100.0), {"T_d": None}),
    ({**CASO_1, "h_secao": 0.60, "ell": 1.90},
     dict(em_h=4, em_b=3, phi=16.0, phi_t=10.0, s=100.0), {}),
    (CASO_3, dict(em_h=2, em_b=2, phi=20.0, phi_t=5.0, s=100.0), {}),
    (CASO_1, dict(em_h=2, em_b=7, phi=10.0, phi_t=6.3, s=100.0),
     {"numero_de_ramos": 4}),
    (CASO_2, dict(em_h=2, em_b=4, phi=20.0, phi_t=10.0, s=100.0),
     {"numero_de_ramos": 4}),
    ({**CASO_1, "h_secao": 0.60, "ell": 1.90, "H_x": 0.0},
     dict(em_h=5, em_b=4, phi=12.5, phi_t=8.0, s=100.0),
     {"numero_de_ramos": 4, "H_y": 50.0}),
]


def _distancia_ao_segmento(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    t = ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy)
    t = max(0.0, min(1.0, t))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def _folga_na_curva(contorno, e, barra):
    """Da barra à face interna da dobra, no canto mais próximo [mm]."""
    raio_do_eixo = e.raio_de_dobra_mm + e.phi_t_mm / 2.0
    folgas = [math.inf]
    for (h, b), (oposto_h, oposto_b) in zip(contorno, (*contorno[2:], *contorno[:2])):
        sh, sb = math.copysign(1, oposto_h - h), math.copysign(1, oposto_b - b)
        # Coordenadas a partir do centro da curva, para fora positivas.
        x = raio_do_eixo - sh * (barra.pos_h - h) * 1e3
        y = raio_do_eixo - sb * (barra.pos_b - b) * 1e3
        if x > 0.0 and y > 0.0 and x < raio_do_eixo and y < raio_do_eixo:
            folgas.append(e.raio_de_dobra_mm - math.hypot(x, y) - barra.phi_mm / 2)
    return min(folgas)


@pytest.mark.parametrize("esforcos, armadura, outros", ARRANJOS)
def test_nenhuma_barra_nem_estribo_ocupa_o_mesmo_lugar(esforcos, armadura, outros):
    """Folga >= 0 (menos 0,01 mm de arredondamento) entre as peças.

    As barras com o recuo da dobra; as curvas entram pelo canto do estribo.
    """
    posicionada = caso(esforcos, armadura, recuo=True, **outros).armadura_posicionada
    for a, b in itertools.combinations(posicionada.barras, 2):
        if min(a.z_fim, b.z_fim) > max(a.z_inicio, b.z_inicio):
            folga = math.hypot(a.pos_h - b.pos_h, a.pos_b - b.pos_b) * 1e3 - a.phi_mm
            assert folga >= -0.01, (a, b)
    for e in posicionada.estribos:
        fechados = [e, *([e.interno] if e.interno else [])]
        segmentos = []
        for f in fechados:
            segmentos += [(f.contorno[i], f.contorno[(i + 1) % 4])
                          for i in range(4)]
            segmentos += list(f.pontas)
        for grampo in e.grampos:
            segmentos += [grampo.eixo, *grampo.pontas]
        for barra in posicionada.barras:
            if barra.z_fim <= e.z_inicio + 1e-6 or barra.z_inicio >= e.z_fim - 1e-6:
                continue
            for a, b in segmentos:
                folga = (_distancia_ao_segmento((barra.pos_h, barra.pos_b), a, b)
                         * 1e3 - (barra.phi_mm + e.phi_t_mm) / 2.0)
                assert folga >= -0.01, (e.trecho, barra, a, b)
            for f in fechados:
                assert _folga_na_curva(f.contorno, e, barra) >= -0.01, (
                    e.trecho, barra)


@pytest.mark.parametrize("esforcos, armadura, outros", ARRANJOS)
def test_estribos_cabem_no_cobrimento_e_nas_cotas(esforcos, armadura, outros):
    """Cobrimento em toda a volta, sem vão maior que s, e sem encavalar."""
    r = caso(esforcos, armadura, recuo=True, **outros)
    limite = 0.045 - 1e-9
    for e in r.armadura_posicionada.estribos:
        meio = e.phi_t_mm / 2000.0
        for eixo, lado in ((0, "h_secao"), (1, "b_secao")):
            cotas = [ponto[eixo] for ponto in e.contorno]
            # REQ-PILARETE-30, 2: dá exatamente o cobrimento declarado.
            assert min(cotas) - meio == pytest.approx(0.045)
            assert max(cotas) + meio <= esforcos[lado] - limite
        assert e.gancho_graus == 135.0
        assert e.ponta_do_gancho_mm >= max(50.0, 5.0 * e.phi_t_mm)
    cotas = [z for e in r.armadura_posicionada.estribos for z in e.cotas]
    assert cotas == sorted(cotas) and cotas[-1] <= r.ell - limite
    maior_s = max(t.s_mm for t in r.trechos if t.comprimento > 0.0) / 1000.0
    vaos = [b - a for a, b in itertools.pairwise(cotas)]
    assert max(vaos) <= maior_s + 1e-9 and cotas[0] <= maior_s
    # Os dois estribos do duplo e os grampos das duas direções, empilhados.
    assert min(vaos) * 1e3 >= 4.0 * armadura["phi_t"] - 1e-6


def test_estribo_duplo_posicionado_e_contado_na_massa():
    """4 barras na face: o interno abraça as duas do meio, em cima do externo."""
    armadura = {**ARMADURA_1, "s": 75.0}
    simples = caso(CASO_2, armadura, recuo=True)
    duplo = caso(CASO_2, armadura, recuo=True, numero_de_ramos=4)
    e = duplo.armadura_posicionada.estribos[0]
    assert simples.armadura_posicionada.estribos[0].interno is None
    assert e.interno_acima_do_externo_m == pytest.approx(0.0063)
    c1 = duplo.torcao.secao.c1
    passo = (0.40 - 2.0 * c1) / 3.0
    fora = (0.0125 + 0.0063) / 2 + recuo_pela_dobra_mm(12.5, 6.3, "CA-50") / 1e3
    lados_b = sorted({round(b, 9) for _, b in e.interno.contorno})
    assert lados_b == [pytest.approx(c1 + passo - fora),
                       pytest.approx(c1 + 2 * passo + fora)]
    # Do externo ao interno, um passo; entre os do interno, passo + 2·fora.
    assert duplo.ramos.distancia_mm == pytest.approx((passo + 2 * fora) * 1e3)
    assert DISTANCIA in simples.exigencias_nao_atendidas
    assert DISTANCIA not in duplo.exigencias_nao_atendidas
    assert duplo.A_sw_por_s == pytest.approx(2.0 * simples.A_sw_por_s)
    assert (duplo.armadura_posicionada.massa_transversal_kg
            > 1.5 * simples.armadura_posicionada.massa_transversal_kg)
    # Na torção só o externo conta: a exigência de A90 não muda.
    assert duplo.torcao.A90_por_s == simples.torcao.A90_por_s
    topo = duplo.armadura_posicionada.estribos[-1]
    assert (topo.cotas[-1] + topo.interno_acima_do_externo_m + 0.0063 / 2
            <= 1.30 - 0.045 + 1e-9)


def test_barra_no_canto_do_interno_nao_pede_grampo():
    """φt 5: as duas barras do meio ficam a mais de 20·φt do canto do externo."""
    armadura = dict(em_h=2, em_b=4, phi=12.5, phi_t=5.0, s=75.0)
    assert len(caso(CASO_1, armadura).grampos) == 2
    assert caso(CASO_1, armadura, numero_de_ramos=4).grampos == ()


def test_na_emenda_o_interno_abre_para_abracar_as_esperas():
    r = caso(CASO_1, {**ARMADURA_1, "s": 75.0}, recuo=True, numero_de_ramos=4)
    base, resto = (r.armadura_posicionada.estribos[k].interno for k in (0, -1))
    largura = [max(b for _, b in f.contorno) - min(b for _, b in f.contorno)
               for f in (base, resto)]
    assert largura[0] - largura[1] == pytest.approx(2 * 0.0125)
    assert exigencia(r, BASE, DISTANCIA).adotado == pytest.approx(
        r.ramos.distancia_na_emenda_mm)


# --- REQ-PILARETE-30: recuo da barra pela dobra --------------------------------

@pytest.mark.parametrize("phi, phi_t, recuo", [
    (10.0, 6.3, 1.30), (10.0, 5.0, 0.73), (12.5, 6.3, 0.94), (16.0, 6.3, 0.42),
    (16.0, 8.0, 1.17), (10.0, 10.0, 2.93), (16.0, 5.0, 0.0)])
def test_recuo_pela_dobra(phi, phi_t, recuo):
    assert recuo_pela_dobra_mm(phi, phi_t, "CA-50") == pytest.approx(recuo, abs=0.006)


def test_barra_digitada_fica_no_lugar_e_avisa():
    armadura = dict(em_h=2, em_b=2, phi=10.0, phi_t=6.3, s=75.0)
    digitada = caso(CASO_3, armadura)
    assert digitada.torcao.secao.c1 == pytest.approx(0.0563)
    assert ("Com a dobra do estribo, o cobrimento fica 1,3 mm menor que o "
            "declarado.") in digitada.avisos
    assert not any("dobra" in a for a in caso(CASO_3, armadura, recuo=True).avisos)
    assert digitada.exigencias_nao_atendidas == caso(
        CASO_3, armadura, recuo=True).exigencias_nao_atendidas


def test_origem_das_posicoes():
    frase = ("Posições das barras escolhidas pelo programa a partir do cobrimento "
             "declarado. Execute conforme as cotas do desenho.")
    padrao = caso(CASO_1, ARMADURA_1)
    assert padrao.origem_das_posicoes == DIGITADAS
    assert frase not in padrao.memorial()
    assert frase in caso(CASO_1, ARMADURA_1,
                         origem_das_posicoes=DO_PROGRAMA).memorial()
    with pytest.raises(RecusaForaDeDominio):
        caso(CASO_1, ARMADURA_1, origem_das_posicoes="OUTRA")


# --- A tabela de verificações -------------------------------------------------

@pytest.mark.parametrize("esforcos, armadura, outros", [
    (CASO_1, ARMADURA_1, {}), (CASO_2, ARMADURA_2, {"numero_de_ramos": 4}),
    (CASO_1, dict(em_h=2, em_b=2, phi=25.0, phi_t=5.0, s=200.0), {}),
    ({**CASO_1, "ell": 0.80}, ARMADURA_1, {})])
def test_as_linhas_sao_o_veredito(esforcos, armadura, outros):
    """Os números de cada linha dão a mesma resposta que o ``atende`` dela."""
    r = caso(esforcos, armadura, **outros)
    reprovadas = tuple(dict.fromkeys(v.nome for v in r.verificacoes if not v.atende))
    assert reprovadas == r.exigencias_nao_atendidas
    assert r.atendido is (reprovadas == ())
    assert [v.atende for v in r.verificacoes] == sorted(
        v.atende for v in r.verificacoes)
    for v in r.verificacoes:
        assert v.item and v.trecho in (None, BASE, CORRENTE, TOPO)
        if v.limite_e_maximo:
            assert v.atende is (v.valor <= v.limite * (1 + 1e-9)), v
        else:
            assert v.atende is (v.valor >= v.limite * (1 - 1e-9)), v
    if r.elu_cortante is None:
        assert not any("ortante" in v.nome or "orção" in v.nome
                       for v in r.verificacoes)


# --- As mudanças nas barras digitadas -----------------------------------------

def test_canto_com_arredondamento_de_ate_1_mm():
    """Simétrico, mas com a barra do canto 0,8 mm fora do alinhamento."""
    def barras(desvio):
        c = 0.058
        return tuple(BarraLongitudinal(pos_h=h, pos_b=b, area=1e-4) for h, b in (
            (c, c + desvio), (c, 0.342 - desvio), (0.342, c + desvio),
            (0.342, 0.342 - desvio), (c + desvio, 0.20), (0.342 - desvio, 0.20),
            (0.20, c), (0.20, 0.342)))
    assert cantos_sem_barra(barras(0.0)) == 0
    assert cantos_sem_barra(barras(0.0008)) == 0
    assert cantos_sem_barra(barras(0.0015)) == 4


def test_quatro_barras_numa_linha_nao_tem_quatro_cantos():
    linha = [BarraLongitudinal(pos_h=h, pos_b=0.15, area=1e-4)
             for h in (0.06, 0.12, 0.18, 0.24)]
    assert cantos_sem_barra(linha) == 2


def test_as_cotas_tem_pelo_menos_os_estribos_que_a_conta_usou():
    """Emenda e fendilhamento contam a parte inteira de L/s: tem de existir."""
    r = caso(CASO_1, {**ARMADURA_1, "phi_t": 8.0, "s": 100.0},
             s_estribo_topo_mm=75.0, **FENDILHAMENTO)
    cotas = [z for e in r.armadura_posicionada.estribos for z in e.cotas]
    terco = r.traspasse.ell_0 / 3.0
    for inicio in (0.0, 2.0 * terco):
        no_terco = sum(inicio <= z <= inicio + terco + 1e-9 for z in cotas)
        assert no_terco >= math.floor(terco / 0.100 + 1e-9)
    no_topo = sum(z >= r.ell - 0.40 - 1e-9 for z in cotas)
    assert no_topo >= math.floor(0.40 / 0.075)


def test_espera_e_barra_tem_o_comprimento_calculado():
    r = caso(CASO_1, ARMADURA_1)
    esperas = [b for b in r.armadura_posicionada.barras if b.papel == "ESPERA"]
    assert len(esperas) == 8 and all(
        b.z_fim == pytest.approx(r.traspasse.ell_0)
        and b.z_inicio == pytest.approx(-r.ell_b_nec_na_sapata) for b in esperas)
    sem = caso(CASO_1, ARMADURA_1, emenda_na_base=SEM_EMENDA)
    assert len(sem.armadura_posicionada.barras) == 8
    assert all(b.z_inicio == pytest.approx(-sem.ell_b_nec_na_sapata)
               for b in sem.armadura_posicionada.barras)


def test_massa_do_aco():
    """8 barras de 12,5 (0,9633 kg/m) com 1,255 + 0,471 + 0,942 m cada."""
    r = caso(CASO_1, ARMADURA_1)
    assert r.armadura_posicionada.massa_longitudinal_kg == perto(
        8 * 0.9633 * (1.255 + 0.4709 + 0.9417))


# --- Recusas e reprovações da torção ------------------------------------------

def test_barra_de_canto_fora_da_diagonal_e_recusada_com_torcao():
    base = dados(CASO_3, **ARMADURA_3)
    tortas = tuple(BarraLongitudinal(
        pos_h=b.pos_h, area=b.area,
        pos_b=b.pos_b + (0.004 if b.pos_b < 0.15 else -0.004)) for b in base.barras)
    with pytest.raises(RecusaForaDeDominio) as erro:
        verificar_pilarete(replace(base, barras=tortas,
                                   espacamento_entre_eixos_mm=172.0))
    assert "c1" in str(erro.value)


def test_barra_que_nao_cobre_a_torcao_nao_atende():
    """4 φ 10 em 30x30: a parte da torção passa da barra inteira."""
    r = caso(CASO_3, dict(em_h=2, em_b=2, phi=10.0, phi_t=8.0, s=75.0),
             T_d=16.0, H_x=0.0, M_Sd_x=3.0, N_d=100.0)
    assert r.torcao.todas_as_barras_cobrem is False
    assert r.torcao.atendido is False and r.atendido is False


@pytest.mark.parametrize("T_d", [None, 5.0])
def test_quatro_barras_no_meio_das_faces_nao_atendem(T_d):
    """Contam quatro, mas nenhum vértice tem barra: antes saía ATENDIDO."""
    base = dados(CASO_3, **ARMADURA_3)
    c1, area = base.barras[0].pos_h, base.barras[0].area
    meio = tuple(BarraLongitudinal(pos_h=h, pos_b=b, area=area) for h, b in (
        (c1, 0.15), (0.30 - c1, 0.15), (0.15, c1), (0.15, 0.30 - c1)))
    r = verificar_pilarete(replace(base, barras=meio, T_d=T_d,
                                   espacamento_entre_eixos_mm=90.0))
    assert r.cantos_sem_barra == 4 and r.atendido is False
    assert r.exigencias_nao_atendidas == ("Uma barra em cada canto",)
    assert "4 canto(s) do estribo sem barra" in " ".join(r.memorial())


def test_barras_numa_linha_so_reprovam_sem_quebrar():
    base = dados(CASO_3, **{**ARMADURA_3, "phi_t": 5.0}, T_d=None)
    c1, area = base.barras[0].pos_h, base.barras[0].area
    linha = tuple(BarraLongitudinal(pos_h=h, pos_b=0.15, area=area)
                  for h in (c1, 0.30 - c1, 0.15))
    r = verificar_pilarete(replace(base, barras=linha, numero_de_barras=3,
                                   espacamento_entre_eixos_mm=50.0))
    assert "Número mínimo de barras" in r.exigencias_nao_atendidas
    assert r.cantos_sem_barra > 0 and r.grampos == ()


def test_cortante_nas_duas_direcoes_continua_recusado():
    with pytest.raises(RecusaForaDeDominio):
        caso(CASO_1, ARMADURA_1, H_y=10.0)


# --- REQ-PILARETE-29, caso 11 (v27.2) ------------------------------------------

DUPLO_1 = {**ARMADURA_1, "s": 75.0, "recuo": True, "numero_de_ramos": 4}


def test_caso_11_a_ramos_do_duplo_e_folga_ate_a_espera():
    ramos = caso(CASO_1, DUPLO_1).ramos
    assert ramos.distancia_mm == perto(115.0)
    assert ramos.distancia_na_emenda_mm == perto(140.0)
    assert ramos.interno.folga_na_emenda_mm == perto(49.6)


def test_aviso_diz_quanto_o_interno_e_a_espera_se_sobrepoem():
    armadura = dict(em_h=2, em_b=7, phi=16.0, phi_t=6.3, s=75.0, recuo=True,
                    numero_de_ramos=4)
    r = caso(CASO_1, armadura)
    passo = (400.0 - 2.0 * (45.0 + 6.3 + 8.0 + recuo_pela_dobra_mm(16.0, 6.3, "CA-50"))) / 6.0
    sobra = 3.0 * 16.0 + 6.3 + recuo_pela_dobra_mm(16.0, 6.3, "CA-50") - passo
    x = f"{sobra:.1f}".replace(".", ",")
    assert ("Na emenda, o estribo interno e a espera da barra vizinha se sobrepõem "
            f"{x} mm. Afaste as barras ou use barras sem emenda.") in r.avisos
    sem = caso(CASO_1, armadura, emenda_na_base=SEM_EMENDA)
    assert not any("sobrepõem" in aviso for aviso in sem.avisos)


@pytest.mark.parametrize("s, adotado, atende", [(175.0, 3.563, False), (150.0, 4.156, True)])
def test_caso_11_b_com_torcao_a_minima_so_conta_o_estribo_externo(s, adotado, atende):
    r = caso({**CASO_1, "T_d": 5.0, "emenda_na_base": SEM_EMENDA},
             dict(em_h=2, em_b=4, phi=16.0, phi_t=6.3, s=s, recuo=True,
                  numero_de_ramos=4))
    minima = exigencia(r, CORRENTE, MINIMA)
    assert minima.exigido == perto(4.104) and minima.adotado == perto(adotado)
    assert minima.atende is atende and r.atendido is atende, r.exigencias_nao_atendidas
    memorial = "\n".join(r.memorial())
    assert f"os 2 ramos do estribo externo, os únicos que contam na mínima da torção, {numero(adotado, '.4f')}"[:-2] in memorial
    # O cortante continua dividido pelos quatro.
    assert r.exigencias_dos_estribos.numero_de_ramos == 4


def test_cortante_sem_torcao_conta_todos_os_ramos_na_minima():
    r = caso({**CASO_1, "T_d": None}, DUPLO_1)
    minima = exigencia(r, CORRENTE, "Armadura transversal mínima, todos os ramos")
    assert minima.adotado == perto(4 * 0.3117 / 7.5 * 100.0)
    assert minima.exigido == perto(4.104)


@pytest.mark.parametrize("ramos, quantos", [(4, 0), (2, 1)])
def test_caso_11_c_o_interno_protege_a_barra_do_meio(ramos, quantos):
    r = caso(CASO_2, dict(em_h=2, em_b=7, phi=10.0, phi_t=6.3, s=75.0, recuo=True,
                          numero_de_ramos=ramos))
    assert len(r.grampos) == quantos


def test_barra_fora_do_interno_so_conta_com_o_canto_do_externo():
    """12 barras a 80 mm, interno na 5ª e na 8ª: a 4ª e a 9ª pedem grampo."""
    barras = barras_no_contorno(h_secao=0.40, b_secao=1.00, c1=0.06, por_face_h=2,
                                por_face_b=12, phi_mm=16.0)
    face = [i for i, barra in enumerate(barras) if barra.pos_h < 0.2]
    face.sort(key=lambda i: barras[i].pos_b)
    oposta = [i for i, barra in enumerate(barras) if barra.pos_h > 0.2]
    oposta.sort(key=lambda i: barras[i].pos_b)
    presos = grampos_necessarios(
        barras, phi_longitudinal_mm=16.0, phi_t_mm=10.0, recuo_mm=0.0,
        interno=(face[4], face[7], oposta[4], oposta[7]))
    assert {grampo.barras[0] for grampo in presos} == {face[3], face[8]}


def test_na_emenda_o_interno_protege_um_phi_a_menos():
    """Eixos a 150 mm, φ 16 e φt 8,75: 174,75 mm sem emenda e 190,75 com ela."""
    barras = barras_no_contorno(h_secao=0.40, b_secao=0.87, c1=0.06, por_face_h=2,
                                por_face_b=6, phi_mm=16.0)
    face = sorted((i for i, barra in enumerate(barras) if barra.pos_h < 0.2),
                  key=lambda i: barras[i].pos_b)
    oposta = sorted((i for i, barra in enumerate(barras) if barra.pos_h > 0.2),
                    key=lambda i: barras[i].pos_b)
    comum = dict(phi_longitudinal_mm=16.0, phi_t_mm=8.75, recuo_mm=0.0,
                 interno=(face[1], face[4], oposta[1], oposta[4]))
    assert grampos_necessarios(barras, **comum) == ()
    com = grampos_necessarios(barras, **comum, com_emenda=True)
    assert [grampo.barras[0] for grampo in com] == [face[2], face[3]]


@pytest.mark.parametrize("emenda, quantos", [(SEM_EMENDA, 0), (COM_EMENDA, 1)])
def test_a_emenda_do_pilarete_entra_na_conta_dos_grampos(emenda, quantos):
    """5 barras a 95 mm, φt 6,3: 117,7 mm do canto do interno, 133,7 com emenda."""
    r = caso({**CASO_1, "b_secao": 0.50, "ell": 1.60},
             dict(em_h=2, em_b=5, phi=16.0, phi_t=6.3, s=75.0, recuo=True,
                  numero_de_ramos=4), emenda_na_base=emenda)
    assert len(r.grampos) == quantos


def test_caso_11_d_os_20_phi_t_contam_o_recuo_da_dobra():
    r = caso({**CASO_2, "H_x": 115.0}, dict(em_h=2, em_b=5, phi=12.5, phi_t=8.0,
                                            s=125.0, recuo=True))
    assert r.atendido is True, r.exigencias_nao_atendidas
    assert len(r.grampos) == 1  # sem o recuo, 159,6 mm contra 160: nenhum


SEM_FORCAS = dict(h_secao=0.30, b_secao=0.40, ell=1.21, N_d=500.0, M_Sd_x=0.0,
                  H_x=0.0, T_d=None, emenda_na_base=SEM_EMENDA)
ESTRIBO_FINO = dict(em_h=2, em_b=2, phi=16.0, phi_t=5.0, s=125.0)


@pytest.mark.parametrize("h, b", [(0.30, 0.40), (0.40, 0.30)])
def test_caso_11_e_sem_cortante_a_minima_usa_o_menor_lado(h, b):
    minima = exigencia(caso({**SEM_FORCAS, "h_secao": h, "b_secao": b}, ESTRIBO_FINO),
                       CORRENTE, MINIMA)
    assert minima.exigido == perto(3.078) and minima.adotado == perto(3.142)
    assert minima.atende


@pytest.mark.parametrize("ell, faixa", [(1.20, "FAIXA_A_ELEMENTO_LINEAR"),
                                        (1.19, "FAIXA_B_FORA_DE_14_4_1")])
def test_caso_11_f_altura_de_exatamente_3_lados(ell, faixa):
    assert classificar_faixa(ell=ell, h_secao=0.40, b_secao=0.40).faixa == faixa


# Caso 12 (v27.3): espaçamento máximo do estribo.

FRASE_SO_18_4_3 = ("Sem cortante e sem torção, o espaçamento máximo é o de "
                   "18.4.3.")


def _espacamento(h, b, ell, **esforcos):
    r = caso(dict(h_secao=h, b_secao=b, ell=ell, N_d=500.0, M_Sd_x=0.0,
                  **{"H_x": 0.0, "T_d": None, **esforcos}),
             dict(em_h=2, em_b=2, phi=16.0, phi_t=6.3, s=100.0, recuo=True))
    return r, exigencia(r, CORRENTE, "Espaçamento máximo do estribo")


@pytest.mark.parametrize("T_d", [None, 0.0])
@pytest.mark.parametrize("h, b, ell", [
    (0.35, 0.55, 1.70), (0.55, 0.35, 1.70), (0.30, 0.30, 1.00), (0.30, 0.30, 0.80)])
def test_caso_12_a_sem_cortante_e_sem_torcao_vale_so_18_4_3(h, b, ell, T_d):
    r, maximo = _espacamento(h, b, ell, T_d=T_d)
    assert maximo.exigido == pytest.approx(192.0) and maximo.item == "18.4.3"
    assert r.estribos.cortante_verificado is False
    # Na FAIXA B o motivo é outro, e o memorial já o diz.
    assert (FRASE_SO_18_4_3 in r.memorial()) is (r.elu_cortante is not None)


@pytest.mark.parametrize("h, b, esforcos, limite, item", [
    (0.35, 0.55, {"T_d": 5.0}, 174.2, "18.3.3.2"),
    (0.55, 0.35, {"T_d": 5.0}, 174.2, "18.3.3.2"),
    (0.35, 0.55, {"H_x": 1.0}, 174.2, "18.3.3.2"),
    (0.55, 0.35, {"H_y": 1.0}, 174.2, "18.3.3.2"),
    (0.55, 0.35, {"H_x": 1.0}, 192.0, "18.4.3"),
    (0.35, 0.55, {"H_y": 1.0}, 192.0, "18.4.3")])
def test_caso_12_b_c_com_torcao_ou_cortante_entra_18_3_3_2(h, b, esforcos, limite,
                                                          item):
    r, maximo = _espacamento(h, b, 1.70, **esforcos)
    assert maximo.exigido == perto(limite) and maximo.item == item
    assert FRASE_SO_18_4_3 not in r.memorial()


def test_memorial_declara_que_barra_e_espera_contam_como_uma():
    frase = "a barra e a espera encostada nela contam como uma só no limite de duas"
    assert any(frase in linha for linha in caso(CASO_1, ARMADURA_1).memorial())
    assert not any(frase in linha for linha in caso(
        CASO_1, ARMADURA_1, emenda_na_base=SEM_EMENDA).memorial())


_TROCA = {"h_secao": "b_secao", "M_Sd_x": "M_Sd_y", "H_x": "H_y", "em_h": "em_b",
          "F_fend_x_d": "F_fend_y_d"}
_TROCA |= {b: a for a, b in _TROCA.items()}


@pytest.mark.parametrize("armadura", [
    dict(em_h=2, em_b=4, phi=16.0, phi_t=6.3, s=100.0, numero_de_ramos=4),
    dict(em_h=3, em_b=5, phi=12.5, phi_t=8.0, s=175.0)])
@pytest.mark.parametrize("emenda", [COM_EMENDA, SEM_EMENDA])
@pytest.mark.parametrize("M_y, H, T_d", list(itertools.product(
    [0.0, 25.0], [0.0, 60.0], [None, 0.0, 12.0])))
@pytest.mark.parametrize("h, b", [(0.35, 0.55), (0.55, 0.35)])
def test_girar_90_graus_nao_muda_o_veredito_nem_as_linhas(h, b, M_y, H, T_d,
                                                          emenda, armadura):
    entrada = {**COMUNS, "h_secao": h, "b_secao": b, "ell": 1.70, "N_d": 900.0,
               "M_Sd_x": 60.0, "M_Sd_y": M_y, "H_x": H, "H_y": 0.0, "T_d": T_d,
               "emenda_na_base": emenda, "recuo": True, **armadura}
    r = verificar_pilarete(dados({}, **entrada))
    girado = verificar_pilarete(dados({}, **{
        _TROCA.get(nome, nome): valor for nome, valor in entrada.items()}))

    def _linhas(resultado):
        return [(v.nome, v.item, v.atende, v.trecho,
                 v.valor and pytest.approx(v.valor), v.limite and pytest.approx(v.limite))
                for v in resultado.verificacoes]
    assert r.atendido is girado.atendido
    assert len(r.grampos) == len(girado.grampos)
    assert _linhas(r) == [
        (v.nome, v.item, v.atende, v.trecho, v.valor, v.limite)
        for v in girado.verificacoes]
