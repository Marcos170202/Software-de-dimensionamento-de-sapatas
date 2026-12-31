"""
melhoramento.py
---------------
Camadas de melhoramento sob a sapata e cunha de solo ao lado dela.

Módulo de estudo, separado: lê a sapata já calculada e não muda nada nela. Nenhum
módulo do cálculo da sapata o importa. A NBR 6122:2022 (§1, p. 1) não contempla o
melhoramento do solo: ângulo, tensão admissível e cunha são escolhas do engenheiro.

Unidades: kN, kPa, m, graus. z vai da base da sapata para baixo.
Sinais: My (e Hx) positivo comprime o lado +x; Mx (e Hy) positivo, o lado +y.

[req: REQ-MELHORA-01-fronteira-e-padroes]
"""
from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from typing import NamedTuple

from .acoes import Combinacao
from .geotecnia import acrescimo_tensao_centro
from .pressoes import FOLGA_ESFORCO, plano_sem_tracao
from .sapata import EstadoTensao, ResultadoSapata, Sapata

# --------------------------------------------------------------------------- #
#  Padrões e textos
# --------------------------------------------------------------------------- #
ATENDE = "ATENDE"
NAO_ATENDE = "NÃO ATENDE"
NAO_VERIFICADO = "NÃO VERIFICADO"
ATENDE_COM_ESCOLHAS = "ATENDE com as escolhas declaradas"
ATENDE_CONTANDO = "ATENDE contando a cunha"

ESPALHA_1H_2V = "1H:2V"
ESPALHA_1H_1V = "1H:1V"
ESPALHA_ANGULO = "ANGULO"
ESPALHA_POR_CAMADA = "POR_CAMADA"
SEM_CUNHA = "NENHUMA"


class Padroes(NamedTuple):
    """Escolhas ainda abertas, com o número da pergunta em kb/pendencias.md. A
    resposta muda o valor aqui, e não a conta."""

    espalhamento: str = ESPALHA_1H_2V             # V69
    sigma_adm_vazia: str = NAO_VERIFICADO         # V70
    cunha: str = SEM_CUNHA                        # V71
    angulo_da_cunha: float | None = None          # V71
    contar_cunha: bool = False                    # V72
    divisor_do_peso_da_cunha: float = 1.2         # V72
    limite_da_espessura: float = 2.0              # V73, em menores lados da base
    modulo_de_estudo: bool = True                 # V74
    coef_pico_nas_camadas: float = 1.0            # V75


PADROES = Padroes()

FAIXA = ("A NBR 6122 (§1) não contempla o melhoramento do solo. Módulo de estudo: não "
         "muda a sapata.")
NOMES_DO_TIPO = {
    "lastro": "Lastro de concreto", "rachao": "Rachão", "brita": "Brita",
    "areia": "Areia", "solo_cimento": "Solo-cimento",
    "solo_compactado": "Solo compactado", "outro": "Outro"}
NOMES_DO_ESPALHAMENTO = {
    ESPALHA_1H_2V: "1H:2V", ESPALHA_1H_1V: "1H:1V", ESPALHA_ANGULO: "Ângulo digitado",
    ESPALHA_POR_CAMADA: "Um por camada"}
NOMES_DA_CUNHA = {
    SEM_CUNHA: "Sem cunha", "+x": "+x", "-x": "−x", "+y": "+y", "-y": "−y",
    "x": "Em x", "y": "Em y"}
DECLARACOES_DA_CUNHA = {
    "reaterro": "Reaterro compactado", "divisa": "Sem divisa desse lado",
    "vala": "Sem vala futura", "outra_sapata": "Sem cunha de outra sapata",
    "agua": "Nível d'água abaixo da base"}
NAO_VERIFICADOS = (
    "recalque", "ruptura do conjunto", "deslizamento entre camadas",
    "puncionamento da camada", "compactação", "durabilidade")
SOLO_NATURAL = "Solo natural"
SEM_TERRA_NA_ABA = "Não há terra acima da aba: a cunha não existe."
AVISO_DA_BORDA = "A sapata aceita {c}·σ_adm na borda; a camada, não."
AVISO_DA_SIGMA = ("A σ_adm da sapata ({s} kPa) é maior que a da primeira camada "
                  "({c} kPa).")
FONTE_1H_2V = ("Cintra, Aoki e Albiero (2011), Tensão admissível em fundações diretas, "
               "p. 36 a 40, para solo natural.")
SEM_FONTE = "sem fonte no programa, escolha do engenheiro"

ESPESSURA_MINIMA_DO_LASTRO = 0.05     # NBR 6122:2022, 7.7.3, p. 24 [m]
PESO_DO_LASTRO = 24.0                 # NBR 6120, concreto simples [kN/m³]
PESO_ESPECIFICO_ADMITIDO = (10.0, 30.0)
ANGULO_MAXIMO_DO_ESPALHAMENTO = 45.0  # com a vertical [graus]
ANGULO_MINIMO_DA_CUNHA = 45.0         # com a horizontal [graus]
PARTE_COMPRIMIDA_MINIMA = 2.0 / 3.0
PASSO_DA_BUSCA_CM = 1
MODULO_CM = 5                         # arredondamento da espessura e da folga
_REL = 1e-9
_M = 1e-9                             # folga de arredondamento em comprimentos [m]

MOTIVOS = {
    "tensao": "tensão acima da admissível",
    "parte_comprimida": "menos de 2/3 da área comprimida",
    "sem_equilibrio": "a carga cai fora da área ou quase toda ela levanta",
    "sem_compressao": "a carga total não comprime o solo",
    "sigma_adm_vazia": "σ_adm não informada"}


class EntradaInvalida(ValueError):
    """Dado que impede a conta. `pagina` e `campos` têm os nomes da tela; `vazio` diz
    se o que há é campo sem preencher."""

    def __init__(self, pagina: str, campos: Sequence[str], motivo: str = "") -> None:
        self.pagina = pagina
        self.campos = tuple(campos)
        self.vazio = not motivo
        super().__init__(f"{', '.join(self.campos)}: {motivo}" if motivo else
                         f"Falta em {pagina}: {', '.join(self.campos)}.")


# --------------------------------------------------------------------------- #
#  Entrada
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class CamadaMelhoramento:
    """Uma camada, de cima para baixo. None é campo vazio."""

    tipo: str
    espessura: float | None = None            # [m]
    gamma: float | None = None                # [kN/m³]
    sigma_adm: float | None = None            # tensão total admitida no topo [kPa]
    compactar_a_cada: float | None = None     # [m]
    angulo: float | None = None               # com a vertical [graus], um por camada


LASTRO_PADRAO = CamadaMelhoramento("lastro", ESPESSURA_MINIMA_DO_LASTRO, PESO_DO_LASTRO)


@dataclass(frozen=True)
class EntradaMelhoramento:
    """O que o engenheiro digita. Começa tudo desligado. [req: REQ-MELHORA-02-entrada]"""

    usar_camadas: bool = False
    camadas: tuple[CamadaMelhoramento, ...] = (LASTRO_PADRAO,)
    sigma_adm_natural: float | None = None    # [kPa]
    espalhamento: str = PADROES.espalhamento
    angulo: float | None = None               # com a vertical [graus]
    folga: float | None = None                # por lado [m]; None usa a proposta
    espaco_livre: bool | None = None          # None: não respondido
    sigma_considera_agua: bool | None = None
    cunha: str = PADROES.cunha
    angulo_da_cunha: float | None = PADROES.angulo_da_cunha   # com a horizontal [graus]
    contar_cunha: bool = PADROES.contar_cunha
    declaracoes_da_cunha: frozenset[str] = frozenset()


