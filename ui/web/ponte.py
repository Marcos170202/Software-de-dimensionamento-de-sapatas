"""
ponte.py
--------
Liga a página (`pagina/`) ao programa. No navegador roda o mesmo núcleo, com os
mesmos desenhos e o mesmo memorial da versão de mesa; aqui só se traduz o que a
página manda e o que ela mostra. Nada é calculado.

O estado da página é um projeto `.s7proj` (`ui.completo.projeto`), então abrir,
salvar e validar são os da versão de mesa. Cada função pública recebe e devolve
JSON em texto.
"""
from __future__ import annotations

import base64
import contextlib
import json
import sys
import tkinter as tk
import types
from dataclasses import asdict
from html import escape
from inspect import signature
from pathlib import Path
from tempfile import mkdtemp
from typing import Any, ClassVar

RAIZ = Path(__file__).resolve().parents[2]


def _preparar() -> None:
    """Carrega `ui.completo` sem abrir a janela e troca o pintor do Tk."""
    if "ui.completo" not in sys.modules:
        pacote = types.ModuleType("ui.completo")
        pacote.__path__ = [str(RAIZ / "ui" / "completo")]
        sys.modules["ui.completo"] = pacote
    from ui.completo import pintura_suave, simbolos
    from ui.web.pintor import PoolWeb

    def suavizar(pintor: Any) -> Any:
        pintor.pool = PoolWeb(pintor.canvas)
        return pintor
    pintura_suave.pool_de = PoolWeb
    pintura_suave.suavizar = suavizar
    pintura_suave.suavizar_canvas = lambda c: c
    simbolos.com_simbolos = lambda c: c


_preparar()

from calc_core.sapata_isolada.acoes import gerar_combinacoes
from calc_core.sapata_isolada.geotecnia import (
    FONTE_2V1H,
    FONTE_BOUSSINESQ,
    PerfilGeotecnico,
)
from calc_core.sapata_isolada.materiais import (
    ALPHA_E_POR_AGREGADO,
    BITOLAS_COMERCIAIS,
)
from calc_core.sapata_isolada.sapata import OpcoesProjeto, Sapata
from ui.completo import (
    avisos,
    cena3d,
    conferencia,
    criterios,
    documento,
    envio_memorial,
    exemplo,
    formulario,
    geotecnia,
    leitura,
    memorial_opcoes,
    projeto,
    visualizacao,
)
from ui.completo import elementos_finitos as mef
from ui.completo import melhoramento as modulo_melhoramento
from ui.completo import pilarete as modulo_pilarete
from ui.completo.cena_blocos import CenaBlocos
from ui.completo.cena_pressao import CenaPressao
from ui.completo.desenho_melhoramento import desenhar as desenhar_melhoramento
from ui.completo.desenho_melhoramento import legenda as legenda_melhoramento
from ui.completo.desenho_pilarete import desenhar as desenhar_pilarete
from ui.completo.desenho_pilarete import legenda as legenda_pilarete
from ui.completo.esquemas import (
    desenhar_esforcos,
    desenhar_geometria,
    desenhar_terreno,
)
from ui.completo.folhas import Area, Circulo, Imagem, Linha, Texto, png
from ui.completo.indices import partes
from ui.completo.memorial_conteudo import CAPITULOS, TITULO_CAMADAS
from ui.completo.modelo import construir_modelo_visual
from ui.completo.peca import Peca
from ui.completo.solo_em_blocos import (
    ANIMAR,
    COLUNAS,
    DESCIDA,
    ENVOLTORIA,
    ESPALHAR,
    GRANDEZAS,
    NOME_ENVOLTORIA,
    PROFUNDIDADES,
    Escolhas,
    SoloEmBlocos,
    duracao,
    no_instante,
)
from ui.completo.solo_em_blocos import TEXTOS as TEXTOS_BLOCOS
from ui.web.pintor import decimal

PASTA = Path(mkdtemp())


def _html(valor: Any) -> Any:
    """Textos do programa como HTML: `γ_c` vira γ com índice, o resto escapado."""
    if isinstance(valor, str):
        return "".join(
            ("<sup>{}</sup>" if p.nivel > 0 else "<sub>{}</sub>" if p.nivel < 0
             else "{}").format(escape(p.texto)) for p in partes(valor))
    if isinstance(valor, dict):
        return {k: _html(v) for k, v in valor.items()}
    if isinstance(valor, (list, tuple)):
        return [_html(v) for v in valor]
    return valor


def _br(valor: Any) -> Any:
    """`_html` com vírgula decimal, para o que o cálculo devolve."""
    if isinstance(valor, str):
        return _html(decimal(valor))
    if isinstance(valor, dict):
        return {k: _br(v) for k, v in valor.items()}
    if isinstance(valor, (list, tuple)):
        return [_br(v) for v in valor]
    return valor


def _json(valor: Any) -> str:
    # O navegador recusa `Infinity` e `NaN`: melhor falhar aqui, onde o teste vê.
    return json.dumps(valor, ensure_ascii=False, separators=(",", ":"),
                      allow_nan=False)


# --------------------------------------------------------------------------- #
#  Projeto
# --------------------------------------------------------------------------- #
def _ler(dados: dict) -> dict:
    arquivo = PASTA / "projeto.s7proj"
    arquivo.write_text(json.dumps(dados), encoding="utf-8")
    try:
        return projeto.carregar_projeto(str(arquivo))
    except ValueError as erro:
        raise ValueError(str(erro).replace(f"Arquivo de projeto {str(arquivo)!r}",
                                           "O arquivo").replace(
            f"projeto {str(arquivo)!r}", "projeto")) from erro


