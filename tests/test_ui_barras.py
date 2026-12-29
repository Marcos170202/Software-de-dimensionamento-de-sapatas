"""As barras desenhadas: sem conflito entre si, dentro do concreto e com o
comprimento de corte do cálculo; e o pé dos arranques."""
from __future__ import annotations

import itertools

import pytest

pytest.importorskip("tkinter")

from calc_core.sapata_isolada import pranchas
from calc_core.sapata_isolada.acoes import gerar_combinacoes
from calc_core.sapata_isolada.sapata import (
    ArmaduraImposta,
    GeometriaImposta,
    OpcoesProjeto,
    Sapata,
)
from ui.completo import conferencia, exemplo, projeto
from ui.completo.folhas import Linha
from ui.completo.memorial_opcoes import OpcoesMemorial, gerar
from ui.completo.modelo import construir_modelo_visual
from ui.completo.peca import Peca

CASOS = {
    "exemplo": ({}, 0.15),
    "arranque reto": ({}, None),
    "barra grossa": ({"geometria_imposta": GeometriaImposta(2.4, 2.4, 0.8, 0.5),
                      "armaduras_impostas": {
                          "X": ArmaduraImposta(20.0, n_barras=14),
                          "Y": ArmaduraImposta(16.0, n_barras=20)}}, 0.25),
    "poucas barras": ({"armaduras_impostas": {
        "X": ArmaduraImposta(25.0, n_barras=3),
        "Y": ArmaduraImposta(10.0, n_barras=25)}}, 0.10),
}


def _calculado(opcoes: dict, pe: float | None):
    pilar, solo, concreto, aco, cobrimento, casos = exemplo.dados()
    s = Sapata(pilar, solo, concreto, aco, gerar_combinacoes(casos),
               cobrimento=cobrimento, opcoes=OpcoesProjeto(**opcoes))
    r = conferencia.dimensionar(s, pe_arranque=pe)
    return r, Peca(construir_modelo_visual(s, r, pe))


def _distancia(p1, q1, p2, q2) -> float:
    """Menor distância entre dois segmentos (Ericson, 5.1.9)."""
    def sub(a, b):
        return [x - y for x, y in zip(a, b, strict=True)]

    def esc(a, b):
        return sum(x * y for x, y in zip(a, b, strict=True))

    def lim(v):
        return min(1.0, max(0.0, v))
    d1, d2, r = sub(q1, p1), sub(q2, p2), sub(p1, p2)
    a, e, f, c, b = esc(d1, d1), esc(d2, d2), esc(d2, r), esc(d1, r), esc(d1, d2)
    if a < 1e-14 or e < 1e-14:
        return 9.0
    den = a * e - b * b
    s = lim((b * f - c * e) / den) if den > 1e-14 else 0.0
    t = (b * s + f) / e
    if not 0 <= t <= 1:
        t = lim(t)
        s = lim((b * t - c) / a)
    w = [r[i] + d1[i] * s - d2[i] * t for i in range(3)]
    return esc(w, w) ** 0.5


@pytest.mark.parametrize("caso", CASOS)
def test_nenhuma_barra_atravessa_outra(caso):
    _, peca = _calculado(*CASOS[caso])

    def caixa(b):
        return [(min(p[i] for p in b.pontos), max(p[i] for p in b.pontos))
                for i in range(3)]
    caixas = {id(b): caixa(b) for b in peca.barras}
    pior = 9.0
    for m, n in itertools.combinations(peca.barras, 2):
        minimo = (m.phi + n.phi) / 2
        if any(a0 > b1 + minimo or b0 > a1 + minimo for (a0, a1), (b0, b1) in
               zip(caixas[id(m)], caixas[id(n)], strict=True)):
            continue
        perto = min(_distancia(p, q, r, s)
                    for p, q in itertools.pairwise(m.pontos)
                    for r, s in itertools.pairwise(n.pontos))
        pior = min(pior, perto - minimo)
    assert -1e-6 < pior < 1e-6          # encostam, porque uma apoia na outra


