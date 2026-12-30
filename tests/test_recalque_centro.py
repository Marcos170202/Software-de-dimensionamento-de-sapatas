"""Recalque no centro da base: REQ-RECALQUE-01 e REQ-RECALQUE-02 (ruleset v24).

O recalque elástico é conferido contra uma integração numérica escrita aqui, a
partir das tensões e do deslocamento de Boussinesq para carga pontual, sem usar
as fórmulas fechadas do núcleo.
"""
from __future__ import annotations

import math
import random
from itertools import pairwise

import pytest

from calc_core.sapata_isolada.geotecnia import (
    Camada,
    PerfilGeotecnico,
    TipoSubstrato,
    acrescimo_tensao_centro,
)
from calc_core.sapata_isolada.recalques import (
    AnaliseRecalque,
    deslocamento_elastico_centro,
    profundidade_fim_adensamento,
    recalque_adensamento,
    recalque_elastico_por_camada,
    recalque_secundario,
    tempo_para_grau,
)

MM = 1000.0


# --------------------------------------------------------------------------- #
#  Integração numérica independente
# --------------------------------------------------------------------------- #
def _gauss(n):
    """Pontos e pesos de Gauss-Legendre em [−1; 1], por Newton."""
    pares = []
    for i in range(n):
        x = math.cos(math.pi * (i + 0.75) / (n + 0.5))
        for _ in range(100):
            p0, p1 = 1.0, x
            for k in range(2, n + 1):
                p0, p1 = p1, ((2 * k - 1) * x * p1 - (k - 1) * p0) / k
            dp = n * (x * p1 - p0) / (x * x - 1)
            passo = p1 / dp
            x -= passo
            if abs(passo) < 1e-15:
                break
        pares.append((x, 2 / ((1 - x * x) * dp * dp)))
    return pares


GAUSS = _gauss(24)


def integrar(f, x0, x1):
    meio, semi = (x0 + x1) / 2, (x1 - x0) / 2
    return semi * sum(w * f(meio + semi * x) for x, w in GAUSS)


def na_base(g, a, b):
    """Integral de g(raio até a borda) em volta do centro da base."""
    canto = math.atan2(b, a)
    return 4 * (integrar(lambda t: g(a / 2 / math.cos(t)), 0, canto)
                + integrar(lambda t: g(b / 2 / math.sin(t)), canto, math.pi / 2))


def W_numerico(a, b, z, nu):
    """Soma de w = (1 + ν)/(2πE)·[z²/R³ + 2(1 − ν)/R] das cargas pontuais."""
    def ate_a_borda(r_borda):
        return integrar(lambda r: r * (z * z / math.hypot(r, z) ** 3
                                       + 2 * (1 - nu) / math.hypot(r, z)),
                        0, r_borda)
    return (1 + nu) / (2 * math.pi) * na_base(ate_a_borda, a, b)


def deformacao(a, b, z, nu):
    """ε_z·E/q = σz − ν(σx + σy), somando as tensões de cargas pontuais. A
    troca r = z·tan(φ) mantém a conta regular junto da base."""
    def ate_a_borda(r_borda):
        def anel(phi):
            r = z * math.tan(phi)
            R = math.hypot(r, z)
            sz = 3 * z ** 3 / R ** 5
            sx_sy = 3 * r * r * z / R ** 5 - (1 - 2 * nu) * z / R ** 3
            return (sz - nu * sx_sy) * r * z / math.cos(phi) ** 2
        return integrar(anel, 0, math.atan2(r_borda, z))
    return na_base(ate_a_borda, a, b) / (2 * math.pi)


# --------------------------------------------------------------------------- #
#  Atalhos
# --------------------------------------------------------------------------- #
def areia(E=30000.0, nu=0.30, h=50.0, nome="Areia", **op):
    return Camada(nome, h, gamma_nat=0.0, Es=E, nu=nu, **op)


def rocha(h=5.0):
    return Camada("Rocha", h, TipoSubstrato.ROCHA)


