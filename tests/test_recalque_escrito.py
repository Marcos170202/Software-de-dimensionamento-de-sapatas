"""Parcelas do recalque no memorial em texto e na prancha: a soma fecha."""
import re

import pytest

from calc_core.sapata_isolada import (
    Aco,
    Camada,
    CasoCarga,
    Concreto,
    Esforcos,
    GeometriaImposta,
    OpcoesProjeto,
    PerfilGeotecnico,
    Pilar,
    Sapata,
    Solo,
    TipoSubstrato,
    gerar_combinacoes,
    memorial,
)
from calc_core.sapata_isolada.pdf import PDF
from calc_core.sapata_isolada.pranchas import prancha_perfil
from calc_core.sapata_isolada.relatorio import parcelas_do_recalque

AREIA = Camada("Areia", 3.0, TipoSubstrato.GRANULAR, Es=30000.0)
ARGILA = Camada("Argila", 20.0, TipoSubstrato.COESIVO, Cc=0.3, e0=1.0, C_alpha=0.02,
                cv=50.0)
FUNDA = Camada("Areia funda", 10.0, TipoSubstrato.GRANULAR, Es=3000.0)
NOMES = ["Imediato, até 2B", "Complemento elástico", "Adensamento, até 2B",
         "Adensamento abaixo de 2B", "Secundário"]


class Espia(PDF):
    def __init__(self):
        super().__init__()
        self.textos = []

    def texto(self, x, y, txt, *args, **kwargs):
        self.textos.append((x, round(y, 3), txt))
        super().texto(x, y, txt, *args, **kwargs)


def calcular(camadas, lado):
    s = Sapata(Pilar(0.4, 0.4),
               Solo(250.0, 18.0, 1.5, 30.0, perfil=PerfilGeotecnico(camadas)),
               Concreto(30.0), Aco(500.0),
               gerar_combinacoes([CasoCarga("G", Esforcos(N=170 * lado ** 2))]), 0.05,
               OpcoesProjeto(geometria_imposta=GeometriaImposta(lado, lado, 1.3)))
    return s, s.dimensionar()


@pytest.mark.parametrize("camadas, lado, nomes", [
    ([AREIA, ARGILA, FUNDA], 4.2, NOMES),
    ([AREIA], 2.0, NOMES[:2]),
])
def test_soma_escrita_fecha_com_o_total(camadas, lado, nomes):
    s, res = calcular(camadas, lado)
    r = res.recalques
    assert [n for n, _ in parcelas_do_recalque(r)] == nomes
    assert sum(v for _, v in parcelas_do_recalque(r)) == pytest.approx(
        r.recalque_total_mm)

    texto = memorial(res, s).split("7. ANÁLISE")[1]
    escritas = [float(re.search(rf"  {n} \.+ (\d+\.\d\d) mm", texto)[1]) for n in nomes]
    total = float(re.search(r"RECALQUE TOTAL ESTIMADO +(\d+\.\d\d) mm", texto)[1])
    assert sum(escritas) == pytest.approx(total, abs=0.005 * (len(nomes) + 1))
    assert not [n for n in NOMES if n not in nomes and f"  {n} ." in texto]
    assert texto.count("abaixo de 2B\n") == len(r.parcelas_profundas)

    pdf = Espia()
    prancha_perfil(pdf, res, {"camadas": [
        {"z_topo": z0, "z_base": z1, "nome": c.nome, "tipo": c.tipo.value}
        for z0, z1, c in s.solo.perfil.limites()], "hf": 1.5}, "", "", "4/4")
    linhas = {}
    for x, y, txt in pdf.textos:
        if x >= 258:
            linhas.setdefault(y, []).append(txt)
    inicio, fim = (next(i for i, linha in enumerate(linhas.values()) if t in linha)
                   for t in ("rec. (mm)", "Total"))
    *coluna, soma = [float(linha[-1])
                     for linha in list(linhas.values())[inicio + 1:fim + 1]]
    assert sum(coluna) == pytest.approx(soma, abs=0.005 * (len(coluna) + 1))
    assert soma == pytest.approx(total)
    assert len(coluna) <= 14        # o que cabe acima do quadro
    quadro = {linha[0]: linha[-1] for linha in linhas.values()}
    assert [float(quadro[n].split()[0]) for n in nomes if n in quadro] == escritas
    assert quadro["TOTAL estimado"].startswith(f"{total:.2f} mm")