def _projeto_exemplo(dados: exemplo.Dados, **modulos: dict) -> dict:
    pilar, solo, concreto, aco, cobrimento, casos = dados
    arquivo = PASTA / "exemplo.s7proj"
    projeto.salvar_projeto(str(arquivo), pilar, solo, concreto, aco, cobrimento,
                           casos, OpcoesProjeto(), documento=memorial_opcoes
                           .OpcoesMemorial(), pe_arranque=exemplo.PE_ARRANQUE, **modulos)
    return json.loads(arquivo.read_text(encoding="utf-8"))


def iniciar() -> str:
    """O que a página precisa para se montar: textos, listas e padrões vêm do
    programa, para não haver duas versões deles."""
    p = signature(gerar_combinacoes).parameters
    return _json({
        "exemplo": _projeto_exemplo(exemplo.dados()),
        "exemplo_completo": _projeto_exemplo(exemplo.completo(), **exemplo.modulos()),
        "aviso": avisos.AVISO_BANNER.replace(
            " Ajuda ▸ Sobre o escopo para o texto completo.", ""),
        "aviso_completo": _html(avisos.AVISO_ESCOPO_COMPLETO),
        "aviso_destravar": criterios.AVISO_DESTRAVAR,
        "modulos": envio_memorial.MODULOS,
        "paginas_criterios": criterios.SUBABAS,
        "capitulos": CAPITULOS, "titulo_camadas": TITULO_CAMADAS,
        "rotulos": documento.ROTULOS,
        "do_profissional": documento.DO_PROFISSIONAL,
        "tipos_solo": formulario.TIPOS_SUBSTRATO,
        "bitolas": BITOLAS_COMERCIAIS,
        "reacao": list(formulario.MODELOS_REACAO.items()),
        "armadura": list(formulario.MODELOS_ARMADURA.items()),
        "momento": list(formulario.MODELOS_MOMENTO.items()),
        "ajuda_momento": {f"{m}/{a}": formulario.ajuda_do_momento(m, a)
                          for m in formulario.MODELOS_MOMENTO
                          for a in formulario.MODELOS_ARMADURA},
        "fck": criterios.CLASSES_FCK,
        "fyk": criterios.CATEGORIAS_FYK,
        "agregados": sorted(ALPHA_E_POR_AGREGADO),
        "psi_por_uso": criterios.PSI_POR_USO,
        "grupos": [[titulo, [{**_html(asdict(c)), "campo": c.campo, "chave": c.chave, "padrao": c.padrao,
                              "texto": criterios.texto_numero(c.padrao)}
                             for c in cs]] for titulo, cs in criterios.GRUPOS],
        "sim_nao": {t: {**_html(asdict(s)), "campo": s.campo, "padrao": s.padrao, "chave": s.chave}
                    for t, s in criterios.SIM_NAO.items()},
        "verificacoes": _html(criterios.VERIFICACOES),
        "transversal": _html(criterios.ARMADURA_TRANSVERSAL),
        "gamas": [[_html(nome), criterios.texto_numero(p[campo].default)]
                  for nome, campo in (
                      ("γ_g permanente desfavorável", "gamma_g"),
                      ("γ_g permanente favorável", "gamma_g_favoravel"),
                      ("γ_q variável", "gamma_q"))],
        "itens": _html({"tensoes": leitura.ITEM_TENSOES,
                  "estabilidade": leitura.ITEM_ESTABILIDADE,
                  "puncao": leitura.ITEM_PUNCAO,
                  "armaduras": leitura.ITEM_ARMADURAS,
                  "recalques": leitura.ITEM_RECALQUES}),
        "grandezas_blocos": [[_html(t), v] for t, v in GRANDEZAS],
        "profundidades_blocos": PROFUNDIDADES,
        "colunas_blocos": _html(COLUNAS),
        "espalhar_blocos": ESPALHAR,
        "animar_blocos": ANIMAR,
        "textos_blocos": {k: TEXTOS_BLOCOS[k] for k in (
            "abre_gaveta", "topo", "linha_fixa", "perfil_em_corte")},
        "modelos_de_pressao": _html(geotecnia.DESCRICAO),
        "notas_recalque": _html(leitura.NOTAS_DO_RECALQUE),
        "grandezas_mef": [[_html(t), v] for t, v in mef.GRANDEZAS],
        "fixos_mef": mef.fixos(None),
        "fontes_espraiamento": [["Boussinesq", FONTE_BOUSSINESQ],
                                ["2V:1H", FONTE_2V1H]],
        "pilarete": _textos_do_pilarete(),
        "melhoramento": _textos_do_melhoramento(),
        "imagens": {nome: base64.b64encode(png(nome)).decode()
                    for nome in ("brasao", "marca")},
    })


