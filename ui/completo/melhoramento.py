"""
melhoramento.py
---------------
O módulo Melhoramento sem a tela: campos, nomes, ajudas e a ida ao núcleo. A versão
de mesa (`painel_melhoramento.py`) e a do navegador (`ui/web/ponte.py`) montam as
suas páginas a partir daqui (REQ-UI-MELHORA-01 a 03).

Nada é calculado: `calc_core.sapata_isolada.melhoramento` faz as contas a partir da
sapata já processada, que não muda. O estado é o que foi digitado, em texto. Vazio é
falta de resposta, nunca um valor.
"""
from __future__ import annotations

import math
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any

from calc_core.sapata_isolada import melhoramento as nucleo
from calc_core.sapata_isolada.melhoramento import (
    CamadaMelhoramento,
    EntradaInvalida,
    EntradaMelhoramento,
    EspessuraMinima,
    ResultadoMelhoramento,
)

from .pilarete import (
    ESCOLHA,
    NAO,
    SIM,
    Campo,
    DadosIncompletos,
    _grupo,
    curto,
    escrever,
    numero,
)
from .texto_numeros import n

__all__ = ["ESCOLHA", "NAO", "SIM", "curto"]

PAGINAS = ("Camadas", "Cunha", "Resultado", "Desenho")
CAMADAS, CUNHA = PAGINAS[:2]
FAIXA = nucleo.FAIXA
SOBRE = ("As camadas e a cunha usam a sapata do último Processar. O resultado daqui não "
         "aprova uma sapata reprovada nem entra no cálculo dela.")
PROCESSE_ANTES = "Processe a sapata antes."
VALOR_ABSURDO = "A conta não fecha: há um valor grande ou pequeno demais. Confira."
SAPATA_MUDOU = "A sapata mudou. Calcule o melhoramento de novo."
SEM_RESULTADO = "Calcule o melhoramento para ver o resultado."
SEM_DESENHO = "Calcule o melhoramento para ver o desenho."
SEM_FONTE = "Sem fonte no programa. Escolha do engenheiro."
SEM_PROCURA = "Procura a espessura da última camada. As outras ficam como estão."
BLOCO_ILEGIVEL = ("Os dados do melhoramento deste arquivo não puderam ser lidos. O módulo "
                  "abriu vazio.")

UM_LADO, DOIS_LADOS = "um", "dois"
LADOS = {UM_LADO: ("+x", "-x", "+y", "-y"), DOIS_LADOS: ("x", "y")}

_AJUDA_DO_ESPACO = (
    "{ate}ara cada lado, sem divisa, vala, talude nem o espalhamento de outra sapata.")
_MARCA: dict[str, Any] = {"tipo": "marca", "opcional": True}

