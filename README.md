# AG-TUPC — modelo do curso no formato ITC 2019 + avaliador + AG validador

Modelo do problema de horários do curso de Engenharia de Computação do
CEFET-MG Campus Timóteo, registrado no formato XML da International
Timetabling Competition 2019. O repositório traz a instância do semestre
2026/1, o avaliador das restrições, a avaliação da grade usada pela
coordenação (alocação original) dentro do modelo e um algoritmo genético que
serve de validador: verifica que o modelo permite gerar grades viáveis
automaticamente.

## Estrutura

```
python/
  ag_tupc/
    modelo.py       tipos de dados + aritmética de bitstrings e slots
    leitor.py       parser do <problem> (ElementTree)
    dominios.py     construção do domínio D_i de cada aula (poda unária)
    restricoes.py   as 19 restrições de distribuição da §3.5
    avaliacao.py    função objetivo: M·rígidas + suaves
    ag.py           AG em DEAP (torneio, uniforme, elitismo)
    escritor.py     serialização do <solution>
    original.py     alocação original da coordenação, lida da instância
    grade.py        grade horária em HTML
    resultados.py   pasta versionada, resumo e log de cada execução
    main.py         CLI
  testes.py         62 casos de conformidade, da alocação original, das regras de Deb
                    e da versão em português
  avaliar_original.py  avalia no modelo a grade usada pela coordenação
  experimento.py    R execuções + linha de base aleatória
  calibracao.py     grade fatorial de parâmetros com orçamento fixo
  visualizar.py     CLI avulsa da grade horária
  comparar_grades.py  grade oficial e uma solução lado a lado, por turma (TikZ)

dados/
  ajustar_instancia.py            gera a instância de um semestre a partir do
                                  levantamento e das regras (sem dados do curso)
  2026_1/levantamento_2026_1.xml  levantamento da grade do semestre 2026/1
                                  (professores por código, P01 a P22)
  2026_1/regras_2026_1.json       regras do modelo no semestre: pesos, turno,
                                  optativas e restrição de janelas
  2026_1/instancia_2026_1.xml     instância 2026/1 gerada (não editar à mão)
  traduzir_pt.py                  gera as versões em português dos XML
  termos_pt.json                  termos do formato traduzidos para o português
  2026_1/instancia_2026_1_pt.xml     versão em português da instância (gerada)
  2026_1/levantamento_2026_1_pt.xml  versão em português do levantamento (gerada)
```

## Uso

```bash
pip install deap
cd python

python testes.py                        # validação

python avaliar_original.py ../dados/2026_1/instancia_2026_1.xml \
    --resultados ../resultados          # a grade manual no modelo

python -m ag_tupc.main ../dados/2026_1/instancia_2026_1.xml \
    --semente 1000 --resultados ../resultados

python experimento.py ../dados/2026_1/instancia_2026_1.xml \
    --repeticoes 10 --resultados ../resultados

python calibracao.py ../dados/2026_1/instancia_2026_1.xml \
    --resultados ../resultados          # calibração na instância
```

Sem flags, os parâmetros do AG são os da calibração descrita na monografia,
feita na instância 2026/1 (P = 60, G = 600, p_c = 0,9, p_m = 1,0, k = 5,
elite 2). Os valores de
Arias-Osorio e Mora-Esquivel (2020), testados como alternativa, são
reproduzidos por `--populacao 50 --geracoes 40 --pc 1.0 --torneio 2` com
`--pm 1.0 --pgene 0.1` (mutação por gene) ou `--pm 0.1` (por indivíduo).

## Saída: uma pasta por execução

Nenhum comando sobrescreve resultado anterior. Cada execução cria um diretório
numerado dentro da pasta base, indicada por `--resultados`. O padrão é
`resultados/` **relativo ao diretório de onde o comando foi disparado**; como os
comandos rodam de `python/`, passe `--resultados ../resultados` para que tudo
fique numa única pasta na raiz do repositório:

```
resultados/
  instancia_2026_1_versao_1/
    solucao.xml         solução no formato <solution> da ITC 2019
    convergencia.csv    melhor, média e pior aptidão por geração, rígidas do melhor
    grade_coortes.html  grade horária, uma tabela por coorte
    grade_salas.html    a mesma grade, uma tabela por sala
    resumo.md           parâmetros, custo decomposto e ambiente
    execucao.json       os mesmos dados em forma legível por máquina
    log.txt             transcrição do que apareceu no terminal
  instancia_2026_1_versao_2/
    ...
```

