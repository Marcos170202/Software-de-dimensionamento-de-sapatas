"""Casos extremos do núcleo: sem armadura, arrancamento, lados travados, sapata
flexível e o texto de cada reprovação."""
import math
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
    gerar_memorial_pdf,
    memorial,
)
from calc_core.sapata_isolada.acoes import TipoCombinacao
from calc_core.sapata_isolada.momentos import campo_momentos
from calc_core.sapata_isolada.pranchas import FATIAS_NA_TABELA, prancha_perfil
from calc_core.sapata_isolada.recalques import AnaliseRecalque
from tests.test_base_que_levanta import SEM_EQUILIBRIO, cargas, sapata
from tests.test_recalque_escrito import Espia

RARA = TipoCombinacao.ELS_RARA


def caso(a, b, h, elu, els, **op):
    return sapata([*cargas(*elu), *cargas(*els, tipo=RARA)], a, b, h, **op)


def automatica(elu, els, **op):
    return caso(0, 0, 0, elu, els, geometria_imposta=None, **op).dimensionar()


# --------------------------------------------------------------------------- #
#  Pranchas sem armadura
# --------------------------------------------------------------------------- #
MODELO = {"at": 0.5, "bt": 0.4, "ap": 0.4, "bp": 0.3, "hf": 1.5, "cobrimento": 0.05,
          "camadas": [], "nivel_agua": None}


@pytest.mark.parametrize("esforcos, folhas", [
    (Esforcos(N=120, My=200), ["FÔRMAS", "PERFIL", "MEMORIAL"]),
    (Esforcos(N=-300), ["FÔRMAS", "PERFIL", "MEMORIAL"]),
    (Esforcos(My=30), ["FÔRMAS", "PERFIL", "MEMORIAL"]),
    (Esforcos(N=300), ["FÔRMAS", "ARMAÇÃO", "MOMENTOS", "PERFIL", "MEMORIAL"]),
])
def test_pranchas_pulam_o_que_nao_tem_armadura(esforcos, folhas, tmp_path,
                                               monkeypatch):
    espia = Espia()
    monkeypatch.setattr("calc_core.sapata_isolada.pranchas.PDF", lambda _: espia)
    s = caso(1.4, 1.4, 0.6, [esforcos], [esforcos], sigma_adm=250.0)
    res = s.dimensionar()
    assert bool(res.armaduras) == ("ARMAÇÃO" in folhas)
    gerar_memorial_pdf(str(tmp_path / "m.pdf"), s, res, MODELO)
    textos = [t for *_, t in espia.textos]
    titulos = [t for t in dict.fromkeys(textos) if t.startswith("SAPATA ISOLADA — ")]
    assert len(titulos) == len(folhas)
    assert all(f in t for f, t in zip(folhas, titulos, strict=True))
    # a numeração fecha com o que foi desenhado
    numeros = [t.split()[1].split("/") for t in textos
               if re.fullmatch(r"Folha \d+/\d+", t)]
    assert [int(n) for n, _ in numeros] == list(range(1, len(numeros) + 1))
    assert {int(total) for _, total in numeros} == {len(numeros)}
    assert (tmp_path / "m.pdf").stat().st_size > 1000


# --------------------------------------------------------------------------- #
#  Pilar que não comprime a sapata (REQ-BASE-08)
# --------------------------------------------------------------------------- #
TRACIONA = ("{}: o pilar traciona a sapata com {} kN. Flexão, cortante e punção para "
            "cima não foram calculados: faltam a armadura superior e a ancoragem do "
            "pilar à tração.")
SO_MOMENTO = ("{}: o pilar passa momento à sapata sem comprimi-la. Flexão e cortante "
              "para cima não foram calculados: falta a armadura superior.")
ARRANCA = "{}: a carga total arranca a sapata, sem compressão no solo."


def exemplo(casos, *geometria, **op):
    """Sapata com os dados do exemplo da interface."""
    solo = Solo(250.0, 18.0, 1.5, 32.0, perfil=PerfilGeotecnico([
        Camada("Areia", 11.0, TipoSubstrato.GRANULAR, Es=60e3)]))
    if geometria:
        op["geometria_imposta"] = GeometriaImposta(*geometria)
    return Sapata(Pilar(0.20, 0.50, phi_arranque_mm=16.0), solo, Concreto(30.0),
                  Aco(500.0), gerar_combinacoes(casos), 0.045, OpcoesProjeto(**op))


def G(N, My=0.0):
    return CasoCarga("G", Esforcos(N=N, My=My))


def W(N, My=0.0):
    return CasoCarga.vento("W", Esforcos(N=N, My=My))


