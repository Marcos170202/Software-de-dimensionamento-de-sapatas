"""
envio_memorial.py
-----------------
Os quadros que cada etapa envia ao memorial. O memorial do núcleo continua
inteiro; estes entram depois dele, só os que o usuário enviou.

Tudo é lido da mesma `Sapata` e do mesmo resultado que estão na tela, a cada
cálculo: um quadro enviado nunca fica com o valor de um cálculo anterior.
"""
from __future__ import annotations

from collections.abc import Iterable, Sequence

from calc_core.sapata_isolada.acoes import CasoCarga
from calc_core.sapata_isolada.sapata import ResultadoSapata, Sapata

MODULOS = ("Geometria", "Cargas", "Solo", "Armaduras", "Resultados")
"""Na ordem das etapas 1 a 5 da janela."""

LARGURA = 82


def _linha(nome: str, valor: str) -> str:
    return f"  {(nome + ' ').ljust(34, '.')} {valor}"


def _quadro(cabecalho: Sequence[str], linhas: Iterable[Sequence[str]],
            larguras: Sequence[int]) -> list[str]:
    """Primeira coluna à esquerda, as outras à direita."""
    def montar(celulas: Sequence[str]) -> str:
        return "  " + "".join(
            c.ljust(n) if i == 0 else c.rjust(n)
            for i, (c, n) in enumerate(zip(celulas, larguras)))
    return [montar(cabecalho), *(montar(x) for x in linhas)]


def _geometria(sapata: Sapata, res: ResultadoSapata, _casos) -> list[str]:
    p, c, a = sapata.pilar, sapata.concreto, sapata.aco
    return [
        _linha("Origem das dimensões", "impostas pelo projetista"
               if res.modo_verificacao else "dimensionamento automático"),
        _linha("Sapata a x b x h", f"{res.a:.2f} x {res.b:.2f} x {res.h:.2f} m"),
        _linha("Altura da aba h_0", f"{res.h0:.2f} m"),
        _linha("Pilar a_p x b_p", f"{p.ap:.2f} x {p.bp:.2f} m"),
        _linha("Barras de arranque", f"Ø {p.phi_arranque_mm:g} mm"),
        _linha("Cobrimento nominal", f"{sapata.cobrimento * 100:g} cm"),
        _linha("Concreto", f"f_ck = {c.fck:g} MPa ; γ_c = {c.gamma_c:g}"),
        _linha("Aço", f"f_yk = {a.fyk:g} MPa ; γ_s = {a.gamma_s:g}"),
    ]


def _cargas(sapata: Sapata, _res, casos: Sequence[CasoCarga]) -> list[str]:
    def esforcos(e) -> list[str]:
        return [f"{v:.1f}" for v in (e.N, e.Mx, e.My, e.Hx, e.Hy)]

    cab = ("N [kN]", "Mx [kN.m]", "My [kN.m]", "Hx [kN]", "Hy [kN]")
    larguras = (26, 9, 12, 12, 10, 10)
    linhas = ["  Ações características:",
              *_quadro(("Ação", *cab),
                       [(c.nome, *esforcos(c.esforcos)) for c in casos], larguras)]
    variaveis = [c for c in casos if c.nome != "G"]
    if variaveis:
        linhas += ["", *(f"  {c.nome}: ψ_0 = {c.psi0:g} ; ψ_1 = {c.psi1:g} ; "
                         f"ψ_2 = {c.psi2:g}" for c in variaveis)]
    tipos: dict[str, list] = {}
    for comb in sapata.combinacoes:
        tipos.setdefault(comb.tipo.value, []).append(comb)
    for tipo, combs in tipos.items():
        linhas += ["", f"  Combinações {tipo}:",
                   *_quadro(("Combinação", *cab),
                            [(c.nome[:25], *esforcos(c.esforcos)) for c in combs],
                            larguras)]
    return linhas


