# Continuidade: interface do escopo amplo (`ui/completo/`)

Passagem de trabalho de 2026-12-28, atualizada em 2026-12-30. O programa chama-se
**Basis** desde 2026-12-30, nome escolhido pelo Marcos; o formato `.s7proj` e a
pasta `~/.sapata7` ficaram com o nome antigo para abrir os projetos já salvos. O ramo
`claude/interface-sapata7` foi incorporado a `claude/sapata7-setup-xff4sb`, onde
o trabalho continua.

## O que o Marcos pediu

1. Melhorar a interface do módulo de sapata isolada. Programa instalável; em 2026-12-29 pediu também uma versão web.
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
  ilustrativos) e "Processar (F5)".
- Tabela única de cargas, perfil do solo com todas as colunas, croqui em planta.
- Aba "Utilização": solicitante e limite que o núcleo devolve, em barras. A
  divisão feita ali é só escala de desenho.
- Aviso quando a entrada muda depois do cálculo.
- Tema claro em `ui/completo/tema.py`.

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
  O módulo Pilarete tem a própria trava para γ_c e γ_s.
- **Índices de verdade** (`ui/completo/simbolos.py`): o texto continua escrito
  `γ_c`, `A_s,mín` ou `x^{1/3}`, e é desenhado com subscrito e sobrescrito em
  rótulos, desenhos, memorial, PDF e Excel. Também converte os nomes por extenso
  do núcleo (`fcd`, `gamma_solo`, `phi`). Rótulo novo: usar `rotular(...)`.
  Botão, título de tabela e caixa de mensagem não aceitam índice: usar palavras
  ou `plano(...)`. No pilarete o conteúdo do memorial continua literal.
- Critérios em cinco subabas. f_ck, aço, agregado e cobrimento foram para lá; em
  Geometria ficou só o resumo. O aço dos arranques pode ser outro
  (`fyk_arranque` no `.s7proj`): a ancoragem deles sai de uma segunda chamada ao
  núcleo com a mesma sapata. Aço diferente nas direções X e Y exige mudar o
  núcleo, que recebe um `Aco` só.
- Resultados dizem se a armadura de punção ou de cisalhamento é dispensada.
- A tela reprova quando o núcleo lista item não atendido
  (`conferencia.aprovado`). Antes, arranque sem ancoragem aparecia APROVADA na
  tela e "NÃO ATENDE" no PDF.
- Entrada de geometria e materiais com nome, símbolo, campo e unidade; campo
  inválido em vermelho; croqui em planta e corte que destaca a medida em edição.
- Campo obrigatório em branco agora recusa o cálculo. Antes virava em silêncio
  um valor padrão (por exemplo, σ_adm = 250 kPa).
- Brasão e ícones embutidos em `ui/completo/imagens_dados.py`, gerado por
  `node tools/gerar_imagens_ui.js`. O brasão é o do site público da Veiga e é
  também o ícone da janela.
- A largura mínima da janela passou de 1180 para 1240 px.

- **Resultados em seis abas de largura inteira**: Resumo (cartões, barras de
  utilização, alertas), Desenhos, Verificações, Armaduras, Recalques, Memorial.
  Por padrão só a pior combinação aparece, mais as que não atendem; "Mostrar
  todas as combinações" abre o resto.
- **Modelo 3D próprio** (`ui/completo/peca.py` e `cena3d.py`): fundo branco, um
  tom por camada, barras com as dobras e o cobrimento do cálculo, câmera de
  cima. Só quatro cotas (a, b, h_f, h), fora do bloco; as demais ficam nos
  cortes. A quantidade de arranques não é dado do projeto: são desenhadas quatro
  barras de canto. `ui/completo/papel.py` troca a paleta escura dos desenhos do
  núcleo. "Momentos" e "Reação" em 3D ainda são vistos de baixo: a câmera é do
  núcleo.
- **Cortes X e Y** (`ui/completo/cortes.py`) ao lado do 3D e em aba própria. O
  plano é um só (`Planos`): mover num lugar move em todos.
