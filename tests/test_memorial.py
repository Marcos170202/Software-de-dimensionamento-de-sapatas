"""Memorial formatado: contas escritas, folhas, PDF, Word e opções."""
from __future__ import annotations

import io
import math
import re
import zipfile
from xml.etree import ElementTree

import pytest

pytest.importorskip("tkinter")

from calc_core.sapata_isolada.acoes import CasoCarga, Esforcos, gerar_combinacoes
from calc_core.sapata_isolada.sapata import (
    GeometriaImposta,
    OpcoesProjeto,
    Sapata,
    VerificacaoPuncao,
)
from tests.apoio_memorial import texto_das_folhas
from ui.completo import exemplo, memorial_opcoes
from ui.completo.conferencia import aprovado, dimensionar
from ui.completo.documento import Aviso, Contas, Identificacao, Tabela
from ui.completo.envio_memorial import MODULOS
from ui.completo.folhas import SIMBOLO, Texto
from ui.completo.leitura import linhas_do_resumo, parcelas_do_recalque
from ui.completo.memorial_conteudo import CAPITULOS, ESCOPO, _forca_do_corte, montar
from ui.completo.memorial_opcoes import OpcoesMemorial, gerar
from ui.completo.modelo import construir_modelo_visual
from ui.completo.texto_numeros import decimais, inteira


def _calcular(g=(600.0, 15.0, 8.0, 0.0, 0.0), w=(0.0, 0.0, 45.0, 18.0, 0.0),
              coesao=0.0, **opcoes):
    pilar, solo, concreto, aco, cob, _ = exemplo.dados()
    solo.coesao = coesao
    casos = [CasoCarga("G", Esforcos(*g)),
             CasoCarga.acidental("Q", Esforcos(180.0, 6.0, 0.0, 0.0, 0.0)),
             CasoCarga.vento("W", Esforcos(*w))]
    s = Sapata(pilar, solo, concreto, aco, gerar_combinacoes(casos),
               cobrimento=cob, opcoes=OpcoesProjeto(**opcoes))
    return s, s.dimensionar(), casos


CASOS = {
    "exemplo": {},
    "momento_grande": {"g": (400.0, 60.0, 90.0, 30.0, 20.0),
                       "w": (0.0, 40.0, 120.0, 25.0, 10.0)},
    "fora_do_nucleo": {"geometria_imposta": GeometriaImposta(1.6, 1.6, 0.6, 0.6),
                       "g": (300.0, 0.0, 95.0, 10.0, 0.0)},
    "coesao": {"coesao": 12.0, "w": (0.0, 5.0, 45.0, 40.0, 12.0)},
    "flexivel": {"geometria_imposta": GeometriaImposta(3.0, 3.0, 0.45, 0.45)},
    "obliqua": {"geometria_imposta": GeometriaImposta(2.0, 2.0, 0.6, 0.6),
                "g": (300.0, 90.0, 95.0, 0.0, 0.0), "coesao": 20.0},
    "corte_com_base_levantada": {
        "geometria_imposta": GeometriaImposta(3.0, 3.0, 0.45, 0.45),
        "g": (300.0, 0.0, 280.0, 0.0, 0.0), "coesao": 20.0},
    "molas": {"modelo_reacao": "elastico", "modelo_armadura_rigida": "flexao"},
    "carga_grande": {"g": (2600.0, 80.0, 60.0, 20.0, 15.0)},
}


@pytest.fixture(scope="module", params=CASOS, ids=str)
def caso(request):
    s, r, casos = _calcular(**CASOS[request.param])
    return request.param, s, r, casos


@pytest.fixture(scope="module")
def calculo():
    return _calcular()


def _gerar(calculo, enviados=(), **opcoes):
    s, r, casos = calculo
    return gerar(OpcoesMemorial(**opcoes), s, r, construir_modelo_visual(s, r),
                 casos, None, enviados)


# ------------------------------------------------------------- contas escritas
_NUMERO = re.compile(r"\d+(?:,\d+)?")


