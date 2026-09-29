# Histórico de desenvolvimento — AG-TUPC

Registro cronológico e justificado de tudo que foi feito no repositório, com o
diagnóstico que motivou cada mudança, a decisão tomada, a alternativa
descartada e a verificação que a acompanhou.

O documento é escrito para servir de insumo direto ao TCC: as seções 2 a 4
alimentam o capítulo de metodologia/implementação, a seção 5 alimenta o capítulo
de resultados, e a seção 6 é o roteiro de reprodução que uma banca pode exigir.

Documentos irmãos:

* [`README.md`](README.md) — como instalar, rodar e estender;
* [`FUNDAMENTACAO.md`](FUNDAMENTACAO.md) — justificativa bibliográfica de cada
  decisão de projeto (representação, operadores, função objetivo, protocolo).

---

## 1. Estado inicial

Ponto de partida: commit `662a72d` ("Initial commit"), contendo uma
implementação de algoritmo genético para o *University Course Timetabling
Problem* (UCTP) sobre o formato XML da International Timetabling Competition
2019.

| Componente | Situação inicial |
|---|---|
| Código (`python/ag_tupc/`) | 8 módulos, ~1.100 linhas, dependência única: DEAP |
| Testes de conformidade | 48 casos sobre a §3.5 da especificação |
| Documentação | `README.md`, `FUNDAMENTACAO.md`, `notas` (anotações soltas) |
| Instâncias | `dados/instancia_exemplo.xml` (29 aulas) e `dados/2026_1/instancia_2026_1.xml` (93 aulas alocáveis) |

O programa rodava, produzia soluções válidas e os 48 testes de conformidade
passavam. Os problemas encontrados foram de três naturezas, todas elas do tipo
que compromete um texto de TCC sem quebrar o programa:

1. **linguística** — erros de acentuação, sendo o mais grave um que era gravado
   dentro de todo arquivo de solução produzido, e uma inconsistência de
   terminologia que ia direto para as tabelas de resultado (seção 2);
2. **de rastreabilidade experimental** — cada execução sobrescrevia a anterior,
   e a execução não era reprodutível apesar da opção `--semente`
   (seções 3 e 4.1);
3. **de exatidão factual** — afirmações numéricas e uma citação da documentação
   não correspondiam ao que o código de fato produz (seção 4.2).

---

## 2. Revisão de português

### 2.1 Diagnóstico

A varredura foi feita com um script que separa **identificadores de programação**
(que permanecem em ASCII, por convenção) de **texto em língua natural**
(comentários, *docstrings*, mensagens de terminal, comentários de XML e
documentação), aplicando a este último uma lista de palavras que exigem acento
em português.

Os comentários e *docstrings* já estavam, na maior parte, corretamente
acentuados; sobraram três ocorrências. O achado mais sério não foi de acentuação
isolada, mas de terminologia (§2.4): um termo mal traduzido do inglês que
aparecia na saída impressa do programa e, dali, iria para as tabelas do TCC.

### 2.2 Correções de acentuação

| Arquivo | Antes | Depois |
|---|---|---|
| `python/ag_tupc/escritor.py` | `technique="Algoritmo Genetico (DEAP)"` | `technique="Algoritmo Genético (DEAP)"` |
| `python/testes.py` | `"MaxBreaks(0,15): lacunas de 10 nao contam…"` | `…não contam…` |
| `python/testes.py` | `"MaxBlock(25,15): bloco unico de 50 slots…"` | `…bloco único…` |

O caso do `escritor.py` é o mais relevante dos três: essa cadeia vai para o
atributo `technique` do elemento `<solution>`, ou seja, era gravada com erro
dentro de **todo arquivo de solução produzido** — inclusive os que seriam
submetidos ao validador da competição ou anexados ao TCC.

### 2.3 Correções nos dados

O gerador `dados/gerar_instancia_exemplo.py` emitia um comentário XML sem
acentos, replicado quatro vezes dentro de `dados/instancia_exemplo.xml`:

```diff
- <!-- coorte EC1: aulas da turma nao se sobrepoem -->
+ <!-- coorte EC1: aulas da turma não se sobrepõem -->
```

Corrigido tanto no gerador quanto no XML já materializado, para que os dois
fiquem consistentes sem exigir uma regeneração.

### 2.4 Uniformização de terminologia: "duras" → "rígidas"

Diagnóstico à parte da ortografia. O código chamava de **`duras`** o total de
violações de restrições *hard* — tradução literal do inglês — enquanto toda a
documentação (`README.md`, `FUNDAMENTACAO.md`, os próprios comentários do código)
usava, corretamente, **"rígidas"**. O termo aparecia na linha de custo impressa a
cada 25 gerações e no cabeçalho da tabela do experimento, ou seja, ia direto para
as tabelas de resultado do TCC:

```
ocio=1118 duras=0 (dist=0 sala=0) suave=400 (t=0 s=54 d=346)
```

Renomeado para casar com a documentação:

| Onde | Antes | Depois |
|---|---|---|
| Código | `Custo.duras` | `Custo.total_rigidas` |
| Saída | `duras=0` | `rígidas=0` |

O nome escolhido é `total_rigidas` (e não `rigidas`) porque o campo
`violacoes_rigidas` já existe e designa apenas a parcela de *distribuição*; o
total soma essa parcela aos conflitos de sala. Os dois nomes agora dizem
exatamente o que cada número é:

```
total_rigidas = violacoes_rigidas (distribuição) + conflitos_sala
```

### 2.5 O que **não** foi alterado

* **Identificadores, nomes de arquivo e opções de linha de comando**
  (`--populacao`, `--geracoes`, `solucao.xml`, `dominios.py`) continuam em ASCII.
  São vocabulário de programação, não prosa; acentuá-los quebraria compatibilidade
  com scripts existentes sem ganho de correção linguística.
* **Cabeçalhos de CSV** (`geracao,melhor,media,pior`) continuam em ASCII, para
  não depender do *encoding* com que uma planilha abra o arquivo.
* **O arquivo `notas`**, que é a lista de anotações manuscritas do autor
  (contém, p. ex., "preferencias de horarios"). É material de trabalho pessoal;
  reescrevê-lo seria alterar o registro do autor, não corrigir o produto. As
  pendências que ele lista estão recuperadas na seção 7 deste documento.
  (Depois, a pedido do autor, o arquivo virou `notas.md`, com a situação de cada
  item.)

---

## 3. Rastreabilidade: uma pasta própria por resultado

### 3.1 Problema

Antes, cada execução gravava `solucao.xml` (e, opcionalmente, um CSV de
histórico) no diretório corrente. A segunda execução sobrescrevia a primeira. O
repositório inicial já mostrava o sintoma: `python/solucao_2026_1.xml`,
`python/conv_2026_1.csv`, `python/grade_2026_1.html` e
`python/grade_2026_1_salas.html` eram arquivos soltos, sem registro de quais
parâmetros ou semente os produziram.

Para um algoritmo determinístico isso seria apenas desorganização. Para uma
metaheurística é perda de dado experimental: o resultado depende da semente, e a
comparação entre configurações — que é o conteúdo do capítulo de resultados —
depende de conservar todas as tentativas.

(Esses quatro arquivos soltos foram **mantidos** onde estavam, para não descartar
material que possa já estar citado em algum rascunho. Eles são, porém,
redundantes: as execuções regeradas na seção 5 os substituem com procedência
completa, e podem ser removidos com segurança.)

### 3.2 Justificativa metodológica

Barr et al. (1995, *Designing and reporting on computational experiments with
heuristic methods*, *Journal of Heuristics* 1:9–32) — já citado em
`FUNDAMENTACAO.md` §6 como fonte do protocolo experimental — trata o registro
completo das condições de execução como requisito de um experimento
computacional reportável: não basta o melhor valor, é preciso o ambiente, os
parâmetros, a semente e a dispersão que o produziram.

A decisão implementa essa exigência no nível da ferramenta, em vez de deixá-la a
cargo da disciplina do operador.