def argila(h=20.0, nome="Argila", **op):
    return Camada(nome, h, TipoSubstrato.COESIVO,
                  **{"Cc": 0.30, "e0": 1.0, "OCR": 1.0, **op})


def analisar(camadas, a, b, q=200.0, base=0.0, **op):
    return AnaliseRecalque(PerfilGeotecnico(camadas), a, b, base, q,
                           **op).executar()


def rho_por_camada(camadas, a, b, q=200.0, base=0.0):
    return [None if rho is None else rho * MM
            for _, rho in recalque_elastico_por_camada(
                PerfilGeotecnico(camadas), a, b, base, q)]


def tem_alerta(r, trecho):
    return any(trecho in al for al in r.alertas)


# --------------------------------------------------------------------------- #
#  Fórmula elástica
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("nu", [0.0, 0.20, 0.30, 0.45, 0.50])
@pytest.mark.parametrize("a, b, z", [(2, 2, 0.0), (4, 2, 0.7), (2, 6, 3.0),
                                     (3, 1.5, 12.0)])
def test_deslocamento_confere_com_a_soma_de_cargas_pontuais(a, b, z, nu):
    assert deslocamento_elastico_centro(a, b, z, nu) == pytest.approx(
        W_numerico(a, b, z, nu), rel=1e-7)


@pytest.mark.parametrize("m, Iw", [(1, 1.122), (1.5, 1.358), (2, 1.532),
                                   (3, 1.783), (4, 1.964), (5, 2.105),
                                   (10, 2.544)])
def test_na_base_da_o_fator_de_influencia_do_centro(m, Iw):
    assert deslocamento_elastico_centro(m, 1.0, 0.0, 0.0) == pytest.approx(
        Iw, abs=6e-4)
    assert deslocamento_elastico_centro(1.0, m, 0.0, 0.3) == pytest.approx(
        0.91 * Iw, abs=6e-4)


def test_deslocamento_some_em_profundidade():
    assert deslocamento_elastico_centro(2.0, 2.0, 1e5, 0.3) < 2e-5


@pytest.mark.parametrize("a, b, z, nu", [
    (0.0, 2.0, 1.0, 0.3), (2.0, -1.0, 1.0, 0.3), (2.0, 2.0, -0.1, 0.3),
    (2.0, 2.0, 1.0, -0.01), (2.0, 2.0, 1.0, 0.51),
    (2.0, 2.0, 1.0, float("nan")), (float("nan"), 2.0, 1.0, 0.3)])
def test_deslocamento_recusa_dado_fora_do_dominio(a, b, z, nu):
    with pytest.raises(ValueError):
        deslocamento_elastico_centro(a, b, z, nu)


# --------------------------------------------------------------------------- #
#  Casos de aceitação
# --------------------------------------------------------------------------- #
CASOS = {
    "2x2": ([areia()], 2, 2, 11.890, [13.616], 1.726, 13.616),
    "4x2": ([areia()], 4, 2, 14.539, [18.585], 4.046, 18.585),
    "8x2": ([areia()], 8, 2, 15.844, [23.826], 7.982, 23.826),
    "4x2 nu 0,45": ([areia(nu=0.45)], 4, 2, 14.539, [16.288], 1.749, 16.288),
    "2x2 nu 0,50": ([areia(nu=0.50)], 2, 2, 11.890, [11.222], 0.0, 11.890),
    "3 camadas": ([areia(20e3, h=2), areia(40e3, h=3), areia(60e3)],
                  3, 2, 17.777, [12.445, 3.263, 1.912], 0.0, 17.777),
    "rocha a 3 m": ([areia(h=3), rocha()], 2, 2, 10.965, [9.472], 0.0, 10.965),
}


@pytest.mark.parametrize("caso", CASOS)
def test_casos_granulares(caso):
    camadas, a, b, hoje, parcelas, complemento, total = CASOS[caso]
    r = analisar(camadas, a, b)
    assert r.recalque_imediato_mm == pytest.approx(hoje, abs=6e-4)
    assert rho_por_camada(camadas, a, b) == pytest.approx(parcelas, abs=6e-4)
    assert r.recalque_complemento_elastico_mm == pytest.approx(complemento,
                                                               abs=1.1e-3)
    assert r.recalque_total_mm == pytest.approx(total, abs=6e-4)
    assert r.recalque_adensamento_profundo_mm == 0.0