# --------------------------------------------------------------------------- #
#  Resultado
# --------------------------------------------------------------------------- #
class DadosDaBase(NamedTuple):
    """O que veio da sapata já calculada."""

    a: float
    b: float
    h: float
    h0: float
    hf: float
    gamma_solo: float
    sigma_adm: float
    coef_na_borda: float                      # quantas σ_adm a sapata aceita na borda
    aprovada: bool
    reprovacoes: tuple[str, ...]


class TensaoNoTopo(NamedTuple):
    """σ_z = pico + terra_em_volta + peso_das_camadas [kPa], num topo e combinação."""

    combinacao: str
    com_cunha: bool
    N: float                                  # [kN]
    Mx: float                                 # na profundidade z [kN·m]
    My: float
    pico: float                               # infinito sem equilíbrio
    terra_em_volta: float
    peso_das_camadas: float
    sigma: float
    parte_comprimida: float                   # 0 a 1
    situacao: str
    motivos: tuple[str, ...]                  # chaves de MOTIVOS


class Topo(NamedTuple):
    """Um plano verificado: o topo de cada camada e o do solo natural."""

    nome: str
    z: float
    a_z: float
    b_z: float
    sigma_adm: float | None
    limite: float | None                      # σ_adm vezes o coeficiente do pico
    tensoes: tuple[TensaoNoTopo, ...]
    pior: TensaoNoTopo


class Comparacoes(NamedTuple):
    """Só para comparar, no topo do solo natural e na combinação pior [kPa]."""

    combinacao: str
    com_cunha: bool
    carga_centrada: float
    boussinesq: float


class CamadaCalculada(NamedTuple):
    nome: str
    tipo: str
    espessura: float
    gamma: float
    sigma_adm: float | None
    tangente: float                           # do ângulo com a vertical
    angulo: float
    compactar_a_cada: float | None
    vezes: int | None                         # quantas vezes se lança e compacta
    volume: float                             # no lugar, já compactado [m³]


class Escavacao(NamedTuple):
    """Folga por lado [m] e volumes [m³] da cava de paredes verticais."""

    folga_minima: float
    folga_proposta: float
    folga_usada: float
    folga_ok: bool
    lado_x: float
    lado_y: float
    abaixo_da_base: float
    acima_da_base: float


class LadoDaCunha(NamedTuple):
    lado: str                                 # "+x", "-x", "+y" ou "-y"
    hs: float                                 # solo acima da aba [m]
    p: float                                  # largura no terreno [m]
    volume: float                             # [m³]
    W: float                                  # [kN]
    d: float                                  # do centro da base ao peso [m]
    dMx: float                                # [kN·m]
    dMy: float


class BaseComCunha(NamedTuple):
    """Pressão na base da sapata, com os limites dela, sem e com a cunha."""

    combinacao: str
    sem: EstadoTensao
    com: EstadoTensao
    decide: str                               # "sem" ou "com": a de maior pico
    ok: bool                                  # as duas têm de passar


class FatorComCunha(NamedTuple):
    verificacao: str                          # "tombamento_x", "tombamento_y" ou
    combinacao: str                           # "deslizamento"
    sem: float
    com: float
    minimo: float
    decide: str                               # "sem" ou "com"
    valor: float
    ok: bool
    situacao: str


class ResultadoCunha(NamedTuple):
    opcao: str
    angulo: float
    lados: tuple[LadoDaCunha, ...]
    W: float                                  # peso total [kN]
    dMx: float
    dMy: float
    base: tuple[BaseComCunha, ...]
    pior_pico: BaseComCunha                   # maior pico entre as que decidem
    pior_area: BaseComCunha                   # menor área comprimida
    fatores: tuple[FatorComCunha, ...]
    piores_fatores: tuple[FatorComCunha, ...]     # um por verificação
    pediu_contar: bool
    conta: bool                               # a opção vale
    declaracoes_que_faltam: tuple[str, ...]   # chaves de DECLARACOES_DA_CUNHA
    agua_impede: bool                         # nível d'água do perfil acima da base


class Falha(NamedTuple):
    """Uma conta que não passou. `valor` e `limite` na `unidade`; None sem número."""

    chave: str           # "sapata", "tensao", "folga", "base_com_cunha" ou a do fator
    nome: str
    motivos: tuple[str, ...]
    valor: float | None = None
    limite: float | None = None
    unidade: str = ""
    combinacao: str = ""
    com_cunha: bool = False


Ponto = tuple[float, float]


class Corte(NamedTuple):
    """Posições para o desenho [m]: s na horizontal, do centro da base, e z para
    baixo, a partir da base. O terreno fica em z = −hf."""

    eixo: str                                 # "x" ou "y"
    terreno: float
    sapata: tuple[Ponto, ...]
    pilar: tuple[Ponto, ...]
    camadas: tuple[tuple[str, tuple[Ponto, ...]], ...]
    tronco: tuple[Ponto, ...]
    cava: tuple[Ponto, ...]
    cunhas: tuple[tuple[str, tuple[Ponto, ...]], ...]


class ResultadoMelhoramento(NamedTuple):
    veredito: str
    falhas: tuple[Falha, ...]                 # na ordem em que a tela mostra
    faltam: tuple[str, ...]                   # nomes do que falta informar ou declarar
    nao_verificado: tuple[str, ...]
    avisos: tuple[str, ...]
    entrada: EntradaMelhoramento
    padroes: Padroes
    base: DadosDaBase
    camadas: tuple[CamadaCalculada, ...]
    topos: tuple[Topo, ...]
    comparacoes: Comparacoes | None
    espalhamento_tem_fonte: bool
    pede_agua: bool                           # a declaração da água se aplica
    escavacao: Escavacao | None
    cunha: ResultadoCunha | None
    cortes: tuple[Corte, ...]                 # em x e em y


class EspessuraMinima(NamedTuple):
    """Espessura da última camada, só pela tensão no solo natural [m, kPa]."""

    camada: str
    bruta: float | None                       # primeira que atende, em passos de 1 cm
    arredondada: float | None                 # a 5 cm, conferida de novo
    sigma: float | None                       # σ_z com a arredondada
    sigma_adm: float
    combinacao: str
    com_cunha: bool
    ate: float                                # soma das camadas até onde se procurou
    limite: str                               # "largura", "agua" ou "perfil"
    motivo: str                               # chave de MOTIVOS_DA_ESPESSURA


MOTIVOS_DA_ESPESSURA = {
    "": ("Espessura mínima pela tensão no solo natural: {t} m. Não considera o recalque "
         "nem a resistência das camadas."),
    "so_lastro": "Acrescente uma camada abaixo do lastro.",
    "sem_espaco": ("As camadas de cima já passam do limite da procura, {z} m abaixo da "
                   "base ({limite})."),
    "nenhuma": ("Até {z} m de camadas, nenhuma espessura atende. Aumente a base ou "
                "reveja a solução."),
    "arredondada": ("Com {b} m a tensão no solo natural atende, mas nenhuma espessura "
                    "arredondada a 5 cm atende até {z} m de camadas."),
    "sem_camada": "O solo natural já atende sem a última camada."}
NOMES_DO_LIMITE = {"largura": "múltiplo do menor lado da sapata",
                   "agua": "nível d'água", "perfil": "fim do perfil"}


# --------------------------------------------------------------------------- #
#  Conferência da entrada
# --------------------------------------------------------------------------- #
def _numero(valor: float) -> bool:
    return (isinstance(valor, (int, float)) and not isinstance(valor, bool)
            and math.isfinite(valor))


def _nomes_das_camadas(camadas: Sequence[CamadaMelhoramento]) -> list[str]:
    """Nome visível de cada uma; as repetidas levam a posição."""
    tipos = [c.tipo for c in camadas]
    return [NOMES_DO_TIPO[t] + (f" (camada {i})" if tipos.count(t) > 1 else "")
            for i, t in enumerate(tipos, 1)]