### 3.3 Convenção de nomes

```
<pasta-base>/<nome-da-instância>_versao_<n>/
<pasta-base>/<nome-da-instância>_experimento_versao_<n>/
```

O `<nome-da-instância>` é o nome do arquivo XML sem extensão, de modo que
`dados/2026_1/instancia_2026_1.xml` produz `instancia_2026_1_versao_1`,
`instancia_2026_1_versao_2`, e assim por diante.

O número de versão é **o menor inteiro ainda livre**, obtido por criação atômica
do diretório (`mkdir` que falha se já existir), e não por contagem prévia — o que
mantém a numeração correta mesmo com duas execuções simultâneas. Com `--versao N`
explícito, o comando **falha** se a pasta já existir, em vez de sobrescrever: um
erro é preferível a apagar um resultado por engano.

A pasta base é `resultados/` por padrão, relativa ao diretório de onde o comando
foi disparado, e configurável com `--resultados`. Como os comandos rodam de
`python/`, o `README.md` recomenda `--resultados ../resultados`, para que tudo
fique numa única pasta na raiz do repositório.

### 3.4 Conteúdo de cada pasta

**Execução única** (`python -m ag_tupc.main`):

| Arquivo | Conteúdo | Para que serve no TCC |
|---|---|---|
| `solucao.xml` | solução no formato `<solution>` da ITC 2019 | anexo; entrada do validador oficial |
| `convergencia.csv` | melhor, média e pior aptidão por geração | gráfico de convergência |
| `grade_coortes.html` | grade horária, uma tabela por coorte | figura da grade resultante |
| `grade_salas.html` | a mesma grade, uma tabela por sala | verificação de ocupação de salas |
| `resumo.md` | parâmetros, custo decomposto, instância e ambiente | tabela de resultados, já formatada em Markdown |
| `execucao.json` | os mesmos dados em forma legível por máquina | agregação de várias execuções em script |
| `log.txt` | transcrição do que apareceu no terminal | rastro de auditoria |

**Experimento** (`experimento.py`), com R repetições:

| Arquivo | Conteúdo |
|---|---|
| `execucoes.csv` | uma linha por repetição: semente, F, ociosidade, rígidas, suave, segundos |
| `convergencia.csv` | curvas de todas as repetições, com coluna `execucao` |
| `melhor_solucao.xml` | a melhor solução entre as R repetições |
| `resumo.md` | estatísticas agregadas + comparação com a linha de base aleatória |
| `experimento.json` | os mesmos dados em JSON |
| `log.txt` | transcrição do terminal |

O `resumo.md` é gerado com as três decomposições que o texto do TCC precisa
distinguir — ociosidade (o critério minimizado), violações rígidas (viabilidade)
e penalidades suaves (qualidade) — cada linha com uma coluna explicando o que
aquele número significa, para que a tabela possa ser lida fora do contexto do
código.

### 3.5 Implementação

* Novo módulo `python/ag_tupc/resultados.py`: numeração de versão, criação da
  pasta, classe `Tee` (duplica o terminal em `log.txt`) e a classe `Execucao`,
  que serializa os metadados em JSON e em Markdown.
* Novo módulo `python/ag_tupc/grade.py`: a geração da grade em HTML, que antes
  vivia apenas em `python/visualizar.py`, foi movida para dentro do pacote, para
  que `ag_tupc.main` possa desenhar as grades da própria execução sem duplicar
  código nem inverter a dependência (`visualizar.py` importava `ag_tupc`).
  `visualizar.py` continua existindo como interface de linha de comando avulsa,
  agora um invólucro fino sobre `ag_tupc.grade` — útil para redesenhar a grade de
  uma solução antiga. **A CLI e os argumentos não mudaram.**
* `python/ag_tupc/main.py` reescrito: cria a pasta, grava os sete arquivos,
  ganha `--resultados`, `--versao` e `--sem-grades`. O CSV de convergência passou
  a ser sempre gravado (a antiga opção `--historico` deixou de fazer sentido,
  porque o arquivo tem lugar fixo dentro da pasta); `-o/--saida` foi removido
  pelo mesmo motivo.
