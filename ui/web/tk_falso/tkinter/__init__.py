"""
Substituto do `tkinter` para o navegador, onde não há Tk.

Só o `Canvas` faz algo: guarda o que os desenhos do programa pedem, na ordem, e
`exportar()` devolve a lista para a página pintar. Qualquer outro nome vira uma
classe vazia, o bastante para importar os módulos da interface; nenhum widget é
criado aqui. Não vai no executável.
"""
from __future__ import annotations

from typing import Any

from .font import Font

END, TclVersion, TkVersion = "end", 8.6, 8.6


class TclError(Exception):
    pass


class Misc:
    def __init__(self, *_args: Any, **_kw: Any) -> None:
        pass

    def pack(self, *_a: Any, **_kw: Any) -> None:
        pass


class Variable:
    def __init__(self, _master: Any = None, value: Any = "", **_kw: Any) -> None:
        self._valor, self._avisos = value, []

    def get(self) -> Any:
        return self._valor

    def set(self, valor: Any) -> None:
        self._valor = valor
        for aviso in self._avisos:
            aviso()

    def trace_add(self, _modo: str, aviso: Any) -> None:
        self._avisos.append(aviso)


StringVar = IntVar = DoubleVar = BooleanVar = Variable


class Event:
    def __init__(self, x: float = 0, y: float = 0, delta: float = 0) -> None:
        self.x, self.y, self.delta = x, y, delta


class Canvas(Misc):
    """Itens em ordem de criação, como no Tk. `largura` e `altura` são as do
    desenho na página."""

    def __init__(self, _master: Any = None, largura: float = 600,
                 altura: float = 400, **opcoes: Any) -> None:
        self.largura, self.altura = largura, altura
        self.itens: dict[int, tuple[str, list[float], dict[str, Any]]] = {}
        self.quadro: list[list] | None = None
        """Formas que um pintor entregou prontas (`PoolWeb`)."""
        self._opcoes = {"background": "#ffffff", **opcoes}
        self._ligados: dict[str, list] = {}
        self._ultimo = 0

    # ---------------------------------------------------------------- itens
    def _criar(self, tipo: str, args: tuple, kw: dict) -> int:
        pontos: list[float] = []
        for a in args:
            for v in a if isinstance(a, (list, tuple)) else (a,):
                pontos.extend(v if isinstance(v, (list, tuple)) else (v,))
        self._ultimo += 1
        self.itens[self._ultimo] = tipo, pontos, dict(kw)
        return self._ultimo

    def create_line(self, *a: Any, **kw: Any) -> int:
        return self._criar("line", a, kw)

    def create_polygon(self, *a: Any, **kw: Any) -> int:
        return self._criar("polygon", a, kw)

    def create_rectangle(self, *a: Any, **kw: Any) -> int:
        return self._criar("rectangle", a, kw)

    def create_oval(self, *a: Any, **kw: Any) -> int:
        return self._criar("oval", a, kw)

    def create_arc(self, *a: Any, **kw: Any) -> int:
        return self._criar("arc", a, kw)

    def create_text(self, *a: Any, **kw: Any) -> int:
        return self._criar("text", a, kw)

    def type(self, item: int) -> str:
        return self.itens[item][0]

    def coords(self, item: int, *pontos: float) -> list[float]:
        if pontos and item in self.itens:
            self.itens[item][1][:] = pontos
        return self.itens[item][1]

    def itemconfigure(self, item: int, _cnf: Any = None, **kw: Any) -> None:
        if item in self.itens:
            self.itens[item][2].update(kw)

    itemconfig = itemconfigure

    def itemcget(self, item: int, opcao: str) -> Any:
        return self.itens[item][2].get(opcao, "")

    def delete(self, *itens: Any) -> None:
        for i in itens:
            if i == "all":
                self.itens.clear()
                self.quadro = None
            else:
                self.itens.pop(i, None)

    def find_all(self) -> tuple[int, ...]:
        return tuple(self.itens)

    def bbox(self, *itens: Any) -> tuple[float, float, float, float] | None:
        caixas = [_caixa(*self.itens[i]) for i in itens if i in self.itens]
        if not caixas:
            return None
        return (min(k[0] for k in caixas), min(k[1] for k in caixas),
                max(k[2] for k in caixas), max(k[3] for k in caixas))

    def tag_lower(self, *_a: Any) -> None:
        pass

    tag_raise = tag_lower

    # ---------------------------------------------------------------- janela
    def winfo_width(self) -> int:
        return int(self.largura)

    def winfo_height(self) -> int:
        return int(self.altura)

    def cget(self, opcao: str) -> Any:
        return self._opcoes.get({"bg": "background"}.get(opcao, opcao), "")

    def configure(self, **kw: Any) -> None:
        self._opcoes.update(kw)

    def bind(self, evento: str, funcao: Any, add: Any = None) -> None:
        self._ligados.setdefault(evento, []).append(funcao)

    def gerar(self, evento: str, x: float = 0, y: float = 0,
              delta: float = 0) -> None:
        for funcao in self._ligados.get(evento, ()):
            funcao(Event(x, y, delta))

    def after_idle(self, funcao: Any, *args: Any) -> str:
        funcao(*args)
        return ""

    def after(self, _ms: int, funcao: Any = None, *args: Any) -> str:
        if funcao:
            funcao(*args)
        return ""

    def after_cancel(self, _id: str) -> None:
        pass

    # ------------------------------------------------------------ exportação
    def exportar(self) -> list[list]:
        saida = list(self.quadro or ())
        for tipo, pontos, op in self.itens.values():
            if op.get("state") != "hidden":
                saida += _formas(tipo, pontos, op)
        return saida


