"""
pilarete.py
-----------
O módulo Pilarete sem a tela: campos, nomes, ajudas e a ida ao núcleo. A versão de
mesa (`painel_pilarete.py`) e a do navegador (`ui/web/ponte.py`) montam as suas
páginas a partir daqui, então a mesma entrada dá o mesmo resultado nas duas
(REQ-UI-PILARETE-14).

Nada é calculado: `verificar_pilarete` e `escolher_armaduras` verificam e
escolhem, `classificar_faixa` diz se o cortante se aplica e `area_barra` dá a área
da bitola. Nada daqui passa para a sapata, nem o contrário.

O estado é um dicionário de textos, como foram digitados. Vazio é falta de
resposta, nunca um valor.
"""
from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from calc_core.estrutural.dominio import (
    DECLARADO_EM_TEXTO,
    DECLARADO_PELO_USUARIO,
    ESCOPO_DESTA_VERSAO,
    NAO_DECLARADO_NA_FONTE,
    RecusaForaDeDominio,
)
from calc_core.estrutural.pilarete.classificacao import (
    FAIXA_A_ELEMENTO_LINEAR,
    classificar_faixa,
    frases_obrigatorias_da_faixa_B,
)
from calc_core.estrutural.pilarete.cortante import (
    ALPHA_ESTRIBO_DESTA_VERSAO,
    MODELO_I,
    MODELO_II,
)
from calc_core.estrutural.pilarete.elemento import (
    DIGITADAS,
    DO_PROGRAMA,
    DadosDoPilarete,
    ResultadoPilarete,
    verificar_pilarete,
)
from calc_core.estrutural.pilarete.esbeltez import (
    ENGASTADO_BASE_LIVRE_TOPO,
    VINCULADO_DOIS_EXTREMOS,
)
from calc_core.estrutural.pilarete.escolha import (
    CAMPOS_DA_ARMADURA,
    CriteriosDaBusca,
    ResultadoDaEscolha,
    escolher_armaduras,
)
from calc_core.estrutural.pilarete.fendilhamento import (
    FENDILHAMENTO_ATENDE,
    FENDILHAMENTO_NAO_ATENDE,
    FENDILHAMENTO_NAO_SE_APLICA,
    TOPO_NAO_INFORMADO,
    TOPO_PILAR_MENOR,
    TOPO_PILAR_MESMA_SECAO,
    TOPO_PLACA_METALICA,
)
from calc_core.estrutural.pilarete.geometria import CLASSES_DE_AGRESSIVIDADE
from calc_core.estrutural.pilarete.ligacao import (
    COM_EMENDA,
    JUNTA_COM_ADERENCIA_DECLARADA,
    JUNTA_SEM_ADERENCIA_ASSEGURADA,
    MONOLITICO,
    SEM_EMENDA,
)
from calc_core.estrutural.pilarete.secao import BarraLongitudinal
from calc_core.estrutural.pilarete.torcao import (
    COMPRESSAO_DECISAO_DO_ENGENHEIRO,
    TORCAO_NAO_INFORMADA,
    TORCAO_RECUSADA,
    TORCAO_ZERO,
)
from calc_core.estrutural.pilarete.trechos import BASE, CORRENTE, TOPO
from calc_core.estrutural.pilarete.verificacoes import Verificacao
from calc_core.sapata_isolada.materiais import area_barra

from .texto_numeros import n

PAGINAS = ("Dados", "Armaduras", "Resultado", "Desenho")
DADOS, ARMADURAS = PAGINAS[:2]

FAIXA = ("Esforços de cálculo, já com γ_f. Não use as cargas características da sapata. "
         "Nada daqui passa para a sapata.")
AVISO_METODO_DE_CALCULO = (
    "Verificação por valores de cálculo (NBR 6118): as ações já vêm majoradas por γ_f "
    "e as resistências são divididas por γ_m. Todos os esforços pedidos aqui são de "
    "cálculo. Não informe o N característico da verificação do solo, que usa valores "
    "admissíveis (NBR 6122, Tabela 1). O programa não multiplica por 1,4: combinar as "
    "ações é responsabilidade do engenheiro, fora desta tela.")
FAIXA_BAIXA = ("A altura é menor que 3 vezes o maior lado: cortante e torção não são "
               "verificados.")
FALTA_GEOMETRIA = "Informe os lados e a altura para liberar o cortante."
SEM_FORCA_DE_NORMA = ("A NBR 6118 não traz essa força nem essa altura. O programa usa as "
                      "que você informar.")
AREA_APAGADA = " A área calculada A_s,calc foi apagada: valia para as barras anteriores."
FALHOU = ("A conta não pôde ser feita com estes dados, e nada foi verificado. Confira os "
          "valores digitados.")
POSICOES_DO_PROGRAMA = "Posições escolhidas pelo programa a partir do cobrimento."
DADOS_MUDARAM = ("Os dados mudaram depois da escolha. Escolha de novo ou confira as "
                 "posições.")
SEM_RESULTADO = "Verifique o pilarete para ver o resultado."
SEM_DESENHO = "Verifique o pilarete para ver o desenho."
ESTRIBOS_A_90 = "Estribos a 90°"
ESCOLHA = "Escolha"
RODAPE_DA_ESCOLHA = ("Todas atendem às verificações feitas pelo programa. A escolha entre "
                     "elas é do projetista.")
MENOR_AREA = "Menor área de aço"
CRITERIOS_DA_BUSCA = "Critérios da busca (não são da Norma)"
BLOCO_ILEGIVEL = ("Os dados do pilarete deste arquivo não puderam ser lidos. O módulo "
                  "abriu vazio.")
"""REQ-UI-PILARETE-13 e 14: textos exatos do ruleset."""

SIM, NAO = "sim", "nao"
RAMOS = (("2", "Simples (2 ramos)"), ("4", "Duplo (4 ramos)"))


@dataclass(frozen=True)
class Campo:
    chave: str
    """O mesmo nome em `DadosDoPilarete`."""
    nome: str
    tipo: str = "num"           # num, inteiro, lista, pergunta, marca ou texto
    pagina: str = DADOS
    grupo: str = ""
    opcoes: tuple[tuple[str, str], ...] = ()
    ajuda: str = ""
    nota: str = ""
    """Fica à vista, sob o campo."""
    opcional: bool = False
    padrao: str = ""

    @property
    def curto(self) -> str:
        """O nome sem a unidade, para as mensagens."""
        return self.nome.split(" (")[0].split(", ")[0].rstrip("?")


