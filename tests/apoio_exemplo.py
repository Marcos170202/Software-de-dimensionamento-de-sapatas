"""O exemplo só com a sapata, para os testes que contam com os números dele."""
from unittest import mock

from ui.completo import exemplo


def carregar_so_a_sapata(app) -> None:
    with mock.patch.multiple(exemplo, completo=exemplo.dados, modulos=lambda: dict.fromkeys(
            ("pilarete", "melhoramento"))):
        app._carregar_exemplo()