@pytest.mark.parametrize("L, z_10, ate_2B, abaixo, fatias", [
    (2, 4.175, 153.47, 1.12, 1), (4, 5.837, 177.40, 13.73, 4),
    (8, 7.925, 188.37, 31.32, 8)])
def test_casos_de_argila(L, z_10, ate_2B, abaixo, fatias):
    r = analisar([argila()], L, 2, q=127.0, base=1.5)
    assert r.q_liquido == pytest.approx(100.0)
    assert profundidade_fim_adensamento(L, 2) == pytest.approx(z_10, abs=6e-4)
    assert r.recalque_adensamento_mm == pytest.approx(ate_2B, abs=6e-3)
    assert r.recalque_adensamento_profundo_mm == pytest.approx(abaixo, abs=6e-3)
    assert len(r.parcelas_profundas) == fatias
    assert r.recalque_total_mm == pytest.approx(ate_2B + abaixo, abs=0.012)
    assert r.recalque_complemento_elastico_mm == 0.0
    # as fatias começam em 2B, terminam em z_10 e não deixam vazio
    f = r.parcelas_profundas
    assert f[0].z_topo == pytest.approx(1.5 + 4.0)
    assert f[-1].z_base == pytest.approx(1.5 + z_10, abs=6e-4)
    for cima, baixo in pairwise(f):
        assert cima.z_base == pytest.approx(baixo.z_topo)
    assert all(p.z_base - p.z_topo <= 0.5 + 1e-9 for p in f)


@pytest.mark.parametrize("m, razao", [(1, 2.09), (1.5, 2.55), (2, 2.92),
                                      (3, 3.51), (4, 3.96), (5, 4.33),
                                      (10, 5.44)])
def test_profundidade_de_dez_por_cento(m, razao):
    z = profundidade_fim_adensamento(m * 1.7, 1.7)
    assert z / 1.7 == pytest.approx(razao, abs=6e-3)
    assert acrescimo_tensao_centro(80.0, m * 1.7, 1.7, z) == pytest.approx(
        8.0, rel=1e-9)
    assert profundidade_fim_adensamento(1.7, m * 1.7) == pytest.approx(z)


def test_profundidade_recusa_base_invalida():
    for a, b in ((0.0, 2.0), (2.0, -1.0)):
        with pytest.raises(ValueError):
            profundidade_fim_adensamento(a, b)


@pytest.mark.parametrize("nu", [0.0, 0.10, 0.20, 0.30, 0.40])
@pytest.mark.parametrize("m", [1, 1.3, 2, 3, 5, 7, 10])
def test_meio_homogeneo_chega_ao_valor_elastico(m, nu):
    """Erro de até 0,1 %, com a base enterrada e perfil curto ou longo."""
    B, q, E = 1.6, 150.0, 25000.0
    exato = q * W_numerico(m * B, B, 0.0, nu) / E * MM
    for h in (3.0, 9.0, 40.0):
        r = analisar([areia(E, nu, h=h)], m * B, B, q=q, base=1.2)
        assert r.recalque_total_mm == pytest.approx(exato, rel=1e-3)
        assert r.recalque_total_mm > r.recalque_imediato_mm


# --------------------------------------------------------------------------- #
#  Solo em camadas
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("nus", [(0.0, 0.0, 0.0), (0.20, 0.35, 0.40),
                                 (0.45, 0.10, 0.30)])
