# Fila humana — decisões que a2-verificador não pode tomar sozinho

Regras extraídas mas com `status: PENDENTE_HUMANO` em `ruleset.yaml`. Não
implementar em `calc_core/` até virarem `APROVADA`.

---

# RODADA 2026-08-27 (ruleset versão 3) — NBR 6118 §22.6

## NBR6118-22.6.2.2a-sapata-alongada — PRIORIDADE ALTA (lado inseguro)

**Trecho literal** (NBR 6118:2023, 22.6.2.2-a, p. 192, lido visualmente a
200 dpi pelo a2-verificador, não pelo texto extraído):

> "trabalho à flexão nas duas direções, admitindo-se que, para cada uma delas,
> a tração na flexão seja uniformemente distribuída na largura correspondente
> da sapata. Essa hipótese não se aplica à compressão na flexão, que se
> concentra mais na região do pilar que se apoia na sapata **e não se aplica
> também ao caso de sapatas muito alongadas em relação à forma do pilar**"

**Pergunta objetiva:**
1. Qual índice e qual limiar caracterizam "sapata muito alongada em relação à
   forma do pilar", para efeito de disparar um aviso?
2. Disparado o gatilho, o software deve apenas AVISAR (sem alterar número
   algum) ou mudar o modelo (largura colaborante, faixas, ou a grelha/MEF que
   já existem no pacote)?
3. A "concentração de flexão junto ao pilar" de 22.6.2.3-a) (sapata FLEXÍVEL)
   deve ser tratada pelo mesmo mecanismo?

**Leitura proposta:** o sujeito de "não se aplica também" é *Essa hipótese* —
a de tração uniformemente distribuída na largura. Em sapata muito alongada a
tração concentra-se na faixa junto ao pilar. Portanto a exceção **não** libera
redução de armadura em direção nenhuma; ela exige tratamento mais refinado.
"Em relação à forma do pilar" indica que o alongamento é relativo ao pilar
(balanços desiguais), não a razão a/b absoluta.

**Impacto se a leitura estiver errada: DO LADO INSEGURO.** Hoje
`momentos.py:207` invoca explicitamente a hipótese de 22.6.2.2-a) e
`22.6.4.1.1` manda distribuir a armadura na largura toda — sem que nada no
código detecte a condição de alongamento. Verificado por execução: com
a = 6,00 m, b = 0,80 m (balanços 2,90 m × 0,30 m, razão 9,7) o motor **não
emite alerta nenhum**. Se a concentração for relevante, a faixa sob o pilar
fica subarmada e o memorial não registra a ressalva.

**Sugestão de gatilho — NÃO NORMATIVA, NÃO APROVADA:** balanços
`c_a = (a-a_p)/2`, `c_b = (b-b_p)/2`, índice `λ = max(c_a,c_b)/min(c_a,c_b)`;
`λ ≥ 2` aviso, `λ ≥ 3` aviso forte. Os números 2 e 3 são palpite de triagem
sem respaldo em texto normativo. Só podem ir para o código depois de decisão
de engenharia registrada, rotulados como decisão de engenharia (jamais
`[rule: ]` de norma) e com o limiar como parâmetro visível e sobrescrivível.

## NBR6118-22.6.4.1.3-remissao-lajes

**Trecho literal** (p. 193, item integral): "Devem ser atendidos os requisitos
relativos às lajes e punção (ver Seções 19 e 20)."

**Pergunta objetiva:** aplicar a sapatas FLEXÍVEIS os mínimos de laje
(Tabela 19.1: `As/s ≥ 0,9 cm²/m` e `ρ_s ≥ 0,5 ρ_min` para a secundária;
20.1: secundária ≥ 20 % da principal, espaçamento ≤ 33 cm, φ ≤ h/8)?

**Obstáculo conhecido:** 20.1 e a Tabela 19.1 pressupõem laje já classificada
como "armada em uma direção" ou "nas duas direções", e a NBR 6118:2023 **não
define esse critério em lugar nenhum** (o ly/lx ≤ 2 é convenção de
bibliografia). Como 22.6.2.2-a/22.6.2.3-a já obrigam as duas direções, a
leitura coerente é que sapata nunca cai na linha "armadas em uma direção" —
mas isso precisa de confirmação humana.

**Impacto:** se devidos e não aplicados, sapata flexível pouco solicitada pode
sair abaixo do mínimo (inseguro em fissuração/ductilidade). Se aplicados a
sapata RÍGIDA, consumo de aço sobe sem amparo e o memorial cita item que não
alcança sapata rígida.

## Defeitos de CITAÇÃO no código — para A5 (não são erro de cálculo)

Os números conferem; o que está errado é o item normativo citado — o que
viola CLAUDE.md regra 3, porque essas strings alimentam o memorial e a tela.

1. **`22.6.3` usado como se fosse "sapata flexível" — 18 ocorrências.**
   `22.6.3` é *Modelo de cálculo*. O item correto para o comportamento/punção
   de sapata flexível é **22.6.2.3-b)**; para o detalhamento, **22.6.4.1.3**.
   Arquivos: `sapata.py` (4), `visual2d.py` (3), `visual3d_momentos.py` (3),
   `visual3d_tensoes.py` (3), `relatorio.py` (2), `rigidez.py` (2),
   `ui/completo/visualizacao.py` (1). Várias são texto exibido ao usuário
   (ex.: `rigidez.py:142`, `relatorio.py:84`).
2. **`22.6.4.1` citado como se autorizasse bielas e tirantes**
   (`bielas.py:6`). `22.6.4.1` é um cabeçalho sem texto próprio
   (*Detalhamento — Sapatas rígidas*). A permissão está no último parágrafo
   de **22.6.3**. Ou seja, 1 e 2 estão exatamente trocados entre si.
3. **`22.6.4.1` citado como definindo a "seção de referência" na face do
   pilar** (`momentos.py:201,205,359`; `sapata.py:595`; `grelha.py:299`).
   Conferido visualmente: 22.6.4.1 não tem texto, e 22.6.4.1.1 prescreve
   distribuir a armadura na largura, de face a face, com gancho nas duas
   extremidades — **não define seção de referência**. A seção de referência na
   face do pilar é prática de engenharia; deve ser rotulada como tal.
4. **`rigidez.py:56` cita "NBR 6122:2019"** — edição inexistente no acervo
   (é **2022**).

## NBR6122-7.6.2-area-comprimida (carga excêntrica) — ATUALIZADO

**Não está mais "não implementado".** `calc_core/sapata_isolada/sapata.py`
(portado do pacote do usuário em 2026-08-26) implementa diagrama
trapezoidal/triangular/área efetiva de Meyerhof para carga excêntrica —
mas isso ainda é `PENDENTE_HUMANO` no ruleset porque NINGUÉM conferiu essas
fórmulas contra o texto literal da 7.6.2 nesta rodada (a auditoria desta
sessão cobriu só materiais/ancoragem/punção/cisalhamento da NBR 6118).

**Achado concreto que precisa de decisão:** a norma exige área comprimida
`>= 2/3 da área total` para solicitações CARACTERÍSTICAS ou `>= 50%` para
solicitações de CÁLCULO — dois limiares, um por método. O código portado tem
um único parâmetro `area_comprimida_minima` (default 2/3) aplicado somente às
combinações ELS (`self.combs_els`); as combinações ELU nunca são checadas
contra o limiar de 50%. Ou seja, a verificação de área comprimida sob carga
de cálculo (ELU) está ausente, não só "usando o valor errado".

**Pergunta objetiva:** confirmar se a intenção é aplicar 2/3 às combinações
ELS-rara (parece ser o caso, dado que a verificação de tensão do solo já é
feita em ELS) e adicionar uma checagem de 50% às combinações ELU, ou se o
código deveria unificar num único critério mais conservador.

**Impacto se não for corrigido:** uma sapata poderia passar no
dimensionamento em planta (ELS) e nunca ser checada quanto à área comprimida
sob a combinação de cálculo mais desfavorável — undertesting silencioso.

## NBR6122-7.6.3-deslizamento (carga horizontal)

**Pergunta objetiva:** o escopo mínimo atual não coleta ângulo de atrito
solo-fundação nem dados de empuxo passivo. Vale a pena estender a entrada
agora ou esperar o primeiro caso de uso real com carga horizontal relevante?

**Trecho literal:** ver `kb/clausulas.jsonl`, item `7.6.3`.

**Leitura proposta:** esperar. Carga horizontal significativa é mais comum em
pilares de borda/canto com vento — cenário que também precisa de A5
(estrutural) e ainda não foi priorizado.

## NBR6122-6.2.1.1.1-fatores-seguranca-tabela1

**Pergunta objetiva:** os valores de γm e FSg extraídos do texto corrido da
Tabela 1 (semiempíricos ≥2,15 / ≥3,00; analíticos 2,15 / 3,00; com prova de
carga 1,40 / 2,00) batem com a tabela renderizada (células mescladas, não
conferidas visualmente)?

**Trecho literal:** ver `kb/clausulas.jsonl`, item `6.2.1.1.1`.

**Leitura proposta:** conferir a tabela na página 28 do PDF visualmente antes
de aprovar. Só é necessário quando o software passar a deduzir σ_adm de
SPT/CPT — o escopo atual recebe σ_adm como entrada direta do engenheiro, então
isto não bloqueia o GATE 1 do escopo mínimo.

## NBR6118-9.4.2.5-lb-necessario — α parcial (2 de 4 casos)

**Trecho literal:** ver `kb/clausulas.jsonl`, item `9.4.2.5` (lido por visão,
p. 37-38).

**O que falta:** a norma dá α=1,0 (sem gancho), 0,7 (com gancho e cobrimento
≥3φ), 0,7 (barra transversal soldada) e 0,5 (os dois juntos). O código só
implementa os dois primeiros (`sapata_isolada/sapata.py::_ancoragem`,
parâmetro booleano `com_gancho`). Os dois casos com barra transversal soldada
não têm como ser selecionados.

**Impacto:** nenhum — ausência é conservadora (nunca usa um α menor que o
correto), só limita a economia de armadura em detalhamentos que usem barra
transversal soldada como reforço de ancoragem. Baixa prioridade.

## Módulos portados ainda não auditados (escopo amplo)

Ver `ruleset.yaml`, seção `escopo_amplo_em_conferencia`, para a lista
completa (geotecnia/Boussinesq, bielas de Blévot, rigidez/grelha de Winkler,
recalques, MEF do solo, exportação PDF/visualização). Nenhum desses módulos
é `APROVADA` — todos passaram no teste de sanidade do próprio pacote e num
caso de ponta a ponta, mas não tiveram fórmula alguma conferida contra o
texto da norma nesta rodada.

---

# RODADA 2026-08-27 (ruleset versão 4) — NBR 6122 §6.2.1 / citações de edição

Origem: dois achados do a6 encaminhados ao a2 para confirmação normativa.
O a5 está PROIBIDO de tocar em qualquer um destes pontos até ler esta seção.

## Questão 1 — item de deslizamento/tombamento: a6 está CERTO na estrutura, e o problema é maior do que ele viu

**Releitura feita pelo a2**, não herdada do a6: texto extraído com pymupdf
(`NBR 06122 - 2022 - Projeto e execução de fundações.pdf`,
sha256 `65fb1d5c60b81066010c08a2e86fdedb3491d0603a7c98a46917d52f29571f53`)
E conferida contra o render a 140 dpi da mesma página. As duas leituras
coincidem caractere a caractere. Páginas impressas 17-18 = PDF p. 29-30
(offset de 12).

**Estrutura real da NBR 6122:2022, seção 6.2.1:**

| item | título literal | PDF p. |
|---|---|---|
| 6.2.1.1 | Segurança de fundação rasa (direta ou superficial) | 29 |
| 6.2.1.1.1 | Segurança na compressão | 29 |
| 6.2.1.1.2 | Coeficientes de ponderação para verificação de tração, deslizamento e tombamento | 29 |
| 6.2.1.1.3 | Fator de segurança global para verificação de flutuação | 30 |
| 6.2.1.2 | **Segurança de fundações profundas** | 30 |
| 6.2.1.2.1 | Resistência determinada por método semiempírico | 30 |
| 6.2.1.2.2 | Resistência determinada por provas de carga estáticas | 31 |

**Respostas às três perguntas:**

1. **Sim** — 6.2.1.2 é "Segurança de fundações profundas". Seu conteúdo é
   inteiramente sobre estacas (Rk, ξ1..ξ4, provas de carga). Citá-lo para
   deslizamento/tombamento de sapata é erro puro. O a6 está certo.
2. **Sim** — 6.2.1.1.2 existe e é o item de fundação rasa para tração,
   deslizamento e tombamento. O a6 está certo.
3. **NÃO.** Aqui o a6 parou cedo. O item 6.2.1.1.2 **não prescreve fator de
   segurança global nenhum.**

**Trecho literal integral de 6.2.1.1.2** (p. impressa 17-18):

> "Coeficientes de ponderação para verificação de tração, deslizamento e
> tombamento — Devem ser adotados os seguintes coeficientes de ponderação:
> γm = 1,2 (minoração) para a parcela favorável do peso; γm = 1,4 (minoração)
> para a resistência do solo; γf = 1,4 (majoração) para o esforço atuante, se
> disponível apenas o seu valor característico; se já fornecido o valor de
> cálculo, nenhum coeficiente de ponderação deve ser aplicado a ele."

É só isso. Não há FS global. Varredura das 120 páginas do PDF por
`deslizamento|tombamento` devolve **4 ocorrências e nenhuma outra**:
6.2.1.1 alínea c) (lista de mecanismos de ELU), o título de 6.2.1.1.2, o corpo
de 6.2.1.1.2, e 7.5.1 (chumbadores em rocha inclinada). Em toda a NBR 6122:2022
**não existe fator de segurança global para deslizamento ou tombamento**.
O único FS global de fundação rasa fora da compressão é 1,1, e é para
**flutuação** (6.2.1.1.3) — item diferente, fenômeno diferente.

### Consequência: a correção "6.2.1.2 → 6.2.1.1.2" NÃO pode ser aplicada sozinha

Trocar o número de item e deixar o resto como está transformaria um erro
visível (item errado) num erro invisível (item certo dando respaldo normativo
aparente a um critério que a norma não contém). Isso é PIOR. O a5 fica
bloqueado nos cinco pontos que citam 6.2.1.2 até haver decisão humana.

### Achado de segurança — LADO INSEGURO, prioridade ALTA

`sapata.py:732-750 (_verificar_estabilidade)` itera sobre `self.combs_els`
(valores **característicos**) e compara contra FS global
(`geotecnia.py:215-216`: `fs_deslizamento = 1.5`, `fs_tombamento = 1.5`).
Isso é a rota de **valores admissíveis** aplicada a uma verificação para a
qual a NBR 6122:2022 só oferece a rota de **valores de cálculo**. É a colisão
de método de segurança descrita em `.claude/agents/a2-verificador.md` §3 —
o erro clássico do setor.

Convertendo 6.2.1.1.2 para FS global equivalente, para comparar maçã com maçã:

| verificação | exigência implícita da norma | código | déficit |
|---|---|---|---|
| deslizamento (leitura estrita: 1,2 · 1,4 · 1,4) | **2,35** | 1,5 | −36 % |
| deslizamento (leitura branda: 1,4 · 1,4) | **1,96** | 1,5 | −23 % |
| tombamento (1,2 · 1,4) | **1,68** | 1,5 | −11 % |

Em **todas** as leituras possíveis o código é menos conservador que a norma.
Checagem dimensional feita com `pint`: as duas razões fecham adimensionais
(`kN/kN` e `kN·m/kN·m`) — a análise dimensional **não** acusa este defeito,
porque ele é de método e de valor, não de transcrição. Registrado aqui
justamente por isso.

Defeito irmão, mesma família, em `acoes.py:138-140`: a combinação para
tombamento/deslizamento minora o permanente estabilizante com `gamma_g = 1,0`.
A norma manda `γm = 1,2` (minoração) sobre a parcela favorável do peso.
`1,0` não é minoração nenhuma.

**Pergunta objetiva para o engenheiro (2 itens, ambos bloqueantes):**

1. "γm = 1,4 (minoração) para a resistência do solo" incide sobre tanδ e c'
   **além** da minoração de 1,2 já aplicada ao peso favorável (FS equivalente
   2,35), ou as duas são alternativas conforme a parcela (FS equivalente
   1,96)? Muda o resultado em 20 %.
2. O software migra a verificação de estabilidade para o método de valores de
   cálculo (combinações ELU + coeficientes parciais de 6.2.1.1.2), ou mantém
   uma rota de valores admissíveis com FS fixado pelo projetista? Se mantiver,
   o FS **não pode** ostentar `[rule:]` de NBR 6122 — tem de ser rotulado como
   decisão de engenharia, porque a norma não o fornece.

**Impacto se a leitura estiver errada:** se eu estiver errado e existir em
algum lugar um FS global de 1,5 para estas verificações, o custo é ter
enrijecido o critério sem necessidade (sapatas maiores, obra mais cara).
Se eu estiver certo e nada for feito, o motor aprova sapatas com folga ao
deslizamento até 36 % abaixo da exigida pela norma, e o memorial cita um item
de fundação profunda como respaldo. O segundo risco é assimetricamente pior.

**Registrado no ruleset:** regra nova
`NBR6122-6.2.1.1.2-tracao-deslizamento-tombamento`, `metodo: calculo`,
`status: PENDENTE_HUMANO`.

---

### ATUALIZAÇÃO 2026-08-27 (ruleset versão 5) — a pergunta acima cai de duas para uma

Entrou no dossiê uma **fonte secundária não normativa**: BASTOS, P.S.,
*Sapatas de Fundação*, UNESP Bauru/SP, Out/2023, 119 p. (`Sapatas.pdf`).
Extração do a1 em `kb/clausulas.jsonl` (8 registros `BASTOS-*`) e
`kb/formulas.yaml` (3 fórmulas). Auditada e **aceita sem correção de
conteúdo** pelo a2, com releitura visual própria das equações a 500 dpi e
repetição da busca negativa nas 119 páginas.

**Trecho literal da nova fonte** (p. impressa 74, PDF 78; e p. 75, PDF 79):

> "O peso do solo sobre a sapata pode também ser considerado no M<sub>estab</sub>.
> O coeficiente de segurança deve ser ≥ 1,5:
> γ<sub>tomb</sub> = M<sub>estab</sub> / M<sub>tomb</sub> ≥ 1,5   (1.72)"
>
> "γ<sub>esc</sub> = F<sub>estab</sub> / F<sub>H</sub> ≥ 1,5   (1.75)"

**Leitura proposta pelo a2:** a apostila **não resolve** a pendência; ela
melhora a documentação e permite estreitar a pergunta. Ela prova que FS = 1,5
é prática de ensino e de mercado — e, pela busca negativa, prova também que
esse valor **não tem âncora normativa**: a string "6.2.1" não ocorre uma única
vez em todo o documento, e a expressão "coeficiente de segurança" ocorre uma
única vez, exatamente no parágrafo do 1,5, sem remissão a norma. Uma fonte que
cita a NBR 6122 com precisão em dezesseis itens e **não a cita** justamente ao
dar o 1,5 é evidência a favor do rótulo "prática consagrada" e evidência
adicional contra o rótulo "requisito normativo".

**Correção da própria leitura anterior do a2 (v4), feita nesta rodada.** A v4
registrou que "§7.1 permite as duas rotas". Isso é largo demais. Texto literal
de §7.1 (PDF p. 33): *"A grandeza fundamental para o projeto de fundações
rasas é a **tensão** admissível, se o projeto for feito considerando fator de
segurança global e valores característicos, ou a **tensão** resistente de
cálculo, quando for feito considerando coeficientes de ponderação e valores de
cálculo."* A escolha de rota é sobre a **tensão** — a verificação de
compressão. Não é licença geral de método. A norma distribui a rota item a
item, e a distribuição é deliberada:

| item | assunto | rotas oferecidas |
|---|---|---|
| 6.2.1.1.1 | Segurança na **compressão** | as duas, com Tabela 1 |
| 6.2.1.1.2 | tração, **deslizamento**, **tombamento** | **só** coeficientes parciais |
| 6.2.1.1.3 | flutuação | **só** FS global (1,1) |

Que 6.2.1.1.3 ofereça exclusivamente FS global mostra que a ABNT sabe
prescrever essa rota quando quer. A omissão em 6.2.1.1.2 não é lacuna de
redação. **Portanto "escolher a rota de valores admissíveis" não é opção livre
nesta verificação** — e o rótulo "prática consagrada" descreve com honestidade
o que o software faria: um afastamento documentado do único item aplicável,
não um enquadramento nele.

**O que o a2 decidiu sozinho** (documental, sem efeito sobre número algum):

1. FS = 1,5 fica rotulado **PRÁTICA CONSAGRADA, SEM RESPALDO NORMATIVO**, com
   a apostila como evidência de prática. Não vira `[rule:]` de norma nunca.
2. A eq. 1.74 da apostila (atrito + coesão) fica **REJEITADA** por
   inconsistência dimensional: `pint` acusa `DimensionalityError` ao somar
   `(N+P)·tg(2/3φ)` [kN] com `A·(2/3 c)` [m·kPa = kN/m], porque a própria
   fonte define `A` como "dimensão da base", um comprimento. Sem efeito
   prático — o código usa `coesao * a * b`, coesão × **área**, que é a forma
   correta —, mas fica marcada para ninguém a citar depois como auditada.
3. Proibido grafar a constante como **γ** em código, tela ou memorial. A
   apostila usa γ para FS global e a NBR usa γm/γf para coeficientes parciais;
   é a colisão de método de segurança já na notação. Usar `FSg_deslizamento` /
   `FSg_tombamento`.

**O que continua sendo do engenheiro — pergunta objetiva única:**

> O software mantém a rota de valores admissíveis para deslizamento e
> tombamento, com FS = 1,5 rotulado como prática consagrada não normativa, ou
> migra para o método de valores de cálculo de §6.2.1.1.2 (combinações ELU +
> coeficientes parciais γm = 1,2 / γm = 1,4 / γf = 1,4)?

A pergunta anterior sobre os γm se somarem (2,35) ou serem alternativos (1,96)
fica **condicional e dormente**: só volta a ser bloqueante se a resposta for
"migrar". Se a resposta for "manter", ela não tem efeito sobre o código.

**Impacto se a leitura estiver errada.** Se o a2 estiver errado ao restringir
§7.1 à tensão, e a rota de valores admissíveis for de fato franqueada a
deslizamento e tombamento, então o par 1,5/1,5 é legítimo e o custo do rótulo
é apenas reputacional: um memorial que se declara mais afastado da norma do
que realmente está — projetista lê o aviso, discute, e no limite dimensiona
sapata maior que o necessário. Se o a2 estiver certo e a resposta humana for
"manter 1,5" sem que quem responde tenha visto os números, o motor libera
sapatas com folga ao deslizamento **de 11 % a 36 % abaixo** do equivalente
normativo, com o aval implícito de um software auditado. O segundo risco é
assimetricamente pior, e é por isso que a pergunta vai com os três números
(1,68 / 1,96 / 2,35) colados a ela.

**Discrepância de edição — registro, não tarefa.** Apostila cita 2021 (3×,
e "2022" não aparece em nenhuma de suas 119 páginas); código cita 2019; acervo
tem 2022. Os três trechos que a apostila cita literalmente batem palavra por
palavra com a edição 2022, e os 16 itens que ela cita têm a mesma numeração —
compatível com erro de grafia de ano, **não prova** disso, e em nada prova que
o item de deslizamento/tombamento tenha redação igual em 2021. Não há
exemplar de 2021 nem de 2019 no acervo. Fica registrado sem investigação
adicional. Efeito operacional único: a fonte deste projeto é a **NBR
6122:2022**, e toda citação no código deve dizer 2022.

**Achado colateral, pendência separada** — a mesma apostila traz um *segundo*
critério de tombamento, por área comprimida (eqs. 1.48/1.49, p. impressa 46),
esse sim com interlocução direta com §7.6.2. Não foi usado para justificar
nada nesta pendência. Registrado em `ruleset.yaml`, regra
`NBR6122-7.6.2-area-comprimida`, campo `achado_colateral_v5`. Resumo: o
critério `(e_A/A)² + (e_B/B)² ≤ 1/9` equivale a 50 % de área comprimida
(conferido pelo a2 no limite uniaxial), que é o patamar de §7.6.2 para
solicitações **de cálculo**; o código usa 2/3 sobre combinações
características, que é o patamar correto para essa rota. **Nada a corrigir** —
e serve de guarda contra trocar 2/3 por 1/9 numa "otimização" futura, o que
seria migrar de patamar sem migrar de combinação.

