# Validação por exemplos — escopo mínimo (sapata isolada, carga centrada)

**Limitação de processo, igual à da revisão de código:** `a7-validador.md`
pede validação contra "exercícios resolvidos da bibliografia" — este
ambiente não tem acesso a nenhum livro-texto de fundações (Alonso ou outro).
O caso de conformidade abaixo foi **calculado à mão pelo próprio agente, a
partir da fórmula da norma**, não extraído de uma fonte externa independente.
Isso reduz seu valor como validação: um erro sistemático na interpretação da
norma se propagaria igualmente para o cálculo manual e para o código, sem
ser pego por este teste. Os testes de equilíbrio e invariância abaixo são
verificações físicas diretas e não sofrem desse problema — são a parte mais
confiável desta validação.

**Recomendação:** antes de uso profissional, rodar o software contra pelo
menos um exemplo de um livro-texto reconhecido (Alonso, Velloso & Lopes,
Bowles) e registrar o resultado em `kb/exemplos.yaml` + suíte
`pytest.mark.parametrize`, como pede `a7-validador.md`.

## Caso de conformidade (calculado à mão)

```yaml
id: CALC-MANUAL-01
fonte: "calculado à mão pelo agente a partir da NBR 6122:2022 §7.6.1 — NÃO é exemplo de livro-texto"
hipoteses:
  - "tensão uniforme (carga efetivamente centrada, sem momento)"
  - "sem peso próprio (considerar_peso_proprio=False)"
  - "método de folga igual nas 4 bordas do pilar (decisão de engenharia, não normativa)"
entrada: {N_k: 1200, sigma_adm: 250, pilar_a: 0.30, pilar_b: 0.50}
esperado:
  area_necessaria: {valor: 4.80, tol_abs: 0.01, unidade: m2}
  B: {valor: 2.10, tol_abs: 0.01, unidade: m}
  L: {valor: 2.30, tol_abs: 0.01, unidade: m}
  tensao_atuante: {valor: 248.4, tol_rel: 0.01, unidade: kPa}
criticidade: MEDIA  # não ALTA — fonte é auto-calculada, não bibliografia externa
```

Reproduzido em `tests/test_geometria.py::test_caso_calculado_a_mao_pilar_30x50`
— **PASSOU**.

## Testes de equilíbrio

`tests/test_geometria.py::test_equilibrio_sigma_vezes_area_igual_N_total`
(hypothesis, faixas: N_k 50–5000 kN, σ_adm 50–600 kPa, pilar 0,20–1,20 m):

- `sigma_atuante * area_final == N_total` (tolerância relativa 1e-9) —
  **PASSOU** em todos os casos gerados.
- `sigma_atuante <= sigma_adm` — **PASSOU** em todos os casos gerados
  (a imposição do mínimo de 60 cm nunca aumenta sigma_atuante além do
  admissível, porque só entra em jogo quando a área calculada já é folgada).

## Testes de invariância

- Dobrar `N_k` com `sigma_adm` fixo dobra exatamente `area_necessaria` —
  **PASSOU** (`test_dobrar_N_k_dobra_area_necessaria`, hypothesis).
- Girar o pilar 90° (trocar `pilar_a` ↔ `pilar_b`) troca `B` ↔ `L` e nada
  mais — **PASSOU** (`test_girar_pilar_90_graus_troca_B_por_L`, hypothesis).

## Testes de contorno

- Carga muito leve em terreno muito bom (área calculada < 0,36 m²): o
  software impõe B=L=0,60 m em vez de devolver uma sapata abaixo do mínimo
  normativo — **PASSOU** (`test_carga_leve_aciona_dimensao_minima`).
- Toda combinação de entrada inválida (N_k, σ_adm, dimensões do pilar,
  percentual de peso próprio, dimensão mínima, módulo de arredondamento ≤ 0
  ou fora do domínio) rejeita com `ValueError` explícito, sem devolver
  número algum — **PASSOU** (8 casos parametrizados).

## Portão (GATE 3)

100% dos casos de criticidade MÉDIA (não há caso ALTA neste escopo, por
depender de bibliografia externa indisponível) aprovados; todos os testes de
equilíbrio, invariância e contorno verdes — **21/21 testes passando**,
cobertura de linhas 100% em `calc_core/`.

Aprovado **para o escopo mínimo declarado em `ruleset.yaml`**, com a ressalva
de processo registrada no topo deste documento.

## Adendo — 2026-08-26: calc_core/sapata_isolada/ (escopo amplo)

- Suíte de sanidade do próprio autor do pacote (7 casos, ver
  `tests/test_sapata_isolada_sanidade.py`) — **passa** após as 6 correções.
- Regressão dos 6 defeitos corrigidos (`tests/test_sapata_isolada_correcoes.py`)
  — **passa**, incluindo os 2 casos do lado inseguro (η1 de CA-60; teto de ρ
  na punção).
- Caso de ponta a ponta com perfil de solo em 2 camadas, vento e momento
  biaxial: roda sem exceção, gera memorial completo, e **reprova
  corretamente** uma sapata por recalque excessivo (104,2 mm contra limite de
  25 mm) — sinal de que as verificações estão de fato conectadas.
- **45/45 testes do repositório passam** após a integração.

**Limitação explícita:** não há exemplo de livro-texto (Alonso ou outro)
disponível neste ambiente para os casos excêntricos/punção/bielas — a
"conformidade" aqui é contra a própria norma (leitura visual) e contra
verificações físicas (equilíbrio, invariância testados no escopo mínimo),
não contra uma segunda fonte independente para o escopo amplo. Ver
`ruleset.yaml`, seção `escopo_amplo_em_conferencia`, para o que ainda não
foi auditado item a item.

## Adendo — 2026-08-27: classificação rígida/flexível e proibição de redutor
uni/bidirecional (GATE 3 pós-GATE 2, nota 4,50, terceira rodada)

Escopo: `NBR6118-22.6.1-rigidez` (`rigidez.py::classificar`,
`sapata.py::_alturas`) e `NBR6118-22.6.2.2a-flexao-duas-direcoes`
(`sapata.py::_ciclo_flexao`, `momentos.py::momento_unitario`/`campo_momentos`),
mais as correções de citação normativa (12+ arquivos) e a extração de
`OpcoesProjeto.balanco_minimo` (commits `e7f3d26~1..96e7036`).

### Suíte completa
`pytest tests/ --cov=calc_core --cov-report=term-missing`: **101/101
passando**, rodado de forma independente (não aceito do relato dos agentes
anteriores). Eram 79 antes desta rodada e 57 antes da rodada de momentos —
crescimento confirmado pelo histórico dos próprios arquivos de teste
(`test_rigidez_nbr_22_6_1.py`, `test_flexao_duas_direcoes_nbr_22_6_2.py`,
`test_planta_travada.py`, todos novos nesta rodada). Cobertura de linhas:
100% em `modelos.py` e `geotecnico/`; 93% em `rigidez.py`; 85% em `sapata.py`.

### Casos de referência para `classificar()` — cálculo independente (não usa
a fórmula do código como oráculo)
`h_necessario = max((a-ap)/3, (b-bp)/3)` recalculado à mão para 4 geometrias:

| caso | a×b (m) | ap×bp (m) | h (m) | h_nec (m) | esperado | obtido |
|---|---|---|---|---|---|---|
| rígida nas 2 direções | 2,00×2,00 | 0,40×0,40 | 0,70 | 0,5333 | RÍGIDA | RÍGIDA |
| flexível nas 2 direções | 3,00×3,00 | 0,40×0,40 | 0,30 | 0,8667 | FLEXÍVEL | FLEXÍVEL |
| rígida em X / flexível em Y | 2,00×3,60 | 0,40×0,40 | 0,55 | 1,0667 | FLEXÍVEL | FLEXÍVEL |
| espelhado (rígida em Y / flexível em X) | 3,60×2,00 | 0,40×0,40 | 0,55 | 1,0667 | FLEXÍVEL | FLEXÍVEL |

Os dois casos mistos confirmam que basta falhar numa direção para a
classificação geral virar FLEXÍVEL — exatamente o comportamento que a
`rodada 1` do a6 havia pego como mutante (`h_nec = (a-ap)/3`, ignorando Y).
4/4 casos batem com `h_necessario` calculado à mão (rel. tol. 1e-9).

### Invariância
- `classificar()` simétrica sob troca `(a,ap) <-> (b,bp)`: 500 geometrias
  aleatórias (seed fixa), 0 contra-exemplos.
- `As_adot` estritamente positivo nas duas direções, 5 geometrias com carga
  de compressão (quadrada, alongada nos dois sentidos, grande e pequena):
  **PASSOU**, nenhuma direção suprimida.
- Sapata quadrada + carga centrada: `As_adot(X) == As_adot(Y)` (22,913 cm² em
  ambas) e mesma bitola/arranjo — **PASSOU**.

### Equilíbrio: `momento_unitario()` contra integral própria (Simpson,
10⁵ intervalos, sem reusar `plano_tensoes()` nem `momento_unitario()`)
3 cenários (centrado; excêntrico nas duas direções; excêntrico com sapata
alongada), direções X e Y — 6/6 confrontos batem em 4 casas decimais
(rel. tol. 1e-4). Exemplo: caso 3, dir. X: código = 535,665295, integral
independente = 535,665295 kN·m/m.

### Achado D1 do a6 (dívida de teste, não de cálculo)
Reproduzido `GeometriaImposta(a=3,00, b=1,20, h=0,40)`, `Pilar(0,30, 0,30)`,
`N=4000 kN`: a saída ATUAL do software dá `As_y_adot = 33,96 cm²`
(`modelo="flexao"`, `As_calc=33,96 cm² > As_min=18,00 cm²`) — confirma que o
software em si está correto hoje; D1 continua sendo só ausência de um teste
de regressão contra um mutante hipotético (`As_y *= 0.2` condicional à razão
de lados), não um resultado incorreto atual.

### `ruff check`
`--select E9` no repositório inteiro: **sem erros**. Perfil completo em
`calc_core/geotecnico/`, `calc_core/modelos.py`, `ui/`: **sem erros** — nada
quebrou fora do escopo desta rodada.

### Veredito — GATE 3
**APROVADO.** 100% dos casos de criticidade ALTA (os 4 casos de referência de
`classificar()`, os 6 confrontos de equilíbrio de momento, e a reprodução do
D1) passaram; 0 casos MÉDIA reprovados; todos os testes de equilíbrio e
invariância verdes; suíte completa 101/101; nenhuma divergência entre o
código e o cálculo independente deste agente. Nenhuma alteração de fórmula
encontrada nas correções de citação normativa nem na extração de
`balanco_minimo` (regressão de 1008 combinações, documentada em
`test_planta_travada.py`, com 0 divergências no valor padrão).

Recomendação de dívida técnica (não bloqueante para este GATE): fechar D1 com
um teste de regressão específico para o mutante condicional à razão de lados,
como já sinalizado por a6.

## Adendo — 2026-08-28: corte de espraiamento por camada (GATE 3 pós-GATE 2,
nota 4,60, terceira rodada, 0 achados ALTA)

Escopo: `calc_core/sapata_isolada/geotecnia.py` (funções de propagação —
`influencia_canto_retangulo`, `acrescimo_tensao_centro`,
`acrescimo_tensao_2v1h`, `acrescimo_tensao`, `tensao_liquida_na_base`,
`largura_equivalente`, `propagacao_em_profundidade`, `propagacao_comparada`),
`calc_core/sapata_isolada/visual2d.py::PerfilCortes` (corte na tela) e o
trecho de `recalques.py::AnaliseRecalque` tocado pela consolidação
(REQ-PROP-07). Ruleset v8, `praticas_consagradas > PC-BOUSSINESQ-NEWMARK-
canto-retangulo` (APROVADA) e `PC-ESPRAIAMENTO-2V1H`
(APROVADA_COM_USO_RESTRITO), `requisitos_para_a4 > REQ-PROP-01..09`,
`requisitos_para_a3 > REQ-UI-01..07`.

### Ressalva de escopo herdada do a6, cumprida à risca
`calc_core/sapata_isolada/pranchas.py` **não contém esta feature** — nenhum
número de propagação por camada, rótulo de método ou aviso não-normativo
desta feature chega ao memorial PDF; o único trecho de `pranchas.py` que se
aproxima do assunto (linha 562, "BULBO DE TENSÕES (Boussinesq)") é o bulbo de
**recalque** pré-existente, alimentado por `ResultadoRecalque.parcelas`
(sempre Boussinesq fixo via `AnaliseRecalque.usar_boussinesq=True`), não pela
`PropagacaoTensoes`/`FONTE_2V1H` desta feature — não há seletor de método ali
e não há ambiguidade a rotular. Confirmado por grep (`espraiamento|2v1h|
2V1H|2V:1H|propagacao` → zero ocorrências em `pranchas.py`, exceto a citação
literal a "Boussinesq" da linha 562). **Nenhum caso de validação que confira
o PDF é aqui declarado ALTA nem aprovado — é declarado DESCOBERTO**, conforme
instrução explícita; a ausência já está registrada como pendência com
gatilho (não bloqueante) em `ruleset.yaml > REQ-UI-01 > nota_de_escopo_v8` e
não reprova este GATE 3.

- **DESCOBERTO-01** — `pranchas.py` não emite o croqui de espraiamento por
  camada, o rótulo do método (`prop.rotulo_metodo`) nem os dois avisos
  permanentes (não-normativo / meio homogêneo) no memorial PDF. Trigger de
  reabertura já registrado (gatilhos i/ii/iii de `REQ-UI-01`); o gatilho
  (iii) — "o A7 rodar sobre esta feature" — **acaba de se cumprir com esta
  própria validação**, então a pendência passa de "registrada" para
  "confirmada por A7 nesta rodada" e deve entrar na próxima pauta de A3/A4,
  sem bloquear o GATE 3 atual (a omissão não emite número errado — não emite
  número algum).