def _solo(sapata: Sapata, _res, _casos) -> list[str]:
    s = sapata.solo
    linhas = [
        _linha("Tensão admissível σ_adm", f"{s.sigma_adm:g} kPa"),
        _linha("Cota da base h_f", f"{s.hf:.2f} m"),
        _linha("Peso específico γ_solo", f"{s.gamma_solo:g} kN/m³"),
        _linha("Ângulo de atrito φ'", f"{s.phi:g}°"),
        _linha("Coesão c'", f"{s.coesao:g} kPa"),
    ]
    if s.perfil is None:
        return [*linhas, "  Sem perfil de sondagem."]
    na = s.perfil.nivel_agua
    linhas += [_linha("Nível d'água", f"{na:.2f} m" if na is not None
                      else "não encontrado"), "",
               *_quadro(("Camada", "Tipo", "de [m]", "até [m]", "γ [kN/m³]",
                         "φ' [°]", "c' [kPa]", "N_SPT"),
                        [(c.nome[:19], c.tipo.value, f"{z0:.2f}", f"{z1:.2f}",
                          f"{c.gamma_nat:g}", f"{c.phi:g}", f"{c.coesao:g}",
                          "-" if c.nspt is None else f"{c.nspt:g}")
                         for z0, z1, c in s.perfil.limites()],
                        (20, 10, 8, 9, 11, 8, 9, 7))]
    return linhas


def _armaduras(_sapata, res: ResultadoSapata, _casos) -> list[str]:
    ok = {True: "OK", False: "NÃO OK"}
    dados = res.armaduras
    linhas = [
        ("Barras", [f"{x.n_barras} Ø {x.phi_mm:g} c/ {x.espacamento * 100:.0f} cm"
                    for x in dados]),
        ("Origem do arranjo", ["imposto" if x.imposta else "automático"
                               for x in dados]),
        ("Trecho reto [m]", [f"{x.comprimento_reto:.2f}" for x in dados]),
        ("Dobra em cada ponta [cm]", [f"{x.gancho * 100:.0f}" for x in dados]),
        ("Comprimento de corte [m]", [f"{x.comprimento_barra:.2f}"
                                      for x in dados]),
        ("Peso [kg]", [f"{x.peso_total:.1f}" for x in dados]),
        ("As adotada [cm²]", [f"{x.As_adot * 1e4:.2f}" for x in dados]),
        ("As efetiva [cm²]", [f"{x.As_efetiva * 1e4:.2f}" for x in dados]),
        ("Espaçamento", [ok[x.espacamento_ok] for x in dados]),
        ("Ancoragem", [ok[x.ancoragem_ok] for x in dados]),
    ]
    return _quadro(("", *(f"Direção {x.direcao}" for x in dados)),
                   [(nome, *v) for nome, v in linhas], (28, *(24 for _ in dados)))


def _resultados(_sapata, res: ResultadoSapata, _casos,
                utilizacao: Sequence[tuple] = ()) -> list[str]:
    linhas = _quadro(
        ("Verificação", "Atuante", "Limite", "", "Situação"),
        [(f"{grupo.split(' (')[0]}: {nome}"[:45], f"{valor:.4g}",
          f"{limite:.4g}", unidade, "OK" if ok else "NÃO OK")
         for grupo, nome, valor, limite, unidade, ok in utilizacao],
        (46, 9, 9, 7, 10))
    if res.reprovacoes:
        linhas += ["", "  Não atende:", *(f"  - {r}" for r in res.reprovacoes)]
    return linhas


_QUADROS = {"Geometria": _geometria, "Cargas": _cargas, "Solo": _solo,
            "Armaduras": _armaduras}


def anexo(enviados: Iterable[str], sapata: Sapata, res: ResultadoSapata,
          casos: Sequence[CasoCarga], utilizacao: Sequence[tuple]) -> str:
    """Texto dos quadros enviados, na ordem das etapas; vazio se não há."""
    pedidos = set(enviados)
    enviados = [m for m in MODULOS if m in pedidos]
    if not enviados:
        return ""
    linhas = ["", "ANEXO - QUADROS ENVIADOS DAS ETAPAS", "=" * LARGURA]
    for i, modulo in enumerate(enviados, start=1):
        linhas += ["", f"A{i}. {modulo.upper()}", "-" * LARGURA]
        linhas += (_resultados(sapata, res, casos, utilizacao)
                   if modulo == "Resultados"
                   else _QUADROS[modulo](sapata, res, casos))
    return "\n".join([*linhas, ""])