@pytest.mark.parametrize("a, b", [(2.0, 2.0), (4.5, 1.8)])
def test_camadas_ate_a_rocha_conferem_com_a_integral_da_deformacao(a, b, nus):
    base, q = 1.0, 180.0
    camadas = [areia(15e3, nus[0], h=2.5), areia(45e3, nus[1], h=3.0),
               areia(22e3, nus[2], h=5.0), rocha(), areia(1e3)]
    faixas = [(0.0, 1.5, 15e3), (1.5, 4.5, 45e3), (4.5, 9.5, 22e3)]
    esperado = []
    for (z0, z1, E), nu in zip(faixas, nus):
        cortes = [z0 + (z1 - z0) * k / 4 for k in range(5)]
        esperado.append(sum(integrar(lambda z, nu=nu: deformacao(a, b, z, nu),
                                     c0, c1)
                            for c0, c1 in pairwise(cortes)) * q / E * MM)
    obtido = rho_por_camada(camadas, a, b, q, base)
    assert obtido == pytest.approx(esperado, rel=1e-6)

    r = analisar(camadas, a, b, q=q, base=base)
    assert r.recalque_total_mm == pytest.approx(
        max(sum(esperado), r.recalque_imediato_mm), rel=1e-6)


def test_so_a_ultima_camada_segue_sem_fim():
    """O mesmo objeto repetido no perfil não pode ser tomado pela última."""
    c = areia(h=2.0)
    partido = rho_por_camada([c, c, c], 3, 2)
    inteiro = rho_por_camada([areia(h=6.0)], 3, 2)
    assert sum(partido) == pytest.approx(inteiro[0], rel=1e-12)
    assert partido[0] > partido[1] > 0


def test_argila_no_meio_fica_fora_do_recalque_elastico():
    camadas = [areia(h=2.0), argila(1.5), areia(h=10.0)]
    parcelas = rho_por_camada(camadas, 2, 2)
    W = [deslocamento_elastico_centro(2, 2, z, 0.3) * 200 / 30e3 * MM
         for z in (0.0, 2.0, 3.5)]
    assert parcelas == pytest.approx([W[0] - W[1], W[2]])


def test_complemento_desconta_so_o_imediato():
    """O adensamento da argila não abate o que falta do recalque elástico."""
    camadas = [areia(h=3.0), argila(0.5), areia(h=10.0)]
    r = analisar(camadas, 8, 2)
    assert r.recalque_adensamento_mm > 0
    falta = sum(rho_por_camada(camadas, 8, 2)) - r.recalque_imediato_mm
    assert falta > 1.0
    assert r.recalque_complemento_elastico_mm == pytest.approx(falta)


def test_areia_com_Cc_preenchido_continua_elastica():
    camadas = [areia(Cc=0.3, e0=1.0)]
    r = analisar(camadas, 8, 2)
    assert r.recalque_total_mm == pytest.approx(23.826, abs=6e-4)
    assert r.parcelas_profundas == []


@pytest.mark.parametrize("falta", ["Cc", "e0"])
def test_argila_sem_dado_de_adensamento_entra_como_elastica(falta):
    camadas = [areia(h=3.0), argila(20.0, Es=8000.0, nu=0.4, **{falta: None})]
    parcelas = rho_por_camada(camadas, 2, 2)
    assert len(parcelas) == 2
    assert parcelas[1] == pytest.approx(
        200 * deslocamento_elastico_centro(2, 2, 3.0, 0.4) / 8000 * MM)
    r = analisar(camadas, 4, 2)
    assert r.recalque_adensamento_profundo_mm == 0.0


def test_aterro_entra_como_camada_elastica():
    camadas = [areia(tipo=TipoSubstrato.ATERRO)]
    assert rho_por_camada(camadas, 2, 2) == pytest.approx([13.616], abs=6e-4)


# --------------------------------------------------------------------------- #
#  Adensamento abaixo de 2B
# --------------------------------------------------------------------------- #
def test_argila_toda_abaixo_de_2B_passa_a_contar():
    """8 × 2 m: 2B = 4 m, z_10 = 7,93 m. Argila de 5 a 6,2 m, em 3 fatias."""
    r = analisar([areia(h=5.0), argila(1.2, gamma_nat=16.0, OCR=1.5),
                  areia()], 8, 2)
    assert r.recalque_adensamento_mm == 0.0
    f = r.parcelas_profundas
    assert [(p.z_topo, p.z_base) for p in f] == [
        pytest.approx((5.0 + 0.4 * i, 5.4 + 0.4 * i)) for i in range(3)]
    esperado = 0.0
    for i in range(3):
        zm = 5.2 + 0.4 * i
        s = 16.0 * (zm - 5.0)
        ds = acrescimo_tensao_centro(200.0, 8, 2, zm)
        esperado += recalque_adensamento(0.4, 1.0, 0.30, 0.05, s, ds, 1.5 * s)
    assert r.recalque_adensamento_profundo_mm == pytest.approx(esperado * MM)