- **Botão Processar (F5)**, pedido em 2026-12-30: só ele troca os resultados.
  Mudar um dado marca "Os dados mudaram"; ao processar, todos os módulos recebem
  o mesmo resultado. "Verificar valores" refaz a conta e só diz o que mudaria.
  Exportar com dado mudado pergunta antes. Não voltar com o cálculo automático.
- **Enviar para o memorial**: cada etapa tem um botão; o quadro dela entra num
  anexo (`ui/completo/envio_memorial.py`), acompanha os dados e fica salvo no
  `.s7proj` (chave opcional `memorial`).
- Rótulo que quebra conforme a largura do próprio quadro: usar
  `quebrar_na_largura` em `pagina.py`. Ligar `wraplength` direto ao
  `<Configure>` já travou a janela num laço sem fim.

### Organização das telas (2026-12-29, à noite)

O Marcos achou bagunçadas as abas dentro de abas. O que vale agora, no lugar do
que os itens acima dizem sobre abas e faixa:

- **Uma estrutura só.** Barra lateral = módulo (Geometria, Cargas, Solo,
  Armaduras, Resultados, Geotecnia, Desenhos, Memorial, Critérios). `Cabecalho`, em
  `moldura.py`, mostra o nome do módulo e as páginas dele, sempre no mesmo lugar.
  Uma página trata de um assunto. Não criar `ttk.Notebook` com cabeçalho próprio:
  usar o estilo `Principal.TNotebook` e registrar em `app._cadernos`.
- **Opções à direita.** Nos desenhos, `pagina.Pagina` tem a coluna de opções com
  largura fixa. Opção que não vale para a vista atual fica apagada, não some.
- **Nada muda de lugar.** Calcular não troca de tela; aviso, veredito e
  "desatualizado" não empurram o conteúdo (`test_nada_muda_de_lugar...`).
  Recalcular mantém o giro e o zoom do 3D e a página do memorial.
- A faixa do alto tem só o que vale para o programa todo. O aviso de escopo
  amplo ficou no rodapé, sempre à vista. SPT está na etapa Solo e
  no menu Ferramentas; o pilarete é um módulo (abaixo).
- **Barras em tubo** (`barras3d.py`, 2026-12-30): o Marcos achou que as barras
  pareciam imagens girando. Agora a luz é fixa na peça, a ordem de pintura sai da
  posição na obra (e não da distância média), há pontas cortadas, nervuras ao
  aproximar e sombra no fundo da sapata. A bitola é a real: não ampliar, senão as
  barras se atravessam. `formas` tem um gêmeo em `ui/web/pagina/pintor.js` (`b`):
  mudar os dois juntos.
- **Armação 3D** (`cena3d.CenaArmacao`): barras com sombra de cilindro e dobra
  em curva, concreto transparente, chamada em cada posição, camadas que se
  afastam e o esquema de dobramento com as medidas do núcleo.
- **`pintura_suave.py`**: bordas suaves e transparência, com Pillow. Sem Pillow
  o programa abre e usa o canvas comum.

### Memorial em PDF e Word (2026-12-29)

Segue os memoriais que o Marcos já gera em outros programas. O caminho é
`memorial_conteudo.montar` (blocos neutros de `documento.py`) →
`memorial_folhas.diagramar` (folhas, usadas no PDF e na prévia) e
`memorial_word.gerar_docx`. Nada disso importa `tkinter`. As contas escritas
trazem os números do núcleo; `tests/test_memorial.py` refaz cada uma. Os dados do
responsável ficam em `~/.sapata7/responsavel.json` e nunca no repositório, que é
público.

### Versão web (`ui/web/`, 2026-12-29)

O Marcos trabalha no iPad e pediu para usar o programa no navegador. A página
roda **o mesmo Python** (Pyodide): núcleo, desenhos e memorial são os da versão
de mesa. `ponte.py` traduz, `tk_falso/` é um `tkinter` que só anota o desenho e
`pagina/` é o HTML. O estado da página é um projeto `.s7proj`.