class _Conferencia:
    """Junta os campos vazios de uma página e recusa no primeiro valor inválido."""

    def __init__(self, pagina: str) -> None:
        self.pagina = pagina
        self.vazios: list[str] = []

    def valor(self, nome: str, valor: float | None, passa: Callable[[float], bool],
              regra: str, vazio_pode: bool = False) -> None:
        if valor is None:
            if not vazio_pode:
                self.vazios.append(nome)
        elif not _numero(valor) or not passa(valor):
            raise EntradaInvalida(self.pagina, [nome], regra)

    def fechar(self) -> None:
        if self.vazios:
            raise EntradaInvalida(self.pagina, self.vazios)


def _conferir_camadas(e: EntradaMelhoramento, espessura_da_ultima: bool = True) -> None:
    """[req: REQ-MELHORA-02-entrada]"""
    c = _Conferencia("Camadas")
    for i, camada in enumerate(e.camadas):
        if camada.tipo not in NOMES_DO_TIPO:
            raise EntradaInvalida("Camadas", [f"Camada {i + 1}"], "tipo desconhecido.")
    if not e.camadas or e.camadas[0].tipo != "lastro":
        raise EntradaInvalida("Camadas", ["Camada 1"],
                              "a primeira é sempre o lastro de concreto.")
    if sum(x.tipo == "lastro" for x in e.camadas) > 1:
        raise EntradaInvalida("Camadas", [NOMES_DO_TIPO["lastro"]], "só pode haver um.")
    if e.espalhamento not in NOMES_DO_ESPALHAMENTO:
        raise EntradaInvalida("Camadas", ["Espalhamento"], "opção desconhecida.")

    def no_angulo(v: float) -> bool:
        return 0.0 <= v <= ANGULO_MAXIMO_DO_ESPALHAMENTO
    regra_do_angulo = "tem de ficar entre 0 e 45° com a vertical."
    minimo, maximo = PESO_ESPECIFICO_ADMITIDO
    for i, (camada, nome) in enumerate(zip(e.camadas, _nomes_das_camadas(e.camadas),
                                           strict=True)):
        if i == 0:
            c.valor(f"Espessura de {nome}", camada.espessura,
                    lambda v: v >= ESPESSURA_MINIMA_DO_LASTRO - _M,
                    "no mínimo 0,05 m (NBR 6122, 7.7.3).")
        elif espessura_da_ultima or i < len(e.camadas) - 1:
            c.valor(f"Espessura de {nome}", camada.espessura, lambda v: v > 0.0,
                    "tem de ser maior que zero.")
        c.valor(f"Peso de {nome}", camada.gamma, lambda v: minimo <= v <= maximo,
                "tem de ficar entre 10 e 30 kN/m³.")
        c.valor(f"σ_adm de {nome}", camada.sigma_adm, lambda v: v > 0.0,
                "tem de ser maior que zero.", vazio_pode=True)
        c.valor(f"Compactar a cada, de {nome}", camada.compactar_a_cada,
                lambda v: v > 0.0, "tem de ser maior que zero.", vazio_pode=True)
        if e.espalhamento == ESPALHA_POR_CAMADA:
            c.valor(f"Ângulo de {nome}", camada.angulo, no_angulo, regra_do_angulo)
    if e.espalhamento == ESPALHA_ANGULO:
        c.valor("Ângulo do espalhamento", e.angulo, no_angulo, regra_do_angulo)
    c.valor("σ_adm do solo natural", e.sigma_adm_natural, lambda v: v > 0.0,
            "tem de ser maior que zero.", vazio_pode=True)
    c.valor("Folga em planta", e.folga, lambda v: v >= 0.0, "não pode ser negativa.",
            vazio_pode=True)
    c.fechar()


def _conferir_cunha(e: EntradaMelhoramento, base: DadosDaBase) -> None:
    """[req: REQ-MELHORA-06-cunha]"""
    if e.cunha not in NOMES_DA_CUNHA:
        raise EntradaInvalida("Cunha", ["Cunha de solo"], "opção desconhecida.")
    estranhas = e.declaracoes_da_cunha - DECLARACOES_DA_CUNHA.keys()
    if estranhas:
        raise EntradaInvalida("Cunha", ["Declarações"], "opção desconhecida.")
    c = _Conferencia("Cunha")
    c.valor("Ângulo com a horizontal", e.angulo_da_cunha,
            lambda v: ANGULO_MINIMO_DA_CUNHA <= v < 90.0,
            "tem de ser de 45° a menos de 90°.")
    c.fechar()
    if base.hf - base.h0 <= _M:
        raise EntradaInvalida("Cunha", ["Cunha de solo"], SEM_TERRA_NA_ABA)


# --------------------------------------------------------------------------- #
#  Cargas na base
# --------------------------------------------------------------------------- #
class _Carga(NamedTuple):
    """Carga total de serviço na base, com o peso próprio."""

    combinacao: str
    com_cunha: bool
    N: float
    Mx: float
    My: float
    Hx: float
    Hy: float


def _dados_da_base(sapata: Sapata, res: ResultadoSapata) -> DadosDaBase:
    lados = (res.a, res.b, res.h, res.h0)
    if ((sapata.a, sapata.b, sapata.h, sapata.h0) != lados
            or [sapata._estado_tensao(c, *lados) for c in sapata.combs_els]
            != res.tensoes):
        raise ValueError("O resultado não é desta sapata: calcule de novo.")
    s = sapata.solo
    return DadosDaBase(res.a, res.b, res.h, res.h0, s.hf, s.gamma_solo, s.sigma_adm,
                       s.coef_sigma_max_excentrico, res.aprovado, tuple(res.reprovacoes))


def _cargas(sapata: Sapata, res: ResultadoSapata, lados: Sequence[LadoDaCunha]
            ) -> list[_Carga]:
    """Todas as combinações de serviço, sem a cunha e, se houver, com ela."""
    saida = []
    for comb, t in zip(sapata.combs_els, res.tensoes, strict=True):
        sem = _Carga(comb.nome, False, t.N_total, t.Mx_base, t.My_base,
                     comb.esforcos.Hx, comb.esforcos.Hy)
        saida.append(sem)
        if lados:
            saida.append(sem._replace(
                com_cunha=True, N=sem.N + sum(x.W for x in lados),
                Mx=sem.Mx + sum(x.dMx for x in lados),
                My=sem.My + sum(x.dMy for x in lados)))
    return saida


# --------------------------------------------------------------------------- #
#  Camadas
# --------------------------------------------------------------------------- #
def _tangente(e: EntradaMelhoramento, camada: CamadaMelhoramento) -> float:
    if e.espalhamento == ESPALHA_1H_2V:
        return 0.5
    if e.espalhamento == ESPALHA_1H_1V:
        return 1.0
    angulo = camada.angulo if e.espalhamento == ESPALHA_POR_CAMADA else e.angulo
    assert angulo is not None       # conferido na entrada
    return math.tan(math.radians(angulo))


def _camadas(e: EntradaMelhoramento) -> list[CamadaCalculada]:
    saida = []
    for camada, nome in zip(e.camadas, _nomes_das_camadas(e.camadas), strict=True):
        assert camada.gamma is not None         # conferido na entrada
        h, passo = camada.espessura or 0.0, camada.compactar_a_cada
        tangente = _tangente(e, camada)
        saida.append(CamadaCalculada(
            nome, camada.tipo, h, camada.gamma, camada.sigma_adm, tangente,
            math.degrees(math.atan(tangente)), passo,
            math.ceil(h / passo - _REL) if passo else None, 0.0))
    return saida


