# AG-TUPC — leitor ITC 2019 + algoritmo genético

Algoritmo genético para o *University Course Timetabling Problem*, lendo e
escrevendo o formato XML da International Timetabling Competition 2019.

A justificativa bibliográfica de cada decisão de projeto está em
[`FUNDAMENTACAO.md`](FUNDAMENTACAO.md); o histórico de desenvolvimento, em
[`HISTORICO.md`](HISTORICO.md).

## Estrutura

```
python/
  ag_tupc/
    modelo.py       tipos de dados + aritmética de bitstrings e slots
    leitor.py       parser do <problem> (ElementTree)
    dominios.py     construção do domínio D_i de cada aula (poda unária)
    restricoes.py   as 19 restrições de distribuição da §3.5
    avaliacao.py    função objetivo: ociosidade + M·rígidas + suaves
    ag.py           AG em DEAP (torneio, uniforme, elitismo)
    escritor.py     serialização do <solution>
    grade.py        grade horária em HTML
    resultados.py   pasta versionada, resumo e log de cada execução
    main.py         CLI
  testes.py         48 casos de conformidade com a especificação
  experimento.py    R execuções + linha de base aleatória
  visualizar.py     CLI avulsa da grade horária

dados/
  gerar_instancia_exemplo.py   gera uma instância de teste com a malha
                               de períodos do CEFET-MG Timóteo
  instancia_exemplo.xml
  coortes_exemplo.json / .txt
  2026_1/instancia_2026_1.xml  instância real do semestre 2026/1
```

## Uso

```bash
pip install deap
cd python

python testes.py                        # validação

python -m ag_tupc.main ../dados/2026_1/instancia_2026_1.xml \
    --populacao 120 --geracoes 300 --resultados ../resultados

python experimento.py ../dados/2026_1/instancia_2026_1.xml \
    --repeticoes 10 --resultados ../resultados
```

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
    convergencia.csv    melhor, média e pior aptidão por geração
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
repetições, com coluna `execucao`), `melhor_solucao.xml` e `resumo.md`
comparando o AG à linha de base aleatória de mesmo orçamento.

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
| `--populacao` | 100 | tamanho da população |
| `--geracoes` | 300 | número de gerações |
| `--pc` | 0,9 | probabilidade de cruzamento por par |
| `--pm` | 0,2 | probabilidade de aplicar mutação ao indivíduo |
| `--torneio` | 3 | tamanho do torneio |
| `--elite` | 2 | indivíduos preservados por geração |
| `--semente` | 42 | semente do gerador (reprodutibilidade) |
| `--peso-ociosidade` | 1,0 | W_o na função objetivo |
| `--folga-tolerada` | 3 | lacunas ≤ 3 slots (15 min) não contam como ociosidade |
| `--teto-lacuna` | 288 | lacunas ≥ esse valor são ignoradas; 288 = contar tudo |
| `--coortes` | — | agrupamento usado no cálculo da ociosidade |
| `--sem-grades` | — | não gerar as grades em HTML |

## Coortes

A ociosidade é medida **por coorte** (turma ou grupo). O arquivo de coortes é
opcional — JSON no formato `{"EC1": ["id_aula_1", ...], ...}`. Sem arquivo, as
coortes são derivadas dos grupos rígidos de `NotOverlap`/`SameAttendees` da
própria instância.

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

* 48/48 testes de conformidade passam, com o fator M estimado = 15270 na
  instância de exemplo;
* instância de exemplo: 29 aulas, 8 salas, 37 restrições, espaço ≈10⁴⁴;
* instância 2026/1: 93 aulas alocáveis, 42 coortes, espaço ≈10²⁰¹, M = 149875 —
  solução **viável** (0 violações rígidas) com população 120 e 300 gerações;
* protocolo experimental sobre a instância 2026/1: 5/5 execuções viáveis,
  F médio 4631,00 (dp 496,15), contra F = 7.207.777 da linha de base aleatória de
  mesmo orçamento;
* execuções reprodutíveis: a mesma semente produz exatamente o mesmo resultado.

Detalhamento, metodologia e ressalvas de leitura desses números em
[`HISTORICO.md`](HISTORICO.md) §5.
