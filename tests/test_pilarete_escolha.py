"""Escolha das barras e dos estribos do pilarete (REQ-PILARETE-26 e -29).

A busca do programa é conferida por outra, escrita aqui, que experimenta TODAS
as armaduras de menor área, sem os atalhos dela.
"""
import inspect

import pytest

from calc_core.estrutural.dominio import RecusaForaDeDominio
from calc_core.estrutural.pilarete import escolha as es
from calc_core.estrutural.pilarete import fendilhamento as fd
from calc_core.estrutural.pilarete import torcao as tc
from calc_core.estrutural.pilarete.elemento import DO_PROGRAMA, verificar_pilarete
from calc_core.estrutural.pilarete.escolha import (
    CriteriosDaBusca,
    escolher_armaduras,
)
from calc_core.estrutural.pilarete.ligacao import SEM_EMENDA
from calc_core.estrutural.pilarete.trechos import (
    BASE,
    CORRENTE,
    MINIMA_NO_ESTRIBO_EXTERNO,
    MINIMA_NOS_RAMOS_DO_CORTANTE,
    TOPO,
)
from calc_core.sapata_isolada.materiais import area_barra
from tests.test_pilarete_torcao_e_estribos import (
    CASO_1,
    CASO_2,
    CASO_3,
    COMUNS,
    dados,
    perto,
)

ENTRADA_1 = {**COMUNS, **CASO_1}
ENTRADA_2 = {**COMUNS, **CASO_2}
ENTRADA_3 = {**COMUNS, **CASO_3}
SEM_TORCAO = {**ENTRADA_1, "T_d": None, "H_x": 0.0}


def resumo(opcao):
    d, r = opcao.dados, opcao.resultado
    return (d.numero_de_barras, d.phi_longitudinal_mm,
            opcao.barras_por_face_na_direcao_h,
            opcao.barras_por_face_na_direcao_b, d.phi_t_mm,
            {t.nome: t.s_mm / 10.0 for t in r.trechos if t.comprimento > 0.0},
            len(r.grampos))


def test_caso_8_escolha_com_emenda():
    escolha = escolher_armaduras(ENTRADA_1)
    assert [resumo(o)[:5] for o in escolha.opcoes] == [
        (12, 10.0, 4, 4, 6.3), (8, 12.5, 2, 4, 6.3), (6, 16.0, 2, 3, 6.3)]
    assert [o.A_s * 1e4 for o in escolha.opcoes] == [
        perto(9.42), perto(9.82), perto(12.06)]
    um, dois, tres = (resumo(o) for o in escolha.opcoes)
    assert um[5] == {BASE: 10.0, CORRENTE: 10.0, TOPO: 10.0} and um[6] == 0
    assert set(dois[5].values()) == {12.5} and dois[6] == 0
    assert tres[5] == {BASE: 10.0, TOPO: 12.5} and tres[6] == 1
    # φ 20 e φ 25 ficam fora pela emenda: 150,7 e 188,3 cm contra 130 cm.
    assert escolha.principal_motivo == "Emenda na altura do pilarete"


def test_caso_9_escolha_sem_emenda():
    escolha = escolher_armaduras(ENTRADA_3)
    assert [resumo(o)[:5] for o in escolha.opcoes] == [
        (4, 12.5, 2, 2, 5.0), (8, 10.0, 2, 4, 5.0), (4, 16.0, 2, 2, 5.0),
        (4, 20.0, 2, 2, 5.0)]
    assert all(set(resumo(o)[5].values()) == {10.0} for o in escolha.opcoes)


SO_SIMPLES = CriteriosDaBusca(estribo_duplo=False)


