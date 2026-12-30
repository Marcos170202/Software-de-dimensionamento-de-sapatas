"""
memorial_opcoes.py
------------------
O que o usuário escolhe no memorial (identificação, capítulos, sumário) e a
geração dos arquivos. Serve à aba Memorial e à versão web.
"""
from __future__ import annotations

import json
from collections.abc import Collection, Sequence
from dataclasses import asdict, dataclass, field, fields, replace
from pathlib import Path

from .documento import DO_PROFISSIONAL, Documento, Identificacao
from .folhas import Folhas
from .memorial_conteudo import CAPITULOS, montar
from .memorial_folhas import diagramar
from .memorial_word import gerar_docx

ARQUIVO_DO_PROFISSIONAL = Path.home() / ".sapata7" / "responsavel.json"
"""Nome, CREA e contato ficam só no computador do usuário."""


@dataclass
class OpcoesMemorial:
    identificacao: Identificacao = field(default_factory=Identificacao)
    retirados: set[str] = field(default_factory=set)
    sumario: bool = True
    capitulo_em_folha_nova: bool = False
    com_pranchas: bool = False
    tensoes_por_camada: bool = False

    def para_dict(self) -> dict:
        return {**asdict(self), "retirados": sorted(self.retirados)}

    @classmethod
    def de_dict(cls, dados: object) -> OpcoesMemorial:
        """Recusa o que não reconhece, com `ValueError`."""
        if not isinstance(dados, dict):
            raise ValueError(  # noqa: TRY004 — o arquivo é que está errado
                "documento: esperado um objeto")
        identificacao = dados.get("identificacao", {})
        nomes = {f.name for f in fields(Identificacao)}
        if (not isinstance(identificacao, dict)
                or not set(identificacao) <= nomes
                or not all(isinstance(v, str) for v in identificacao.values())):
            raise ValueError("documento.identificacao: campos de texto entre "
                             + ", ".join(sorted(nomes)))
        retirados = dados.get("retirados", [])
        if (not isinstance(retirados, list)
                or not all(x in CAPITULOS for x in retirados)):
            raise ValueError("documento.retirados: capítulos entre "
                             + ", ".join(CAPITULOS))
        chaves = {}
        for nome in ("sumario", "capitulo_em_folha_nova", "com_pranchas",
                     "tensoes_por_camada"):
            if nome in dados:
                if not isinstance(dados[nome], bool):
                    raise ValueError(f"documento.{nome}: esperado true ou false")
                chaves[nome] = dados[nome]
        return cls(Identificacao(**identificacao), set(retirados), **chaves)

    def em_branco(self) -> int:
        """Campos que sairão em amarelo. A data em branco vale o dia de hoje."""
        return sum(not v.strip() for k, v in asdict(self.identificacao).items()
                   if k != "data")


@dataclass
class Memorial:
    """O memorial de um cálculo, pronto para mostrar e exportar."""

    documento: Documento
    folhas: Folhas
    paginas: dict[str, int]
    opcoes: OpcoesMemorial
    _res: object
    _modelo: dict

    def pdf(self) -> bytes:
        i = self.documento.identificacao
        return self.folhas.bytes(titulo_do_arquivo(i), i.responsavel)

    def docx(self) -> bytes:
        return gerar_docx(self.documento, self._res, self._modelo,
                          self.opcoes.sumario,
                          self.opcoes.capitulo_em_folha_nova, self.paginas)


def gerar(opcoes: OpcoesMemorial, sapata, res, modelo: dict, casos: Sequence = (),
          proveniencia: dict | None = None, enviados: Collection[str] = ()
          ) -> Memorial:
    documento = montar(opcoes.identificacao, sapata, res, casos, proveniencia,
                       enviados, opcoes.retirados, modelo.get("pe_arranque"),
                       opcoes.tensoes_por_camada)
    folhas, paginas = diagramar(documento, sapata, res, modelo, opcoes.sumario,
                                opcoes.capitulo_em_folha_nova,
                                opcoes.com_pranchas)
    return Memorial(documento, folhas, paginas, opcoes, res, modelo)


def titulo_do_arquivo(i: Identificacao) -> str:
    """Também o nome sugerido para o arquivo."""
    return " - ".join(x.strip() for x in ("Memorial de cálculo", i.elemento, i.obra)
                      if x.strip())


def nome_de_arquivo(i: Identificacao) -> str:
    return "".join("-" if c in '\\/:*?"<>|' or c < " " else c
                   for c in titulo_do_arquivo(i))[:120].strip(" .")


# --------------------------------------------------------------- responsável
def ler_profissional(i: Identificacao, caminho: Path | None = None
                     ) -> Identificacao:
    """Completa os campos vazios com os do último uso neste computador."""
    try:
        dados = json.loads((caminho or ARQUIVO_DO_PROFISSIONAL).read_text(
            encoding="utf-8"))
        guardados = {k: str(dados[k]) for k in DO_PROFISSIONAL
                     if dados.get(k) and not getattr(i, k).strip()}
    except (OSError, ValueError, AttributeError):
        return i
    return replace(i, **guardados)


def guardar_profissional(i: Identificacao, caminho: Path | None = None) -> None:
    destino = caminho or ARQUIVO_DO_PROFISSIONAL
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps({k: getattr(i, k) for k in DO_PROFISSIONAL},
                                  ensure_ascii=False, indent=2), encoding="utf-8")