CAMPOS: tuple[Campo, ...] = (
    *_grupo(CAMADAS, "Camadas sob a sapata",
        ("usar_camadas", "Usar camadas sob a sapata", _MARCA),
        ("tipo_da_sigma", "As σ_adm digitadas são", {
            "tipo": "lista", "opcional": True,
            "opcoes": tuple(nucleo.NOMES_DO_TIPO_DA_SIGMA.items()), "ajuda":
            "Veja no projeto geotécnico. Total é a tensão inteira naquela profundidade, como "
            "a σ_adm da tela Solo. Acréscimo é só o que a obra soma ao peso da terra que já "
            "existia. Trocar uma pela outra muda o resultado."}),
        ("gamma_retirado", "Peso do solo retirado (kN/m³)", {
            "ajuda": "Peso do solo natural que sai para dar lugar às camadas."})),
    *_grupo(CAMADAS, "Solo natural e espalhamento",
        ("sigma_adm_natural", "σ_adm do solo natural (kPa)", {
            "opcional": True, "ajuda":
            "Tensão admitida no topo da camada. Vem do projeto geotécnico. Vazia, a camada "
            "fica sem verificação."}),
        ("espalhamento", "Espalhamento", {
            "tipo": "lista", "opcoes": tuple(nucleo.NOMES_DO_ESPALHAMENTO.items()),
            "padrao": nucleo.PADROES.espalhamento, "ajuda":
            "1H:2V: a carga abre 1 m para cada lado a cada 2 m de profundidade (Cintra, "
            "Aoki e Albiero, 2011, p. 36, para solo natural). Quanto mais abre, menor a "
            "tensão calculada embaixo."}),
        ("angulo", "Ângulo com a vertical (°)", {})),
    *_grupo(CAMADAS, "Escavação e espaço",
        ("folga", "Folga em planta (m)", {
            "opcional": True, "ajuda":
            "Quanto a cava passa da sapata em cada lado. Em branco, vale a proposta pelo "
            "programa, que cobre o espalhamento."}),
        ("espaco_livre", "O espalhamento tem espaço livre?", {
            "tipo": "pergunta", "opcional": True, "ajuda": "do espaço"}),
        ("sigma_considera_agua", "As σ_adm já consideram a água?", {
            "tipo": "pergunta", "opcional": True, "ajuda":
            "Só é exigida com o nível d'água acima do fundo das camadas ou sem perfil do "
            "solo. O peso das camadas entra sem desconto."})),
    *_grupo(CUNHA, "Cunha de solo",
        ("quantas", "Cunha de solo", {
            "tipo": "lista", "opcional": True, "opcoes": (
                ("", "Sem cunha"), (UM_LADO, "De um lado"), (DOIS_LADOS, "Dos dois lados")),
            "ajuda":
            "Terra ao lado da sapata que pesa sobre ela. +x é o lado que M_y positivo "
            "comprime; +y, o que M_x positivo comprime."}),
        ("lado", "Lado", {"tipo": "lista", "opcoes": tuple(
            (k, nucleo.NOMES_DA_CUNHA[k]) for lados in LADOS.values() for k in lados)}),
        ("angulo_da_cunha", "Ângulo com a horizontal (°)", {"ajuda":
            "Quanto menor o ângulo, maior a cunha. O programa não tem fonte para sugerir "
            "um valor."})),
    *_grupo(CUNHA, "Peso da cunha a favor",
        ("contar_cunha", "Contar o peso da cunha", {**_MARCA, "ajuda":
            "Usa o peso dividido por 1,2 no tombamento e no deslizamento. Não muda o "
            "veredito da sapata."}),
        *((chave, nome, _MARCA) for chave, nome in nucleo.DECLARACOES_DA_CUNHA.items())),
)
POR_CHAVE = {c.chave: c for c in CAMPOS}
DECLARACOES = tuple(nucleo.DECLARACOES_DA_CUNHA)
NOTA_DAS_DECLARACOES = "A opção só vale com as cinco declarações marcadas."

COLUNAS_DAS_CAMADAS = (
    ("tipo", "Camada"), ("espessura", "Espessura (m)"),
    ("compactar_a_cada", "Compactar a cada (m)"), ("gamma", "Peso (kN/m³)"),
    ("sigma_adm", "σ_adm (kPa)"), ("angulo", "Ângulo (°)"))
AJUDA_DO_LASTRO = ("A NBR 6122, 7.7.3, pede pelo menos 5 cm de concreto não estrutural, o "
                   "concreto magro, em toda a área de contato, com ou sem melhoramento.")
TIPOS = tuple((k, v) for k, v in nucleo.NOMES_DO_TIPO.items() if k != "lastro")
LASTRO = nucleo.NOMES_DO_TIPO["lastro"]


# --------------------------------------------------------------------------- #
#  Estado
# --------------------------------------------------------------------------- #
def camada_vazia() -> dict[str, str]:
    return {chave: "" for chave, _ in COLUNAS_DAS_CAMADAS}


def _camada_em_texto(c: CamadaMelhoramento) -> dict[str, str]:
    return {chave: c.tipo if chave == "tipo" else "" if getattr(c, chave) is None
            else escrever(getattr(c, chave)) for chave, _ in COLUNAS_DAS_CAMADAS}