O número de versão é o menor ainda livre. Para fixá-lo, use `--versao N` — o
comando falha se a pasta já existir, em vez de apagar o resultado anterior.

Os resumos registram o ambiente da máquina, para citar junto com os tempos:
processador, núcleos lógicos, memória, sistema, Python e DEAP (chave `ambiente`
dos arquivos JSON). O AG roda em um único processo, isto é, em um núcleo.
`ag_tupc.main` grava o tempo da execução; `experimento.py`, a média, o mínimo,
o máximo e o total das repetições; e `calibracao.py`, o tempo total e por
execução da grade de parâmetros.

O `experimento.py` grava em `<instancia>_experimento_versao_N/`, com
`execucoes.csv` (uma linha por repetição), `convergencia.csv` (todas as
repetições, com coluna `execucao`), `melhor_solucao.xml`, `experimento.json` e
`resumo.md` comparando o AG à linha de base aleatória de mesmo orçamento. Em
`execucoes.csv`, a coluna `custo_qualidade` é o S da monografia, com os pesos
de `<optimization>`; `suave` é a soma das penalidades sem pesos. O resumo traz
também média, desvio-padrão, mediana, mínimo e máximo de S só das execuções
viáveis.

O `calibracao.py` grava em `<instancia>_calibracao_versao_N/`, com
`execucoes.csv`, `ranking.csv` (configurações ordenadas pelo número de execuções
viáveis e depois pela mediana de F, com o valor-p de Mann-Whitney contra a
primeira), `efeitos.csv` (efeito de cada valor de parâmetro) e `resumo.md`. O
padrão é a grade P ∈ {60, 120, 240}, p_m ∈ {0,2; 0,5; 1,0}, p_c ∈ {0,7; 0,9} e
k ∈ {2, 3, 5}, com 36 000 avaliações (G = 36 000 / P) e sementes 5000 a 5009.

## Alocação original

A instância guarda a grade que a coordenação usou no semestre: o horário é a
opção `<time>` seguida do comentário `alocação original`, e a sala é a
`<room>` de penalidade zero. `avaliar_original.py` reconstrói essa grade,
verifica se cada par (horário, sala) está no domínio da aula e a avalia pela
mesma função objetivo das soluções do AG. Grava em
`<instancia>_original_versao_N/`: `solucao.xml`, as duas grades em HTML,
`avaliacao.json` e `resumo.md`, com H e S decompostos, as restrições por tipo
e a carga e a jornada de cada coorte.

Para redesenhar a grade de uma solução já existente:

```bash
python visualizar.py ../dados/2026_1/instancia_2026_1.xml \
    ../resultados/instancia_2026_1_versao_1/solucao.xml -o grade.html
```

## Comparação com a grade oficial

`comparar_grades.py` desenha, para cada turma, a semana da grade oficial e a de
uma solução lado a lado, em TikZ (as figuras do Apêndice D da monografia), e
imprime, por turma e no total, os encontros obrigatórios fora do turno
designado, os encontros fora da sala da grade oficial e as janelas das duas
grades:

```bash
python -m ag_tupc.main ../dados/2026_1/instancia_2026_1.xml --semente 1004 \
    --resultados ../resultados
python comparar_grades.py ../dados/2026_1/instancia_2026_1.xml \
    ../resultados/instancia_2026_1_versao_N/solucao.xml \
    --rotulo "Semente 1004" -o comparacao_figuras.tex
```

## Parâmetros

| Flag | Padrão | Efeito |
|---|---|---|
| `--resultados` | `resultados` | pasta base das execuções |
| `--versao` | — | fixa o número da versão (padrão: próximo livre) |
| `--populacao` | 60 | tamanho da população |
| `--geracoes` | 600 | número de gerações |
| `--pc` | 0,7 | probabilidade de cruzamento por par |
| `--pm` | 1,0 | probabilidade de aplicar mutação ao indivíduo |
| `--pgene` | 1/n | probabilidade de mutação de cada gene do indivíduo mutado |
| `--torneio` | 5 | tamanho do torneio |
| `--elite` | 2 | indivíduos preservados por geração |
| `--semente` | 42 | semente do gerador (reprodutibilidade) |
| `--deb` | desligado | compara indivíduos pelas regras de viabilidade de Deb (2000), sem M |
| `--fator-dominancia` | estimado | fixa M em vez de estimá-lo a partir da instância |
| `--sem-grades` | — | não gerar as grades em HTML (só `ag_tupc.main`) |

`experimento.py` aceita as mesmas flags, exceto `--semente` e `--sem-grades`,
além de `--repeticoes` e `--semente-inicial` (padrão 1000). Sem essas flags, o comportamento é o da ITC 2019 com M
estimado.

