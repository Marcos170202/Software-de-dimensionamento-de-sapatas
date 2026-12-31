"""
exemplo.py
----------
Dados do botão "Carregar exemplo". Valores ilustrativos, para conhecer o
programa — não vêm de uma obra nem de um caso de validação. O exemplo completo é a
base de um pórtico metálico: sapata, pilarete e melhoramento do solo preenchidos.
"""
from __future__ import annotations

from typing import Any

from calc_core.sapata_isolada.acoes import CasoCarga, Esforcos, Pilar
from calc_core.sapata_isolada.geotecnia import (
    Camada,
    PerfilGeotecnico,
    Solo,
    TipoSubstrato,
)
from calc_core.sapata_isolada.materiais import Aco, Concreto

from . import melhoramento, pilarete

PE_ARRANQUE = 0.15      # comprimento do pé dos arranques [m]


Dados = tuple[Pilar, Solo, Concreto, Aco, float, list[CasoCarga]]


def dados() -> Dados:
    perfil = PerfilGeotecnico(camadas=[
        Camada(nome="Areia fofa", espessura=1.0, tipo=TipoSubstrato.GRANULAR,
               gamma_nat=17.0, gamma_sat=19.0, phi=28.0, coesao=0.0, nspt=6),
        Camada(nome="Areia média", espessura=4.0, tipo=TipoSubstrato.GRANULAR,
               gamma_nat=18.0, gamma_sat=20.0, phi=32.0, coesao=0.0, nspt=18),
        Camada(nome="Areia compacta", espessura=6.0,
               tipo=TipoSubstrato.GRANULAR, gamma_nat=19.0, gamma_sat=21.0,
               phi=36.0, coesao=0.0, nspt=32),
    ])
    solo = Solo(sigma_adm=250.0, gamma_solo=18.0, hf=1.5, phi=32.0, coesao=0.0,
                perfil=perfil)
    casos = [
        CasoCarga("G", Esforcos(N=600.0, Mx=15.0, My=8.0, Hx=0.0, Hy=0.0)),
        CasoCarga.acidental("Q", Esforcos(N=180.0, Mx=6.0, My=0.0, Hx=0.0,
                                          Hy=0.0)),
        CasoCarga.vento("W", Esforcos(N=0.0, Mx=0.0, My=45.0, Hx=18.0, Hy=0.0)),
    ]
    return (Pilar(ap=0.20, bp=0.50, phi_arranque_mm=16.0), solo,
            Concreto(fck=30.0, agregado="granito"), Aco(fyk=500.0), 0.045,
            casos)


def completo() -> Dados:
    """A sapata do exemplo completo. As cargas estão no topo dela."""
    _, solo, concreto, aco, cobrimento, _ = dados()
    casos = [
        CasoCarga("G", Esforcos(N=220.0, Mx=0.0, My=6.0, Hx=4.0, Hy=0.0)),
        CasoCarga.acidental("Q", Esforcos(N=120.0, Mx=0.0, My=4.0, Hx=2.0, Hy=0.0)),
        CasoCarga.vento("W", Esforcos(N=15.0, Mx=0.0, My=38.0, Hx=22.0, Hy=0.0)),
    ]
    return (Pilar(ap=0.40, bp=0.40, phi_arranque_mm=12.5), solo, concreto, aco,
            cobrimento, casos)


def modulos() -> dict[str, dict[str, Any]]:
    """Os blocos "pilarete" e "melhoramento" do exemplo completo, como no arquivo."""
    sim, nao = pilarete.SIM, pilarete.NAO
    p = pilarete.Pilarete()
    for chave, valor in {
            "h_secao": "0,40", "b_secao": "0,40", "ell": "1,20",
            "vinculacao": pilarete.ENGASTADO_BASE_LIVRE_TOPO, "secao_constante": sim,
            "armadura_constante": sim, "f_ck_MPa": "30", "f_yk_longitudinal_MPa": "500",
            "f_yk_estribo_MPa": "500", "condicoes_desfavoraveis_de_execucao": nao,
            "idade_maior_ou_igual_28_dias": sim, "classe_de_agressividade": "II",
            "d_agregado_mm": "19", "cobrimento_declarado_mm": "45",
            # A combinação última com o vento a favor da permanente.
            "N_d": "446,6", "M_Sd_x": "65,52", "M_Sd_y": "0", "H_x": "38,36", "H_y": "0",
            "tipo_de_junta": pilarete.MONOLITICO, "boa_aderencia": sim,
            "armadura_tracionada_em_alguma_combinacao": sim,
            "modelo_de_calculo": pilarete.MODELO_I, "numero_de_ramos": "2"}.items():
        p.mudar(chave, valor)
    m = melhoramento.Melhoramento()
    for chave, valor in {
            "usar_camadas": sim, "tipo_da_sigma": melhoramento.nucleo.TOTAL,
            "sigma_adm_natural": "150", "espaco_livre": sim,
            "sigma_considera_agua": sim}.items():
        m.mudar(chave, valor)
    m.mudar_camada(0, "sigma_adm", "1000")
    m.acrescentar()
    for chave, valor in {"tipo": "rachao", "espessura": "0,60", "compactar_a_cada": "0,20",
                         "gamma": "20", "sigma_adm": "400"}.items():
        m.mudar_camada(1, chave, valor)
    return {"pilarete": pilarete.para_projeto(p.estado) or {},
            "melhoramento": melhoramento.para_projeto(m.estado) or {}}