@pytest.mark.parametrize("casos, geometria, nomes, linhas", [
    ([G(200), W(-400, 30)], (), ["1.4G + 1.4*W", "ELU-est W"],
     [TRACIONA.format("ELU-est W", "360,0")]),
    ([G(60), W(-150)], (3, 3, 1), ["1.4G + 1.4*W", "ELU-est W"],
     [TRACIONA.format("ELU-est W", "150,0")]),
    ([G(200), W(-150)], (2, 2, 0.6), ["ELU-est W"],
     [TRACIONA.format("ELU-est W", "10,0")]),
    ([G(140), W(-100)], (2, 2, 0.6), [], []),
    ([G(140), W(-100, 30)], (2, 2, 0.6), ["ELU-est W"],
     [SO_MOMENTO.format("ELU-est W")]),
    ([G(-300)], (1.4, 1.4, 0.6), ["ELU-G"],
     [TRACIONA.format("ELU-G", "420,0"), ARRANCA.format("ELS-G")]),
], ids=range(1, 7))
def test_aceite_do_pilar_sem_compressao(casos, geometria, nomes, linhas):
    s = exemplo(casos, *geometria)
    res = s.dimensionar()
    assert res.pilar_sem_compressao == nomes
    assert res.reprovacoes == linhas
    assert res.aprovado is (not linhas) and res.convergiu
    if not geometria:
        assert (res.a, res.b, res.h) == (3.85, 1.85, 1.25)
    puxadas = [-c.esforcos.N for c in s.combs_elu if c.nome in nomes]
    assert res.tracao_do_pilar == pytest.approx(max(puxadas, default=0.0), abs=1e-6)
    assert res.combinacao_da_tracao == (nomes[-1] if res.tracao_do_pilar else "")
    assert bool(res.armaduras) is any(c.esforcos.N > 1e-6 for c in s.combs_elu)
    assert bool(res.puncao) is bool(res.armaduras)

    texto = " ".join(memorial(res, s).split())
    superior = "A armadura superior, para as combinações {}, não foi calculada."
    assert (superior.format("com o pilar tracionado") in texto) is (
        "traciona" in " ".join(linhas))
    assert (superior.format("sem compressão do pilar") in texto) is (
        "sem comprimi-la" in " ".join(linhas))
    assert ("Os arranques foram verificados só à compressão." in texto) is (
        res.tracao_do_pilar > 0)


def test_a_tracao_nao_muda_o_que_as_outras_combinacoes_dao():
    com = exemplo([G(60), W(-150)], 3, 3, 1).dimensionar()
    sem = exemplo([G(60), W(150)], 3, 3, 1).dimensionar()     # os mesmos N, sem sinal
    assert [ar.As_adot for ar in com.armaduras] == [ar.As_adot for ar in sem.armaduras]
    assert len(com.armaduras) == 2


@pytest.mark.parametrize("reacao", ["rigido", "elastico", "grelha", "envoltoria"])
@pytest.mark.parametrize("metodo", ["face_pilar", "bastos_ceb70"])
def test_automatico_sem_nenhuma_compressao(reacao, metodo):
    """Serviço comprimido e nenhuma combinação última: não aumenta h nem reclama."""
    puxa, apoia = Esforcos(N=-50, My=10), Esforcos(N=300)
    res = automatica([puxa], [apoia], modelo_reacao=reacao, metodo_momento=metodo)
    base = automatica([apoia], [apoia])
    assert (res.a, res.b) == (base.a, base.b) and res.h <= base.h
    assert res.convergiu and res.armaduras == [] and res.puncao == []
    assert res.reprovacoes[0] == TRACIONA.format("ELU 1", "50,0")
    assert not any("convergiu" in t for t in [*res.reprovacoes, *res.alertas])


def test_resto_de_arredondamento_conta_como_zero():
    """1,4·100 − 140 pode sobrar 3e-14: não é compressão nem tração."""
    boa = Esforcos(N=300)
    for resto in (3e-14, -3e-14, 9e-7, -9e-7):
        res = caso(2, 2, 0.6, [boa, Esforcos(N=resto)], [boa]).dimensionar()
        assert res.aprovado and res.pilar_sem_compressao == []
        for momento in (Esforcos(N=resto, Hx=5), Esforcos(N=resto, Mx=5)):
            for metodo in ("face_pilar", "bastos_ceb70"):
                res = caso(2, 2, 0.6, [boa, momento], [boa],
                           metodo_momento=metodo).dimensionar()
                assert res.reprovacoes == [SO_MOMENTO.format("ELU 2")]
                assert res.sem_equilibrio == [] and res.tracao_do_pilar == 0.0
        # nada comprime: o mapa de momentos fica vazio, sem erro
        s = caso(2, 2, 0.6, [Esforcos(N=resto, My=5)], [boa])
        assert len(campo_momentos(s, s.dimensionar()).x) == 1