def _avaliar(conta: str) -> tuple[float, float]:
    """Valor da conta como está escrita e quanto ele pode andar porque os
    números foram arredondados para o papel."""
    conta = conta.replace("\u00a0", " ")
    maior = re.fullmatch(r"maior de (.+) e (.+)", conta)
    if maior:
        pares = [_avaliar(x) for x in maior.groups()]
        return max(p[0] for p in pares), max(p[1] for p in pares)
    t = conta.replace("·", "*").replace("−", "-").replace("²", "**2").replace(
        "[", "(").replace("]", ")").replace("π", "pi")
    t = re.sub(r"tan (\d+(?:,\d+)?)°", r"tan(radians(\1))", t)
    numeros = [m.group().replace(",", ".") for m in _NUMERO.finditer(t)]
    molde = _NUMERO.sub("{}", t)

    def valor(xs) -> float:
        return eval(molde.format(*xs), {
            "__builtins__": {}, "tan": math.tan, "radians": math.radians,
            "pi": math.pi, "sqrt": math.sqrt})
    base = valor(numeros)
    folga = 0.0
    for i, x in enumerate(numeros):
        if "." in x:
            meio = 0.5 * 10 ** -len(x.split(".")[1])
            folga += max(abs(valor([*numeros[:i], str(float(x) + d),
                                    *numeros[i + 1:]]) - base)
                         for d in (meio, -meio))
    return base, folga


def _numero(texto: str) -> tuple[float, float]:
    m = re.match(r"−?\d+(?:,\d+)?", texto)
    assert m, texto
    casas = len(m.group().split(",")[1]) if "," in m.group() else 0
    return float(m.group().replace(",", ".").replace("−", "-")), 0.5 * 10 ** -casas


def test_cada_conta_escrita_da_o_resultado_impresso(caso):
    _, s, r, casos = caso
    d = montar(Identificacao(), s, r, casos)
    conferidas = 0
    for c in d.capitulos:
        for b in c.blocos:
            for linha in b.linhas if isinstance(b, Contas) else ():
                if not linha.substituicao:
                    continue
                valor, folga = _avaliar(linha.substituicao)
                impresso, meio = _numero(linha.resultado)
                assert abs(valor - impresso) <= folga * 1.05 + meio * 1.05, (
                    c.chave, linha)
                conferidas += 1
    assert conferidas >= 15


def test_parcelas_do_recalque_fecham_com_o_total(caso):
    """REQ-UI-BASE-01: nenhuma parcela fica fora da soma escrita."""
    _, _, r, _ = caso
    parcelas = parcelas_do_recalque(r.recalques)
    assert math.fsum(v for *_, v in parcelas) == pytest.approx(
        r.recalques.recalque_total_mm, abs=1e-9)
    assert all(v > 0 for *_, v in parcelas)


def test_alerta_do_recalque_aparece_uma_vez_na_tela_e_no_memorial():
    """REQ-UI-BASE-01 (v25): o recalque subestimado não passa calado."""
    s, _, casos = _calcular()
    r = dimensionar(s)
    assert r.recalques.alertas
    for retirados in (set(), {"recalques"}):
        texto = repr(montar(Identificacao(), s, r, casos, retirados=retirados))
        for alerta in r.recalques.alertas:
            assert r.alertas.count(alerta) == 1
            assert texto.count(decimais(alerta)) == 1


def test_forca_do_corte_e_a_resultante_da_pressao_escrita():
    """As três formas do trapézio, com a base encostada e levantada dos dois lados."""
    for pd, pb, vsd in ((100.0, 200.0, 75.0), (-50.0, 150.0, 28.125),
                        (150.0, -50.0, 28.125)):
        p = VerificacaoPuncao("cisalhamento dir. X", "c", vsd, 200.0, 0.1, True,
                              p_secao=pd, p_borda=pb, trecho=0.5)
        valor, _ = _avaliar(_forca_do_corte(p)[1])
        assert valor == pytest.approx(vsd)


def test_comparacao_escrita_combina_com_o_veredito(caso):
    _, s, r, casos = caso
    d = montar(Identificacao(), s, r, casos)
    for c in d.capitulos:
        for b in c.blocos:
            for x in b.linhas if isinstance(b, Contas) else ():
                if x.ok is None:
                    continue
                a, _ = _numero(x.resultado)
                limite, meio = _numero(re.findall(r"−?\d+(?:,\d+)?", x.comparacao)[-1])
                sinal = {"≤": 1, "<": 1, "≥": -1, ">": -1}[x.comparacao.strip()[0]]
                assert x.ok == (x.comparacao.strip()[0] in "≤≥"), (c.chave, x)
                if abs(a - limite) > 2 * meio:
                    # O sinal escrito vale; ">" só aparece no que reprova.
                    assert (sinal * (limite - a) > 0), (c.chave, x)