def abrir(texto: str) -> str:
    """Confere um `.s7proj` e o devolve pronto para a página."""
    try:
        dados = json.loads(texto)
        if not isinstance(dados, dict):
            raise ValueError("o conteúdo não é um projeto do Basis.")  # noqa: TRY004
        lido = _ler(dados)
    except ValueError as erro:
        return _json({"erro": f"Não foi possível abrir: {erro}"})
    arquivo = PASTA / "aberto.s7proj"
    projeto.salvar_projeto(
        str(arquivo), lido["pilar"], lido["solo"], lido["concreto"], lido["aco"],
        lido["cobrimento"], lido["casos"], lido["opcoes"], lido["fyk_arranque"],
        lido["memorial"], lido["documento"], lido["pe_arranque"],
        lido["pilarete"], lido["melhoramento"])
    nomes = [c.nome for c in lido["casos"]]
    if "G" not in nomes or len(set(nomes)) < len(nomes) or set(nomes) - set("GQW"):
        return _json({"erro": "Esta tela trabalha com os casos G, Q e W; o "
                              f"arquivo tem {', '.join(nomes) or 'nenhum'}."})
    return _json({"projeto": json.loads(arquivo.read_text(encoding="utf-8"))})


def materiais(texto: str) -> str:
    """Propriedades que o núcleo devolve para o concreto e o aço digitados."""
    try:
        p = _ler(json.loads(texto))
    except ValueError:
        return _json({"concreto": "", "aco": ""})
    c, a = p["concreto"], p["aco"]
    return _json({
        "concreto": _br(f"f_cd = {c.fcd:.1f} MPa,  f_ctm = {c.fctm:.2f} MPa,  "
                    f"f_ctd = {c.fctd:.2f} MPa\nE_ci = {c.Eci / 1000:.1f} GPa,  "
                    f"E_cs = {c.Ecs / 1000:.1f} GPa,  α_E = {c.alpha_e:g}"),
        "aco": _br(f"{a.categoria},  f_yd = {a.fyd:.1f} MPa,  E_s = "
               f"{a.Es / 1000:.0f} GPa (8.3.5)\nη_1 = {a.eta1:g} (aderência, "
               "Tabela 8.2)")})


def solo_da_camada(texto: str) -> str:
    """γ, φ' e c' da camada em que a base se apoia, como na versão de mesa."""
    d = json.loads(texto)
    camadas, hf = d["camadas"], d["hf"]
    if not camadas:
        return _json({"aviso": _html(formulario.AVISO_TRANSICAO_PERFIL_VAZIO)})
    if not isinstance(hf, (int, float)) or hf <= 0:
        return _json({})
    try:
        perfil = PerfilGeotecnico(
            camadas=[projeto._dict_para_camada(c, i)
                     for i, c in enumerate(camadas)], nivel_agua=d["na"])
    except (ValueError, TypeError):
        return _json({})
    camada, abaixo = formulario._camada_e_abaixo_na(perfil, hf)
    aviso = f'Valores da camada "{camada.nome}" em h_f = {hf:.10g} m.'
    if abaixo:
        aviso += (" γ_solo é o saturado (total) dessa camada, porque h_f está "
                  "abaixo do N.A.")
    if hf > perfil.profundidade_total:
        aviso += (" Atenção: h_f está abaixo do fim do perfil "
                  f"({perfil.profundidade_total:.10g} m); foi usada a última "
                  "camada, por extrapolação.")
    return _json({"gamma_solo": camada.gamma(abaixo), "phi": camada.phi,
                  "coesao": camada.coesao, "aviso": _html(aviso)})


# --------------------------------------------------------------------------- #
#  Cálculo
# --------------------------------------------------------------------------- #
class _Atual:
    """O último cálculo."""

    sapata: Sapata | None = None
    res: Any = None
    modelo: dict | None = None
    pressoes: dict = {}     # noqa: RUF012 — idem `casos`
    casos: list = []        # noqa: RUF012 — trocada inteira, nunca alterada
    memorial: Any = None
    versao = 0
    pilarete = modulo_pilarete.Pilarete()
    """O módulo Pilarete, que não lê nem altera nada da sapata."""
    em_dia = False
    """A página diz, a cada pedido, se a sapata corresponde ao que está digitado."""
    melhoramento = modulo_melhoramento.Melhoramento()


def _sapata_em_dia() -> tuple | None:
    return ((_Atual.sapata, _Atual.res)
            if _Atual.em_dia and _Atual.res is not None else None)


_Atual.melhoramento.sapata = _sapata_em_dia


def _criterios(p: dict) -> dict[str, float | bool]:
    """Valor em uso de cada critério, por chave. Caso que não entra no cálculo
    conta como padrão."""
    origem = {"concreto": p["concreto"], "aco": p["aco"], "solo": p["solo"],
              "opcoes": p["opcoes"], **{c.nome: c for c in p["casos"]}}
    return {c.chave: getattr(origem[c.objeto], c.campo)
            if c.objeto in origem else c.padrao for c in criterios.CRITERIOS} | {
        s.chave: getattr(p["opcoes"], s.campo) for s in criterios.SIM_NAO.values()}


