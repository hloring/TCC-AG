# AG-TUPC — leitor ITC 2019 + algoritmo genético

Duas implementações independentes e funcionalmente equivalentes (Python e Java)
de um algoritmo genético para o *University Course Timetabling Problem*, lendo e
escrevendo o formato XML da International Timetabling Competition 2019.

A justificativa bibliográfica de cada decisão de projeto está em
[`FUNDAMENTACAO.md`](FUNDAMENTACAO.md).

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
    main.py         CLI
  testes.py         40 casos de conformidade com a especificação
  experimento.py    R execuções + linha de base aleatória

java/src/br/cefetmg/tupc/
  Modelo.java              tipos de dados + Bits
  Instancia.java           instância + construirDominios()
  LeitorITC.java           parser DOM (com defesa contra XXE)
  Restricoes.java          as 19 restrições de distribuição
  Avaliador.java           função objetivo
  AlgoritmoGenetico.java   AG (sem dependências externas)
  Main.java                CLI + escrita do <solution>
  Testes.java              os mesmos 40 casos

dados/
  gerar_instancia_exemplo.py   gera uma instância de teste com a malha
                               de períodos do CEFET-MG Timóteo
  instancia_exemplo.xml
  coortes_exemplo.json / .txt
```

## Python

```bash
pip install deap
cd python

python3 testes.py                       # validação
python3 -m ag_tupc.main ../dados/instancia_exemplo.xml \
    --coortes ../dados/coortes_exemplo.json \
    -o solucao.xml --populacao 120 --geracoes 300 --historico conv.csv

python3 experimento.py ../dados/instancia_exemplo.xml \
    --coortes ../dados/coortes_exemplo.json --repeticoes 10
```

## Java

```bash
cd java
javac -d out $(find src -name '*.java')

java -cp out br.cefetmg.tupc.Testes ../dados/instancia_exemplo.xml
java -cp out br.cefetmg.tupc.Main ../dados/instancia_exemplo.xml \
    --coortes ../dados/coortes_exemplo.txt \
    -o solucao.xml --populacao 120 --geracoes 300 --historico conv.csv
```

Sem dependências externas; Java 17+ (testado em OpenJDK 21).

## Parâmetros

| Flag | Padrão | Efeito |
|---|---|---|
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

## Coortes

A ociosidade é medida **por coorte** (turma ou grupo). O arquivo de coortes é
opcional:

* Python: JSON `{"EC1": ["id_aula_1", ...], ...}`
* Java: texto, uma linha por coorte, `EC1: id_aula_1,id_aula_2,...`

Sem arquivo, as coortes são derivadas dos grupos rígidos de
`NotOverlap`/`SameAttendees` da própria instância.

## Estendendo

**Novo tipo de restrição.** Acrescentar o predicado em `restricoes.py`
(`_BINARIOS`) ou em `Restricoes.satisfaz`. Nada mais muda: o avaliador itera
sobre os tipos declarados no XML.

**Compatibilidade de tipo de sala** (ex.: aulas de laboratório só em labs)
**não** é penalidade — é domínio. Basta enumerar apenas as `<room>` válidas
dentro de cada `<class>` no XML; a poda em `dominios.py` faz o resto.

**Outro critério de qualidade.** Adicionar um termo em `Avaliador.custo` e
somá-lo em `escalar`. Manter o novo termo abaixo de `M` preserva a semântica de
restrição suave.

## Estado verificado

* 40/40 testes de conformidade passam em Python e Java, com valores idênticos
  (inclusive o fator M estimado = 15270 na instância de exemplo);
* instância de exemplo: 29 aulas, 8 salas, 37 restrições, espaço ≈10⁵⁰;
* ambas as implementações encontram solução viável (0 violações rígidas) em
  todas as 5 execuções do protocolo experimental, com redução de ~100 % sobre a
  linha de base aleatória de mesmo orçamento.
