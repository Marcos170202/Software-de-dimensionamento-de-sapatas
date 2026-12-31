"""Uma linha por conferência do pilarete: nome, item, valor, limite e se atende.

Ref.: ABNT NBR 6118:2023, itens 17.2 a 17.7, 18.2 a 18.4 e 21.2.1
[req: REQ-PILARETE-16-escopo-do-veredito-e-o-cortante-nao-verificado]
[req: REQ-UI-PILARETE-14-modulo-paginas-e-o-que-fica-a-vista]  (3)

É a fonte única do veredito: ``ResultadoPilarete.exigencias_nao_atendidas`` e
``atendido`` saem daqui. O que NÃO foi verificado não tem linha: está em
``nao_verificados``, ``situacao_da_torcao`` e ``fendilhamento.situacao``.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import TYPE_CHECKING

from calc_core.estrutural.pilarete import torcao as torcao_17_5
from calc_core.estrutural.pilarete.ramos import (
    BARRAS_NA_FACE_PARA_O_DUPLO,
    ESTRIBO_DUPLO,
)

if TYPE_CHECKING:
    from calc_core.estrutural.pilarete.elemento import ResultadoPilarete

__all__ = ["Verificacao", "montar_verificacoes"]


@dataclass(frozen=True)
class Verificacao:
    """Uma conferência, com os números que foram comparados.

    Ref.: ABNT NBR 6118:2023, item 17.2.1, p. 120
    [req: REQ-UI-PILARETE-14-modulo-paginas-e-o-que-fica-a-vista]  (3)
    """

    nome: str
    item: str
    """Item da NBR 6118:2023."""
    valor: float | None
    """``None`` só quando a conta não achou solução; aí ``atende`` é False."""
    limite: float | None
    unidade: str
    """``""`` quando é um índice ou uma contagem."""
    atende: bool
    limite_e_maximo: bool = True
    """True: valor até o limite. False: valor no mínimo igual ao limite."""
    trecho: str | None = None
    """``BASE``, ``CORRENTE`` ou ``TOPO`` nas linhas de estribo."""
    texto: str = ""
    """Frase para a tela, quando os números não bastam."""
    das_barras: bool = False
    """True se depende da armadura longitudinal: disputa o que a governa."""

    @property
    def razao(self) -> float:
        """Pedido sobre disponível [adimensional]; perto de 1, perto do limite.

        Ref.: ABNT NBR 6118:2023, item 17.2.1, p. 120
        [rule: NBR6118-17.2.1-envoltoria-criterio-de-seguranca]
        [req: REQ-PILARETE-26-escolha-das-barras-e-dos-estribos]
        """
        if self.valor is None or self.limite is None:
            return math.inf
        pedido, disponivel = ((self.valor, self.limite) if self.limite_e_maximo
                              else (self.limite, self.valor))
        if disponivel <= 0.0:
            return math.inf if pedido > 0.0 else 0.0
        return pedido / disponivel


def _n(valor: float, casas: int = 2) -> str:
    return f"{valor:.{casas}f}".replace(".", ",")


def _das_barras(r: ResultadoPilarete) -> list[Verificacao]:
    a, t = r.armadura_longitudinal, r.torcao
    para_a_minima = (a.A_s_adotada if t is None
                     else sum(barra.area for barra in t.barras_que_sobram))
    bitola = "Bitola das barras (10 mm a b/8)"
    linhas = [
        Verificacao("Flexocompressão", "17.2.1",
                    float(max(r.elu_normal.indice_A_par_solicitante,
                              r.elu_normal.indice_B_envoltoria_minima)),
                    1.0, "", r.elu_normal.atendido, das_barras=True),
        Verificacao("Armadura longitudinal mínima", "17.3.5.3",
                    para_a_minima * 1e4, a.A_s_minima_valor * 1e4, "cm²",
                    a.atende_A_s_minima, limite_e_maximo=False, das_barras=True,
                    texto="" if t is None else "Sem o aço que a torção usa."),
        Verificacao("Máximo de 8 % de armadura, com a emenda", "17.3.5.3",
                    a.A_s_na_emenda * 1e4, a.A_s_maxima_valor * 1e4, "cm²",
                    a.atende_A_s_maxima_secao_corrente
                    and a.atende_A_s_maxima_na_emenda, das_barras=True),
        Verificacao(bitola, "18.4.2.1", a.phi_verificado_no_piso_mm, 10.0, "mm",
                    a.atende_phi_minimo, limite_e_maximo=False),
        Verificacao(bitola, "18.4.2.1", a.phi_longitudinal_mm, a.phi_maximo_mm,
                    "mm", a.atende_phi_maximo),
        Verificacao("Número mínimo de barras", "18.4.2.2",
                    float(a.numero_de_barras), 4.0, "",
                    a.atende_numero_de_barras, limite_e_maximo=False),
        Verificacao("Uma barra em cada canto", "18.4.2.2",
                    4.0 - r.cantos_sem_barra, 4.0, "", r.cantos_sem_barra == 0,
                    limite_e_maximo=False),
        Verificacao("Espaço livre entre as barras, com a emenda", "18.4.2.2",
                    a.espacamento_livre_na_emenda_mm,
                    a.espacamento_livre_minimo_exigido_mm, "mm",
                    a.atende_espacamento_livre_secao_corrente
                    and a.atende_espacamento_livre_na_emenda,
                    limite_e_maximo=False, das_barras=True),
        Verificacao("Distância máxima entre as barras", "18.4.2.2",
                    a.espacamento_entre_eixos_verificado_no_teto_mm,
                    a.espacamento_entre_eixos_maximo_mm, "mm",
                    a.atende_espacamento_entre_eixos, das_barras=True),
        Verificacao("Cobrimento", "7.4.7.5, Tabela 7.2",
                    r.cobrimento_declarado_mm, r.cobrimento_minimo_mm, "mm",
                    r.atende_cobrimento, limite_e_maximo=False),
    ]
    if r.traspasse is not None:
        ell_0, altura = r.traspasse.ell_0 * 100.0, r.ell * 100.0
        linhas.append(Verificacao(
            "Emenda na altura do pilarete",
            "9.5.2.2" if r.traspasse.tracionada else "9.5.2.3",
            ell_0, altura, "cm", r.cabe_a_emenda, das_barras=True,
            texto="" if r.cabe_a_emenda else
            f"A emenda pede {_n(ell_0, 1)} cm e o pilarete tem {_n(altura, 1)} "
            "cm. Use barras mais finas ou barras sem emenda."))
    return linhas


def _do_cortante(r: ResultadoPilarete) -> list[Verificacao]:
    v = r.elu_cortante
    if v is None:
        return []
    return [
        Verificacao("Cortante, biela (V_Rd2)", "17.4.2.1", v.plano.V_Sd,
                    v.V_Rd2_valor, "kN", v.condicao_biela_atendida,
                    das_barras=r.torcao is None),
        Verificacao("Cortante, estribos (V_Rd3)", "17.4.2.1", v.plano.V_Sd,
                    v.V_Rd3_valor, "kN", v.condicao_trelica_atendida),
    ]


def _da_compressao(t: torcao_17_5.ResultadoTorcao) -> Verificacao:
    f_cd2, f_cd1 = _n(t.f_cd2_MPa), _n(t.f_cd1_MPa)
    texto = {
        torcao_17_5.COMPRESSAO_NAO_CALCULADA:
            "Não calculada: não se achou o equilíbrio da seção.",
        torcao_17_5.COMPRESSAO_NAO_ATENDE:
            f"Passa também do limite maior, {f_cd1} MPa.",
        torcao_17_5.COMPRESSAO_ACEITA_PELO_ENGENHEIRO:
            f"Aceito pelo engenheiro: {t.motivo_do_aceite}. A Norma não diz se "
            f"o limite é {f_cd2} ou {f_cd1} MPa.",
        torcao_17_5.COMPRESSAO_DECISAO_DO_ENGENHEIRO:
            "Depende de decisão do engenheiro: a tensão é "
            f"{_n(t.sigma_1_MPa or 0.0)} MPa e a Norma não diz se o limite é "
            f"{f_cd2} ou {f_cd1} MPa.",
    }.get(t.situacao_da_compressao, "")
    return Verificacao("Compressão com torção", "17.7.1.4 e 22.3.2",
                       t.sigma_1_MPa, t.f_cd2_MPa, "MPa", t.atende_compressao,
                       texto=texto, das_barras=True)


def _da_torcao(r: ResultadoPilarete) -> list[Verificacao]:
    t = r.torcao
    if t is None:
        return []
    usada = max(parte / area for parte, area in zip(
        t.delta_A_sl, r.consistencia_da_armadura.areas_declaradas_nas_barras))
    return [
        Verificacao("Cortante com torção", "17.7.2.2", t.soma, 1.0, "",
                    t.atende_biela, das_barras=True,
                    texto=f"{_n(t.parcela_do_cortante, 3)} + "
                          f"{_n(t.parcela_da_torcao, 3)} = {_n(t.soma, 3)} "
                          "(limite 1,00)"),
        Verificacao("Armadura longitudinal da torção", "17.5.1.6",
                    usada * 100.0, 100.0, "%", t.todas_as_barras_cobrem,
                    texto="Parte da barra mais pedida que a torção usa.",
                    das_barras=True),
        Verificacao("Distância máxima entre as barras, com torção", "18.3.4",
                    t.maior_distancia_no_contorno * 1000.0,
                    torcao_17_5.ESPACAMENTO_MAXIMO_COM_TORCAO_MM, "mm",
                    t.atende_distancia_no_contorno, das_barras=True),
        _da_compressao(t),
    ]


def _dos_estribos(r: ResultadoPilarete) -> list[Verificacao]:
    e, ramos, bitola = r.estribos, r.ramos, "Bitola do estribo"
    linhas = [
        Verificacao(bitola, "18.3.3.2 e 18.4.3", e.phi_t_mm,
                    e.piso_phi_t.valor_adotado, "mm", e.atende_piso_phi_t,
                    limite_e_maximo=False),
        Verificacao(bitola, "18.3.3.2 e 18.4.3", e.phi_t_mm,
                    e.teto_phi_t.valor_adotado, "mm", e.atende_teto_phi_t),
        Verificacao(bitola, "18.3.3.2", e.phi_t_mm,
                    r.armadura_longitudinal.phi_longitudinal_mm, "mm",
                    e.atende_phi_long_maior_ou_igual_phi_t,
                    texto="Até a bitola da barra de canto."),
    ]
    if ramos.numero_de_ramos == ESTRIBO_DUPLO:
        linhas.append(Verificacao(
            "Quatro ramos pedem quatro barras na face", "18.4.3",
            float(ramos.barras_na_face), float(BARRAS_NA_FACE_PARA_O_DUPLO), "",
            ramos.tem_as_barras, limite_e_maximo=False,
            texto="" if ramos.tem_as_barras else
            "Quatro ramos pedem quatro barras na face."))
    for trecho in r.trechos:
        # Trecho sem altura não existe na peça: só aparece se reprovar.
        linhas += [
            Verificacao(x.nome, x.item, x.adotado, x.exigido, x.unidade,
                        x.atende, limite_e_maximo=x.e_maximo, trecho=trecho.nome)
            for x in trecho.exigencias
            if trecho.comprimento > 1.0e-9 or not x.atende]
    return linhas


def montar_verificacoes(r: ResultadoPilarete) -> tuple[Verificacao, ...]:
    """Todas as linhas, com as que não atendem primeiro.

    Ref.: ABNT NBR 6118:2023, itens 17.2 a 17.7, 18.2 a 18.4 e 21.2.1
    [rule: NBR6118-17.2.1-envoltoria-criterio-de-seguranca]
    [rule: NBR6118-17.4.2.1-duas-condicoes-simultaneas-do-ELU-de-cortante]
    [req: REQ-PILARETE-16-escopo-do-veredito-e-o-cortante-nao-verificado]
    [req: REQ-UI-PILARETE-14-modulo-paginas-e-o-que-fica-a-vista]  (3)
    """
    linhas = [*_das_barras(r), *_do_cortante(r), *_da_torcao(r),
              *_dos_estribos(r)]
    return tuple(sorted(linhas, key=lambda linha: linha.atende))