def calcular(texto: str) -> str:
    try:
        p = _ler(json.loads(texto))
        sapata = Sapata(p["pilar"], p["solo"], p["concreto"], p["aco"],
                        gerar_combinacoes(p["casos"]), cobrimento=p["cobrimento"],
                        opcoes=p["opcoes"])
        res = conferencia.dimensionar(sapata, p["fyk_arranque"],
                                      criterios.textos_alterados(_criterios(p)),
                                      p["pe_arranque"])
        modelo = construir_modelo_visual(sapata, res, p["pe_arranque"])
    except Exception as erro:   # noqa: BLE001 — vira mensagem na página
        nome = "" if isinstance(erro, ValueError) else f"{type(erro).__name__}: "
        return _json({"erro": _html(f"{nome}{erro}")})
    _Atual.sapata, _Atual.res, _Atual.modelo = sapata, res, modelo
    _Atual.casos, _Atual.memorial = p["casos"], None
    _Atual.pressoes = geotecnia.pressoes(sapata, res)
    _Atual.versao += 1
    _Atual.melhoramento.sapata_mudou()
    ok = conferencia.aprovado(res)
    if res.tensoes:
        critica = max(res.tensoes, key=lambda t: t.sigma_max / max(t.limite, 1e-9)
                      ).combinacao
    return _json({
        "aprovada": ok,
        "medidas": decimal(f"{res.a:.2f} × {res.b:.2f} × {res.h:.2f} m"),
        "aba": decimal(f"aba {res.h0:.2f} m") if res.h0 != res.h else "",
        "modo": "Geometria imposta: só verificação" if res.modo_verificacao
        else "Dimensionamento automático",
        "geometria": {"a": res.a, "b": res.b, "h": res.h, "h0": res.h0},
        "armaduras": {ar.direcao: {"phi_mm": ar.phi_mm, "n_barras": ar.n_barras,
                                   "espacamento": ar.espacamento}
                      for ar in res.armaduras},
        "combinacoes": f"{len(sapata.combinacoes)} combinações"
        + (f", crítica: {decimal(critica)}" if res.tensoes else ""),
        "tabelas": {str(todas).lower(): _br({
            "resumo": [asdict(x) for x in leitura.linhas_do_resumo(res, todas)],
            "tensoes": leitura.tabela_de_tensoes(res, todas),
            "estabilidade": leitura.tabela_de_estabilidade(res, todas),
            "puncao": leitura.tabela_de_puncao(res, todas)})
            for todas in (False, True)},
        "colunas": _br({"tensoes": leitura.COLUNAS_TENSOES,
                    "estabilidade": leitura.COLUNAS_ESTABILIDADE,
                    "puncao": leitura.COLUNAS_PUNCAO,
                    "recalques": leitura.COLUNAS_RECALQUE}),
        "transversal": _br(leitura.armadura_transversal(res)),
        "quadro_armaduras": _br([asdict(x) for x in
                                   leitura.quadro_de_armaduras(res)]),
        "comparacao_momentos": leitura.comparacao_de_momentos(res),
        "direcoes": [f"Direção {ar.direcao}" for ar in res.armaduras],
        "recalque": None if res.recalques is None else {
            "resumo": _br(leitura.resumo_do_recalque(res)),
            "ok": res.recalques.aprovado,
            "parcelas": _br(leitura.tabela_de_recalque(res))},
        "sem_recalque": leitura.SEM_RECALQUE,
        "nota_do_mapa": _html(leitura.nota_do_mapa(res)),
        "reprovacoes": _br(res.reprovacoes), "alertas": _br(res.alertas),
        "legenda": _br(Peca(modelo).legenda()),
    })


# --------------------------------------------------------------------------- #
#  Desenhos
# --------------------------------------------------------------------------- #
class _Desenho:
    """Um desenho do programa num canvas anotado."""

    def __init__(self, papel: bool = True) -> None:
        c = tk.Canvas()
        self.canvas = visualizacao.fundo_branco(c) if papel else c
        self.versao = -1
        self.opcoes: dict[str, Any] = {}

    def atualizar(self) -> None:
        raise NotImplementedError

    def opcao(self, chave: str, valor: Any) -> None:
        self.cena.alternar(chave, valor)

    def mostrar(self, pedido: dict) -> list:
        c = self.canvas
        mudou = (c.largura, c.altura) != (pedido["w"], pedido["h"])
        c.largura, c.altura = pedido["w"], pedido["h"]
        if self.versao != _Atual.versao:
            self.atualizar()
            self.versao = _Atual.versao
        if mudou:
            self.redimensionar()
        for chave, valor in pedido.get("opcoes", {}).items():
            if self.opcoes.get(chave) != valor:
                self.opcoes[chave] = valor
                self.opcao(chave, valor)
        if "vista" in pedido:
            self.cena.vista(pedido["vista"])
        if "gesto" in pedido:
            dx, dy, zoom = pedido["gesto"]
            controle = self.cena.controle
            if zoom != 1:
                controle.cam.dist = max(1.0, min(400.0, controle.cam.dist / zoom))
            if dx or dy:
                c.gerar("<ButtonPress-1>")
                c.gerar("<B1-Motion>", dx, dy)
                c.gerar("<ButtonRelease-1>")
            else:
                controle.ao_aproximar()
        return c.exportar()

    def redimensionar(self) -> None:
        self.canvas.gerar("<Configure>")


class _Cena(_Desenho):
    def __init__(self, classe: type) -> None:
        super().__init__()
        self.cena = classe(self.canvas)

    def atualizar(self) -> None:
        self.cena.definir_modelo(_Atual.modelo)

    def redimensionar(self) -> None:
        self.cena.enquadrar()
        self.cena.desenhar()

    def opcao(self, chave: str, valor: Any) -> None:
        if chave == "separar":
            self.cena.separar(valor)
        elif chave == "planos":
            self.cena.mover_corte(*valor)
        else:
            super().opcao(chave, valor)


class _Corte(_Desenho):
    def __init__(self, corte: str) -> None:
        super().__init__(papel=False)
        self.planos = visualizacao.Planos(None)
        self.desenho = visualizacao.PainelCortes.__init__.__globals__[
            "DesenhoCorte"](self.canvas, corte, self.planos)

    def atualizar(self) -> None:
        self.desenho.definir(Peca(_Atual.modelo))

    def opcao(self, _chave: str, valor: Any) -> None:
        self.planos.x.set(valor[0])
        self.planos.y.set(valor[1])