def test_caso_10_so_com_estribo_simples():
    nenhuma = escolher_armaduras(ENTRADA_2, SO_SIMPLES)
    assert nenhuma.opcoes == ()
    assert nenhuma.principal_motivo == "Distância entre os ramos do estribo"
    escolha = escolher_armaduras({**ENTRADA_2, "H_x": 115.0}, SO_SIMPLES)
    assert [(*resumo(o)[:5], resumo(o)[5][CORRENTE]) for o in escolha.opcoes] == [
        (14, 10.0, 2, 7, 6.3, 7.5), (6, 16.0, 2, 3, 10.0, 17.5),
        (10, 12.5, 2, 5, 8.0, 12.5), (4, 20.0, 2, 2, 10.0, 20.0)]


def test_caso_10_com_estribo_duplo_o_caso_2_tem_opcoes():
    escolha = escolher_armaduras(ENTRADA_2)
    assert escolha.opcoes
    for opcao in escolha.opcoes:
        r = opcao.resultado
        assert opcao.dados.numero_de_ramos == 4
        assert all(e.interno is not None for e in r.armadura_posicionada.estribos)
        assert r.ramos.distancia_mm <= r.exigencias_dos_estribos.s_t_max_mm


@pytest.mark.parametrize("entrada", [ENTRADA_1, ENTRADA_3, SEM_TORCAO])
def test_o_duplo_so_entra_quando_o_simples_nao_passa(entrada):
    assert all(o.dados.numero_de_ramos == 2
               for o in escolher_armaduras(entrada).opcoes)


def test_o_duplo_nao_resolve_a_minima_do_estribo_externo():
    assert MINIMA_NOS_RAMOS_DO_CORTANTE in es._O_DUPLO_RESOLVE
    assert MINIMA_NO_ESTRIBO_EXTERNO not in es._O_DUPLO_RESOLVE


def test_memorial_lista_o_descarte_do_interno_na_emenda_como_criterio():
    frase = ("Com emenda e estribo duplo, descarta-se a opção em que o estribo "
             "interno encosta na espera da barra vizinha.")
    criterios = escolher_armaduras(ENTRADA_3).memorial()[0]
    assert criterios.startswith("Critérios da busca (não são da Norma)")
    assert frase in criterios
    assert frase not in escolher_armaduras(ENTRADA_3, SO_SIMPLES).memorial()[0]


def test_posicoes_da_proposta_vem_do_cobrimento_com_o_recuo():
    """φ 10, φt 6,3 e c 45: eixo a 57,60 mm. φ 16 e φt 5: 58,00 mm."""
    eixo = {(o.dados.phi_longitudinal_mm, o.dados.phi_t_mm):
            min(b.pos_h for b in o.dados.barras) * 1000.0
            for e in (ENTRADA_1, ENTRADA_3) for o in escolher_armaduras(e).opcoes}
    assert eixo[10.0, 6.3] == pytest.approx(57.60, abs=0.01)
    assert eixo[16.0, 5.0] == pytest.approx(58.00, abs=0.01)


@pytest.mark.parametrize("entrada", [ENTRADA_1, ENTRADA_2, ENTRADA_3, SEM_TORCAO])
def test_toda_proposta_passa_e_da_os_mesmos_numeros(entrada):
    escolha = escolher_armaduras(entrada)
    assert 1 <= len(escolha.opcoes) <= 4
    for opcao in escolha.opcoes:
        de_novo = verificar_pilarete(opcao.dados)
        assert de_novo.atendido is True
        assert de_novo == opcao.resultado
        assert opcao.dados.origem_das_posicoes == DO_PROGRAMA
        assert not any("dobra" in aviso for aviso in de_novo.avisos)
    bitolas = [o.dados.phi_longitudinal_mm for o in escolha.opcoes]
    assert len(set(bitolas)) == len(bitolas)
    ordem = [o.ordem for o in escolha.opcoes]
    assert ordem == sorted(ordem)


def _passa(entrada, em_h, em_b, phi, phi_t, ramos):
    """Verifica com o menor espaçamento da busca em toda a altura."""
    try:
        resultado = verificar_pilarete(dados(
            entrada, em_h=em_h, em_b=em_b, phi=phi, phi_t=phi_t, s=75.0,
            recuo=True, numero_de_ramos=ramos))
    except RecusaForaDeDominio:
        return False
    return resultado.atendido