def _formas(tipo: str, p: list[float], op: dict[str, Any]) -> list[list]:
    """O item como formas da página: ["p", pontos, cor, contorno, largura,
    opacidade], ["l", pontos, cor, largura, tracejado, seta] ou ["t", ...]."""
    from ui.web.pintor import texto
    cor, contorno = op.get("fill", ""), op.get("outline", "")
    larg = float(op.get("width") or 1)
    traco = list(op.get("dash") or ())
    if tipo == "text":
        return texto(p[0], p[1], str(op.get("text", "")), op.get("font"), cor or
                     "#000000", op.get("anchor", "center"),
                     float(op.get("angle") or 0), float(op.get("width") or 0))
    if tipo == "line":
        if op.get("smooth") and len(p) > 4:
            p = _suave(p)
        seta = op.get("arrow")
        forma = list(op.get("arrowshape") or (8, 10, 3))
        return [["l", p, cor or "#000000", larg, traco,
                 [seta, *forma] if seta and seta != "none" else 0]]
    if tipo == "rectangle":
        x0, y0, x1, y1 = p
        p = [x0, y0, x1, y0, x1, y1, x0, y1]
    elif tipo == "oval":
        x0, y0, x1, y1 = p
        return [["o", (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2,
                 cor, contorno if "outline" in op else "#000000", larg]]
    elif tipo == "arc":
        return []
    if "outline" not in op and tipo == "rectangle":
        contorno = "#000000"
    saida: list[list] = []
    if cor:
        saida.append(["p", p, cor, "" if traco else contorno, larg, 1])
    if contorno and (traco or not cor):
        saida.append(["l", [*p, *p[:2]], contorno, larg, traco, 0])
    return saida


def _suave(p: list[float]) -> list[float]:
    """As curvas do Tk (`smooth`): parábolas entre os meios dos trechos."""
    pts = list(zip(p[::2], p[1::2], strict=True))
    saida = [*pts[0]]
    for i in range(1, len(pts) - 1):
        a = pts[0] if i == 1 else _meio(pts[i - 1], pts[i])
        b = pts[-1] if i == len(pts) - 2 else _meio(pts[i], pts[i + 1])
        for k in range(1, 7):
            t = k / 6
            saida += [(1 - t) ** 2 * a[j] + 2 * t * (1 - t) * pts[i][j]
                      + t * t * b[j] for j in (0, 1)]
    return saida


def _meio(a: tuple[float, float], b: tuple[float, float]) -> tuple[float, float]:
    return (a[0] + b[0]) / 2, (a[1] + b[1]) / 2


def _caixa(tipo: str, p: list[float], op: dict[str, Any]
           ) -> tuple[float, float, float, float]:
    if tipo != "text":
        return min(p[::2]), min(p[1::2]), max(p[::2]), max(p[1::2])
    from ui.web.pintor import quebrar
    f = Font(font=op.get("font"))
    linhas = quebrar(str(op.get("text", "")), f, float(op.get("width") or 0))
    w = max(map(f.measure, linhas), default=0)
    h = f.metrics("linespace") * len(linhas)
    a = op.get("anchor", "center")
    x = p[0] - (0 if "w" in a and a != "s" else w if "e" in a and a != "center"
                else w / 2)
    y = p[1] - (0 if a[0] == "n" else h if a[0] == "s" else h / 2)
    return x, y, x + w, y + h


def __getattr__(nome: str) -> Any:
    if not nome[:1].isupper():      # submódulo, ou algo que não existe
        raise AttributeError(nome)
    classe = type(nome, (Misc,), {})
    globals()[nome] = classe
    return classe