class _DoNucleo(_Desenho):
    """Mapas, molas e perfil, que o núcleo já traz desenhados."""

    def __init__(self, nome: str) -> None:
        super().__init__()
        self.nome = nome
        self.cena = visualizacao.suavizar({
            "momentos2d": visualizacao.MapaMomentos,
            "momentos3d": visualizacao.SuperficieMomentos3D,
            "winkler": geotecnia.DesenhoMolas,
            "perfil": geotecnia.PerfilCortes}[nome](self.canvas))
        if nome == "perfil":
            del self.cena.pool

    def atualizar(self) -> None:
        res, modelo, cena = _Atual.res, _Atual.modelo, self.cena
        if self.nome == "perfil":
            cena.definir_modelo(modelo)
            return
        if self.nome == "winkler":
            cena.definir(res.reacoes, res.classificacao, modelo)
            return
        campo, da_grelha = visualizacao.campos_momento(_Atual.sapata, res)
        if self.nome == "momentos2d":
            if campo is not None:
                cena.definir(campo, da_grelha, res.rigida)
        else:
            cena.definir(campo, da_grelha, modelo, res.rigida)
        # Com dado novo, o núcleo escolhe a fonte; a página pede a dela depois.
        self.opcoes.pop("fonte", None)

    def opcao(self, chave: str, valor: Any) -> None:
        if chave == "direcao":
            self.cena.definir_direcao(valor)
        elif chave == "espraiamento":
            self.cena.definir_fonte_espraiamento(valor)
        elif chave == "fonte" and self.nome == "momentos3d":
            self.cena.definir_modo("grelha" if valor == "grelha" else "superficie")
        elif chave == "fonte":
            self.cena.definir_fonte(valor)
        else:
            super().opcao(chave, valor)

    def mostrar(self, pedido: dict) -> Any:
        formas = super().mostrar(pedido)
        if self.nome != "winkler":
            return formas
        return {"formas": formas, "estado": _textos_da_pressao("winkler")}


def _textos_da_pressao(modelo: str) -> dict[str, str]:
    p = _Atual.pressoes[modelo]
    return {"uso": _html(p.uso), "resultado": _html(p.resultado)}


class _Pressao(_Cena):
    """A pressão na base pela placa rígida ou pela grelha."""

    def __init__(self, qual: str) -> None:
        super().__init__(CenaPressao)
        self.qual = qual

    def atualizar(self) -> None:
        self.cena.definir(_Atual.modelo, _Atual.pressoes[self.qual].grade)

    def mostrar(self, pedido: dict) -> dict:
        return {"formas": super().mostrar(pedido),
                "estado": _textos_da_pressao(self.qual)}


class _Mef(_Desenho):
    """O solo em elementos finitos. Só calcula quando a página o pede."""

    def __init__(self) -> None:
        super().__init__()
        self.cena = mef.CenaMef(self.canvas)

    def atualizar(self) -> None:
        self.cena.definir(mef.resolver(_Atual.sapata, _Atual.res))

    def mostrar(self, pedido: dict) -> dict:
        formas, dados = super().mostrar(pedido), self.cena.dados
        primeiro, *outros = mef.textos(dados, self.cena.grandeza)
        return {"formas": formas, "estado": {
            "resultado": "" if dados.malha is None else _html(primeiro),
            "fixos": _html(mef.fixos(dados)), "sobre": _html("\n\n".join(outros))}}