def novo() -> dict[str, Any]:
    """O módulo recém-aberto: desligado, com o lastro e o espalhamento escritos."""
    return {**{c.chave: c.padrao for c in CAMPOS},
            "camadas": [_camada_em_texto(nucleo.LASTRO_PADRAO)]}


def ligado(estado: Mapping[str, Any]) -> bool:
    return bool(estado["usar_camadas"] or estado["quantas"])


def apagados(estado: Mapping[str, Any]) -> frozenset[str]:
    """O que não se aplica: fica no lugar, apagado, com o que foi digitado. As colunas
    da tabela entram como "camadas" e "camadas.angulo"."""
    fora: set[str] = set()
    if not estado["usar_camadas"]:
        fora.update(c.chave for c in CAMPOS if c.pagina == CAMADAS)
        fora -= {"usar_camadas"}
        fora |= {"camadas", "camadas.angulo"}
    if estado["tipo_da_sigma"] != nucleo.ACRESCIMO:
        fora.add("gamma_retirado")
    if estado["espalhamento"] != nucleo.ESPALHA_ANGULO:
        fora.add("angulo")
    if estado["espalhamento"] != nucleo.ESPALHA_POR_CAMADA:
        fora.add("camadas.angulo")
    if not estado["quantas"]:
        fora |= {"lado", "angulo_da_cunha", "contar_cunha", *DECLARACOES}
    elif not estado["contar_cunha"]:
        fora.update(DECLARACOES)
    return frozenset(fora)


def opcoes_de(estado: Mapping[str, Any], c: Campo) -> tuple[tuple[str, str], ...]:
    """As opções da lista. As do lado dependem de quantas cunhas são."""
    if c.chave != "lado" or not estado["quantas"]:
        return c.opcoes
    return tuple(o for o in c.opcoes if o[0] in LADOS[estado["quantas"]])


def sem_fonte(estado: Mapping[str, Any]) -> str:
    """O que fica à vista sob o espalhamento."""
    return SEM_FONTE if (estado["usar_camadas"] and estado["espalhamento"]
                         != nucleo.ESPALHA_1H_2V) else ""


# --------------------------------------------------------------------------- #
#  Ida ao núcleo
# --------------------------------------------------------------------------- #
def _conferir(estado: Mapping[str, Any], fora: frozenset[str],
              com_a_ultima: bool) -> None:
    """Campo por preencher que o núcleo não veria, e texto que não é número."""
    linhas = []
    for pagina in (CAMADAS, CUNHA):
        vazios, ruins = [], []
        if pagina == CAMADAS and "camadas" not in fora:
            for i, camada in enumerate(estado["camadas"], start=1):
                for chave, nome in COLUNAS_DAS_CAMADAS:
                    texto = camada[chave].strip()
                    if chave == "angulo" and "camadas.angulo" in fora:
                        continue
                    qual = nome.split(" (")[0]
                    ultima = i == len(estado["camadas"]) and chave == "espessura"
                    if not texto:
                        if chave in ("tipo", "espessura", "gamma", "angulo") and not (
                                ultima and not com_a_ultima):
                            vazios.append(f"{qual} {i}" if chave == "tipo"
                                          else f"{qual} da camada {i}")
                    elif chave != "tipo" and numero(texto) is None:
                        ruins.append(f"{qual} da camada {i}")
        for c in CAMPOS:
            if c.pagina != pagina or c.chave in fora:
                continue
            texto = estado[c.chave].strip()
            if not texto and not c.opcional:
                vazios.append(c.curto)
            elif texto and c.tipo == "num" and numero(texto) is None:
                ruins.append(c.curto)
        if vazios:
            linhas.append(f"Falta em {pagina}: {', '.join(vazios)}.")
        if ruins:
            linhas.append(f"Não é número em {pagina}: {', '.join(ruins)}.")
    if linhas:
        raise DadosIncompletos("\n".join(linhas))