- Montar: `npm pack pyodide@0.29.3`, descompactar, e
  `python tools/montar_web.py SAIDA --pyodide PASTA`. Os arquivos do Pyodide não
  entram no repositório.
- Mudou um desenho ou um texto em `ui/completo`? A web acompanha ao remontar.
  Campo novo precisa entrar também em `pagina/app.js`.
- Ainda não tem: calculadora de σ_adm por SPT, planilhas do
  Excel. O projeto salvo sai como `.s7proj.json`, que a versão de mesa também
  abre.
- Está publicada como artefato privado do Claude, na conta do Marcos.

### Barras, pé dos arranques e molas (2026-12-29)

- **Barras sem conflito** (`peca.Peca._barras`): a camada Y apoia na X, a
  primeira barra de cada direção fica onde a outra ainda é reta, e o comprimento
  medido por fora é o C do núcleo. `tests/test_ui_barras.py` mede a distância
  entre todas as barras. A primeira barra fica 3,5 Ø mais para dentro que o
  cobrimento; o espaçamento escrito continua o do cálculo.
- **Pé dos arranques** ("patinha"): opção em Geometria, `pe_arranque` [m] no
  `.s7proj` (ausente = barra reta). É construtivo: entra nos desenhos e no
  memorial, e **não** reduz a ancoragem calculada. A prancha A3 do núcleo desenha
  sempre 12 cm; `memorial_folhas._pe_do_projeto` troca pelo valor escolhido.
- **Molas de Winkler**: o núcleo já tinha. As listas agora mostram o nome por
  extenso e k_v pode ser digitado (vazio = σ_adm ÷ 1 cm).

### Método de Bastos e solo em blocos (2026-12-30)

- **Momento segundo Bastos**: opção em Armaduras (`metodo_momento` no `.s7proj`),
  com núcleo em `calc_core/sapata_isolada/momentos_bastos.py`. O padrão continua
  o da face do pilar. Quando o método não vale para a sapata, a tela e o memorial
  mostram o motivo e a sapata não sai aprovada. Retângulos e trapézios só valem
  para sapata flexível, que o núcleo nunca aprova: se o Marcos quiser liberá-los
  para sapata rígida, é decisão dele e pede ciclo novo.
- A apostila tem sinais trocados nas cortantes (eqs. 1.56, 1.57 e 1.60), como o
  Marcos avisou. Nenhuma delas foi usada.
- **Módulo Geotecnia** (`ui/completo/geotecnia.py`, pedido em 2026-12-30): uma
  página por modelo, sem escolha de desenho dentro da página. Placa rígida e
  grelha usam `cena_pressao.py`; molas, `molas.py`; elementos finitos,
  `elementos_finitos.py` (só calcula ao abrir a página); perfil, o desenho do
  núcleo. Desenhos ficou só com a sapata.
- **Solo em blocos**: `calc_core/.../solo_blocos.py` faz a conta (Boussinesq),
  `solo_em_blocos.py` prepara textos e animação, `cena_blocos.py` desenha,
  `pagina_blocos.py` é a tela de mesa e a classe `_Blocos` de `ponte.py` serve a
  web. Regras de tela: sem veredito, uma cor só, escala igual para todas as
  combinações e nenhum número durante a passagem entre combinações.
- **Menos coisa à vista**: a coluna de opções recolhe (vale para todas as
  páginas) e o que se usa pouco fica em "Mais opções". Aviso não se esconde.
- Trocar sapata ou malha sempre por `CenaBlocos.definir`, que apaga as tensões da
  malha anterior; sem isso o desenho falhava ao mudar a profundidade.
- À vista fica só o essencial: título, uma linha de números, a leitura do bloco
  tocado e os avisos daquele desenho. Tabela e explicações abrem juntas em "Tabela
  e explicação". Um só botão reproduz e pausa, na barra sob o
  desenho. Textos exatos: `TEXTOS`, iguais aos de REQ-UI-BLOCOS no ruleset.