class _Blocos(_Desenho):
    """Tensões no solo, em blocos. Além das formas, devolve o que a página
    escreve."""

    PADRAO: ClassVar = {"nome": None, "grandeza": "dsigma", "vezes": 2, "deformar": True,
              "espalhar": "", "cotas": True, "animar": "combinacoes",
              "planos": [0, 0], "ordem": [], "descendo": False, "segundos": 0}

    def __init__(self) -> None:
        super().__init__()
        self.cena = CenaBlocos(self.canvas)
        self.solo: SoloEmBlocos | None = None
        self.vezes = 2

    def atualizar(self) -> None:
        self.solo = SoloEmBlocos(_Atual.sapata, _Atual.res, self.vezes)
        self.cena.definir(_Atual.modelo, self.solo.analise.malha, self.solo.cotas)

    def redimensionar(self) -> None:
        self.cena.enquadrar()
        self.cena.desenhar()

    def opcao(self, chave: str, valor: Any) -> None:
        if chave == "planos":
            self.cena.mover_corte(*valor)
        else:
            super().opcao(chave, valor)

    def _qual(self, op: dict) -> tuple[Any, float]:
        """O que mostrar e, com a animação andando, quanto dela já foi."""
        solo, qual = self.solo, self.solo.inicial
        if solo.nomes and op["nome"] in (NOME_ENVOLTORIA, *solo.nomes):
            qual = (ENVOLTORIA if op["nome"] == NOME_ENVOLTORIA
                    else solo.nomes.index(op["nome"]))
        if op["descendo"] and not solo.motivo_de_nao_descer(qual):
            return (solo.descida(qual, op["segundos"]),
                    min(op["segundos"] / DESCIDA, 1.0))
        if op["ordem"]:
            ordem = [solo.nomes.index(n) for n in op["ordem"]]
            feito = min(op["segundos"] / duracao(ordem), 1.0)
            return (ordem[-1] if feito == 1.0
                    else no_instante(ordem, op["segundos"])), feito
        return qual, 0.0

    def mostrar(self, pedido: dict) -> dict:
        op = {**self.PADRAO, **pedido.get("opcoes", {})}
        if op["vezes"] != self.vezes:
            self.vezes, self.versao = op["vezes"], -1
        novo = self.versao != _Atual.versao
        formas = super().mostrar({**pedido, "opcoes": {
            "planos": op["planos"], "cotas": op["cotas"]}})
        solo = self.solo
        qual, feito = self._qual(op)
        grandeza = op["grandeza"] if op["grandeza"] in solo.grandezas else "dsigma"
        escolhas = Escolhas(grandeza, op["deformar"], op["espalhar"], op["cotas"],
                            op["animar"])
        if novo or (qual, escolhas) != self.opcoes.get("agora"):
            self.opcoes["agora"] = qual, escolhas
            solo.pintar(self.cena, qual, escolhas)
            formas = self.canvas.exportar()
        if "toque" in pedido:
            self.cena.tocar(*pedido["toque"])
            formas = self.canvas.exportar()
        t = solo.tela(qual, escolhas, self.cena.tocado)
        parada = getattr(qual, "qual", getattr(qual, "para", qual))
        return {"formas": formas, "estado": {
            "nomes": solo.nomes, "validas": [solo.nomes[i] for i in solo.validas],
            "envoltoria": NOME_ENVOLTORIA, "grandezas": solo.grandezas,
            "grandeza": grandeza, "feito": feito,
            "atual": "" if not solo.nomes else NOME_ENVOLTORIA
            if parada == ENVOLTORIA else solo.nomes[parada],
            "pode_espalhar": solo.pode_espalhar(qual, grandeza),
            "cabe_deformar": solo.cabe_deformar(qual, escolhas),
            "pode_descer": not solo.motivo_de_nao_descer(parada),
            "titulo": t.titulo, "linha": _html(t.linha), "leitura": _html(t.leitura),
            "camadas": t.camadas, "avisos": _html(t.avisos),
            "sobre": _html(t.sobre)}}


class _Posicoes(_Desenho):
    def __init__(self) -> None:
        super().__init__(papel=False)
        self.esquema = visualizacao.EsquemaDeBarras(None)
        self.canvas = self.esquema.canvas

    def atualizar(self) -> None:
        self.esquema.mostrar(Peca(_Atual.modelo))


class _Entrada(_Desenho):
    """Desenhos das telas de dados: mostram o que está digitado."""

    def __init__(self, nome: str) -> None:
        super().__init__(papel=False)
        self.nome = nome

    def mostrar(self, pedido: dict) -> list:
        c, d = self.canvas, pedido.get("dados", {})
        c.largura, c.altura = pedido["w"], pedido["h"]
        if self.nome == "esforcos":
            desenhar_esforcos(c)
        elif self.nome == "croqui":
            desenhar_geometria(c, d["medidas"], d["imposta"], d.get("ativa"))
        else:
            camadas = []
            with contextlib.suppress(ValueError, TypeError):
                camadas = [projeto._dict_para_camada(x, i)
                           for i, x in enumerate(d["camadas"])]
            desenhar_terreno(c, PerfilGeotecnico(camadas=camadas,
                                                 nivel_agua=d["na"]), d["hf"])
        return c.exportar()


class _DesenhoDoPilarete(_Desenho):
    """Não depende do cálculo da sapata."""

    def mostrar(self, pedido: dict) -> list:
        c, m = self.canvas, _Atual.pilarete
        c.largura, c.altura = pedido["w"], pedido["h"]
        c.delete("all")
        if m.resultado is not None:
            desenhar_pilarete(c, m.entrada, m.resultado)
        return c.exportar()


class _DesenhoDoMelhoramento(_Desenho):
    """O corte em x ou em y, com o resultado do módulo."""

    def mostrar(self, pedido: dict) -> list:
        c, r = self.canvas, _Atual.melhoramento.resultado
        c.largura, c.altura = pedido["w"], pedido["h"]
        c.delete("all")
        if r is not None:
            desenhar_melhoramento(c, r, pedido.get("opcoes", {}).get("eixo", "x"))
        return c.exportar()


_CRIAR = {
    "melhoramento": _DesenhoDoMelhoramento,
    "pilarete": _DesenhoDoPilarete,
    "armacao": lambda: _Cena(cena3d.CenaArmacao),
    "modelo3d": lambda: _Cena(cena3d.Cena3D),
    "corteX": lambda: _Corte("X"), "corteY": lambda: _Corte("Y"),
    "posicoes": _Posicoes, "blocos": _Blocos, "mef": _Mef,
    "rigida": lambda: _Pressao("rigida"),
    "grelha": lambda: _Pressao("grelha"),
    **{n: (lambda n=n: _DoNucleo(n)) for n in (
        "momentos2d", "momentos3d", "winkler", "perfil")},
    **{n: (lambda n=n: _Entrada(n)) for n in ("croqui", "esforcos", "terreno")}}
_desenhos: dict[str, _Desenho] = {}