* `python/experimento.py` reescrito: mesma disciplina de pasta, mais
  `--semente-inicial`, `--resultados` e `--versao`, e a gravação da melhor
  solução entre as repetições, que antes se perdia.

---

## 4. Correções de comportamento e de exatidão

### 4.1 Bug de reprodutibilidade no AG

Este foi o achado mais grave do trabalho, e apareceu por acidente: ao rodar
`experimento.py` duas vezes com **exatamente a mesma linha de comando** — mesmas
sementes 1000–1004, mesma população, mesmas gerações —, os resultados vieram
diferentes (F médio 4436,00 na primeira rodada, 4302,60 na segunda).

**Diagnóstico.** `AGTimetabling` cria um gerador próprio,
`self.rng = random.Random(cfg.semente)`, e o usa na inicialização da população,
no cruzamento e na mutação. A seleção, porém, era delegada ao DEAP:

```python
tb.register("select", tools.selTournament, tournsize=self.cfg.torneio)
```

`deap.tools.selTournament` sorteia pelo módulo **`random` global**, que
`--semente` nunca semeia. O resultado é que o operador de seleção — o que decide
quem se reproduz, ou seja, o coração da pressão seletiva — era sorteado de um
fluxo aleatório fora de controle. Confirmado com um teste mínimo (mesma instância,
`semente=7`, população 30, 20 gerações):

```
F= 68764.0 | ocio=182 rígidas=2 (dist=2 sala=0) suave=18
F= 34520.0 | ocio=205 rígidas=1 (dist=1 sala=0) suave=24
```

Isso contradizia frontalmente a afirmação de `FUNDAMENTACAO.md` §6 — "a semente é
parâmetro explícito, garantindo reprodutibilidade" — e comprometeria o capítulo
de resultados: nenhum número reportado poderia ser
reproduzido por um leitor, nem por uma banca.

**Correção.** A seleção por torneio passou a ser implementada no próprio módulo
(`AGTimetabling._torneio`), sorteando em `self.rng`. O operador é idêntico ao do
DEAP — `k` sorteios com reposição de `tournsize` candidatos, vencendo o de melhor
aptidão —, apenas com a fonte de aleatoriedade correta. Foi preferido a chamar
`random.seed(semente)` no construtor, que resolveria o sintoma mas deixaria o
algoritmo dependente de estado global e alteraria o gerador de quem importa o
módulo. Com isso, nenhuma operação do AG depende mais do `random` global.

Verificação — três execuções consecutivas com a mesma semente:

```
F= 103829.0 | ocio=176 rígidas=3 (dist=2 sala=1) suave=94
F= 103829.0 | ocio=176 rígidas=3 (dist=2 sala=1) suave=94
F= 103829.0 | ocio=176 rígidas=3 (dist=2 sala=1) suave=94
```

A verificação definitiva foi feita no nível do experimento completo: o comando
de 5 repetições da seção 5.3 (36.000 avaliações cada) foi executado duas vezes,
em pastas diferentes, e os dois `execucoes.csv` saíram **idênticos** — mesmas
cinco linhas de objetivo, ociosidade, violações rígidas e penalidade suave.

Todos os resultados da seção 5 foram regerados depois desta correção.

**Nota de leitura para o TCC.** Qualquer resultado obtido com o código anterior a
esta correção deve ser descartado ou reproduzido: não é que estivesse errado —
o AG funcionava e as soluções eram válidas —, é que não é possível reconstituí-lo,
e um número que não se reproduz não sustenta uma afirmação experimental.

### 4.2 Exatidão factual da documentação

Encontradas ao verificar as afirmações do `README.md` e do `FUNDAMENTACAO.md`
contra a execução real. Todas eram números ou citações que iriam para o TCC.