def entrada(estado: Mapping[str, Any], com_a_ultima: bool = True) -> EntradaMelhoramento:
    """A entrada do núcleo. Levanta `DadosIncompletos`."""
    fora = apagados(estado)
    _conferir(estado, fora, com_a_ultima)

    def valor(chave: str) -> float | None:
        return None if chave in fora else numero(estado[chave])

    def resposta(chave: str) -> bool | None:
        return None if chave in fora else {SIM: True, NAO: False}.get(estado[chave])

    camadas = tuple(CamadaMelhoramento(c["tipo"], **{
        chave: None if f"camadas.{chave}" in fora else numero(c[chave])
        for chave, _ in COLUNAS_DAS_CAMADAS if chave != "tipo"})
        for c in estado["camadas"])
    return EntradaMelhoramento(
        usar_camadas=bool(estado["usar_camadas"]), camadas=camadas,
        sigma_adm_natural=valor("sigma_adm_natural"),
        tipo_da_sigma=estado["tipo_da_sigma"], gamma_retirado=valor("gamma_retirado"),
        espalhamento=estado["espalhamento"], angulo=valor("angulo"),
        folga=valor("folga"), espaco_livre=resposta("espaco_livre"),
        sigma_considera_agua=resposta("sigma_considera_agua"),
        cunha=estado["lado"] if estado["quantas"] else nucleo.SEM_CUNHA,
        angulo_da_cunha=valor("angulo_da_cunha"),
        contar_cunha="contar_cunha" not in fora and bool(estado["contar_cunha"]),
        declaracoes_da_cunha=frozenset(k for k in DECLARACOES
                                       if k not in fora and estado[k]))


# --------------------------------------------------------------------------- #
#  O que aparece
# --------------------------------------------------------------------------- #
COLUNAS_DOS_TOPOS = ("Topo de", "σ_z (kPa)", "σ_adm (kPa)", "Combinação", "Situação")
COLUNAS_NO_ACRESCIMO = ("Topo de", "Acréscimo (kPa)", *COLUNAS_DOS_TOPOS[2:])
COLUNAS_DA_CUNHA = ("Verificação", "Sem a cunha", "Com a cunha", "Mínimo ou limite",
                    "Decide", "Combinação", "Situação")
COLUNAS_DOS_VOLUMES = ("Volumes, medidos no lugar", "m³")


@dataclass(frozen=True)
class Quadro:
    """A página Resultado, na ordem em que se lê (REQ-UI-MELHORA-02)."""

    veredito: str
    atende: bool
    reprovado: bool
    falhas: tuple[str, ...]
    falta: str
    avisos: tuple[str, ...]
    colunas_dos_topos: tuple[str, ...]
    topos: tuple[tuple[str, ...], ...]
    comparacoes: str
    """No "?" da tabela de tensões."""
    folga: str
    volumes: tuple[tuple[str, str], ...]
    da_cunha: tuple[str, ...]
    cunha: tuple[tuple[str, ...], ...]
    nao_verificado: str
    memorial: str


SEM_EQUILIBRIO = "sem equilíbrio"


def _ou(valor: float, casas: int, infinito: str) -> str:
    return infinito if math.isinf(valor) else n(valor, casas)


def situacao(atende: bool) -> str:
    return nucleo.ATENDE if atende else nucleo.NAO_ATENDE


def _do_topo(t: nucleo.TensaoNoTopo) -> str:
    """Falha só pela área: sem o motivo, a tensão pareceria reprovar abaixo da σ_adm."""
    if t.situacao == nucleo.NAO_ATENDE and t.motivos == ("parte_comprimida",):
        return f"{t.situacao}: {n(100 * t.parte_comprimida, 1)} % comprimida"
    return t.situacao