def _grupo(pagina: str, titulo: str, *campos: tuple) -> list[Campo]:
    return [Campo(chave, nome, pagina=pagina, grupo=titulo, **dict(outros))
            for chave, nome, outros in campos]


_PERGUNTA: dict[str, Any] = {"tipo": "pergunta"}
_OPCIONAL: dict[str, Any] = {"opcional": True}
_AJUDA_H = (
    "Zero e 0,001 são respostas diferentes: o programa não despreza força pequena. Com "
    "força nas duas direções ele recusa, porque a Norma não traz essa conta. Não some as "
    "duas nem use só a maior.")
GRUPO_COEFICIENTES = "Coeficientes de segurança"
GRUPO_CORTANTE = "Cortante"
AVISO_DESTRAVAR = ("Estes coeficientes valem só para o pilarete e entram direto na conta. "
                   "Valor diferente do da NBR 6118, Tabela 12.1, muda a segurança e é "
                   "decisão do projetista.\n\nDestravar para editar?")
GRUPO_FENDILHAMENTO = "Fendilhamento no topo"

CAMPOS: tuple[Campo, ...] = (
    *_grupo(DADOS, "Geometria",
        ("h_secao", "Lado h (m)", {"ajuda": "Direção de H_x e de M_Sd,x."}),
        ("b_secao", "Lado b (m)", {"ajuda": "Direção de H_y e de M_Sd,y."}),
        ("ell", "Altura do pilarete ℓ (m)", {
            "ajuda": "Do topo da sapata até o topo do pilarete, medida real."}),
        ("vinculacao", "Vínculo", {"tipo": "lista", "opcoes": (
            (ENGASTADO_BASE_LIVRE_TOPO, "Engastado na base e livre no topo"),
            (VINCULADO_DOIS_EXTREMOS, "Preso nas duas pontas")), "ajuda":
            "Livre no topo, a Norma dá o comprimento equivalente: duas vezes a altura "
            "(NBR 6118, 15.8.2). Preso nas duas pontas, informe os dois comprimentos "
            "abaixo (15.6)."}),
        ("ell_e_declarado", "Comprimento equivalente ℓ_e (m)", {
            "ajuda": "Só com o pilarete preso nas duas pontas (NBR 6118, 15.6)."}),
        ("ell_0", "Distância entre as faces dos apoios ℓ_0 (m)", {
            "ajuda": "Só com o pilarete preso nas duas pontas (NBR 6118, 15.6)."}),
        ("secao_constante", "A seção é igual em toda a altura?", {
            **_PERGUNTA, "ajuda": "A conta de 15.8.1 só vale com seção constante."}),
        ("armadura_constante", "A armadura é igual em toda a altura?", {
            **_PERGUNTA, "ajuda": "Fala das barras longitudinais. A conta de 15.8.1 só "
                                  "vale com armadura constante."})),
    *_grupo(DADOS, "Materiais e execução",
        ("f_ck_MPa", "Concreto f_ck (MPa)", {
            "ajuda": "O concreto do pilarete, que pode não ser o da sapata. Classes C20 "
                     "a C90."}),
        ("f_yk_longitudinal_MPa", "Aço das barras f_yk (MPa)", {}),
        ("f_yk_estribo_MPa", "Aço dos estribos f_yk (MPa)", {}),
        ("condicoes_desfavoraveis_de_execucao",
         "A execução tem condições desfavoráveis?", {
             **_PERGUNTA, "ajuda": "Transporte ruim, adensamento manual ou concretagem "
             "difícil pelas armaduras: γ_c é multiplicado por 1,1 (NBR 6118, 12.4.1)."}),
        ("idade_maior_ou_igual_28_dias", "O concreto terá 28 dias ou mais?", {
            **_PERGUNTA, "ajuda": "Na data em que a carga entra (NBR 6118, 12.3.3)."}),
        ("classe_de_agressividade", "Classe de agressividade", {
            "tipo": "lista", "opcoes": tuple((c, c) for c in CLASSES_DE_AGRESSIVIDADE),
            "ajuda": "NBR 6118, Tabela 6.1. Define o cobrimento mínimo da Tabela 7.2."}),
        ("d_agregado_mm", "Brita, dimensão máxima (mm)", {
            "ajuda": "Entra no espaço livre mínimo entre as barras (18.4.2.2)."}),
        ("cobrimento_declarado_mm", "Cobrimento (mm)", {"ajuda":
            "É comparado com o mínimo da Tabela 7.2. As posições das barras dão a altura "
            "útil e os braços de alavanca. Como os dois descrevem a mesma distância, o "
            "programa os compara: se as barras derem cobrimento menor que o informado, a "
            "verificação é recusada. Informar 45 mm com barras a 30 mm aumentaria a "
            "resistência no papel, do lado inseguro."})),
    *_grupo(DADOS, GRUPO_COEFICIENTES,
        ("gamma_c_base", "γ_c do concreto", {"padrao": "1,4", "ajuda":
            "NBR 6118, Tabela 12.1: 1,4 nas combinações normais. A correção de 12.4.1 "
            "vem da pergunta sobre a execução."}),
        ("gamma_s", "γ_s do aço", {"padrao": "1,15", "ajuda":
            "NBR 6118, Tabela 12.1: 1,15 nas combinações normais."})),
    *_grupo(DADOS, "Esforços de cálculo",
        ("N_d", "Força normal N_d (kN, de cálculo)", {"ajuda": "Compressão é positiva."}),
        ("M_Sd_x", "Momento M_Sd,x, no plano de h (kN·m, de cálculo)", {}),
        ("M_Sd_y", "Momento M_Sd,y, no plano de b (kN·m, de cálculo)", {}),
        ("H_x", "Força horizontal H_x, na direção de h (kN, de cálculo)",
         {"ajuda": _AJUDA_H}),
        ("H_y", "Força horizontal H_y, na direção de b (kN, de cálculo)",
         {"ajuda": _AJUDA_H}),
        ("T_d", "Torção T (kN·m, de cálculo)", {**_OPCIONAL, "ajuda":
            "Deixe em branco se não houver esse dado. Zero quer dizer que não há "
            "torção."})),
    *_grupo(DADOS, "Ligação com a sapata",
        ("tipo_de_junta", "Junta com a sapata", {"tipo": "lista", "opcoes": (
            (MONOLITICO, "Monolítica"),
            (JUNTA_COM_ADERENCIA_DECLARADA, "Com aderência garantida, por declaração"),
            (JUNTA_SEM_ADERENCIA_ASSEGURADA, "Sem aderência garantida")), "ajuda":
            "NBR 6118, 21.6. Com junta e força horizontal o programa recusa: a passagem "
            "da força pela junta não é calculada."}),
        ("emenda_na_base", "Barras na base", {"tipo": "lista", "padrao": COM_EMENDA,
            "opcoes": ((COM_EMENDA, "Emendadas com esperas da sapata"),
                       (SEM_EMENDA, "Descem inteiras até a sapata"))}),
        ("boa_aderencia", "Boa aderência na emenda?", {
            **_PERGUNTA, "ajuda": "Barras verticais estão em boa situação (NBR 6118, "
                                  "9.3.2.1)."}),
        ("armadura_tracionada_em_alguma_combinacao",
         "Alguma combinação traciona as barras?", {
             **_PERGUNTA, "ajuda": "Se sim, a emenda é calculada como tracionada e fica "
                                   "maior (NBR 6118, 9.5.2.1 e 9.5.2.2)."}),
        ("A_s_calculada", "Área calculada A_s,calc (m²)", {
            **_OPCIONAL, "nota": "Opcional. Em branco, a emenda não é reduzida.",
            "ajuda": "Área pedida pela conta. Se for menor que a colocada, o comprimento "
                     "de ancoragem diminui na mesma proporção (NBR 6118, 9.4.2.5)."})),
    *_grupo(DADOS, GRUPO_CORTANTE,
        ("modelo_de_calculo", "Modelo do cortante", {"tipo": "lista", "opcoes": (
            (MODELO_I, "Modelo I (θ = 45°)"), (MODELO_II, "Modelo II (θ informado)")),
            "ajuda": "NBR 6118, 17.4.2.2 e 17.4.2.3. A Norma traz os dois e não diz qual "
                     "usar."}),
        ("theta_biela_graus", "Ângulo das bielas θ (graus)", {
            "ajuda": "Só no Modelo II, entre 30° e 45°."}),
        ("numero_de_ramos", "Estribo", {
            "tipo": "lista", "opcoes": RAMOS, "ajuda":
            "Duplo é o estribo externo mais um interno fechado, e pede pelo menos quatro "
            "barras na face. A área por metro sai do estribo informado em Armaduras."}),
        ("N_gamma_f_1", "Normal com γ_f = 1,0 (kN), diferente de N_d", {
            **_OPCIONAL, "nota": "Em branco, V_c não aumenta com a compressão.", "ajuda":
            "A normal da mesma combinação de N_d, sem a majoração. Serve só ao momento "
            "que anula a compressão na borda, M_0 (NBR 6118, 17.4.2.2)."}),
        ("normal_de_compressao_em_todas_as_combinacoes",
         "A normal é de compressão em todas as combinações", {
             "tipo": "marca", "opcional": True, "ajuda":
             "Marque só se for verdade em todas. Sem a marca, o estribo mínimo é sempre "
             "exigido, que é o lado seguro (NBR 6118, 17.4.1.1.2)."})),
    *_grupo(DADOS, GRUPO_FENDILHAMENTO,
        ("tipo_de_topo", "O que chega no topo", {
            "tipo": "lista", "padrao": TOPO_NAO_INFORMADO, "opcoes": (
                (TOPO_NAO_INFORMADO, "Não informado"),
                (TOPO_PILAR_MESMA_SECAO, "Pilar de concreto da mesma seção"),
                (TOPO_PILAR_MENOR, "Pilar de concreto menor"),
                (TOPO_PLACA_METALICA, "Placa metálica com chumbadores")), "ajuda":
            "Carga em área menor que a seção abre o concreto no topo e pede estribos "
            "concentrados (NBR 6118, 21.2.1)."}),
        ("F_fend_x_d", "Força de tração na direção de h (kN)", {
            **_OPCIONAL, "nota": SEM_FORCA_DE_NORMA}),
        ("F_fend_y_d", "Força de tração na direção de b (kN)", _OPCIONAL),
        ("h_fend", "Altura do trecho (m)", {**_OPCIONAL,
                                            "ajuda": "A partir do topo do pilarete."}),
        ("fonte_fend",
         "De onde vieram esses valores (livro e página, ou modelo próprio)",
         {"tipo": "texto", "opcional": True})),
    *_grupo(ARMADURAS, "Barras",
        ("phi_longitudinal_mm", "Bitola das barras φ (mm)", {"ajuda":
            "Uma bitola só para todas as barras: espaçamento, cobrimento e ancoragem são "
            "verificados com ela. A área de cada barra sai da bitola."}),
        ("espacamento_entre_eixos_mm", "Menor vão entre eixos das barras (mm)", {
            "nota": "Meça nas posições das barras. Maior que o real, o programa recusa.",
            "ajuda": "O programa compara este valor com as posições: ele tem de ser menor "
                     "ou igual ao menor vão real. O limite máximo de 18.4.2.2 usa o maior "
                     "vão real, não este número. Informe o valor verdadeiro."})),
    *_grupo(ARMADURAS, "Estribos",
        ("phi_t_mm", "Bitola do estribo φ_t (mm)", {}),
        ("s_estribo_mm", "Espaçamento dos estribos s (mm)", {}),
        ("s_estribo_base_mm", "Espaçamento na base (mm)", {
            **_OPCIONAL, "ajuda": "No trecho da emenda. Em branco, igual ao do meio."}),
        ("s_estribo_topo_mm", "Espaçamento no topo (mm)", {
            **_OPCIONAL, "ajuda": "No trecho do topo. Em branco, igual ao do meio."})),
)
TRAVADOS = frozenset(c.chave for c in CAMPOS if c.grupo == GRUPO_COEFICIENTES)
POR_CHAVE = {c.chave: c for c in CAMPOS}
ACEITE = Campo("aceite_compressao_com_torcao", "Aceito este valor porque", "texto",
               "Resultado", opcional=True)