def test_veredito_e_o_mesmo_da_tela(caso):
    _, s, r, casos = caso
    d = montar(Identificacao(), s, r, casos)
    assert d.aprovado == aprovado(r)
    ultimo = d.capitulos[-1]
    texto = " ".join(getattr(b, "texto", "") for b in ultimo.blocos)
    assert ("não está aprovada" in texto or "reprovada" in texto) != aprovado(r)
    resumo = next(b for b in ultimo.blocos if isinstance(b, Tabela))
    assert len(resumo.linhas) >= 8


# --------------------------------------------------------------------- folhas
def test_nada_sai_do_papel_nem_vira_interrogacao(caso):
    _, s, r, casos = caso
    m = _gerar((s, r, casos), enviados=MODULOS, com_pranchas=True)
    for n, f in enumerate(m.folhas.paginas, start=1):
        margem = 29.0 if f.largura == 210 else 5.0
        for i in f.itens:
            if not isinstance(i, Texto):
                continue
            texto = "".join(t.texto for t in i.trechos)
            for t in i.trechos:
                if t.fonte != SIMBOLO:
                    t.texto.encode("cp1252")
            if i.rotacao:
                assert i.x < f.largura - 5, (n, texto)
                continue
            assert i.x >= margem and i.x + i.largura <= f.largura - 5, (n, texto)
            if f.largura == 210:
                assert i.x + i.largura <= 190.6, (n, texto)
                assert i.y > 24 or abs(i.y - 14) < 1e-6, (n, texto)


def test_aviso_de_escopo_esta_sempre_no_memorial(calculo):
    m = _gerar(calculo, retirados=set(CAPITULOS))
    avisos = [b for c in m.documento.capitulos for b in c.blocos
              if isinstance(b, Aviso)]
    assert len(avisos) == 2 and all(b.texto == ESCOPO for b in avisos)
    texto = " ".join(texto_das_folhas(m).split())
    assert texto.count("ainda não foram conferidos") == 2
    with zipfile.ZipFile(io.BytesIO(m.docx())) as z:
        assert z.read("word/document.xml").decode().count(
            "ainda não foram conferidos") == 2


def test_sumario_aponta_a_pagina_certa(calculo):
    m = _gerar(calculo, enviados=["Solo"])
    for chave, pagina in m.paginas.items():
        numero, c = next((n, c) for n, c in m.documento.numerados()
                         if c.chave == chave)
        folha = m.folhas.paginas[pagina - 1]
        assert any(t.startswith(f"{numero}  {c.titulo}") for t, _ in folha.marcas)
    assert "SUMÁRIO" in texto_das_folhas(m)
    assert "SUMÁRIO" not in texto_das_folhas(_gerar(calculo, sumario=False))


def test_opcoes_mudam_as_folhas(calculo):
    base = _gerar(calculo)
    sem = _gerar(calculo, retirados={"recalques", "bielas"})
    assert "RECALQUES" in texto_das_folhas(base) and "RECALQUES" not in texto_das_folhas(sem)
    # A numeração não deixa buraco.
    assert [n for n, _ in sem.documento.numerados()] == [
        str(i) for i in range(1, len(sem.documento.capitulos) + 1)]
    nova = _gerar(calculo, capitulo_em_folha_nova=True)
    paginas = list(nova.paginas.values())
    assert len(set(paginas)) == len(paginas)
    pranchas = _gerar(calculo, com_pranchas=True).folhas.paginas
    assert [f.largura for f in pranchas].count(420.0) == 4