def test_sem_carga_nenhuma_nao_reprova():
    res = caso(2, 2, 0.6, [Esforcos()], [Esforcos(N=300)]).dimensionar()
    assert res.pilar_sem_compressao == [] and res.reprovacoes == []


def test_menor_N_escolhe_a_combinacao_e_o_empate_fica_com_a_primeira():
    elu = [Esforcos(N=300), Esforcos(N=-10), Esforcos(N=-90.0), Esforcos(N=-90.0 - 1e-9),
           Esforcos(My=5)]
    res = caso(2, 2, 0.6, elu, [Esforcos(N=300)]).dimensionar()
    assert res.reprovacoes == [TRACIONA.format("ELU 3", "90,0")]
    assert res.pilar_sem_compressao == ["ELU 2", "ELU 3", "ELU 4", "ELU 5"]


def test_pilar_sem_compressao_basta_para_reprovar_e_vem_antes():
    e = Esforcos(N=300)
    res = caso(2, 2, 0.6, [e], [e]).dimensionar()
    assert res.aprovado and res.pilar_sem_compressao == []
    res.pilar_sem_compressao = ["ELU 2"]
    assert not res.aprovado
    res = caso(3, 2, 0.6, [e, Esforcos(N=300, My=600), Esforcos(N=-1)], [e]).dimensionar()
    assert res.reprovacoes[:2] == [TRACIONA.format("ELU 3", "1,0"),
                                   SEM_EQUILIBRIO.format("ELU 2")]


def test_pilar_tracionado_nao_culpa_os_lados_travados():
    puxa, apoia = Esforcos(N=-50), Esforcos(N=100)
    res = automatica([apoia, puxa], [apoia], travar_a=1.2, travar_b=1.3, sigma_adm=250.0)
    assert not any("travados" in r for r in res.reprovacoes)


# --------------------------------------------------------------------------- #
#  Estabilidade
# --------------------------------------------------------------------------- #
def fatores(e):
    return e.fs_deslizamento, e.fs_tombamento_x, e.fs_tombamento_y


@pytest.mark.parametrize("puxa", [Esforcos(N=-300), Esforcos(N=-300, Hx=50, Mx=20)])
def test_sem_compressao_no_solo_os_fatores_sao_zero(puxa):
    s = exemplo([CasoCarga("G", puxa)], 1.4, 1.4, 0.6, 0.6)
    res = s.dimensionar()
    assert res.tensoes[0].N_total == pytest.approx(-240.5, abs=0.05)
    e, = res.estabilidade
    assert fatores(e) == (0.0, 0.0, 0.0) and e.ok is False
    assert res.reprovacoes[1:] == [ARRANCA.format("ELS-G")]
    texto = " ".join(memorial(res, s).split())
    assert ("A combinação mais desfavorável é ELS-G. Nela a carga total arranca a "
            "sapata: não há apoio que resista ao deslizamento nem ao tombamento." in texto)


def test_so_a_combinacao_que_arranca_tem_fator_zero():
    v = CasoCarga.vento("V", Esforcos(My=10))
    for casos, n in (([G(60), W(-150)], 1), ([G(60), W(-150), v], 2)):
        res = exemplo(casos, 1.4, 1.4, 0.6, 0.6).dimensionar()
        nulas = [e for e in res.estabilidade if not e.ok]
        assert len(nulas) == n and all(fatores(e) == (0.0, 0.0, 0.0) for e in nulas)
        assert all(min(fatores(e)) > 1.5 for e in res.estabilidade if e.ok)
        assert res.estabilidade[0].ok       # ELS-G
        assert not any("Estabilidade" in r for r in res.reprovacoes)
    res = exemplo([G(60), W(-150)], 1.4, 1.4, 0.6, 0.6).dimensionar()
    assert res.tensoes[1].N_total == pytest.approx(-30.5, abs=0.05)
    assert fatores(res.estabilidade[2]) == (math.inf, math.inf, math.inf)


def test_outra_combinacao_instavel_continua_com_a_linha_dela():
    res = caso(1.4, 1.4, 0.6, [Esforcos(N=300)],
               [Esforcos(N=-300), Esforcos(N=120, My=200)]).dimensionar()
    linhas = [r for r in res.reprovacoes if "Estabilidade" in r or "arranca" in r]
    assert linhas == [ARRANCA.format("ELS_RARA 1"),
                      "Estabilidade em ELS_RARA 2: FS tombamento 0,62."]