@pytest.mark.parametrize("espessura, fatias", [(2.7, 6), (2.0, 4), (0.4, 1)])
def test_fatias_profundas_tem_no_maximo_meio_metro(espessura, fatias):
    r = analisar([areia(h=5.0), argila(espessura), rocha()], 8, 2)
    assert len(r.parcelas_profundas) == fatias


def test_adensamento_profundo_para_na_primeira_rocha():
    fundo = [argila(1.0), rocha(0.5), argila(5.0)]
    r = analisar([areia(h=4.5), *fundo], 8, 2)
    assert [p.z_base for p in r.parcelas_profundas] == pytest.approx([5.0, 5.5])
    # rocha antes de 2B: nada abaixo dela entra
    r = analisar([areia(h=3.0), rocha(0.5), argila(9.0)], 8, 2)
    assert r.parcelas_profundas == []
    assert rho_por_camada([areia(h=3.0), rocha(0.5), areia()], 8, 2
                          ) == rho_por_camada([areia(h=3.0), rocha()], 8, 2)


def test_secundario_das_fatias_profundas_entra_no_secundario():
    op = {"cv": 3.0, "C_alpha": 0.02}
    r = analisar([argila(**op)], 8, 2)
    t95 = tempo_para_grau(0.95, 3.0, 10.0)
    ate_z10 = profundidade_fim_adensamento(8, 2)
    assert t95 < 50.0
    assert r.recalque_secundario_mm == pytest.approx(
        recalque_secundario(ate_z10, 1.0, 0.02, 50.0, t95) * MM, rel=1e-9)
    assert r.recalque_total_mm == pytest.approx(
        r.recalque_adensamento_mm + r.recalque_adensamento_profundo_mm
        + r.recalque_secundario_mm)


# --------------------------------------------------------------------------- #
#  O que não pode mudar
# --------------------------------------------------------------------------- #
def _perfil_sorteado(rng):
    camadas = []
    for i in range(rng.randint(1, 5)):
        tipo = rng.choice(list(TipoSubstrato))
        dados = {"Es": rng.uniform(3e3, 8e4), "nu": rng.uniform(0.0, 0.5),
                 "gamma_nat": rng.uniform(14, 20)}
        if tipo is TipoSubstrato.COESIVO and rng.random() < 0.8:
            dados |= {"Cc": rng.uniform(0.1, 0.6), "e0": rng.uniform(0.6, 1.8),
                      "OCR": rng.choice([1.0, 1.5, 3.0]),
                      "cv": rng.choice([None, 2.0]),
                      "C_alpha": rng.choice([None, 0.01])}
        camadas.append(Camada(f"C{i}", rng.uniform(0.6, 6.0), tipo, **dados))
    return PerfilGeotecnico(camadas, rng.choice([None, rng.uniform(0.5, 8.0)]))


def _soma_da_v23(perfil, a, b, base, q_liq):
    """Fatias de até 0,50 m até 2B, com a camada do meio da fatia [mm]."""
    fim = min(base + 2 * min(a, b), perfil.profundidade_total)
    n = max(1, math.ceil((fim - base) / 0.5))
    dz = (fim - base) / n
    imediato = adensamento = 0.0
    for i in range(n):
        zm = base + (i + 0.5) * dz
        c = perfil.camada_em(zm)
        ds = acrescimo_tensao_centro(q_liq, a, b, zm - base)
        if c.tipo is TipoSubstrato.ROCHA:
            continue
        if c.tipo is TipoSubstrato.COESIVO and c.Cc and c.e0:
            s = perfil.tensao_vertical_efetiva(zm)
            adensamento += recalque_adensamento(dz, c.e0, c.Cc, c.Cc / 6, s, ds,
                                                c.OCR * s)
        else:
            imediato += ds * dz / c.Es
    return imediato * MM, adensamento * MM


