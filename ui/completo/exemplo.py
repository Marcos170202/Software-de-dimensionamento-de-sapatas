"""
exemplo.py
----------
Dados do botão "Carregar exemplo". Valores ilustrativos, para conhecer o
programa — não vêm de uma obra nem de um caso de validação.
"""
from __future__ import annotations

from calc_core.sapata_isolada.acoes import CasoCarga, Esforcos, Pilar
from calc_core.sapata_isolada.geotecnia import (
    Camada,
    PerfilGeotecnico,
    Solo,
    TipoSubstrato,
)
from calc_core.sapata_isolada.materiais import Aco, Concreto

PE_ARRANQUE = 0.15      # comprimento do pé dos arranques [m]


def dados() -> tuple[Pilar, Solo, Concreto, Aco, float, list[CasoCarga]]:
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