def tensao_sob_as_camadas(
        base: DadosDaBase, carga: tuple[float, float, float, float, float],
        camadas: Sequence[tuple[float, float, float]]
        ) -> tuple[float, float, float, float, float]:
    """
    (pico, terra em volta, peso das camadas, σ_z, parte comprimida) no plano logo
    abaixo das `camadas`, em kPa e fração.

        z = Σh ;  a_z = a + 2·Σh·tanθ ;  b_z = b + 2·Σh·tanθ
        pico: plano sem tração de N, Mx + Hy·z e My + Hx·z na área a_z × b_z
        terra em volta = γ_solo·hf·[1 − a·b/(a_z·b_z)] ;  peso = Σγ·h

    `carga` é (N, Mx, My, Hx, Hy) na base da sapata, em kN e kN·m; cada camada é
    (h, γ, tanθ). Sem equilíbrio ou com N <= 0, pico e σ_z são infinitos.
    [pratica: PC-MELHORAMENTO-tensao-por-camada]
    [deriv: DER-ESTATICA-camadas-sob-a-sapata]
    """
    N, Mx, My, Hx, Hy = carga
    z = sum(h for h, _, _ in camadas)
    avanco = sum(h * tangente for h, _, tangente in camadas)
    a_z, b_z = base.a + 2.0 * avanco, base.b + 2.0 * avanco
    terra = base.gamma_solo * base.hf * (1.0 - base.a * base.b / (a_z * b_z))
    peso = sum(h * gamma for h, gamma, _ in camadas)
    plano = (plano_sem_tracao(N, Mx + Hy * z, My + Hx * z, a_z, b_z)
             if N > FOLGA_ESFORCO else None)
    if plano is None:
        return math.inf, terra, peso, math.inf, 0.0
    pico = plano.pico(a_z, b_z)
    return pico, terra, peso, pico + terra + peso, plano.fracao_comprimida


def _topo(base: DadosDaBase, cargas: Sequence[_Carga], acima: Sequence[CamadaCalculada],
          nome: str, sigma_adm: float | None, padroes: Padroes) -> Topo:
    """Um plano em todas as combinações. [req: REQ-MELHORA-03-tensoes-e-veredito]"""
    dados = [(c.espessura, c.gamma, c.tangente) for c in acima]
    z = sum(h for h, _, _ in dados)
    avanco = sum(h * t for h, _, t in dados)
    limite = None if sigma_adm is None else padroes.coef_pico_nas_camadas * sigma_adm
    tensoes = []
    for c in cargas:
        pico, terra, peso, sigma, parte = tensao_sob_as_camadas(
            base, (c.N, c.Mx, c.My, c.Hx, c.Hy), dados)
        motivos = []
        if math.isinf(pico):
            motivos.append("sem_compressao" if c.N <= FOLGA_ESFORCO
                           else "sem_equilibrio")
        else:
            if limite is not None and sigma > limite * (1.0 + _REL):
                motivos.append("tensao")
            if parte < PARTE_COMPRIMIDA_MINIMA - _REL:
                motivos.append("parte_comprimida")
        situacao = NAO_ATENDE if motivos else ATENDE
        if not motivos and limite is None:
            situacao, motivos = padroes.sigma_adm_vazia, ["sigma_adm_vazia"]
        tensoes.append(TensaoNoTopo(
            c.combinacao, c.com_cunha, c.N, c.Mx + c.Hy * z, c.My + c.Hx * z, pico,
            terra, peso, sigma, parte, situacao, tuple(motivos)))
    # a que falha vem antes, mesmo com tensão menor
    pior = max(tensoes, key=lambda t: (t.situacao == NAO_ATENDE, t.sigma))
    return Topo(nome, z, base.a + 2.0 * avanco, base.b + 2.0 * avanco, sigma_adm, limite,
                tuple(tensoes), pior)


def _comparar(base: DadosDaBase, solo: Topo) -> Comparacoes | None:
    """
    Carga centrada equivalente e Boussinesq no eixo, na combinação pior. Só para
    comparar: não decidem nada. [req: REQ-MELHORA-03-tensoes-e-veredito]
    [pratica: PC-BOUSSINESQ-NEWMARK-canto-retangulo]
    """
    t = solo.pior
    if t.N <= FOLGA_ESFORCO:
        return None
    alivio = base.gamma_solo * base.hf
    liquida = max(0.0, t.N / (base.a * base.b) - alivio)
    return Comparacoes(
        t.combinacao, t.com_cunha,
        t.N / (solo.a_z * solo.b_z) + t.terra_em_volta + t.peso_das_camadas,
        acrescimo_tensao_centro(liquida, base.a, base.b, solo.z) + alivio
        + t.peso_das_camadas)


def _para_cima(valor: float) -> float:
    """Arredonda para cima ao módulo de 5 cm [m]."""
    return math.ceil(100.0 * valor / MODULO_CM - 1e-7) * MODULO_CM / 100.0


def _escavar(base: DadosDaBase, camadas: Sequence[CamadaCalculada],
             folga: float | None) -> Escavacao:
    """
    Folga por lado e volumes, medidos no lugar, sem empolamento, perda, talude nem
    escoramento. [req: REQ-MELHORA-05-folga-e-volumes]
    """
    minima = sum(c.espessura * c.tangente for c in camadas)
    proposta = _para_cima(minima)
    usada = proposta if folga is None else folga
    lado_x, lado_y = base.a + 2.0 * usada, base.b + 2.0 * usada
    area = lado_x * lado_y
    return Escavacao(minima, proposta, usada, usada >= minima - _M, lado_x, lado_y,
                     area * sum(c.espessura for c in camadas), area * base.hf)


# --------------------------------------------------------------------------- #
#  Cunha
# --------------------------------------------------------------------------- #
def lado_da_cunha(lado: str, angulo: float, a: float, b: float, hs: float,
                  gamma: float) -> LadoDaCunha:
    """
    Peso [kN] e momentos [kN·m] do prisma de solo ao lado de uma face, sem os cantos.

        p = hs/tanα ;  W = γ·hs·p·(largura da face)/2 ;  d = L/2 + p/3
        +x: ΔMy = +W·d    −x: ΔMy = −W·d    +y: ΔMx = +W·d    −y: ΔMx = −W·d

    `hs` [m] é o solo acima da aba; `angulo`, com a horizontal, em graus.
    [deriv: DER-ESTATICA-cunha-de-solo]
    """
    em_x, sinal = lado[1] == "x", 1.0 if lado[0] == "+" else -1.0
    dimensao, face = (a, b) if em_x else (b, a)
    p = hs / math.tan(math.radians(angulo))
    volume = hs * p * face / 2.0
    W, d = gamma * volume, dimensao / 2.0 + p / 3.0
    return LadoDaCunha(lado, hs, p, volume, W, d, 0.0 if em_x else sinal * W * d,
                       sinal * W * d if em_x else 0.0)


def _lados(e: EntradaMelhoramento, base: DadosDaBase) -> tuple[LadoDaCunha, ...]:
    if e.cunha == SEM_CUNHA:
        return ()
    assert e.angulo_da_cunha is not None        # conferido na entrada
    nomes = (e.cunha,) if len(e.cunha) == 2 else (f"+{e.cunha}", f"-{e.cunha}")
    return tuple(lado_da_cunha(lado, e.angulo_da_cunha, base.a, base.b,
                               base.hf - base.h0, base.gamma_solo) for lado in nomes)


def tombamento_com_cunha(N: float, M: float, L: float,
                         cunhas: Sequence[tuple[float, float]],
                         divisor: float) -> float:
    """
    Fator de tombamento numa direção, com o peso das cunhas.

        braço = L/2 − s·x ,  s = sinal de M ,  x = posição da cunha nesta direção
        braço > 0: soma (W/divisor)·braço ao que resiste
        braço < 0: soma W·|braço| ao que tomba

    `N` [kN] e `M` [kN·m] na base; cada cunha é (W, x). Sem momento, infinito; com
    N <= 0, zero: a cunha não resiste a arranque.
    [req: REQ-MELHORA-06-cunha] [deriv: DER-ESTATICA-cunha-de-solo]
    """
    if N <= 0.0:
        return 0.0
    if abs(M) <= FOLGA_ESFORCO:
        return math.inf
    resiste, tomba = N * L / 2.0, abs(M)
    for W, x in cunhas:
        braco = L / 2.0 - math.copysign(1.0, M) * x
        if braco > 0.0:
            resiste += W / divisor * braco
        else:
            tomba += W * -braco
    return resiste / tomba