## Instância 2026/1

`dados/2026_1/instancia_2026_1.xml` é gerada por `dados/ajustar_instancia.py`
a partir de dois arquivos de dados:

* `dados/2026_1/levantamento_2026_1.xml`, o registro do levantamento da grade
  publicada do semestre (encontros, opções, indisponibilidades, professores por
  código e turmas);
* `dados/2026_1/regras_2026_1.json`, os parâmetros das restrições que não vêm da
  grade:
  - pesos `time="3"` e `room="1"` de `<optimization>`;
  - critério de turno: o turno designado das turmas iniciais (EC1 a EC5) é a
    manhã, e o das demais (EC7 a EC10), a tarde (`penalty="6"` nas opções
    `<time>` fora do turno; 1 772 das 4 131 opções);
  - optativas pela matriz curricular (TE. Prog. C em EC4, Inglês II e Tec. Prog.
    em EC5, DM em EC7 e TEES. DBF em EC8), que continuam na `NotOverlap` forte
    da turma, mas não recebem a penalidade de turno e saem de `MaxDayLoad`,
    `WorkDay` e `MaxBreaks` da turma;
  - janelas: `MaxBreaks(0,12)` com `penalty="2"` em cada turma ou subturma, isto
    é, cada intervalo de uma hora ou mais entre aulas do mesmo dia é penalizado;
  - choques entre agrupamentos (`choques_entre_agrupamentos`): em EC3 (G1/G2 e
    T1/T2/T3) e em EC7 (G1/G2 e Grupo 1/Grupo 2), a turma tem dois agrupamentos
    de subturmas, e uma `NotOverlap` forte para cada par de subturmas de
    agrupamentos diferentes reúne só os encontros específicos das duas (10 ao
    todo).

O script não contém nenhum dado do curso. Um novo semestre exige um novo
levantamento e um novo arquivo de regras. Não edite a instância à mão; altere o
levantamento ou as regras e regenere:

```bash
cd dados
python ajustar_instancia.py        # padrão: 2026_1
python ajustar_instancia.py --levantamento 2026_2/levantamento_2026_2.xml \
    --regras 2026_2/regras_2026_2.json --saida 2026_2/instancia_2026_2.xml
```

## Versão em português

`dados/2026_1/instancia_2026_1_pt.xml` e `dados/2026_1/levantamento_2026_1_pt.xml`
são a instância e o levantamento com os termos do formato traduzidos para o
português (os da monografia, seção 5.5): `<class>` é `<encontro>`,
`<distribution>` é `<restricao>`, `limit` é `vagas`, `NotOverlap` é
`NaoSobrepostos`, e assim por diante. Só os nomes mudam; a estrutura e os valores
são os da versão padrão. Os termos estão em `dados/termos_pt.json`, e as citações
de tags, atributos e tipos nos comentários explicativos também são traduzidas.

A versão padrão continua a entrada única do avaliador e do AG. As versões em
português são derivadas, só para leitura, e não devem ser editadas à mão:
depois de regerar a instância, regere-as também. Um caso de `testes.py` falha
se estiverem desatualizadas.

```bash
cd dados
python traduzir_pt.py              # instância e levantamento de 2026/1
python traduzir_pt.py --verificar  # só confere se estão em dia
python traduzir_pt.py --entrada 2026_2/instancia_2026_2.xml \
    --saida 2026_2/instancia_2026_2_pt.xml
```

## Estendendo

**Novo tipo de restrição.** Acrescentar o predicado em `restricoes.py`
(`_BINARIOS`). Nada mais muda: o avaliador itera sobre os tipos declarados no
XML.

**Compatibilidade de tipo de sala** (ex.: aulas de laboratório só em labs)
**não** é penalidade — é domínio. Basta enumerar apenas as `<room>` válidas
dentro de cada `<class>` no XML; a poda em `dominios.py` faz o resto.

**Outro critério de qualidade.** Adicionar um termo em `Avaliador.custo` e
somá-lo em `escalar`. Manter o novo termo abaixo de `M` preserva a semântica de
restrição suave.

## Estado verificado

* 62/62 testes passam;
* instância 2026/1: 93 encontros alocáveis, espaço ≈10²⁰¹, 1 772 opções de
  horário penalizadas, M = 114983;
* grade manual (alocação original): viável, S = 364 (18 encontros fora do turno,
  324, e 2 janelas, 40);
* execuções reprodutíveis: a mesma semente produz exatamente o mesmo resultado.