@pytest.mark.parametrize("caso", CASOS)
def test_comprimento_por_fora_e_o_do_calculo_e_a_barra_fica_no_cobrimento(caso):
    res, peca = _calculado(*CASOS[caso])
    cob = peca.m["cobrimento"]
    for ar in res.armaduras:
        eixo = "XY".index(ar.direcao)
        lado = (peca.a, peca.b)[eixo]
        for b in (b for b in peca.barras if b.grupo == ar.direcao):
            corre, alturas = [p[eixo] for p in b.pontos], [p[2] for p in b.pontos]
            reto = max(corre) - min(corre) + b.phi
            dobra = b.pontos[0][2] - min(alturas) + b.phi / 2
            assert reto == pytest.approx(ar.comprimento_reto)
            assert dobra == pytest.approx(ar.gancho)
            assert reto + 2 * dobra == pytest.approx(ar.comprimento_barra)
            assert lado / 2 - max(corre) - b.phi / 2 == pytest.approx(cob)
            assert min(alturas) - b.phi / 2 >= peca.z_base + cob - 1e-9


def test_pe_do_arranque_apoia_na_malha_e_tem_o_comprimento_pedido():
    _, peca = _calculado({}, 0.15)
    pes = [b for b in peca.barras if b.grupo == "arranque"]
    assert len(pes) == 4
    for b in pes:
        (x0, y0, z0), (x1, y1, _) = b.pontos[0], b.pontos[-1]
        assert y0 == pytest.approx(y1)
        assert abs(x0) > abs(x1)                        # aponta para fora
        assert abs(x0 - x1) + b.phi / 2 == pytest.approx(0.15)
        assert z0 - b.phi / 2 == pytest.approx(peca.z_malha)


def test_avisa_quando_o_pe_ou_a_dobra_nao_cabem():
    res, _ = _calculado({}, 1.5)
    assert any("passa da borda" in a for a in res.alertas)
    res, _ = _calculado({"armaduras_impostas": {
        "X": ArmaduraImposta(25.0, n_barras=8)}}, 0.15)
    assert any("Direção X: a dobra" in a for a in res.alertas)
    res, _ = _calculado({}, 0.15)
    assert not any("não cabe" in a or "borda" in a for a in res.alertas)


@pytest.mark.parametrize("pe", [None, 0.2])
def test_projeto_guarda_o_pe(tmp_path, pe):
    pilar, solo, concreto, aco, cobrimento, casos = exemplo.dados()
    arquivo = tmp_path / "p.s7proj"
    projeto.salvar_projeto(arquivo, pilar, solo, concreto, aco, cobrimento, casos,
                           OpcoesProjeto(), pe_arranque=pe)
    assert projeto.carregar_projeto(arquivo)["pe_arranque"] == pe


@pytest.mark.parametrize("pe", [None, 0.2])
def test_memorial_e_prancha_mostram_o_pe_do_projeto(pe):
    pilar, solo, concreto, aco, cobrimento, casos = exemplo.dados()
    s = Sapata(pilar, solo, concreto, aco, gerar_combinacoes(casos),
               cobrimento=cobrimento, opcoes=OpcoesProjeto())
    r = conferencia.dimensionar(s, pe_arranque=pe)
    m = gerar(OpcoesMemorial(com_pranchas=True), s, r,
              construir_modelo_visual(s, r, pe), casos)
    texto = str(m.documento).replace("\\xa0", " ")
    assert ("20,0 cm" if pe else "sem pé (barra reta)") in texto
    folha = next(f for f in m.folhas.paginas if f.marcas
                 and f.marcas[0][0] == "Prancha de armação")
    linhas = [i for i in folha.itens if isinstance(i, Linha)
              and i.cor == pranchas.ACO and i.espessura == 0.45]
    dobrados = [i.pontos for i in linhas if len(i.pontos) == 3]
    assert len(dobrados) == (2 if pe else 0)
    if pe:
        (_, e, pe_e), (_, d, pe_d) = sorted(dobrados)
        assert pe_e[0] < e[0] < d[0] < pe_d[0]
        entre_eixos = pilar.ap - 2 * cobrimento
        assert (pe_d[0] - d[0]) / (d[0] - e[0]) == pytest.approx(pe / entre_eixos)