def test_perfis_sorteados_mantem_as_parcelas_e_nunca_reduzem_o_total():
    rng = random.Random(24)
    com_complemento = com_profundo = 0
    for _ in range(400):
        perfil = _perfil_sorteado(rng)
        base = rng.uniform(0.0, 0.8) * perfil.profundidade_total
        a, b = rng.uniform(0.8, 5.0), rng.uniform(0.8, 5.0)
        r = AnaliseRecalque(perfil, a, b, base, rng.uniform(50, 500)).executar()
        hoje = _soma_da_v23(perfil, a, b, base, r.q_liquido)
        assert (r.recalque_imediato_mm, r.recalque_adensamento_mm
                ) == pytest.approx(hoje, rel=1e-9, abs=1e-12)
        novas = (r.recalque_complemento_elastico_mm,
                 r.recalque_adensamento_profundo_mm)
        assert min(novas) >= 0.0
        assert r.recalque_total_mm == pytest.approx(
            sum(hoje) + sum(novas) + r.recalque_secundario_mm, rel=1e-9)
        assert r.recalque_total_mm >= sum(hoje) * (1 - 1e-12)
        assert r.aprovado is (r.recalque_total_mm <= 25.0)
        com_complemento += novas[0] > 0
        com_profundo += novas[1] > 0
    assert com_complemento > 50 and com_profundo > 20


def test_o_limite_e_comparado_com_o_total_das_cinco_parcelas():
    """15,8 mm até 2B e 23,8 mm no total: com limite de 20 mm, não passa."""
    assert not analisar([areia()], 8, 2, limite_recalque_mm=20.0).aprovado
    assert analisar([areia()], 8, 2, limite_recalque_mm=24.0).aprovado
    # e o adensamento profundo, sozinho, também reprova
    r = analisar([argila()], 8, 2, q=127.0, base=1.5, limite_recalque_mm=200.0)
    assert not r.aprovado
    assert r.recalque_adensamento_mm < 200.0


def test_sem_pressao_liquida_nao_ha_recalque():
    r = analisar([areia(h=2.0), argila(20.0)], 4, 2, q=0.0)
    assert r.recalque_total_mm == 0.0


def test_perfil_que_nao_chega_a_base_devolve_zeros():
    r = analisar([areia(h=1.0)], 2, 2, base=1.0)
    assert r.recalque_total_mm == 0.0
    assert r.recalque_complemento_elastico_mm == 0.0
    assert r.parcelas_profundas == []
    assert tem_alerta(r, "não cobre a profundidade da base")


# --------------------------------------------------------------------------- #
#  Alertas
# --------------------------------------------------------------------------- #
SEM_FIM = "sem fim"
SONDAGEM = "A sondagem termina em"


@pytest.mark.parametrize("camadas, a, alerta", [
    ([areia(h=3.0, nome="Areia fofa")], 2,
     ("Abaixo de 3.00 m, o cálculo repete a camada 'Areia fofa' sem fim. Se "
      "houver solo mais mole embaixo, o recalque é maior.")),
    ([argila(6.0)], 4, None),       # z_10 = 5,84 m: a argila cobre
    ([argila(5.5)], 4,              # passa de 2B, mas não chega a z_10
     ("A sondagem termina em 5.50 m, dentro da argila. O adensamento abaixo "
      "disso não foi calculado, e o recalque está subestimado.")),
    ([areia(h=3.0), rocha()], 2, None),
    ([argila(3.0), rocha()], 2, None),
    ([areia(h=3.0), rocha(), areia()], 2, None),    # parou na rocha
])
def test_alerta_do_fim_da_sondagem(camadas, a, alerta):
    r = analisar(camadas, a, 2)
    achados = [al for al in r.alertas if SEM_FIM in al or SONDAGEM in al]
    assert achados == ([alerta] if alerta else [])
    assert not tem_alerta(r, "podem estar subestimados")