| Onde | Afirmava | Verificado | Correção |
|---|---|---|---|
| `README.md`, `FUNDAMENTACAO.md` §7 | "o mesmo conjunto de **40** casos" | a suíte executa **48** asserções | 40 → 48 |
| `README.md`, `FUNDAMENTACAO.md` §1 | espaço de busca da instância de exemplo "≈10⁵⁰" | o próprio relatório de domínios imprime `10^44` | 10⁵⁰ → 10⁴⁴ |
| `FUNDAMENTACAO.md` §2 | "O solver de referência (UniTime) é descrito em Müller e Rudová (2020/2022)" | a lista de referências não tem esse trabalho; tem Müller e Rudová (2016) | citação ajustada para (2016), que é a que está na lista |
| `python/ag_tupc/restricoes.py` | `if ordenado: ok = pred(...) else: ok = pred(...)` | os dois ramos eram idênticos | ramo removido; comentário explica que a ordem de declaração (i &lt; j) já é preservada pela iteração, que é o que o `Precedence` exige |

Acrescentado ainda um `.gitignore` (ignora `resultados/`, `__pycache__/`
e `.idea/`), já que a nova disciplina de pastas produz muitos
artefatos por execução, e eles não devem entrar no controle de versão.

---

## 5. Resultados verificados

Ambiente: Windows 11, Python 3.14.3 com DEAP 1.4.

### 5.1 Conformidade com a especificação

| Suíte | Casos | Resultado | Fator M na instância de exemplo |
|---|---|---|---|
| `python/testes.py` | 48 | 48/48 passam | 15270 |

Cada caso reproduz uma fórmula da §3.5 da especificação, incluindo os
casos-limite que separam uma leitura correta de uma aproximada: `SameTime` com
durações diferentes, `SameDays` por inclusão de subconjunto, `Precedence`
comparando semana antes de dia, `MergeBlocks` exatamente no limiar S e
`SameAttendees` com tempo de deslocamento igual à lacuna.

O fator de dominância `M` também é verificado. Ele é um bom teste de integração
porque depende de toda a estrutura da instância — domínios, penalidades de tempo
e de sala, restrições suaves, coortes, dias e semanas: um único valor lido ou
computado errado em qualquer um desses caminhos produziria um `M` diferente.

### 5.2 Instância real 2026/1

`dados/2026_1/instancia_2026_1.xml` — 93 aulas alocáveis, 42 coortes derivadas
das restrições rígidas, domínio médio de 187 alelos por gene, espaço de busca da
ordem de 10²⁰¹, M estimado = 149875.

População 120, 300 gerações (36.000 avaliações), semente 42:

| Pasta | Ociosidade | Violações rígidas | Suave | F | Tempo |
|---|---|---|---|---|---|
| `resultados/instancia_2026_1_versao_1/` | 592 | **0** | 376 | 3904,0 | 25,7 s |

A execução encontra solução **viável**: nenhuma restrição rígida de distribuição
violada e nenhum conflito de sala. O que resta no custo é qualidade — 592 slots
de ociosidade acumulada entre as 42 coortes e 376 de penalidade suave.

Trajetória de convergência (`convergencia.csv`):

| Geração | Melhor F | Ociosidade | Rígidas | Suave |
|---|---|---|---|---|
| 1 | 8.256.795 | 2522 | 55 | 1166 |
| 25 | 1.809.119 | 2869 | 12 | 827 |
| 50 | 306.877 | 2439 | 2 | 520 |
| 100 | 155.280 | 1815 | 1 | 411 |
| 200 | 4.650 | 1078 | **0** | 402 |
| 300 | 3.904 | 592 | 0 | 376 |

A curva mostra as duas fases induzidas pelo fator de dominância `M`
(`FUNDAMENTACAO.md` §5.2). Na primeira, até a viabilidade ser atingida entre as
gerações 175 e 200, a busca gasta o esforço eliminando violações rígidas (55 → 0)
e a ociosidade chega a **piorar** (2522 na geração 1 para 2869 na geração 25),
porque cada violação custa M = 149875 e o termo `M·H(x)` domina tudo o mais. Na
segunda, com H(x) = 0, o único termo que ainda varia de forma significativa é a
ociosidade, que cai de 1078 (geração 200) para 592 (geração 300) — uma redução de
45% no critério que o trabalho efetivamente minimiza.