def test_campo_vazio_sai_marcado_e_preenchido_aparece(calculo):
    texto = texto_das_folhas(_gerar(calculo))
    assert "[Obra]" in texto and "[CREA nº]" in texto
    i = Identificacao(obra="Obra A & B <1>", local="L", contratante="C",
                      elemento="S1", codigo="M-01", data="05/03/2026",
                      responsavel="Fulano", crea="123", email="a@b.c",
                      telefone="1", cidade="Cidade")
    m = _gerar(calculo, identificacao=i)
    texto = texto_das_folhas(m)
    assert "[" not in re.sub(r"\[(?:kPa|kN|m|cm|mm|MPa|kg|°|h|\().*?\]", "",
                             texto.split("SUMÁRIO", maxsplit=1)[0])
    assert "Obra A & B <1>" in texto and "5 de março de 2026" in texto
    with zipfile.ZipFile(io.BytesIO(m.docx())) as z:
        assert "Obra A &amp; B &lt;1&gt;" in z.read("word/document.xml").decode()


# --------------------------------------------------------------- PDF e Word
def test_pdf_abre_inteiro_com_indice_e_indices(calculo):
    pymupdf = pytest.importorskip("pymupdf")
    m = _gerar(calculo, enviados=["Solo"], com_pranchas=True)
    d = pymupdf.open(stream=m.pdf(), filetype="pdf")
    assert not d.is_repaired and len(d) == len(m.folhas.paginas)
    assert [t for _, t, _ in d.get_toc()][:2] == ["1  Introdução e premissas",
                                                  "2  Dados de entrada"]
    texto = "".join(p.get_text() for p in d)
    assert "f_cd" not in texto and "gamma" not in texto and "ØC" not in texto
    assert "6122:2022" in texto and "6122:2019" not in texto
    assert "\ufffd" not in texto and "?" not in texto
    spans = [s for p in d for b in p.get_text("dict")["blocks"]
             for ln in b.get("lines", ()) for s in ln["spans"]]
    assert any(s["text"].strip() == "cd" and s["size"] < 7 for s in spans)


def test_word_e_valido_e_traz_o_mesmo_texto_do_pdf(caso):
    _, s, r, casos = caso
    m = _gerar((s, r, casos), enviados=MODULOS)
    w = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    with zipfile.ZipFile(io.BytesIO(m.docx())) as z:
        assert z.testzip() is None
        nomes = set(z.namelist())
        for nome in nomes:
            if nome.endswith((".xml", ".rels")):
                ElementTree.fromstring(z.read(nome))
        relacoes = z.read("word/_rels/document.xml.rels").decode()
        assert all(f"word/{alvo}" in nomes
                   for alvo in re.findall(r'Target="([^"]+)"', relacoes))
        corpo = ElementTree.fromstring(z.read("word/document.xml"))
    ids = [e.get("id") for e in corpo.iter() if e.tag.endswith("}docPr")]
    assert len(ids) == len(set(ids)) == 2
    word = "".join(t.text or "" for t in corpo.iter(f"{w}t"))
    for _, c in m.documento.numerados():
        for b in c.blocos:
            for x in b.linhas if isinstance(b, Contas) else ():
                assert x.resultado in word
    # Cada célula termina em parágrafo, como o Word exige.
    for celula in corpo.iter(f"{w}tc"):
        assert celula[-1].tag == f"{w}p"
    # Índices de verdade, sem traço embaixo.
    assert corpo.find(f".//{w}vertAlign") is not None
    assert not re.search(r"[A-Za-zσγτ]_[A-Za-z]", word)


# ---------------------------------------------------------- opções gravadas
def test_opcoes_vao_e_voltam_do_projeto():
    o = OpcoesMemorial(Identificacao(obra="X"), {"bielas"}, sumario=False,
                       com_pranchas=True)
    assert OpcoesMemorial.de_dict(o.para_dict()) == o
    assert OpcoesMemorial.de_dict({}) == OpcoesMemorial()
    for ruim in ([], {"retirados": ["nada"]}, {"sumario": "sim"},
                 {"identificacao": {"obra": 3}}, {"identificacao": {"x": "y"}}):
        with pytest.raises(ValueError, match="documento"):
            OpcoesMemorial.de_dict(ruim)


def test_profissional_fica_guardado_so_no_computador(tmp_path):
    arq = tmp_path / "a" / "r.json"
    i = Identificacao(obra="Obra", responsavel="Fulano", crea="123")
    assert memorial_opcoes.ler_profissional(i, arq) == i
    memorial_opcoes.guardar_profissional(i, arq)
    assert "Obra" not in arq.read_text(encoding="utf-8")
    novo = memorial_opcoes.ler_profissional(Identificacao(crea="9"), arq)
    assert (novo.responsavel, novo.crea) == ("Fulano", "9")
    arq.write_text("[]", encoding="utf-8")
    assert memorial_opcoes.ler_profissional(i, arq) == i