### Casos de referência recomputados de forma independente (não usam o
código como oráculo)

**Boussinesq/Newmark** — `acrescimo_tensao_centro` comparado a integração
numérica direta e independente do núcleo pontual `3·q·z³/(2π·R⁵)` sobre o
retângulo carregado (quadratura de Simpson própria, sem importar nada de
`calc_core`, salvo o valor a comparar), em 3 geometrias (2×2, 2,5×4, 1,5×1,5)
× 3 profundidades cada (9 combinações): diferença relativa **0,0000 %** em
todos os pontos (ex.: a=2,5, b=4,0, z=2,5 m → integral = 88,276091 kPa,
`calc_core` = 88,276091 kPa).

`influencia_canto_retangulo(m,n)` conferida separadamente por integração
numérica do canto (Simpson, malha própria) em 11 pares (m,n) de 0,1 a 10,0,
incluindo o ramo crítico `m²n²>m²+n²+1` (m=n=2, 3, 5) e o limite assintótico
m,n→∞ → 0,25 (I(10,10) = 0,249815, fisicamente correto: um plano infinito
dividido em 4 quadrantes carrega q/4 por quadrante): diferença **0,0000** em
todos os 11 pares. **Nota metodológica:** uma primeira tentativa desta
verificação usou uma tabela de Newmark reconstituída de memória, que se
revelou **inconsistente** (I(5,5)=0,3367 excede o limite físico de 0,25) —
descartada e substituída pela integração numérica direta, que não depende de
memorização de tabela.

**2V:1H** — forma fechada `q·a·b/((a+z)(b+z))` recomputada à parte e
comparada a `acrescimo_tensao_2v1h` nas mesmas 9 combinações: diferença
**0,0e+00** em todas.

### Equilíbrio e invariância (verificação física direta, independe de
bibliografia)

- z=0 → Δσ = q exatamente, nos dois métodos, nas 3 geometrias: **confirmado**.
- Equilíbrio vertical exato do 2V:1H, `Δσ·(a+z)(b+z) = q·a·b`, em 5
  profundidades × 3 geometrias (15 pontos): erro relativo **0,0** (ou
  1,1e-16, ruído de ponto flutuante) em todos.
- Δσ estritamente decrescente com z, nos dois métodos, e largura equivalente
  (`a_eq`) estritamente crescente com z, nas 3 geometrias: **confirmado** em
  8 profundidades por geometria (z de 0 a 20 m).
- z→∞: Δσ→0 nos dois métodos (checado em z=1e6 m): **confirmado**.

Todos os valores acima batem, ponto a ponto, com o que já está documentado
em `ruleset.yaml > PC-BOUSSINESQ-NEWMARK-canto-retangulo > checagem_numerica`
e `PC-ESPRAIAMENTO-2V1H > checagem_numerica` (I(1,1)=0,17522; equilíbrio
exato; contorno em z=0) — recomputados aqui de forma independente, não
aceitos por citação.

### REQ-PROP-03(A) — sem veredito

Grep em `geotecnia.py` e no bloco `PerfilCortes` de `visual2d.py` por
PASSA/aprovado/reprovado/falha/cor de reprovação: **nenhuma ocorrência** fora
de comentários/docstrings que **proíbem** essas construções. A rampa de cor
do tronco (`cor_hex`, vermelho = mais Δσ) é reaproveitada de `MapaMomentos` e
é escala de magnitude, não veredito — documentado como tal na própria
docstring de `_espraiamento`. `test_resultado_nao_carrega_nenhum_veredito`
(já existente) roda e passa, e a inspeção manual dos campos de
`PropagacaoTensoes`/`PontoPropagacao`/`CamadaPropagacao` confirma ausência de
qualquer campo de aprovação/limite. **Condição da aprovação de
`PC-ESPRAIAMENTO-2V1H` cumprida**, não apenas estilo.

### `PC-ESPRAIAMENTO-2V1H` uso restrito respeitado

- `AnaliseRecalque.__init__` mantém `usar_boussinesq: bool = True` como
  default (`recalques.py:239`).
- Grep em todo o repositório por `usar_boussinesq`: o único caminho de
  produção que instancia `AnaliseRecalque` é `sapata.py:919`, sem passar o
  parâmetro (default prevalece); as únicas ocorrências de
  `usar_boussinesq=False` estão em `tests/test_propagacao_tensoes.py`
  (testes que travam justamente esse comportamento).
- Grep por `fonte_espraiamento` em todo `calc_core/` e `ui/`: confinado a
  `visual2d.py` (núcleo do widget) e `ui/completo/visualizacao.py` (seletor
  de tela) — nenhum caminho liga a escolha de método do corte a
  `AnaliseRecalque` nem a `Sapata`/capacidade de carga.
- `tests/test_propagacao_tensoes.py::test_recalque_continua_com_boussinesq_por_default`
  e `::test_propagacao_nao_expoe_seletor_de_recalque` (REQ-PROP-05) — **ambos
  passam**; o segundo inspeciona a assinatura de `propagacao_em_profundidade`
  (sem `usar_boussinesq`) e o código-fonte de `AnaliseRecalque._delta_sigma`
  (sem chamar `propagacao_em_profundidade`), continuam protegendo a fronteira.

### Rastreabilidade normativa

Toda função pública nova/tocada em `geotecnia.py` carrega `[pratica: PC-*]`
(nunca `[rule:]`): `influencia_canto_retangulo`, `acrescimo_tensao_centro`,
`acrescimo_tensao_2v1h`, `acrescimo_tensao`, `tensao_liquida_na_base`,
`largura_equivalente`, `propagacao_em_profundidade`, `propagacao_comparada` —
confirmado por inspeção via AST (não apenas grep de texto). `visual2d.py`
(`_espraiamento`) e `recalques.py` (`_delta_sigma`) citam a prática aplicável
no docstring. Único `[rule:]` remanescente nestes três arquivos é o
pré-existente e não relacionado (`Solo.fs_deslizamento`,
NBR6122-6.2.1.1.2, PENDENTE_HUMANO, fora do escopo desta feature).

### Suíte completa

`pytest tests/` rodado num venv Python 3.12 com tkinter (permite incluir os
testes de `visual2d.py`): **308/308 passando**, batendo com o número
declarado pelo a6 na v8 do ruleset. Isolando
`tests/test_propagacao_tensoes.py`: **166/166 passando**.
`ruff check --select E9 calc_core/ ui/`: sem erros (mesmo critério das
rodadas anteriores; `ruff check` completo, sem `--select`, aponta 52 avisos
de estilo `UP045`/`Optional`→`X | None`, pré-existentes e fora do escopo
desta feature — não é regressão introduzida por ela).

### Render real (Xvfb + tkinter, `canvas.postscript()` → PNG via
Ghostscript)

Sapata 3,00×0,90 m sobre perfil de 4 camadas (aterro/areia média/argila
mole/areia compacta), N.A. em 3,00 m, carga excêntrica (My=150 kN·m) — mesmo
tipo de caso já usado pelo a6 nas rodadas de GATE 2, mas renderizado nesta
rodada, de novo, por este agente.

- **Corte X, Boussinesq:** rótulos por interface `a_eq = 3.00 m` / `a_eq =
  4.79 m` / `a_eq = 7.24 m` e `q = 124.8 kPa` / `q = 43.1 kPa` / `q = 17.7
  kPa` — nunca "L". Os dois avisos permanentes (não-normativo, meio
  homogêneo) presentes, rótulo de método `Boussinesq/Newmark (método não
  normativo) · q_líq 125 kPa` e a ressalva "leitura geométrica ILUSTRATIVA"
  específica do Boussinesq, todos no bloco fixo do topo. Tronco contido no
  canvas.
- **Corte Y, 2V:1H + bulbo combinados:** rótulo de método `Espraiamento
  2V:1H — 26,57° (método não normativo) · q_líq 125 kPa` com a ressalva
  específica ("subestima Δσ na faixa rasa... superestima abaixo de ~1,9·B,
  onde a comparação... inverte de sinal"), rótulos `b_eq` (nunca `a_eq` nem
  "L", corretamente trocado por estar em corte Y) por interface. Tronco e
  isolinhas do bulbo contidos no canvas, sem sobreposição ilegível.
- Nenhum texto de veredito (PASSA/aprovado/reprovado) em nenhum dos 150/170
  itens desenhados no canvas, nas duas configurações — lista de textos
  extraída programaticamente do canvas, não só inspeção visual.

Imagens em
`/tmp/claude-0/-home-user-Software-de-dimensionamento-de-sapatas/08dfb96e-3dcd-5ce8-8489-4cf432c45335/scratchpad/a7_check_boussinesq.png`
e `a7_check_2v1h.png` (scratchpad da sessão, não versionadas).

### Veredito — GATE 3

**APROVADO**, com uma pendência DESCOBERTA (não bloqueante, já registrada com
gatilho no ruleset v8) devolvida a A3/A4 para a próxima pauta.

- 100 % dos casos de criticidade ALTA passaram: os 9+9 confrontos numéricos
  independentes (Boussinesq e 2V:1H), os 11 pares de `influencia_canto_
  retangulo`, os 15 pontos de equilíbrio vertical exato do 2V:1H, a ausência
  de veredito (REQ-PROP-03(A)), o uso restrito do 2V:1H (REQ-PROP-05) e a
  suíte completa (308/308).
- 0 casos MÉDIA/BAIXA reprovados nesta rodada; a única pendência encontrada
  (DESCOBERTO-01, ausência no PDF) é de natureza diferente — omissão
  documentada, não erro — e por instrução explícita desta rodada **não pode
  ser classificada como ALTA reprovada** enquanto a seção não existir no
  memorial; ela é reportada como confirmação do gatilho (iii) já previsto em
  `REQ-UI-01 > nota_de_escopo_v8`.
- Nenhum defeito de cálculo, equilíbrio violado ou veredito indevido
  encontrado — reconfirma, sem depender do relato do a6, o histórico desta
  feature. Nenhuma regressão real identificada; nada devolvido a A4/A5 além
  do já registrado.

## Adendo — 2026-08-28: salvar/abrir projeto (.s7proj) + importar/exportar
## Excel (`ui/completo/`), GATE 2 aprovado rodada 3/3 nota 4,5 + correção N1

Escopo: `ui/completo/projeto.py`, `ui/completo/excel_import.py`,
`ui/completo/excel_export.py` (commits `0eb8011` feature completa +
`2b78697` correção do único MÉDIA remanescente, N1). Como o próprio a6
apontou no despacho, esta feature é I/O puro (serialização JSON, planilha
Excel) — não introduz fórmula de engenharia nova. O que este agente
exercitou foram os **caminhos de dado**, não a física: tela → arquivo →
tela, planilha → núcleo vs. tela → núcleo, e PDF vs. Excel do mesmo
cálculo, campo a campo — na ordem sugerida pelo a6.

Ambiente: `tkinter` não está disponível no Python 3.11 deste container;
suíte completa rodada num venv Python 3.12 (`pytest`, `openpyxl`,
`hypothesis`) sob `xvfb-run -a`, com `CI=true` (o próprio
`test_ci_exige_display_para_suite_de_tk` desta feature falha em vez de
pular se isso não estiver correto — rodou e passou). Scripts ad hoc desta
rodada em
`/tmp/claude-0/-home-user-Software-de-dimensionamento-de-sapatas/08dfb96e-3dcd-5ce8-8489-4cf432c45335/scratchpad/`
(`item1_tela_a_tela.py`, `item2_planilha_vs_digitado.py`,
`item3_pdf_vs_excel.py`, `item6_invariancia.py`, `pdf_extrai_texto.py` —
scratchpad da sessão, não versionados; não são regressão automática até
serem promovidos a `tests/` por A3).

### Suíte completa (linha de base, antes de qualquer script ad hoc)

`pytest tests/ -q`: **401/401 passando** (398 + as 3 novas do commit
`2b78697`), confirmando o número do commit de forma independente.
`tests/test_projeto_e_excel.py` isolado: **93/93 passando**.

### Item 1 — round-trip `.s7proj` TELA-a-TELA (ALTA) — **PASSOU**