_DO_VINCULO = ("ell_e_declarado", "ell_0")
_DO_CORTANTE = tuple(c.chave for c in CAMPOS if c.grupo == GRUPO_CORTANTE)
_DO_FENDILHAMENTO = ("F_fend_x_d", "F_fend_y_d", "h_fend", "fonte_fend")
_DA_ARMADURA = tuple(c.chave for c in CAMPOS if c.pagina == ARMADURAS)


# --------------------------------------------------------------------------- #
#  Estado
# --------------------------------------------------------------------------- #
def novo() -> dict[str, Any]:
    """O módulo recém-aberto: só os dois coeficientes escritos."""
    return {**{c.chave: c.padrao for c in CAMPOS}, ACEITE.chave: "", "barras": [],
            "origem": DIGITADAS}


def numero(texto: str) -> float | None:
    """`None` se não for um número."""
    try:
        valor = float(texto.strip().replace(",", "."))
    except ValueError:
        return None
    return valor if abs(valor) < float("inf") else None


def escrever(valor: float) -> str:
    """Com todos os algarismos: arredondar a posição causaria recusa."""
    return repr(float(valor)).removesuffix(".0").replace(".", ",")


def curto(texto: str) -> str:
    """Como o número guardado aparece no campo: até quatro casas."""
    valor = numero(texto)
    if valor is None or len(texto.partition(",")[2]) <= 4:
        return texto
    return escrever(round(valor, 4))