def _linhas_da_cunha(r: ResultadoMelhoramento) -> tuple[tuple[str, ...], ...]:
    c = r.cunha
    if c is None:
        return ()
    linhas = [
        (nome, *(_ou(v, 1, SEM_EQUILIBRIO) for v in (x.valor_sem, x.valor_com)),
         f"{sentido} {n(x.limite, 1)}", x.decide, x.combinacao,
         situacao(x.ok))
        for nome, sentido, x in (("Pressão na base (kPa)", "máx.", c.pior_pico),
                                 ("Base comprimida (%)", "mín.", c.pior_area))]
    linhas += [
        (nucleo.NOMES_DO_FATOR[f.verificacao],
         *(_ou(v, 2, "sem solicitação") for v in (f.sem, f.com)),
         f"mín. {n(f.minimo, 2)}", f.decide, f.combinacao, f.situacao)
        for f in c.piores_fatores]
    return tuple(linhas)


def _da_cunha(r: ResultadoMelhoramento) -> tuple[str, ...]:
    c = r.cunha
    if c is None:
        return ()
    textos = [f"Lado {nucleo.NOMES_DA_CUNHA[x.lado]}: {n(x.volume, 3)} m³, "
              f"{n(x.W, 1)} kN, a {n(x.d, 3)} m do centro da sapata." for x in c.lados]
    if c.declaracoes_que_faltam:
        textos.append("O peso da cunha não conta a favor. Falta declarar: " + "; ".join(
            nucleo.DECLARACOES_DA_CUNHA[k] for k in c.declaracoes_que_faltam) + ".")
    if c.agua_impede:
        textos.append("O peso da cunha não conta a favor: o nível d'água do perfil está "
                      "acima da base.")
    return tuple(textos)


def quadro(r: ResultadoMelhoramento, espessura: EspessuraMinima | None = None) -> Quadro:
    x, k = r.escavacao, r.comparacoes
    return Quadro(
        veredito=r.veredito, atende=r.veredito == nucleo.ATENDE_COM_ESCOLHAS,
        reprovado=r.veredito == nucleo.NAO_ATENDE,
        falhas=tuple(nucleo.texto_da_falha(f) for f in r.falhas),
        falta=f"Falta: {'; '.join(r.faltam)}." if r.faltam else "", avisos=r.avisos,
        colunas_dos_topos=COLUNAS_NO_ACRESCIMO if r.entrada.tipo_da_sigma
        == nucleo.ACRESCIMO else COLUNAS_DOS_TOPOS,
        topos=tuple((t.nome, _ou(t.pior.comparada, 1, SEM_EQUILIBRIO),
                     "não informada" if t.sigma_adm is None else n(t.sigma_adm, 1),
                     t.pior.combinacao + (", com a cunha" if t.pior.com_cunha else ""),
                     _do_topo(t.pior)) for t in r.topos),
        comparacoes="" if k is None else (
            "Só para comparar, no topo do solo natural: carga centrada equivalente, "
            f"{_ou(k.carga_centrada, 1, SEM_EQUILIBRIO)} kPa; Boussinesq no centro, "
            f"{_ou(k.boussinesq, 1, SEM_EQUILIBRIO)} kPa. Não decidem."),
        folga="" if x is None else (
            f"Folga em planta: {n(x.folga_usada)} m por lado. O espalhamento pede "
            f"{n(x.folga_minima, 3)} m."),
        volumes=() if x is None else (
            ("Escavação abaixo da base", n(x.abaixo_da_base)),
            ("Escavação acima da base", n(x.acima_da_base)),
            *((c.nome + (f", em {c.vezes} {'vez' if c.vezes == 1 else 'vezes'}"
                         if c.vezes else ""), n(c.volume)) for c in r.camadas)),
        da_cunha=_da_cunha(r), cunha=_linhas_da_cunha(r),
        nao_verificado=f"Não verificado: {', '.join(r.nao_verificado)}.",
        memorial=nucleo.memorial(r, espessura))


# --------------------------------------------------------------------------- #
#  Projeto
# --------------------------------------------------------------------------- #
VERSAO_DO_BLOCO = 1


