# AG-TUPC — leitor ITC 2019 + algoritmo genético

Algoritmo genético para o *University Course Timetabling Problem*, lendo e
escrevendo o formato XML da International Timetabling Competition 2019.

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
    grade.py        grade horária em HTML
    resultados.py   pasta versionada, resumo e log de cada execução
    main.py         CLI
  testes.py         55 casos de conformidade e das regras de Deb
  experimento.py    R execuções + linha de base aleatória
  calibracao.py     grade fatorial de parâmetros com orçamento fixo
  visualizar.py     CLI avulsa da grade horária

dados/
  ajustar_instancia_2026_1.py  deriva a v2 da instância 2026/1
  2026_1/instancia_2026_1.xml     instância real do semestre 2026/1
  2026_1/instancia_2026_1_v2.xml  a mesma, com preferência de turno por turma
```

## Uso

```bash
pip install deap
cd python

python testes.py                        # validação

python -m ag_tupc.main ../dados/2026_1/instancia_2026_1.xml \
    --populacao 120 --geracoes 300 --resultados ../resultados

python experimento.py ../dados/2026_1/instancia_2026_1.xml \
    --repeticoes 30 --resultados ../resultados

python calibracao.py ../dados/2026_1/instancia_2026_1.xml \
    --resultados ../resultados
```

Sem flags, os parâmetros do AG são os da calibração descrita na monografia
(P = 120, G = 300, p_c = 0,9, p_m = 1,0, k = 5, elite 2).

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

Para redesenhar a grade de uma solução já existente:

```bash
python visualizar.py ../dados/2026_1/instancia_2026_1.xml \
    ../resultados/instancia_2026_1_versao_1/solucao.xml -o grade.html
```

## Parâmetros

| Flag | Padrão | Efeito |
|---|---|---|
| `--resultados` | `resultados` | pasta base das execuções |
| `--versao` | — | fixa o número da versão (padrão: próximo livre) |
| `--populacao` | 120 | tamanho da população |
| `--geracoes` | 300 | número de gerações |
| `--pc` | 0,9 | probabilidade de cruzamento por par |
| `--pm` | 1,0 | probabilidade de aplicar mutação ao indivíduo |
| `--torneio` | 5 | tamanho do torneio |
| `--elite` | 2 | indivíduos preservados por geração |
| `--semente` | 42 | semente do gerador (reprodutibilidade) |
| `--deb` | desligado | compara indivíduos pelas regras de viabilidade de Deb (2000), sem M |
| `--fator-dominancia` | estimado | fixa M em vez de estimá-lo a partir da instância |
| `--sem-grades` | — | não gerar as grades em HTML (só `ag_tupc.main`) |

`experimento.py` aceita as mesmas flags, exceto `--semente` e `--sem-grades`,
além de `--repeticoes` e `--semente-inicial` (padrão 1000). Sem essas flags, o comportamento é o da ITC 2019 com M
estimado.

## Instância 2026/1 v2

`dados/2026_1/instancia_2026_1_v2.xml` é derivada da original por
`dados/ajustar_instancia_2026_1.py`, com a
preferência de turno das turmas: as iniciais (EC1 a EC5) preferem a manhã, e as
demais (EC7 a EC10), a tarde (`penalty="6"` nas opções `<time>` fora do turno;
2 024 das 4 131 opções). Os pesos de `<optimization>` passam a `time="3"` e
`room="1"`. As restrições de distribuição são as mesmas da original, inclusive
`MaxBreaks`, que nas duas tem penalidade zero. Não edite a v2 à mão; altere o script e regenere:

```bash
cd dados
python ajustar_instancia_2026_1.py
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

* 55/55 testes passam;
* instância 2026/1: 93 aulas alocáveis, espaço ≈10²⁰¹, M = 131429;
* instância 2026/1 v2: 2 024 opções de horário penalizadas, M = 132605;
* execuções reprodutíveis: a mesma semente produz exatamente o mesmo resultado.
