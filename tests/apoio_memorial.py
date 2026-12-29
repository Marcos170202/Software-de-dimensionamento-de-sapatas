"""Leitura das folhas do memorial, comum aos testes."""
from ui.completo.folhas import Texto


def texto_das_folhas(memorial) -> str:
    """Tudo o que as folhas mostram, com um espaço entre os pedaços."""
    return "\n".join(" ".join("".join(t.texto for t in i.trechos)
                              for i in f.itens if isinstance(i, Texto))
                     for f in memorial.folhas.paginas).replace("\u00a0", " ")