def _base_com_cunha(sapata: Sapata, res: ResultadoSapata,
                    lados: Sequence[LadoDaCunha]) -> list[BaseComCunha]:
    """Os limites são os da sapata, com o peso inteiro da cunha."""
    saida = []
    for comb, sem in zip(sapata.combs_els, res.tensoes, strict=True):
        e = comb.esforcos
        com = sapata._estado_tensao(Combinacao(comb.nome, comb.tipo, replace(
            e, N=e.N + sum(x.W for x in lados), Mx=e.Mx + sum(x.dMx for x in lados),
            My=e.My + sum(x.dMy for x in lados))), res.a, res.b, res.h, res.h0)
        saida.append(BaseComCunha(comb.nome, sem, com,
                                  "com" if com.sigma_max > sem.sigma_max else "sem",
                                  sem.ok and com.ok))
    return saida


def _fatores(sapata: Sapata, res: ResultadoSapata, lados: Sequence[LadoDaCunha],
             conta: bool, padroes: Padroes) -> list[FatorComCunha]:
    """Tombamento e deslizamento, sem e com a cunha, em cada combinação."""
    solo, divisor = sapata.solo, padroes.divisor_do_peso_da_cunha
    # posição do peso; no plano perpendicular a cunha está no meio da base
    em_x = [(c.W, math.copysign(c.d, c.dMy) if c.dMy else 0.0) for c in lados]
    em_y = [(c.W, math.copysign(c.d, c.dMx) if c.dMx else 0.0) for c in lados]
    a_mais = sum(c.W for c in lados) / divisor * math.tan(solo.atrito_base_rad)
    saida = []
    for comb, t, est in zip(sapata.combs_els, res.tensoes, res.estabilidade,
                            strict=True):
        H = comb.esforcos.resultante_horizontal()
        desliza = est.fs_deslizamento
        if t.N_total > 0.0 and H > FOLGA_ESFORCO:
            desliza += a_mais / H
        for chave, sem, com, minimo in (
                ("tombamento_x", est.fs_tombamento_x, tombamento_com_cunha(
                    t.N_total, t.My_base, res.a, em_x, divisor), solo.fs_tombamento),
                ("tombamento_y", est.fs_tombamento_y, tombamento_com_cunha(
                    t.N_total, t.Mx_base, res.b, em_y, divisor), solo.fs_tombamento),
                ("deslizamento", est.fs_deslizamento, desliza, solo.fs_deslizamento)):
            decide = "com" if conta or com < sem else "sem"
            valor = com if decide == "com" else sem
            ok = valor >= minimo
            saida.append(FatorComCunha(
                chave, comb.nome, sem, com, minimo, decide, valor, ok,
                (ATENDE_CONTANDO if conta else ATENDE) if ok else NAO_ATENDE))
    return saida


def _calcular_cunha(sapata: Sapata, res: ResultadoSapata, e: EntradaMelhoramento,
                    lados: tuple[LadoDaCunha, ...], padroes: Padroes) -> ResultadoCunha:
    """[req: REQ-MELHORA-06-cunha]"""
    perfil = sapata.solo.perfil
    agua = bool(perfil and perfil.nivel_agua is not None
                and perfil.nivel_agua < sapata.solo.hf)
    faltam = tuple(d for d in DECLARACOES_DA_CUNHA if d not in e.declaracoes_da_cunha
                   ) if e.contar_cunha else ()
    conta = e.contar_cunha and not faltam and not agua
    na_base = _base_com_cunha(sapata, res, lados)
    fatores = _fatores(sapata, res, lados, conta, padroes)
    assert e.angulo_da_cunha is not None        # conferido na entrada
    return ResultadoCunha(
        e.cunha, e.angulo_da_cunha, lados, sum(x.W for x in lados),
        sum(x.dMx for x in lados), sum(x.dMy for x in lados), tuple(na_base),
        max(na_base, key=lambda x: (not (x.sem.pico_ok and x.com.pico_ok
                                         and x.sem.media_ok and x.com.media_ok),
                                    max(x.sem.sigma_max, x.com.sigma_max))),
        min(na_base, key=lambda x: min(x.sem.area_comprimida, x.com.area_comprimida)),
        tuple(fatores),
        tuple(min((f for f in fatores if f.verificacao == chave), key=lambda f: f.valor)
              for chave in ("tombamento_x", "tombamento_y", "deslizamento")),
        e.contar_cunha, conta, faltam, e.contar_cunha and agua)


# --------------------------------------------------------------------------- #
#  Desenho
# --------------------------------------------------------------------------- #
def _cortar(eixo: str, sapata: Sapata, base: DadosDaBase,
            camadas: Sequence[CamadaCalculada], topos: Sequence[Topo],
            cava: Escavacao | None, lados: Sequence[LadoDaCunha]) -> Corte:
    """Posições do corte em x ou em y. [req: REQ-UI-MELHORA-01-modulo-e-paginas]"""
    em_x = eixo == "x"
    g = sapata._geometria_volumes(base.a, base.b, base.h, base.h0)
    L, topo, pilar = ((base.a, g["at"], sapata.pilar.ap) if em_x
                      else (base.b, g["bt"], sapata.pilar.bp))
    m, terreno = L / 2.0, -base.hf

    def retangulo(meia: float, z0: float, z1: float) -> tuple[Ponto, ...]:
        return (-meia, z0), (meia, z0), (meia, z1), (-meia, z1)
    folga = m + (cava.folga_usada if cava else 0.0)
    fundo = topos[-1].z if topos else 0.0
    larguras = [(t.a_z if em_x else t.b_z) / 2.0 for t in topos]
    planos = list(zip(larguras, (t.z for t in topos), strict=True))
    return Corte(
        eixo, terreno,
        ((-m, 0.0), (m, 0.0), (m, -base.h0), (topo / 2.0, -base.h),
         (-topo / 2.0, -base.h), (-m, -base.h0)),
        retangulo(pilar / 2.0, -base.h, min(terreno, -base.h)),
        tuple((c.nome, retangulo(folga, t.z, abaixo.z))
              for c, t, abaixo in zip(camadas, topos, topos[1:], strict=False)),
        (*planos, *((-s, z) for s, z in reversed(planos))),
        retangulo(folga, terreno, fundo) if cava else (),
        tuple((c.lado, tuple((math.copysign(s, 1.0 if c.lado[0] == "+" else -1.0), z)
                             for s, z in ((m, -base.h0), (m, terreno),
                                          (m + c.p, terreno))))
              for c in lados if c.lado[1] == eixo))


# --------------------------------------------------------------------------- #
#  Cálculo
# --------------------------------------------------------------------------- #
def _topos(base: DadosDaBase, cargas: Sequence[_Carga],
           camadas: Sequence[CamadaCalculada], natural: float | None,
           padroes: Padroes) -> list[Topo]:
    return [*(_topo(base, cargas, camadas[:i], c.nome, c.sigma_adm, padroes)
              for i, c in enumerate(camadas)),
            _topo(base, cargas, camadas, SOLO_NATURAL, natural, padroes)]