O teste existente (`test_projeto_round_trip_bit_identico`) só cobre
Python-a-Python via `asdict(dimensionar())`; não passa pela tela. Este
agente montou duas instâncias reais de `PainelEntrada` sob Xvfb: a
primeira com pilar, materiais, G+Q+W, solo com perfil de 3 camadas
(aterro/areia/**argila mole com Cc/Cs/e0/OCR/cv/C_alpha/drenagem_dupla**),
N.A., `modelo_reacao="elastico"`, `modelo_armadura_rigida="flexao"`;
salvou com `projeto.salvar_projeto`; reabriu numa SEGUNDA instância via
`projeto.carregar_projeto` + os cinco `preencher_*`; leu de volta com os
`ler_*`. Todos os 20 campos comparados (pilar, solo incluindo as 3 camadas
completas e N.A., materiais, cobrimento, os 3 casos de carga com seus
`Esforcos`, e as opções de modelo) batem **exatamente** — não só que
`dimensionar()` dá o mesmo resultado, o CAMINHO
`PainelEntrada→arquivo→PainelEntrada` preserva os dados visíveis, byte a
byte nos campos que a tela expõe. Nenhuma divergência.

### Item 2 — planilha importada vs. digitado à mão (ALTA) — **REPROVOU**

Montado um perfil de 4 camadas (aterro/areia argilosa/argila
mole/areia compacta, com N.A.) com valores de `gamma_nat`/`gamma_sat`/
`phi`/`coesao` REALISTAS e diferenciados por camada (como qualquer perfil
geotécnico de verdade tem) diretamente em `PainelEntrada._camadas`; a
mesma planilha foi gerada por `excel_import.gerar_modelo_importacao` e
editada com os MESMOS valores nas colunas que a aba "Perfil geotécnico"
de fato tem (`camada | tipo | espessura | nspt | Cc | e0 | cv | Es | nível
d'água`); importada de volta via `excel_import.importar_perfil_geotecnico`.
Resultado, para o MESMO pilar/cargas/solo de apoio nos dois casos:

```
digitado na tela : recalque_total_mm = 117.62
importado do xlsx: recalque_total_mm = 109.65
diferença        : 7.97 mm  (6,8 % do total) — FORA da tolerância de
                    equilíbrio esperada (deveria ser 0,000, não ±15 %;
                    esta não é uma comparação contra bibliografia, é o
                    MESMO cálculo por dois caminhos que deveriam ser
                    idênticos)
```

**Causa raiz:** `excel_import.py::importar_perfil_geotecnico` constrói
cada camada com `Camada(nome=nome, espessura=espessura, tipo=tipo,
nspt=nspt, Cc=Cc, e0=e0, cv=cv, Es=Es)` — **sem** `gamma_nat`,
`gamma_sat`, `phi` nem `coesao`. A aba "Perfil geotécnico"
(`CABECALHO_PERFIL`) não tem coluna nenhuma para esses quatro campos.
Toda camada importada de uma planilha recebe, em silêncio, os defaults do
dataclass `Camada` (`gamma_nat=18.0`, `gamma_sat=20.0`, `phi=30.0`,
`coesao=0.0`) — nunca os valores reais do perfil geotécnico do projeto.
`PerfilGeotecnico.tensao_vertical_efetiva` (`geotecnia.py:141`) usa
`gamma_nat`/`gamma_sat` diretamente na tensão vertical efetiva por
camada, que alimenta `recalque_adensamento`/`recalque_schmertmann`
(`recalques.py`) — não é um campo decorativo, é um dos poucos parâmetros
que mais pesam no recalque de uma camada coesiva. A magnitude da
divergência (aqui 6,8 %) escala com o quão diferente o perfil real é dos
defaults genéricos — pode ser maior ou menor caso a caso, inclusive do
lado inseguro (um solo mais leve que 18/20 kN/m³ real, importado como
18/20, SUPERESTIMA a tensão efetiva e pode tanto super quanto
subestimar o recalque dependendo de qual lado do cálculo domina).

**Por que isto é `BUG`, não `HIPOTESE_DIVERGENTE` nem
comportamento-pré-existente-documentado:** ao contrário do padrão já
usado em `projeto.py` (`CAMPOS_NAO_REPOSTOS` — documentado na íntegra,
com aviso nominal ao usuário via `campos_divergentes_do_default`, e
testado em 6+ casos), a ausência de `gamma_nat`/`gamma_sat`/`phi`/
`coesao` na planilha de perfil geotécnico **não tem nenhum aviso
equivalente**: nem no docstring do módulo (que documenta em detalhe
`cv`/`Es`/N.A. mas nunca menciona que peso específico e resistência da
camada não são capturados), nem na aba "Instruções" gerada por
`gerar_modelo_importacao`, nem em qualquer diálogo de
`ui/completo/app.py::_importar_excel`. O próprio despacho desta rodada
presumia "os dois caminhos terminam nos mesmos construtores
`Camada`/`PerfilGeotecnico`" — presunção correta para pilar/cargas
(`importar_pilar_e_cargas`, que reproduz `Pilar`/`Esforcos` completos) mas
**falsa** para o perfil geotécnico, e isso passou pelas 3 rodadas de GATE
2 sem ser pego (nenhum teste de `test_projeto_e_excel.py` compara um
perfil importado contra o mesmo perfil digitado — só contra os valores
que a própria planilha de exemplo já tinha, o que não expõe a lacuna).

**Devolvido a A3** (`ui/completo/excel_import.py`), criticidade **ALTA**:
ou (a) acrescentar colunas `gamma_nat`/`gamma_sat`/`phi`/`coesao` (m
opcionais, como `Cc`/`e0`) à aba "Perfil geotécnico" e passá-las ao
construtor de `Camada`, ou (b), no mínimo, avisar explicitamente — no
docstring, na aba "Instruções" e num diálogo em `_importar_excel` — que
esses quatro campos **não são importados** e ficam nos defaults
genéricos, no mesmo padrão de aviso nominal já usado em
`projeto.CAMPOS_NAO_REPOSTOS`/`campos_divergentes_do_default`. Recomendo
também um teste permanente equivalente ao script desta rodada (perfil
digitado vs. mesmo perfil pela planilha, comparando `recalque_total_mm`)
em `tests/test_projeto_e_excel.py`.

### Item 3 — memorial Excel vs. memorial PDF do MESMO cálculo, campo a
### campo (ALTA) — **PASSOU nos valores; 3 achados de rótulo/cobertura, não
### bloqueantes**

Calculado um caso (pilar 40×40, C30, **CA-60** — escolhido de propósito
para expor rótulo de categoria de aço —, `N=900+250`, sem perfil
geotécnico), exportado `pranchas.gerar_memorial_pdf` e
`excel_export.exportar_relatorio_excel` do MESMO `resultado`. Como o PDF
é escrito à mão com `zlib` (sem biblioteca de PDF), este agente escreveu
um extrator de texto ad hoc (descompacta cada `stream`/`endstream` com
`zlib`, concatena os `Tj` dentro de cada bloco `BT..ET`) para comparar
programaticamente, não por inspeção visual.

- **Tensões** (`ELS-G — σ_máx/limite`: PDF "202.1 ... 250"; Excel "202.1 /
  250.0" — e `G+Q`: PDF "249.3 ... 250"; Excel "249.3 / 250.0"),
  **armaduras** (`A_s,calc`/`A_s,mín`/`A_s adotada`/detalhamento
  "22 Ø 12.5 mm c/ 11 cm (A_s,ef = 27.00 cm²)" idêntico nos dois canais,
  dígito a dígito) e o **veredito geral** (`APROVADA`/reprovações/alertas)
  batem exatamente entre os dois canais — confirma que ambos formatam o
  mesmo `ResultadoSapata`, não dois cálculos independentes.
- **Achado (BAIXA, pré-existente, fora do escopo desta feature — não
  causado pelos commits `0eb8011`/`2b78697`):** `pranchas.py:340` imprime
  `f"Peso total de aço CA-50: ..."` com "CA-50" **hardcoded**, mesmo com
  `Aco(fyk=600.0)` — no MESMO PDF, a linha de materiais (via
  `relatorio.py:47`) mostra corretamente "CA-600". O documento fica
  auto-inconsistente (duas menções à categoria do aço, uma certa outra
  fixa) sempre que o aço não é o CA-50 default. `pranchas.py` não foi
  tocado pelos commits desta feature; registrado aqui porque só apareceu
  ao fazer a comparação PDF×Excel pedida por este GATE — recomendo rotear
  a quem mantém `pranchas.py`, fora desta feature.
- **Achado (BAIXA):** `excel_export.py` não inclui "Cobrimento nominal" no
  resumo — o PDF mostra em dois lugares (`cobr. 4.5` no desenho e
  "Cobrimento nominal .. 4.5 cm" no quadro/memorial texto), o Excel não
  tem essa linha em nenhuma seção. Lacuna de cobertura, não valor errado.
- **Observação (não é defeito):** a seção "Geometria" do Excel usa
  `round(resultado.a, 3)` (3 casas) enquanto o quadro do PRÓPRIO PDF
  (`pranchas.py`, não o memorial-texto) usa `f"{a:.2f}"` (2 casas) — MESMO
  valor (2,30 m em ambos), só a apresentação difere ("2.30" no PDF vs.
  "2.3" na célula do Excel, sem zero à direita). O memorial-texto embutido
  no PDF (`relatorio.py`, produzido por `f"{res.volume_concreto:.3f}"`
  etc.) já usa 3 casas nesses campos e bate exatamente com o Excel — a
  única divergência de precisão é dentro do próprio PDF, entre o quadro
  desenhado e o memorial-texto que ele mesmo embute, pré-existente e não
  desta feature.

### Item 4 — aviso do N1 (`campos_divergentes_do_default`) — **CONFIRMADO
### CORRIGIDO**

Reproduzido o cenário exato do defeito original: projeto com G/Q/W salvo
e reaberto (`ler_casos` sempre recompõe W com `CasoCarga.vento(...)`, que
sobrescreve `psi0=0,6`/`psi1=0,3`/`psi2=0,0`/`reversivel=True` — valores
que ANTES da correção divergiam do default cru do dataclass `CasoCarga` e
geravam 6 avisos falsos de "campo não reposto"). Rodado com o script desta
sessão (item 1, reaproveitando os mesmos dados G/Q/W digitados): `
projeto.campos_divergentes_do_default(dados)` devolve lista **vazia** — 0
avisos falsos, como esperado após `2b78697`. O caso de falso-negativo (
`.s7proj` editado à mão com `W.psi0=0,7`, que corresponderia ao default
cru do dataclass mas diverge do que `ler_casos` de fato repõe para W) já
tem cobertura permanente em
`test_campos_divergentes_do_default_detecta_psi0_w_editado_a_mao`
(passou na suíte completa) — não repetido manualmente por já estar
coberto. **N1 confirmado corrigido, nas duas direções.**

### Item 5 — nenhum veredito/cálculo na UI (REQ-PROP-03(A) aplicado a esta
### feature) — **PASSOU com um achado MÉDIA**

Leitura integral de `projeto.py`, `excel_import.py` e `excel_export.py`
confirma o padrão: toda validação é de DOMÍNIO/TIPO (não de engenharia —
"o número pode existir", nunca "o número é aceitável estruturalmente"), e
todo campo exportado em `excel_export.py` é leitura direta de um campo já
calculado em `ResultadoSapata`/`Sapata`, com `_situacao(ok)` só traduzindo
um booleano JÁ calculado pelo núcleo em texto "OK"/"NÃO OK".

**Achado (MÉDIA, devolvido a A3):** uma exceção a esse padrão —
`excel_export.py:114`:

```python
ok_direcao = (ar.as_suficiente and ar.dominio_ok and ar.ancoragem_ok
             and ar.espacamento_ok)
```

`ArmaduraDirecao` (`sapata.py`) não expõe um único campo `ok` por
direção — só os 4 booleanos individuais. Este `and` de 4 termos
**recomputa**, dentro da UI, exatamente a mesma expressão que
`Sapata._montar_resultado` já usa para compor `resultado.aprovado`
(`sapata.py:243-244`: `all(a.dominio_ok and a.ancoragem_ok and
a.as_suficiente and a.espacamento_ok for a in self.armaduras)`) — hoje
IDÊNTICA à do núcleo (confirmado por leitura lado a lado), mas é uma
fórmula DUPLICADA, não um campo consumido. Se o núcleo um dia adicionar
um quinto critério a essa composição (ex.: uma verificação nova de
punção por direção), `excel_export.py` continuaria mostrando "OK" com
base só nos 4 critérios antigos, sem nenhum teste que capture a
divergência — drift silencioso. Nem `relatorio.py` nem `pranchas.py`
fazem essa composição: ambos imprimem os 4 flags/anotações
separadamente, nunca um "OK"/"NÃO OK" agregado por direção. Confirmado
por `git show 0eb8011 -- ui/completo/excel_export.py`: a linha já nasceu
assim nesta feature, não é código anterior. Recomendo expor um campo
`ok`/`aprovada` em `ArmaduraDirecao` (calc_core) e `excel_export.py`
passar a lê-lo, em vez de recompor o `and`.

### Item 6 — equilíbrio: salvar/reabrir não muda `dimensionar()` (rígida,
### flexível, com vento) — **PASSOU**

Não havia teste automatizado para os três perfis pedidos explicitamente
pelo a6; rodado nesta sessão (script `item6_invariancia.py`):

| caso      | rígida | `a` (m) | `b` (m) | `h` (m) | bit-idêntico após save/reload |
|-----------|--------|---------|---------|---------|--------------------------------|
| rígida    | True   | 1.60    | 1.80    | 0.40    | **sim** |
| flexível  | False  | 1.20    | 3.00    | 0.35    | **sim** |
| com vento | True   | 2.30    | 1.90    | 0.65    | **sim** |

`asdict(resultado_antes) == asdict(resultado_depois)` para os 3 casos —
igualdade estrita, não tolerância. Recomendo promover este script a um
teste permanente em `tests/test_projeto_e_excel.py` (hoje só existe o
round-trip Python-a-Python com um único perfil "rígido" implícito).

### Veredito — GATE 3

**REPROVADO.** O critério do próprio despacho — "100 % dos casos de
criticidade ALTA (round-trip tela-a-tela, planilha-vs-digitado,
PDF-vs-Excel) precisam passar" — não se cumpre: o item 2
(planilha-vs-digitado) reproduz uma divergência real e mensurável (7,97 mm
de recalque, 6,8 %) por um defeito específico e localizável em
`excel_import.py::importar_perfil_geotecnico`, não uma tolerância de
arredondamento nem uma hipótese bibliográfica divergente — classificado
como **`BUG`**, devolvido a **A3**.

- Item 1 (tela-a-tela): **PASSOU**, 100 %.
- Item 2 (planilha-vs-digitado): **REPROVOU** — `BUG` ALTA, devolvido a
  A3/`excel_import.py` (perfil geotécnico sem colunas de
  `gamma_nat`/`gamma_sat`/`phi`/`coesao`, silenciosamente substituídos
  pelo default do dataclass `Camada`, sem aviso nenhum ao usuário).
- Item 3 (PDF-vs-Excel): **PASSOU** nos valores calculados conferidos
  (tensões, armaduras, veredito); 1 achado BAIXA pré-existente fora do
  escopo desta feature (`pranchas.py`, rótulo "CA-50" fixo) e 1 achado
  BAIXA desta feature (cobrimento ausente do resumo Excel) — nenhum dos
  dois muda o veredito do item, mas ambos registrados para a próxima
  pauta.
- Item 4 (N1): confirmado corrigido nas duas direções (falso-positivo
  testado manualmente nesta rodada; falso-negativo já coberto por teste
  permanente).
- Item 5 (REQ estrutural — nenhum veredito na UI): **PASSOU** com 1
  achado MÉDIA devolvido a A3 (`ok_direcao` recompõe lógica do núcleo em
  vez de consumir um campo único — sem divergência numérica HOJE, mas
  risco de deriva sem teste que o pegue).
- Item 6 (equilíbrio save/reload): **PASSOU**, 3/3 casos bit-idênticos.

**Não corrigido por este agente** (fora do mandato desta rodada). Devolve
a **A3** dois defeitos específicos (item 2, ALTA; item 5, MÉDIA) e regista
dois achados de baixa severidade para a próxima pauta de quem mantém
`pranchas.py`/`excel_export.py`. Recomenda-se que, antes de reabrir o
GATE 3, A3 promova pelo menos os scripts dos itens 1, 2 e 6 desta rodada a
testes permanentes em `tests/test_projeto_e_excel.py` — nenhum dos três
tinha cobertura automática antes desta validação.

## Adendo — 2026-08-29: repetição do GATE 3 pós-correção — **APROVADO**

Fecha o ciclo do adendo anterior (item 2, `BUG` ALTA devolvido a A3).
Entre um adendo e outro, A3 corrigiu `excel_import.py`
(commit `42badce`, após uma revisão focada intermediária de a6 que achou
mais 2 defeitos MÉDIA — cabeçalho não validado contra layout desatualizado,
e lacunas de teste de fronteira de domínio — e cuja correção já veio
embutida no mesmo commit): a aba "Perfil geotécnico" ganhou 4 colunas
(`gamma_nat`, `gamma_sat` — obrigatórias; `phi`, `coesao` — opcionais) e
uma validação de cabeçalho executada antes de qualquer leitura de dado.
10 testes novos (93 → 103 no arquivo da feature).

Escopo desta rodada: apenas o que mudou (`excel_import.py` e o próprio
arquivo de teste). Os itens já confirmados **PASSOU** no adendo de
2026-08-28 — item 1 (round-trip `.s7proj` tela-a-tela), item 3 (PDF vs.
Excel), item 4 (N1), item 5 (REQ estrutural na UI) e item 6 (equilíbrio
salvar/reabrir) — **não foram reabertos**: nada nesta correção pontual dá
motivo concreto para desconfiá-los.

### Item 2 revisitado — planilha vs. digitado à mão (ALTA) — **PASSOU**

Reproduzi eu mesmo o experimento que reprovou a rodada anterior, sem me
apoiar nos valores do despacho de correção:

- Perfil de 1 camada com `gamma_nat=15,5`/`gamma_sat=19,3` (valores
  fabricados por mim, diferentes tanto dos defaults 18,0/20,0 quanto dos
  15,0/17,0 usados no teste automatizado da correção — para não coincidir
  por acaso com o caso já coberto). Calculei o recalque (a) importando
  uma planilha `.xlsx` fabricada com esses valores nas colunas novas e
  (b) construindo a mesma `Camada` diretamente no núcleo, sem passar pela
  planilha.
- **Resultado: `recalque_total_mm` = `289.78425853131404` mm nos dois
  casos — EXATAMENTE igual**, não só dentro de tolerância
  (`asdict(resultado_importado) == asdict(resultado_manual)` → `True`).
- Controle: recalculei o mesmo perfil com `gamma_nat`/`gamma_sat` nos
  DEFAULTS do dataclass (`18,0`/`20,0` — o que a versão com bug produzia
  em silêncio) → `270.71` mm. Confirma que a divergência de ~7% relatada
  antes era real e que o fix a fecha de fato, não que o caso de teste
  deixou de ser discriminante.
- Repeti também o cenário citado no despacho como não-negociável:
  reproduzi a planilha exata do relatório anterior — cabeçalho antigo de
  9 colunas, linha com `nspt=8, Cc=0,45, e0=1,10, cv=0,02` — e confirmei
  `ValueError` citando o cabeçalho, em vez da leitura silenciosa que
  antes produziria `gamma_nat=8,0`/`gamma_sat=0,45`/`phi=1,1`/
  `coesao=0,02` (o mecanismo exato de regressão que o a6 tinha achado
  numa revisão intermediária, D1, já fechado antes desta rodada).
- `phi`/`coesao` em branco → defaults do dataclass (`30,0`/`0,0`) sem
  erro; preenchidos → repassados sem alteração. Continuam opcionais, sem
  quebrar nada.
- **Mutação própria, numa cópia isolada do arquivo** (não a mesma
  mutação já documentada pelo a6/a3, refeita por mim de forma
  independente): reverter a passagem de `gamma_nat`/`gamma_sat` a
  `Camada(...)` derruba o teste de recalque (18,0 obtido em vez de 15,0);
  remover a chamada a `_validar_cabecalho` derruba o teste de layout
  antigo (`DID NOT RAISE ValueError`). Os dois mecanismos centrais do fix
  são realmente o que protege os testes, não coincidência de dados.

### Varredura por defeito novo nos arquivos tocados — **nenhum encontrado**

`ruff check ui/completo/excel_import.py` limpo, idêntico ao baseline
anterior à correção. Os 5 avisos `E402` de
`tests/test_projeto_e_excel.py` são pré-existentes (confirmado rodando
`ruff` sobre a versão do arquivo anterior a este diff) — não introduzidos
pela correção. Dos 7 itens listados pela revisão focada intermediária de
a6, os 2 obrigatórios antes desta rodada (validar cabeçalho; testes de
domínio para `gamma_nat=0`/`gamma_sat` negativo/`phi` negativo) estão
feitos e reverificados por mim; 1 foi adotado incidentalmente na forma
sugerida (argumentos nomeados + `extras` tipado); 1 segue como débito
BAIXA não bloqueante, já registrado (número mágico `13` em
`_linha_em_branco`, em vez de `len(CABECALHO_PERFIL)`) — não agravado por
este diff. Testados também, fora da suíte: aba só com cabeçalho (zero
linhas) → erro claro; aba totalmente vazia → erro de cabeçalho; cabeçalho
com espaço em branco extra por célula → tolerado de propósito
(formatação, não estrutura).

### Itens fora do escopo desta correção — mantidos sem reavaliar

`excel_export.py` (`ok_direcao` recompõe a lógica do núcleo — MÉDIA) e
`pranchas.py:340` ("CA-50" fixo no PDF — BAIXA): nenhum dos dois arquivos
foi tocado por este diff (confirmado por `git diff --stat`); notas
mantidas como estavam, sem reavaliação.

### Suíte completa

`pytest tests/ -q` (Xvfb, `CI=true`) → **411 passed** (103 só no arquivo
da feature, de 93 antes da correção). Confere com o declarado no
despacho.

### Veredito — GATE 3

**APROVADO.** O `BUG` ALTA do item 2 está fechado e reconfirmado por
experimento independente — mesmo perfil, digitado e importado, mesmo
recalque, dígito a dígito — não apenas relido do relatório de correção.
O vetor de regressão que o motivaria a reaparecer numa próxima mudança de
layout (planilha desatualizada lida em silêncio) também está fechado.
Nenhum defeito novo nos 2 arquivos tocados. Portão fechado: 100% dos
casos ALTA aprovados (item 1, 2 e 3), nenhum item pendente bloqueia,
testes de equilíbrio (`asdict` exato) e proteção por mutação verdes.
Veredito e evidência completa também em `relatorios/revisao_codigo.md`
(mesmo adendo) e `relatorios/revisao_codigo.json`.

## Adendo 2026-09-01 — σ_adm a partir de SPT/CPT (Terzaghi/Vesic teórico +
## Teixeira 1996 semiempírico + majoração por vento), GATE 3 (a7) — **APROVADO**

Diferente da conformidade do escopo mínimo (seção inicial deste arquivo,
sem exemplo de livro-texto disponível), esta feature tem verificação
FÍSICA e ARITMÉTICA direta contra formulação clássica publicada — Vesic
(1975) via Reissner/Prandtl/Caquot-Kérisel — o que permite um teste mais
forte que "calculado à mão pelo próprio agente": as equações são
conhecidas de forma independente de qualquer texto deste repositório.

### Caso 1 — Fatores de capacidade em ângulos fora do que os agentes
### anteriores já cobriram

a2/a4/a6 verificaram φ=0°, 20°, 30° (153/153 células da Tab. 2.2 de Vesic
dentro de tolerância) e os contornos do domínio. Escolhi φ=15°, 35° e
45°, calculados por mim com script Python independente a partir das
equações clássicas (não copiadas de `kb/formulas.yaml` nem do código):

```
Nq(phi) = e^(pi*tan(phi)) * tan(45 + phi/2)^2      (Reissner, 1924)
Nc(phi) = (Nq(phi) - 1) / tan(phi)                  (Prandtl, 1921)
Ngamma(phi) = 2*(Nq(phi) + 1)*tan(phi)              (Caquot-Kérisel/Vesic)
```

| φ | Nq (meu cálculo) | Nq (`capacidade.py`) | Nc (meu) | Nc (código) | Nγ (meu) | Nγ (código) |
|---|---|---|---|---|---|---|
| 15° | 3,9411 | 3,94115 | 10,9765 | 10,97651 | 2,6480 | 2,64795 |
| 35° | 33,2961 | 33,29609 | 46,1236 | 46,12360 | 48,0288 | 48,02876 |
| 45° | 134,8738 | 134,87384 | 133,8738 | 133,87384 | 271,7477 | 271,74768 |

Batem em todas as casas que o meu script imprimiu (esperado — mesma
formulação fechada). Conferi também contra tabelas de fatores de Vesic
publicadas de forma independente deste projeto (ex. Das, *Principles of
Foundation Engineering*): Nq(45°)=134,88, Nc(45°)=133,88, Nγ(45°)=271,76
— batem. Testei os dois lados do limite do domínio declarado (0 a 50°):
φ=50° aceito (Nq=319,06/Nc=266,88/Nγ=762,86); φ=50,0001° e φ negativo
recusados com `ForaDoDominioError`.

### Caso 2 — capacidade de carga teórica ponta a ponta, dois solos reais

**Argila não drenada** (φ=0, c=50 kPa, sapata 2,0×2,5 m, h=1,5 m,
γ=18 kN/m³, `natureza_do_carregamento='nao_drenado'`):

```
sigma_r = 324,08 kPa   (parcela coesão 297,08 + sobrecarga 27,00 + peso 0,00)
sigma_adm_ELU = sigma_r / 3,00 = 108,03 kPa
```

Refiz as três parcelas à mão (Nc=5,14159 exato pelo ramo do limite,
Sc=1+0,8·0,19452=1,15559, Sq=1, q=γ·h=27) e bati com o `memoria` da
função. 108 kPa para argila média rasa é ordem de grandeza plausível
(faixa usual de literatura para argila de consistência média: ~100-200
kPa com FS=3).

**Areia drenada** (c=0, φ=32°, sapata quadrada 1,8×1,8 m, h=1,2 m,
γ=19 kN/m³, `natureza_do_carregamento='drenado'`):

```
sigma_r = 1168,63 kPa   (sobrecarga 858,63 + peso 310,00)
sigma_adm_ELU = sigma_r / 3,00 = 389,54 kPa
```

Refiz a conta com Nq(32°)=23,1768, Sq=1+tan(32°)=1,62487, Nγ(32°)=30,2147,
Sγ=0,60 (quadrada) — bati exatamente com o `memoria` da função. 390 kPa
para areia medianamente compacta é plausível (faixa usual: 300-600 kPa
com FS=3 para sapata rasa nessa ordem de dimensão/embutimento).

### Caso 3 — piso `FSg/(1+k_v) >= 1,6` de `vento.py`

Caso que BINDA, construído por mim: FSg=2,00 (linha das provas de carga),
lista fechada de sete obras (teto 0,30), k_v=0,30 →
`k_v_maximo_admissivel(...)` devolve **0,25** de forma independente do
que a função de aplicação faz; `majoracao_admissivel(..., k_v=0,30)`
**RECUSA** com `MajoracaoDeVentoError`, citando FSg efetivo=1,538<1,6 e o
k_v máximo correto (0,25); aplicando k_v=0,25 o resultado passa com FSg
efetivo exatamente **1,600** (o piso, não uma folga arbitrária).

Caso que NÃO binda: FSg=3,00, k_v=0,15 → passa, FSg efetivo=2,609 —
resultado majorado 345,0 kPa a partir de 300,0 kPa base, sem tocar o
teto.

### Caso 4 — motor mínimo intocado

`git log --oneline -- calc_core/geotecnico/geometria.py` mostra um único
commit desde sempre (`07bb880`, a implementação original) — nenhum
commit desta feature tocou o arquivo. `git diff` de `calc_core/modelos.py`
desde antes desta feature é estritamente aditivo (9 dataclasses novas,
`EntradaSapataCentrada`/`ResultadoGeometria` inalteradas). `ui/
app_desktop.py` não importa `sigma_adm.py`, `vento.py`, `capacidade.py`
nem `semiempirico.py` — o único `sigma_adm` ali é o nome do campo de
entrada digitado pelo engenheiro, presente desde a implementação
original. Suíte isolada do motor mínimo + suíte da feature nova:
`tests/test_capacidade_carga_vesic.py`, `test_geometria.py`,
`test_metodo_de_seguranca.py`, `test_sigma_adm_semiempirico.py`,
`test_vento_majoracao.py` → **112 passed**, sem alteração de
comportamento no motor mínimo. Suíte completa do repositório (ignorando
2 arquivos de teste que dependem de `ui.completo`, que por sua vez
importa `tkinter` — ausente no Python 3.11 deste sandbox, uma limitação
AMBIENTAL pré-existente e alheia a esta feature: até `ui/app_desktop.py`,
do motor MÍNIMO original de antes desta feature, falharia ao importar
`tkinter` neste mesmo ambiente): **385 passed, 1 failed** (a falha
restante é a mesma cascata de importação de `tkinter`, disparada
indiretamente por um teste de `ui/completo/` que importa outro módulo de
teste do mesmo pacote — não uma regressão numérica).

### Caso 5 — REQ-SIGMA-09, varredura própria

`grep -rn "sigma_adm" --include="*.py"` no repositório inteiro, filtrando
o que já tem sufixo `_ELU`. Toda ocorrência restante é ou (a) o campo de
ENTRADA pré-existente (`Solo.sigma_adm`, `EntradaSapataCentrada.sigma_adm`
— dado informado pelo engenheiro, não devolvido por esta feature), ou (b)
docstring/comentário explicando por que a saída NÃO se chama assim, ou
(c) variável de teste referente ao campo de entrada. Os três dataclasses
que a feature devolve (`ResultadoSigmaAdmELU`, `ResultadoDispersaoSemiempirica`,
`ResultadoMajoracaoVento`) têm 100% dos campos numéricos
com sufixo `_ELU`. Nenhum consumidor em `ui/` ou `sapata_isolada/` ainda
lê esses dataclasses — logo não há hoje um ponto de contato onde o
rótulo poderia se perder no caminho até a tela.

### Achados residuais do a6 (D-02, D-03, D-06) — avaliação independente

Nenhum bloqueia GATE 3. D-02 (guarda `gamma_m_aplicado` sem chamador de
produção): confirmado, mas sem vetor de insegurança alcançável — a rota
de "valores de cálculo" que a acionaria não existe em nenhum lugar do
repositório, e `exigir_metodo_admissivel` bloqueia essa rota em todo
ponto de entrada público (reconfirmei 2 dos 5). D-03 (cosmética de
tipagem no motor amplo não auditado, misturada ao commit normativo):
confirmado que preserva comportamento (suíte completa de
`sapata_isolada/` verde) — é débito de HIGIENE DE PROCESSO, não de
comportamento. D-06 (`tools/checar_rastreabilidade.py` ausente):
confirmada a ausência; a rastreabilidade em si foi checada por outros
meios (script AST do a6, amostragem manual minha) — débito de
INFRAESTRUTURA, não defeito da feature. Os três ficam registrados para
rodadas futuras.

### Veredito — GATE 3

**APROVADO.** Todos os casos ALTA (fatores de capacidade contra
formulação clássica e tabelas publicadas independentes; capacidade de
carga ponta a ponta para argila e areia com ordem de grandeza plausível;
piso de vento bindando e não bindando exatamente onde deveria) passaram
por reprodução numérica independente, não por releitura de código ou de
relato. Motor mínimo comprovadamente intocado e sem regressão. REQ-SIGMA-09
verificado por varredura própria do repositório inteiro. Os três achados
residuais do a6 (D-02, D-03, D-06) são registro para depois, não bloqueio
— nenhum altera um número, abre vetor de insegurança alcançável em
produção, ou deixa uma afirmação normativa sem verificação executável.
Duas rodadas de CI vermelho no meio do caminho (mypy --strict; pyyaml
faltando em `requirements-dev.txt`) foram corrigidas antes desta
validação, e o polimento D-04/D-05 (commit `831753a`) foi conferido
diff-a-diff: nenhuma mudança de número, guarda ou rótulo. Evidência
completa e prosa equivalente também em `relatorios/revisao_codigo.md`,
mesmo adendo.

---

## Adendo — GATE 3, `ui/completo/dialogo_sigma_adm.py` (UI de σ_adm a
partir de SPT), commit `e597087`

Portão sobre a TELA que expõe o motor aprovado no adendo acima — GATE 2
teve uma saga fora do padrão: ciclo antigo, 3 rodadas REPROVADAS pela
MESMA causa-raiz (um cache de "valor selecionado" sobrevivendo a mudanças
de entrada entre o clique que mostra um resultado e o clique que o usa);
decisão humana de REDESENHO estrutural em vez de mais patch (`78dbb31`,
elimina o cache — cada card carrega seu resultado por fechamento do
próprio botão "Usar...", destruído junto com o card sempre que a entrada
muda); ciclo novo, 3 rodadas até fechar (rótulo ELU + D-03 → D-01 nos
campos base → D-04 nos widgets de vento, `e597087`); GATE 2 aprovado nota
4,7, sem veto, D-05 (cobertura de teste) registrado para este GATE 3.

### Verificação 1 — dois cenários end-to-end reais, script próprio

`repro_e2e.py`: instanciei `DialogoSigmaAdm` sob Xvfb e cliquei nos
botões REAIS da árvore de widgets (busca recursiva por `ttk.Button` pelo
texto, não chamada direta de método interno).

- **Teórico, argila** (c=25 kPa, φ=18°, B=2,5×L=3,0 m, h=1,8 m,
  γ=17/17 kN/m³, retangular, não-drenado, homogêneo): `resultado_kPa`
  bateu com `teorico_terzaghi_vesic(...)` chamado direto, diferença
  `< 1e-9`.
- **Mesmo caso, majorado por vento** (ação principal, lista dos 30 %,
  k_v=0,20): bateu com `majoracao_admissivel(...)` direto; a regra
  `NBR6122-6.3.2-majoracao-vento-valores-admissiveis` apareceu em
  `resultado_info["regras"]` (união com as regras do método base, D-02).
- **Semiempírico, argila** (N_SPT=10, B=2,0 m, quadrada, h=1,5 m,
  γ=17 kN/m³, declaração regional marcada): número de cards e valor do
  primeiro bateram com `semiempirico_spt(...)` direto.

### Verificação 2 — D-05, dois mutantes, investigação além do relato do a6

**Mutante MP** (`break` após a primeira `saida` viva em
`_invalidar_todas_saidas_vento`): aplicado de verdade no arquivo,
`CI=true xvfb-run pytest tests/ -q` → **560 passed — sobrevive**,
confirmando o a6. Script próprio (`repro_d05.py`) foi além: DOIS cards
majorados simultâneos (argila + areia); mudar `k_v` uma vez, sem
recalcular, deveria invalidar os DOIS botões "Usar valor majorado →".
Com o mutante: só o primeiro é destruído, o segundo sobrevive — reproduz
o defeito que o mutante introduziria. Com o arquivo original (restaurado):
os dois são destruídos — mecanismo de produção correto, gap é só de
cobertura de teste.

**Mutante MJ** (remoção de `if not saida.winfo_exists(): continue`):
aplicado, mesma suíte → **560 passed — sobrevive**. Script próprio
(`repro_d05_mj2.py`), cenário mais forte que o do relato: card da aba
TEÓRICA destruído por D-01 (mudança de `B` sem recalcular) deixa sua
`saida` de vento MORTA na lista, na frente da `saida` VIVA do card da aba
SEMIEMPÍRICA. Mudar `k_v` de novo, com o mutante: Tkinter reporta
`_tkinter.TclError: bad window path name ...` como "Exception in Tkinter
callback" no stderr e ENGOLE a exceção — `v_kv.set(...)` retorna
normalmente, nada capturável pelo chamador — e o laço para no meio: o
botão "Usar valor majorado →" do card semiempírico (vivo, deveria ter
sido invalidado) continua na tela e funcional, citando uma majoração que
já não corresponde ao `k_v` digitado. É exatamente D-04 reaberto EM
SILÊNCIO. Com o arquivo original: nenhuma exceção, o botão do card vivo é
corretamente destruído.

**Avaliação própria**: concordo com o a6, D-05 é MÉDIA não bloqueante —
o código de produção está correto nos dois cenários que testei sem
mutação; o vetor só existe se um refactor FUTURO reintroduzir um destes
dois padrões, sem teste que pegue. Não é cosmético — o cenário MJ, se
voltar, reabre uma ALTA (majoração obsoleta com regra normativa citada)
sem aviso algum na tela — então registro com prioridade e recomendo
`test_invalidar_vento_atinge_todos_os_cards_nao_so_o_primeiro` e
`test_invalidar_vento_nao_para_num_frame_ja_destruido_por_outro_caminho`
(os dois scripts acima já são a prova de conceito) para a próxima rodada
de polimento, antes de qualquer refatoração de
`_invalidar_todas_saidas_vento`.

### Verificação 3 — REQ-UI-SIGMA-01 a 06, releitura completa

Cruzei o texto de cada requisito em `ruleset.yaml` com o código atual,
não só os que motivaram correção: 01 (rótulo ELU, `_card_resultado` linha
845 + majoração linha 1069) OK; 02 (`rotulo_fonte` linha 848 +
`ADVERTENCIA_FORMULARIOS_DE_BOLSO` embutida em `avisos` desde o núcleo,
linhas 857-862) OK; 03 (`_texto_recusa`/`_texto_recusa_metodo` +
`_ROTULOS_DE_FORCA` distinguindo DECLARADO_EM_TEXTO de
ADOTADO_DA_EXTENSAO_DE_FIGURA + card por recusa iterando `erro.recusas`)
OK; 04 (dois campos de gamma + `AVISO_GAMMA_EFETIVO`, nenhuma
classificação de solo na tela) OK; 05 (um card por correlação aplicável,
dispersão condicional, vento nunca infere a ação principal, FSg
efetivo/teto sempre exibidos juntos, `Combobox readonly` para os sete
tipos de obra) OK; 06 (`s_regional` = `BooleanVar(value=False)`, sem
default afirmativo, E a guarda é reforçada no NÚCLEO —
`_exigir_declaracao_regional` em `semiempirico.py` linhas 238/367 — não
só na UI; `AVISO_ESCOPO_SIGMA_ADM` incondicional no topo de `_montar`)
OK. Os seis cumpridos hoje.

### Verificação 4 — sem contaminação do motor mínimo

`git log --oneline -- calc_core/geotecnico/geometria.py
ui/app_desktop.py` ao longo de toda a saga (motor + UI, ~12 commits):
um único commit para cada, o original `07bb880`, anterior a esta feature
inteira. `git diff` de `calc_core/modelos.py` no mesmo intervalo:
`grep "^-"` vazio — estritamente aditivo. `dialogo_sigma_adm.py` só
importa de `calc_core.geotecnico.{dominio,seguranca,semiempirico,
sigma_adm,vento}` e `calc_core.modelos`; `geometria.py` não importa nada
da árvore nova. `CI=true xvfb-run -a pytest tests/ -q` → **560 passed**,
rodado por mim, não relido de relato.

### Verificação 5 — reincidentes BAIXA, confirmação e não-bloqueio

Confirmados por grep direto, os quatro: `messagebox.showerror` sem
`parent=self` (linhas 672, 790); `v_kv` com formatação `:g` (linha 958);
`tools/checar_rastreabilidade.py` ausente; F541 pré-existente em
`calc_core/sapata_isolada/relatorio.py:257` (motor amplo, arquivo não
tocado por esta feature). Nenhum altera número, rótulo normativo ou
guarda de domínio — pendência de polimento futuro, junto com D-05.

### Veredito — GATE 3 (UI)

**APROVADO.** Dois cenários end-to-end (teórico com/sem vento,
semiempírico) reproduzidos por script próprio, via os botões reais da
árvore de widgets, batendo exatamente com o núcleo chamado direto. Os
seis REQ-UI-SIGMA relidos linha a linha contra o código atual. D-05
investigado além do relato do a6 — dois cenários adicionais próprios
(incluindo o vetor concreto de duas abas que reabre D-04 em silêncio) —
confirmado MÉDIA não bloqueante: mecanismo de produção correto, gap é de
regressão futura sem teste, registrado com recomendação específica de
dois testes para a próxima rodada. Nenhuma contaminação do motor mínimo.
Suíte completa verde (560 passed) sob as condições do CI. Reincidentes
BAIXA confirmados e não bloqueantes. Detalhe completo dos experimentos
também em `relatorios/revisao_codigo.md`, mesmo adendo.

## Adendo — GATE 3, camada única de dados (REQ-UI-CAMADA-01..07, backlog
## #12), commit `d8615cf` — **APROVADO**

Portão sobre `ui/completo/formulario.py` (seção "Solo de apoio",
derivação de γ_solo/φ'/c' na base a partir da camada em h_f) e
`ui/completo/app.py` (`_importar_excel`, Ramo A/B) — GATE 2 fechou em 3
rodadas (nota 4,4, sem veto; ver adendo em `relatorios/revisao_codigo.md`
com o mesmo cabeçalho de data).

Sete cenários reproduzidos por script próprio sob Xvfb
(`DISPLAY=:99`, `/usr/bin/python3.12`), instanciando `PainelEntrada`/
`AppSapataCompleto` de verdade e clicando nos comandos reais de
"+ camada"/"editar"/"- remover" (`DialogoCamada` mockado só por ser
`Toplevel` modal bloqueante):

1. **End-to-end, 2 camadas** (Aterro acima + Areia abaixo do N.A.):
   `v_gamma_solo`/`v_phi_solo`/`v_coesao` batem EXATAMENTE com
   `Camada.gamma(abaixo_na)`/`.phi`/`.coesao` do núcleo chamado direto,
   nos dois regimes (com e sem N.A.).
2. **Segurança D1/REQ-05**: remover a última camada faz aparecer o aviso
   de transição de γ_solo (troca de papel, lado inseguro se ignorado);
   editar manualmente `v_phi_solo`/`v_coesao` **sem tocar em γ_solo**
   confirma que o aviso PERSISTE byte-idêntico — o defeito que levou 2
   rodadas do GATE 2 não voltou.
3. **Ramo B do Excel, h_f em branco**: proveniência inválida, planilha
   com camada divergente — a mensagem final de importação contém a linha
   "ATENÇÃO — divergência" com os três pares (tela × camada), a mesma
   correção DEF-01 que a rodada 2 tinha regredido.
4. **Bibliografia**: `kb/exemplos.yaml` não tem exemplo com perfil em
   camadas explícito (único caso, Bastos ex.9, usa sobrecarga uniforme) —
   verificado e não aplicável, não descartado sem checar.
5. **Invariância**: perfil homogêneo deriva o mesmo resultado em 5 pontos
   de h_f distintos dentro da camada; dividir a mesma camada em duas
   idênticas não muda a derivação em 6 pontos de h_f, incluindo nos dois
   lados da interface artificial introduzida pela divisão.
6. **Fronteira com o núcleo**: `Solo` derivado vs. digitado à mão com os
   mesmos números são iguais (exceto `perfil`, esperado); com o MESMO
   perfil nos dois lados, rodei `Sapata(...).dimensionar()` completo duas
   vezes (γ/φ/coesao derivados vs. redigitados manualmente com o mesmo
   texto) — `ResultadoSapata` idêntico em TODOS os campos do dataclass.
7. **Guardas de recusa (C1 do `ruleset.yaml`)**: confirmei por execução
   que `camada_em(-1.0)` do núcleo puro devolve a camada de FUNDO, e que
   a UI recusa agir para h_f≤0, mantendo o estado anterior intocado (não
   salta para a camada de fundo); desempates de interface (`z0<=z<z1`) e
   de N.A. (`>` estrito) confirmados; extrapolação deriva mas avisa em
   texto, nunca em silêncio.

Suíte completa rodada por mim: `pytest -q` → **602 passed**, mesma
contagem do GATE 2, `git status --short` limpo antes e depois (nenhuma
alteração de repositório por esta validação).

**Veredito: APROVADO.** Nenhum defeito encontrado nos sete cenários.
Detalhe completo dos experimentos (inclusive os textos exatos capturados
das mensagens/rótulos da UI) em `relatorios/revisao_codigo.md`, adendo
"GATE 3, camada única de dados".

## Adendo 2026-09-03 — GATE 3, V15 (η_c ausente no bloco retangular de
## tensões, REQ-ETA-C-01), commit `2ac1033` — **APROVADO**

Portão sobre `calc_core/sapata_isolada/materiais.py`/`sapata.py` — defeito
do lado INSEGURO em código já em produção (armadura de flexão a menos e
verificação de dutilidade `x/d ≤ ξ_limite` podendo passar quando devia
reprovar, para f_ck > 40 MPa). GATE 2 (a6): nota 4,6, sem veto. Detalhe
completo em `relatorios/revisao_codigo.md`, mesmo cabeçalho de data.

```yaml
id: NBR6118-8.2.10.1-eta-c-bloco-retangular
fonte: "ABNT NBR 6118:2023, 17.2.2-e / 8.2.10.1, p. impressa 121/26 (não é exemplo de livro-texto — verificação de fórmula normativa)"
hipoteses:
  - "seção retangular, largura b_w constante da linha neutra à borda comprimida (1o ramo de 17.2.2-e; o ramo de 0,9 não é modelado)"
casos_reproduzidos_independentemente:
  - {fck: 30, faixa: "<=40 MPa (retrocompat)", As: 21.6925, unidade: "cm2/m", xd: 0.143836}
  - {fck: 45, faixa: "40-50 MPa (faixa crítica, alpha_c/lambda ainda não reduziram mas eta_c já reduziu)", As: 44.5365, unidade: "cm2/m", xd: 0.204754}
  - {fck: 90, faixa: ">50 MPa", As: 68.0366, unidade: "cm2/m", xd: 0.281498}
tolerancia: "igualdade bit a bit (rel_tol=1e-9) contra reimplementação própria da fórmula, sem importar Concreto/Sapata"
criticidade: ALTA  # lado inseguro, código em uso, escopo amplo
```

**Cenário de inversão de veredito, ponta a ponta** (não só a função
isolada): `Sapata.dimensionar()` completo, C90, geometria imposta
(pilar 0,40×0,40 m, base 3,00×3,00 m, `N_k` calculado para `Md=1500`
kN·m/m em X) → pipeline devolve `Md=1500,00` kN·m/m (calculado por ele,
não por mim), `d=0,44025` m, `x/d=0,3827`, `dominio_ok=False`. Recálculo
manual sem η_c para o mesmo Md/d: `x/d=0,2804 ≤ 0,35` → "passaria". Com
η_c: reprova. Par exato citado pelo a5/a6 (C90, d=0,45 m, bw=1,0 m,
Md=1500 kN·m/m, via `_armadura_flexao_simples` isolada) reproduzido:
`x/d=0,3634 ≈ 0,363`.

**Retrocompatibilidade contra bibliografia** — `kb/exemplos.yaml >
BASTOS-ex1-ancoragem-arranque-governa-altura-da-sapata` (C25, pilar
80×20 cm, N_k=1250 kN, σ_adm=0,26 MPa) rodado via `dimensionar()`
completo: `As_flexao` idêntico bit a bit (X: 10,9001 cm²; Y: 14,3962 cm²)
entre o pipeline e a reimplementação independente com η_c=1,0 (exato para
C25). Nota de método: a sapata sai RÍGIDA e `As_calc`/`As_adot` refletem
o envelope com bielas de Blévot (22.6.3), não a flexão pura — daí a
comparação ter sido feita no campo `As_flexao`, a saída crua da via que a
correção do η_c efetivamente toca.

**Continuidade em f_ck=40 MPa**: maior salto relativo de As entre
39,5→40,0 MPa foi 0,10 %, caindo proporcionalmente com o passo até
39,99→40,01 MPa (0,003 %) — sem descontinuidade em As nem em x/d.

**Suíte completa**: `xvfb-run -a /usr/bin/python3.12 -m pytest -q` →
**655 passed**, rodado nesta validação.

**Defeito MÉDIA/E3 aberto pelo a6** (`sapata.py:719`, ramo `disc<0`):
reproduzido de propósito (C90, h=0,30 m, momento muito acima da
capacidade da seção) — confirmado que é defeito de MENSAGEM
("x/d = 0,000 acima do limite" é autocontraditório), não de CORRETUDE:
`dominio_ok=False`, `res.aprovado=False` e `res.reprovacoes` listam a
falha explicitamente; nenhum número é apresentado como se a seção
resistisse. Não bloqueante.

**Veredito: APROVADO — GATE 3 fechado para V15/REQ-ETA-C-01.** Fórmula
normativa reproduzida do zero e batendo byte a byte em três classes
(uma de cada lado do limiar de 40 MPa mais a faixa crítica 40-50);
inversão de veredito confirmada ponta a ponta via `dimensionar()`;
retrocompatibilidade exata contra exemplo de bibliografia já usado em
rodadas anteriores; continuidade numérica confirmada; suíte verde.
Detalhe completo em `relatorios/revisao_codigo.md`, adendo "GATE 3, V15".

## Adendo 2026-09-05 — GATE 3, `calc_core/estrutural/pilarete/` (backlog
## #13), commits `b994fc6` + `22ce3cf` — **APROVADO**

Portão sobre `calc_core/estrutural/pilarete/` inteiro (§7.4.7.5, 13.2.3,
14.4.1, 15.8.1/15.8.2, 17.2, 17.4, 18.4.2/18.4.3, 21.6). GATE 2 (a6),
rodada 3 de 3: nota 4,75, sem veto. Ruleset v13, hash
`f1b9b5fb72e6d64be37960f3797a826252184d853eb1292d3a3a85ce6ac2675a`.
Detalhe completo em `relatorios/revisao_codigo.md`, mesmo cabeçalho de
data.

```yaml
id: NBR6118-Tab7.2-nota-d-cobrimento-pilarete-cruzamento-entre-planos
fonte: "ABNT NBR 6118:2023, 7.4.7.5 e Tabela 7.2, nota (d), p. 20 — verificação de fórmula/guarda normativa, não exemplo de livro-texto"
hipoteses:
  - "cada plano (h e b) internamente simétrico; d'_h != d'_b ENTRE os planos"
cenario_do_defeito_ALTA_fechado_na_rodada_2:
  - {cobrimento_declarado_mm: 45.0, d_linha_m: 0.043, esperado: "RECUSA (7.4.7.5)", faixa: A}
  - {cobrimento_declarado_mm: 45.0, d_linha_m: 0.043, esperado: "RECUSA (7.4.7.5)", faixa: B, ell: 0.80}
cenario_novo_desta_rodada_d_h_diferente_de_d_b:
  - {d_linha_h_m: 0.043, c_implicito_h_mm: 30.0, d_linha_b_m: 0.058, c_implicito_b_mm: 45.0, esperado: "RECUSA pelo plano de h (o MENOR)"}
tolerancia: "sem tolerância — RecusaForaDeDominio ou não, gatilho exato"
criticidade: ALTA  # o mutante min->max reabriria o defeito ALTA para arranjo assimétrico entre planos
```

**Cenário end-to-end completo** (`elemento.py`, do início ao veredito
final, não a função isolada): pilarete 30×30 cm, C25, CA-50, 4 φ16,
`ell=1,00` m, N_d=1000 kN, M_Sd_x=M_Sd_y=24 kN·m, H_x=40 kN, cobrimento
declarado 45 mm com barras coerentes (d'=58 mm). Pipeline completo
devolve FAIXA A, `elu_normal.atendido=True`, `elu_cortante.atendido=
True`, `V_Rd2=315,0321` kN, `d_util=0,242000` m; o veredito agregado
(`resultado.atendido`) é exatamente `elu_normal.atendido and
elu_cortante.atendido` — sem lógica extra escondida em `elemento.py`.

**O defeito ALTA fechado, reproduzido via `elemento.py` completo** (não
a função isolada, como o a6 tinha feito): c=45 mm declarado + barras a
d'=0,043 m → RECUSA na FAIXA A (mensagem cita 7.4.7.5, 45.00, 30.00,
58.00, INSEGURO) e RECUSA igualmente na FAIXA B (`ell=0,80`, razão
2,667<3,0) — confirma a medição do a6 de que a brecha antiga da FAIXA B
(+5,93% em M_Rd_xx) está coberta pela mesma guarda.

**Guarda §14.4.1, incluindo a janela vazia**: 30×30 com `ell=0,80` →
FAIXA B, `elu_cortante=None`, `elu_normal` roda e aprova normalmente,
razão `0,80/0,30=2,667<3,0`. Seção 20×40 (h_máx/b_mín=2,0≥1,684):
varredura de `ell` entre 0,60 e 2,59 m via pipeline completo — nenhum
valor caiu na janela `lambda<lambda_1 E razão>=3,0` simultaneamente,
confirmando por execução (não só releitura da docstring de
`classificacao.py`) que a janela é vazia para essa seção.

**Invariância por rotação de 90°** — pipeline completo, não a função
isolada: seção 30×40 vs. 40×30 com h↔b, M_Sd_x↔M_Sd_y, H_x↔H_y (uma só
componente de H por vez — domínio de 17.4.2.1 é cortante uniaxial):
mesma FAIXA, mesmo veredito final, `V_Rd2` bit-idêntico
(`rel_tol=1e-9`), mesmo veredito de cortante.

**Retrocompatibilidade do fix de CI** (`22ce3cf`): `git diff b994fc6
22ce3cf --stat` → 1 arquivo (`calc_core/geotecnico/dominio.py`, 1+/1-),
zero interseção com `calc_core/estrutural/pilarete/`. Puramente
cosmético (type hint) para esta feature.

**O teste que faltava (recomendação do a6), escrito e verificado**:
`tests/test_pilarete_elemento_memorial.py::
test_arranjo_assimetrico_ENTRE_PLANOS_e_o_MENOR_dos_dois_que_governa` —
d'_h=0,043 m (c implícito 30 mm, insuficiente) e d'_b=0,058 m (c
implícito 45 mm, no limite, suficiente), cada plano simétrico em si.
Com o código real (`min`): RECUSA citando o plano de h. Com o mutante
M4 aplicado manualmente (`min`→`max` em `geometria.py:358`): o mesmo
cenário SEGUE — o teste falha e mata o mutante. Mutante revertido depois
da verificação; `git diff --stat` mostra que só o arquivo de teste
mudou.

**Suíte completa, rodada nesta validação**: `xvfb-run`-equivalente
(Xvfb manual em `:99`) + `/usr/bin/python3.12 -m pytest tests/ -q` →
**824 passed**, 0 skip, 0 fail (823 pré-existentes + 1 novo). Cobertura
de `calc_core/estrutural/pilarete/`: 99% (1210 stmts, 8 miss),
`geometria.py`/`detalhamento.py` em 100%.

**Lacuna registrada, não bloqueante**: nenhum exemplo de bibliografia
resolve N+Mx+My+cortante para um pilar completo — a confiança desta
validação vem de propriedade (equilíbrio, invariância, envoltória) e do
Bastos só para componentes isolados de cortante. Revisão de engenheiro
habilitado continua exigida antes de qualquer memorial final.

**Veredito: APROVADO — GATE 3 fechado para `calc_core/estrutural/
pilarete/` (backlog #13).** Fórmula/guarda de 7.4.7.5 fechada nas duas
FAIXAS e agora também no eixo entre-planos, confirmado por execução
independente ponta a ponta via `elemento.py`; guarda de 14.4.1
confirmada, inclusive a janela vazia da seção 20×40; invariância por
rotação de 90° confirmada; fix de CI confirmado cosmético; mutante M4
morto pelo novo teste; suíte inteira verde (824/824). Detalhe completo
em `relatorios/revisao_codigo.md`, mesmo cabeçalho de data.

## Adendo 2026-09-05 — GATE 3, FrozenInstanceError em
## `calc_core/geotecnico/dominio.py` (`b994fc6`+`22ce3cf`) — **APROVADO**

Portão sobre a correção do `FrozenInstanceError` em
`ForaDoDominioError`/`NenhumMetodoAplicavelError`, liberada pelo GATE 2
(a6, nota 4,7, sem veto). Detalhe completo em
`relatorios/revisao_codigo.md`, mesmo cabeçalho de data; resumo aqui:

- **End-to-end via UI real**: `NenhumMetodoAplicavelError` (N_SPT=25 em
  argila declarada) propagada por um `contextlib.contextmanager` real
  inserido no caminho de `ui/completo/dialogo_sigma_adm.py::
  DialogoSigmaAdm._calcular_semiempirico`, sob Xvfb — pós-correção, dois
  cards de recusa legíveis, sem crash. Regressão confirmada
  isoladamente contra o commit pai (`b994fc6^`, via `git worktree`):
  mesmo cenário propaga `FrozenInstanceError: cannot assign to field
  '__traceback__'` para fora da UI, não capturado por nenhum `except`
  da função (`FrozenInstanceError` é `AttributeError`, não `ValueError`).
- **Identidade de mensagem/campos**: mesma entrada, pré vs. pós-correção
  — `diff` da mensagem completa e de todos os 8 campos de domínio
  (inclusive `recusas`) é vazio. A correção não mudou nenhum valor.
- **Retrocompatibilidade**: 103 testes pré-existentes (extraídos de
  `b994fc6^` via `git show`, dos três arquivos de teste tocados pelo
  commit da correção) passam sem alteração contra o código corrigido.
- **5 defeitos BAIXA do a6**: `del erro.__traceback__` confirmado ainda
  quebrado (`FrozenInstanceError: cannot delete field`), mas confirmado
  sem NENHUM chamador em `calc_core/` ou `ui/` — ausência de uso, não só
  de teste.
- **Suíte completa**: duas rodadas independentes sob Xvfb, **824
  passed** em ambas. (Achado operacional registrado no adendo de
  `revisao_codigo.md`: 1 falha intermitente encontrada numa rodada era
  bytecode `__pycache__` obsoleto do ambiente de sandbox, não do
  repositório — some após limpar o cache, 6/6 rodadas limpas depois.)

**Veredito: APROVADO — GATE 3 fechado.** Libera release.

---

## Adendo — GATE 3, momentos segundo Bastos no motor amplo (ruleset v19)

## (a7) — **APROVADO**: 3 de 3 casos ALTA e 1 de 1 MÉDIA

Valores impressos lidos nas páginas de `Sapatas.pdf`. Testes em
`tests/test_conformidade_bastos.py` (64 passam). Esforços característicos × 1,4,
por `Sapata.dimensionar` com a geometria do livro. Momentos em kN·m, X / Y.

| Caso (p. impressa) | Prior. | Livro | Método no software | Desvio | Tol. | Adotado | Classe |
|---|---|---|---|---|---|---|---|
| Ex. 1, CEB-70 (33) | ALTA | 360,53 / 389,24 | 360,57 / 389,28 | +0,01 % | 0,02 % (p_d com 4 algarismos) | igual | passa |
| Ex. 3, CEB-70 (50-51) | ALTA | 540,59 / 540,10 | 539,68 / 540,10 | −0,17 % / 0,00 % | 0,2 % (P1, P2 arredondados) | 539,68 / 572,73 | passa; Y pelo piso, +6,0 % |
| Ex. 5, trapézios (63) | ALTA | 451,11 / 345,33 | 451,11 / 345,33 | 0,00 % | 0,01 % (fórmula fechada) | 451,11 / 572,73 | passa; Y pelo piso, +66 % |
| Ex. 4, CEB-70, p uniforme do autor (56) | MÉDIA | 359,61 / 327,86 | 359,61 / 327,86 | 0,00 % | 0,05 % | — | HIPOTESE_DIVERGENTE |

O Ex. 5 por retângulos não está na apostila: 560 / 560 pelas eqs. 1.51 e 1.52.
Cortantes (eqs. 1.56, 1.57, 1.60) e triângulos não são casos de validação.

### Discrepâncias

- **Ex. 3, X — arredondamento na fonte.** (4,02·57,5 + 0,19·76,7)·220 = 54.059
  kN·cm. Sem arredondar P1 = 4,0169 e P2 = 0,1871: 53.968.
- **Ex. 3, Y — piso.** A face do software usa a faixa mais carregada:
  381,8·1,0²/2·3,0 = 572,7. O método dá 540,1.
- **Ex. 4.** O autor usa a média da borda mais carregada de cada metade (454 e
  403 kPa) e inclui K_maj = 1,1 no momento. Software em ELU (N = 1456): CEB-70
  403,36 / 375,09; adotado (face) 445,66 / 497,65. Livro impresso, 503,46 /
  459,01 (adotado −11,5 % / +8,4 %); sem o 1,1, 457,69 / 417,28 (−2,6 % /
  +19,3 %). Tensões: 596,4 / 307,8 / 210,8 kPa contra 591 / 317 / 215 do ábaco
  (+0,9 % / −2,9 % / −2,0 %). As barras são as de A_s,mín nos dois.
- **Ex. 5, Y — ERRO_NA_FONTE (método, não conta), para revisão humana.** O
  trapézio tem 2,0 dos 6,6 m² e recebe N/4. O equilíbrio na face é
  339,4·1,0²/2·3,0 = 509,1 > 345,33. O código não foi ajustado.
- **A_s — HIPOTESE_DIVERGENTE (REQ-BASTOS-07).** O livro usa M/(0,85·d·f_yd);
  o software, o bloco retangular e A_s,mín. Efetiva do software × livro (cm²):
  Ex. 1, 22,09 / 28,23 × 15,01 / 16,20; Ex. 3, 27,00 / 36,82 × 19,50 / 19,49;
  Ex. 5, **20,86** / 28,23 × **22,18** / 16,98. No Ex. 5, X, o software arma 6 %
  menos que o livro (z ≈ 0,96·d contra 0,85·d).
- **Outros deslizes impressos.** p. 56: "c_A = 50,0" onde c_A = 80. p. 64:
  ρ_A = 0,01818 onde é 0,00182. p. 63: φ10 c/8 tem 9,82 cm²/m reais, menos que
  os 10,08 pedidos (a tabela usa 10,00).

### Vereditos do software na geometria do livro (fora do método de momento)

hf = 1,5 m é hipótese desta validação; a apostila não informa a profundidade.

- Ex. 3 e 5: σ_máx = 303 e 302 kPa contra 300 (+1 %), com peso próprio e solo
  calculados; o livro usa K_maj = 1,05 só na área.
- Ex. 5: arranques reprovados (l_b = 60 cm com φ16 e 75 cm com φ20, contra 56
  disponíveis). O livro adota 53 cm, com gancho; o software não desconta gancho.

### Física

- Equilíbrio em 40 casos com excentricidade dupla, por fibras 800 × 800
  independentes: N e momentos fecham; M em S1 difere menos de 0,2 %.
- Simetria X/Y, independência de sinal, linearidade, monotonia (|My|, lado, lado
  do pilar) e limite de carga centrada: 100 casos por método, sem falha.
- "face_pilar": 120 projetos aleatórios, `para_dicionario()` e memorial iguais
  aos do HEAD (0 diferenças). `momentos.py` sem alteração.
- Suíte sem os testes de interface excluídos pelo filtro `test_ui*` e sem
  `test_solo_blocos.py`: 960 passam, 22 pulados.

### Pendente

- a2, BAIXA: o aviso do piso (REQ-BASTOS-05) diz que a face é adotada "para
  respeitar o equilíbrio do balanço". No Ex. 3, Y, o método (540,1) já supera o
  equilíbrio (509,1); o que governa é o critério da faixa mais carregada.
- Humano: erro de método dos trapézios; gancho em arranque comprimido (item da
  norma não conferido aqui).
- Interface e `solo_blocos.py` fora deste portão. Não foi gerado
  `relatorios/conformidade.json`.

---

## Adendo — GATE 3, solo em blocos (`calc_core/sapata_isolada/solo_blocos.py`, ruleset v19)

## (a7) — **APROVADO**: ALTA 100 %; o único caso MÉDIA é divergência de hipótese

Versão `af732ad8` (sha256). Módulo só informativo, sem veredito. Testes em
`tests/test_conformidade_solo_blocos.py` (62 passam). Nenhum BUG encontrado.

| Verificação | Prior. | Resultado |
|---|---|---|
| Newmark no canto, 7 pares (m; n); centro da quadrada em z/B = 0,5; 1; 2 | ALTA | dentro de 0,0001 e 0,001 |
| Faixa como limite, (α + sen α)/π, z/B de 0,25 a 4 | ALTA | 1e-6 |
| Carga triangular, cantos, m = n = 1: 0,0666 e 0,1086 | ALTA | 0,0001 |
| Quadratura de Gauss da carga pontual, 6 casos (até base muito descolada), com alívio | ALTA | 2e-12 kPa; o plano de contato confere com solução própria |
| Equilíbrio em z = 3 e 8 m, até 200·z de cada lado | ALTA | N − q_a·a·b em 1e-7; momentos em 7e-6 |
| Decaimento: σz·z² → 3P/2π | ALTA | 1e-4 em z = 300 m |
| Simetria e limite centrado (150 casos); superposição | ALTA | passa |
| Continuidade em 6e/a = 1 e em z → 0 | ALTA | 0,001 kPa |
| Máximo por camada contra varredura própria, 12 casos | ALTA | no aceite de REQ-BLOCOS-04 |
| w(0;0;0) contra o memorial, projeto completo por `Sapata`, 4 perfis | ALTA | 1e-9 |
| Cintra, Aoki e Albiero (2011), ex. 2, p. 96 | MÉDIA | HIPOTESE_DIVERGENTE |

Os valores de tabela de Newmark e da carga triangular são de livro-texto, citados
de memória e conferidos pela quadratura; não há essas tabelas nos PDFs da raiz.

**Exercício 2.** Sapata 3 × 3 m, 200 kPa, Es = 16 MPa, rocha a 6 m. Livro:
0,86·0,56·200·3000/16000 = 18,1 mm (recalque médio, ν = 0,5); sem o embutimento
μ0, 21,0 mm. Módulo: 26,6 mm na média sob a base (+47 % e +27 %) e 33,4 mm no
centro. A soma Δσz/Es não tem efeito lateral nem embutimento. A média do módulo
fica 3 % abaixo da integração independente da mesma soma (27,4 mm).

### V38 — confirmada nos números, com correção na causa

Centro, carga flexível, semiespaço homogêneo, ν = 0,30, Es = Young. Núcleo /
elástico completo: **0,873; 0,782; 0,665** para L/B = 1; 2; 4. O fator fechado
confere com a Tab. 3.1 (p. 66). Contra a rígida com a tabela do núcleo: 1,20;
1,00; 0,84.

- **A causa é só parar em 2B.** Com ν = 0 (ε = σz/E exato), 2B alcança 0,795;
  0,712; 0,605. Ignorar σx e σy **aumenta** o resultado em 1/(1 − ν²), cerca de
  10 %, e compensa parte. A V38 cita as duas como causas do déficit; a segunda
  tem o sinal contrário. Integrar fundo sem tensões laterais passaria do exato
  (1,08; 1,07; 1,06 até 25B).
- **Depende de ν.** ν = 0: 0,80; 0,71; 0,61. ν = 0,5: 1,06; 0,95; 0,81.
- **A comparação com a rígida depende da tabela.** O núcleo usa I = 0,82 para a
  quadrada rígida; a Tab. 3.1 dá 0,99. Com 0,99, a razão em L/B = 1 é 0,99, não
  1,20.

### V37 — confirmada, com a faixa exata

Uma direção, contra o triângulo de contato integrado à parte. Momento na face do
núcleo menor que o exato, por largura do pilar a_p/a ≈ 0; 0,2; 0,4; 0,8:

| Base comprimida | falta |
|---|---|
| 75 % | 3,6 %; 4,2 %; 4,8 %; 5,8 % |
| 50 % | 12,5 %; 15,9 %; 18,8 %; 23,2 % |

"4 % com 75 %" vale para pilar de a_p/a ≈ 0,2; "até 24 % com metade" só com
pilar muito largo. Com pilar usual e metade comprimida, a falta é de 13 a 19 %.
Lado inseguro. Só o momento foi conferido; as bielas, não.

### Pendente

- a2: corrigir a causa em V38 e informar em V37 a faixa acima (`kb/pendencias.md`
  não foi editado).
- `recalques.py`, fora deste portão: o I rígido da quadrada (0,82) difere do da
  Tab. 3.1 (0,99).

---

## Adendo — GATE 3 da v23, solo em blocos (REQ-BLOCOS-01, 02 e 10)

## (a7) — **APROVADO**: 57 de 57 testes ALTA da v23

`solo_blocos.py` sha256 `4cd79b05`, na árvore, sem commit. Vale para esta versão;
se o a6 reprovar, vale só para o que não mudar. Testes em
`tests/test_conformidade_solo_blocos.py` (119 passam: 62 da v19 e 57 novos).
Referências: integral em y analítica e em x por Gauss (conferida com a
quadratura 2D e com Holl), plano de contato resolvido à parte e fórmulas
fechadas.

| Verificação (ALTA) | Resultado |
|---|---|
| Iguais à v21 (`04d0240`): tensões, afundamentos, quadros, máximos, envoltória e textos | 600 projetos aleatórios, 1.165 campos (521 descolados), 0 diferenças; Meyerhof e argila só mudaram de `avisos` para `notas` |
| Tronco: tensão × área = N − q_a·a·b em 41 profundidades; larguras, cortes e casos de aceite | passa |
| Só alívio, limite de 0,05 kPa, base descolada, recusas e entradas inválidas | passa |
| Bulbo da quadrada contra Newmark; 10 % em cerca de 2B e 20 % em 1,4B | ±0,04 m em B = 2 m |
| Bulbo da corrida contra (α + sen α)/π; 80, 50 e 20 % | ±0,04 m em B = 2 m |
| 16 fundos de aceite (C2 e C3; a quadrada entra na linha do Newmark), por bissecção no oráculo | passa |
| Isóbaras em base descolada, simetria, espelho, escala de comprimento e de força | passa |
| Trechos, descoladas (nome repetido), sem veredito, ELU fora | passa |

Os valores publicados do bulbo (2B e 1,45B na quadrada, 3B na corrida) são de
livro-texto, citados de memória; as fórmulas fechadas os confirmam.

**Isóbaras, busca ampla.** 903 planos, 2.761 curvas, metade dirigida a contato
abaixo de 80 %. Nenhuma falha de tolerância ou de `fundo` e nenhuma curva real
ausente.

| Contato | maior erro (de q_m) | maior desvio onde o erro passa de 2 % |
|---|---|---|
| 100 % | 0,6 % | — |
| 75 a 100 % | 1,1 % | — |
| 50 a 75 % | 3,3 % | 0,017·B |
| < 50 % | 11,5 % | 0,026·B (limite 0,03) |

Tempo por plano (MÉDIA), um processo: mediana 22 ms, p95 31 ms, máximo 39 ms
(limite 60 ms).

### Observação, BAIXA, para o a2

Com `aberta = True` pela **lateral** da malha, `fundo` é o ponto do corte e não a
profundidade do bulbo. Faixa, curva de 10 %, profundidade 4B = 8 m: `fundo` em
(∓4,0; 5,44) m, com o fundo real no eixo a 12,7 m. O ruleset define o campo como
está implementado e a tela não o lê; quem vier a escrever essa profundidade tem
de tratar `aberta`.

### Fora

A linha de aceite do bulbo para C4; tela (`ui/`), memorial, desenho do tronco sobre os blocos, qualidade do código e
mutação (a6). A convenção 2V:1H em si não tem documento no acervo que a comprove.

## Adendo — GATE 3, base que levanta, pilar sem compressão e recalque (ruleset v24 a v26.1)

## (a7) — **APROVADO**: ALTA 55/55, MÉDIA 12/12, BAIXA 1/1

Commit `a357610` (`calc_core` e `ruleset.yaml` iguais aos de `a7e9892`). Testes em
`tests/test_conformidade_base.py` (68). Referências próprias: plano sem tração por
Newton, integrais de Gauss da região comprimida e carga pontual de Boussinesq.
Não há na bibliografia exemplo de terceiros para o que a v24 a v26.1 mudaram; os
números de aceite são os do `ruleset.yaml`, refeitos por essas referências.
`kb/exemplos.yaml` não mudou.

| Verificação | Prior. | Resultado |
|---|---|---|
| REQ-BASE-07: m e V (A, B, C, C', D, D2, E, Z), balanços desiguais, bielas | ALTA | 0,1 % |
| Teto N·c (32, 18 e 77 % de contato), rígida e flexível | ALTA | 0,1 % |
| σ_máx pelo plano sem tração; uma linha só por critério; molas (M_d em Y = 1954,9) | ALTA | passa |
| REQ-BASE-08 (6 casos) e REQ-BASE-09 | ALTA | passa |
| Soma das pressões = N e momentos; m, T e teto contra a integral (1.500 sorteios) | ALTA | 1e-6 |
| Troca de X por Y, sinais de Mx e My, escala das cargas; monotonia em My; continuidade | ALTA | passa |
| Recalque: centro flexível, camadas e rocha, argila abaixo de 2B, tempos, alertas | ALTA | 0,1 a 0,3 % |
| Profundidade z_10, 7 razões L/B; invariância do recalque; lados travados; FS sem valor negativo | MÉDIA | passa |
| Lado travado com as 80 passadas esgotadas | BAIXA | reprova, a favor da segurança |

**Regressão.** Livros: momentos de Bastos (64) e solo em blocos (119) passam.
Suíte sem os testes de interface: 1.570 passam, 22 pulados. Interface: 130
passam, 340 pulados.

**Contra a v23 (`04d0240`).** Base toda comprimida: momento idêntico, T difere em
até 0,0044 %; 60 projetos com carga centrada idênticos (dimensões, M_d, V, σ).
Base levantada, 3.756 valores: o momento novo nunca é menor (até 11,5 vezes).
300 perfis: recalques imediato e de adensamento idênticos; o total nunca é menor.

### Discrepâncias (nenhuma em caso de conformidade)

1. **MÉDIA, interface, anterior a este commit.** A tabela-resumo do memorial sai
   toda "ATENDE" em sapata reprovada só por ser flexível (ex.: 4,00 × 4,00 ×
   0,90 m, pilar 0,40, N 300: falta a linha de rigidez, que a tela tem) e não tem
   linha para a ancoragem dos arranques (a tela também não). A reprovação está no
   texto. O `a357610` cobre as três cargas sem cálculo, não estas duas.
2. **BAIXA, núcleo, anterior.** `ResultadoSapata.aprovado` é True com "Ancoragem
   dos arranques do pilar insuficiente" em `reprovacoes` (ex.: 1,40 × 1,40 × 0,45
   m, φ 25, fck 25, N 300). A tela usa `conferencia.aprovado`, que corrige; a
   planilha (`excel_export.py`, linha 170) usa o do núcleo.
3. **BAIXA, consequência de REQ-BASE-04.** b travado em 1,60 m, pilar 0,40 × 0,30,
   N 900, Mx 200, My 300, σ_adm 200: a v23 aprovava 4,30 m (σ de Meyerhof 239,8);
   o pico real ali é 333 kPa. Hoje a base só cabe com 7,30 m, no núcleo, e as 80
   passadas param em 7,25 m, com a mensagem "200 kPa contra 200 kPa".

### Fora

Punção com a base levantada (pendência 8 de `kb/pendencias.md`: alívio por
N/(a·b)); área comprimida de Meyerhof em duas direções (pendência 6); V38 em sua
forma geral (o recalque usa o centro flexível; não há medição de terceiros);
pilar de borda ou de canto; desenhos e 3D; os 340 testes de interface pulados.

## Adendo — GATE 3, pilarete (`calc_core/estrutural/pilarete/`, ruleset v27.4)

## (a7) — **APROVADO**: 88 de 88, todos tratados como ALTA

Ramo `nucleo-pilar`, commit `d455167`, `ruleset.yaml` 28341256. Testes em
`tests/test_conformidade_pilarete.py`. Referências próprias: fibras com o plano
de deformações dos domínios e expressões de 9.4, 9.5, 17.4, 17.5, 17.7, 18.3 e
18.4 reescritas. Não há no acervo exemplo resolvido de pilarete, de torção com
cortante nem de fendilhamento; para eles a conferência é interna.

| Caso | Testes | Resultado |
|---|---|---|
| Bastos 1.13, cortante modelo I (viga, não pilar) | 1 | V_Rd2 869,4 (fonte 857,5, com 0,35 arredondado) e A_sw, mínima, dentro de 2 % |
| Bastos ex. 1, ancoragem φ 16, C25 | 1 | 42,2 cm (fonte 42) |
| REQ-13: M_Rd 30×30 e 20×40, índice 0,5114 | 1 | passa |
| REQ-18: normal com γf = 1,0 | 6 | passa |
| REQ-29: casos 1 a 4, 6, 8, 11 e 12 (5 e 7 pela suíte própria e pelas referências) | 4 | passa |
| M_Rd uniaxial, 60 seções, C20 a C50, contra fibras | 1 | 0,2 % |
| Todo ATENDIDO dentro da superfície oblíqua de fibras, com e sem torção | 1 | passa |
| M_1d,mín, γn e esbeltez | 1 | passa |
| Cortante, modelos I e II, e espaçamentos de 18.3.3.2 | 4 | 1e-6 |
| Torção (T_Rd2, A_90, A_sl), interação e ramo do estribo | 3 | 1e-6 |
| σ_1 da compressão com torção, por outro equilíbrio de seção | 1 | 1,5 % |
| Ancoragem e emenda, comprimida e tracionada | 40 | passa |
| Fendilhamento | 4 | passa |
| Equilíbrio, giro de 90°, espelho, monotonia na carga, seção e aço, unidades | 8 | passa |
| Escolha: atende do zero, ordem, cobrimento, vão, fibras | 6 | passa |
| Escolha: nada com menos aço atende (varredura própria) | 6 | passa |

Varredura extra, fora do arquivo: 305 pilaretes sorteados, 888 opções conferidas
do zero, com cobrimento, vão e fibras; nenhuma falha.

### Observação, BAIXA, para o a2 (a favor da segurança)

Na segunda tentativa de h_e (h_e = A/u > 2·c1), u_e fica menor que o contorno
das barras, e ΔA_sl = A_sl·Δu/u_e, como o ruleset escreve, retira das barras
até 1,2 vez A_sl (visto 10,6 %). A flexocompressão sai com menos aço que o
necessário retirar.

### Fora

Comparação externa de torção, fendilhamento, flexão oblíqua, majoração de V_c
pela normal, modelo II, emenda e escolha; CA-25 e CA-60; C55 a C90;
pilar `VINCULADO_DOIS_EXTREMOS`; γn só em um caso; posições assimétricas
(recusadas); tela, memorial em PDF e desenhos.


---

# Adendo: GATE 3 do módulo Melhoramento (ruleset v28.2, commit 8d58387)

Objeto: `calc_core/sapata_isolada/melhoramento.py`, REQ-MELHORA-01 a 08.
Testes: `tests/test_conformidade_melhoramento.py`. Com `tests/test_melhoramento.py`:
233 passam em 21 s. A suíte inteira não foi rodada aqui.

## Veredito: APROVADO

Casos ALTA C1 a C21: 21 de 21. Nenhum defeito de cálculo encontrado.

Cada caso foi refeito por caminho próprio (Newton com região comprimida recortada
e integrada; prisma da cunha por quadratura; tombamento por momentos em cada
aresta) e comparado com o ruleset (0,1 kPa) e com o núcleo (1e-6).

| Caso | Assunto | Resultado |
|---|---|---|
| C1, C2, C3 | σ_z nos três planos, centrada, com H, duas direções | passa |
| C4, C5 | troca de eixos; solo no lugar da sapata | passa |
| C6, C17 | espessura mínima, total e acréscimo | passa |
| C7 | folga e volumes | passa |
| C8, C9, C10 | pressão e tombamento com cunha; 1,496 não atende | passa |
| C11, C12 | deslizamento; espelho | passa |
| C13 | a sapata não muda (PDF, Word e Excel: pela suíte do módulo) | passa |
| C14, C15, C16, C18, C19 | vereditos e acréscimo | passa |
| C20, C21 | duas arestas; cunha perpendicular ao giro | passa |

C2, "Brita a 1H:1V: 85,9": vale com o lastro em 1H:2V e só a brita em 1H:1V. Com
as duas camadas em 1H:1V o número é 84,85. O núcleo dá os dois corretamente; o
texto do ruleset pode dizer "só a brita".

## Exemplos do acervo

| Fonte | Caso | Livro | Núcleo (parcela da carga) |
|---|---|---|---|
| Cintra, p. 59 | ex. 6a, B = 3, z = 4 | 0,41 MPa | 0,408 |
| Cintra, p. 60 | ex. 6b | 0,36 MPa | 0,362 |
| Cintra, p. 124 | cap. 4, B = 2, z = 2 | 0,24 MPa | 0,240 |
| Cintra, p. 125 | cap. 4, B = 3, z = 2 | 0,33 MPa | 0,331 |

Conferem só a propagação centrada a 1:2, em solo natural. Páginas 59 e 124 lidas
na imagem nesta rodada; os outros números vêm de `kb/exemplos.yaml` (status
AGUARDA_A2). Não há no acervo exemplo resolvido de camada de melhoramento, de
carga excêntrica propagada em profundidade nem de cunha de solo.

## Física e contorno (passam)

Equilíbrio de N, Mx + Hy·z e My + Hx·z integrado em 150 casos sorteados, com mais
de 20 de base parcialmente comprimida; espelho e giro de 90°; espessura tendendo
a zero devolve o σ_máx da sapata; pico linear na carga (N, M e H juntos) e não
crescente com a espessura quando H = 0; espessura mínima não cresce com σ_adm;
semelhança dimensional; nenhum, um e dois lados; N <= 0; recusas; peso próprio
real; a sapata e o resultado não mudam; nenhum outro módulo importa este; sapata
reprovada continua reprovada.

Com N variando e M fixo o pico pode cair quando N sobe (e > L/4). É propriedade
da base levantada, não defeito.

## Observações, BAIXA (texto, não mudam veredito)

1. Fator 1,496 com a cunha contada aparece como "Tombamento em x: fator 1,50
   contra 1,50" numa falha. A comparação está certa (sem arredondar, como manda
   C10); duas casas escondem o motivo.
2. O aviso "A sapata aceita 1,2·σ_adm na borda; a camada, não." sai também com
   carga centrada (sapata com σ_máx = 150 kPa e camada com σ_adm = 100 kPa), em
   que o 1,2 não tem relação com a reprovação.

## Sem comparação externa

Excentricidade em uma e duas direções, base levantada, H·z, terra em volta, peso
das camadas, ângulos diferentes de 1:2, acréscimo, espessura mínima, folga e
volumes, e toda a cunha (peso, pressão, tombamento, deslizamento). O que há é
conta refeita e equilíbrio: provam a conta, não o modelo. σ_adm, ângulo e cunha
continuam escolhas do engenheiro (V69 a V75 abertas). Tela fora deste gate.