def test_nome_do_arquivo_serve_no_windows():
    i = Identificacao(obra='A/B: "C"', elemento="S1")
    assert memorial_opcoes.nome_de_arquivo(i) == (
        "Memorial de cálculo - S1 - A-B- -C-")


IMPOSTA = GeometriaImposta(2.0, 2.0, 0.6, 0.6)


@pytest.mark.parametrize("g, w, quais, arranques", [
    ((200.0, 0.0, 0.0, 0.0, 0.0), (-150.0, 0.0, 0.0, 0.0, 0.0),
     "com o pilar tracionado", True),
    ((140.0, 0.0, 0.0, 0.0, 0.0), (-100.0, 0.0, 30.0, 0.0, 0.0),
     "sem compressão do pilar", False)])
def test_pilar_que_nao_comprime_diz_o_que_falta_calcular(g, w, quais, arranques):
    """REQ-BASE-08, casos 3 e 5."""
    pilar, solo, concreto, aco, cob, _ = exemplo.dados()
    s = Sapata(pilar, solo, concreto, aco, gerar_combinacoes(
        [CasoCarga("G", Esforcos(*g)), CasoCarga.vento("W", Esforcos(*w))]),
        cobrimento=cob, opcoes=OpcoesProjeto(geometria_imposta=IMPOSTA))
    res = dimensionar(s)
    assert not aprovado(res) and res.armaduras
    doc = montar(Identificacao(), s, res)
    texto = repr(doc)
    assert (f"A armadura superior, para as combinações {quais}, não foi calculada."
            in texto)
    assert ("Os arranques foram verificados só à compressão." in texto) is arranques


def test_carga_que_arranca_a_sapata_nao_mostra_conta_de_fator():
    """REQ-BASE-09."""
    pilar, solo, concreto, aco, cob, _ = exemplo.dados()
    s = Sapata(pilar, solo, concreto, aco, gerar_combinacoes(
        [CasoCarga("G", Esforcos(-300.0, 0.0, 0.0, 0.0, 0.0)),
         CasoCarga.vento("W", Esforcos(-50.0, 0.0, 0.0, 0.0, 0.0))]), cobrimento=cob,
        opcoes=OpcoesProjeto(geometria_imposta=GeometriaImposta(1.4, 1.4, 0.6, 0.6)))
    res = dimensionar(s)
    assert not res.armaduras
    texto = repr(montar(Identificacao(), s, res)).replace("\\xa0", "\xa0")
    assert f"é {inteira('G + W')}. Nela a carga total arranca a sapata" in texto
    assert "A sapata não atende ao fator de segurança exigido." in texto
    assert "FS_desl" not in texto and "FS_tomb" not in texto
    assert "A sapata é estável" not in texto


@pytest.mark.parametrize("lado, g, w", [
    (2.0, (200.0, 0.0), (-150.0, 0.0)), (2.0, (140.0, 0.0), (-100.0, 30.0)),
    (1.4, (120.0, 200.0), (0.0, 0.0)), (3.0, (600.0, 0.0), (0.0, 0.0))],
    ids=["tracao", "sem_compressao", "fora_da_base", "flexivel"])
def test_sapata_reprovada_tem_linha_reprovada_no_resumo(lado, g, w):
    pilar, solo, concreto, aco, cob, _ = exemplo.dados()
    casos = [cria(nome, Esforcos(n, 0.0, my, 0.0, 0.0)) for cria, nome, (n, my) in (
        (CasoCarga, "G", g), (CasoCarga.vento, "W", w))]
    s = Sapata(pilar, solo, concreto, aco, gerar_combinacoes(casos), cobrimento=cob,
               opcoes=OpcoesProjeto(geometria_imposta=GeometriaImposta(
                   lado, lado, 0.6, 0.6)))
    res = dimensionar(s)
    assert not aprovado(res)
    assert any(x.ok is False for x in linhas_do_resumo(res, False))