def _falhas(base: DadosDaBase, topos: Sequence[Topo], cava: Escavacao | None,
            cunha: ResultadoCunha | None) -> list[Falha]:
    falhas = [] if base.aprovada else [Falha("sapata", "Sapata", base.reprovacoes)]
    for topo in topos:
        t = topo.pior
        if t.situacao == NAO_ATENDE:
            so_area = t.motivos == ("parte_comprimida",)
            falhas.append(Falha(
                "tensao", topo.nome, t.motivos,
                100.0 * t.parte_comprimida if so_area else t.sigma,
                100.0 * PARTE_COMPRIMIDA_MINIMA if so_area else topo.limite,
                "%" if so_area else "kPa", t.combinacao, t.com_cunha))
    if cava and not cava.folga_ok:
        falhas.append(Falha("folga", "Folga em planta", (), cava.folga_usada,
                            cava.folga_minima, "m"))
    if cunha is None:
        return falhas
    ruins = [x for x in cunha.base if not x.ok]
    if ruins:
        x = max(ruins, key=lambda x: max(x.sem.sigma_max, x.com.sigma_max))
        t_ruim = x.com if not x.com.ok else x.sem
        so_area = t_ruim.pico_ok and t_ruim.media_ok
        so_media = t_ruim.pico_ok and not t_ruim.media_ok
        A = base.a * base.b
        falhas.append(Falha(
            "base_com_cunha", "Pressão na base da sapata",
            ("parte_comprimida",) if so_area else
            ("sem_equilibrio",) if math.isinf(t_ruim.sigma_max) else ("tensao",),
            100.0 * t_ruim.area_comprimida / A if so_area else
            t_ruim.sigma_media if so_media else t_ruim.sigma_max,
            100.0 * t_ruim.area_exigida / A if so_area else
            t_ruim.limite_media if so_media else t_ruim.limite,
            "%" if so_area else "kPa", x.combinacao, t_ruim is x.com))
    falhas.extend(Falha(f.verificacao, NOMES_DO_FATOR[f.verificacao], (), f.valor,
                        f.minimo, "", f.combinacao, f.decide == "com")
                  for f in cunha.piores_fatores if not f.ok)
    return falhas


NOMES_DO_FATOR = {"tombamento_x": "Tombamento em x", "tombamento_y": "Tombamento em y",
                  "deslizamento": "Deslizamento"}


def calcular(sapata: Sapata, res: ResultadoSapata, entrada: EntradaMelhoramento,
             padroes: Padroes = PADROES) -> ResultadoMelhoramento:
    """
    Tensão no topo de cada camada e do solo natural, folga, volumes e cunha, a partir
    da sapata já calculada, que não é alterada.

    Ref.: a NBR 6122:2022, §1, p. 1, não contempla o melhoramento do solo.
    [pratica: PC-MELHORAMENTO-tensao-por-camada]
    [deriv: DER-ESTATICA-camadas-sob-a-sapata] [deriv: DER-ESTATICA-cunha-de-solo]
    [req: REQ-MELHORA-01-fronteira-e-padroes] [req: REQ-MELHORA-07-interacoes]

    Levanta `EntradaInvalida`, com o nome do campo, se faltar um dado que a conta usa
    ou se ele sair do admitido, e `ValueError` se `res` não for desta sapata.
    """
    base = _dados_da_base(sapata, res)
    if not entrada.usar_camadas and entrada.cunha == SEM_CUNHA:
        raise EntradaInvalida("Camadas", ["Usar camadas sob a sapata"],
                              "ligue as camadas ou a cunha.")
    if entrada.usar_camadas:
        _conferir_camadas(entrada)
    if entrada.cunha != SEM_CUNHA:
        _conferir_cunha(entrada, base)
    lados = _lados(entrada, base)

    camadas: list[CamadaCalculada] = []
    topos: list[Topo] = []
    cava = None
    faltam: list[str] = []
    avisos: list[str] = []
    pede_agua = False
    if entrada.usar_camadas:
        camadas = _camadas(entrada)
        topos = _topos(base, _cargas(sapata, res, lados), camadas,
                       entrada.sigma_adm_natural, padroes)
        cava = _escavar(base, camadas, entrada.folga)
        area = cava.lado_x * cava.lado_y
        camadas = [c._replace(volume=area * c.espessura) for c in camadas]
        faltam = [_nome_da_sigma(t.nome) for t in topos[:-1] if t.sigma_adm is None]
        if entrada.sigma_adm_natural is None:
            faltam.append(_nome_da_sigma(SOLO_NATURAL))
        if not entrada.espaco_livre:
            faltam.append("espaço livre para o espalhamento")
        perfil = sapata.solo.perfil
        pede_agua = perfil is None or (perfil.nivel_agua is not None and
                                       perfil.nivel_agua < base.hf + topos[-1].z - _M)
        if pede_agua and not entrada.sigma_considera_agua:
            faltam.append("água considerada nas σ_adm")
        primeira = topos[0]
        if primeira.sigma_adm is not None and base.sigma_adm > primeira.sigma_adm:
            avisos.append(AVISO_DA_SIGMA.format(s=_n(base.sigma_adm, 0),
                                                c=_n(primeira.sigma_adm, 0)))
        if base.aprovada and "tensao" in primeira.pior.motivos:
            avisos.append(AVISO_DA_BORDA.format(c=_n(base.coef_na_borda, 1)))
    cunha = (_calcular_cunha(sapata, res, entrada, lados, padroes) if lados else None)

    falhas = _falhas(base, topos, cava, cunha)
    veredito = (NAO_ATENDE if falhas else NAO_VERIFICADO if faltam
                else ATENDE_COM_ESCOLHAS)
    return ResultadoMelhoramento(
        veredito, tuple(falhas), tuple(faltam),
        NAO_VERIFICADOS if entrada.usar_camadas else NAO_VERIFICADOS[:2], tuple(avisos),
        entrada, padroes, base, tuple(camadas), tuple(topos),
        _comparar(base, topos[-1]) if topos else None,
        entrada.espalhamento == ESPALHA_1H_2V, pede_agua, cava, cunha,
        tuple(_cortar(eixo, sapata, base, camadas, topos, cava, lados) for eixo in "xy"))