- **Espalhamento da carga** (ruleset v22): bulbo de Boussinesq e tronco 2V:1H,
  parados ou em animação que desce da base. São dois métodos, e a tela diz isso.
- Cotas: a, b, camadas e profundidade da malha, sempre as medidas reais, mesmo
  com o desenho deformado.
- O memorial ganhou "Tensões no solo por camada", desligado de início.
- Bastos e a primeira versão dos blocos passaram por A6 e A7 na v21; ver em
  `relatorios/` a rodada da v22.
- Miudeza aberta: na mesa, o perfil em corte usa ponto decimal, porque o desenho
  vem do núcleo (`pranchas`/`perfil`); na web a vírgula já sai certa.
- **Correções do núcleo** (ruleset v26, REQ-BASE e REQ-RECALQUE): `pressoes.py`
  refaz a pressão quando a base levanta; cortante como laje com a pressão do lado
  mais comprimido; molas e grelha nunca reduzem o momento; teto N·c na sapata
  rígida; recalque no centro, com o solo abaixo de 2B. Os textos estão em
  `leitura.py` e no memorial.
- **Resultado vencido** (REQ-UI-PROCESSAR-01): na web, a faixa `#vencido` marca as
  telas de resultado e nenhuma mensagem passageira a apaga; abrir outro projeto
  apaga o resultado anterior.
- Sapata excêntrica (divisa e canto): levantamento em `kb/pendencias.md`, V43 a
  V54. Falta o Marcos decidir quem resiste ao momento N·e.

### Módulo Pilarete (2026-12-31)

Pedido pelo Marcos: barras, estribos, cortante com torção e estribos concentrados no
topo e na base. Regras: REQ-UI-PILARETE-13 e 14 e REQ-PILARETE-29, ruleset v27.3.

- `pilarete.py` tem campos, textos, estado, quadro e o bloco do projeto, sem `tkinter`;
  a mesa (`painel_pilarete.py`) e a web (`ponte.pilarete` e `app.js`) só mostram.
  `desenho_pilarete.py` desenha para as duas. A janela antiga foi apagada.
- O módulo é separado da sapata: nenhum dado, resultado, botão ou recado passa de um para
  o outro. Processar (F5) vira "Verificar pilarete" dentro dele.
- "Escolher armaduras" mostra até quatro opções que atendem, da menor área de aço em
  diante. As posições vêm do núcleo; a tela não calcula nenhuma.
- Campo que não se aplica fica apagado no lugar dele. Todo texto longo está no "?".
- Fendilhamento: o programa usa a força que o engenheiro informar, com a fonte.
- Aberto com o Marcos: V57, V62, V66 e V68 de `kb/pendencias.md`.
- `ui/` e `calc_core/` só podem usar a biblioteca padrão
  (`tests/test_so_biblioteca_padrao.py`), senão a web não abre.

### Módulo Melhoramento (2026-12-31)

Pedido pelo Marcos: as funções do aplicativo de melhoramento de solo e a cunha de solo
de um lado, dos dois ou nenhum. Regras: REQ-MELHORA-01 a 08 e REQ-UI-MELHORA-01 a 03,
ruleset v28.1. A NBR 6122 (§1) não contempla o melhoramento: o módulo é de estudo, fica
separado da sapata e não muda o veredito dela.

- `melhoramento.py` tem campos, textos, estado, quadro e o bloco do projeto, sem
  `tkinter`; a mesa (`painel_melhoramento.py`) e a web (`ponte.melhoramento` e `app.js`)
  só mostram. `desenho_melhoramento.py` desenha para as duas, com as posições do núcleo.
- `painel_modulo.py` é a base comum das janelas de Pilarete e Melhoramento.
- Usa a sapata do último Processar. Se ela muda, a resposta some e o digitado fica.
- Nunca fica verde: o melhor veredito é "ATENDE com as escolhas declaradas".
- Aberto com o Marcos: V69 a V75 de `kb/pendencias.md`. A V74 é a principal: falta livro
  com exemplo resolvido.