@pytest.mark.parametrize("entrada", [ENTRADA_1, ENTRADA_2, ENTRADA_3, SEM_TORCAO])
def test_nenhuma_armadura_com_menos_aco_passa(entrada):
    """Busca independente: todas as de área menor, em todas as bitolas."""
    escolha = escolher_armaduras(entrada)
    da_bitola = {o.dados.phi_longitudinal_mm: o.A_s for o in escolha.opcoes}
    menor = min(da_bitola.values())
    criterios = CriteriosDaBusca()
    experimentadas = 0
    for phi in criterios.bitolas_das_barras_mm:
        teto = da_bitola.get(phi, menor)
        for em_h in range(2, 9):
            for em_b in range(2, 9):
                area = (2 * (em_h + em_b) - 4) * area_barra(phi)
                if area >= teto - 1e-9:
                    continue
                for phi_t in criterios.bitolas_dos_estribos_mm:
                    experimentadas += 1
                    assert not any(
                        _passa(entrada, em_h, em_b, phi, phi_t, ramos)
                        for ramos in (2, 4)), (phi, em_h, em_b, phi_t)
    assert experimentadas > 0


def test_o_espacamento_da_opcao_e_o_maior_que_passa():
    """Subir um passo em qualquer trecho reprova, ou é maior que a lista."""
    from dataclasses import replace
    for opcao in escolher_armaduras(ENTRADA_1).opcoes:
        d = opcao.dados
        for campo in ("s_estribo_base_mm", "s_estribo_topo_mm"):
            s = getattr(d, campo) + 25.0
            if s <= d.s_estribo_mm:
                assert not verificar_pilarete(replace(d, **{campo: s})).atendido
        s = d.s_estribo_mm + 25.0
        assert not verificar_pilarete(replace(
            d, s_estribo_mm=s, s_estribo_base_mm=min(d.s_estribo_base_mm, s),
            s_estribo_topo_mm=s)).atendido


def test_topo_concentrado_quando_o_engenheiro_da_o_fendilhamento():
    com = {**ENTRADA_1, "tipo_de_topo": fd.TOPO_PLACA_METALICA,
           "F_fend_x_d": 100.0, "F_fend_y_d": 100.0, "h_fend": 0.40,
           "fonte_fend": "teste"}
    for opcao in escolher_armaduras(com).opcoes:
        r = opcao.resultado
        assert r.fendilhamento.atendido is True
        assert r.trecho(TOPO).s_mm <= opcao.dados.s_estribo_mm
    pesado = escolher_armaduras({**com, "F_fend_x_d": 200.0, "F_fend_y_d": 200.0})
    assert any(o.resultado.trecho(TOPO).s_mm < o.dados.s_estribo_mm
               for o in pesado.opcoes)


def test_a_faixa_do_meio_da_compressao_nao_entra_na_lista():
    escolha = escolher_armaduras({**ENTRADA_1, "N_d": 2300.0, "M_Sd_x": 30.0,
                                  "emenda_na_base": SEM_EMENDA})
    for opcao in escolha.opcoes:
        assert (opcao.resultado.torcao.situacao_da_compressao
                == tc.COMPRESSAO_ATENDE)


@pytest.mark.parametrize("esforcos, s", [({}, 175.0), ({"T_d": 1.0}, 125.0)])
def test_a_escolha_usa_o_espacamento_maximo_de_18_4_3_sem_cortante(esforcos, s):
    """30x30, φ 16: 192 mm sem cortante nem torção; com torção, 0,6·d = 144 mm."""
    entrada = {**ENTRADA_3, "T_d": None, "H_x": 0.0, "ell": 1.00, **esforcos}
    opcao, = escolher_armaduras(entrada, CriteriosDaBusca(
        bitolas_das_barras_mm=(16.0,), bitolas_dos_estribos_mm=(8.0,))).opcoes
    assert opcao.resultado.trecho(CORRENTE).s_mm == s