def espessura_minima(sapata: Sapata, res: ResultadoSapata, entrada: EntradaMelhoramento,
                     padroes: Padroes = PADROES) -> EspessuraMinima:
    """
    Espessura mínima da última camada pela tensão no solo natural. Não considera o
    recalque nem a resistência das camadas, e não muda a entrada.

    Procura de 0 em passos de 1 cm até a soma das camadas chegar a 2 vezes o menor
    lado da base, ao nível d'água ou ao fim do perfil. Arredonda a 5 cm para cima e
    confere de novo, porque engrossar também pesa.
    [req: REQ-MELHORA-04-espessura-minima]
    [pratica: PC-MELHORAMENTO-tensao-por-camada]
    [deriv: DER-ESTATICA-camadas-sob-a-sapata]

    A espessura da última camada pode estar vazia; a σ_adm do solo natural, não.
    Levanta `EntradaInvalida` com o nome do campo.
    """
    base = _dados_da_base(sapata, res)
    _conferir_camadas(entrada, espessura_da_ultima=False)
    natural = entrada.sigma_adm_natural
    if natural is None:
        raise EntradaInvalida("Camadas", ["σ_adm do solo natural"])
    if entrada.cunha != SEM_CUNHA:
        _conferir_cunha(entrada, base)
    camadas = _camadas(entrada)
    *fixas, ultima = camadas
    limites = [(padroes.limite_da_espessura * min(base.a, base.b), "largura")]
    perfil = sapata.solo.perfil
    if perfil is not None:
        limites.append((perfil.profundidade_total - base.hf, "perfil"))
        if perfil.nivel_agua is not None:
            limites.append((perfil.nivel_agua - base.hf, "agua"))
    ate, limite = min(limites, key=lambda x: x[0])
    nada = EspessuraMinima(ultima.nome, None, None, None, natural, "", False,
                           max(0.0, ate), limite, "so_lastro")
    if not fixas:
        return nada
    cargas = _cargas(sapata, res, _lados(entrada, base))
    ja = sum(c.espessura for c in fixas)

    if ja > ate + _M:
        return nada._replace(motivo="sem_espaco")

    def no_solo(cm: int) -> Topo | None:
        """O topo do solo natural, ou None além do limite."""
        if ja + cm / 100.0 > ate + _M:
            return None
        return _topo(base, cargas, [*fixas, ultima._replace(espessura=cm / 100.0)],
                     SOLO_NATURAL, natural, padroes)
    bruta = None
    cm = 0
    while (topo := no_solo(cm)) is not None:
        if topo.pior.situacao == ATENDE:
            bruta = cm if bruta is None else bruta
            redonda = -(-cm // MODULO_CM) * MODULO_CM
            conferida = no_solo(redonda)
            if conferida and conferida.pior.situacao == ATENDE:
                t = conferida.pior
                return nada._replace(
                    bruta=bruta / 100.0, arredondada=redonda / 100.0, sigma=t.sigma,
                    combinacao=t.combinacao, com_cunha=t.com_cunha,
                    motivo="" if redonda else "sem_camada")
        cm += PASSO_DA_BUSCA_CM
    if bruta is None:
        return nada._replace(motivo="nenhuma")
    return nada._replace(bruta=bruta / 100.0, motivo="arredondada")


def texto_da_espessura(e: EspessuraMinima) -> str:
    """A frase da espessura mínima ou de por que não há.
    [req: REQ-MELHORA-04-espessura-minima]"""
    return MOTIVOS_DA_ESPESSURA[e.motivo].format(
        t=_n(e.arredondada or 0.0), z=_n(e.ate), b=_n(e.bruta or 0.0),
        limite=NOMES_DO_LIMITE[e.limite])


# --------------------------------------------------------------------------- #
#  Memorial
# --------------------------------------------------------------------------- #
def _n(valor: float, casas: int = 2) -> str:
    if math.isinf(valor):
        return "sem equilíbrio"
    texto = f"{valor:.{casas}f}"
    if float(texto) == 0.0:
        texto = texto.lstrip("-")
    return texto.replace("-", "−").replace(".", ",")


def _kpa(valor: float) -> str:
    return _n(valor, 1) + ("" if math.isinf(valor) else " kPa")


def _fator(valor: float) -> str:
    return "sem solicitação" if math.isinf(valor) else _n(valor)


def _sigma_adm(valor: float | None) -> str:
    return "não informada" if valor is None else f"{_n(valor, 1)} kPa"


def _nome_da_sigma(topo: str) -> str:
    return "σ_adm do solo natural" if topo == SOLO_NATURAL else f"σ_adm de {topo}"


def _resposta(valor: bool | None) -> str:
    return "não respondido" if valor is None else "sim" if valor else "não"


def texto_da_falha(f: Falha) -> str:
    """Uma falha em uma linha, com a combinação e a situação da cunha.
    [req: REQ-UI-MELHORA-02-textos]"""
    if f.chave == "sapata":
        return "A sapata não está aprovada" + (f": {f.motivos[0]}" if f.motivos else ".")
    onde = f.combinacao + (", com a cunha" if f.com_cunha else "")
    if f.chave == "folga":
        return (f"Folga em planta: {_n(f.valor or 0.0)} m contra "
                f"{_n(f.limite or 0.0, 3)} m do espalhamento.")
    if f.valor is None or math.isinf(f.valor):
        return f"{f.nome}: {MOTIVOS[f.motivos[0]]} ({onde})."
    if f.unidade == "%":
        return (f"{f.nome}: {_n(f.valor, 1)} % da área comprimida contra "
                f"{_n(f.limite or 0.0, 1)} % exigidos ({onde}).")
    if f.unidade == "kPa":
        if f.limite is None:
            return f"{f.nome}: {MOTIVOS[f.motivos[0]]} ({onde})."
        extra = ("; " + MOTIVOS["parte_comprimida"] if "parte_comprimida" in f.motivos
                 else "")
        return (f"{f.nome}: {_n(f.valor, 1)} kPa contra {_n(f.limite, 1)} kPa "
                f"({onde}){extra}.")
    return f"{f.nome}: fator {_n(f.valor)} contra {_n(f.limite or 0.0)} ({onde})."


def memorial(r: ResultadoMelhoramento, espessura: EspessuraMinima | None = None) -> str:
    """
    Memorial do módulo em texto, separado do da sapata.
    [req: REQ-UI-MELHORA-03-projeto-e-memorial]
    [pratica: PC-MELHORAMENTO-tensao-por-camada]
    """
    linhas = ["MELHORAMENTO DO SOLO E CUNHA", ""]
    if r.padroes.modulo_de_estudo:
        linhas += [FAIXA, ""]
    linhas += [f"Resultado: {r.veredito}."]
    linhas += [f"  {texto_da_falha(f)}" for f in r.falhas]
    if r.faltam:
        linhas.append(f"  Falta: {'; '.join(r.faltam)}.")
    linhas += [f"  Aviso: {a}" for a in r.avisos]
    linhas += ["", *_memorial_escolhas(r)]
    if r.camadas:
        linhas += ["", *_memorial_camadas(r), "", *_memorial_escavacao(r)]
    if espessura is not None:
        linhas += ["", "ESPESSURA MÍNIMA", f"  {texto_da_espessura(espessura)}"]
        if espessura.sigma is not None:
            linhas.append(f"  Conferida com {_n(espessura.arredondada or 0.0)} m: "
                          f"{_n(espessura.sigma, 1)} kPa contra "
                          f"{_n(espessura.sigma_adm, 1)} kPa.")
    if r.cunha:
        linhas += ["", *_memorial_cunha(r, r.cunha)]
    linhas += ["", *_memorial_padroes(r.padroes)]
    linhas += ["", "NÃO VERIFICADO", f"  {', '.join(r.nao_verificado)}."]
    if r.camadas and r.espalhamento_tem_fonte:
        linhas += ["", "REFERÊNCIA DO ESPALHAMENTO 1H:2V", f"  {FONTE_1H_2V}"]
    return "\n".join(linhas) + "\n"


def _memorial_padroes(p: Padroes) -> list[str]:
    angulo = ("sem ângulo sugerido" if p.angulo_da_cunha is None else
              f"{_n(p.angulo_da_cunha, 1)}°")
    return [
        "PADRÕES DO PROGRAMA",
        f"  Espalhamento: {NOMES_DO_ESPALHAMENTO[p.espalhamento]}.",
        f"  σ_adm não informada: {p.sigma_adm_vazia}.",
        f"  Limite do pico nas camadas: {_n(p.coef_pico_nas_camadas)}·σ_adm.",
        ("  Espessura mínima procurada até "
        f"{_n(p.limite_da_espessura, 1)} vezes o menor lado."),
        (f"  Cunha: {NOMES_DA_CUNHA[p.cunha].lower()}, {angulo}; o peso "
        f"{'conta' if p.contar_cunha else 'não conta'} a favor no tombamento e no "
        f"deslizamento; divisor do peso {_n(p.divisor_do_peso_da_cunha, 1)}.")]


def _memorial_escolhas(r: ResultadoMelhoramento) -> list[str]:
    e, linhas = r.entrada, ["ESCOLHAS DO ENGENHEIRO"]
    if r.camadas:
        nome = NOMES_DO_ESPALHAMENTO[e.espalhamento]
        if e.espalhamento == ESPALHA_ANGULO:
            nome += f", {_n(r.camadas[0].angulo, 1)}° com a vertical"
        elif e.espalhamento == ESPALHA_POR_CAMADA:
            nome += ", com a vertical: " + "; ".join(
                f"{c.nome} {_n(c.angulo, 1)}°" for c in r.camadas)
        if not r.espalhamento_tem_fonte:
            nome += f" ({SEM_FONTE})"
        linhas.append(f"  Espalhamento: {nome}.")
        linhas += [f"  {_nome_da_sigma(t.nome)}: {_sigma_adm(t.sigma_adm)}"
                   + ("." if t.sigma_adm is None else f" ({SEM_FONTE}).")
                   for t in r.topos]
        linhas.append("  O espalhamento tem espaço livre: "
                      f"{_resposta(e.espaco_livre)}.")
        linhas.append("  As σ_adm já consideram a água: " + (
            _resposta(e.sigma_considera_agua) if r.pede_agua else
            "não se aplica, o nível d'água está abaixo das camadas ou não existe") + ".")
    c = r.cunha
    if c is None:
        return [*linhas, "  Cunha de solo: sem cunha."]
    linhas.append(f"  Cunha de solo: {NOMES_DA_CUNHA[c.opcao]}, a {_n(c.angulo, 1)}° com "
                  f"a horizontal ({SEM_FONTE}).")
    linhas.append("  Contar o peso da cunha: " + (
        "não." if not c.pediu_contar else "sim." if c.conta else
        "pedido, mas não vale" + (
            "; falta declarar: " + ", ".join(DECLARACOES_DA_CUNHA[d] for d in
                                             c.declaracoes_que_faltam)
            if c.declaracoes_que_faltam else "")
        + ("; o nível d'água do perfil está acima da base" if c.agua_impede else "")
        + "."))
    if c.pediu_contar:
        linhas += [f"    {nome}: {_resposta(chave in e.declaracoes_da_cunha)}."
                   for chave, nome in DECLARACOES_DA_CUNHA.items()]
    return linhas


def _memorial_camadas(r: ResultadoMelhoramento) -> list[str]:
    b = r.base
    linhas = ["TENSÃO NO TOPO DE CADA CAMADA, NA PIOR COMBINAÇÃO",
              (f"  Sapata de {_n(b.a)} × {_n(b.b)} m, base a {_n(b.hf)} m, solo de "
              f"{_n(b.gamma_solo, 1)} kN/m³.")]
    for c in r.camadas:
        vezes = (f", lançada e compactada em {c.vezes} "
                 f"{'vez' if c.vezes == 1 else 'vezes'}" if c.vezes else "")
        linhas.append(f"  {c.nome}: {_n(c.espessura)} m, {_n(c.gamma, 1)} kN/m³{vezes}.")
    for i, topo in enumerate(r.topos):
        t = topo.pior
        onde = t.combinacao + (", com a cunha" if t.com_cunha else "")
        linhas += ["", f"  Topo de {topo.nome}, z = {_n(topo.z)} m ({onde})"]
        if i:
            avanco = " + ".join(f"{_n(c.espessura)}·{_n(c.tangente, 3)}"
                                for c in r.camadas[:i])
            linhas += [f"    a_z = {_n(b.a)} + 2·({avanco}) = {_n(topo.a_z, 3)} m",
                       f"    b_z = {_n(b.b)} + 2·({avanco}) = {_n(topo.b_z, 3)} m"]
        linhas.append(f"    N = {_n(t.N, 1)} kN; M_x = {_n(t.Mx, 1)} kN·m; "
                      f"M_y = {_n(t.My, 1)} kN·m")
        if math.isinf(t.sigma):
            linhas.append(f"    {MOTIVOS[t.motivos[0]].capitalize()}: {t.situacao}.")
            continue
        linhas.append(f"    pico da carga = {_n(t.pico, 1)} kPa, com "
                      f"{_n(100.0 * t.parte_comprimida, 1)} % da área comprimida")
        if i:
            linhas += [
                (f"    terra em volta = {_n(b.gamma_solo, 1)}·{_n(b.hf)}·[1 − "
                f"{_n(b.a)}·{_n(b.b)}/({_n(topo.a_z, 3)}·{_n(topo.b_z, 3)})] = "
                f"{_n(t.terra_em_volta, 1)} kPa"),
                "    peso das camadas = " + " + ".join(
                    f"{_n(c.gamma, 1)}·{_n(c.espessura)}" for c in r.camadas[:i])
                + f" = {_n(t.peso_das_camadas, 1)} kPa",
                (f"    σ_z = {_n(t.pico, 1)} + {_n(t.terra_em_volta, 1)} + "
                f"{_n(t.peso_das_camadas, 1)} = {_n(t.sigma, 1)} kPa")]
        else:
            linhas.append(f"    σ_z = {_n(t.sigma, 1)} kPa")
        limite = ("σ_adm não informada" if topo.limite is None else
                  f"limite de {_n(topo.limite, 1)} kPa")
        linhas.append(f"    {limite}: {t.situacao}.")
    if r.comparacoes:
        k = r.comparacoes
        linhas += ["", ("  Só para comparar, no topo do solo natural: carga centrada "
                   f"equivalente {_n(k.carga_centrada, 1)} kPa; Boussinesq no centro "
                   f"{_n(k.boussinesq, 1)} kPa.")]
    return linhas


def _memorial_escavacao(r: ResultadoMelhoramento) -> list[str]:
    x = r.escavacao
    assert x is not None        # só é chamada com camadas
    return [
        "FOLGA E VOLUMES",
        (f"  Folga por lado: mínima {_n(x.folga_minima, 3)} m; proposta "
        f"{_n(x.folga_proposta)} m; usada {_n(x.folga_usada)} m: "
        f"{ATENDE if x.folga_ok else NAO_ATENDE}."),
        f"  Cava de {_n(x.lado_x)} × {_n(x.lado_y)} m, com paredes verticais.",
        f"  Escavação abaixo da base: {_n(x.abaixo_da_base)} m³.",
        f"  Escavação acima da base: {_n(x.acima_da_base)} m³.",
        *(f"  {c.nome}: {_n(c.volume)} m³." for c in r.camadas),
        ("  Medidos no lugar, já compactados. Sem empolamento, perda, talude nem "
        "escoramento.")]


def _memorial_cunha(r: ResultadoMelhoramento, c: ResultadoCunha) -> list[str]:
    linhas = ["CUNHA DE SOLO"]
    for x in c.lados:
        eixo = "y" if x.lado[1] == "x" else "x"
        linhas.append(
            f"  Lado {NOMES_DA_CUNHA[x.lado]}: altura {_n(x.hs)} m, largura "
            f"{_n(x.p, 3)} m, {_n(x.volume, 3)} m³, {_n(x.W)} kN a {_n(x.d, 3)} m do "
            f"centro; M_{eixo} muda {_n(x.dMy if eixo == 'y' else x.dMx)} kN·m.")
    b, A = c.pior_pico, r.base.a * r.base.b
    linhas += [
        "",
        (f"  Pressão na base ({b.combinacao}): sem cunha {_kpa(b.sem.sigma_max)}; "
        f"com cunha {_kpa(b.com.sigma_max)}. Vale a pressão {b.decide} cunha: "
        f"{ATENDE if b.ok else NAO_ATENDE}.")]
    b = c.pior_area
    # sem equilíbrio não há área exigida na sapata, e a comprimida é zero
    area_ok = all(x.area_ok and x.area_comprimida > 0.0 for x in (b.sem, b.com))
    linhas.append(
        f"  Base comprimida ({b.combinacao}): sem cunha "
        f"{_n(100.0 * b.sem.area_comprimida / A, 1)} %; com cunha "
        f"{_n(100.0 * b.com.area_comprimida / A, 1)} %: "
        f"{ATENDE if area_ok else NAO_ATENDE}.")
    for f in c.piores_fatores:
        nome = f"  {NOMES_DO_FATOR[f.verificacao]}"
        if math.isinf(f.valor):
            linhas.append(f"{nome}: sem solicitação.")
            continue
        linhas.append(f"{nome} ({f.combinacao}): sem cunha {_fator(f.sem)}; com cunha "
                      f"{_fator(f.com)}; mínimo {_n(f.minimo)}. Decide o fator {f.decide} "
                      f"cunha: {f.situacao}.")
    linhas.append(
        f"  No tombamento e no deslizamento, o peso que ajuda é dividido por "
        f"{_n(r.padroes.divisor_do_peso_da_cunha, 1)}; o que tomba entra inteiro. "
        + ("Decide o fator com a cunha." if c.conta else "Decide o menor dos dois."))
    return linhas
