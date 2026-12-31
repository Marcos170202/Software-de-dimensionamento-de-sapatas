"""
envio_memorial.py
-----------------
Os quadros que cada etapa envia ao memorial, como anexos. O corpo do memorial já
traz o essencial; estes trazem a etapa inteira, só das que o usuário enviou.

Tudo é lido da mesma `Sapata` e do mesmo resultado que estão na tela, a cada
cálculo: um quadro enviado nunca fica com o valor de um cálculo anterior.
"""
from __future__ import annotations

import math
from collections.abc import Collection, Sequence

from calc_core.sapata_isolada.acoes import CasoCarga
from calc_core.sapata_isolada.sapata import ResultadoSapata, Sapata

from .documento import SITUACAO, Capitulo, Lista, Paragrafo, Tabela
from .leitura import _utilizacao, cargas_sem_calculo, outros_motivos
from .texto_numeros import combinacao, decimais, n, u

MODULOS = ("Geometria", "Cargas", "Solo", "Armaduras", "Resultados")
"""Na ordem das etapas 1 a 5 da janela."""

_ESFORCOS = ("N [kN]", "M_x [kN·m]", "M_y [kN·m]", "H_x [kN]", "H_y [kN]")


def esforcos(e) -> tuple[str, ...]:
    return tuple(n(v, 1) for v in (e.N, e.Mx, e.My, e.Hx, e.Hy))


def _geometria(sapata: Sapata, res: ResultadoSapata, _casos) -> list:
    p, c, a = sapata.pilar, sapata.concreto, sapata.aco
    return [Tabela("Dados da etapa Geometria", ("Grandeza", "Valor"), (
        ("Origem das dimensões", "Impostas pelo projetista"
         if res.modo_verificacao else "Dimensionamento automático"),
        ("Sapata a × b × h", f"{n(res.a)} × {n(res.b)} × {u(res.h, 2, 'm')}"),
        ("Altura da aba h_0", u(res.h0, 2, "m")),
        ("Pilar a_p × b_p", f"{n(p.ap)} × {u(p.bp, 2, 'm')}"),
        ("Barras de arranque", f"Ø {n(p.phi_arranque_mm, 1)} mm"),
        ("Cobrimento nominal", u(sapata.cobrimento * 100, 1, "cm")),
        ("Concreto", f"f_ck = {u(c.fck, 0, 'MPa')}; γ_c = {n(c.gamma_c)}"),
        ("Aço", f"f_yk = {u(a.fyk, 0, 'MPa')}; γ_s = {n(a.gamma_s)}")),
        (62, 70))]


def _cargas(sapata: Sapata, _res, casos: Sequence[CasoCarga]) -> list:
    larguras = (50, 20, 24, 24, 21, 21)
    blocos: list = [Tabela(
        "Ações características", ("Caso", *_ESFORCOS),
        [(c.nome, *esforcos(c.esforcos)) for c in casos], larguras)]
    variaveis = [c for c in casos if c.nome != "G"]
    if variaveis:
        blocos.append(Tabela(
            "Fatores de combinação e de redução", ("Caso", "ψ_0", "ψ_1", "ψ_2"),
            [(c.nome, n(c.psi0), n(c.psi1), n(c.psi2)) for c in variaveis],
            (40, 24, 24, 24)))
    tipos: dict[str, list] = {}
    for comb in sapata.combinacoes:
        tipos.setdefault(comb.tipo.value, []).append(comb)
    blocos += [Tabela(f"Combinações {tipo}", ("Combinação", *_ESFORCOS),
                      [(combinacao(c.nome), *esforcos(c.esforcos))
                       for c in combs], larguras) for tipo, combs in tipos.items()]
    return blocos


def _solo(sapata: Sapata, _res, _casos) -> list:
    s = sapata.solo
    blocos: list = [Tabela("Dados da etapa Solo", ("Grandeza", "Valor"), (
        ("Tensão admissível σ_adm", u(s.sigma_adm, 1, "kPa")),
        ("Cota da base h_f", u(s.hf, 2, "m")),
        ("Peso específico γ_solo", u(s.gamma_solo, 1, "kN/m³")),
        ("Ângulo de atrito φ'", u(s.phi, 1, "°")),
        ("Coesão c'", u(s.coesao, 1, "kPa")),
        ("Nível d'água", "Sem perfil de sondagem" if s.perfil is None
         else "Não encontrado" if s.perfil.nivel_agua is None
         else u(s.perfil.nivel_agua, 2, "m"))), (62, 50))]
    if s.perfil is None:
        return blocos
    return [*blocos, Tabela(
        "Perfil de sondagem", ("Camada", "Tipo", "De [m]", "Até [m]",
                               "γ [kN/m³]", "φ' [°]", "c' [kPa]", "N_SPT"),
        [(c.nome, c.tipo.value, n(z0), n(z1), n(c.gamma_nat, 1), n(c.phi, 1),
          n(c.coesao, 1), "–" if c.nspt is None else n(c.nspt, 0))
         for z0, z1, c in s.perfil.limites()],
        (38, 24, 17, 17, 21, 17, 18, 16), (0, 1))]