### Achado colateral encontrado pelo a2 nesta releitura (não veio do a6)

`geotecnia.py:217` define `coef_sigma_max_excentrico = 1.2` e `sapata.py:359`
faz `limite = self.solo.sigma_adm * 1.2` **sempre** que a seção fica
parcialmente comprimida (k > 1), sem condição alguma. Não existe na
NBR 6122:2022 majoração de 20 % da tensão admissível por excentricidade.
A única majoração de tensão admissível da norma é a de **vento**:

> §6.3.2: "...nas quais o vento é a ação variável principal, os valores de
> tensão admissível de sapatas e tubulões [...] podem ser majorados em até
> 15 %. Quando esta majoração for utilizada, o fator de segurança global não
> pode ser inferior a 1,6." (30 % em galpões industriais, torres de linhas de
> transmissão, reservatórios elevados, silos graneleiros, torres eólicas,
> torres de telecomunicações e tanques de produtos químicos.)
> §6.3.3 (valores de cálculo): até 10 %.

Ou seja: a constante 1,2 (a) excede o teto geral de 15 %, (b) ignora a
condição de vento ser ação variável principal, (c) ignora a exigência
FSg ≥ 1,6. É uma guarda condicional virada constante — exatamente o defeito
que `a2-verificador.md` §3 manda proibir. `PENDENTE_HUMANO`, a5 não mexe.

## Questão 2 — lista de ação para o a5: ocorrências de "NBR 6122:2019"

Contagem própria do a2 (`grep -rn "6122:2019" calc_core/ ui/`):
**13 ocorrências em arquivos-fonte**. O a6 está certo no total, o a5 estava
errado (12). Os `.pyc` em `__pycache__/` também casam com o grep mas são
artefatos de build — **não editar**, regeneram sozinhos.

A edição 2019 não existe no acervo deste repositório. O acervo tem
NBR 6122:**2022**. Toda ocorrência do ano deve virar 2022. O que não é
automático é o **item citado junto** — a numeração pode ter mudado entre
edições e a edição 2019 não está disponível para comparação. O que dá para
fazer, e foi feito, é conferir se o item citado existe e diz o que a string
afirma **na edição 2022**.

| # | arquivo:linha | ação |
|---|---|---|
| 1 | `calc_core/sapata_isolada/__init__.py:5` | **trocar ano** |
| 2 | `calc_core/sapata_isolada/recalques.py:14` | **trocar ano** + ver nota A |
| 3 | `calc_core/sapata_isolada/pranchas.py:67` | **trocar ano** (carimbo da prancha) |
| 4 | `calc_core/sapata_isolada/sapata.py:5` | **trocar ano** |
| 5 | `calc_core/sapata_isolada/relatorio.py:33` | **trocar ano** (cabeçalho do memorial) |
| 6 | `calc_core/sapata_isolada/acoes.py:133` | **trocar ano** + ver nota B |
| 7 | `calc_core/sapata_isolada/geotecnia.py:7` | **trocar ano** |
| 8 | `calc_core/sapata_isolada/geotecnia.py:202` | **trocar ano** |
| 9 | `calc_core/sapata_isolada/geotecnia.py:236` | **trocar ano** |
| 10 | `ui/completo/resultado.py:21` | **trocar ano** (itens conferidos, ver nota C) |
| 11 | `ui/completo/resultado.py:22` | **REVISAR ITEM PRIMEIRO — BLOQUEADO** (Questão 1) |
| 12 | `ui/completo/resultado.py:27` | **trocar ano** + ver nota A |
| 13 | `ui/completo/app.py:38` | **trocar ano** (subtítulo da janela) |

Conferência dos itens citados junto ao ano, contra a edição 2022:

- **Nota C — `resultado.py:21`, "§7.1/§7.6.1 — tensão admissível na base":
  CORRETO na 2022, troca de ano é segura.** §7.1 "Generalidades" (PDF p. 33,
  p. impressa 21) abre com "A grandeza fundamental para o projeto de fundações
  rasas é a tensão admissível, se o projeto for feito considerando fator de
  segurança global e valores característicos, ou a tensão resistente de
  cálculo, quando for feito considerando coeficientes de ponderação e valores
  de cálculo." §7.6.1 "Cargas centradas" (PDF p. 35) confere e já é regra
  `APROVADA` no ruleset (`NBR6122-7.6.1-area-carga-centrada`).