def desenho(texto: str) -> str:
    """As formas de um desenho no tamanho pedido. `opcoes`, `vista` e `gesto`
    (arrasto em x e y e ampliação) são os mesmos comandos da versão de mesa."""
    pedido = json.loads(texto)
    nome = pedido["nome"]
    if _Atual.res is None and nome not in ("croqui", "esforcos", "terreno",
                                             "pilarete", "melhoramento"):
        return _json([])
    if nome not in _desenhos:
        _desenhos[nome] = _CRIAR[nome]()
    formas = _desenhos[nome].mostrar(pedido)
    estado = None
    if isinstance(formas, dict):
        formas, estado = formas["formas"], formas["estado"]
    formas = [[f[0], [round(v, 1) for v in f[1]], *f[2:]]
              if f[0] in "plb" else f for f in formas]
    return _json(formas if estado is None else {"formas": formas, "estado": estado})


# --------------------------------------------------------------------------- #
#  Pilarete
# --------------------------------------------------------------------------- #
def _textos_do_pilarete() -> dict:
    p = modulo_pilarete
    return {
        "paginas": p.PAGINAS, "faixa": _html(p.FAIXA),
        "sobre": _html(p.AVISO_METODO_DE_CALCULO), "escolha": p.ESCOLHA,
        "campos": [{**_html(asdict(c)), "chave": c.chave, "opcoes": c.opcoes}
                   for c in p.CAMPOS],
        "grupo_travado": p.GRUPO_COEFICIENTES,
        "travados": sorted(p.TRAVADOS), "destravar": p.AVISO_DESTRAVAR,
        "grupo_do_cortante": p.GRUPO_CORTANTE, "estribos_a_90": p.ESTRIBOS_A_90,
        "aceite": [p.ACEITE.chave, p.ACEITE.nome],
        "colunas_das_opcoes": p.COLUNAS_DAS_OPCOES,
        "colunas_do_resultado": p.COLUNAS_DO_RESULTADO,
        "rodape": p.RODAPE_DA_ESCOLHA, "menor_area": p.MENOR_AREA,
        "criterios": p.CRITERIOS_DA_BUSCA, "sem_desenho": p.SEM_DESENHO,
        "busca": [[chave, nome, p.busca_padrao()[chave]]
                  for chave, nome, _ in p.CAMPOS_DA_BUSCA],
    }


def _vista_do_pilarete(aviso: str = "") -> str:
    p, m = modulo_pilarete, _Atual.pilarete
    fora, do_cortante = p.apagados(m.estado)
    r = m.resultado
    titulo, sem_resultado = m.no_lugar_do_resultado
    resultado = {"titulo": titulo, "texto": _html(sem_resultado)}
    if r is not None:
        q = p.quadro(m.entrada, r)
        resultado = {**_html(asdict(q)), "texto_do_memorial": q.memorial,
                     "legenda": legenda_pilarete(m.entrada, r)}
    texto, problema = m.no_lugar_das_opcoes
    return _json({
        "aviso": aviso,
        "campos": {c.chave: p.curto(m.estado[c.chave]) for c in p.CAMPOS},
        "barras": [[p.curto(x) for x in b] for b in m.estado["barras"]],
        "guardar": p.para_projeto(m.estado),
        "fora": sorted(fora), "do_cortante": _html(do_cortante),
        "das_posicoes": m.nota_das_posicoes, "situacao": m.situacao,
        "opcoes": [] if texto else p.linhas_das_opcoes(m.escolha),
        "sem_opcoes": _html(texto), "problema": problema,
        "resultado": resultado, "verificado": r is not None,
    })


def pilarete(texto: str) -> str:
    """Uma ação da página do pilarete; devolve tudo o que ela mostra."""
    d = json.loads(texto)
    p, m = modulo_pilarete, _Atual.pilarete
    acao, aviso = d["acao"], ""
    if acao == "abrir":
        aviso = m.abrir(d["bloco"])
    elif acao == "verificar":
        m.verificar()
    elif acao == "escolher":
        m.escolher(d["busca"])
    elif acao == "usar":
        m.usar(d["indice"])
    elif acao == "mudar" and d["valor"] != p.curto(m.estado[d["chave"]]):
        m.mudar(d["chave"], d["valor"])
    elif acao == "posicao":
        barras = [list(b) for b in m.estado["barras"]]
        i, eixo = d["barra"], d["eixo"]
        # O campo mostra até quatro casas; a posição guarda todas até ser editada.
        if d["valor"] != p.curto(barras[i][eixo]):
            barras[i][eixo] = d["valor"]
            m.mudar("barras", barras)
    elif acao == "por_barra":
        m.mudar("barras", [*m.estado["barras"], ["", ""]])
    elif acao == "tirar_barra":
        barras = list(m.estado["barras"])
        del barras[d["barra"]]
        m.mudar("barras", barras)
    return _vista_do_pilarete(aviso)


# --------------------------------------------------------------------------- #
#  Melhoramento
# --------------------------------------------------------------------------- #
def _textos_do_melhoramento() -> dict:
    m = modulo_melhoramento
    return {
        "paginas": m.PAGINAS, "faixa": _html(m.FAIXA), "sobre": _html(m.SOBRE),
        "escolha": m.ESCOLHA,
        "campos": [{**_html(asdict(c)), "chave": c.chave, "opcoes": _html(c.opcoes)}
                   for c in m.CAMPOS],
        "colunas": [[chave, _html(nome)] for chave, nome in m.COLUNAS_DAS_CAMADAS],
        "tipos": m.TIPOS, "lastro": m.LASTRO, "do_lastro": _html(m.AJUDA_DO_LASTRO),
        "das_declaracoes": m.NOTA_DAS_DECLARACOES,
        "colunas_da_cunha": _html(m.COLUNAS_DA_CUNHA),
        "colunas_dos_volumes": m.COLUNAS_DOS_VOLUMES, "sem_desenho": m.SEM_DESENHO,
    }