def para_projeto(estado: Mapping[str, Any]) -> dict[str, Any] | None:
    """O bloco "melhoramento" do arquivo, ou `None` se nada foi preenchido. Nunca leva
    resultado."""
    if estado == novo():
        return None
    return {"versao": VERSAO_DO_BLOCO,
            "campos": {c.chave: estado[c.chave] for c in CAMPOS},
            "camadas": [dict(c) for c in estado["camadas"]]}


def do_projeto(bloco: Any) -> tuple[dict[str, Any], str]:
    """O estado gravado e um aviso, se algo não pôde ser lido."""
    if bloco is None:
        return novo(), ""
    colunas = {chave for chave, _ in COLUNAS_DAS_CAMADAS}
    try:
        campos, camadas = bloco["campos"], bloco["camadas"]
        textos = [*campos.values(), *(t for c in camadas for t in c.values())]
        if (bloco["versao"] != VERSAO_DO_BLOCO or not camadas
                or not all(isinstance(t, str) for t in textos)
                or any(set(c) != colunas for c in camadas)
                or [c["tipo"] == "lastro" for c in camadas].index(True)
                or any(c["tipo"] == "lastro" for c in camadas[1:])):
            raise ValueError("formato")
    except (KeyError, TypeError, ValueError, AttributeError):
        return novo(), BLOCO_ILEGIVEL
    estado, estranhos = novo(), []
    estado["camadas"] = [dict(c) for c in camadas]
    for i, c in enumerate(estado["camadas"], start=1):
        if c["tipo"] and c["tipo"] not in nucleo.NOMES_DO_TIPO:
            estranhos.append(f"Camada {i}")
            c["tipo"] = ""
    for c in CAMPOS:
        texto = campos.get(c.chave, c.padrao)
        if c.chave == "lado" and estado["quantas"]:
            validos = LADOS[estado["quantas"]]
        else:
            validos = {"lista": [v for v, _ in c.opcoes], "pergunta": [SIM, NAO],
                       "marca": [SIM]}.get(c.tipo)
        if validos is not None and texto and texto not in validos:
            estranhos.append(c.curto)
            texto = c.padrao
        estado[c.chave] = texto
    return estado, (
        f"Melhoramento: o arquivo tem uma opção desconhecida em {', '.join(estranhos)}. "
        "Confira o campo." if estranhos else "")


Sapata = tuple[Any, Any]
"""A sapata do último Processar e o resultado dela."""


