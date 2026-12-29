"""
documento.py
------------
As peças de que o memorial é feito, sem dizer como cada uma aparece: quem as
mostra é `memorial_folhas.py` (tela e PDF) e `memorial_word.py` (Word). Assim os
dois arquivos trazem sempre o mesmo texto e os mesmos números.
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field, fields

TITULO = "MEMORIAL DE CÁLCULO"
SUBTITULO = "DIMENSIONAMENTO DE SAPATA ISOLADA"
DESCRICAO = "Verificações geotécnicas e estruturais da fundação direta"


@dataclass
class Identificacao:
    """O que identifica o documento. Campo vazio sai em amarelo no memorial."""

    obra: str = ""
    local: str = ""
    contratante: str = ""
    elemento: str = ""
    codigo: str = ""
    revisao: str = "00"
    data: str = ""              # dd/mm/aaaa; vazia, vale o dia da emissão
    responsavel: str = ""
    crea: str = ""
    email: str = ""
    telefone: str = ""
    cidade: str = ""


ROTULOS = {"obra": "Obra", "local": "Local", "contratante": "Contratante",
           "elemento": "Elemento", "codigo": "Código do documento",
           "revisao": "Revisão", "data": "Data",
           "responsavel": "Responsável técnico", "crea": "CREA nº",
           "email": "E-mail", "telefone": "Telefone", "cidade": "Cidade"}
DO_PROFISSIONAL = ("responsavel", "crea", "email", "telefone", "cidade")
"""Campos que não mudam de um projeto para outro."""

assert list(ROTULOS) == [f.name for f in fields(Identificacao)]


# ------------------------------------------------------------------ blocos
@dataclass
class Subtitulo:
    texto: str


@dataclass
class Paragrafo:
    texto: str


@dataclass
class Lista:
    itens: Sequence[str]


@dataclass
class Nota:
    texto: str


@dataclass
class Aviso:
    """Quadro de atenção, com fundo colorido."""

    titulo: str
    texto: str


@dataclass
class Conta:
    """Uma linha de cálculo: símbolo = fórmula = substituição = resultado."""

    simbolo: str
    formula: str
    substituicao: str
    resultado: str
    comparacao: str = ""        # "≤ σ_adm = 250,0 kPa"
    ok: bool | None = None

    def partes(self) -> list[str]:
        """Trechos antes do resultado, cada um com o seu sinal de igual."""
        return [f"{self.simbolo} = ", *(f"{t} = " for t in (
            self.formula, self.substituicao) if t)]


@dataclass
class Contas:
    linhas: Sequence[Conta]


@dataclass
class Tabela:
    legenda: str
    cabecalho: Sequence[str]
    linhas: Sequence[Sequence[str]]
    larguras: Sequence[float]           # proporções
    esquerda: Sequence[int] = (0,)      # colunas alinhadas à esquerda


@dataclass
class Figura:
    nome: str                           # função de `memorial_figuras`
    legenda: str
    altura: float                       # [mm], na largura do texto


@dataclass
class Veredito:
    texto: str
    ok: bool


@dataclass
class Capitulo:
    chave: str
    titulo: str
    blocos: list = field(default_factory=list)


@dataclass
class Documento:
    identificacao: Identificacao
    capitulos: list[Capitulo]
    anexos: list[Capitulo]
    aprovado: bool

    def numerados(self) -> list[tuple[str, Capitulo]]:
        """Capítulos de 1 em diante; anexos com letra."""
        return [(str(n), c) for n, c in enumerate(self.capitulos, start=1)] + [
            (f"Anexo {chr(64 + n)}", c)
            for n, c in enumerate(self.anexos, start=1)]


SITUACAO = {True: "ATENDE", False: "NÃO ATENDE"}
_MESES = ("janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho",
          "agosto", "setembro", "outubro", "novembro", "dezembro")


def data_por_extenso(data: str) -> str:
    """"05/03/2026" → "5 de março de 2026"; outro formato fica como está."""
    pedacos = data.split("/")
    if len(pedacos) == 3 and all(p.isdigit() for p in pedacos):
        dia, mes, ano = map(int, pedacos)
        if 1 <= mes <= 12:
            return f"{dia} de {_MESES[mes - 1]} de {ano}"
    return data


def linhas_de_identificacao(i: Identificacao) -> list[tuple[str, list[str]]]:
    """(rótulo, pedaços) do quadro inicial. Pedaço vazio vira `[Campo]`."""
    def campo(nome: str, vazio: str = "") -> str:
        return getattr(i, nome).strip() or f"[{vazio or ROTULOS[nome]}]"
    return [
        ("Obra:", [campo("obra")]),
        ("Local:", [campo("local")]),
        ("Contratante:", [campo("contratante")]),
        ("Elemento:", [campo("elemento", "Identificação da sapata")]),
        ("Responsável técnico:", [campo("responsavel"), " – CREA ",
                                  campo("crea")]),
        ("Documento / Revisão:", [campo("codigo"), " – Rev. ",
                                  campo("revisao"), f" – {i.data}"]),
    ]


def linha_do_rodape(i: Identificacao) -> list[str]:
    def campo(nome: str) -> str:
        return getattr(i, nome).strip() or f"[{ROTULOS[nome]}]"
    return [campo("responsavel"), " | CREA ", campo("crea"), " | ",
            campo("email"), " | ", campo("telefone")]


def vazio(pedaco: str) -> bool:
    """Se o pedaço é um campo por preencher, que sai em amarelo."""
    return pedaco.startswith("[") and pedaco.endswith("]")