def _lido(valor: object) -> str:
    """O valor recusado, com vírgula decimal."""
    if isinstance(valor, (tuple, list)):
        return "(" + "; ".join(map(_lido, valor)) + ")"
    if isinstance(valor, float):
        return escrever(round(valor, 4))
    return str(valor)


def apagados(estado: Mapping[str, Any]) -> tuple[frozenset[str], str]:
    """Campos que não se aplicam e o que dizer do cortante. A faixa vem do núcleo."""
    fora: set[str] = set()
    if estado["vinculacao"] != VINCULADO_DOIS_EXTREMOS:
        fora.update(_DO_VINCULO)
    if estado["emenda_na_base"] == SEM_EMENDA:
        fora.add("s_estribo_base_mm")
    if estado["tipo_de_topo"] not in (TOPO_PILAR_MENOR, TOPO_PLACA_METALICA):
        fora.update(_DO_FENDILHAMENTO)
    if estado["modelo_de_calculo"] != MODELO_II:
        fora.add("theta_biela_graus")
    medidas = {k: numero(estado[k]) for k in ("ell", "h_secao", "b_secao")}
    aviso = FALTA_GEOMETRIA
    if None not in medidas.values():
        try:
            baixa = classificar_faixa(**medidas).faixa != FAIXA_A_ELEMENTO_LINEAR
            aviso = FAIXA_BAIXA if baixa else ""
        except RecusaForaDeDominio:
            pass
    if aviso:
        fora.update(_DO_CORTANTE)
    return frozenset(fora), aviso


def acertar(estado: dict[str, Any]) -> dict[str, Any]:
    """Esvazia o que deixou de se aplicar: a tela mostra o que envia
    (REQ-UI-PILARETE-04)."""
    fora, _ = apagados(estado)
    return {**estado, **{k: "" for k in fora}}


def mudar(estado: dict[str, Any], chave: str, valor: Any) -> dict[str, Any]:
    """O estado depois de uma edição. O motivo de aceite valia para a tensão de
    antes; mexer numa posição faz dela uma posição digitada."""
    depois = {**estado, chave: valor}
    if chave != ACEITE.chave:
        depois[ACEITE.chave] = ""
    if chave == "barras":
        depois["origem"] = DIGITADAS
    return acertar(depois)


# --------------------------------------------------------------------------- #
#  Ida ao núcleo
# --------------------------------------------------------------------------- #
class DadosIncompletos(ValueError):
    """Campos por preencher ou com texto que não é número, todos de uma vez."""


def _conferir(estado: Mapping[str, Any], fora: frozenset[str],
              paginas: tuple[str, ...]) -> None:
    linhas = []
    for pagina in paginas:
        campos = [c for c in CAMPOS if c.pagina == pagina and c.chave not in fora]
        vazios = [c.curto for c in campos if not c.opcional and not estado[c.chave]
                  .strip()]
        ruins = [c.curto for c in campos if c.tipo == "num" and estado[c.chave].strip()
                 and numero(estado[c.chave]) is None]
        if pagina == ARMADURAS:
            if not estado["barras"]:
                vazios.append("Posições das barras")
            for i, posicao in enumerate(estado["barras"], start=1):
                for texto, lado in zip(posicao, "hb", strict=True):
                    nome = f"Barra {i} na direção de {lado}"
                    if not texto.strip():
                        vazios.append(nome)
                    elif numero(texto) is None:
                        ruins.append(nome)
        if vazios:
            linhas.append(f"Falta em {pagina}: {', '.join(vazios)}.")
        if ruins:
            linhas.append(f"Não é número em {pagina}: {', '.join(ruins)}.")
    if linhas:
        raise DadosIncompletos("\n".join(linhas))


def _valor(campo: Campo, texto: str) -> Any:
    if campo.tipo == "num":
        return numero(texto)
    if campo.tipo == "pergunta":
        return {SIM: True, NAO: False}.get(texto)
    if campo.tipo == "marca":
        return texto == SIM
    if campo.chave == "numero_de_ramos":
        return int(texto) if texto else None
    return texto.strip() or None


def _dados(estado: Mapping[str, Any], paginas: tuple[str, ...]) -> dict[str, Any]:
    fora, _ = apagados(estado)
    _conferir(estado, fora, paginas)
    dados = {c.chave: None if c.chave in fora and c.tipo != "marca"
             else _valor(c, estado[c.chave]) for c in CAMPOS if c.pagina in paginas}
    dados["alpha_estribo_graus"] = (None if "modelo_de_calculo" in fora
                                    else ALPHA_ESTRIBO_DESTA_VERSAO)
    return dados


def dados(estado: Mapping[str, Any]) -> DadosDoPilarete:
    """A entrada do núcleo. Levanta `DadosIncompletos`."""
    d = _dados(estado, (DADOS, ARMADURAS))
    area = area_barra(d["phi_longitudinal_mm"])
    barras = tuple(BarraLongitudinal(pos_h=numero(h), pos_b=numero(b), area=area)
                   for h, b in estado["barras"])
    return DadosDoPilarete(
        **d, barras=barras, numero_de_barras=len(barras),
        aceite_compressao_com_torcao=estado[ACEITE.chave].strip(),
        origem_das_posicoes=estado["origem"])