@dataclass
class Melhoramento:
    """O módulo aberto: o que foi digitado e o que o núcleo respondeu. `sapata` devolve
    a do último Processar, ou `None` se não há ou se ela está desatualizada."""

    sapata: Callable[[], Sapata | None] = lambda: None
    estado: dict[str, Any] = field(default_factory=novo)
    resultado: ResultadoMelhoramento | None = None
    espessura: EspessuraMinima | None = None
    problema: str = ""
    problema_da_espessura: str = ""
    vencido: bool = False

    def _limpar(self) -> None:
        self.resultado = None
        self.problema = ""
        self.vencido = False

    def _esquecer_a_espessura(self) -> None:
        self.espessura = None
        self.problema_da_espessura = ""

    def mudar(self, chave: str, valor: str) -> None:
        self.estado = {**self.estado, chave: valor}
        if chave == "quantas" and self.estado["lado"] not in LADOS.get(valor, ()):
            self.estado["lado"] = ""
        self._limpar()
        self._esquecer_a_espessura()

    def mudar_camada(self, i: int, chave: str, valor: str) -> None:
        self.por_camadas([{**c, chave: valor} if j == i else c
                          for j, c in enumerate(self.estado["camadas"])])

    def por_camadas(self, camadas: list[dict[str, str]]) -> None:
        self.mudar("camadas", camadas)      # type: ignore[arg-type]

    def acrescentar(self) -> None:
        self.por_camadas([*self.estado["camadas"], camada_vazia()])

    def tirar(self, i: int) -> None:
        """A primeira, o lastro, não sai."""
        self.por_camadas([c for j, c in enumerate(self.estado["camadas"])
                          if j != i or not i])

    def abrir(self, bloco: Any) -> str:
        self.estado, aviso = do_projeto(bloco)
        self._limpar()
        self._esquecer_a_espessura()
        return aviso

    def sapata_mudou(self) -> bool:
        """A resposta era de outra sapata. Devolve se a tela muda. A tela chama isto várias
        vezes para uma mudança só: as repetidas não apagam o aviso de vencido."""
        havia = self.resultado is not None or self.espessura is not None
        vencido = self.vencido or havia
        muda = havia or bool(self.problema or self.problema_da_espessura)
        self._limpar()
        self._esquecer_a_espessura()
        self.vencido = vencido
        return muda

    def _pedir(self, fazer: Callable[[Any, Any], Any]) -> tuple[Any, str]:
        atual = self.sapata()
        if atual is None:
            return None, PROCESSE_ANTES
        try:
            return fazer(*atual), ""
        except (DadosIncompletos, EntradaInvalida) as erro:
            return None, str(erro)
        except (OverflowError, ZeroDivisionError):
            return None, VALOR_ABSURDO

    def calcular(self) -> None:
        self._limpar()
        self.resultado, self.problema = self._pedir(
            lambda s, res: nucleo.calcular(s, res, entrada(self.estado)))

    def procurar_espessura(self) -> None:
        self.espessura, self.problema_da_espessura = self._pedir(
            lambda s, res: nucleo.espessura_minima(
                s, res, entrada(self.estado, com_a_ultima=False)))

    @property
    def pode_usar(self) -> bool:
        return bool(self.espessura and self.espessura.arredondada)

    def usar_espessura(self) -> None:
        achada = self.espessura
        if achada is None or not achada.arredondada:
            return
        self.mudar_camada(len(self.estado["camadas"]) - 1, "espessura",
                          escrever(achada.arredondada))
        self.espessura = achada

    @property
    def da_espessura(self) -> tuple[str, bool]:
        """O texto ao lado do botão, e se é um problema."""
        if self.espessura is not None:
            return (nucleo.texto_da_espessura(self.espessura),
                    self.espessura.arredondada is None)
        return self.problema_da_espessura or SEM_PROCURA, bool(self.problema_da_espessura)

    def ajuda(self, c: Campo) -> str:
        """A do espaço livre traz a distância, se já foi calculada."""
        if c.chave != "espaco_livre":
            return c.ajuda
        cava = self.resultado.escavacao if self.resultado else None
        return _AJUDA_DO_ESPACO.format(
            ate="P" if cava is None else f"Até {n(cava.folga_minima, 3)} m p")

    @property
    def no_lugar_do_resultado(self) -> tuple[str, bool]:
        if self.problema:
            return self.problema, True
        return (SAPATA_MUDOU, True) if self.vencido else (SEM_RESULTADO, False)

    @property
    def situacao(self) -> tuple[str, str, str]:
        """Selo, título e detalhe para a barra lateral. Nunca verde: atende só com o que
        o engenheiro declarou."""
        r = self.resultado
        if r is None:
            return ("alerta", "Não calculado", "Veja o Resultado") if (
                self.problema or self.vencido) else ("neutro", "Não calculado", "")
        if r.veredito == nucleo.NAO_ATENDE:
            return "erro", "Não atende", "Veja o Resultado"
        if r.veredito == nucleo.NAO_VERIFICADO:
            return "alerta", "Não verificado", "Falta declarar"
        return "neutro", "Atende", "com as escolhas"

    @property
    def linha_na_sapata(self) -> str:
        """A linha em Resultados da sapata. Vazia com o módulo desligado."""
        if not ligado(self.estado):
            return ""
        if self.resultado is None:
            return "Melhoramento: não calculado."
        return f"Melhoramento: {self.resultado.veredito}."
