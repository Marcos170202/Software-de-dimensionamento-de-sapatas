# Continuidade: interface do escopo amplo (`ui/completo/`)

Passagem de trabalho de 2026-12-28, atualizada em 2026-12-29. O ramo
`claude/interface-sapata7` foi incorporado a `claude/sapata7-setup-xff4sb`, onde
o trabalho continua.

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
- "Exemplo" na faixa de ferramentas (`ui/completo/exemplo.py`, dados
  ilustrativos) e "Dimensionar (F5)".
- Tabela única de cargas, perfil do solo com todas as colunas, croqui em planta.
- Aba "Utilização": solicitante e limite que o núcleo devolve, em barras. A
  divisão feita ali é só escala de desenho.
- Aviso quando a entrada muda depois do cálculo.
- Tema claro em `ui/completo/tema.py`. Os canvases seguem escuros porque o
  núcleo pinta sobre fundo escuro.

Defeitos anteriores corrigidos em `ui/completo/visualizacao.py`: modelo 3D
enquadrado antes de o canvas ter tamanho; desenhos que não voltavam ao
recalcular depois de abrir outro projeto (ids velhos no `PoolCanvas`).

Em 2026-12-29:

- Citações "NBR 6122:2019" trocadas por 2022, conferidas no PDF do acervo:
  rótulos da tela, memorial em texto, prancha do PDF e docstrings. Nos recalques
  o item passou de "§6.2/§7" para "§6.2.2.2/§7.4". Em `calc_core/` só mudou
  texto; nenhuma fórmula ou valor. A menção que resta em `geotecnia.py` conta a
  história de uma função removida.
- Na janela mínima, abas e barras de botões dos desenhos cabem
  inteiras (com teste).
- Aba "Armaduras" em tabela, com as direções X e Y lado a lado e o veredito de
  cada verificação (domínio, armadura, espaçamento, ancoragem) em vez de um só.
- Mapa de momentos, corte da reação do solo e perfil geológico têm altura
  mínima e rolagem quando a janela é baixa.

- **Visual no padrão do painel de projetos da Veiga**, modelo escolhido pelo
  Marcos: barra lateral petróleo com o brasão e as cinco etapas
  (`ui/completo/moldura.py`), faixa de ferramentas com ícones em grupos, cartões
  cor de papel sobre creme, ouro na ação principal. A situação do cálculo fica
  no pé da barra lateral em todas as etapas. O cabeçalho das abas principais foi
  escondido no tema; a API do `ttk.Notebook` continua a mesma. Abaixo de 1360 px
  a barra lateral mostra só ícones.
- Esquema dos sentidos positivos dos esforços (Cargas) e corte do terreno (Solo)
  em `ui/completo/esquemas.py`; só há conta de escala de desenho.
- **Etapa "Critérios"** (`ui/completo/criterios.py`), pedida pelo Marcos:
  coeficientes de norma e critérios de projeto fora dos dados da obra, travados
  até confirmar e travados de novo ao trocar de etapa. O padrão vem do default
  do núcleo e cada linha cita a origem (tabelas 11.1, 11.2 e 12.1 da NBR 6118,
  7.6.2 e 7.7.1 da NBR 6122, conferidas no PDF) ou diz que é critério de
  projeto. O que sai do padrão vai para os alertas, o memorial, o PDF e o Excel,
  e é salvo no `.s7proj`. γ_f fica só à vista: o núcleo escreve "1.4G" no nome
  das combinações, e editar o valor sem mudar isso faria o memorial mentir.
  A janela do pilarete tem a própria aba Critérios, com γ_c e γ_s.
- Entrada de geometria e materiais com nome, símbolo, campo e unidade; campo
  inválido em vermelho; croqui em planta e corte que destaca a medida em edição.
- Campo obrigatório em branco agora recusa o cálculo. Antes virava em silêncio
  um valor padrão (por exemplo, σ_adm = 250 kPa).
- Brasão e ícones embutidos em `ui/completo/imagens_dados.py`, gerado por
  `node tools/gerar_imagens_ui.js`. O brasão é o do site público da Veiga e é
  também o ícone da janela.
- A largura mínima da janela passou de 1180 para 1240 px.

`ruleset.yaml` não foi alterado.

## O que falta

1. **VeigaStruct e LigVeiga: ainda não vistos.** Rodam só no computador do
   Marcos; não estão no GitHub, no Drive nem nos artefatos dele. Em 2026-12-29
   ele definiu o **painel de projetos da Veiga** como modelo do visual, que já
   está aplicado. Só aproximar daqueles dois programas se ele mandar fotos ou o
   código; não inventar.
2. Testar no Windows. Até aqui só rodou em Linux, com Xvfb.
3. Passar por A6 (GATE 2) e A7 (GATE 3). Esta mudança ainda não passou.
4. `acoes.py:6` cita a NBR 8681:2003; o acervo tem a de 2025, que ainda não foi
   varrida. Não trocar o ano sem conferir as combinações nela.

## Testes

`xvfb-run -a pytest tests/`: 963 passam, nenhuma falha. A falha antiga de
`tests/test_propagacao_tensoes.py` era do teste (o pytest recusa
`pytest.approx` com tuplas aninhadas) e foi corrigida nele. Os testes das abas
estão em `tests/test_ui_abas_numeradas.py`.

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
programa com abas clicáveis; não calcula nada. São de 2026-12-28, anteriores aos
ajustes do dia 29.