def verificar(estado: Mapping[str, Any]) -> ResultadoPilarete:
    """Levanta `DadosIncompletos` ou `RecusaForaDeDominio`, que não é
    reprovação."""
    return verificar_pilarete(dados(estado))


def escolher(estado: Mapping[str, Any],
             criterios: CriteriosDaBusca | None = None) -> ResultadoDaEscolha:
    """As armaduras que o núcleo propõe para os dados da página Dados."""
    d = _dados(estado, (DADOS,))
    return escolher_armaduras({k: v for k, v in d.items()
                               if k not in CAMPOS_DA_ARMADURA}, criterios)


def usar(estado: dict[str, Any], adotado: DadosDoPilarete) -> dict[str, Any]:
    """Põe nos campos a armadura escolhida, sem arredondar."""
    novos = {k: "" if getattr(adotado, k) is None else escrever(getattr(adotado, k))
             for k in _DA_ARMADURA}
    if "numero_de_ramos" not in apagados(estado)[0]:
        novos["numero_de_ramos"] = str(adotado.numero_de_ramos or "")
    return {**estado, **novos, ACEITE.chave: "", "origem": DO_PROGRAMA,
            # Valia para as barras de antes; a busca não reduz a emenda.
            "A_s_calculada": escrever(adotado.A_s_calculada)
            if adotado.A_s_calculada else "",
            "barras": [[escrever(b.pos_h), escrever(b.pos_b)] for b in adotado.barras]}


FORCA_DA_RECUSA = {
    DECLARADO_EM_TEXTO:
        "Limite escrito na NBR 6118:2023. Só muda se a Norma mudar.",
    DECLARADO_PELO_USUARIO:
        "A Norma exige esta declaração e o programa não pode supor a resposta.",
    ESCOPO_DESTA_VERSAO:
        "Limite deste programa, não da Norma: ela admite mais, e a parte fora do limite "
        "não foi feita.",
    NAO_DECLARADO_NA_FONTE:
        "A NBR 6118:2023 não trata deste caso, e o programa não tem outra fonte. Não há "
        "conta a fazer, o que é diferente de o programa não a fazer.",
}
"""REQ-UI-PILARETE-08: as quatro origens de uma recusa."""


_INTERNOS = tuple((re.compile(rf"(?<![\w.]){nome}(?!\w)"), simbolo) for nome, simbolo in (
    ("h_secao", "h"), ("b_secao", "b"), ("ell_e_declarado", "ℓ_e"), ("ell_e", "ℓ_e"),
    ("ell_0", "ℓ_0"), ("ell", "ℓ"), ("lambda_esbeltez", "Esbeltez λ"),
    ("lambda_1", "λ_1"), ("lambda", "λ"), ("theta_biela_graus", "θ"),
    ("theta_biela", "θ"), ("alpha_estribo_graus", "Ângulo dos estribos"),
    ("phi_longitudinal_mm", "φ"), ("phi_longitudinal", "φ"), ("phi_t_mm", "φ_t"),
    ("phi_t", "φ_t"), ("phi_mm", "φ"), ("phi", "φ"), ("gamma_c_base", "γ_c"), ("gamma_c", "γ_c"),
    ("gamma_s", "γ_s"), ("gamma_n", "γ_n"), ("gamma_f", "γ_f"),
    ("eta_c", "η_c"),
    ("numero_de_barras", "número de barras"), ("numero_de_ramos", "número de ramos"),
    ("cobrimento_declarado_mm", "cobrimento"),
    ("espacamento_entre_eixos_mm", "vão entre eixos"), ("s_estribo_mm", "s"),
    ("tipo_de_junta", "Junta com a sapata"), ("he", "Espessura da parede h_e"),
    ("area_da_secao_cm2", "Área da seção"), ("A_s_calculada", "A_s,calc"),
    ("N_gamma_f_1", "Normal com γ_f = 1,0"), ("A_sw_por_s", "A_sw/s"),
    ("barras", "barras"), ("pos_h", "posição em h"), ("pos_b", "posição em b"),
    ("cota_h_m", "posição em h"), ("cota_b_m", "posição em b")))
"""Os nomes do código não aparecem na tela (REQ-UI-PILARETE-14)."""


_COMPOSTOS = {
    "(H_x, H_y)": "Cortantes H_x e H_y",
    "(tipo_de_junta, H_x, H_y)": "Junta com a sapata e cortantes H_x e H_y",
    "(numero_de_barras, len(barras))": "Número de barras e barras na tabela",
    "(phi_longitudinal_mm, BarraLongitudinal.area)": "Bitola e área das barras",
    "(espacamento_entre_eixos_mm, posições das barras)":
        "Vão entre eixos e posição das barras",
    "posições das barras (pos_h, pos_b)": "Posição das barras",
    "posições das barras (barra INTERIOR à seção)": "Posição das barras",
    "áreas das barras (bitolas mistas)": "Áreas das barras",
    "c1 (posição das barras de canto)": "Posição das barras de canto",
    "b_min_cm (menor dimensão da seção do pilarete)": "Menor lado do pilarete",
    "razao_h_max_sobre_b_min": "Relação entre os lados",
    "razão comprimento/maior dimensão da seção": "Altura sobre o maior lado",
    "razao_14_4_1 (ell / max(b_secao, h_secao))": "Altura sobre o maior lado",
    "ell_e_declarado / ell_0 / h_secao": "ℓ_e, ℓ_0 e h",
    "categoria do aço longitudinal": "Aço das barras",
    "categoria_do_aco_longitudinal": "Aço das barras",
    "arranjo_de_armadura": "Arranjo das barras",
    "metodo_de_seguranca": "Método de segurança",
    "origem_das_posicoes": "Origem das posições",
    "bitolas_das_barras_mm": "Bitolas das barras (mm)",
    "bitolas_dos_estribos_mm": "Bitolas dos estribos (mm)",
    "espacamentos_mm": "Espaçamentos (mm)",
    "maximo_de_opcoes": "Número de opções",
    "barras": "Distância entre duas barras (mm)",
    "(cobrimento_declarado_mm, posições das barras) — plano de h":
        "Cobrimento e posição das barras em h (mm; m)",
    "(cobrimento_declarado_mm, posições das barras) — plano de b":
        "Cobrimento e posição das barras em b (mm; m)",
    "N_Sd": "N_Sd", "V_Sd": "V_Sd"}