- **Nota A — `recalques.py:14` e `resultado.py:27`, "§6.2/§7 — deslocamentos e
  sua verificação": ano pode ser trocado; item é impreciso, não falso.**
  Na 2022, §6.2 é "Estados limites" (não "deslocamentos"); quem trata de
  deslocamento é §6.2.2 (ELS, `Ek ≤ C`) e §6.2.2.2 ("Valores limites dos
  deslocamentos das fundações"). §7 inteiro é "Fundação rasa"; o item que
  amarra tensão ao ELS é §7.4, que remete explicitamente a 6.2.2. Sugestão
  **não bloqueante** para o a5 aplicar junto: `§6.2.2.2/§7.4`. Se preferir
  não mexer no item agora, trocar só o ano é aceitável — a citação atual é
  ancestral verdadeiro, apenas grosso.
- **Nota B — `acoes.py:133`, "prática consagrada e NBR 6122:2019, item 6.2":
  ano pode ser trocado; NÃO promover a citação.** §6.2.2.1 exige `Ek ≤ C` com
  ações e parâmetros **característicos**, o que sustenta usar combinação de
  serviço para verificar a tensão do solo. Mas a norma **não** prescreve a
  combinação "ELS rara" especificamente. A docstring já rotula como "prática
  consagrada" e esse rótulo tem de **permanecer**. Refinar para §6.2.2.1 é
  opcional; o que não pode é a linha passar a sugerir que a escolha da
  combinação é texto normativo.

### Correção adicional que o a6 não listou: `6.2.1.2` aparece em CINCO lugares, não quatro

O a6 listou quatro e usou números de linha desatualizados (`sapata.py:712`,
depois dos commits do a5 é `sapata.py:732`). Lista correta e verificada
(`grep -rn "6\.2\.1\.2" calc_core/ ui/ --include=*.py`) — **todos BLOQUEADOS**
até a decisão da Questão 1:

| arquivo:linha | trecho |
|---|---|
| `calc_core/sapata_isolada/sapata.py:732` | `#  Estabilidade global (NBR 6122, item 6.2.1.2)` |
| `calc_core/sapata_isolada/relatorio.py:129` | `_sec("4. ESTABILIDADE (NBR 6122, 6.2.1.2)")` |
| `calc_core/sapata_isolada/acoes.py:140` | `... peso próprio é estabilizante (NBR 6122, item 6.2.1.2).` |
| `calc_core/sapata_isolada/geotecnia.py:215` | `fs_deslizamento: float = 1.5  # NBR 6122, 6.2.1.2` ← **omitido pelo a6** |
| `ui/completo/resultado.py:22` | `ITEM_ESTABILIDADE = "NBR 6122:2019 §6.2.1.2 — ..."` |

`geotecnia.py:215` é justamente a linha onde a citação errada e o valor sem
respaldo normativo estão na mesma linha — a mais importante das cinco, e a que
escapou das duas revisões anteriores.

### Sobre a inconsistência 2019/2022 apontada pelo a6

Procede: `rigidez.py:56` já foi corrigido para 2022 pelo a5 e as outras 13
ficaram em 2019. A correção do a5 estava **certa em mérito** (2019 não existe
no acervo), só ficou incompleta. Não reverter `rigidez.py:56`; completar as
outras 12 liberadas acima. A ocorrência 11 permanece em 2019 até a decisão
humana — e isso é intencional e preferível: uma citação visivelmente errada
é mais segura que uma citação errada disfarçada de certa.

---

## Rodada 2026-08-27 (b) — Espraiamento 2V:1H entre camadas de solo

**Pedido:** visualização de corte mostrando espraiamento de tensões entre camadas.
Gatilho: `calc_core/sapata_isolada/geotecnia.py:191`, função órfã
`acrescimo_tensao_2v1h(q, a, b, z)`.

**Resultado da busca: NEGATIVO em todo o acervo.** Registros novos em
`kb/clausulas.jsonl`: `NBR6122-espraiamento-2v1h-nada` e
`BASTOS-espraiamento-2v1h-nada` (buscas negativas), mais cinco registros
positivos de contexto (`NBR6122-1-escopo-melhoramento-solo-excluido`,
`NBR6122-7.3.1-camadas-influenciadas`, `NBR6122-7.3.2-metodos-teoricos-dominio`,
`NBR6122-7.7.4-cotas-diferentes-angulo-alfa`, `NBR6122-7.8.2-bloco-angulo-beta`,
`NBR6122-8.3-efeito-grupo-sapata-hipotetica`) e
`BASTOS-1.5-distribuicao-tensoes-na-base`.

### O que o a2 precisa decidir (não decidido aqui)

1. **Rótulo da fórmula.** Não há item normativo citável. Diferença relevante em
   relação ao FS = 1,5 e a Winkler/Hetényi: para aqueles existia ao menos uma
   fonte secundária no acervo (apostila do Bastos, eq. 1.72/1.75). Para o 2V:1H
   **não há fonte alguma no repositório** — nem normativa nem secundária. Se o
   rótulo for `PRÁTICA CONSAGRADA`, ele se apoiará em conhecimento geral de
   Mecânica dos Solos sem documento de respaldo neste acervo. Isso é um degrau
   abaixo dos casos já rotulados.
2. **`kb/formulas.yaml` não recebeu entrada para o 2V:1H**, deliberadamente:
   um registro exige norma + item + página + hash, e não existe fonte para
   nenhum dos quatro. Registrar a fórmula a partir do código-fonte seria
   inverter o sentido do pipeline (o código passaria a ser a fonte da regra).
3. **Cobertura no ruleset.** `escopo_amplo_em_conferencia > sapata_isolada.geotecnia`
   está `PENDENTE_HUMANO` e cobre "propagação de Boussinesq/Newmark" — a função
   2V:1H está no módulo listado, mas **não** na enumeração do que o item cobre.
   Zona cinzenta a resolver explicitamente.
4. **Boussinesq também não tem respaldo na NBR 6122** (0 ocorrências). O bulbo
   já desenhado por `PerfilCortes._bulbo` e o 2V:1H estão no mesmo patamar
   normativo: nenhum. A diferença é de consagração bibliográfica, não de estatuto.

### Armadilhas de citação a evitar no memorial

- §7.7.4 (α ≥ 60°/45°/30°) **não** é ângulo de espraiamento: é proteção
  geométrica entre fundações vizinhas em cotas diferentes, medido com a
  **vertical**, e cresce para solo **pior** — comportamento oposto ao de um
  ângulo de difusão de tensão (2V:1H ≙ 26,57° com a vertical, fixo).
- §7.8.2 (β ≥ 60°) é geometria do **bloco de concreto**, não do solo.
- §8.3 (sapata hipotética a f/3) é **fundação profunda** e mantém o **contorno
  do grupo sem alargamento** com a profundidade.
- §1 Escopo **exclui** "melhoramento do solo" — camada de reforço/lastro de
  rachão sobre solo mole está fora do escopo da Norma **por declaração**, não
  por omissão. É o argumento mais forte contra qualquer `[rule: ]` de NBR 6122
  numa futura implementação.

---

## Rodada 2026-08-27 (c) — a2-verificador: decisão sobre propagação de tensão

Fecha o levantamento da rodada (b). Registros criados em `ruleset.yaml`
(versão 6, seção nova `praticas_consagradas`):

| id | status |
|---|---|
| `PC-BOUSSINESQ-NEWMARK-canto-retangulo` | `APROVADA` |
| `PC-ESPRAIAMENTO-2V1H` | `APROVADA_COM_USO_RESTRITO` |

Ambas com `respaldo_normativo: NENHUM` e `natureza: PRATICA_CONSAGRADA`. Citação
em código é `[pratica: <id>]`, **nunca** `[rule: <id>]`.

### O que NÃO foi aprovado e continua exigindo decisão humana

**Pendência C1 — o ramo 2V:1H de `recalques.py:263-266` alimentando recalque.**

*Pergunta objetiva:* o parâmetro `usar_boussinesq` de `RecalqueCalculador` deve
ser removido (mantendo só Boussinesq), ou mantido como opção do projetista com
aviso de que subestima o recalque?

*Trecho literal (código, `calc_core/sapata_isolada/recalques.py:262-266`):*

```python
def _delta_sigma(self, z_abaixo_base: float) -> float:
    if self.usar_boussinesq:
        return acrescimo_tensao_centro(self.q_liquido, self.a, self.b, z_abaixo_base)
    return self.q_liquido * (self.a * self.b) / \
        ((self.a + z_abaixo_base) * (self.b + z_abaixo_base))
```

*Leitura proposta pelo a2:* remover o ramo. Não é uma alternativa equivalente.
Integrando `dsigma·dz` de 0 a 2B — proxy direto do recalque em meio homogêneo —
o 2V:1H entrega **0,748** do valor de Boussinesq, fator praticamente invariante
com a geometria (0,748 para 2x2, 2x4, 1,2x1,2 e 4x4 m; 0,797 se integrado até
4B). Recalque ~25 % menor, **do lado inseguro**, sistemático. O default hoje é
`True` e nenhum chamador passa `False`, então o ramo é inalcançável na prática —
não há urgência, mas há uma armadilha carregada.

*Impacto se a leitura estiver errada:* se houver razão de projeto para preferir
o 2V:1H em recalque (não conhecida pelo a2), remover o ramo tira uma opção
legítima. Custo baixo e reversível. O impacto do erro oposto — expor o seletor e
alguém usá-lo — é recalque 25 % menor num memorial assinado.

*Enquanto não houver decisão:* `REQ-PROP-05` proíbe expor o seletor, ligá-lo por
default ou usá-lo em memorial.

**Pendência C2 — espraiamento com ângulo variável por camada / lastro de rachão.**

*Pergunta objetiva:* o software deve algum dia oferecer espraiamento com ângulo
diferente por camada (o caso da imagem de referência 1: lastro de rachão sobre
solo mole)?

*Leitura proposta pelo a2:* **não**, e por dois motivos independentes — cada um
bastaria. (i) A NBR 6122:2022 §1 (Escopo) exclui "melhoramento do solo" por
declaração, não por omissão: não existe item da norma para citar. (ii) Mais
decisivo, é erro de modelo: o benefício de um lastro vem justamente do contraste
de rigidez, e um método de ângulo constante não enxerga contraste de rigidez —
não pode quantificar o efeito que o lastro existe para produzir. Adotar ângulos
diferentes por camada também descaracteriza a fórmula aprovada: a área alargada
deixa de ser `(a+z)(b+z)` e a verificação de equilíbrio vertical feita nesta
rodada não vale mais.

*Impacto se a leitura estiver errada:* nenhum sobre o código atual (nada disso
está implementado). O risco é de expectativa: se a funcionalidade for prometida
na UI, o memorial insinuará cobertura normativa que a norma explicitamente não
dá. `REQ-UI-03` proíbe nomear ou insinuar a funcionalidade.

**Pendência C3 — verificação de camada subjacente.**

*Pergunta objetiva:* o software pode comparar `dsigma_z(z) + sigma'_v0(z)` com o
`sigma_adm` de uma camada mais profunda e emitir PASSA/NÃO PASSA?

*Leitura proposta pelo a2:* não sem decisão de engenharia registrada. A NBR
6122:2022 não prescreve o procedimento, e transformar um valor informativo em
critério de aceitação é exatamente o que separa o que o a2 pode aprovar sozinho
do que não pode. `REQ-PROP-03` mantém os valores como informativos.

*Impacto se a leitura estiver errada:* se a verificação for devida e não for
feita, uma camada mole profunda passa despercebida — lado inseguro. É a
pendência mais relevante das três em consequência de projeto, e a que mais
merece a atenção do engenheiro.

---

## Rodada 2026-08-28 (ruleset versão 8) — lacuna de memorial do croqui de espraiamento

Registro de escopo, não de norma. A v8 do ruleset é editorial (três textos
realinhados a decisões de implementação já verificadas pelo a6 na rodada 2 do
GATE 2); dois dos três ajustes não deixam pendência. Este deixa.

**Pendência D1 — a feature de espraiamento não chega ao memorial PDF.**

*Pergunta objetiva:* a integração do croqui de espraiamento ao memorial
(`calc_core/sapata_isolada/pranchas.py`) fica para rodada posterior, ou é
condição para liberar a feature ao usuário final?

*Trecho literal da fonte (relatorio do a6, rodada 2, defeito BAIXA/E4,
`pranchas.py:496`):* "Reincidente da rodada 1, item 13, não endereçado:
pranchas.py não foi tocado por nenhum dos 4 commits. O espraiamento por camada,
o rótulo de método e os dois avisos permanentes existem só na tela. Nenhum
número errado é emitido — a feature simplesmente não chega ao PDF — mas a
metade 'repetido no memorial' de REQ-UI-01 continua em aberto e
fonte_espraiamento continua sendo estado exclusivamente de UI, que é o que
REQ-PROP-04 nomeia. (...) Hoje o requisito está parcialmente aberto sem nenhum
registro de que isso é deliberado."

*Leitura proposta pelo a2:* **fica para rodada posterior, como pendência aberta
com gatilho, e não é bloqueante para este GATE 2.** Confirmado por
`git log 8e46372..HEAD --name-only` que `pranchas.py` não aparece em nenhum dos
quatro commits (72b9987, 783b3c3, 3f92b39, 9ecebd2). A lacuna é de OMISSÃO, não
de erro: nada desta feature chega ao PDF, logo nenhum número errado é emitido, e
REQ-PROP-04 fica satisfeito por vacuidade — não há número desacompanhado de
método porque não há número. Prazo em calendário não é cobrável por este
pipeline; gatilho é. Registrado em `ruleset.yaml` v8 em
`REQ-UI-01 > nota_de_escopo_v8` e `REQ-PROP-04 > nota_de_escopo_v8`, com três
gatilhos que tornam a integração bloqueante: (i) release ao usuário final com o
memorial apresentado como completo para esta feature; (ii) `pranchas.py` passar
a emitir qualquer valor de propagação; (iii) o A7 rodar sobre esta feature com
caso que confira o PDF.

*Impacto se a leitura estiver errada:* se a integração for devida agora e for
adiada, o engenheiro que assina a ART recebe um memorial que **silencia** sobre
uma análise que viu na tela — pior, sobre a única análise da feature que a NBR
6122:2022 não prescreve. Ele pode concluir que o espraiamento foi considerado no
documento assinado quando não foi. O risco é de expectativa e de rastreabilidade,
não de número errado; nenhum valor incorreto é emitido em nenhuma hipótese.
Se, ao contrário, a integração for feita sem os rótulos junto (o gatilho (ii)),
o risco inverte de sinal e passa a ser violação direta de REQ-PROP-04 — método
não rastreável em documento assinado, com diferença medida de até 37 % entre os
dois métodos para a mesma camada.

---

# RODADA 2026-08-31 (ruleset versão 9) — sigma_adm a partir de SPT e majoração por vento

Sete pendências (V1 a V7) da auditoria das duas extrações do a1
("2026-08-29 sigma_adm-SPT + majoracao por vento" e "2026-08-31
Cintra/Aoki/Albiero"). Nenhuma é bloqueante para o que a v9 aprovou: todas
foram desenhadas para que o software funcione sem elas, no lado conservador,
até que um engenheiro decida. O que cada uma destrava é ALCANCE, não correção.

**Contexto que vale para as sete.** A fonte Cintra/Aoki/Albiero (2011) foi
ACEITA formalmente pelo a2 como `SECUNDARIA_NAO_NORMATIVA`, com o mesmo
estatuto já dado à apostila do Bastos na v5: evidência de FORMULAÇÃO, nunca
fonte de obrigatoriedade. A referência primária (TEIXEIRA, A.H., SEFE III,
1996) continua AUSENTE do acervo, e assim também Vesic (1975), Terzaghi (1943),
Skempton (1951), De Beer (1967), a ABNT NBR 6484 e a ABNT NBR 6502. Nada disso
foi suprido de memória.

---

## V1 — Como se afere o piso FSg >= 1,6 da NBR 6122 §6.3.2 — PRIORIDADE BAIXA

*Pergunta objetiva:* quando a tensão admissível é majorada por vento, o "fator
de segurança global não pode ser inferior a 1,6" incide sobre o FSg EFETIVO
depois da majoração (FSg/(1+k_v)) ou sobre o FSg de entrada?

*Trecho literal da fonte* (NBR 6122:2022, §6.3.2, p. impressa 21 / PDF 33,
conferido pelo a2 na camada de texto e em render a 300 dpi):

> "os valores de tensão admissível de sapatas e tubulões e as cargas
> admissíveis em estacas podem ser majorados em até 15 %. Quando esta majoração
> for utilizada, o fator de segurança global não pode ser inferior a 1,6. Caso
> a majoração não seja utilizada, podem ser aplicados todos os requisitos desta
> Norma relativos ao valor do fator de segurança global."

*Leitura proposta pelo a2 (ADOTADA na v9):* incide sobre o **FSg efetivo**,
FSg/(1+k_v) >= 1,6. Fundamentos: (i) majorar sigma_adm em 15 % é, por
identidade, dividir sigma_rup por FSg/1,15 — o fator de segurança global que
existe depois da majoração É FSg/1,15, e não há terceira grandeza a que o 1,6
possa se referir; (ii) a terceira frase do item só tem sentido por contraste —
ela diz que, majorando, nem todos os requisitos de FSg da Tabela 1 seguem
valendo tal e qual, e no lugar deles entra o piso de 1,6.

*Correção de um erro do a1, que é o que fecha a decisão:* o a1 registrou que
sob esta leitura "com FSg = 3,00 e 15 %, dá 2,61 >= 1,6, e a condição nunca
ativa", e concluiu daí que a leitura tornaria a frase inútil. A conclusão é
falsa: o a1 testou só FSg = 3,00, e a Tabela 1 tem três linhas. Com FSg = 2,00
(semiempíricos ou analíticos acrescidos de duas ou mais provas de carga na fase
de projeto) e k_v = 0,30, o efetivo é 1,538 < 1,6 — **a condição BINDA**, e
binda justamente nas obras da lista dos 30 % (torres, silos, torres eólicas),
onde o vento governa. Nesse caso o k_v máximo cai de 30 % para 25 %. A frase da
Norma não é supérflua: é o que impede acumular dois benefícios (prova de carga
+ vento).

*Leitura descartada:* "1,6 é piso independente, que autorizaria reduzir o FSg de
origem até 1,6". Descartada porque anularia o teto explícito "em até 15 %"
escrito na mesma frase, e porque permitiria majoração de 87,5 % contra um texto
que diz "até 15 %".

*Impacto se a leitura estiver errada:* **nenhum resultado inseguro em nenhuma
hipótese.** A guarda (C4) só pode RECUSAR ou REDUZIR uma majoração, nunca criar
uma. Se a leitura correta fosse a outra, o software terá sido conservador num
único caso estreito (FSg = 2,00 com lista dos 30 %), oferecendo 25 % onde a
Norma permitiria 30 %. Por isso a regra saiu APROVADA e não PENDENTE_HUMANO, e
esta pendência é de confirmação interpretativa, não de bloqueio.

---

## V2 — O software deve oferecer a rota de VALORES DE CÁLCULO? — PRIORIDADE ALTA

*Pergunta objetiva:* o software passa a oferecer a rota de valores de cálculo
(tensão resistente de cálculo, gamma_m = 2,15 / 1,40 da Tabela 1, gamma_f = 1,4
da nota c, e a majoração de 10 % do §6.3.3) como alternativa à rota de valores
admissíveis que ele usa hoje — ou declara ao usuário que não a oferece?

*Trecho literal* (NBR 6122:2022, §6.2.1.1.1, p. impressa 17, conferido
visualmente pelo a2 a 400 dpi):

> "A verificação da segurança pode ser feita com valores característicos e
> fator de segurança global **ou** com valores de cálculo, obtidos pela
> aplicação de coeficientes de ponderação aos valores característicos, devendo
> ser obedecidos os valores da Tabela 1."

*Precedente levantado pelo a2, e é o que sustenta a proposta:* o repositório usa
HOJE, sem exceção, a rota de VALORES ADMISSÍVEIS.
`calc_core/geotecnico/geometria.py:90,114` calcula
`area_necessaria = N_total / entrada.sigma_adm` e verifica
`tensao_atuante <= entrada.sigma_adm`; `sapata.py::_verificar_estabilidade`
itera sobre `combs_els` (características) contra FS global; não há uma única
ocorrência de gamma_m em `calc_core/geotecnico/`.

*Leitura proposta pelo a2:* **não criar a segunda rota agora.** A v9 marca
`NBR6122-6.3.3-majoracao-vento-valores-calculo` como PENDENTE_HUMANO por escopo,
não por dificuldade de leitura — o item foi extraído e não tem ambiguidade.
Implementar 6.3.3 exigiria implementar o método de valores de cálculo inteiro,
e fazê-lo só para a majoração de vento instituiria um segundo padrão de
segurança convivendo com o primeiro: exatamente a "colisão de método de
segurança" que este pipeline existe para impedir. Se a resposta for SIM, esta
pendência e a de `NBR6122-6.2.1.1.2-tracao-deslizamento-tombamento`
(deslizamento/tombamento, aberta desde a v5) devem ser decididas **juntas**,
porque são o mesmo problema aparecendo em dois lugares.

*Impacto se a leitura estiver errada:* o usuário que trabalha por valores de
cálculo (comum em escritórios que integram fundação e superestrutura no mesmo
modelo) não é atendido, e pode ser tentado a converter à mão — que é a origem
mais comum da mistura de métodos. Mitigação já exigida: o software deve DIZER
que não oferece a rota, em vez de silenciar. Se, ao contrário, a rota for criada
sem decidir junto o deslizamento/tombamento, o repositório passa a ter dois
métodos de segurança parcialmente implementados, que é pior que ter um.

---

## V3 — Faixas e tolerâncias do método de Teixeira (1996) para areia — PRIORIDADE MÉDIA

*Pergunta objetiva:* (i) quais faixas de N_SPT e de B delimitam
`sigma_a = 0,05 + (1 + 0,4B)·N_spt/100`, já que a fonte não as declara em texto?
(ii) que tolerância, se alguma, se admite em torno de h = 1,5 m e
gamma = 18 kN/m³, que a dedução congela?

*Trecho literal* (Cintra/Aoki/Albiero, 2011, impressa 113, lida integralmente
pelo a2 a 200 dpi nesta rodada):

> "Para areias, Teixeira (1996) desenvolve uma correlação, a partir da equação
> de capacidade de carga de Terzaghi. Considerando sapatas quadradas de lado B
> (em metros), apoiadas a 1,5 m de profundidade, em areia com peso específico
> de 18 kN/m³ e ângulo de atrito interno dado por phi = raiz(20 N_spt) + 15°, e
> com o fator de segurança 3, o autor obtém a seguinte expressão para a tensão
> admissível: sigma_a = 0,05 + (1 + 0,4B) N_spt/100 (MPa)"

A fonte NÃO declara faixa de N_SPT nem de B em texto. A Fig. 4.1 é desenhada
com eixo N_SPT de 0 a 25 e curvas para B = 1, 2 e 3 m — indício, não declaração.

*Leitura proposta pelo a2 (ADOTADA na v9, como guarda que RECUSA):*
4 <= N_SPT <= 25 e 1,0 m <= B <= 3,0 m, lidos da extensão da Fig. 4.1 e
marcados em código como `origem: extensao_da_Fig_4_1_nao_declarada_em_texto`;
h = 1,5 m e gamma = 18 kN/m³ com **tolerância ZERO**.
Justificativa da adoção: uma guarda que RECUSA só pode custar usabilidade,
nunca segurança — errar para o lado restritivo é gratuito em risco. Ler a
extensão de uma figura para BOUNDAR não é inventar dado (seria inventar se se
lessem VALORES da curva, e nenhum foi lido).

*Medição do a2 que sustenta a tolerância zero em h:* na equação de Terzaghi
para areia a parcela q·Nq domina, e q = gamma·h. No caso típico (N_SPT = 15,
B = 2,0 m, gamma = 18), variando só h: 0,5 m -> 225 kPa; 1,0 m -> 297 kPa;
1,5 m -> 369 kPa; 2,0 m -> 441 kPa (+19,6 %); 3,0 m -> 586 kPa (+58,7 %). Em
gamma, +-2 kN/m³ move o resultado +-11 %.

*Impacto se a leitura estiver errada:* se as faixas adotadas forem estreitas
demais, o software RECUSA casos que a fonte aceitaria — custo de usabilidade,
sem risco de número errado, e o usuário vê a mensagem de recusa com o intervalo
declarado (REQ-UI-SIGMA-03). Se, ao contrário, alguém afrouxar h ou gamma sem
decisão registrada, o erro é grande e muda de sinal: h > 1,5 m subestima (~59 %
em h = 3 m, conservador por acaso) e h < 1,5 m **superestima em até 39 %, do
lado INSEGURO**.

---

## V4 — Mello (1975) sem FS demonstrável — PRIORIDADE BAIXA

*Pergunta objetiva:* aceita-se usar `sigma_a = 0,1(sqrt(N_spt) - 1)` (MPa),
4 <= N_SPT <= 16, sem conseguir demonstrar que o FS embutido atinge o piso de
3,00 da Tabela 1, apoiando-se apenas no fato de estar publicada sob o título
"métodos semiempíricos"?

*Trecho literal* (Cintra/Aoki/Albiero, 2011, impressa 112):

> "Mello (1975) relata o uso, na prática profissional, de outra correlação, sem
> distinção de solo: sigma_a = 0,1 (raiz(N_spt) − 1) (MPa), com 4 <= N_spt <= 16."

E, na mesma página, a advertência do próprio Mello (1975, p. 61) que os autores
citam:

> "é preciso analisar a origem e validade de tais *formulários de bolso* antes
> de passar a aplicá-los inconscientemente e mesmo prejudicialmente em
> condições que extravasam do campo experimental do qual decorreram"

*Leitura proposta pelo a2 (ADOTADA na v9):* **PENDENTE_HUMANO, com uso apenas
comparativo.** A diferença em relação às duas correlações aprovadas é
substantiva e foi o critério usado para tratá-las "regra a regra": na regra
N/50 o FS embutido é 3,0000 por **álgebra exata** sobre a dedução que a fonte
imprime; em Teixeira-areia é 3,05 a 4,55 por **reconstrução numérica** do a2 a
partir dos parâmetros congelados declarados; em Mello a fonte não declara FS,
não imprime dedução, não diz de que teoria saiu e não distingue tipo de solo —
não há por onde reconstruir. Aprovar por presunção seria fazer exatamente o que
a Tabela 1 impede ao exigir "valores propostos no próprio processo **e** no
mínimo 3,00".

*Impacto se a leitura estiver errada:* no caso típico (N = 15) Mello dá 287 kPa,
4 % abaixo da regra N/50 e 10 % abaixo de Teixeira — se o FS embutido dela for
de fato < 3, o desvio nesse ponto é pequeno, mas não se sabe como se comporta
nos extremos da faixa, e essa é justamente a informação que falta. Enquanto
pendente, o valor É exibido como comparativo (cumprindo a obrigação de
dispersão do §7.3.3) mas não pode ser selecionado como sigma_adm de projeto.

---

## V5 — Correlações N_SPT -> c e N_SPT -> phi sem domínio declarado — PRIORIDADE ALTA

*Pergunta objetiva:* (i) que faixa de N_SPT e que tipo de solo delimitam
`c = 10·N_spt` (kPa) e as duas correlações de phi, já que a fonte não declara
nenhuma? (ii) qual das duas correlações de phi o software deve usar, ou deve
oferecer as duas e exibir as duas respostas? (iii) que energia de referência do
SPT se assume?

*Trechos literais* (Cintra/Aoki/Albiero, 2011, impressas 45-46):

> "Para a estimativa do valor da coesão não drenada, quando não dispomos de
> resultados de ensaios de laboratório, Teixeira e Godoy (1996) sugerem a
> seguinte correlação com o índice de resistência à penetração N_spt:
> c = 10 N_spt (kPa)."

> phi = 28° + 0,4 N_spt   (Godoy, 1983)
> phi = raiz(20 N_spt) + 15°   (Teixeira, 1996)

*Leitura proposta pelo a2 (ADOTADA na v9):* **PENDENTE_HUMANO**, e em
consequência o caminho teórico aprovado na v9 recebe c e phi como **entrada
direta do engenheiro**, em valores característicos, e NÃO os deriva de N_SPT.
Duas razões independentes, qualquer uma bastando: (1) a NBR 6122:2022 §7.3.3 e
a nota (a) da Tabela 1 tornam o domínio de validade uma **precondição
normativa**, e a fonte não declara nenhum — nem faixa de N_SPT, nem tipo de
solo, nem limite superior, nem energia do SPT; aqui, ao contrário do caso de
Teixeira-areia, não há sequer figura de onde extrair um limite. (2) A fonte dá
duas correlações de phi sem dizer qual preferir.

*Medição do a2 que sustenta (2):* no caso típico (N_SPT = 15, B = 2,0 m,
h = 1,5 m, quadrada, De Beer), a escolha entre as duas move sigma_adm de
468 kPa (Teixeira, phi = 32,3°) para 592 kPa (Godoy, phi = 34,0°) — **26 %**. E
com gamma = 19 kN/m³ o ramo de Godoy dá 624 kPa, que **sai da faixa plausível
de 50-600 kPa**. Agravante: a própria fonte alterna entre as duas sem avisar —
as âncoras do diagrama da Fig. 2.21 (phi = 31° e 35° para N_SPT = 8 e 18) só
fecham com Godoy (31,2° e 35,2°), enquanto a fórmula de sigma_adm para areia
usa Teixeira.

*Nota sobre o que NÃO está em causa:* a transcrição está certa. O a2 conferiu em
recorte próprio a 900 dpi que o vínculo do radical termina antes do "+", isto é,
phi = sqrt(20·N_spt) + 15° e não sqrt(20·N_spt + 15) — o erro que o a1 declarou
mais provável não ocorreu. A checagem dimensional NÃO pega esse erro (ambas as
formas somam número puro a ângulo); só a leitura visual pega.

*Impacto se a leitura estiver errada:* se estas correlações forem de fato
seguras no domínio de uso comum, o software está exigindo do usuário parâmetros
de ensaio que ele pode não ter — custo de usabilidade. Se forem aprovadas sem
domínio, o risco é do outro lado: `c = 10·N_spt` com N_SPT = 40 daria
c = 400 kPa, resistência não drenada implausível, e alimentaria um sigma_r
irreal para dentro do caminho teórico sem nenhum alarme.

---

## V6 — "Ruptura local" por média aritmética e o diagrama da Fig. 2.21 — PRIORIDADE MÉDIA

*Pergunta objetiva:* o software deve oferecer o modo intermediário "ruptura
local"? Se sim, são necessárias DUAS decisões, não uma: (i) aceitar a média
aritmética entre ruptura geral e puncionamento; e (ii) fixar a geometria das
duas fronteiras da Fig. 2.21, que a fonte não escreve.

*Trecho literal* (Cintra/Aoki/Albiero, 2011, impressa 34):

> "Por isso, no puncionamento utilizamos a redução para 2/3 nos valores de
> coesão e de tg phi proposta por Terzaghi, mas com os fatores de capacidade de
> carga e de forma sugeridos por Vesic. Para ruptura local, **na ausência de
> indicação específica na literatura**, calcularemos o valor médio de
> capacidade de carga para as condições de ruptura geral e de puncionamento."

E, sobre o diagrama (impressa 47): "**propomos** um diagrama para identificar o
modo de ruptura em solos c-phi".

*Leitura proposta pelo a2 (ADOTADA na v9):* **fica de fora deste escopo**, e o
motivo não é o rótulo — rótulo resolveria o problema de honestidade. É que a
média é **inseparável de um mecanismo que não existe**: ela só tem uso depois
que alguém decidiu que o modo é "ruptura local", e quem decide isso na fonte é
a Fig. 2.21, que publica as quatro âncoras (c = 50 e 100 kPa; phi = 31° e 35°)
mas **não escreve a equação das retas divisórias**, não afirma que são retas
ligando esses pontos e não diz a que região pertence um ponto sobre a
fronteira. Aprovar a média sem o seletor seria aprovar meio mecanismo; aprovar
o seletor exigiria inventar as retas. O a1 fez certo em não inferir a geometria
do desenho.

*Saída adotada, que não precisa de nenhum dos dois:* o modo de ruptura é
**entrada declarada pelo usuário**, restrita a 'geral' ou 'puncionamento' — os
dois modos que têm equação própria e domínio declarado. Sem terceira opção, e o
software não infere.

*Armadilha de nomenclatura que precisa sobreviver a esta decisão:* o que
TERZAGHI chamou de "ruptura local" é o que esta fonte chama de PUNCIONAMENTO. O
"ruptura local" do livro é um terceiro modo que não existe em Terzaghi. A
interface não pode usar o termo "ruptura local" para nomear o puncionamento.

*Impacto se a leitura estiver errada:* a média fica entre os dois extremos,
logo o erro dela é limitado pelo intervalo [puncionamento, geral]. Mas escolher
o MODO errado tem impacto grande, porque o puncionamento reduz c e tg phi a
2/3 — e é exatamente essa escolha que a v9 devolve ao usuário em vez de
automatizar.

---

## V7 — Contradição da fonte sobre peso específico saturado x submerso — PRIORIDADE ALTA (lado inseguro)

*Pergunta objetiva:* na Tab. 2.5 (Godoy, 1972), a coluna "Saturada"
(16-18 / 19-20 / 21 kN/m³) é o peso específico **saturado (total)** ou já é o
**submerso**? Delas depende se o software deve ou não descontar o peso
específico da água antes de usar gamma na equação de capacidade de carga.

*Trecho literal* (Cintra/Aoki/Albiero, 2011, impressa 46, conferido pelo a1 a
500 dpi com a margem esquerda inteira — não há um "não" na frase):

> "No caso de areia saturada, o valor apresentado na Tab. 2.5 refere-se ao peso
> específico submerso. Como para o cálculo de capacidade de carga precisamos
> sempre do peso específico efetivo, é necessário descontar o peso específico
> da água."

As duas frases não podem valer ao mesmo tempo: se o valor já fosse submerso,
não haveria o que descontar. E os valores 19/20/21 kN/m³ são ordens de grandeza
de peso específico **saturado (total)**, não de submerso, que ficaria em
9-11 kN/m³.

*Leitura proposta pelo a2:* **NENHUMA — e é o desfecho correto.** O a2 CONFIRMA
que o a1 agiu certo ao não escrever fórmula alguma de peso específico submerso
a partir deste trecho: verificado que a entrada `CINTRA-2.9.3-*` de
`kb/formulas.yaml` contém as duas tabelas e o campo
`CONTRADICAO_DA_FONTE_NAO_RESOLVIDA`, e **nenhuma equação**. Não era papel do a1
resolver a contradição, e não é papel do a2 resolvê-la sozinho: é decisão de
engenharia sobre qual das duas frases da fonte prevalece.
Consequência adotada na v9: `FB-CINTRA-2.9.3-pesos-especificos` fica
**REJEITADA**, gamma passa a ser **entrada direta** com dois campos separados
(acima e abaixo da cota de apoio) e a interface tem de declarar, com todas as
letras, que abaixo do nível d'água o valor pedido é o EFETIVO (submerso).
Nenhuma tabela de gamma é implementada.

*Impacto se a leitura estiver errada:* aplicar 19-21 kN/m³ como se fosse efetivo
abaixo do nível d'água erra gamma por um **fator de ~2**, nas parcelas de
sobrecarga (q = gamma·h) e de peso próprio (½·gamma·B·N_gamma) da equação de
capacidade de carga, **sempre do lado INSEGURO**. É o maior risco isolado
identificado nesta rodada, e a mitigação (não implementar tabela nenhuma,
exigir gamma efetivo declarado) o neutraliza sem depender da resposta.

*Duas razões independentes que reforçam a rejeição, além da contradição:*
(1) a classificação por faixa de N_SPT que as tabelas usam é atribuída pela
fonte à ABNT NBR 6484/**2001**, norma AUSENTE do acervo e em edição possivelmente
superada — enquanto a NBR 6122:2022 §4.3 torna obrigatório que a classificação
venha da ABNT NBR 6502 e o N_SPT da ABNT NBR 6484, ambas ausentes; (2) a Tab.
2.5 tem cinco classes de compacidade mas só três linhas de valores ("Fofa" e
"Pouca Compacta" compartilham uma; "Compacta" e "Muito Compacta" compartilham
outra), o que o a1 conferiu a 450 dpi não ser erro de transcrição.

*Armadilha reafirmada, do tipo que volta:* a Tabela A.1 da NBR 6120:2019 traz
colunas de peso específico aparente E de "ângulo de atrito interno" para linhas
chamadas "Areia com umidade natural", "Argila" etc. **Não são parâmetros de solo
de fundação**: são de material a granel armazenado (silos, funis), e o "ângulo
de atrito interno" ali é definido em 3.10 da própria NBR 6120 como ângulo de
REPOUSO de pilha solta. O anexo remete a Eurocode 1 Part 4 e AS 3774, que são
normas de silo. Usar a Tabela A.1 como parâmetro geotécnico seria erro grave e
do lado inseguro. Proibido em todo o repositório.


---

# RODADA 2026-09-02 (ruleset versão 10) — camada única de dados: phi'/c'/gamma na base

Uma pendência (V8), levantada pelo a2 ao verificar os requisitos de interface do
backlog #12 (`ruleset.yaml > requisitos_para_a3 > REQ-UI-CAMADA-01..07`). Não é
bloqueante: REQ-UI-CAMADA-05 foi desenhado para funcionar sem a resposta,
exibindo aviso enquanto ela não vier. É filha direta de V7 e herda dela a
prioridade e o lado do erro.

---

## V8 — Qual peso específico o núcleo deve usar no solo APOIADO SOBRE a sapata abaixo do N.A. — PRIORIDADE ALTA (lado inseguro)

*Pergunta objetiva:* em `_peso_proprio` o peso do solo que repousa sobre os
ombros da sapata é `gamma_solo * v_solo`. Abaixo do nível d'água, `gamma_solo`
deve ser o peso específico **saturado (total)**, o **submerso (efetivo)**, ou
depende da verificação que consome esse peso? A pergunta importa porque o mesmo
peso próprio alimenta verificações em que peso maior é DESFAVORÁVEL (tensão na
base) e verificações em que peso maior é FAVORÁVEL (deslizamento e tombamento,
`sapata.py:775`, onde a resistência é `N*tan(delta) + c*A`).

*Trecho literal do código* (não há trecho de norma a citar — a pergunta nasce do
código do escopo amplo, ainda `PENDENTE_HUMANO` em
`ruleset.yaml > escopo_amplo_em_conferencia > "sapata_isolada.geotecnia"`):

> `calc_core/sapata_isolada/sapata.py:365-366`
> ```
> return (self.concreto.peso_especifico * g["v_concreto"]
>         + self.solo.gamma_solo * g["v_solo"])
> ```

> `calc_core/sapata_isolada/geotecnia.py:360-364`
> ```
> def sobrecarga_no_nivel_da_base(self) -> float:
>     """q [kPa] do solo sobrejacente à cota de assentamento."""
>     if self.perfil is not None:
>         return self.perfil.tensao_vertical_efetiva(self.hf)
>     return self.gamma_solo * self.hf
> ```

*Leitura proposta pelo a2 (parcial, e é o máximo que se pode afirmar sem decisão
de engenharia):* os dois trechos mostram que `gamma_solo` tem DOIS papéis e que
qual deles vale depende de existir perfil. COM perfil, a sobrecarga sai de
`tensao_vertical_efetiva` e `gamma_solo` só entra no peso do solo sobre a sapata
— peso TOTAL é o defensável, e é por isso que `Camada.gamma(abaixo_na)`
(= `gamma_sat`) é aceitável como valor derivado. SEM perfil, `gamma_solo * hf`
vira sobrecarga EFETIVA e o mesmo número passa a estar errado. O a2 NÃO decide
qual peso é o certo para o solo submerso sobre a sapata nas verificações de
deslizamento/tombamento: é julgamento de engenharia sobre modelo, não questão de
transcrição.

*Impacto se a leitura estiver errada:* medido por execução pelo a2 num perfil de
referência (Aterro 1,0 m + Areia 2,0 m, N.A. = 1,20 m, h_f = 1,50 m,
gamma_sat = 20 kN/m³): a sobrecarga correta na cota da base é
**23,66 kPa** e `gamma_sat * h_f` dá **30,0 kPa** — **+27 %, do lado INSEGURO**
(q maior significa capacidade de carga maior). Com o N.A. mais alto a distorção
tende ao **fator ~2** já quantificado em V7. Nas verificações de deslizamento e
tombamento, superestimar o peso do solo submerso superestima a força normal
efetiva e portanto a resistência ao deslizamento — também do lado inseguro.

*Mitigação já adotada, que neutraliza o risco sem depender da resposta:*
REQ-UI-CAMADA-05 exige (i) invalidar a proveniência e AVISAR quando a remoção da
última camada fizer gamma_solo trocar de papel, com a mesma redação de
REQ-UI-SIGMA-04 e de V7 (abaixo do N.A. o valor pedido é o EFETIVO, 9-11 kN/m³,
não o saturado, 19-21) e (ii) o rótulo dizer explicitamente que o gamma derivado
abaixo do N.A. é o SATURADO da camada. Nenhum número é corrigido pelo software —
os três campos nunca são travados (NBR 6122:2022 §7.2).

*Quem responde destrava o quê:* uma resposta permite ao a4 separar os dois papéis
de `gamma_solo` no núcleo (ou usar o perfil também no peso próprio) e, aí sim,
dispensar os avisos. Enquanto não vier, os avisos são obrigatórios e o a6 os
trata como veto se ausentes.

---

# RODADA 2026-09-02 (ruleset versão 11) — pilarete de concreto como pilar curto

Sete pendências (V9 a V15), levantadas pelo a2 ao auditar as duas extrações do
a1 para o backlog #13 (commits `a8b1ec8` e `2112b3d`) e ao escrever
`ruleset.yaml > requisitos_para_a5 > REQ-PILARETE-01..14` e `REQ-ETA-C-01`.

**Nenhuma delas bloqueia o que a v11 aprovou.** Todas foram desenhadas para que
o software funcione sem a resposta — recusando em vez de aproximar. Duas
merecem leitura imediata: **V15** é defeito do lado INSEGURO em código que já
está em produção no motor amplo, e **V13** é a única em que o a2 acrescentou
uma mitigação que o despacho do usuário não previa.

---

## V9 — Ordem de aplicação de gamma_n (13.2.3) em relação aos efeitos de 2ª ordem — PRIORIDADE BAIXA (dormente nesta versão)

*Pergunta objetiva:* para pilar (ou pilarete) com menor dimensão entre 14 cm e
19 cm, o coeficiente gamma_n = 1,95 - 0,05·b majora os esforços ANTES ou DEPOIS
do cálculo dos efeitos locais de 2ª ordem?

*Trecho literal da fonte* (NBR 6118:2023, 13.2.3 e NOTA da Tabela 13.1,
p. impressa 73, lido por visão pelo a2 nesta rodada):

> "Em casos especiais, permite-se a consideração de dimensões entre 19 cm e
> 14 cm, desde que se multipliquem os esforços solicitantes de cálculo a serem
> considerados no dimensionamento por um coeficiente adicional gamma_n [...]"
> "NOTA O coeficiente gamma_n deve majorar os esforços solicitantes finais de
> cálculo quando de seu dimensionamento."

*Leitura proposta pelo a2:* "finais de cálculo" sugere DEPOIS dos efeitos de 2ª
ordem, mas o texto não fecha a questão — "finais" pode ser lido como "de
cálculo, isto é, já ponderados por gamma_f". O a2 NÃO arbitra.

*Por que não bloqueia esta versão:* o escopo aprovado é PILAR CURTO
(lambda < lambda_1, efeitos locais de 2ª ordem dispensados por 15.8.2). Não
existe "depois da 2ª ordem" — os esforços finais SÃO os de 1ª ordem majorados, e
a ambiguidade não se materializa. Registrada aqui para não ser redescoberta
quando a 2ª ordem entrar no escopo.

*Impacto se a leitura estiver errada (fora desta versão):* aplicar gamma_n antes
da 2ª ordem majora também o momento de 2ª ordem, que é função não linear do
esforço — o resultado é MAIOR (lado seguro) do que aplicar depois. Errar para o
lado "depois" é o lado inseguro.

---

## V10 — Onde termina "o trecho dos pilares em contato com o solo" da nota (d) da Tabela 7.2 — PRIORIDADE MÉDIA

*Pergunta objetiva:* num pilarete parcialmente enterrado, o cobrimento de 45 mm
vale só no trecho efetivamente em contato com o solo, ou no pilarete inteiro? E
onde exatamente começa esse trecho — no topo da sapata, na cota de arrasamento,
no nível do terreno?

*Trecho literal da fonte* (NBR 6118:2023, Tabela 7.2, nota de rodapé (d),
p. impressa 20, lido por visão pelo a2):

> "No trecho dos pilares em contato com o solo junto aos elementos de fundação,
> a armadura deve ter cobrimento nominal >= 45 mm."

*Leitura proposta pelo a2:* aplicar os 45 mm ao PILARETE INTEIRO, do topo da
sapata ao topo do pilarete. Não é a leitura literal mais estreita; é a que
evita inventar uma cota de transição que a Norma não define e que ficaria à
mercê do desenho de cada obra. É o lado conservador (cobrimento maior). Fica
declarada como hipótese no memorial, por REQ-PILARETE-12.

*Impacto se a leitura estiver errada:* se a leitura correta fosse a estreita, o
software estaria exigindo 45 mm onde 30 mm (CAA I/II) bastariam — perda de
seção útil e de altura útil, custo, mas nunca insegurança. Erro para o lado
seguro. O inverso (aplicar 30 mm no trecho enterrado) seria durabilidade
comprometida em ambiente agressivo por umidade do solo.

---

## V11 — Os valores da Figura 9.5 (armadura transversal da emenda) não foram conferidos por leitura vetorial — PRIORIDADE MÉDIA

*Pergunta objetiva:* a Figura 9.5 da NBR 6118:2023 (p. impressa 44) traz
"Soma A_st/2" concentrada em cada terço extremo da emenda, o comprimento
"1/3 ell_0" e um espaçamento "<= 150 mm". Esses três valores são requisito
normativo ou ilustração?

*Trecho literal da fonte* (9.5.2.4.1, TEXTO — o texto NÃO traz nenhum dos três
números):

> "[...] a armadura transversal deve: ser capaz de resistir a uma força igual à
> de uma barra emendada, considerando os ramos paralelos ao plano da emenda;
> ser constituída por barras fechadas se a distância entre as duas barras mais
> próximas de duas emendas na mesma seção for < 10 phi [...]; concentrar-se nos
> terços extremos da emenda."

*Leitura proposta pelo a2:* o TEXTO é o requisito e está aprovado
(`ruleset.yaml > NBR6118-9.5.2.4.2-armadura-transversal-na-emenda`). Os três
números aparecem SÓ na figura; o a1 os transcreveu da camada de texto da figura
(não por leitura vetorial) e o a2 NÃO os conferiu por visão nesta rodada. Sem
essa conferência eles não podem dimensionar nada: `nao_autorizado` da regra.

*Impacto se a leitura estiver errada:* dimensionar Soma A_st por um valor mal
transcrito produziria armadura de costura da emenda errada, possivelmente a
menos — lado inseguro. Enquanto não houver conferência, o software impõe o
texto e REMETE o dimensionamento de Soma A_st ao projetista, com aviso. Custa
completude, não segurança.

*Quem responde destrava o quê:* uma leitura visual dedicada da Figura 9.5 (a1)
permite fechar o dimensionamento da armadura da emenda dentro do software.

---

## V12 — `_ancoragem_pilar` mistura o mínimo de EMENDA com o mínimo de ANCORAGEM — PRIORIDADE MÉDIA (conservador, mas sem rastreabilidade)

*Pergunta objetiva:* o mínimo usado hoje para a ancoragem da espera dentro da
sapata deve ser o de 9.4.2.5 (ancoragem) ou o de 9.5.2.3 (emenda)?

*Trecho literal do código:*

> `calc_core/sapata_isolada/sapata.py:1203`
> ```
> lb_min = max(0.6 * lb, 10.0 * phi / 1000.0, 0.10)   # compressão: alpha = 1,0
> ```

*Trechos literais da fonte:*

> 9.4.2.5 — "l_b,mín é o maior valor entre 0,3·l_b, 10·phi e 100 mm."
> 9.5.2.3 — "l_0c,mín é o maior valor entre 0,6·l_b, 15·phi e 200 mm."

*Leitura proposta pelo a2:* o código pegou o PRIMEIRO termo de 9.5.2.3
(0,6·l_b) e o SEGUNDO e TERCEIRO de 9.4.2.5 (10 phi, 100 mm). O híbrido não
corresponde a nenhum dos dois itens. Como 0,6 > 0,3, o resultado é
CONSERVADOR — mas a docstring cita um item que não é o que a fórmula usa, e
isso é defeito de rastreabilidade, que é justamente o que este pipeline
protege. O a2 NÃO altera `calc_core/`; o pilarete calcula ell_0c do seu jeito,
com [rule: ] correto (REQ-PILARETE-10).

*Impacto se a leitura estiver errada:* nenhum número fica menor do que a Norma
exige nas duas hipóteses. O risco é de AUDITORIA, não de segurança: um revisor
que confira o código contra 9.4.2.5 encontrará 0,6 onde a Norma escreve 0,3 e
concluirá — erradamente — que há defeito de transcrição.

---

## V13 — Junta declarada aderente COM força horizontal: recusar ou avisar? — **RESOLVIDA em 2026-09-03 por decisão do usuário: RECUSAR**

> **STATUS: FECHADA.** Decisão do usuário registrada em 2026-09-03, no despacho
> da rodada 3 do backlog #13 (ruleset v11 → v12).
>
> **Resposta:** **RECUSAR**, e não avisar.
>
> **Razão dada pelo usuário:** mais restritivo, mais seguro — a mesma doutrina
> já usada no projeto de recusar em vez de aproximar quando não existe fonte
> normativa de verificação no acervo.
>
> **O que mudou no ruleset (v12):** `REQ-PILARETE-11` deixou de se chamar
> "três casos e uma recusa" e passou a "três casos e DUAS recusas". O caso
> `JUNTA_COM_ADERENCIA_DECLARADA` foi partido em dois pelo valor de H:
> com `H == 0` segue; com `H != 0` **RECUSA**, com mensagem obrigatória que
> nomeia o valor de H, cita a NBR 6118:2023 §21.6 (p. 181) como item que trata
> a junta só por armadura de costura e não fornece modelo de transferência de
> cortante na interface, registra que a **ABNT NBR 9062 não está no acervo** e
> aponta a ligação MONOLÍTICA como alternativa. Ficou explicitamente **proibido**
> oferecer "prosseguir mesmo assim", caixa de confirmação, ou aviso no memorial
> em lugar da recusa.
>
> **Guarda contra o erro seguinte, acrescentada pelo a2:** é PROIBIDO criar
> faixa de tolerância para H ("H pequeno", "H desprezível", fração de N). Não há
> base normativa nenhuma para o limiar e inventá-lo reintroduziria pela porta
> dos fundos exatamente o que a decisão recusou. O gatilho é `H != 0` como
> DECLARADO, e o GATE 3 testa em cima do zero (H = 0,001 kN recusa; H = 0,0
> segue).
>
> **O que continua aberto e não foi decidido aqui:** trazer a ABNT NBR 9062 para
> o acervo continua sendo o que destravaria a terceira via (junta sem aderência
> assegurada, com modelo de cisalhamento-atrito), hoje também RECUSA. E o
> pilarete MONOLÍTICO com H != 0 tem outra lacuna, que é de escopo e não de
> acervo — ver **V17**.

---

### Registro histórico da pergunta (mantido para auditoria)

## V13 — Junta declarada aderente COM força horizontal: recusar ou avisar? — PRIORIDADE ALTA (decisão de escopo já parcialmente tomada)

*Pergunta objetiva:* o usuário decidiu que o software só admite (a) pilarete
monolítico com a sapata ou (b) junta cuja aderência e rugosidade sejam
declaradas asseguradas pela especificação de execução. No caso (b), quando
houver força horizontal H != 0 transmitida pela base metálica, o software deve
RECUSAR ou apenas AVISAR?

*Trecho literal da fonte* (NBR 6118:2023, 21.6, p. impressa 181, integral, lido
por visão pelo a2 — o item inteiro tem dois parágrafos e nenhum número):

> "O projeto de execução de uma junta de concretagem deve indicar de forma
> precisa o local e a configuração de sua superfície.
> Sempre que não forem asseguradas a aderência e a rugosidade entre o concreto
> novo e o existente, devem ser previstas armaduras de costura, devidamente
> ancoradas em regiões capazes de resistir a esforços de tração."

*Leitura proposta pelo a2:* o a2 CONCORDA com a decisão do usuário e a
formalizou no ruleset. Lendo 21.6 pela positiva, com aderência e rugosidade
asseguradas a Norma NÃO exige costura adicional, e a espera de 9.5.2.3 é a
armadura que atravessa a junta. Mas 21.6 não fornece NENHUMA verificação de
transferência de CORTANTE na interface, e a NBR 9062 — que forneceria — não
está no acervo. O a2 ACRESCENTOU, por isso, uma mitigação que o despacho não
previa: com H != 0, aviso obrigatório no memorial de que a NBR 6118 não fornece
essa verificação e de que a adequação repousa na especificação de execução e na
ART. **Aviso, não recusa** — recusar aí seria julgamento de engenharia, e o a2
não aprova conteúdo normativo sozinho.

*Impacto se a leitura estiver errada:* se o correto for recusar, o software
hoje permite dimensionar um pilarete cuja junta transmite cortante sem
verificação normativa nenhuma — o aviso transfere a responsabilidade, mas não
impede o uso. Lado inseguro, mitigado por texto e não por cálculo. Se o correto
for avisar, recusar teria custado uso legítimo do software.

*Quem responde destrava o quê:* uma resposta "recusar" vira guarda dura em
REQ-PILARETE-11. Uma resposta "avisar" congela o comportamento atual. Trazer a
ABNT NBR 9062 para o acervo destrava a terceira via — junta sem aderência
assegurada, com modelo de cisalhamento-atrito — que hoje é RECUSA.

---

## V14 — "Outras seções desta Norma" com gamma_c específico (novo parágrafo da Emenda 1 em 12.4.1) não foram varridas — PRIORIDADE BAIXA

*Pergunta objetiva:* a Emenda 1:2026 acrescenta a 12.4.1 que "outros valores do
coeficiente gamma_c devem ser adotados em casos específicos, conforme
determinados em outras seções desta Norma". Quais são essas seções, e alguma
delas alcança o pilarete de fundação ou a sapata?

*Trecho literal da fonte* (NBR 6118:2023/Em1:2026, "Página 71, 12.4.1", lido por
visão pelo a2 na p. impressa 6 da Emenda):

> "Adicionar novo parágrafo no fim da subseção: Outros valores do coeficiente
> gamma_c devem ser adotados em casos específicos, conforme determinados em
> outras seções desta Norma."

*Leitura proposta pelo a2:* NÃO bloqueia a v11, por três razões: o escopo
aprovado é só combinações normais; gamma_c não é constante no código, é entrada
com padrão 1,4 (REQ-PILARETE-02-h); e o memorial imprime o gamma_c
efetivamente usado (REQ-PILARETE-12-e). O que a ressalva exige é a NOTA DE
ESCOPO que ficou registrada na `observacao` da regra
`NBR6118-12.3.3-12.4.1-valores-de-calculo`: a varredura não foi feita, e o
software não afirma que 1,4 é sempre o valor certo — afirma que 1,4 é o valor
da Tabela 12.1 para combinações normais.

*Impacto se a leitura estiver errada:* se existir seção aplicável ao pilarete
com gamma_c maior que 1,4, o software estará usando resistência de cálculo
maior que a devida — lado inseguro. A mitigação (gamma_c editável e impresso)
permite ao engenheiro corrigir sem alterar código.

*Quem responde destrava o quê:* uma varredura do a1 por "gamma_c" em toda a
NBR 6118:2023 fecha a questão de vez, e é barata: a busca é textual.

---

## V15 — eta_c ausente no motor amplo: bloco comprimido superestimado para f_ck > 40 MPa — PRIORIDADE ALTA (lado INSEGURO, código em uso)

*Pergunta objetiva:* nenhuma, no sentido normativo — a Norma é explícita e o a2
a conferiu por leitura visual. A pendência existe porque o conserto TOCA código
já aprovado por A6/A7 e a decisão de quando fazê-lo é do usuário.

*Trecho literal da fonte* (NBR 6118:2023, 17.2.2, alínea e, p. impressa 121,
lido por visão pelo a2 nesta rodada):

> "[...] a tensão constante atuante até a profundidade y pode ser tomada igual
> a: alpha_c eta_c f_cd, no caso da largura da seção, medida paralelamente à
> linha neutra, não diminuir a partir desta para a borda comprimida; 0,9
> alpha_c eta_c f_cd, no caso contrário; [...] eta_c conforme definido em
> 8.2.10.1."

E em 8.2.10.1 (p. impressa 26, Figura 8.2):

> "Para f_ck <= 40 MPa: eta_c = 1,0; Para f_ck > 40 MPa: eta_c = (40/f_ck)^(1/3)"

*Trecho literal do código:*

> `calc_core/sapata_isolada/materiais.py:89-93`
> ```
> def alpha_c(self) -> float:
>     """Coeficiente do diagrama retangular - NBR 6118, 17.2.2."""
>     if self.fck <= 50.0:
>         return 0.85
>     return 0.85 * (1.0 - (self.fck - 50.0) / 200.0)
> ```
> `calc_core/sapata_isolada/sapata.py:699` — `ac, lam = self.concreto.alpha_c, self.concreto.lambda_x`

*Leitura do a2 (e aqui não há "proposta": é transcrição contra código):* eta_c
NÃO EXISTE em `calc_core/`. Como `Concreto.__post_init__` aceita f_ck de 20 a
90 MPa, para f_ck > 40 o bloco comprimido fica superestimado em 1/eta_c. A
expressão do código (0,85 e 0,85·[1-(f_ck-50)/200], sem eta_c) é exatamente a
forma que circula na literatura da edição ANTERIOR da Norma — o a1 registrou
que eta_c é novidade de 2023, e o a2 NÃO CONFIRMA essa parte, porque a
NBR 6118:2014 não está no acervo e o a2 não valida afirmação sobre documento
que não pode ler. O que é verificado e basta: a edição 2023 EXIGE eta_c, e o
código não o tem.

*Impacto, medido por execução da própria fórmula do código (não estimado):*
superestimação do bloco de +4,0 % (C45), +7,7 % (C50), +14,5 % (C60), +31,0 %
(C90). Em seção pouco armada (M_d = 300 kN·m/m, d = 0,45 m) o déficit de A_s é
< 1 %. Em seção próxima do limite de dutilidade (M_d = 2500 kN·m/m) o déficit
chega a **9,0 % de A_s a menos** e x/d sai **0,486 contra 0,700** corretos em
C90 — isto é, a verificação `x/d <= csi_limite` (0,35 para f_ck > 50) **PASSA
quando deveria REPROVAR**. Os dois efeitos são do lado inseguro.

*Mitigação disponível sem esperar resposta:* o defeito só existe para
f_ck > 40 MPa. Aviso na interface enquanto não for corrigido, ou limitar
temporariamente `Concreto` a f_ck <= 40 MPa no motor amplo.

*Quem responde destrava o quê:* autorizar o conserto (REQ-ETA-C-01) e a
consequente nova rodada de A6/A7 sobre a superfície de flexão da sapata. Nada
disso é do escopo do pilarete — é dívida preexistente que esta rodada tornou
visível.

---

# RODADA 2026-09-03 (ruleset versão 12) — ELU do pilarete: o software passa a poder APROVAR

Três pendências novas (V16 a V18). **Nenhuma bloqueia o GATE 1** e nenhuma
bloqueia a implementação de `REQ-PILARETE-15` — todas foram desenhadas para que
o software funcione sem elas, do lado conservador. O que elas destravam é
ALCANCE (V18), CONFIANÇA (V17) e DÍVIDA DE PROCESSO (V16).

---

## V16 — Buscas negativas por VALOR NUMÉRICO feitas só no texto decodificado: reabrir as antigas? — PRIORIDADE MÉDIA (dívida de processo, não de segurança)

*Pergunta objetiva:* a rodada 2112b3d declarou que o valor **10 ‰** estava
ausente da NBR 6118:2023. Estava errado — o valor está na **Figura 17.1**
(p. 122), e rótulos de figura da 6118 são vetorizados, fora do alcance de
qualquer busca textual, inclusive depois de `tools/decodificar_nbr.py`. A regra
de processo que fica é: **nenhuma busca negativa por valor numérico pode ser
declarada com base apenas no texto decodificado**. A pergunta ao usuário é se
vale gastar uma rodada de a1 reabrindo as buscas negativas ANTERIORES por valor
numérico, ou se isso fica registrado como dívida.

*Trecho literal da fonte* (NBR 6118:2023, Figura 17.1, p. impressa 122, lido por
visão pelo a2 nesta rodada):

> [junto ao polo A, sobre a borda tracionada, a figura escreve] "10‰"
> [e sobre o eixo inferior, um único outro rótulo] "ε_yd" [sem valor e sem
> expressão]

*Leitura proposta pelo a2:* **NÃO reabrir agora**, e o motivo é verificável, não
é economia de esforço. As buscas negativas por valor numérico anteriores desta
sessão — σ_adm a partir de SPT/CPT (§7.3.3), cunha de solo, ε_su, ε_yd — têm uma
coisa em comum: **nenhuma delas sustenta regra APROVADA**. Todas terminaram em
RECUSA (o software não calcula) ou em PENDENTE_HUMANO. Reabri-las não muda
comportamento de software nenhum hoje; no máximo transformaria uma recusa em
regra nova, o que é ganho de alcance e não correção de defeito. O caso do 10 ‰
foi diferente exatamente porque ele BLOQUEAVA uma feature.

*Impacto se a leitura estiver errada:* se alguma dessas buscas negativas estiver
errada como a do 10 ‰ estava, o software está recusando caso que a Norma cobre —
custo de ALCANCE, nunca de segurança. Uma busca negativa errada só produz
recusa a mais, jamais aprovação indevida. É por isso que a prioridade é MÉDIA e
não ALTA.

*Segunda parte, e esta é sobre ε_su:* a Norma **não dá valor nem expressão para
ε_su** em lugar nenhum, reconfirmado agora também na Figura 17.1. Isso NÃO
bloqueia a varredura de M_Rd, porque foi neutralizado **por escopo** e não por
hipótese sobre o material: o teto de 10 ‰ do polo A é mais restritivo que
qualquer ε_su plausível, e a derivação `DER-NBR6118-8.3.6-sigma-s-ate-10-por-mil`
RECUSA se a varredura produzir |ε_s| > 10 ‰. Fica registrado que a Norma tem
essa lacuna e que o software não a preenche por conta própria.

*Quem responde destrava o quê:* uma rodada de a1 relendo por VISÃO as figuras
que sustentam as buscas negativas antigas. Barata em risco, cara em tempo, e o
ganho é alcance — não correção.

---

## V17 — ELU de FORÇA CORTANTE (17.4) do pilarete nunca foi extraído, e agora o software emite veredito — PRIORIDADE ALTA

*Pergunta objetiva:* a partir da v12 o software escreve "ELU de solicitações
NORMAIS: ATENDIDO". Um pilarete com H ≠ 0 na base tem força cortante que
**nenhuma regra deste ruleset verifica**, porque o item 17.4 da NBR 6118:2023
nunca foi extraído. A rotulagem estrita (REQ-PILARETE-16) basta, ou o software
deve RECUSAR quando H ≠ 0 também no caso MONOLÍTICO?

*Trecho literal da fonte:* não há trecho a citar — é precisamente o ponto. O que
existe no ruleset sobre estribos de pilarete é `NBR6118-18.4.3-armaduras-
transversais-pilarete`, que é **detalhamento**: fixa φ_t ≥ max(5 mm, φ/4),
s ≤ min(200 mm, b_min, k_φ·φ) e ancoragem. Nada ali resolve V_Sd ≤ V_Rd.

*Leitura proposta pelo a2:* **rotulagem estrita, não recusa** — e a distinção
com V13 é o argumento inteiro. Em V13 havia **vazio normativo no acervo**: a
NBR 6118 não fornece modelo de cisalhamento na interface e a NBR 9062 não está
no repositório, de modo que nenhuma quantidade de trabalho deste pipeline
produziria a verificação; recusar era a única saída honesta. Aqui há **lacuna de
escopo**: 17.4 existe na Norma que está no acervo, é extraível, e o que falta é
uma rodada de a1. Recusar todo pilarete com H ≠ 0 inutilizaria a feature para o
caso mais comum, e por um motivo que se resolve trabalhando. O precedente do
projeto para lacuna de escopo é a rotulagem (REQ-UI-SIGMA-01: "parcela de ELU da
tensão admissível — §7.4 (ELS/recalque) NÃO verificado"), e é ele que o a2
aplicou.

*Impacto se a leitura estiver errada:* se o correto for recusar, o software hoje
emite um veredito positivo sobre um pilarete cuja resistência ao cortante
ninguém verificou, e a rotulagem — por mais literal que seja — pode não ser lida.
Lado inseguro mitigado por texto, que é exatamente a configuração que o usuário
recusou em V13. **Esta é a pendência que mais merece resposta do usuário nesta
rodada.**

*Quem responde destrava o quê:* (a) uma resposta "recusar" vira guarda dura,
simétrica à de V13, em REQ-PILARETE-16; (b) uma resposta "rotular" congela o
comportamento da v12; (c) autorizar uma rodada de a1 sobre 17.4 fecha a questão
de vez e é o caminho definitivo — **partindo da Emenda 1:2026**, que o a2
conferiu alterar 17.4.1.1.3 (p. 135) e 17.4.2.2 (p. 137).

---

## V18 — α = 1,2 é autorizado pela Norma para seção retangular e o a2 não o usou no veredito — PRIORIDADE MÉDIA (alcance)

*Pergunta objetiva:* a NBR 6118:2023 §17.2.5 autoriza expressamente α = 1,2 para
seções retangulares, que é exatamente o caso do pilarete. O a2 adotou α = 1,0
para o veredito e deixou α = 1,2 apenas como valor informativo no memorial. O
usuário aceita essa restrição, ou quer que α = 1,2 possa decidir a aprovação?

*Trecho literal da fonte* (NBR 6118:2023, 17.2.5, p. impressa 125, lido por visão
pelo a2):

> "α é um expoente cujo valor depende de vários fatores, entre eles o valor da
> força normal, a forma da seção, o arranjo da armadura e de suas porcentagens.
> Em geral pode ser adotado α = 1, a favor da segurança. No caso de seções
> retangulares, pode-se adotar α = 1,2."

*Leitura proposta pelo a2:* α = 1,0 no veredito, por três razões cumulativas, e
nenhuma delas é "a Norma proíbe" — ela não proíbe:
1. **É a própria Norma que chama α = 1 de "a favor da segurança"**, e é o único
   valor autorizado sem condição de forma de seção.
2. **α maior = envoltória resistente mais cheia = critério menos conservador.**
   Verificado pelo a2 em 20.000 pares aleatórios de razões em [0,1]: zero
   exceções (consequência de t^1,2 ≤ t nesse intervalo). No sanity check, o
   índice cai de 0,750 (α = 1) para 0,617 (α = 1,2).
3. **Só com α = 1 o teste de inclusão da envoltória mínima tem forma fechada
   exata** — sqrt((p/M_Rd,xx)² + (q/M_Rd,yy)²), por Cauchy-Schwarz. Com α = 1,2
   é preciso varrer a elipse numericamente e o máximo pode ser perdido entre dois
   pontos amostrados. Gastar margem menos conservadora num modelo que **não tem
   um único caso de conferência de terceiros no acervo** (ver V17 e
   `kb/exemplos.yaml`) é decisão de engenheiro, não de agente.

*Impacto se a leitura estiver errada:* custo de ALCANCE, nunca de segurança. O
software pode reprovar pilarete que a Norma aprovaria, tipicamente exigindo
~12 % mais momento resistente (33,94 contra 30,2 kN·m no caso do sanity check).
O memorial já imprime o valor que o índice teria com α = 1,2, de modo que o
engenheiro enxerga a margem que está deixando na mesa e pode decidir por fora.

*Quem responde destrava o quê:* um "sim, use 1,2" vira entrada declarada (nunca
default silencioso) com o valor impresso no memorial, e obriga a implementar o
máximo sobre a elipse por varredura com refinamento declarado — mais um caminho
numérico a validar no GATE 3. Um "não" congela o comportamento da v12, que é o
conservador.

---

# RODADA 2026-09-03 (d) — backlog #13, rodada 4: extração do ELU de FORÇA CORTANTE (§17.4)

Rodada disparada pela decisão do usuário registrada em **V17**, alínea (c):
"autorizar uma rodada de a1 sobre 17.4 fecha a questão de vez". **V17 está
respondida na parte que cabia ao a1** — §17.4 foi extraído integralmente
(17.4.1 a 17.4.2.3), com a Emenda 1:2026, mais §18.3.3.2 e a definição de
elemento linear de §14.4.1. Ver `kb/clausulas.jsonl` e `kb/formulas.yaml`.

O que **não** foi resolvido, e é o que sobe: quatro pendências novas, **V19 a
V22**. Duas delas (V19 e V20) precisam de resposta **antes** de o a2 fechar a
v13, porque decidem o comportamento de um cálculo, não a redação de um aviso.

---

## V19 — θ do Modelo de Cálculo II é escolha do projetista, e o software não pode escolher por ele — PRIORIDADE ALTA (decide comportamento)

*Pergunta objetiva:* a NBR 6118:2023 oferece **dois** modelos de cálculo ao
cortante e não escolhe entre eles. O Modelo II tem, além disso, um parâmetro
livre: θ. O software deve (a) oferecer só o Modelo I, que não tem parâmetro
livre; (b) oferecer os dois, com o modelo e o θ como **entradas declaradas**; ou
(c) oferecer os dois e escolher θ por otimização?

*Trecho literal da fonte* (NBR 6118:2023, 17.4.2.3, p. impressa 138, lido por
visão em duas passadas):

> "O modelo II admite diagonais de compressão inclinadas de θ em relação ao eixo
> longitudinal do elemento estrutural, com θ variável livremente entre 30° e 45°.
> Admite ainda que a parcela complementar V_c sofra redução com o aumento de
> V_Sd."

E, no Modelo I (17.4.2.2, p. 136):

> "O modelo I admite diagonais de compressão inclinadas de θ = 45° em relação ao
> eixo longitudinal do elemento estrutural e admite ainda que a parcela
> complementar V_c tenha valor constante, independentemente de V_Sd."

*Limites que a Norma permite, transcritos e não escolhidos:*
`30° ≤ θ ≤ 45°` (17.4.2.3) e `45° ≤ α ≤ 90°` (17.4.1.1.5, mantido pelo
Modelo II). A Norma **não** dá critério de escolha, **não** recomenda valor e
**não** manda otimizar. Em 17.5.1.1 (torção), com o mesmo intervalo, ela usa a
palavra **"arbitrada pelo projeto"** — o que confirma a leitura.

*Leitura proposta pelo a1 (não é decisão):* **(b)**, e por analogia direta com
ℓ_e, que já é entrada declarada no pilarete pela mesma razão. A escolha de θ
**não é neutra**: θ menor aumenta V_sw e diminui V_Rd2 — escolher θ é escolher o
resultado. A opção (c) é a perigosa: "otimizar θ" significa o software procurar
o valor que faz a peça passar, o que é exatamente o oposto de verificar.

*Impacto se a leitura estiver errada:* se a resposta for (a), perde-se alcance
(o Modelo II costuma dar armadura menor) sem perder segurança. Se for (c), o
software passa a escolher a favor do projeto — inaceitável pela doutrina do
repositório.

*Propriedade útil, seja qual for a resposta:* em θ = 45° e α = 90° os dois
modelos **coincidem** em V_Rd2 (0,54·0,5 = 0,27). É teste de fronteira pronto
para o a7.

---

## V20 — Qual f_ctk, e qual N_Sd? Duas lacunas do próprio texto de §17.4 que mudam o número — PRIORIDADE ALTA (decide comportamento)

*Pergunta objetiva:* dois pontos de §17.4 usam símbolos que a própria Norma não
fecha, e nos dois o software não pode escolher sozinho.

**(1) f_ctk sem sufixo.** 17.4.1.1.2-c) exige, para dispensar a armadura mínima
em pilar, que "em nenhum ponto deve ser ultrapassada a tensão f_ctk". Mas 8.2.5
define `f_ctk,inf = 0,7 f_ct,m` e `f_ctk,sup = 1,3 f_ct,m`; **`f_ctk` puro não
existe** em 8.2.5. A diferença entre os dois é de **86 %**.

*Trecho literal* (NBR 6118:2023, 17.4.1.1.2-c), p. 134, leitura visual):

> "c) os pilares e elementos lineares de fundação submetidos predominantemente à
> compressão, que atendam simultaneamente, na combinação mais desfavorável das
> ações em estado-limite último, calculada a seção em estádio I, às condições
> seguintes: — em nenhum ponto deve ser ultrapassada a tensão f_ctk;
> — V_Sd ≤ V_c, sendo V_c definido em 17.4.2.2."

**(2) γ_f = 1,0 dentro de M_0.** A majoração `V_c = V_c0(1 + M_0/M_Sd,máx) ≤
2 V_c0` é a **única** interação N–V que a Norma escreve para §17.4, e o M_0 dela
é definido como o momento que anula uma tensão "calculada com valores de γ_f e
γ_p iguais a **1,0** e 0,9". Ou seja, o N_Sd que entra em M_0 **não é** o N_d
majorado da combinação — enquanto M_Sd,máx, no denominador da mesma fração, é de
**cálculo**. Usar N_d majorado no numerador MAJORA V_c e é do lado **INSEGURO**.
A Norma não diz como conciliar as duas ponderações na mesma fração.

**(3) Bônus da mesma família:** W_1 é "o módulo de resistência na fibra mais
tracionada". Em seção retangular de pilar sob flexão **oblíqua** há duas fibras
candidatas, uma por direção, e a Norma não diz qual usar nem se a verificação de
cortante é feita por direção. `NAO_DECLARADO_NA_FONTE`.

*Leitura proposta pelo a1 (não é decisão):* nas três, adotar o lado
conservador e **declará-lo no memorial como interpretação, com o item citado**:
f_ctk,inf em (1); N_Sd com γ_f = 1,0 em (2), como a Norma escreve, e não o N_d;
e, em (3), o **menor** W_1 entre as duas direções. Nenhuma das três pode virar
constante silenciosa no código.

*Impacto se a leitura estiver errada:* em (1), usar f_ctk,sup dispensaria
armadura mínima em pilarete que a Norma manda armar — lado inseguro. Em (2),
usar N_d majorado infla V_c — lado inseguro. Em (3), o W_1 maior infla M_0 —
lado inseguro. **As três erram para o mesmo lado**, e é por isso que a
prioridade é ALTA.

---

## V21 — O pilarete pode não ser "elemento linear", e §17.4 só se aplica a elementos lineares — PRIORIDADE ALTA (lacuna nova, de citação normativa)

*Pergunta objetiva:* §17.4 se aplica a **pilares** — isso está resolvido e é
melhor do que se esperava (ver abaixo). Mas se aplica a um pilarete **curto**?

*O que a Norma fornece, e fecha:* a aplicação de §17.4 a pilar **não é
interpretação**. Há remissão nominal e expressa em 17.4.1.1.2-c), que escreve
"os pilares e elementos lineares **de fundação**". E 14.4.1.2 define pilar como
elemento linear. A pergunta 3 da rodada ("§17.4 se aplica sem ressalva a
pilares?") está respondida: **aplica-se, com remissão explícita**.

*O que a Norma não fornece, e é a lacuna nova:* a ressalva não está em §17.4 —
está três Seções antes.

*Trecho literal* (NBR 6118:2023, 14.4.1, p. impressa 83, leitura visual):

> "14.4.1 Elementos lineares. São aqueles em que o comprimento longitudinal
> supera em pelo menos três vezes a maior dimensão da seção transversal, sendo
> também denominados barras."

Um pilarete de fundação é, por uso, curto. Para seção 30 × 30 cm o limiar é
**90 cm** de altura; para 40 × 40 cm, **120 cm**. Abaixo disso o elemento não
satisfaz 14.4.1 e, pela letra da Norma, **§17.4 não lhe é aplicável** — nem
17.4.1.1.2-c), que é a própria dispensa. E 17.4.1 exclui expressamente
"elementos de volume", sem definir o que são. A Seção 21.1 manda os elementos
que "por sua forma ou proporções caracterizam uma descontinuidade generalizada"
para a **Seção 22**, que trata vigas-parede, consolos, dentes Gerber, sapatas,
blocos e pilares-parede — e **não** trata pilarete, pedestal nem pilar curto de
fundação (busca negativa já registrada).

*Atenção, porque é fácil confundir:* esta checagem é **diferente** de
λ ≤ λ₁ (15.8.2). λ₁ decide se os efeitos de 2ª ordem podem ser dispensados;
14.4.1 decide a **classe do elemento**. Um pilarete pode passar em 15.8.2 e
ainda assim não ser um elemento linear. Nenhuma regra do ruleset v12 verifica
14.4.1.

*Leitura proposta pelo a1 (não é decisão):* o a2 tem três saídas, e nenhuma é
óbvia — (a) exigir ℓ ≥ 3·max(b,h) e **recusar** fora disso, citando 14.4.1;
(b) aplicar §17.4 assim mesmo, declarando no memorial que é **interpretação** e
que a Norma não classifica o elemento; (c) aplicar §17.4 e **não** dizer nada,
que é a opção que este registro existe para impedir.

*Impacto se ignorado:* o memorial cita §17.4 como base de uma verificação em um
elemento que a própria Norma não classifica como elemento linear. É citação
normativa incorreta — o tipo que a auditoria pega e que nenhum teste numérico
detecta.

---

## V22 — A interação N–V não tem contraprova de terceiros no acervo — PRIORIDADE MÉDIA (validação)

*Pergunta objetiva:* esta rodada trouxe, pela primeira vez neste backlog, um
exemplo resolvido de terceiros (Bastos, viga alavanca, p. impressas 85-86 —
`kb/exemplos.yaml`, `BASTOS-1.13-viga-alavanca-cortante-modelo-I`). Ele amarra
numericamente V_Rd2, A_sw, A_sw,mín e os espaçamentos de 18.3.3.2. Mas é
**flexão simples**. O que valida a parte que só existe no pilarete?

*O que fica sem caso externo, e são exatamente as três coisas novas:*
1. a majoração `V_c = V_c0(1 + M_0/M_Sd,máx) ≤ 2 V_c0` da flexo-compressão;
2. o Modelo II com θ arbitrado (a Tabela A-5 do Bastos existe, mas **nenhum
   exemplo resolvido da apostila a usa**);
3. a exceção de 17.4.1.1.2-c) para pilares (f_ctk em estádio I e V_Sd ≤ V_c).

*Propriedades internas que o a1 sugere ao a7 — não são requisito normativo:*
- **teto**: com M_Sd,máx → 0, V_c deve travar em exatamente 2·V_c0. Um teste de
  mutação que remova o teto tem de quebrar;
- **fronteira dos modelos**: V_Rd2(II) em θ = 45°, α = 90° deve dar
  **exatamente** V_Rd2(I);
- **degeneração**: com N = 0 e flexão simples, V_c deve valer V_c0 e o resultado
  tem de reproduzir o caso do Bastos dentro de 2 % (o autor arredonda 0,3549
  para 0,35 em V_Rd2, e o caso passa a **0,1 kN** da fronteira de 0,67·V_Rd2 —
  não usar este caso como teste de fronteira sem declarar o arredondamento);
- **amarração cruzada**, e esta é a melhor fixture do acervo: o V_Sd,mín =
  0,101·b_w·d da Tabela A-4 do Bastos foi reproduzido por este extrator a partir
  das expressões literais da Norma, resolvendo A_sw(V) = A_sw,mín, e fecha na
  terceira casa (0,1011). Um único número de terceiros que amarra 17.4.1.1.1,
  17.4.2.2 e o teto de 435 MPa de f_ywd.

*Quem responde destrava o quê:* um caso de teste fornecido por engenheiro
humano para pilar sob N + V fecharia (1) e (3). Sem ele, o GATE 3 valida a
interação N–V só por propriedade interna, e isso precisa estar dito no relatório
antes, não depois.

---

# RODADA 2026-09-04 — a2-verificador, GATE 1 do backlog #13 (ruleset v13)

Esta seção é escrita pelo **a2**, não pelo a1. Ela FECHA V20 e V21 e abre V23 e
V24. **Nenhuma das decisões abaixo é decisão humana** — foram tomadas pelo a2
com a autoridade explicitamente delegada no despacho desta rodada, e estão
assim registradas para que ninguém as leia como aprovação do usuário. O
engenheiro que assina a ART pode reverter qualquer uma delas; o que não pode
acontecer é elas passarem despercebidas.

Doutrina aplicada, nas duas:
- **(a)** recusar é melhor que extrapolar ou aproximar em silêncio, quando a
  aplicabilidade normativa é ambígua;
- **(b)** quando a ambiguidade é de símbolo ou de composição de fórmula,
  resolver pelo lado **conservador**, documentando a escolha como interpretação
  declarada.

---

## V21 — FECHADA PELO a2 em 2026-09-04: duas faixas, e recusa dura na de baixo

**Decisão.** A guarda `razao_14_4_1 = ell / máx(b,h)` (NBR 6118:2023, 14.4.1,
p. 83) passa a ser verificada, o que **nenhuma regra da v11 nem da v12 fazia**.

- **FAIXA A — razão ≥ 3,0:** §17.4 é aplicável. O software emite veredito de
  **ELU COMPLETO (N+M+V)**, com o nome "ELU de solicitações NORMAIS (17.2.1) e
  ELU de FORÇA CORTANTE (17.4.2.1)".
- **FAIXA B — razão < 3,0:** §17.4 é **RECUSADO**. Sem cálculo, sem número, sem
  V_Rd de espécie alguma, sem "prosseguir mesmo assim". A mensagem cita a razão
  obtida, o limite 3,0, o valor 3·máx(b,h) que faltou, a lista de exclusões de
  17.4.1 ("elementos de volume, lajes, vigas-parede e consolos curtos") e o
  silêncio da Seção 22 sobre pilarete/pedestal/pilar curto de fundação.
  O veredito volta a ser o **escopado** da v12 — só solicitações normais — com
  duas frases novas e obrigatórias no memorial.

**Por que §17.2 NÃO é recusado junto, e por que isso é assimetria da FONTE e não
conveniência do agente.** §17.4 traz uma lista **expressa** de exclusões, toda
ela de elementos atarracados e de regiões de descontinuidade, e assenta
declaradamente num modelo de **treliça de banzos paralelos ao longo do
elemento** — modelo de elemento, região B. §17.2 não traz lista de exclusão
alguma, e 17.2.1 declara estabelecer critérios "para a determinação dos esforços
resistentes das **seções** de vigas, **pilares** e tirantes": é resistência de
seção, com hipóteses de seção (17.2.2). Manter §17.2 na FAIXA B **continua sendo
interpretação** — a Seção 17 inteira se intitula para elementos lineares — e
está declarada como tal no memorial. O a2 escolheu não recusar §17.2 porque isso
removeria, sem base normativa *para a remoção*, uma capacidade já certificada na
v12, e porque a alternativa adotada não produz nenhum número novo.

**O achado que muda a expectativa sobre a feature, e é o que o despacho pediu
que fosse registrado com precisão.** No caso `ENGASTADO_BASE_LIVRE_TOPO`
(ℓ_e = 2ℓ) e sob M_1d,mín — onde REQ-PILARETE-13(1) já havia provado que
λ₁ = 35 exatamente —, λ < λ₁ exige ℓ/b_mín < 35/(2√12) = **5,052**. Combinando
com 14.4.1 (ℓ ≥ 3·h_máx), as duas fronteiras só coexistem se

    h_máx / b_mín < 5,052/3 = 1,684

e, mesmo então, só na janela `3·h_máx ≤ ℓ < 5,052·b_mín`. Consequências
verificadas:

| seção | h/b | janela de ℓ que satisfaz λ<λ₁ **e** 14.4.1 |
|---|---|---|
| 30×30 | 1,00 | [0,90 ; 1,515) m — confortável |
| 25×40 | 1,60 | [1,20 ; 1,263) m — 6 cm de folga |
| 20×40 | 2,00 | **VAZIA** — nenhuma altura satisfaz as duas |

A seção 20×40 é a mesma do teste (11) de REQ-PILARETE-13. Com momento real
maior que M_1d,mín, λ₁ sobe (até 90) e a janela alarga; com
`VINCULADO_DOIS_EXTREMOS` (ℓ_e = ℓ) o limite passa a ℓ/b_mín < 10,10 e
h_máx/b_mín < 3,37. **A FAIXA B não é caso de borda: é o pilarete robusto e
baixo, que é o caso de uso central desta feature.**

**O que o usuário pode querer mudar, e onde.** Se preferir que a FAIXA B recuse
*tudo* — inclusive §17.2 —, é uma linha em REQ-PILARETE-17, não uma reescrita: a
guarda já existe e já classifica. O efeito seria tornar o software inutilizável
para pilaretes baixos e robustos, e é por isso que o a2 não escolheu esse
caminho sozinho.

**Registro em ruleset v13:** regra `NBR6118-14.4.1-elemento-linear-classificacao`,
derivação `DER-NBR6118-14.4.1-faixa-B-recusa-do-cortante`, requisitos
`REQ-PILARETE-16` (reescrito) e `REQ-PILARETE-17` (novo).

---

## V20 — FECHADA PELO a2 em 2026-09-04: as três ambiguidades de M_0, todas pelo lado conservador

**(1) `f_ctk` sem sufixo em 17.4.1.1.2-c) → `f_ctk,inf`.**
Conferido por leitura visual do a2 na p. impressa 134: o símbolo aparece mesmo
sem sufixo no texto impresso, não é falha de extração. 8.2.5 define apenas
`f_ctk,inf = 0,7·f_ct,m` e `f_ctk,sup = 1,3·f_ct,m` (razão 1,857 — os "86 %" da
fonte conferem). Adotado o **inferior**: é o limite mais restritivo, torna a
dispensa da armadura mínima mais difícil de obter e arma o pilarete em mais
casos. Vai literal no memorial como interpretação declarada.
*Impacto se a leitura estiver errada:* o software exige armadura transversal
mínima em pilaretes que a Norma dispensaria — perda de economia, nunca de
segurança.

**(2) O `N` do numerador de M_0 é o da combinação com γ_f = 1,0.**
Aqui a leitura **literal** e a **conservadora coincidem**, e a literal é
decisiva: o texto da p. 137, lido palavra a palavra, diz "sendo essa tensão
calculada com valores de γ_f e γ_p iguais a 1,0 e 0,9, respectivamente". A mesma
alínea explica *por que* os momentos das forças normais ficam fora do numerador
("pois são considerados em M_Sd,máx") — isto é, a mistura de níveis de
ponderação dentro da fração é a repartição que o próprio item declara, e não
cabe ao software "corrigi-la" majorando o numerador. Usar N_d infla M_0, infla
V_c e é do lado **inseguro**.
Duas consequências operacionais, e a segunda é a que importa:
- `N_(γ_f=1,0)` é **entrada declarada**, campo próprio. **Sem ela o software NÃO
  majora** (V_c = V_c0).
- É **proibido** obtê-la dividindo N_d por um γ_f suposto. O software não
  conhece a composição da combinação (repartição permanente/variável,
  coeficientes ψ) e 1,4 não é necessariamente a razão efetiva entre os dois
  níveis. Uma "conversão automática" seria um número inventado com aparência de
  cálculo.

**Achado que mudou a estratégia de teste (e que a sessão anterior não tinha
visto):** no caso típico, em que M_Sd,máx = M_1d,mín, **as duas leituras estouram
o teto de 2·V_c0 e dão o mesmo número** (118,7 kN na geometria de referência).
O erro fica invisível exatamente onde ele mais aconteceria. Foi preciso
construir um caso com M_Sd,máx maior (60 kN·m) para que a diferença apareça:
94,63 kN contra 108,77 kN, +14,9 %. Esse caso virou teste **obrigatório**
(REQ-PILARETE-19(4)).

**(3) `W_1` sob flexão oblíqua → a razão M_0/M_Sd,máx menor entre os dois planos.**
O pilarete está *sempre* sob flexão oblíqua, mesmo sem momento aplicado, porque
M_1d,mín é obrigatório nas duas direções e 16.3 proíbe dimensionar pilar à
compressão centrada. Calcula-se `r_x` e `r_y` **emparelhados por plano**
(W_1x com M_Sd,máx,x; W_1y com M_Sd,máx,y) e adota-se o **menor** — que dá o
menor V_c e mais estribo. O emparelhamento por plano é parte da decisão: cruzar
o W_1 de um plano com o M_Sd,máx do outro daria uma razão que não corresponde a
estado nenhum.
Medido na geometria 25×40 (a única classe não quadrada que satisfaz as duas
fronteiras de V21): V_c = 103,7 kN pela fibra conservadora contra 112,3 kN pela
outra, 8,3 % de diferença. **Em seção quadrada a diferença é exatamente zero** —
um conjunto de testes só com 30×30 não prova nada aqui.

**Registro em ruleset v13:** regras
`NBR6118-17.4.1.1.2-c-excecao-dos-pilares-e-o-f-ctk-sem-sufixo` e
`NBR6118-17.4.2.2-modelo-I-VRd2-Vsw-Vc`; derivações
`DER-NBR6118-17.4.2.2-M0-nivel-de-carregamento` e
`DER-NBR6118-17.4.2.2-W1-fibra-mais-tracionada`.

---

## V23 — "predominantemente à compressão" não é quantificado em lugar nenhum — PRIORIDADE MÉDIA (limita alcance, não segurança)

*Pergunta objetiva:* 17.4.1.1.2-c) dispensa a armadura transversal mínima nos
"pilares e elementos lineares de fundação submetidos **predominantemente à
compressão**". A NBR 6118:2023 não quantifica "predominantemente" em nenhum
ponto de §17.4 — nem por excentricidade relativa, nem por razão M/(N·h), nem por
domínio de deformação.

*Trecho literal* (p. impressa 134, leitura visual do a2): "os pilares e
elementos lineares de fundação submetidos predominantemente à compressão, que
atendam simultaneamente, na combinação mais desfavorável das ações em
estado-limite último, calculada a seção em estádio I, às condições seguintes".

*Comportamento congelado na v13, que é o conservador:* o software só considera a
dispensa quando a força normal for de **compressão em todas as combinações
verificadas**, e mesmo assim registra no memorial que "predominantemente" não é
quantificado pela Norma. Em qualquer outro caso **não dispensa** — exige
rho_sw,mín de 17.4.1.1.1.

*Impacto se a leitura estiver errada:* o software arma a mais. Nunca a menos.
Um "sim, quantifique" (por exemplo, por e = M/N ≤ h/6, núcleo central) destrava
economia de estribo em pilaretes muito comprimidos, ao custo de introduzir um
limiar que a Norma não escreve — exatamente o tipo de constante inventada que
este pipeline existe para impedir. Recomendação do a2: **não** quantificar sem
decisão humana registrada.

---

## V24 — cortante BIAXIAL: a Norma dá interação para momento e não dá para cortante — PRIORIDADE MÉDIA (recusa congelada, alcance limitado)

*Pergunta objetiva:* quando H_x ≠ 0 **e** H_y ≠ 0 simultaneamente na base do
pilarete, há duas cortantes agindo em planos perpendiculares. §17.4 é escrito
para **um** V_Sd atuando no plano de b_w·d, e a Norma não fornece regra de
interação entre as duas.

*Evidência de que a omissão não é descuido:* para os **momentos** a Norma
fornece a interação oblíqua explícita (17.2.5, com o expoente α). Para o
**cortante**, nada — em §17.4 inteiro não há uma linha sobre duas direções.

*Comportamento congelado na v13:* **RECUSA** do cortante quando as duas
componentes declaradas são não nulas, com mensagem citando 17.4.2.1 e 17.2.5 (o
que existe para momento e não existe para cortante). É proibido compor
`√(V_x² + V_y²)`, somar linearmente, ou verificar cada direção isoladamente como
se fossem independentes. **Sem tolerância numérica**: o gatilho é "as duas
componentes declaradas não nulas", pelo mesmo motivo de V13 — não há base
normativa para um limiar de "H_y desprezível" e inventá-lo seria exatamente o
que aquela decisão recusou.

*Impacto se ignorado:* qualquer composição inventada dá kN e passa por toda a
checagem dimensional; nenhuma delas tem respaldo normativo, e a mais "natural"
(verificar cada direção isoladamente) é a mais **insegura**, porque ignora a
concomitância.

*O que destrava:* uma decisão humana registrada que autorize uma composição
declarada (por exemplo, verificação por direção com uma interação linear
declarada como hipótese do projeto), ou a limitação formal do escopo a cortante
uniaxial. Enquanto não houver, o software recusa — e recusar não é bug.

---

## V22 — segue ABERTA (validação, não comportamento)

A situação melhorou: esta rodada trouxe a primeira contraprova de terceiros do
backlog e o a2 **reproduziu quatro constantes** da Tabela A-4/A-5 do Bastos a
partir das expressões literais da Norma, sem olhar a tabela — 0,35487 vs 0,35;
2,5543 e 0,16938 vs 2,55 e 0,17; 0,10093 vs 0,101; 0,70974 vs 0,71. O terceiro
desses números (V_Sd,mín) amarra, sozinho, rho_sw,mín de 17.4.1.1.1, V_c0 de
17.4.2.2 e o teto de 435 MPa de f_ywd.

**Continuam sem caso externo nenhum**, e são as três coisas novas: a majoração
de V_c na flexo-compressão, o Modelo II com θ arbitrado em serviço, e a exceção
de 17.4.1.1.2-c) para pilares. O a7 **não pode** declarar confiança ALTA nessas
três com base só em propriedade interna. É matéria de GATE 3, não bloqueia o
GATE 1.

---

## Correções devolvidas ao a1 (não bloqueiam a v13)

1. **Página de 18.3.3.2 errada em `kb/`.** `kb/formulas.yaml` e
   `kb/clausulas.jsonl` registram "página 150 (PDF 167-168)". PDF 167 é a
   impressa **149** (item 18.3.2.4) e não contém 18.3.3.2. O item começa na
   impressa 150 (PDF 168) e **todos** os números — 0,67; 0,20; 0,6d;
   300/200/800/350 mm — estão na impressa **151** (PDF 169). O ruleset v13 grava
   "150-151", lido diretamente pelo a2. Nenhum valor foi afetado; é defeito de
   rastreabilidade e precisa ser corrigido em `kb/`.
2. **Falso positivo do próprio a2, registrado de propósito.** Numa primeira
   leitura o hash de `ACERVO-BUSCA-NEG-exemplo-de-cortante-em-pilar` pareceu
   truncado (32 caracteres). Reconferido lendo o campo direto do JSONL, ele tem
   os 64 — o corte era do buffer de saída da ferramenta de inspeção. Fica escrito
   porque um defeito de rastreabilidade **alegado sem reconferência** vale tanto
   quanto um defeito real ignorado. Varredura completa na sequência: todas as
   entradas de `kb/clausulas.jsonl` têm hash de 64 caracteres, exceto quatro
   registros de busca negativa em formato antigo (hash seguido de explicação em
   texto), sem efeito e não reabertos.
3. **Defeito no trabalho do próprio a2 (sessão anterior), corrigido nesta.** A
   fixture de estribo da seção 8 de `tools/checar_dimensoes.py` usava
   A_sw/s = 0,20 cm²/cm com o comentário "2 φ 5,0 c/20 cm", que dá
   0,0196 cm²/cm — fator 10, e V_sw saía 201 kN num pilarete 30×30, valor
   implausível. Corrigido para 2 φ 5,0 c/12,5 cm (0,03142 cm²/cm, o menor
   arranjo que satisfaz rho_sw,mín), com V_sw = 31,59 kN. Foi o **sanity check
   numérico** (cascata §4) que pegou o que a análise dimensional não pegaria.

---

# RODADA 2026-09-08 (ruleset versão 14) — a TELA do pilarete (backlog #13, rodada 5)

Doze requisitos de interface novos (`requisitos_para_a3`, REQ-UI-PILARETE-01 a
-12). Nenhuma regra, derivação ou prática foi tocada. Mas a leitura adversarial
de `DadosDoPilarete`, feita para escrever esses requisitos, encontrou uma lacuna
do NÚCLEO — e ela é do lado inseguro, em código 100 % aprovado (GATE 1/2/3).

## V25 — Três declarações redundantes do pilarete não são cruzadas — PRIORIDADE ALTA (lado INSEGURO, código aprovado)

**Pergunta objetiva.** REQ-PILARETE-09 mandou cruzar o cobrimento declarado com
as posições das barras, e o núcleo o faz. Restam três pares com a mesma
estrutura e nenhum cruzamento: (1) `BarraLongitudinal.area` × `phi_longitudinal_mm`;
(2) `numero_de_barras` × `len(barras)`; (3) `espacamento_entre_eixos_mm` × as
posições declaradas. O cruzamento de (1) e (2) deve entrar como está proposto em
REQ-PILARETE-20 — recusa assimétrica em (1), igualdade em (2) —, sabendo que
implementá-lo **invalida as aprovações de A6 e A7 do backlog #13**? E qual é o
desenho de (3), cujo número serve a dois limites de sinal contrário?

**Trecho literal da fonte (o princípio já aprovado), `geometria.py`,
`exigir_cobrimento_consistente_com_as_barras`:**

> "DUAS FONTES DE VERDADE PARA A MESMA GRANDEZA FÍSICA, e é por isso que esta
> guarda existe. […] Sem cruzamento, os dois canais NUNCA SE ENCONTRAM […] Este
> é o mesmo padrão de guarda de `verificar_estribos` para (d_util, V_Sd,
> V_Rd2): dados que descrevem a mesma coisa chegam coerentes ou não chegam."

**Leitura proposta pelo a2.** O princípio citado já vale para os três pares
restantes — a implementação é que ficou incompleta. Guarda de (1) assimétrica,
recusando só quando `barra.area` excede π·φ²/4 (o lado que infla A_s e M_Rd),
o que aceita de graça o arredondamento comercial conservador (2,00 cm² para
φ 16 mm, cuja área exata é 2,0106 cm²). Guarda de (2) por igualdade. Guarda de
(3) a desenhar pelo a5 e reconferir pelo a2.

**Impacto se a leitura estiver errada / medido por execução.** Geometria A dos
próprios testes (30×30, C25, CA-50, N_d = 1000 kN, 4 barras, d' = 5,8 cm,
φ **declarado** 16 mm), declarando nas barras a área de φ 25 mm:

| M_Sd,x = M_Sd,y | I_A honesto | I_A com área inflada | veredito |
|---|---|---|---|
| 36 kN·m | 1,1257 | 0,6978 | **NÃO ATENDIDO → ATENDIDO** |
| 60 kN·m | 1,8762 | 1,1630 | NÃO ATENDIDO nos dois |

Todo o detalhamento continua "atende" nos dois casos, porque lê o φ declarado
(A_s = 19,64 cm² é 2,18 % de A_c, longe dos 8 % de 17.3.5.3.2). **Nenhuma
checagem dimensional pega**: área é m² nas duas leituras. É o mesmo modo de
falha do cruzamento de cobrimento, que foi defeito ALTA da rodada 2 do GATE 2
desta mesma feature.

**Contenção já feita, e o que ela não cobre.** REQ-UI-PILARETE-06 torna (1) e
(2) inalcançáveis a partir da tela: uma bitola só, área vinda de `area_barra()`
do núcleo, contagem vinda de `len(barras)`, sem campo de área nem de número de
barras. Isso fecha o caminho que passa pela interface e **não fecha a lacuna**:
qualquer outro chamador — teste, script, integração futura — continua exposto.
(3) não é contível pela tela, porque cruzá-lo exige aritmética sobre as posições
que a UI não pode fazer (CLAUDE.md regra 4); fica com aviso obrigatório ao lado
do campo, tratado como veto pelo a6 se ausente.

**Não bloqueia a v14**, que só especifica tela. Bloqueia declarar o backlog #13
concluído no núcleo.

## Registro de decisão do a2 nesta rodada (não é pendência humana)

Duas assimetrias de ramo condicional foram encontradas no núcleo e resolvidas
**do lado da tela**, sem pedir mudança de código: com
`ENGASTADO_BASE_LIVRE_TOPO`, `ell_e_declarado`/`ell_0` são silenciosamente
ignorados (`comprimento_equivalente` devolve 2·ell antes de olhá-los); na FAIXA
B, os seis campos de cortante são silenciosamente ignorados
(`verificar_pilarete` nem chama `cortante.verificar`). O núcleo só protege a
terceira transição (Modelo I com θ preenchido → recusa). Não é defeito do
núcleo: ignorar entrada de um ramo não tomado é legítimo. É defeito **de tela**
exibir um valor que não teve efeito, e por isso REQ-UI-PILARETE-04 obriga a
esvaziar o ramo abandonado e enviar `None`.

---

# RODADA 2026-09-08 (ruleset versão 15) — reconferência de REQ-PILARETE-20 sobre o commit `1861586` (backlog #13, rodada 6)

## V25 — FECHADA PELO a2 em 2026-09-08: os dois desenhos do a5 RATIFICADOS, com um defeito NOVO devolvido

**O que estava aberto.** REQ-PILARETE-20 deixou dois pontos explicitamente
condicionados a reconferência do a2: a alínea (c) — o desenho do cruzamento de
espaçamento, cujo número serve a **dois limites de sinal contrário** — e a
escolha entre admitir φ por barra ou **recusar** bitolas mistas. O a5
implementou os dois no commit `1861586`. Esta é a decisão do a2 sobre eles.

### Ponto 1 — piso pelo DECLARADO, teto pelo MAIOR REAL: **RATIFICADO**

**Item normativo confirmado, e NÃO é o que o despacho supunha.** Quem rege é
**18.4.2.2 "Distribuição transversal"** (NBR 6118:2023, p. impressa 153 = PDF
p. 171), não 18.3.3.2 — este último é espaçamento de **estribos** por cortante.
Conferido por extração direta da página com a decodificação do CMap deslocado
(cada caractere +3): a página traz os dois limites, um em cada parágrafo.

> "O espaçamento mínimo livre entre as faces das barras longitudinais, medido
> no plano da seção transversal, fora da região de emendas, deve ser igual ou
> superior ao maior dos seguintes valores: 20 mm; diâmetro da barra, do feixe
> ou da luva; 1,2 vez a dimensão máxima característica do agregado graúdo.
> […] Esses valores se aplicam também às regiões de emendas por traspasse das
> barras."

> "O espaçamento **máximo** entre eixos das barras, ou de centros de feixes de
> barras, deve ser menor ou igual a duas vezes a menor dimensão da seção no
> trecho considerado, sem exceder 400 mm."

**Leitura.** Os dois sujeitos gramaticais são **grandezas reais da peça**: o
"espaçamento mínimo livre" e o "espaçamento **máximo** entre eixos". A Norma
não conhece "espaçamento declarado" — declarar é invenção do software. Logo:

- o **teto** tem de ler o **MAIOR espaçamento real**. É transcrição literal, não
  escolha de desenho; a leitura anterior (pelo declarado) era **transcrição
  errada** e do lado inseguro, e a mudança do a5 a corrige;
- o **piso** tem de ler o **MENOR espaçamento real**. O a5 lê o declarado — mas
  a guarda nova obriga `declarado ≤ menor real`, de modo que o valor usado é
  sempre `min(declarado, menor real)`.

**Portanto a assimetria não é assimetria: é um princípio único** — *cada limite
é verificado com o canal MAIS CONSERVADOR dos dois*. Teto por
`max(declarado; maior real)`, piso por `min(declarado; menor real)`. A única
assimetria verdadeira é **onde há RECUSA**, e ela tem razão: exigir
`declarado == maior real` recusaria toda seção retangular (as duas direções têm
espaçamentos diferentes por construção — 90×20 dá 784 mm e 84 mm), enquanto
exigir `declarado ≤ menor real` não recusa nenhuma seção legítima e fecha o
único lado em que o declarado pode ser **menos** conservador que a peça.

**Verificado por execução própria do a2** (não por releitura do relato do a5),
seção 90×20 cm, 4 barras φ16 nos cantos, d' = 5,8 cm, brita 19 mm:

| grandeza | valor | veredito |
|---|---|---|
| espaçamentos reais pelas posições | 784,0 mm e 84,0 mm | — |
| teto 18.4.2.2 = min(2·200; 400) | 400,0 mm | — |
| valor comparado com o teto (v15) | **784,0 mm** | **NÃO ATENDE** |
| valor comparado com o teto (v14) | 84,0 mm (declarado) | ATENDIA — era o buraco |
| piso, seção corrente: 84 − 16 = 68 mm ≥ 22,8 mm | 68,0 mm | ATENDE |
| piso, na emenda: 84 − 16 − 16 = 52 mm ≥ 22,8 mm | 52,0 mm | ATENDE |

Confirma as duas metades do que foi pedido: **o teto passa a pegar os 784 mm e
reprova**, e **o piso não é afetado** pela mudança (segue lendo o declarado,
84 mm, e atende nas duas verificações). Confirma também que a resposta certa é
**reprovação, não recusa**: excesso de espaçamento entre eixos é falta de barra
intermediária, defeito de **projeto**, não entrada fora de domínio.

### Ponto 2 — recusa de bitolas mistas: **RATIFICADO**

**Procurei a base normativa para o caminho alternativo (φ_equivalente) e ela
não existe.** O único diâmetro equivalente que a NBR 6118 define nesta matéria
está na mesma página 153 e é para **feixes**: "Para feixes de barras deve-se
considerar o diâmetro do feixe φ_n = φ√n" — feixe de barras **iguais**, não
seção com bitolas diferentes. Todo o resto do que consome φ fala de "**o**
diâmetro **da barra**", por barra: 18.4.2.1 (φ ≥ 10 mm e φ ≤ b_mín/8), o
espaçamento livre de 18.4.2.2, o ℓ_b de 9.3.2.1/9.5.2.3, o φ_t ≥ φ/4 de 18.4.3.
Não há, na Norma, autorização para reduzir um conjunto de bitolas a um número.
As opções honestas eram duas: **φ por barra** (mudança de API) ou **recusa**.
Recusar é a decisão certa, e é a doutrina já estabelecida no projeto (recusar >
aproximar sem fonte segura), a mesma de CA-60 em 18.4.3 e de cortante oblíqua.

**Confirmado que está registrado como limite de ESCOPO, não da Norma** —
verificado por execução, com 2φ16 + 2φ20 na mesma seção 30×30:
`RecusaForaDeDominio(parametro="áreas das barras (bitolas mistas)",
forca="escopo_desta_versao_nao_limite_da_norma")`, e a mensagem termina com
"É limite desta versão do software, não da Norma". A Norma **não proíbe**
bitola mista; o software é que ainda não sabe verificá-la. Correto.

**Uma correção de redação, e não é preciosismo.** O campo `fonte=` dessa mesma
recusa diz "ABNT NBR 6118:2023, 18.4.2.1 e 18.4.2.2, p. 153 — o piso de
φ ≥ 10 mm […] são verificados contra um φ ÚNICO". Isso atribui à Norma uma
frase que ela não escreve: a Norma verifica **por barra**; quem tem um φ único
é o software. O `forca` e a `sugestao` já dizem a verdade, mas o `fonte` de uma
recusa é citação de fonte e vai para o memorial. Devolvido ao a5 em
REQ-PILARETE-21(c).

### Defeito NOVO encontrado nesta reconferência — devolvido ao a5, não corrigido pelo a2

Reconferir "o maior espaçamento **real**" obrigou a auditar **como** o real é
medido, e `espacamentos_entre_eixos_pelas_barras` mede errado para um arranjo
que o núcleo aceita: ela projeta as barras em **camadas por eixo** e devolve as
diferenças entre camadas consecutivas. Uma barra **no interior** da seção cria
uma camada intermediária que **não reduz** o espaçamento entre barras vizinhas
ao longo de nenhuma face — mas reduz o número que a guarda calcula.

**Medido por execução pelo a2**, seção 90×40 cm, φ16, d' = 5,8 cm, teto = 400 mm:

| arranjo | maior espaçamento calculado | veredito do teto | espaçamento REAL na face |
|---|---|---|---|
| 4 barras nos cantos | 784,0 mm | NÃO ATENDE (certo) | 784 mm |
| 4 cantos **+ 1 barra no centroide** | 392,0 mm | **ATENDE** | **784 mm — segue violado** |

O arranjo de 5 barras é **simétrico nos dois eixos**, portanto passa a guarda de
`arranjo_simetrico()` de 17.2.5, e passou a verificação inteira: piso 126 mm e
110 mm (atende), teto "atende". A barra do centroide não está em face nenhuma e
não pode diminuir o vão entre as barras de canto de nenhuma das duas faces
longas. É o **mesmo modo de falha de V25** — o núcleo aceita uma declaração que
ele não sabe medir e o veredito vira para ATENDIDO — e do mesmo lado INSEGURO.

Não é regressão do commit `1861586`: na v14 esse caso já passava (o teto lia o
declarado). É **fix incompleto**: a direção está certa, a medição do "real" não
cobre todo o domínio que o núcleo aceita. O docstring do a5 declara o resíduo,
mas com uma frase **factualmente errada** — "um arranjo que não seja em anel
[…] está fora do que 18.4.2.2 descreve". 18.4.2.2 rege qualquer seção poligonal,
inclusive com barra interna; quem está fora do domínio é o **helper**, não o
arranjo. Declarar um resíduo não substitui recusá-lo (REQ-PILARETE-09).

Segundo achado, menor e do mesmo tipo, também devolvido: o resíduo que o próprio
a5 pediu para o a2 reconferir na alínea (a) **existe e é do lado inseguro na
folha de 18.4.2.1**. Medido: φ declarado 16 mm com todas as barras de área de
φ 8 mm passa, e `atende_phi_minimo = True` — barras reais de 8 mm aprovadas
contra um piso de 10 mm. Conservador em A_s, M_Rd, ℓ_b e espaçamento livre; do
lado errado exatamente no piso de φ. O conserto é o **mesmo princípio do
Ponto 1**: o piso de φ ≥ 10 mm lê o canal mais conservador, que é a **bitola
implícita pela área**; o teto φ ≤ b_mín/8 continua lendo o declarado.

Os três itens viraram **REQ-PILARETE-21** (`requisitos_para_a5`, ruleset v15).
O a2 **não corrige código** — auditou, devolveu.

**Consequência de processo.** O backlog #13 **não vai ao GATE 2 (a6) sobre o
commit `1861586`**: a função que o a6 revisaria é exatamente a que carrega o
buraco, e mexer nela depois da aprovação a invalidaria de novo (CLAUDE.md
regra 5). a5 fecha REQ-PILARETE-21, e só então a6.

---

# RODADA 2026-12-29 — a1: momentos fletores pelo modelo do Bastos (CEB-70 e áreas de influência)

O usuário autorizou criar no núcleo o cálculo de momentos "pelo modelo do
Bastos, por áreas de trapézios e retângulos". Esta rodada só extraiu a fonte:
14 cláusulas, 14 fórmulas e 4 exemplos `BASTOS-*`, todos
`SECUNDARIA_NAO_NORMATIVA`. Nada foi decidido aqui sobre aplicabilidade; as
questões abaixo são do a2. Números marcados "a1" são derivação deste extrator,
não da fonte.

## V26 — Triângulos e trapézios: o autor só os dá para sapata FLEXÍVEL com carga CENTRADA — PRIORIDADE ALTA (domínio, lado INSEGURO)

**Pergunta objetiva.** O software pode oferecer as áreas de influência fora
desse domínio (sapata rígida, ou com momento)? E, dentro dele, pode dimensionar
com um momento menor que o da face do pilar?

**Fonte.** Título de 1.6.8, "Sapata Flexível Sob Carga Centrada"; Exemplo 5:
"As fórmulas desenvolvidas são para sapata com carga centrada." Para sapata
rígida o autor usa o CEB-70 (Exemplos 1, 3 e 4) ou o Método das Bielas.

**Impacto medido (a1), sapata 300×220, pilar 100×20, N_d = 2.240 kN, em kN·cm:**

| critério | M_A | M_B |
|---|---|---|
| face do pilar, p uniforme | 37.333 | 50.909 |
| face do pilar, diagrama real do Exemplo 3 | 40.963 | 50.909 |
| CEB-70 (S1 a 0,15·a_p), diagrama real | 53.968 | 54.009 |
| retângulos, eqs. 1.51/1.52 | 56.000 | 56.000 |
| triângulos, eqs. 1.55/1.57 | 37.333 | **37.333** |
| trapézios, eq. 1.59 | 45.111 | **34.533** |

- Triângulo < face sempre que a_p < A/3 (idem b_p < B/3), por álgebra.
- O trapézio **não** é sempre menor que a face: em A ele fica acima, em B fica
  em 68 % dela. "Triângulo e trapézio dão menos que a face" vale em B, não em A.
- A NBR 6118 22.6.2.3-a, para sapata flexível, diz não ser possível admitir a
  tração uniforme na largura e pede avaliar a concentração junto ao pilar. O
  autor distribui uniformemente no Exemplo 5.

## V27 — Cortantes das eqs. 1.56, 1.57 e 1.60 têm erro de sinal NA FONTE — PRIORIDADE ALTA (lado INSEGURO)

**Fonte.** Linha intermediária: V_A = p·½(B + b_p)·½(A − a_p). Resultado
impresso: V_A = V_B = (N/4)(1 − b_p/B)(1 − a_p/A). Com p = N/(A·B), a primeira
dá (N/4)(1 **+** b_p/B)(1 − a_p/A). Lido duas vezes; o erro não é de leitura.

**Impacto (a1).** Exemplo 5: impresso 339,4 kN nas duas direções; correto pela
linha intermediária, V_A = 407,3 kN e, por analogia, V_B = (N/4)(1 + a_p/A)
(1 − b_p/B) = 678,8 kN, o dobro. A soma 2(407,3 + 678,8) + 67,9 (sob o pilar)
fecha os 2.240 kN.

**Pergunta.** Rejeitar as eqs. impressas? Adotar a forma corrigida, ou não
implementar cortante por este modelo? **O a7 não pode usar 339,4 kN como valor
esperado.**

## V28 — No momento por trapézios, a carga N/4 não é a da área do trapézio — PRIORIDADE ALTA (lado INSEGURO em uma direção)

O autor aplica N/4 no centro de gravidade de cada trapézio, mas o mesmo
trapézio, no cortante, recebe p·(B + b_p)(A − a_p)/4. No Exemplo 5: N/4 =
560 kN contra 407,3 (A) e 678,8 (B). Com a carga da própria área (a1), M_B seria
42.764 kN·cm no centro e já 39.596 na face, contra os 34.533 da eq. 1.59.
**Pergunta:** implementar a eq. 1.59 literal, a versão com a carga da área, ou
nenhuma?

## V29 — "Retângulos" são duas coisas diferentes na fonte — PRIORIDADE ALTA (decide o que construir; confirmar com o usuário)

1. Eq. 1.27 (CEB-70): retângulo x_A × B, momento na seção S1, dentro do pilar.
2. Eqs. 1.51/1.52 (Andrade): meia sapata, momento no CENTRO, M = N(A − a_p)/8.

A segunda é maior que a primeira quando A > 1,225·a_p (a1, carga centrada). Ela
não tem exemplo numérico na fonte, logo não há contraprova de terceiros para o
a7. O pedido do usuário diz só "trapézios e retângulos".

## V30 — Três formas de tratar a pressão com momento externo — PRIORIDADE ALTA (decide comportamento)

| onde | sapata | pressão adotada |
|---|---|---|
| Exemplo 3 | rígida, uma direção, sem tração | diagrama linear em A; média em B |
| Exemplo 4, enunciado | rígida, duas direções, com tração | máx(2/3·σ_máx; σ_méd), não usada |
| Exemplo 4, calculado | idem | tensão no meio da borda: (σ1+σ2)/2 em A, (σ1+σ3)/2 em B |
| Exemplo 5 | flexível, uma direção, sem tração | máx(0,8·σ_máx; (σ_máx+σ_mín)/2) |

A fonte não explica por que 2/3 num caso e 0,8 no outro. Impacto (a1): no
Exemplo 3, σ_ref daria M_A 8,5 % MENOR que o diagrama linear; no Exemplo 4,
2/3·σ_máx daria M_A 2,3 % menor. A regra do meio da borda ficou 12,6 % (A) e
10,8 % (B) acima do diagrama linear.
Não declarado na fonte: σ_méd com tração na base; vértice 2 ou 3 tracionado;
Exemplo 5 com tração ou dupla excentricidade; e tração em UMA direção (nenhum
exemplo).
**Pergunta:** integrar o diagrama real, que é o texto de 1.6.5.1 e a Figura
1.50, e dispensar as simplificações?

## V31 — Campo do CEB-70: faixa flexível e o que fazer fora dele — PRIORIDADE MÉDIA

h/2 ≤ c ≤ 2h. Pela NBR 6118 22.6.1, rígida equivale a c ≤ 1,5h; a faixa
1,5h < c ≤ 2h é flexível e está no campo do CEB-70. O texto de 1.6.5 não limita
o método a sapata rígida. O Exemplo 5 (c/h = 1,67) cai nela e o autor usa
Andrade. Acima de 2h: "viga ou placa"; abaixo de h/2: bloco, "não é aplicável".
**Pergunta:** qual método na faixa comum, e recusar fora do campo?

## V32 — Regras do CEB-70 que cruzam com a NBR 6118 — PRIORIDADE MÉDIA

- **Distribuição (eqs. 1.29/1.30)** × 22.6.4.1.1 (uniforme). O próprio autor não
  as aplica no Exemplo 1. Para a_p + 2h > A a eq. 1.30 passa de 1.
- **A_s = M_d/(0,85·d·f_yd)** × dimensionamento pela Seção 17. Erro "não
  ultrapassa 10 %", sem dizer para que lado nem até que x/d.
- **Mínimo de 1/5 entre as direções, d ≤ 1,5c, espaçamento de 10 a 20 cm:** sem
  item correspondente apontado na fonte. O autor viola o último (c/9 no Exemplo
  3, c/8 no Exemplo 5).
- **Peso próprio:** 1.6.5.1 manda excluir; o Exemplo 4 o inclui (K_maj = 1,1).
  A nota 20 admite incluir "a favor da segurança".

## V33 — As fontes primárias não estão no acervo — PRIORIDADE MÉDIA (rastreabilidade)

CEB, Bulletin 73 (1970); L.M. Santos (1984); C.P. Machado (1985); Andrade
(1989). Tudo aqui é CEB-70 e Andrade **segundo Bastos**. O memorial não pode
citar o CEB-70 como se tivesse sido lido. As eqs. 1.56 a 1.60 só se confirmam em
Andrade.

---

# RODADA 2026-12-29 — decisões do a2 sobre V26 a V33 (ruleset v17)

O usuário avisou que a apostila inverte sinais no cortante. As eqs. 1.26-1.27,
1.39-1.47 e 1.51-1.60 foram rederivadas por integração da pressão, nas duas
direções. Só 1.56, 1.57 (cortante) e 1.60 têm o sinal trocado. A linha
intermediária de 1.53 omite a largura, e a 1.47 não combina com o ângulo do
ábaco do Exemplo 4.

| item | decisão |
|---|---|
| V26 | Retângulos e trapézios só em sapata flexível, com excentricidade em no máximo uma direção e sem tração. Piso obrigatório: M_d nunca menor que o da face do pilar (NBR 6118, 14.3.1). |
| V27 | Forma impressa proibida. Cortante fora do método. |
| V28 | Eq. 1.59 literal, com o piso. A versão com a carga da área não está na fonte. |
| V29 | As duas leituras viram opções separadas: S1 do CEB-70 e áreas retangulares. |
| V30 | CEB-70 integra o diagrama real na área entre S1 e a borda; com tração, o diagrama reequilibrado. Retângulos e trapézios usam o critério do Exemplo 5. |
| V31 | CEB-70 vale de h/2 a 2h, inclusive na faixa flexível, com aviso. Fora, recusa. |
| V32 | Entram d ≤ 1,5c, só na flexão, e o mínimo de 1/5. Não entram z = 0,85d, concentração sob o pilar e peso próprio. |
| V33 | Citar só "segundo Bastos (2023)". |

As quatro questões abaixo não impedem a implementação: até a resposta, vale o
que está na coluna "hoje".

## V34 — Retângulos e trapézios com momento nas duas direções ou tração — decisão humana

**Pergunta.** Estender o critério do Exemplo 5 a esses casos?
**Fonte.** "Um critério simples é: p_d ≥ {0,8σ_máx ; (σ_máx + σ_mín)/2}", num
exemplo com momento em uma direção e base comprimida.
**Hoje.** Recusa. **Leitura proposta.** Duas direções sem tração: aceitar, com
σ_máx no vértice, porque o piso protege. Tração: manter a recusa.
**Se errada.** A fonte passa a responder por um caso que não tratou.

## V35 — O dimensionamento automático nunca entrega sapata flexível — decisão humana

**Pergunta.** Os métodos de áreas devem servir também à sapata rígida, ou o
automático deve poder propor sapata flexível?
**Hoje.** Só funcionam com a geometria imposta e h menor que o limite de
rigidez. No automático, sempre recusa.
**Leitura proposta.** Manter. Se quiser os retângulos em sapata rígida, o valor
é seguro (nunca menor que a face, com carga centrada) e igual ao do tirante
N(a − a_p)/8, mas o memorial teria de dizer que o uso é do software.

## V36 — Piso: valor do software ou só o do equilíbrio — decisão humana

**Pergunta.** Com excentricidade, o piso deve ser o momento da face calculado
pelo software (faixa mais comprimida) ou o do equilíbrio (média na largura)?
**Hoje.** O do software: nenhuma opção dá menos que o padrão.
**Impacto.** Exemplo 5, direção B: 572,7 contra 509,1 kN·m. Com carga centrada
os dois são iguais. Abaixo do equilíbrio não é admissível.

## V37 — Defeitos que já existiam no núcleo, só relatados — PRIORIDADE ALTA no primeiro (lado INSEGURO)

1. Com tração na base, `momento_unitario` e `bielas_sapata` usam o plano comum
   com a parte negativa zerada, que não equilibra N. Medido, em uma direção: 4 %
   a menos com 75 % da base comprimida; até 24 % com 50 % e pilar largo.
2. O alerta de `campo_momentos` afirma que "o dimensionamento usa o diagrama
   equilibrado". Não usa.
3. `ResultadoSapata.aprovado` exige sapata rígida, mas nenhuma reprovação é
   escrita: a flexível nunca sai aprovada e o motivo não aparece.
4. Sapata flexível é armada por igual, sem o aviso de 22.6.2.3-a).
5. `_verificar_cisalhamento` ignora o momento (a interface já avisa).

**Faixa medida pelo a7 no primeiro defeito (2026-12-30).** Falta de momento na
face, contra o valor exato, em uma direção: com 75 % da base comprimida, de 3,6 %
a 5,8 % conforme a_p/a vai de 0 a 0,8; com 50 %, de 12,5 % a 23,2 %. Com pilar
usual (a_p/a até 0,4), de 13 % a 19 %. As bielas não foram medidas.

**Ruleset v24 (2026-12-30).** Os itens 1, 2 e 5 têm regra de correção (REQ-BASE-01
a 07). O item 5 é o mais grave: com a base toda comprimida, o cortante certo é de
1,00 a 1,99 vez o de hoje; com a base levantada, até 4,5 vezes. As bielas foram
medidas: T baixo em até 8 % com mais de 2/3 da base comprimida e em até 23 % com
menos da metade. Achado novo: em flexão oblíqua, fora do núcleo central, σ_máx de
Meyerhof fica em 0,71 a 0,75 do pico (REQ-BASE-04). Falta implementar, e depois
nova rodada de a6 e a7.

**Continuam em aberto.** Os itens 3 e 4, e mais três, só relatados:
6. Na flexão oblíqua a área comprimida é a de Meyerhof, bem menor que a real.
   **Pergunta ao engenheiro:** usar a área real de contato, como diz a NBR 6122,
   7.6.2, ou manter o critério mais severo? **Hoje:** o mais severo. **Se errada:**
   a área real aceita bases que levantam mais, e a sapata excêntrica depende disso.
7. Com o contorno C' dentro da base, o cisalhamento como laje não é verificado.
8. O alívio da punção em C' usa N/(a·b), mesmo com a base levantada; e τ_Sd no
   contorno C não inclui o momento (a interface avisa deste).

---

# RODADA 2026-12-30 — solo em blocos no modelo 3D (ruleset v18)

O campo de tensões está fechado: fórmula exata, conferida por cargas pontuais.
As questões abaixo não impedem a implementação. Até a resposta, vale "hoje".

## V38 — O recalque do núcleo fica abaixo do cálculo elástico completo — decisão humana, PRIORIDADE ALTA (lado INSEGURO)

**Pergunta.** Manter a soma de Δσz/Es até 2B em `recalques.py`, ou corrigir?
**Trecho do código.** `rho = ds * dz / Es      # deformação confinada equivalente`
**Medido.** Se Es é o módulo de Young (ν = 0,30), carga flexível e solo
homogêneo, o centro recebe 0,87 do valor elástico com L/B = 1; 0,78 com 2; e
0,66 com 4. As causas são parar em 2B e ignorar as tensões laterais. Contra a
sapata rígida (I_w da tabela do próprio núcleo) o valor fica acima com L/B = 1,
igual com 2 e abaixo com 4.
**Leitura proposta.** Aumentar a profundidade em sapatas alongadas e dizer no
memorial qual módulo é Es. **Hoje.** Nada muda; a animação repete o núcleo.
**Se errada.** O recalque de sapata alongada em areia sai menor que o real.
**Correção do a7 (2026-12-30).** Os números se confirmam (0,873; 0,782; 0,665
com ν = 0,30), mas a causa é só parar em 2B: ignorar as tensões laterais aumenta
o recalque em cerca de 10 % e compensa parte. A razão depende de ν: 0,80; 0,71;
0,61 com ν = 0 e 1,06; 0,95; 0,81 com ν = 0,5. O I_w da quadrada rígida no
núcleo é 0,82 (`recalques.py:33`); a Tab. 3.1 do livro de Cintra et al., p. 66,
dá 0,99. A conferir pelo engenheiro.
**Ruleset v24 (2026-12-30).** REQ-RECALQUE-01 soma um complemento que leva o centro
ao valor elástico exato em solo homogêneo, com erro de até 0,1 %, e nunca reduz o
total de hoje. Com ν = 0,30, sobe 15 %, 28 % e 50 % para L/B = 1, 2 e 4. O
adensamento passa a ir até Δσz = 10 % de q. I_w rígido da quadrada, resolvido
numericamente pelo a2: 0,868; nem 0,82 nem 0,99. Serve só à comparação.
**Pergunta que resta.** O recalque comparado com o limite deve ser o do centro
flexível ou o da sapata rígida, de 17 a 23 % menor? **Adotado até a resposta:** o
do centro, conservador. **Se errada:** sapatas reprovadas por recalque sem precisar.

## V39 — Alívio da escavação com pressão não uniforme — decisão humana

**Pergunta.** Descontar o alívio em toda a base, mesmo onde a sapata descola?
**Hoje.** Sim: mantém a resultante N − q_a·a·b, e o canto sem contato aparece
como alívio, em cinza. **Alternativa.** Cortar em zero ponto a ponto, que
aumenta a resultante sem carga que a justifique.
**Se errada.** Muda o valor junto da borda que descola; o centro muda pouco.

## V40 — N.A. acima da cota da base — decisão humana

**Pergunta.** Descontar também a poropressão na base?
**Hoje.** O núcleo desconta só a tensão efetiva, e o acréscimo fica maior por
até u kPa. Lado conservador para tensão e recalque. A tela avisa.
**Leitura proposta.** Manter até decisão, porque mudar alteraria o recalque.

## V41 — Deformação com combinação rara em argila — decisão humana

**Pergunta.** Mostrar o adensamento para a combinação rara, com vento?
**Hoje.** Mostra, porque o pedido é animar as combinações, com aviso de que a
argila não adensa sob carga curta. **Alternativa.** Animar só as quase
permanentes quando houver argila.
**Se errada.** O desenho sugere um afundamento que o vento não causa.

---

# RODADA 2026-12-30, segunda parte — acertos depois do GATE 2 (ruleset v19)

Decididos pelo a2, sem pergunta em aberto: texto próprio para a falta de
convergência do plano; busca do maior Δσz da camada em volta do melhor vértice
(a leitura só nos vértices ficava do lado inseguro); "sem acréscimo"; deformação
não desenhada com encurtamento acima de 50 %; e escala de cores definida pelas
combinações com pelo menos 2/3 da base comprimida.

## V42 — Mínimo de 1/5 do CEB-70: momento ou armadura — decisão humana, PRIORIDADE BAIXA

**Pergunta.** Aplicar o mínimo de 1/5 também à armadura calculada?
**Fonte.** Bastos (2023), p. 27: "O menor momento fletor que atua [...] deve ser
pelo menos 1/5 do momento fletor maior, isto é, a relação entre a menor e a maior
armadura de flexão deve ser ≥ 1/5."
**Hoje.** Só ao momento, que é a primeira metade da frase.
**Leitura proposta.** Manter. Com o momento na razão exata de 1/5, a razão das
armaduras calculadas fica entre 0,13 e 0,25, porque a altura útil e o braço mudam
de uma direção para a outra; a armadura mínima cobriu a diferença em 7 de cada 10
seções sorteadas.
**Se errada.** Nas demais, a direção menos carregada sairia com até 34 % menos
armadura que a segunda metade da frase pede. Não afeta o equilíbrio nem a
NBR 6118, e só ocorre com carga excêntrica e o método CEB-70 escolhido.

---

# RODADA 2026-12-30, terceira parte — sapata excêntrica: pilar na divisa e no canto (a1)

O acervo traz a pressão no solo (Bastos, 1.11), a punção de pilar de borda e de
canto em laje (NBR 6118, 19.5.2.3 e 19.5.2.4) e as regras gerais de carga
excêntrica e de divisa (NBR 6122, 7.6.2 e 7.7.2). Não traz flexão, altura,
armadura, estabilidade, pilar de canto em sapata nem exemplo resolvido.

## Eixos e sinais de cada fonte

Programa (`acoes.py`): `a` em x, `b` em y; My > 0 leva a pressão para +x; Mx > 0
leva para +y. Com o eixo do pilar em (x_p, y_p) a partir do centro da base, N sem
momento próprio dá na base My = N·x_p e Mx = N·y_p. A coluna final supõe a divisa
em −x (x_p < 0). Com a divisa em −y, trocar x por y e My por Mx.

| fonte | perpendicular à divisa | paralelo à divisa | desenho | p_máx | no programa, divisa em −x |
|---|---|---|---|---|---|
| Bastos 1.11, Figs. 1.132 a 1.136 | **B**, b_p | **A** | divisa e N à esquerda | na divisa | B→a, b_p→ap, A→b; My < 0 |
| Bastos 1.10, Figs. 1.119 e 1.124 | **B1**, b_p1 | **A1**, a_p1, b_w | divisa à esquerda | uniforme, a viga centra | B1→a, A1→b |
| Bastos 1.6.7, Fig. 1.71 | **A** | não mostrado | divisa e N à esquerda | na divisa | A→a; My < 0 |
| Bastos 1.12 e Exemplo 9 | **A**, a_p1 (x da fonte) | **B**, b_p1 (y da fonte) | divisa à esquerda | uniforme | A→a, B→b |
| Bastos Fig. 1.138 | sem letra | sem letra | H para o interior no topo, para a divisa na base | na divisa ou uniforme | Hx > 0 e My > 0 no topo da sapata |
| NBR 6118, Fig. 19.3 | **C1**; M_Sd no plano perpendicular | **C2**; M_Sd2 | borda livre à esquerda | não trata | C1→ap, C2→bp, M_Sd→My, M_Sd2→Mx |
| NBR 6118, Fig. 19.4 (canto) | C1 da borda adotada | C2 da borda adotada | bordas à esquerda e em cima | não trata | C1 e C2 trocam a cada borda |
| NBR 6122 | sem eixos | sem eixos | — | — | — |
| Cintra, Fig. 2.11 | B horizontal (sem divisa) | L vertical | carga à direita e acima | não mostra | B→a, L→b; ex > 0, ey > 0 |

Bastos 1.6.7 sem divisa: M_A e H_A → My e Hx; M_B e H_B → Mx e Hy. **No Exemplo 4
os nomes são os contrários dos do programa:** o Mx do autor (280 kN·m) dá
excentricidade em x e é o My do programa.

Três armadilhas: (1) A é paralelo à divisa em 1.10 e 1.11 e perpendicular em 1.6.7
e 1.12; (2) "momento no plano perpendicular à borda" é o momento em torno do eixo
paralelo à borda; (3) todas as figuras põem a divisa em −x, então o código precisa
de teste com a divisa nos quatro lados.

## V43 — Quem resiste ao momento N·e — decisão humana, PRIORIDADE ALTA (decide o modelo)

**Pergunta.** O solo sozinho, a estrutura ou uma parte cada um?
**Fonte.** Bastos dá os dois modelos no mesmo item. As eqs. 1.79 a 1.81 deixam tudo
com o solo. A última frase diz: "A estrutura deve oferecer uma reação horizontal,
para equilibrar a excentricidade do pilar/sapata", e a Figura 1.138 afasta a
resultante do solo do eixo do pilar. Não há critério de repartição.
**Efeito.** Com tudo no solo, a base trabalha em 1,5·b_p + 3f. Com tudo na
estrutura, a pressão é uniforme, mas o pilar recebe N·e na base e a sapata
transmite H = N·e/l ao solo e ao nível superior.
**Opções.** (a) só o solo; (b) o engenheiro informa Mx, My, Hx e Hy na base do
pilar, já com a reação da estrutura; (c) o programa calcula H com l informado. A
(b) não exige hipótese nova.
**Se errada.** Contar com a estrutura sem que ela tenha sido calculada para isso
esconde um momento da ordem de N·e no pilar: lado INSEGURO.

## V44 — Teto da pressão na borda: 1,0, 1,2 ou 1,3 — decisão humana, PRIORIDADE ALTA (lado INSEGURO)

| origem | teto | quando |
|---|---|---|
| NBR 6122, 7.6.2 | σ_adm (atender à Seção 6) | sempre |
| NBR 6122, 6.3.2 | até +15 % (30 % em casos listados) | vento como variável principal e FSg ≥ 1,6 |
| código, `coef_sigma_max_excentrico` | 1,2·σ_adm | só com a base parcialmente comprimida |
| Bastos, 1.79 a 1.81 e Exemplo 4 | 1,3·P_adm | sempre que há excentricidade |

O 1,3 aparece sem justificativa nem citação; não serve de respaldo ao 1,2, que o
ruleset já aponta como constante sem fonte. **Pergunta.** Usar 1,0 na sapata
excêntrica, somando só a majoração de vento quando couber?
**Se errada.** Na divisa a excentricidade é permanente, e qualquer majoração vale o
tempo todo, do lado do vizinho.

## V45 — N das eqs. 1.79 a 1.81: com ou sem peso próprio — decisão do a2

A fonte não diz. B = 1,5·b_p só equivale a e = B/6 se e for a da carga do pilar,
sem peso. No Exemplo 4 o autor compara 1,1·N com 1,3·P_adm, mas mantém e = M/N sem o
peso. **Hoje** o código soma o peso centrado e recalcula e, que é o equilíbrio
exato. Com G = 0,1·N o limite sem tração vai de 1,50 a 1,58·b_p.
**Pergunta.** Manter o equilíbrio exato e usar 1.79 a 1.81 só como conferência com
G = 0?

## V46 — A geometria limita B: o que fazer quando não cabe — decisão humana, PRIORIDADE ALTA

Solo resistindo a tudo, pilar a uma folga f da divisa, sem peso próprio (deduzido):

| condição | limite | b_p = 30, f = 2,5 cm | b_p = 60, f = 2,5 cm |
|---|---|---|---|
| sem tração (Bastos) | 1,5·b_p + 3f | 52,5 cm | 97,5 cm |
| 2/3 comprimida (NBR 6122, característico) | 2,25·b_p + 4,5f | 78,8 cm | 146,3 cm |
| 1/2 comprimida (NBR 6122, cálculo) | 3·b_p + 6f | 105 cm | 195 cm |

1. Passado o primeiro limite, aumentar B **não** reduz p_máx: só o lado paralelo à
   divisa ajuda. O laço de `_dimensionar_planta`, que cresce na direção da maior
   excentricidade relativa, cresceria justamente em B, sem resolver.
2. Com b_p = 30 cm, o limite sem tração fica abaixo dos 60 cm de 7.7.1.
3. A ≤ 2B limita a área. Acima disso a fonte sugere viga associada, sem dimensioná-la.
**Perguntas.** A folga f é dado do usuário? (A fonte usa 2,5 ou 3,0 cm.) B ≤ 1,5·b_p
e A ≤ 2B são limite ou aviso? Se não couber, recusar e indicar viga alavanca?

## V47 — Punção junto à divisa — decisão humana, PRIORIDADE ALTA

19.5.2.3 e 19.5.2.4 foram escritos para laje. Falta decidir, na sapata:

1. **Quando o pilar é "de borda".** A Figura 19.3 o desenha encostado. Com folga f, ou
   pilar deslocado longe da borda, a norma cala.
2. **Contorno que não cabe.** Bastos usa a* < 2d com resistência × 2d/a*, regra que não
   está na NBR 6118. O código, quando 2d não cabe, passa para cisalhamento de laje.
3. **e\*, W_p1 e W_p2.** A norma os define em palavras. As formas fechadas em
   `formulas.yaml` são dedução do a1, conferida por integração; o a2 deve rederivá-las.
4. **Sinal de M_Sd.** Lido aqui como positivo quando a resultante do solo está do lado
   interno do pilar. Se o solo resiste a tudo (V43-a), M_Sd na base do pilar é zero e
   M_Sd1 também. Sentido contrário: a norma corta em zero.
5. **K2 usa C2/(2·C1)**, que sai da Tabela 19.2 (abaixo de 0,5) sempre que C2 < C1.
6. **Canto.** A Figura 19.4 cota só um dos dois trechos retos de u*.
7. **Compressão diagonal em C.** Os 20 % a mais de 19.5.3.1 são só para pilar interno.
   Não está dito se u0 conta a face encostada na divisa.
8. **Orientação hoje.** `c1_c2` devolve (maior, menor) para qualquer direção do momento.
   No pilar de borda C1 tem de ser o lado perpendicular à borda, não o maior.

No Exemplo 9, limitar os trechos retos como manda a Figura 19.3 daria τ_Sd 10 % maior
que a da fonte, ainda sem momento.
**Hoje** nada disso existe. **Se errada.** Usar a fórmula de pilar interno na divisa
conta um perímetro que não existe: lado INSEGURO.

## V48 — Rigidez com balanço de um lado só — decisão humana, PRIORIDADE ALTA (lado INSEGURO)

**Fonte.** NBR 6118, 22.6.1: "h ≥ (a – ap)/3", sem tratar pilar fora do centro.
Bastos, Exemplo 9: "No caso de sapata isolada simétrica, tem-se que A – ap = 2cA [...]
h ≥ 2 ∙ 162,5/3", com o maior balanço.
**Impacto.** Na divisa, a − ap é o balanço inteiro. A leitura literal aceita metade da
altura que a do autor exige, e dispensa a punção de uma sapata com balanço de até 3h.
**Pergunta.** Adotar h ≥ 2·c_maior/3 em cada direção? Com pilar centrado dá o mesmo.
**Atenção.** Também pressupõem balanços iguais: `_verificar_cisalhamento`, a condição
"cabe" da punção, os dois métodos de `momentos_bastos.py` e `rigidez.py`.

## V49 — Flexão da sapata excêntrica: nenhuma fonte dá o método — decisão humana, PRIORIDADE ALTA

**Fonte.** Bastos, 1.6 (p. 12), restringe CEB-70, bielas e áreas de influência a sapatas
"com o centro de gravidade da sapata coincidente com o centro de gravidade do pilar".

- **Perpendicular à divisa.** Um balanço só, pressão variável, máxima do lado do pilar.
  1.6.5.1 define S1 a 0,15·a_p da face e integra até "a extremidade da sapata mais próxima
  de S1". Usar S1 no balanço único é extensão nossa.
- **Paralela à divisa.** Dois balanços iguais, mas a pressão varia ao longo da LARGURA.
  A norma quer armadura uniforme (22.6.4.1.1, sapata rígida); Bastos, na sapata associada,
  concentra numa faixa f + a_p1 + 0,5d; na sapata com viga, distribui por igual.
- **Limites do CEB-70.** c ≥ h/2 falha no lado da divisa, onde o balanço é f. A fonte
  chama isso de bloco e recusa o método; ela não previu balanço nulo.
- **Retângulos e trapézios (1.6.8):** "para sapata com carga centrada". Sem extensão.
**Pergunta.** Só o momento na face do pilar, integrando o diagrama real de cada lado, e
recusar os métodos do Bastos até decisão?

## V50 — Bielas e tirantes com pilar excêntrico — decisão humana

As expressões do acervo (Bastos, eqs. 1.32 e 1.33: T = P(A − a_p)/(8d)) estão sob o mesmo
domínio de pilar centrado. Não há versão para a divisa. **Pergunta.** Recusar o método nesse caso?

## V51 — Detalhamento e ancoragem na face da divisa — decisão humana

22.6.4.1.1 pede barras de face a face com gancho nas duas pontas. Na direção perpendicular
à divisa, o momento máximo fica na face interna do pilar e a barra só tem f + b_p menos o
cobrimento para ancorar do lado da divisa. O acervo não trata disso.
A pressão de contato perde o ganho por confinamento: em 21.2.1, A_c1 tem de ter o mesmo
centro de gravidade de A_c0, e na divisa A_c1 = A_c0.
**Pergunta.** Verificar a ancoragem do lado da divisa e bloquear o ganho de 21.2.1?

## V52 — Tombamento e deslizamento — decisão humana

1. N é estabilizante e, pela excentricidade, também gera momento. 6.2.1.1.2 dá γ_m = 1,2
   para a parcela favorável do peso e γ_f = 1,4 para o esforço atuante, sem dizer como
   tratar a mesma carga nos dois papéis.
2. Se a estrutura toma N·e (V43), H na base entra no deslizamento.
3. O empuxo passivo só vale "desde que se assegure que o solo não possa ser removido"
   (7.6.3). Do lado do vizinho, o usuário não pode assegurar isso.

## V53 — Profundidade mínima de 1,5 m na divisa — decisão do a2

7.7.2 traz duas exceções: fundação sobre rocha; e obras cujas sapatas tenham, "em sua
maioria, dimensões inferiores a 1,0 m", sem valor reduzido. O programa não sabe se a face
está na divisa nem conhece as outras sapatas da obra.
**Pergunta.** Pedir o dado "face na divisa" e reprovar abaixo de 1,5 m, com a exceção
declarada pelo engenheiro? Vale a mesma regra para pilar excêntrico longe da divisa? (O
texto só fala de divisa.)

## V54 — Pilar no canto de duas divisas — decisão humana, PRIORIDADE ALTA

Nenhuma fonte trata a sapata; só a punção em laje (19.5.2.4). Deduzido: sem folga nem peso
próprio, ex/a + ey/b ≤ 1/6 vira a_p/a + b_p/b ≥ 5/3. Com a mesma razão nas duas direções,
a ≤ 1,2·a_p. Sem ajuda da estrutura, a base quase sempre descola.
Nesse caso o código usa a área efetiva de Meyerhof, que o Cintra admite só "nos cálculos de
capacidade de carga" e que não dá a pressão máxima do diagrama linear.
**Pergunta.** Aceitar canto só com os momentos da estrutura informados (V43-b) e o
diagrama linear reequilibrado, ou deixar o canto fora da primeira entrega?

## Correções a registros anteriores (sem alterar o registro antigo)

- **Emenda 1 e 19.5.2.3.** O comentário do ruleset perto da linha 4351 diz que a Emenda
  "ALTERA" o item. A Emenda (p. 13 e 14) inclui uma frase de abertura e faz "três ajustes
  de formatação". O conteúdo é o de 2023. A Tabela 19.2 e 19.5.2.4 não mudam.
- **"Item 1.13" do Bastos** (ruleset e `exemplos.yaml`): não existe. É 1.10.5, Exemplo 8,
  passo 5.2. As páginas citadas estão certas.
- **NBR 6118, 19.5.2.7:** a página 167 é a PDF 185, não 184.
- **NBR 6122, 7.6.2:** vai da página 23 à 24; os 2/3 e 50 % estão na 24.
- **O PDF "(EMENTA)"** é o Projeto de Emenda de jun/2025, que se declara "NÃO TEM VALOR
  NORMATIVO". Só vale o arquivo "(Emenda 1-2026)".

---

# Rodada 2026-12-30 — pilarete: torção, cortante com torção, fendilhamento e estribos

A Norma dá tudo para dimensionar à torção e ao cortante um pilarete com altura de pelo menos
3 vezes o maior lado. Não dá a força de fendilhamento nem a altura para distribuir os estribos
do topo. Não há exemplo resolvido no acervo.

## V55 — O que chega no topo do pilarete — decisão humana, PRIORIDADE ALTA (decide se há fendilhamento)

Fendilhamento existe quando a carga entra por área MENOR que a do topo (21.2.1). São três casos:
pilar de concreto de mesma seção (não há área reduzida); pilar menor que o pilarete; placa de
base metálica com chumbadores (21.2.1 e 21.2.4).
**Pergunta.** Quais desses casos o programa atende? **Recomendação:** pedir o tipo de topo e as
dimensões da área carregada; sem esse dado, não emitir veredito de fendilhamento.

## V56 — Força de fendilhamento e altura dos estribos do topo — falta BIBLIOGRAFIA, PRIORIDADE ALTA

21.2.1 manda armar "para resistir a todos os esforços de tração" e aceita bielas e tirantes. Não
há expressão da força nem altura de distribuição na Norma, na Emenda 1, em Bastos ou em Cintra.
- 22.2 dá só o alcance da região perturbada: h a partir do topo.
- O volume de 3c por 3c da Figura 21.2 é de articulação de concreto, não de pilarete.
- Por equilíbrio, T = F(a − a0)/(8z). O z não está no acervo, e T dobra entre z = a e z = a/2.
- O aumento de resistência de 21.2.1 "deve ser reduzido" com carga não uniforme ou cisalhamento,
  sem dizer quanto. O pilarete tem M, H e T no topo.
**Onde buscar.** Capítulo de bloco parcialmente carregado em livro de concreto armado. Indicação
do extrator, a confirmar: Leonhardt e Mönnig, "Construções de Concreto", volume 2; Fusco, "Técnica
de Armar as Estruturas de Concreto". Nenhum está no acervo.
**Pergunta.** Qual livro adotar? **Recomendação:** até lá, o engenheiro informa a força e a altura,
e o programa só escolhe e confere os estribos.

## V57 — Pilarete mais baixo que 3 vezes o lado — decisão humana, PRIORIDADE ALTA (reabre V21)

A V21 foi fechada com recusa, anotando que a Seção 22 não cobre o pilarete. Textos novos:
- 14.4.1: elemento linear só com comprimento de pelo menos 3h.
- 22.5.1.1: balanço com a ≤ d é consolo; com a > d "deve ser tratado como viga em balanço".
- 18.3.1: viga em balanço vale com comprimento de pelo menos h.
- 22.2 e Figura 22.1-a4: o pilar sobre a fundação é região D até a altura h. Com placa menor no topo
  (b3), há outra. Com altura até 2h, a peça toda é região D.
- 22.5.1.2-e): em consolo, a treliça espacial da torção não se forma, por falta de comprimento.
- 22.3 permite bielas e tirantes em qualquer caso, mas não dá a treliça pronta.
22.5.1.1 e 18.3.1 foram escritos para consolo e viga. Usá-los no pilarete é analogia.
**Pergunta.** O que fazer em cada faixa? **Recomendação:**
1. Altura ≥ 3h: 17.4, 17.5 e 17.7 sem ressalva.
2. Altura entre d e 3h: calcular como viga em balanço só com aceite do engenheiro impresso no
   memorial; estribo sempre calculado, sem a dispensa de 17.4.1.1.2-c.
3. Altura ≤ d: manter a recusa. Torção nessa faixa, nunca por 17.5.
Mudar a recusa atual exige nova rodada do a2.

## V58 — Espessura he da parede — decisão do a2, com um parâmetro do engenheiro

he fica entre 2c1 e A/u, à escolha. Em seção quadrada, A/u < 2c1 sempre que b < 8c1 (43 cm com
c1 = 5,4 cm): pilarete de 30 ou 40 cm cai no caso he = A/u, com Ae pelos eixos das barras de canto.
c1 depende do cobrimento, do estribo e da barra, que são o que se quer escolher: a conta é iterativa.
**Recomendação:** onde houver faixa, usar he = 2c1 e subir até A/u só se TRd2 não passar; usar o mesmo
he em TRd2, taxa mínima, Ae e ue.

## V59 — Ângulo θ — decisão humana

Com o modelo I, 45° para tudo (17.7.2.1). Com o modelo II, o mesmo θ de 30° a 45° no cortante e na
torção. θ menor economiza estribo e gasta mais barra longitudinal.
**Recomendação:** modelo I e 45° como padrão; modelo II só se o engenheiro informar θ (como na V19).

## V60 — Compressão alta junto com torção — decisão do a2

17.7.1.4 pede a tensão principal de compressão sob "solicitações normais intensas" e o limite "da
Seção 22", sem dizer quando nem qual (0,85, 0,72 ou 0,60 de αv2·fcd). O pilarete é peça comprimida.
**Recomendação:** verificar sempre que houver torção, com 0,60, que é o do concreto atravessado por mais
de um tirante. Se reprovar peças correntes, rever com o engenheiro.

## V61 — Mínimos e soma das armaduras — decisão do a2

1. A taxa mínima de estribos tem a mesma forma no cortante e na torção. A Norma não diz se soma.
   **Recomendação:** um mínimo só, comparado com o total de V e T.
2. Barras de torção e as do pilar: 17.7.1.2 manda somar na zona tracionada; 17.7.1.3 permite reduzir na
   comprimida, sem fórmula. **Recomendação:** somar em todo o contorno e não reduzir.
3. A90 conta um ramo; Asw conta todos. A soma se faz por ramo externo.
4. Ramo interno, grampo e barra fora de he não contam para a torção.

## V62 — Cortante nas duas direções com torção; espaçamento — decisão humana (liga com V24)

17.7.2.2 tem um V e um T. Não há regra para Vx, Vy e T juntos, e o programa hoje recusa cortante nas duas
direções (V24). O espaçamento máximo de 18.3.3.2 depende só de Vd/VRd2, sem a torção.
**Recomendação:** manter a recusa de Vx com Vy, ou aceitar por escrito a soma linear
Vx/VRd2x + Vy/VRd2y + T/TRd2 ≤ 1, que NÃO está na Norma. No espaçamento, usar a soma V/VRd2 + T/TRd2 no
lugar de V/VRd2: também não está na Norma, e fica do lado seguro.

## V63 — A torção é de equilíbrio ou de compatibilidade — decisão humana

Só a de compatibilidade pode ser desprezada, e com condições (17.5.1.2). O programa não tem como saber.
**Recomendação:** tratar toda torção informada como de equilíbrio, sem opção de desprezar.

## V64 — Chumbadores — fora do acervo

21.2.4 manda verificar arrancamento e esmagamento de borda pela "literatura técnica especializada" e pelos
ensaios do fabricante. **Recomendação:** não calcular chumbador; imprimir o aviso e pedir ao engenheiro a
tração que as barras do pilarete devem receber.

## V65 — Estribos na emenda com a sapata — decisão do a2

- Emenda com barras de 16 mm ou mais, ou com 25 % ou mais emendadas: força de UMA barra, metade da área em
  cada terço extremo, a no máximo 150 mm (Figura 9.5). Comprimida: mais um estribo a 4 φ além de cada ponta.
- Ancoragem de φ < 32 mm: 25 % da força de uma barra ao longo do comprimento, sem concentração.
- Se a barra é tracionada: o traspasse passa ao de 9.5.2.2, com α0t = 2,0 quando mais de 50 % das barras
  emendam na mesma seção (Tabela 9.4). Em barra de alta aderência numa só camada, 100 % ainda é permitido
  (Tabela 9.3). O gancho passa a ser permitido na ancoragem; barra comprimida não leva gancho.
**Pergunta.** Força da barra: a atuante ou As·fyd? **Recomendação:** As·fyd.
Efeito na V11: a Figura 9.5 foi lida por visão e confirma 150 mm, 1/3 ℓ0, ΣAst/2 e 4 φ.

## V66 — Como o programa escolhe as barras — decisão humana

A Norma fixa limites (NBR6118-SINTESE-pilarete-o-que-a-norma-fixa) e não diz qual solução é melhor.
**Pergunta.** Que bitolas a obra usa? Preferir menos aço ou menos barras? Quantas faixas de espaçamento?
**Recomendação:** mostrar a solução de menor área e mais duas ou três, com bitolas de 10 a 25 mm e estribos de
5 a 10 mm; no máximo três faixas (emenda na base, trecho corrente, topo), em múltiplos de 2,5 cm. São
sugestões de prática, sem item normativo.

## V67 — Sem exemplo resolvido para validar — PRIORIDADE ALTA (GATE 3)

Nenhum exemplo de torção, cortante com torção ou fendilhamento no acervo. **Recomendação:** pedir ao usuário um
exercício resolvido de viga à torção pela NBR 6118 e um de bloco parcialmente carregado.

## V68 — A barra e a espera encostada nela contam como uma ou duas em 18.2.4 — decisão humana

18.2.4 (NBR 6118:2023, p. 147) protege da flambagem as barras a até 20 φt do canto do estribo, "se nesse trecho
de comprimento 20 φt não houver mais de duas barras, não contando a de canto". Na emenda, cada barra tem uma
espera encostada, e a Norma não diz se o par conta como uma ou duas.
**Hoje:** conta como uma, com a hipótese escrita no memorial sempre que há emenda.
**Se for duas:** faltam grampos na emenda da maioria dos pilaretes com barras intermediárias.

## Situação das V11, V57 a V68 em 2026-12-31 (regras v27.3)

- **Decididas pelo a2 e aplicadas:** V11, V58, V60, V61 e V65. V59 e V63 viraram escolha ou hipótese declarada.
- **Abertas, para o usuário:** V57 (pilarete baixo: hoje o cortante e a torção não são verificados, e o programa
  recusa quando há força horizontal na escolha), V62, V66, V68.
- **Faltam livros:** V56 (fendilhamento) e V67 (exemplo resolvido).

---

# Rodada 2026-12-31 — melhoramento do solo sob a sapata e cunha de solo sobre a sapata

**Tem fonte:** espalhamento a 1:2 e verificação da camada de baixo (Cintra, 2.5.1 e 2.5.2, solo natural, carga
centrada); lastro de 5 cm e preenchimento com concreto não estrutural (NBR 6122, A.3); pesos específicos (NBR 6120);
peso favorável dividido por 1,2 (NBR 6122, 6.2.1.1.2).
**Não tem fonte:** espalhamento a 45° ou por material, tensão admissível de brita, cascalho, areia, solo-cimento e
solo compactado, ângulo da cunha, licença para contar a cunha como peso. A NBR 6122, §1, exclui o melhoramento.

## V69 — Ângulo do espalhamento — decisão humana, PRIORIDADE ALTA

O padrão do aplicativo é 45° (1:1). O livro do Cintra usa 1 na horizontal para 2 na vertical. A 45° a espessura
calculada é sempre a metade.
**Pergunta.** Qual ângulo é o padrão? **Recomendação:** 1:2. Ângulo maior, inclusive por camada, só digitado pelo
engenheiro, com aviso na tela e no memorial de que não tem fonte. No concreto magro, 45° ainda passa da abertura de
30° com a vertical que a NBR 6122, 7.8.2, exige de bloco sem armadura (analogia do extrator).

## V70 — Tensão admissível de cada camada e do solo natural — decisão humana, PRIORIDADE ALTA

Com camadas são precisos pelo menos dois valores: o da camada em que a sapata apoia, que dimensiona a sapata, e o do
solo natural no fundo da escavação.
**Pergunta.** Quem informa os valores? **Recomendação:** o engenheiro digita todos, sem valor sugerido pelo programa.
Camada sem valor fica "não verificada" e o melhoramento não sai aprovado. A σ_adm do solo natural é comparada com a
tensão total, com o peso das camadas.

## V71 — Onde pode haver cunha e com que ângulo — decisão humana, PRIORIDADE ALTA

**Pergunta.** Em que faces há solo que nunca será retirado, e com que ângulo? **Recomendação:** começar sem cunha.
Para ligar, o usuário marca as faces (+x, −x, +y, −y), digita o ângulo e declara que ali há reaterro compactado, sem
divisa, sem vala futura e sem a cunha de outra sapata. O programa não sugere ângulo.

## V72 — A cunha pode aprovar uma sapata que sem ela não passa? — decisão humana, PRIORIDADE ALTA

A cunha pode aumentar ou diminuir a pressão máxima, conforme a excentricidade e o lado.
**Pergunta.** O peso da cunha conta como segurança? **Recomendação:** pressão no solo e base comprimida têm de passar
COM e SEM a cunha. No tombamento e no deslizamento, mostrar os dois resultados e aprovar pelo resultado sem cunha. Se
o engenheiro aceitar contar, usar o peso dividido por 1,2.
**Arrancamento:** a cunha não muda o resultado de hoje. A sapata com pilar tracionado continua reprovada, porque falta
a armadura de cima (REQ-BASE-08).

## V73 — O que a espessura mínima significa — decisão humana

**Pergunta.** A espessura mínima pode sair só da tensão no solo natural? **Recomendação:** sim, com o nome "espessura
mínima pela tensão no solo natural". O texto diz que não cobre recalque nem a resistência das camadas. Lastro de
concreto: nunca menos de 5 cm. O recalque continua calculado sem ganho do melhoramento, com aviso.

## V74 — Livro para o que o acervo não cobre — falta BIBLIOGRAFIA

**Pergunta.** Você tem livro ou norma de melhoramento de solo e de arrancamento de sapata? **Recomendação:** sem ele, o
módulo fica como estudo, fora da aprovação da sapata.
Indicações só de memória do extrator, NÃO lidas; não valem como citação, e o conteúdo precisa ser conferido:
- espalhamento e camada forte sobre fraca: Terzaghi e Peck; Bowles; Das; Perloff e Baron; Meyerhof e Hanna; Velloso e
  Lopes; manual NAVFAC DM-7;
- cunha e arrancamento: Meyerhof e Adams; Velloso e Lopes; literatura de fundações de linhas de transmissão;
- materiais e controle de execução: normas ABNT de compactação, de aterro e de solo-cimento, e especificações do DNIT.

## V75 — A camada aceita 1,2 vez a σ_adm na borda, como a sapata? — decisão HUMANA

**Fonte.** NBR 6122, 7.6.2: a tensão máxima de borda tem de satisfazer "os requisitos de segurança". Não há número. O 1,2 da
sapata já está pendente.
**Pergunta.** Nas camadas e no solo natural, a borda pode chegar a 1,2 vez a σ_adm? **Padrão da v28:** não, limite 1,00.
**Se estiver errado:** o melhoramento sai mais espesso que o necessário, ou a sapata passa e a primeira camada não.

## Conferência do aplicativo de referência (motor de cálculo; não é fonte)

Certo por dedução própria: plano de pressões sem tração; tronco de pirâmide com cunha nos quatro lados; integração de
Boussinesq em meio homogêneo; soma dos avanços por camada; volumes.

| # | O que o aplicativo faz | Problema | Lado |
|---|---|---|---|
| 1 | Cunha de "um lado" alarga meia medida em cada face, nas duas direções | Não é uma face: é uma face em x mais uma em y, com o canto. Não pergunta o lado nem gera momento. Com B = 2, L = 3, hs = 1 m e 60°: 1,55 m³ contra 0,87 m³ de uma face em x | pressão pode sair baixa; inseguro se usado no tombamento |
| 2 | Espalhamento a 45° por padrão | Sem fonte; metade da espessura de 1:2 | inseguro |
| 3 | Tensão admissível por material já preenchida | Sem fonte; os valores não foram copiados para cá de propósito | inseguro |
| 4 | Tensão nas camadas não é verificada por padrão | O resultado diz que atende só pelo solo natural | inseguro |
| 5 | Peso das camadas desligado por padrão | Falta Σγh no solo natural | inseguro |
| 6 | Momento de H na profundidade desligado por padrão, e ignorado em "máxima uniforme" e Boussinesq | Não fecha o equilíbrio | inseguro |
| 7 | "Máxima uniforme": pressão máxima vezes a razão de áreas | A resultante passa de N. Erra para mais sem força horizontal; para menos quando H·B > 2M·tan θ | depende |
| 8 | Área efetiva em profundidade | É média, não pico: fica abaixo da linear | menos severo |
| 9 | Boussinesq junto com camadas | Supõe solo homogêneo, sem diferença de rigidez | só comparação |
| 10 | No modo de cálculo, a cunha é majorada com o resto | Quando ajuda, deveria ser reduzida (NBR 6122, 6.2.1.1.2) | inseguro |
| 11 | Dica de até 30 % a mais com vento | A regra geral é 15 %; 30 % só na lista fechada de 6.3.2; FS global de pelo menos 1,6 | inseguro |
| 12 | Não verifica tombamento, deslizamento, arrancamento, recalque, água, divisa nem sapata vizinha | A cunha só entra como peso que reduz a excentricidade | falta |
| 13 | Volume e folga supõem espaço livre em volta | Com divisa ou vizinha, a área alargada não existe inteira. Escavar abaixo da vizinha cai em 7.7.4 | inseguro |

A tensão a 1:2 também tem limite: é média, e fica abaixo da elástica no eixo perto da base (0,69 contra 0,95 da tensão
aplicada, a 0,5 m, com B = 2 m e L = 3 m). Mostrar Boussinesq ao lado como alerta.

## O que muda no ruleset, se o a2 aprovar

- **REQ-UI-03-sem-lastro:** hoje proíbe até nomear camada de reforço. Teria de ser substituída por permissão com
  rótulo de método sem norma.
- **PC-ESPRAIAMENTO-2V1H:** corrigir a frase "sem nenhum documento no acervo": há o Cintra, 2.5.1, 2.5.2 e 3.1.4-b.
  Reavaliar `nao_autorizado` (b), (c) e (d) e `espaco_de_aplicacao`. O motivo físico continua: o ângulo único não
  enxerga a diferença de rigidez. A proibição (a), de recalque, pode ficar.
- **REQ-BASE-04:** pico, média e base comprimida, com e sem cunha.
- **REQ-BASE-08:** não muda.
- **NBR6122-6.2.1.1.2 (tombamento e deslizamento):** definir como a cunha entra. O programa ainda usa fator 1,5, e a
  pergunta sobre migrar para os coeficientes parciais continua aberta. Cunha de um lado traz momento próprio, com sinal.
- **REQ-RECALQUE:** sem ganho pelo melhoramento.
- **REQ-BLOCOS e REQ-UI-BLOCOS:** os blocos usam Boussinesq em solo homogêneo; não pintar neles o efeito das camadas.
- **Marcador CUNHA-SOLO-LATERAL-SEM-FONTE:** continua valendo para o ângulo e para a permissão.