@pytest.mark.parametrize("esforcos, texto", [
    (Esforcos(N=120, My=200), "FS tombamento {t}."),
    (Esforcos(N=120, Hx=90), "FS deslizamento {d} e tombamento {t}."),
])
def test_reprovacao_da_estabilidade_sem_inf_e_com_virgula(esforcos, texto):
    res = caso(1.4, 1.4, 0.6, [Esforcos(N=300)], [esforcos]).dimensionar()
    e, = res.estabilidade
    linha, = (r for r in res.reprovacoes if r.startswith("Estabilidade"))
    t = f"{min(e.fs_tombamento_x, e.fs_tombamento_y):.2f}".replace(".", ",")
    d = f"{e.fs_deslizamento:.2f}".replace(".", ",")
    assert linha == "Estabilidade em ELS_RARA 1: " + texto.format(t=t, d=d)
    assert not any("inf" in r for r in res.reprovacoes)


# --------------------------------------------------------------------------- #
#  Lados travados e sapata flexível
# --------------------------------------------------------------------------- #
TRAVADOS = ("Os dois lados estão travados, em 1,20 m e 1,30 m: a base não pode crescer "
            "para atender ao solo.")


@pytest.mark.parametrize("esforcos", [Esforcos(N=2000), Esforcos(N=300, Mx=100, My=100),
                                      Esforcos(N=300, My=300)])
def test_dois_lados_travados_nao_mudam_e_o_motivo_aparece(esforcos):
    res = automatica([esforcos], [esforcos], sigma_adm=150.0, travar_a=1.2,
                     travar_b=1.3)
    assert (res.a, res.b) == (1.2, 1.3) and not res.aprovado
    assert res.reprovacoes.count(TRAVADOS) == 1
    assert not any("trave dimensões" in al for al in res.alertas)


def test_dois_lados_travados_que_atendem():
    e = Esforcos(N=100)
    res = automatica([e], [e], travar_a=1.2, travar_b=1.3, sigma_adm=250.0)
    assert (res.a, res.b) == (1.2, 1.3) and TRAVADOS not in res.reprovacoes
    assert all(t.ok for t in res.tensoes)


def test_geometria_imposta_nao_fala_de_lado_travado():
    e = Esforcos(N=2000)
    res = caso(1.2, 1.3, 0.6, [e], [e], sigma_adm=150.0, travar_a=1.2,
               travar_b=1.3).dimensionar()
    assert not res.aprovado and TRAVADOS not in res.reprovacoes


def test_so_por_ser_flexivel_tem_motivo_escrito():
    e = Esforcos(N=300)
    res = caso(3, 2, 0.6, [e], [e]).dimensionar()
    assert not res.rigida and not res.aprovado
    assert res.reprovacoes == [("Sapata flexível: a altura de 0,60 m é menor que os "
                                "0,87 m da sapata rígida.")]
    assert caso(3, 2, 0.9, [e], [e]).dimensionar().reprovacoes == []


# --------------------------------------------------------------------------- #
#  Escolhas que nenhum teste segurava
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("molas, grelha, nome", [(900, 700, "elastico"),
                                                 (700, 900, "grelha")])
def test_envoltoria_fica_com_o_modelo_de_maior_momento(molas, grelha, nome):
    class Reacao:
        momento_face = molas / 2.0

    class Grelha:
        mx_face = my_face = grelha / 2.0
    s = caso(2, 2, 0.6, [Esforcos(N=300)], [Esforcos(N=300)],
             modelo_reacao="envoltoria")
    s.a = s.b = 2.0
    s.reacoes, s.grelha = {"X": Reacao}, Grelha
    m = s._momento_projeto("X", 800.0)
    assert (m.Md, m.modelo, m.comparado, m.governa) == (900, 900, nome, nome)
    m = s._momento_projeto("X", 950.0)
    assert (m.Md, m.modelo, m.comparado, m.governa) == (950, 900, nome, "rigido")


def test_automatico_nao_aceita_so_parte_das_combinacoes_em_equilibrio():
    """A outra combinação dá armadura, e a planta já atende ao serviço."""
    boa, ruim = Esforcos(N=400), Esforcos(N=400, My=400)
    res = automatica([boa, ruim], [boa])
    assert res.convergiu and res.sem_equilibrio == [] and res.a > 2.0
    res = automatica([boa, ruim], [boa], travar_a=1.0, travar_b=1.0)
    assert res.armaduras and res.sem_equilibrio == ["ELU 2"]
    assert not res.convergiu
    assert res.reprovacoes[0] == SEM_EQUILIBRIO.format("ELU 2")


