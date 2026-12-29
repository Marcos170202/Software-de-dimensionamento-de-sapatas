# Continuidade: interface do escopo amplo (`ui/completo/`)

Passagem de trabalho de 2026-12-28. Ramo: `claude/interface-sapata7`, criado a
partir de `claude/sapata7-setup-xff4sb` (commit `802136e`).

## O que o Marcos pediu

1. Melhorar a interface do módulo de sapata isolada. Programa instalável, não web.
2. Deixar a interface parecida com a do **VeigaStruct**, o programa de estruturas
   metálicas que ele está fazendo.
3. Enviar para o GitHub **sem gerar executável**.
4. Continuar o trabalho no Claude Code.

A ideia maior dele é ter programas de engenharia mais fáceis, para vender e
compartilhar com quem está começando.

## O que está pronto

- Abas numeradas: Geometria e materiais, Cargas, Solo, Armaduras e modelo,
  Resultados. `PainelEntrada` passou a ser o `ttk.Notebook` principal; `app.py`
  acrescenta a aba 5.
- Barra superior com "Carregar exemplo" (`ui/completo/exemplo.py`, dados
  ilustrativos) e "Dimensionar sapata (F5)".
- Tabela única de cargas, perfil do solo com todas as colunas, croqui em planta.
- Aba "Utilização": solicitante e limite que o núcleo devolve, em barras. A
  divisão feita ali é só escala de desenho.
- Aviso quando a entrada muda depois do cálculo.
- Tema claro em `ui/completo/tema.py`. Os canvases seguem escuros porque o
  núcleo pinta sobre fundo escuro.

Defeitos anteriores corrigidos em `ui/completo/visualizacao.py`: modelo 3D
enquadrado antes de o canvas ter tamanho; desenhos que não voltavam ao
recalcular depois de abrir outro projeto (ids velhos no `PoolCanvas`).

`calc_core/` e `ruleset.yaml` não foram alterados.

## O que falta

1. **Visual do VeigaStruct: não feito.** O visual atual imita o
   EstruturasMetalicas. O código do VeigaStruct não foi encontrado no GitHub
   e não há foto da tela. Só se sabe, por um estudo escrito com ele, que tem
   um menu "Início › Abrir", uma "barra de vistas" com "Modal", um botão
   "Calcular" e arquivos `.openstruct`. **Pedir ao Marcos o código ou fotos
   (tela principal, painel de dados, resultados) antes de mexer no visual;
   não inventar.**
2. Testar no Windows. Até aqui só rodou em Linux, com Xvfb.
3. Passar por A6 (GATE 2) e A7 (GATE 3). Esta mudança ainda não passou.
4. "NBR 6122:2019" ainda é citada, e o acervo é a de 2022: nos rótulos de
   `ui/completo/resultado.py`, no **memorial em texto** (`relatorio.py:58`), na
   **prancha do PDF** (`pranchas.py:67`) e em docstrings de `calc_core/`.
   Conferir os itens antes de trocar o ano.
5. Na largura mínima (1180 px), os títulos das abas à direita saem cortados.

## Testes

`xvfb-run -a pytest tests/`: 900 passam, 1 falha.
A falha, `test_delta_sigma_medio_usa_a_meia_altura_do_trecho_e_nao_da_camada_cheia`
(`tests/test_propagacao_tensoes.py`), já existia antes: o pytest instalado
recusa `pytest.approx` com tuplas aninhadas. Os testes novos estão em
`tests/test_ui_abas_numeradas.py`.

## Cuidados

- O workflow `build-exe.yml` gera o executável a cada push que toque `ui/` ou
  `calc_core/`. Usar `[skip ci]` na mensagem do commit enquanto o Marcos não
  pedir o executável. Isso também pula os testes do CI: rodar localmente.
- O ramo `claude/inspiring-sagan-k7yk0b` é outra linha, com um núcleo
  geotécnico refeito e sem interface. Não juntar os dois sem perguntar.
- O repositório é público e contém os PDFs das normas. Foi sugerido ao Marcos
  torná-lo privado antes de vender; ele ainda não decidiu.

## Prévia das telas

`docs/previa_interface/index.html`: abrir no navegador. São capturas do
programa com abas clicáveis; não calcula nada.