"""Recusas que não são de um campo só."""


def texto_da_recusa(erro: RecusaForaDeDominio) -> str:
    """A recusa inteira, com os símbolos no lugar dos nomes do código."""
    nome = (POR_CHAVE[erro.parametro].curto if erro.parametro in POR_CHAVE
            else _COMPOSTOS.get(erro.parametro, erro.parametro))
    texto = "\n".join(filter(None, (
        f"{nome} = {_lido(erro.valor)}, fora do que o programa aceita ({erro.intervalo}).",
        f"Fonte do limite: {erro.fonte}.",
        FORCA_DA_RECUSA.get(erro.forca, erro.forca), erro.sugestao)))
    for padrao, simbolo in _INTERNOS:
        texto = padrao.sub(simbolo, texto)
    return texto


# --------------------------------------------------------------------------- #
#  O que aparece
# --------------------------------------------------------------------------- #
NOMES_DOS_TRECHOS = {BASE: "Base", CORRENTE: "Meio", TOPO: "Topo"}
ATENDE, NAO_ATENDE, FALTA_DECIDIR, NAO_VERIFICADO, NAO_SE_APLICA = SITUACOES = (
    "Atende", "Não atende", "Falta decidir", "Não verificado", "Não se aplica")
COLUNAS_DAS_OPCOES = ("Barras", "Estribos na base", "Estribos no meio",
                      "Estribos no topo", "Grampos", "Área de aço (cm²)",
                      "Aço total (kg)")
COLUNAS_DO_RESULTADO = ("Verificação", "Valor", "Limite", "Situação")


def bitola(mm: float) -> str:
    return "φ " + n(mm, 1).removesuffix(",0")


def espacamento(mm: float) -> str:
    return "c/ " + n(mm / 10, 1).removesuffix(",0") + " cm"


def linhas_das_opcoes(escolha: ResultadoDaEscolha) -> list[tuple[str, ...]]:
    linhas = []
    for o in escolha.opcoes:
        trechos = {t.nome: f"{bitola(t.phi_t_mm)} {espacamento(t.s_mm)}"
                   for t in o.resultado.trechos if t.comprimento > 0}
        linhas.append((
            f"{len(o.dados.barras)} {bitola(o.dados.phi_longitudinal_mm)}",
            *(trechos.get(k, "—") for k in (BASE, CORRENTE, TOPO)),
            str(len(o.resultado.grampos)), n(o.A_s * 1e4),
            n(o.massa_longitudinal_kg + o.massa_transversal_kg, 1)))
    return linhas


def nenhuma_opcao(escolha: ResultadoDaEscolha) -> str:
    return ("Nenhuma armadura da busca atende. O que mais eliminou opções: "
            f"{escolha.principal_motivo}. Aumente a seção ou reveja os critérios.")


SEM_ESCOLHA = ("Clique em Escolher armaduras, no alto, para ver até quatro opções que "
               "atendem.")
CAMPOS_DA_BUSCA = (
    ("bitolas_das_barras_mm", "Bitolas das barras (mm)", 1.0),
    ("bitolas_dos_estribos_mm", "Bitolas dos estribos (mm)", 1.0),
    ("espacamentos_mm", "Espaçamentos (cm)", 10.0))
"""Critérios da busca: campo do núcleo, nome na tela e o divisor para a unidade da
tela."""


def busca_padrao() -> dict[str, str]:
    padrao = CriteriosDaBusca()
    return {chave: "; ".join(escrever(v / divisor) for v in getattr(padrao, chave))
            for chave, _, divisor in CAMPOS_DA_BUSCA}


def ler_busca(textos: Mapping[str, str]) -> CriteriosDaBusca:
    valores = {}
    for chave, nome, divisor in CAMPOS_DA_BUSCA:
        numeros = [numero(t) for t in textos[chave].split(";") if t.strip()]
        if not numeros or None in numeros:
            raise DadosIncompletos(
                f"Critérios da busca: {nome} deve ter números separados por ponto e "
                "vírgula.")
        valores[chave] = tuple(v * divisor for v in numeros if v is not None)
    return CriteriosDaBusca(**valores)


@dataclass(frozen=True)
class LinhaDoResultado:
    nome: str
    valor: str
    limite: str
    situacao: str
    """Uma de `SITUACOES`."""
    texto: str = ""


@dataclass(frozen=True)
class Quadro:
    """A página Resultado (REQ-UI-PILARETE-14, item 3)."""

    veredito: str
    atendido: bool
    linhas: tuple[LinhaDoResultado, ...]
    decidir: bool
    """Falta aceitar, com motivo, a tensão na faixa do meio."""
    destaques: tuple[str, ...]
    """O que não foi verificado e os avisos: ficam sempre à vista."""
    notas: tuple[str, ...]
    memorial: str


def _medida(valor: float | None, unidade: str, inteiro: bool) -> str:
    if valor is None:
        return "—"
    casas = 0 if inteiro else 1 if unidade in ("mm", "cm", "kN", "%") else 2
    return n(valor, casas) + (f"\u00a0{unidade}" if unidade else "")


def _linha(grupo: list[Verificacao], decidir: bool) -> LinhaDoResultado:
    """As conferências de mesmo nome (o mínimo e o máximo de uma bitola) numa linha."""
    v = grupo[0]
    # Contagens não têm casas decimais; índices, cujo limite é 1, têm.
    inteiro = not v.unidade and (v.limite or 0) > 1
    # De dois máximos vale o menor; de dois mínimos, o maior.
    maximos = [x for x in grupo if x.limite_e_maximo]
    minimos = [x for x in grupo if not x.limite_e_maximo]
    valem = [*sorted(minimos, key=lambda x: -(x.limite or 0))[:1],
             *sorted(maximos, key=lambda x: x.limite or 0)[:1]]
    limites = [("até " if x.limite_e_maximo else "no mínimo ")
               + _medida(x.limite, x.unidade, inteiro) for x in valem]
    trecho = f" ({NOMES_DOS_TRECHOS[v.trecho].lower()})" if v.trecho else ""
    situacao = (FALTA_DECIDIR if decidir else
                ATENDE if all(x.atende for x in grupo) else NAO_ATENDE)
    return LinhaDoResultado(v.nome + trecho, _medida(v.valor, v.unidade, inteiro),
                            " e ".join(limites), situacao,
                            " ".join(x.texto for x in valem if x.texto))