## O que falta

1. **VeigaStruct e LigVeiga: ainda não vistos.** Rodam só no computador do
   Marcos; não estão no GitHub, no Drive nem nos artefatos dele. Em 2026-12-29
   ele definiu o **painel de projetos da Veiga** como modelo do visual, que já
   está aplicado. Só aproximar daqueles dois programas se ele mandar fotos ou o
   código; não inventar.
2. Testar no Windows. Até aqui só rodou em Linux, com Xvfb.
3. Feito para a sapata: a v26.1 passou por A6 (GATE 2) e A7 (GATE 3) em 2026-12-30.
   A tabela-resumo do memorial ganhou as linhas de rigidez e dos arranques.
4. **Defeitos do núcleo achados em 2026-12-29** lendo a NBR 6118:2023. Não
   foram corrigidos (esta tarefa não altera `calc_core/`); a tela avisa nos
   casos em que pesam (`ui/completo/conferencia.py`):
   - Contorno C (19.5.3.1, p. 167): τ_Sd sem a parcela K·M/(W_p·d) de 19.5.2.2.
     Contra a segurança. No exemplo, 1225 kPa viram 1799 (+47 %); o limite é
     5091. Medido com C1 na direção da excentricidade.
   - Cisalhamento (19.4.1): corrigido na v26.
   - τ_Rd de 19.4.1 (p. 161) sem o teto de f_ck = 60 MPa. Contra a segurança
     acima de C60.
   - ρ_mín da Tabela 17.3 (p. 131) usado para qualquer aço e γ; só vale para
     CA-50, γ_c = 1,4 e γ_s = 1,15.
   - `aprovado` ignora a ancoragem dos arranques (22.6.4.1.2).
   - A armadura de punção (19.5.3.3, 19.5.3.4) não existe no núcleo nem tem
     regra aprovada no ruleset.
   - O aviso fixo da tela e o ruleset dizem que punção e cisalhamento foram
     auditados; rever quando isto for corrigido.
5. Feito: método de Bastos (acima).
6. Feito: Geotecnia, "Molas de Winkler", mostra a sapata apoiada nas molas de Winkler
   (`ui/completo/molas.py`), ao lado da distribuição linear.
7. Feito: dimensionamento do pilarete e módulo Melhoramento (acima), aprovados nos
   GATES 2 e 3 em 2026-12-31.
8. **Sapata excêntrica** (divisa e canto), pedida em 2026-12-30, com atenção aos eixos.
   Inclui a punção de borda e canto e a parcela de momento no contorno C. Falta o Marcos
   responder a V43 de `kb/pendencias.md`.
9. **Pilarete ligado à sapata**, pedido em 2026-12-31: medidas vindas da Geometria e
   esforços das Cargas, com opção de trocar; cargas no topo do pilarete ou no topo da
   sapata; os três níveis à vista (topo do pilarete, topo da sapata, base da sapata);
   verificação em todas as combinações; e um projeto de exemplo completo. Revoga o
   pilarete isolado (REQ-UI-PILARETE-06). Ramo `nucleo-ligacao`.
10. `acoes.py:6` cita a NBR 8681:2003; o acervo tem a de 2025, que ainda não foi
   varrida. Não trocar o ano sem conferir as combinações nela.

## Testes

`xvfb-run -a pytest tests/`: todos passam em 2026-12-30. A falha antiga de
`tests/test_propagacao_tensoes.py` era do teste (o pytest recusa
`pytest.approx` com tuplas aninhadas) e foi corrigida nele. Os testes das abas
estão em `tests/test_ui_abas_numeradas.py`; os de índices, aço por elemento e
punção, em `tests/test_ui_simbolos.py`; os do 3D e dos cortes, em
`tests/test_ui_desenhos.py`; os de atualização e envio, em
`tests/test_ui_atualizacao.py`; os de Geotecnia, em
`tests/test_ui_geotecnia.py`; os da versão web, em `tests/test_ui_web.py`.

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