def test_aviso_do_teto_cala_quando_o_modelo_governa(monkeypatch):
    """O aviso fala do momento linear: não vale se M_d veio das molas."""
    s = caso(3, 2, 0.9, [Esforcos(N=1000, Mx=700, My=1050)], [Esforcos(N=1000)])
    limitados = [al for al in s.dimensionar().alertas if "foi limitado" in al]
    assert len(limitados) == 2
    adotar = s._momento_projeto

    def modelo_governa_em_x(direcao, linear):
        m = adotar(direcao, linear)
        return m._replace(Md=1.5 * linear) if direcao == "X" else m
    monkeypatch.setattr(s, "_momento_projeto", modelo_governa_em_x)
    assert [al for al in s.dimensionar().alertas if "foi limitado" in al] == [
        limitados[1]]
    assert limitados[1].startswith("Direção Y")


def test_sem_teto_atuando_nao_ha_aviso():
    s = caso(3, 2, 0.9, [Esforcos(N=1000, Mx=300, My=600)], [Esforcos(N=1000)])
    res = s.dimensionar()
    assert s._plano_elu(s.combs_elu[0], 3, 2, 0.9).fracao_comprimida < 1.0
    assert not any("foi limitado" in al for al in res.alertas)


@pytest.mark.parametrize("troca", [False, True])
@pytest.mark.parametrize("parcela, obliqua", [(0.019, False), (0.021, True)])
def test_corte_de_dois_centesimos_no_criterio_de_area(parcela, obliqua, troca):
    """6e/L até 0,02 numa direção: triângulo na outra; acima, Meyerhof."""
    a, b, N = 3.0, 3.0, 1000.0
    grande, pequeno = 0.9 * N, parcela * N * b / 6.0
    Mx, My = (grande, pequeno) if troca else (pequeno, grande)
    s = caso(a, b, 0.9, [Esforcos(N=N)], [Esforcos(N=N, Mx=Mx, My=My)])
    s._peso_proprio = lambda *_: 0.0
    t = s._estado_tensao(s.combs_els[0], a, b, 0.9, 0.3)
    triangulo = 3.0 * (a / 2 - 0.9) * b
    meyerhof = (a - 1.8) * (b - 2 * pequeno / N)
    assert t.area_comprimida == pytest.approx(meyerhof if obliqua else triangulo)
    linha, = (r for r in s.dimensionar().reprovacoes if r.startswith("Base comprimida"))
    assert ("Meyerhof" in linha) is obliqua


@pytest.mark.parametrize("cargas_kN", [(1000, 1200, 1100), (1200, 1000, 1100)])
def test_tensao_media_cita_a_pior_combinacao(cargas_kN):
    s = caso(3, 2, 0.9, [Esforcos(N=100)], [Esforcos(N=N) for N in cargas_kN],
             sigma_adm=150.0)
    s._peso_proprio = lambda *_: 0.0
    linha, = (r for r in s.dimensionar().reprovacoes if r.startswith("Tensão média"))
    n = cargas_kN.index(1200) + 1
    assert linha == (f"Tensão média no solo: 200 kPa contra 150 kPa admitidos "
                     f"(ELS_RARA {n}).")


@pytest.mark.parametrize("fatias, inteiras", [(12, 12), (13, 11), (20, 11)])
def test_tabela_da_prancha_mostra_doze_linhas_de_fatias(fatias, inteiras):
    camadas = [Camada("Areia", 0.5 * fatias + 1.5, TipoSubstrato.GRANULAR, Es=30e3),
               Camada("Rocha", 5.0, TipoSubstrato.ROCHA)]
    lado = 0.25 * fatias
    s = caso(lado, lado, 0.9, [Esforcos(N=300)], [Esforcos(N=300)])
    res = s.dimensionar()
    res.recalques = r = AnaliseRecalque(PerfilGeotecnico(camadas), lado, lado, 1.5,
                                        100.0).executar()
    assert len(r.parcelas) == fatias and FATIAS_NA_TABELA == 12
    pdf = Espia()
    prancha_perfil(pdf, res, {**MODELO, "camadas": [
        {"z_topo": 0.0, "z_base": camadas[0].espessura, "nome": "Areia",
         "tipo": "granular"}]}, "", "", "3/3")
    nomes = [t for x, _, t in pdf.textos if x == 259.5]
    assert nomes.count("Areia") == inteiras
    resto = [t for t in nomes if t.startswith("Outras")]
    assert resto == ([f"Outras {fatias - inteiras} fatias"] if fatias > 12 else [])
    assert math.isfinite(r.recalque_total_mm)