def test_soma_acima_de_0_67_usa_o_espacamento_severo():
    """REQ-PILARETE-23, item 5: na escolha, a soma no lugar de V/V_Rd2."""
    escolha = escolher_armaduras({**ENTRADA_1, "H_x": 60.0, "T_d": 40.0,
                                  "emenda_na_base": SEM_EMENDA})
    assert escolha.opcoes
    for opcao in escolha.opcoes:
        assert opcao.soma_cortante_e_torcao > 0.67
        d_util = opcao.resultado.elu_cortante.plano.d_util_no_plano_do_cortante
        assert all(t.s_mm <= min(300.0 * d_util, 200.0)
                   for t in opcao.resultado.trechos)


def test_nenhuma_atende_diz_o_que_mais_eliminou():
    escolha = escolher_armaduras({**ENTRADA_3, "N_d": 3000.0})
    assert escolha.opcoes == ()
    assert escolha.principal_motivo
    assert escolha.principal_motivo in " ".join(escolha.memorial())
    assert sum(q for _, q in escolha.eliminacoes) >= escolha.tentativas


@pytest.mark.parametrize("com", [{"H_x": 20.0}, {"T_d": 5.0}])
def test_pilarete_baixo_com_forca_horizontal_ou_torcao_e_recusado(com):
    with pytest.raises(RecusaForaDeDominio) as erro:
        escolher_armaduras({**SEM_TORCAO, "ell": 0.80, **com})
    assert "O programa não escolhe armaduras para este pilarete" in str(erro.value)


def test_pilarete_baixo_so_com_N_e_M_tem_proposta():
    escolha = escolher_armaduras({**SEM_TORCAO, "ell": 0.80,
                                  "emenda_na_base": SEM_EMENDA})
    assert escolha.opcoes and escolha.opcoes[0].soma_cortante_e_torcao is None


@pytest.mark.parametrize("campo, valor", [
    ("s_estribo_mm", 100.0), ("A_sw_por_s", 3e-4), ("nao_existe", 1.0)])
def test_dado_de_armadura_ou_desconhecido_e_recusado(campo, valor):
    with pytest.raises(RecusaForaDeDominio) as erro:
        escolher_armaduras({**ENTRADA_1, campo: valor})
    assert campo in str(erro.value)


def test_dado_que_falta_e_nomeado():
    sem_N = {k: v for k, v in ENTRADA_1.items() if k != "N_d"}
    with pytest.raises(RecusaForaDeDominio) as erro:
        escolher_armaduras(sem_N)
    assert "N_d" in str(erro.value)


def test_criterios_sao_editaveis_e_vao_ao_memorial():
    criterios = CriteriosDaBusca(bitolas_das_barras_mm=(16.0,),
                                 bitolas_dos_estribos_mm=(8.0,),
                                 espacamentos_mm=(75.0, 100.0))
    escolha = escolher_armaduras(ENTRADA_1, criterios)
    assert [resumo(o)[1] for o in escolha.opcoes] == [16.0]
    assert escolha.opcoes[0].dados.phi_t_mm == 8.0
    assert "não são da Norma" in escolha.memorial()[0]
    with pytest.raises(RecusaForaDeDominio):
        CriteriosDaBusca(espacamentos_mm=())


def test_a_escolha_nao_tem_formula_de_verificacao():
    """Nenhum importe de 17.x: quem confere é ``verificar_pilarete``."""
    fonte = inspect.getsource(es)
    for modulo in ("cortante", "torcao", "ligacao", "detalhamento"):
        assert f"import {modulo}" not in fonte
    # O recuo da dobra é posição da barra; o resto de 18.4 fica na verificação.
    assert fonte.count("pilarete.detalhamento import") == 1
    assert "detalhamento import recuo_pela_dobra_mm\n" in fonte
    assert "pilarete.cortante import" not in fonte
    assert "pilarete.torcao import" not in fonte