O salto de F entre as gerações 175 e 200 (154.578 → 4.650) é a assinatura visual
dessa transição: a última violação rígida sendo eliminada retira de uma só vez as
149.875 unidades de penalidade. É exatamente o comportamento lexicográfico
"viabilidade antes de qualidade" que a formulação pretende induzir, e o gráfico
de `convergencia.csv` é material direto para o capítulo de resultados.

### 5.3 Protocolo experimental

`experimento.py` sobre a instância 2026/1: 5 execuções independentes (sementes
1000–1004), população 120, 300 gerações, comparadas à melhor de 36.000 amostras
aleatórias uniformes nos domínios — a linha de base de **mesmo orçamento de
avaliações**. Saída completa em
`resultados/instancia_2026_1_experimento_versao_1/`.

| Execução | Semente | F | Ociosidade | Violações rígidas | Suave | Tempo |
|---|---|---|---|---|---|---|
| 1 | 1000 | 4504,0 | 1052 | 0 | 398 | 25,0 s |
| 2 | 1001 | 4600,0 | 1164 | 0 | 390 | 24,5 s |
| 3 | 1002 | 4495,0 | 937 | 0 | 403 | 24,9 s |
| 4 | 1003 | 5451,0 | 933 | 0 | 499 | 24,2 s |
| 5 | 1004 | **4105,0** | **749** | 0 | 382 | 24,2 s |

| Estatística | Valor |
|---|---|
| F médio | 4631,00 |
| F desvio-padrão | 496,15 |
| F mínimo / máximo | 4105,0 / 5451,0 |
| Ociosidade média | 967,00 |
| Ociosidade mínima | 749 |
| **Soluções viáveis** | **5/5** |
| Tempo médio por execução | 24,6 s |

Linha de base aleatória, com as mesmas 36.000 avaliações:
F = 7.207.777,0, com ociosidade 2373, **48 violações rígidas** (33 de
distribuição e 15 conflitos de sala) e penalidade suave 1198.

**Redução do AG sobre a linha de base: 99,9%.**

A leitura correta desse número, para o texto do TCC, é que a diferença de três
ordens de grandeza vem quase toda do termo `M·H(x)`: a amostragem aleatória não
produz nenhuma solução viável, e cada uma das suas 48 violações rígidas custa
M = 149875. A comparação demonstra, portanto, que **o AG encontra a região
viável**, coisa que a amostragem uniforme de mesmo orçamento não faz — não que
ele melhore a ociosidade em 99,9%. A evidência sobre a ociosidade é outra, e está
na §5.2: dentro da região viável, ela cai de 1078 (geração 200, primeira solução
viável) para 592 (geração 300), uma redução de 45% no critério que o trabalho
efetivamente minimiza.

O desvio-padrão de 496,15 sobre média 4631 (coeficiente de variação de 10,7%),
com 5/5 execuções viáveis, indica que a configuração é estável no que importa
mais: **a viabilidade não depende de sorte na semente** — todas as 5 execuções
chegaram a 0 violações rígidas. A qualidade dentro da região viável varia mais
(de F = 4105 a F = 5451, sendo a execução 4 a destoante, com penalidade suave 499
contra ~390 das demais), o que sugere que 300 gerações ainda não esgotam a fase
de refino e que aumentar o orçamento — ou o número de repetições — é a direção
natural para o capítulo de resultados.

Todos estes números são reprodutíveis: repetir o comando da seção 6 com as mesmas
sementes produz exatamente esta tabela, o que só passou a ser verdade depois da
correção descrita em §4.1.

---

## 6. Como reproduzir

Os resultados da seção 5 foram obtidos com uma versão anterior da função
objetivo, com um termo que depois foi removido do código (as lacunas entre
aulas passaram a ser penalizadas só pelo `MaxBreaks` da instância; ver
`FUNDAMENTACAO.md` §5.1). Para reproduzi-los, use o código daquele momento:

```bash
git checkout 3b29efc
cd python
pip install deap
python testes.py
python -m ag_tupc.main ../dados/2026_1/instancia_2026_1.xml \
    --populacao 120 --geracoes 300 --resultados ../resultados
python experimento.py ../dados/2026_1/instancia_2026_1.xml \
    --repeticoes 5 --resultados ../resultados
```

Cada comando cria a próxima pasta `_versao_N` livre; nada é sobrescrito.

---

## 7. Pendências

Itens levantados pelo autor no arquivo `notas.md` e ainda não implementados,
recuperados aqui para não se perderem:

1. **Justificar o peso `W_o` da ociosidade.** Hoje é 1,0 por padrão, sem
   calibração documentada. Precisa ou de justificativa, ou de um estudo de
   sensibilidade (rodar o experimento variando `--peso-ociosidade` e reportar o
   efeito) — o que a estrutura de pastas versionadas agora torna trivial de
   registrar.
2. **Restrições fracas.** Revisar quais restrições suaves da instância 2026/1
   estão de fato ativas e com que penalidade. O levantamento está em
   `FUNDAMENTACAO.md` §5.4; falta justificar os parâmetros e as penalidades,
   cuja origem não está registrada.
3. **Aulas casadas.** Garantir que disciplinas que devem ocorrer em bloco
   estejam expressas como `SameDays`/`SameStart` no XML.
4. **Preferências de horário** (p. ex. turmas iniciais pela manhã). No modelo
   ITC 2019 isso é `penalty` nas opções `<time>` da própria `<class>`, não um
   novo termo na função objetivo — a infraestrutura já existe (`penal_tempo`),
   falta preencher as penalidades na geração da instância.
5. **Penalidade por tipo de restrição, e não por combinação.** Evitar que o
   número de pares violados dentro de um mesmo grupo infle a penalidade de forma
   desproporcional.
6. **Evitar ponderação manual.** O modo alternativo já está implementado — as
   regras de viabilidade de Deb (2000), sem parâmetro de penalização
   (`Avaliador.chave_deb`, ver `FUNDAMENTACAO.md` §5.2). Falta ligá-lo ao
   operador de seleção e comparar empiricamente com a penalização escalar, o que
   renderia uma seção própria de resultados.

---

## 8. Mapa de arquivos

Marcados com ▲ os arquivos criados nesta rodada de trabalho e com ● os
modificados.

```
.gitignore                            ▲ ignora resultados/, __pycache__, .idea/
README.md                             ● uso, nova estrutura de saída, correções factuais
FUNDAMENTACAO.md                      ● correções factuais + §6 sobre rastreabilidade
HISTORICO.md                          ▲ este documento
notas.md                                anotações do autor, com a situação de cada item

dados/
  gerar_instancia_exemplo.py          ● comentário XML acentuado
  instancia_exemplo.xml               ● comentários acentuados
  coortes_exemplo.json / .txt           agrupamentos usados na ociosidade
  2026_1/instancia_2026_1.xml           instância real do semestre

python/
  ag_tupc/
    modelo.py                           tipos de dados, bitstrings, slots
    leitor.py                           parser do <problem>
    dominios.py                         domínio D_i de cada aula (poda unária)
    restricoes.py                     ● ramo duplicado removido
    avaliacao.py                      ● duras → total_rigidas
    ag.py                               AG em DEAP
    escritor.py                       ● "Algoritmo Genético" acentuado
    grade.py                          ▲ grade horária em HTML (movida de visualizar.py)
    resultados.py                     ▲ pasta versionada, Tee, resumo e JSON
    main.py                           ● reescrito: grava tudo na pasta da execução
  testes.py                           ● dois textos acentuados, total_rigidas
  experimento.py                      ● reescrito: pasta própria, melhor solução salva
  visualizar.py                       ● agora um invólucro sobre ag_tupc.grade

resultados/                             uma pasta por execução (fora do controle de versão)
```