@pytest.mark.parametrize("dados", [{}, {"Es": 0.0}, {"nspt": 0.0}])
def test_camada_funda_sem_modulo_avisa_e_nao_impede_a_analise(dados):
    """Antes, camada abaixo de 2B não era lida. Sem E_s nem N_SPT ela fica de
    fora com aviso, e o alerta de camada repetida sem fim não aparece."""
    fundo = Camada("Silte", 9.0, gamma_nat=0.0, **dados)
    r = analisar([areia(h=6.0), fundo], 8, 2)
    assert rho_por_camada([areia(h=6.0), fundo], 8, 2)[1] is None
    assert tem_alerta(r, "Sem E_s nem N_SPT: Silte. Ficou fora do recalque "
                         "elástico, que está subestimado.")
    assert not tem_alerta(r, SEM_FIM)
    com = analisar([areia(h=6.0), areia(h=9.0)], 8, 2)
    assert r.recalque_imediato_mm < r.recalque_total_mm < com.recalque_total_mm


@pytest.mark.parametrize("nu, escrito", [(0.6, "0.6"), (-0.1, "-0.1")])
def test_poisson_impossivel_e_recusado_com_o_nome_da_camada(nu, escrito):
    with pytest.raises(ValueError) as erro:
        analisar([areia(h=5.0), areia(nu=nu, nome="Areia funda")], 2, 2)
    assert str(erro.value) == (f"Camada 'Areia funda': coeficiente de Poisson "
                               f"{escrito} fora de 0 a 0,50.")


def test_poisson_so_e_conferido_em_camada_elastica_com_modulo():
    assert analisar([areia(nu=0.5)], 2, 2).recalque_total_mm > 0
    analisar([areia(h=5.0), argila(nu=0.6)], 2, 2)
    analisar([areia(h=5.0), Camada("Silte", 5.0, nu=0.6)], 2, 2)


def test_camada_sem_modulo_dentro_de_2B_e_erro():
    with pytest.raises(ValueError, match="informe Es ou nspt"):
        analisar([Camada("Areia", 9.0)], 2, 2, base=1.5)


# --------------------------------------------------------------------------- #
#  Tempos de adensamento (v25)
# --------------------------------------------------------------------------- #
def _sobre_argila(*camadas, areia_h=5.6):
    """4 × 2 m, base a 1,50 m, q_líq = 100 kPa: 2B em 5,50 m e z_10 em 7,34 m."""
    return analisar([Camada("Areia", areia_h, Es=30e3), *camadas], 4, 2,
                    q=127.0, base=1.5)


def test_argila_entre_2B_e_z_10_tem_o_tempo_na_tabela():
    r = _sobre_argila(argila(4.0, cv=2.0))
    assert r.recalque_adensamento_mm == 0.0
    assert r.recalque_adensamento_profundo_mm == pytest.approx(12.621, abs=6e-4)
    [(nome, t50, t90)] = r.tempos
    assert nome == "Argila"
    assert (t50, t90) == pytest.approx((0.393, 1.696), abs=6e-4)


def test_uma_linha_por_camada_na_ordem_do_perfil():
    """A primeira argila cruza 2B, a segunda vem depois: uma linha cada."""
    r = _sobre_argila(argila(1.5, "Argila A", cv=2.0),
                      argila(4.0, "Argila B", cv=1.0), areia_h=5.0)
    assert [nome for nome, *_ in r.tempos] == ["Argila A", "Argila B"]
    assert len(r.parcelas_profundas) > 2


@pytest.mark.parametrize("camadas, areia_h", [
    ([argila(4.0, cv=2.0)], 7.4),                       # abaixo de z_10
    ([rocha(0.5), argila(4.0, cv=2.0)], 5.6),           # depois da rocha
    ([argila(4.0)], 5.6),                               # sem c_v
    ([argila(4.0, cv=2.0, e0=None, Es=8e3)], 5.6),      # não adensa no cálculo
])
def test_sem_linha_quando_o_adensamento_nao_entra_ou_falta_c_v(camadas, areia_h):
    assert _sobre_argila(*camadas, areia_h=areia_h).tempos == []