def _torcao(r: ResultadoPilarete, outras: list[LinhaDoResultado]) -> LinhaDoResultado:
    if r.torcao is not None:
        # O pior dos itens da torção, inclusive os do estribo, que têm linha própria.
        dela = {x.situacao for x in outras if "torção" in x.nome
                or x.nome.startswith("Armadura transversal mínima")}
        return LinhaDoResultado("Torção", f"{n(r.torcao.T_Sd)}\u00a0kN·m", "", next(
            s for s in (NAO_ATENDE, FALTA_DECIDIR, ATENDE) if s in dela))
    situacao, texto = {
        TORCAO_NAO_INFORMADA: (NAO_VERIFICADO, "Não informada: não verificada."),
        TORCAO_ZERO: (NAO_SE_APLICA, "Informada igual a zero."),
        TORCAO_RECUSADA: (NAO_VERIFICADO, ("Não verificada: a altura é menor que 3 vezes "
                                          "o maior lado.")),
    }[r.situacao_da_torcao]
    return LinhaDoResultado("Torção", "", "", situacao, texto)


def _fendilhamento(r: ResultadoPilarete) -> LinhaDoResultado:
    f = r.fendilhamento
    situacao, texto = {
        FENDILHAMENTO_ATENDE: (ATENDE, ("Atende aos valores informados. Fonte: "
                                       f"{f.dados.fonte if f.dados else ''}.")),
        FENDILHAMENTO_NAO_ATENDE: (NAO_ATENDE, "Não atende aos valores informados."),
        FENDILHAMENTO_NAO_SE_APLICA: (
            NAO_SE_APLICA, ("Não se aplica: a carga entra pela seção inteira, conforme "
                           "informado.")),
    }.get(f.situacao, (NAO_VERIFICADO, ("Não verificado: falta informar a força, a altura "
                                       "ou a fonte.")))
    if f.tipo_de_topo == TOPO_NAO_INFORMADO:
        texto = f"Não verificado: {f.motivo[:1].lower()}{f.motivo[1:]}"
    if f.tipo_de_topo == TOPO_PLACA_METALICA:
        texto += (" Os chumbadores, a borda e a pressão sob a placa não são verificados "
                  "aqui.")
    return LinhaDoResultado("Fendilhamento no topo", "", "", situacao, texto)


def linhas_do_resultado(r: ResultadoPilarete) -> tuple[LinhaDoResultado, ...]:
    """Uma linha por verificação, com as que não atendem primeiro."""
    grupos: dict[tuple, list[Verificacao]] = {}
    for v in r.verificacoes:
        grupos.setdefault((v.nome, v.trecho), []).append(v)
    decisao = (r.torcao is not None and r.torcao.situacao_da_compressao
               == COMPRESSAO_DECISAO_DO_ENGENHEIRO)
    linhas = [_linha(g, decisao and g[0].nome == "Compressão com torção")
              for g in grupos.values()]
    if r.elu_cortante is None:
        linhas.append(LinhaDoResultado("Cortante", "", "", NAO_VERIFICADO, FAIXA_BAIXA))
    if r.traspasse is None:
        linhas.append(LinhaDoResultado(
            "Emenda na base", "", "", NAO_SE_APLICA, "As barras descem inteiras até a "
            f"sapata e pedem {n(r.ell_b_nec_na_sapata * 100, 1)} cm de ancoragem reta "
            "dentro dela."))
    linhas += [_torcao(r, linhas), _fendilhamento(r)]
    primeiro = (NAO_ATENDE, FALTA_DECIDIR, NAO_VERIFICADO)
    return tuple(sorted(linhas, key=lambda x: primeiro.index(x.situacao)
                        if x.situacao in primeiro else len(primeiro)))


def quadro(d: DadosDoPilarete, r: ResultadoPilarete) -> Quadro:
    linhas = linhas_do_resultado(r)
    destaques = [*(frases_obrigatorias_da_faixa_B(r.classificacao)
                   if r.elu_cortante is None else ()),
                 "Não foi verificado: " + "; ".join(r.nao_verificados) + ".", *r.avisos]
    c, notas = r.classificacao, []
    notas.append(
        f"Altura ÷ maior lado = {n(c.razao_14_4_1)} (NBR 6118, 14.4.1: o cortante só é "
        "verificado a partir de 3,00). Esta conta não tem relação com a esbeltez.")
    if r.gamma_n_aplicado:
        pares = (("N_d", d.N_d, r.N_d_majorado, "kN"),
                 ("M_Sd,x", d.M_Sd_x, r.M_Sd_x_majorado, "kN·m"),
                 ("M_Sd,y", d.M_Sd_y, r.M_Sd_y_majorado, "kN·m"),
                 ("H_x", d.H_x, r.H_x_majorado, "kN"),
                 ("H_y", d.H_y, r.H_y_majorado, "kN"),
                 *((("T", d.T_d, r.T_d_majorado, "kN·m"),) if d.T_d else ()))
        notas.append(
            f"γ_n = 1,95 − 0,05·b = {n(r.gamma_n)} (NBR 6118, 13.2.3, lado menor que "
            "19 cm). Digitado → usado na conta: " + "; ".join(
                f"{nome} {n(a, 1)} → {n(b, 1)} {u}" for nome, a, b, u in pares) + ".")
    if r.hipoteses_declaradas:
        notas.append(f"Há {len(r.hipoteses_declaradas)} hipóteses declaradas no memorial.")
    return Quadro(r.nome_do_veredito, r.atendido, linhas,
                  any(x.situacao == FALTA_DECIDIR for x in linhas),
                  tuple(destaques), tuple(notas), "\n".join(r.memorial()))


# --------------------------------------------------------------------------- #
#  Projeto
# --------------------------------------------------------------------------- #
VERSAO_DO_BLOCO = 1
_GRAVADOS = [c.chave for c in CAMPOS]