def _armaduras(_sapata, res: ResultadoSapata, _casos) -> list:
    dados = res.armaduras
    linhas = (
        ("Barras", [f"{x.n_barras} Ø {n(x.phi_mm, 1)} c/ "
                    f"{n(x.espacamento * 100, 0)} cm" for x in dados]),
        ("Origem do arranjo", ["Imposto" if x.imposta else "Automático"
                               for x in dados]),
        ("Trecho reto", [u(x.comprimento_reto, 2, "m") for x in dados]),
        ("Dobra em cada ponta", [u(x.gancho * 100, 0, "cm") for x in dados]),
        ("Comprimento de corte", [u(x.comprimento_barra, 2, "m") for x in dados]),
        ("Peso", [u(x.peso_total, 1, "kg") for x in dados]),
        ("A_s adotada", [u(x.As_adot * 1e4, 2, "cm²") for x in dados]),
        ("A_s efetiva", [u(x.As_efetiva * 1e4, 2, "cm²") for x in dados]),
        ("Espaçamento", [SITUACAO[x.espacamento_ok] for x in dados]),
        ("Ancoragem", [SITUACAO[x.ancoragem_ok] for x in dados]))
    return [Tabela("Dados da etapa Armaduras",
                   ("", *(f"Direção {x.direcao}" for x in dados)),
                   [(nome, *v) for nome, v in linhas],
                   (50, *(44 for _ in dados)))]


def _resultados(sapata: Sapata, res: ResultadoSapata, _casos) -> list:
    blocos: list = [tabela_de_utilizacao(sapata, res, todas=True)]
    if res.reprovacoes:
        blocos += [Paragrafo("Não atende:"),
                   Lista([decimais(r) for r in res.reprovacoes])]
    return blocos


def tabela_de_utilizacao(sapata: Sapata, res: ResultadoSapata,
                         todas: bool = False) -> Tabela:
    s = sapata.solo
    linhas = [(grupo if grupo == nome or "Pior" in nome or "Total" in nome
               else f"{grupo}: {_minuscula(nome)}",
               n(valor, 3 if unidade == "m" else 1),
               n(limite, 3 if unidade == "m" else 1), unidade, SITUACAO[ok])
              for grupo, nome, valor, limite, unidade, ok
              in _utilizacao(res, todas)]
    solo = sum(x[0].startswith("Tensão no solo") for x in linhas)
    if res.estabilidade:
        fatores = []
        for nome, campo, exigido in (
                ("Deslizamento", "fs_deslizamento", s.fs_deslizamento),
                ("Tombamento em X", "fs_tombamento_x", s.fs_tombamento),
                ("Tombamento em Y", "fs_tombamento_y", s.fs_tombamento)):
            fs = min(getattr(e, campo) for e in res.estabilidade)
            if math.isfinite(fs):
                fatores.append((f"{nome}: fator de segurança", n(fs),
                                f"mín. {n(exigido)}", "–",
                                SITUACAO[fs >= exigido]))
        linhas[solo:solo] = fatores
        solo += len(fatores)
    if (c := res.classificacao) is not None:
        linhas.insert(solo, ("Rigidez: altura da sapata", n(res.h, 3),
                             f"mín. {n(c.h_necessario, 3)}", "m", SITUACAO[res.rigida]))
    linhas += [(f"Armadura na direção {a.direcao}: área necessária",
                n(a.As_adot * 1e4), n(a.As_efetiva * 1e4), "cm²",
                SITUACAO[a.as_suficiente]) for a in res.armaduras]
    linhas += [(f"{x.nome}: {x.valor}" if not x.limite else x.nome,
                *((decimais(x.valor.split()[0]), decimais(x.limite.split()[0]),
                   x.valor.split()[1]) if x.limite else ("–", "–", "–")), SITUACAO[x.ok])
               for x in outros_motivos(res)]
    # A linha da armadura olha só a área; a tela mostra a ductilidade em "Flexão".
    linhas += [((f"Armadura na direção {a.direcao}: linha neutra x/d = {n(a.x_d, 3)}, "
                 "acima do limite"), "–", "–", "–", SITUACAO[False]) for a in res.armaduras
               if any(r.startswith(f"Direção {a.direcao}: x/d") for r in res.reprovacoes)]
    # O que o núcleo não calcula vem primeiro: sem isto a tabela sairia toda "Atende"
    # numa sapata reprovada.
    linhas[:0] = [(f"{x.grupo}, {combinacao(x.nome)}: {decimais(x.valor)}", "–", "–", "–",
                   SITUACAO[x.ok]) for x in cargas_sem_calculo(res)]
    if all(x[-1] == SITUACAO[True] for x in linhas):
        linhas[:0] = [(decimais(r), "–", "–", "–", SITUACAO[False])
                      for r in res.reprovacoes]
    return Tabela("Resumo das verificações", (
        "Verificação", "Valor", "Limite", "Unidade", "Situação"), linhas,
        (72, 22, 24, 20, 26))


def _minuscula(nome: str) -> str:
    if nome.startswith(("Direção", "Cisalhamento", "Arranques")):
        return nome[0].lower() + nome[1:]
    return combinacao(nome)


_QUADROS = {"Geometria": _geometria, "Cargas": _cargas, "Solo": _solo,
            "Armaduras": _armaduras, "Resultados": _resultados}


def anexos(enviados: Collection[str], sapata: Sapata, res: ResultadoSapata,
           casos: Sequence[CasoCarga]) -> list[Capitulo]:
    """Um anexo por etapa enviada, na ordem das etapas."""
    return [Capitulo(f"anexo_{m.lower()}", m, _QUADROS[m](sapata, res, casos))
            for m in MODULOS if m in enviados]