def _vista_do_melhoramento(aviso: str = "") -> str:
    m, modelo = modulo_melhoramento, _Atual.melhoramento
    r, estado = modelo.resultado, modelo.estado
    texto, problema = modelo.no_lugar_do_resultado
    resultado = {"texto": _html(texto), "problema": problema}
    if r is not None:
        q = m.quadro(r, modelo.espessura)
        resultado = {**_html(asdict(q)), "texto_do_memorial": q.memorial,
                     "legenda": legenda_melhoramento(r)}
    da_espessura, ruim = modelo.da_espessura
    return _json({
        "aviso": aviso,
        "campos": {c.chave: m.curto(estado[c.chave]) for c in m.CAMPOS},
        "camadas": [{k: m.curto(v) for k, v in c.items()} for c in estado["camadas"]],
        "lados": [k for k, _ in m.opcoes_de(estado, m.POR_CHAVE["lado"])],
        "ajudas": {c.chave: _html(modelo.ajuda(c)) for c in m.CAMPOS},
        "guardar": m.para_projeto(estado), "fora": sorted(m.apagados(estado)),
        "sem_fonte": m.sem_fonte(estado), "da_espessura": _html(da_espessura),
        "problema_da_espessura": ruim, "pode_usar": modelo.pode_usar,
        "situacao": modelo.situacao, "linha": modelo.linha_na_sapata,
        "resultado": resultado, "calculado": r is not None,
    })


def melhoramento(texto: str) -> str:
    """Uma ação da página do melhoramento; devolve tudo o que ela mostra."""
    d = json.loads(texto)
    modelo = _Atual.melhoramento
    _Atual.em_dia = d["em_dia"]
    acao, aviso, curto = d["acao"], "", modulo_melhoramento.curto
    if acao == "abrir":
        aviso = modelo.abrir(d["bloco"])
    elif acao == "calcular":
        modelo.calcular()
    elif acao == "procurar":
        modelo.procurar_espessura()
    elif acao == "usar":
        modelo.usar_espessura()
    elif acao == "sapata_mudou":
        modelo.sapata_mudou()
    elif acao == "acrescentar":
        modelo.acrescentar()
    elif acao == "tirar":
        modelo.tirar(d["camada"])
    elif acao == "mudar" and d["valor"] != curto(modelo.estado[d["chave"]]):
        modelo.mudar(d["chave"], d["valor"])
    elif acao == "camada":
        i, chave = d["camada"], d["chave"]
        if d["valor"] != curto(modelo.estado["camadas"][i][chave]):
            modelo.mudar_camada(i, chave, d["valor"])
    return _vista_do_melhoramento(aviso)


# --------------------------------------------------------------------------- #
#  Memorial
# --------------------------------------------------------------------------- #
def memorial(texto: str) -> str:
    """Monta as folhas. Devolve o tamanho de cada uma."""
    d = json.loads(texto)
    _Atual.memorial = memorial_opcoes.gerar(
        memorial_opcoes.OpcoesMemorial.de_dict(d["documento"]), _Atual.sapata,
        _Atual.res, _Atual.modelo, _Atual.casos, None, d["enviados"])
    return _json({
        "folhas": [[f.largura, f.altura] for f in _Atual.memorial.folhas.paginas],
        "em_branco": _Atual.memorial.opcoes.em_branco(),
        "arquivo": memorial_opcoes.nome_de_arquivo(
            _Atual.memorial.opcoes.identificacao)})


def _cor(c: Any) -> str:
    return "" if c is None else "#" + "".join(
        f"{round(min(max(v, 0), 1) * 255):02x}" for v in c)


def folha(numero: int) -> str:
    """Os traços de uma folha, em milímetros, com a origem no alto."""
    if _Atual.memorial is None:         # os dados mudaram; virá outro memorial
        return _json([])
    f = _Atual.memorial.folhas.paginas[numero]
    saida = []

    def pontos(pts: Any) -> list[float]:
        return [round(v, 2) for x, y in pts for v in (x, f.altura - y)]
    for i in f.itens:
        if isinstance(i, Texto):
            saida.append(["t", *pontos([(i.x, i.y)]), _cor(i.cor), i.rotacao, [
                [t.texto, t.fonte, round(t.dx, 2), round(t.dy, 2), t.tamanho]
                for t in i.trechos]])
        elif isinstance(i, Linha):
            saida.append(["l", pontos(i.pontos), _cor(i.cor), i.espessura,
                          list(i.tracejado)])
        elif isinstance(i, Area):
            saida.append(["p", pontos(i.pontos), _cor(i.preenchimento),
                          _cor(i.contorno), i.espessura])
        elif isinstance(i, Circulo):
            saida.append(["o", *pontos([(i.x, i.y)]), i.raio,
                          _cor(i.preenchimento), _cor(i.contorno), i.espessura])
        elif isinstance(i, Imagem):
            saida.append(["i", i.nome, *pontos([(i.x, i.y + i.altura)]),
                          i.largura, i.altura])
    return _json(saida)


def arquivo(tipo: str) -> bytes:
    """O memorial em `pdf` ou `docx`."""
    return _Atual.memorial.pdf() if tipo == "pdf" else _Atual.memorial.docx()