def para_projeto(estado: Mapping[str, Any]) -> dict[str, Any] | None:
    """O bloco "pilarete" do arquivo, ou `None` se nada foi preenchido. Nunca leva
    resultado nem o motivo de aceite."""
    inicial = novo()
    if all(estado[k] == v for k, v in inicial.items() if k != ACEITE.chave):
        return None
    return {"versao": VERSAO_DO_BLOCO, "campos": {k: estado[k] for k in _GRAVADOS},
            "barras": [list(p) for p in estado["barras"]], "origem": estado["origem"]}


def do_projeto(bloco: Any) -> tuple[dict[str, Any], str]:
    """O estado gravado e um aviso, se algo não pôde ser lido."""
    if bloco is None:
        return novo(), ""
    try:
        if bloco["versao"] != VERSAO_DO_BLOCO:
            raise ValueError(bloco["versao"])
        campos, barras = bloco["campos"], bloco["barras"]
        textos = [*campos.values(), *(t for p in barras for t in p)]
        if (not all(isinstance(t, str) for t in textos)
                or any(len(p) != 2 for p in barras)
                or bloco["origem"] not in (DIGITADAS, DO_PROGRAMA)):
            raise ValueError("formato")
    except (KeyError, TypeError, ValueError, AttributeError):
        return novo(), BLOCO_ILEGIVEL
    estado, estranhos = novo(), []
    for c in CAMPOS:
        texto = campos.get(c.chave, "")
        validos = {"lista": [v for v, _ in c.opcoes], "pergunta": [SIM, NAO],
                   "marca": [SIM]}.get(c.tipo)
        if validos is not None and texto and texto not in validos:
            estranhos.append(c.curto)
            texto = ""
        estado[c.chave] = texto
    estado |= {"barras": [list(p) for p in barras], "origem": bloco["origem"]}
    aviso = (f"Pilarete: o arquivo tem uma opção desconhecida em {', '.join(estranhos)}. "
             "O campo abriu vazio." if estranhos else "")
    return acertar(estado), aviso


@dataclass
class Pilarete:
    """O módulo aberto: o que foi digitado e o que o núcleo respondeu. Editar apaga
    as respostas (REQ-UI-PILARETE-11)."""

    estado: dict[str, Any] = field(default_factory=novo)
    resultado: ResultadoPilarete | None = None
    entrada: DadosDoPilarete | None = None
    escolha: ResultadoDaEscolha | None = None
    recusa: str = ""
    falta: str = ""
    mudou_depois_da_escolha: bool = False
    apagou_a_area: bool = False
    pediu_escolha: bool = False
    """A falta ou a recusa é da busca, e aparece em Armaduras, não em Resultado."""

    def _limpar(self) -> None:
        self.resultado = self.entrada = self.escolha = None
        self.recusa = self.falta = ""
        self.pediu_escolha = False

    def mudar(self, chave: str, valor: Any) -> None:
        self.estado = mudar(self.estado, chave, valor)
        self._limpar()
        self.mudou_depois_da_escolha = (
            self.estado["origem"] == DO_PROGRAMA
            and (self.mudou_depois_da_escolha or chave != ACEITE.chave))
        self.apagou_a_area = False

    def abrir(self, bloco: Any) -> str:
        self.estado, aviso = do_projeto(bloco)
        self.mudou_depois_da_escolha = self.apagou_a_area = False
        self._limpar()
        return aviso

    def _tentar(self, fazer: Any) -> Any:
        self._limpar()
        try:
            return fazer()
        except DadosIncompletos as erro:
            self.falta = str(erro)
        except RecusaForaDeDominio as erro:
            self.recusa = texto_da_recusa(erro)
        except (ArithmeticError, ValueError):
            # O núcleo recusa o que não calcula; isto é a rede para o que ele não previu.
            self.recusa = FALHOU
        return None

    def verificar(self) -> None:
        opcoes = self.escolha
        self.resultado = self._tentar(lambda: verificar(self.estado))
        self.entrada = None if self.resultado is None else dados(self.estado)
        self.escolha = opcoes

    def escolher(self, busca: Mapping[str, str] | None = None) -> None:
        self.escolha = self._tentar(lambda: escolher(
            self.estado, None if busca is None else ler_busca(busca)))
        self.pediu_escolha = True

    def usar(self, indice: int) -> None:
        opcoes = self.escolha
        self.apagou_a_area = bool(self.estado["A_s_calculada"])
        self.estado = usar(self.estado, opcoes.opcoes[indice].dados)
        self.mudou_depois_da_escolha = False
        self.verificar()
        self.escolha = opcoes

    @property
    def no_lugar_das_opcoes(self) -> tuple[str, bool]:
        """O que dizer onde ficariam as opções, e se é um problema."""
        if self.escolha is not None:
            return ("", False) if self.escolha.opcoes else (nenhuma_opcao(self.escolha),
                                                            True)
        problema = (self.falta or self.recusa) if self.pediu_escolha else ""
        return problema or SEM_ESCOLHA, bool(problema)

    @property
    def no_lugar_do_resultado(self) -> tuple[str, str]:
        """Título e texto da página Resultado enquanto não há resultado."""
        if self.resultado is not None:
            return "", ""
        if self.pediu_escolha or not (self.falta or self.recusa):
            return "", SEM_RESULTADO
        return ("Faltam dados" if self.falta else "Fora do que o programa verifica",
                self.falta or self.recusa)

    @property
    def situacao(self) -> tuple[str, str, str]:
        """Selo, título e detalhe para a barra lateral. O atendimento é só do que foi
        verificado, e por isso não vira um "aprovado" (REQ-UI-PILARETE-07)."""
        if self.resultado is not None:
            faltam = len(self.resultado.exigencias_nao_atendidas)
            if not faltam:
                return "neutro", "Verificado", "Veja o Resultado"
            return "erro", "Não atende", f"{faltam} {'item' if faltam == 1 else 'itens'}"
        if self.recusa:
            return "alerta", "Recusado", "Veja o motivo"
        return "neutro", "Não verificado", ""

    @property
    def nota_das_posicoes(self) -> str:
        """O que fica escrito sob a tabela de posições."""
        if self.estado["origem"] != DO_PROGRAMA:
            return ""
        if self.mudou_depois_da_escolha:
            return DADOS_MUDARAM
        return POSICOES_DO_PROGRAMA + (AREA_APAGADA if self.apagou_a_area else "")
