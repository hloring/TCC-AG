# Fundamentação científica do AG-TUPC

Documento que justifica cada decisão de projeto do código contra
a literatura. A numeração das seções acompanha a ordem de execução: formulação →
formato de dados → representação → operadores → função objetivo → protocolo
experimental.

---

## 1. Formulação e complexidade

O *University Course Timetabling Problem* (UCTP) consiste em atribuir a cada
evento acadêmico um horário e uma sala, respeitando restrições rígidas de
recurso e otimizando critérios de qualidade. A versão de decisão do problema de
timetabling é NP-completa já em formulações bastante simplificadas (Even, Itai e
Shamir, 1976). Isso justifica o recurso a metaheurísticas em vez de
métodos exatos: para instâncias reais o espaço de busca é intratável
(na instância de exemplo deste repositório, ≈10⁴⁴ combinações com apenas 29
aulas).

O levantamento de Lewis (2008) classifica as metaheurísticas para timetabling em
três famílias (*one-stage*, *two-stage* e *relaxation*). A abordagem adotada
aqui é *one-stage*: viabilidade e qualidade são otimizadas simultaneamente, com
as restrições rígidas dominando a função de aptidão via fator de escala (§5.2).
O precedente direto de AG para timetabling universitário é Burke, Elliman e
Weare (1994), cuja representação é a adotada aqui (§3.1).

## 2. Formato de dados: ITC 2019

O código lê e escreve o XML da *International Timetabling Competition 2019*,
especificado em Müller, Rudová e Müllerová (2018). A escolha tem três motivos
metodológicos:

1. **Comparabilidade.** Instâncias e soluções ficam validáveis pelo mesmo
   verificador usado na competição, e a instância local passa a ser comparável
   com o *benchmark* público.
2. **Expressividade.** As 19 restrições de distribuição cobrem, sem extensão
   *ad hoc*, todo o vocabulário de restrições coletado dos coordenadores.
3. **Separação entre dados e código.** Restrições são declaradas em XML, não
   codificadas no algoritmo — o coordenador altera a grade sem tocar no AG.

Detalhes de implementação decorrentes da especificação, todos verificados na
suíte de testes:

| Item | Fórmula do artigo (§3) | Onde está no código |
|---|---|---|
| Sobreposição temporal | interseção simultânea em dias, semanas e slots | `OpcaoTempo.sobrepoe` |
| `first(x)` do Precedence | menor índice de bit não nulo | `primeiro_bit` |
| `MergeBlocks` | fusão recursiva de blocos a menos de S slots | `_blocos` |
| Penalidade binarizável | `penalty × nº de pares violados` | `Avaliador.custo` |
| Penalidade agregada | `(penalty × Σ excedentes) / nrWeeks`, divisão inteira ao final | `divide_por_semanas` |

**Observação sobre o tempo real.** Como `start` é um índice absoluto de slot
contado da meia-noite, a diferença `start_{k+1} − fim_k` já é o intervalo de
relógio. A não-contiguidade entre turnos deixa de exigir tratamento especial: no
calendário do campus, M6 termina no slot 150 e T1 começa no 156, logo a lacuna
real é de 6 slots (30 min) e emerge naturalmente da aritmética. O mesmo vale
para a sobreposição nominal entre T6 e N1, que é resolvida na geração da
instância ao ancorar N1 no slot 219.

## 3. Representação e tratamento de restrições

### 3.1 Codificação direta

Cada gene corresponde a uma aula; o alelo é o índice de um par
(opção de tempo, opção de sala) no domínio D_i pré-computado daquela aula:

    x = (g₁, …, g_n),   g_i ∈ {0, …, |D_i| − 1}

É a codificação **direta** de Burke, Elliman e Weare (1994), em oposição a
codificações indiretas (permutação + decodificador guloso). A escolha é
apropriada aqui porque o domínio de cada aula já vem enumerado no XML, o que
torna a decodificação O(1) por gene e dispensa heurística de construção.

### 3.2 Restrição de domínio em vez de penalização

Restrições **unárias** — tempo permitido, sala permitida, sala disponível
naquele horário — são eliminadas na construção de D_i (`construir_dominios`),
não penalizadas na aptidão. Coello Coello (2002, §3.2) classifica essa estratégia como
*preserving feasibility of solutions*: quando a restrição é local a um único
gene e o conjunto viável desse gene é enumerável, restringir o domínio é
estritamente melhor que penalizar, porque (i) reduz o espaço de busca, (ii)
elimina o esforço evolutivo gasto em regiões inviáveis e (iii) dispensa a
calibração de mais um peso de penalidade.

O operador de mutação sorteia dentro de D_i, de modo que a viabilidade unária é
**invariante** de toda a busca: nenhum indivíduo inviável nesse sentido é jamais
gerado.

**Encontros geminados.** O mesmo argumento cobre as aulas "casadas", isto é,
dois horários seguidos da mesma disciplina. Em vez de uma restrição que prenda
um horário ao outro (`SameDays` + `WorkDay`, penalizada ou rígida), cada opção
`<time>` da aula já é um bloco de dois horários: M1–M2, M3–M4, ou M2–M3
atravessando o intervalo de 15 min (23 slots). Assim, a geminação é garantida
pelo domínio e nenhuma solução a viola. Na instância 2026/1, 91 das 93 aulas
são blocos. As duas exceções, TCC I (EC9) e TCC II (EC10), têm um único horário
semanal em todas as 28 opções, o que corresponde à alocação original. O script
`dados/ajustar_instancia_2026_1.py` lista essas exceções a cada regeneração da
instância.

### 3.3 O que sobra para a aptidão

Restam apenas as restrições **n-árias**, que dependem de mais de um gene e
portanto não podem ser eliminadas por domínio:

* restrições de distribuição rígidas (`required="true"`);
* ocupação de sala (duas aulas na mesma sala em tempos sobrepostos);
* restrições de distribuição suaves (`penalty="N"`), listadas para a instância
  2026/1 na §5.4.

## 4. Operadores genéticos

| Operador | Escolha | Justificativa |
|---|---|---|
| Modelo | Geracional com elitismo | AG canônico (Goldberg, 1989). O elitismo torna monotônica a série do melhor indivíduo; Rudolph (1994) mostra que o AG canônico *sem* elitismo não converge ao ótimo global, e que a retenção do melhor é suficiente para a convergência. |
| Seleção | Torneio, k = 3 | Independe da escala da aptidão. Isso é essencial aqui: o termo `M·H(x)` gera valores de magnitudes muito diferentes entre indivíduos viáveis e inviáveis, o que colapsaria a pressão seletiva sob roleta. Análise comparativa dos esquemas em Goldberg e Deb (1991). |
| Cruzamento | Uniforme, p = 0,5 por gene | Syswerda (1989). A codificação não tem estrutura posicional: genes adjacentes no vetor não são aulas relacionadas, logo blocos contíguos não são *building blocks* e o cruzamento de 1 ou 2 pontos não tem vantagem teórica. O cruzamento uniforme maximiza a mistura. |
| Mutação | Reamostragem uniforme em D_i, taxa 1/n por gene | Preserva a viabilidade unária por construção (§3.2). A taxa 1/n é o padrão recomendado para codificações de comprimento n (Mühlenbein, 1992). A implementação sorteia em `{0,…,|D_i|−2}` e desloca, garantindo mudança efetiva do alelo. |
| Framework | DEAP | Fortin et al. (2012), *JMLR* 13:2171–2175. A seleção por torneio é implementada no próprio módulo, e não pelo `selTournament` do DEAP, por uma razão de reprodutibilidade explicada em `HISTORICO.md` §4.1. |

## 5. Função objetivo

### 5.1 Forma

    F(x) = M · H(x)  +  S(x)                                           (minimizar)

    S(x) = w_t · Σᵢ p_tempo(xᵢ) + w_r · Σᵢ p_sala(xᵢ) + w_d · Σ_{c∈C_s} pen_c · v_c(x)

    H(x) = Σ_{c∈C_r} v_c(x) + ConflitosDeSala(x)

* `w_t`, `w_r`, `w_d` — pesos do elemento `<optimization>` da instância
  (Müller et al., 2018, §3.6). Valores padrão, significado e valores utilizados
  de todos os pesos na §5.5.
* `v_c` — contagem de violações da §3.5 da especificação.

S(x) é a função objetivo da ITC 2019 sem o termo de alunos (§5.3); o termo M·H
trata a viabilidade (§5.2).

**Decisão: as lacunas entre aulas são penalizadas única e exclusivamente pelo
`MaxBreaks`.** Na ITC 2019, as lacunas são tratadas pela família `MaxBreaks`,
que limita o número de intervalos por dia. O modelo usa esse critério, que é o
declarado na instância, sem acrescentar um termo próprio à função objetivo da
competição. Os resultados de `HISTORICO.md` §5 foram obtidos antes desta
decisão, com uma versão da função objetivo que tinha um termo a mais.

Consequências da decisão:

* lacunas de menos de 1 h (menos de 12 slots) não custam nada;
* das lacunas de 1 h ou mais, só a 3ª em diante no mesmo dia custa, pois
  `MaxBreaks(2,12)` admite duas por dia;
* as lacunas dos professores deixam de custar, porque `MaxBreaks` só está
  declarado para as 20 coortes de alunos.

### 5.2 Fator de dominância M

`M` é escolhido de modo que `M > sup(S)`, cota estimada
automaticamente em `_estimar_dominancia`. Com isso, qualquer solução viável
domina qualquer solução inviável, e a ordem lexicográfica
"viabilidade antes de qualidade" fica induzida por um escalar único.

É a **penalidade estática de alta magnitude** (Coello Coello, 2002, §3.1), cujo
risco conhecido é M mal dimensionado: pequeno demais e a busca converge para
inviáveis; grande demais e a superfície de aptidão vira um platô que não
distingue graus de inviabilidade. Estimar M a partir das cotas da própria
instância, em vez de fixá-lo por tentativa, responde a esse risco.

A alternativa **sem parâmetro** são as regras de viabilidade de Deb (2000):
comparar dois indivíduos por (i) viável antes de inviável, (ii) entre inviáveis,
menor violação, (iii) entre viáveis, menor objetivo. Está implementada
(`Avaliador.chave_deb`) para comparação empírica no capítulo de resultados —
com seleção por torneio, ela é substituível diretamente no operador.

### 5.3 O critério `student` da ITC

A ITC 2019 tem quatro critérios; o quarto (`student`) pressupõe *student
sectioning* individual. No modelo de **coortes** adotado aqui (turma fechada, com
grupos G1/G2 quando existem), o agrupamento é dado e o conflito de alunos colapsa
em `NotOverlap` sobre a coorte — como o próprio artigo indica na §4.2, ao
descrever a tradução de professores e turmas para `SameAttendees`/`NotOverlap`.
Por isso o termo não é somado à parte. A decisão está documentada no código.

### 5.4 Restrições suaves da instância 2026/1

Levantamento do que está declarado em `dados/2026_1/instancia_2026_1.xml`. Um
slot vale 5 min, e os pesos do `<optimization>` da instância são `time=1`,
`room=2` e `distribution=10`. A coluna "Custo em F" já multiplica a penalidade
pelo peso correspondente.

| Restrição | Significado em tempo real | Aplicada a | Contagem da violação | Penalidade | Custo em F | Origem do valor |
|---|---|---|---|---|---|---|
| `MaxDayLoad(60)` | até 60 slots (5 h) de aula por dia | 20 coortes, uma restrição cada | slots excedentes, somados sobre os dias | 4 | 40 por slot excedente (480 por hora) | não registrada |
| `MaxBreaks(2,12)` | até 2 intervalos por dia; intervalo é uma lacuna de 12 slots (1 h) ou mais | 20 coortes | intervalos além do 2º, somados sobre os dias | 3 | 30 por intervalo excedente | não registrada |
| `WorkDay(126)` | da primeira à última aula do dia, até 126 slots (10 h 30) | 20 coortes | pares de aulas no mesmo dia cujo intervalo total passa de 10 h 30 (binarizável) | 2 | 20 por par violado | não registrada |
| Sala alternativa | aula em outra sala do mesmo tipo, e não na original | 84 das 93 aulas | uma por aula fora da sala original | 1 (`<room penalty>`) | 2 por aula | `penalty="0"` é a sala original e `penalty="1"` é a troca (comentário no XML) |
| Preferência de horário | — | nenhuma aula | — | 0 em todas as opções `<time>` | 0 (inativa) | — |

As demais restrições de distribuição da instância são rígidas: 42 `NotOverlap`
(22 professores e 20 coortes) e 26 `DifferentDays` (encontros da mesma
disciplina em dias diferentes).

Observações sobre a tabela:

* **Escala relativa.** Uma hora de carga excedente custa 480, um intervalo a
  mais custa 30, um par de aulas numa jornada longa custa 20 e uma troca de
  sala custa 2. As penalidades e os pesos do `<optimization>` impõem essa
  hierarquia sem que ela esteja justificada.
* **Origem dos valores.** Os parâmetros 60, 12 e 126 e as penalidades 4, 3 e 2
  são os mesmos fixados em `dados/gerar_instancia_exemplo.py`, onde aparecem sem
  justificativa. A única diferença é `MaxBreaks`, que no exemplo é `(1,12)`. O
  script que gerou a instância 2026/1 não está no repositório.
* **Lacunas: só `MaxBreaks`.** As lacunas entre aulas são penalizadas única e
  exclusivamente pelo `MaxBreaks`, porque é o critério declarado na instância;
  as restrições do XML são preservadas como vêm (§2, separação entre dados e
  código). Ver §5.1.
* **Contagem por pares.** `WorkDay` é binarizável: a penalidade cresce com o
  número de pares de aulas violados, e não com o número de dias violados.
* **Abrangência.** As três restrições de distribuição suaves valem só para as
  20 coortes de alunos. As lacunas dos professores não são penalizadas.

### 5.5 Pesos da função objetivo

Os pesos são os multiplicadores dos termos de F (§5.1). As penalidades
declaradas em cada opção `<time>` e `<room>` e em cada restrição suave (§5.4)
não são pesos: são os dados que os pesos multiplicam, de modo que o custo de um
evento em F é sempre peso × penalidade. Só as proporções entre esses custos
importam: multiplicar todos os pesos pela mesma constante não muda qual solução
é melhor.

A coluna "Padrão no código" traz o valor usado quando a instância ou a linha de
comando não informa o peso. A especificação da ITC 2019 não define padrão para
os pesos do `<optimization>`: cada instância declara os seus (Müller, Rudová e
Müllerová, 2018, §3.6). Como referência externa, a coluna "ITC 2019" resume a
Tabela 5 de Müller, Rudová e Müllerová (2024), com os pesos das instituições da
competição: faixa e mediana sobre as 13 linhas da tabela, que agrupa as
instâncias por instituição.

| Peso | Onde é definido | O que representa | Padrão no código | ITC 2019 (faixa; mediana) | Valor utilizado |
|---|---|---|---|---|---|
| `w_t` (`time`) | `<optimization time>` | Importância das preferências de horário. Multiplica a soma das `penalty` das opções `<time>` escolhidas. | 1 | 1 a 60; 3 | 1 na 2026/1, sem efeito, porque todas as opções têm `penalty="0"`. 3 na v2 (mediana da ITC), isto é, 18 por aula fora do turno de origem da coorte. |
| `w_r` (`room`) | `<optimization room>` | Importância das preferências de sala. Multiplica a soma das `penalty` das opções `<room>` escolhidas. | 1 | 1 em todas | 2 na 2026/1, isto é, 2 por aula fora da sala original. 1 na v2 (valor de todas as instituições da ITC), isto é, 1 por aula. |
| `w_d` (`distribution`) | `<optimization distribution>` | Importância das restrições de distribuição suaves. Multiplica Σ pen_c · v_c. | 1 | 5 a 30; 12 | 10 |
| `w_s` (`student`) | `<optimization student>` | Importância dos conflitos de alunos. | 1 (lido, mas não usado; §5.3) | 4 a 100; 7 (ausente em 3 instituições) | 1, sem efeito no modelo de coortes. |
| `M` | `_estimar_dominancia`, ou `--fator-dominancia` | Não é peso de qualidade: multiplica as violações rígidas para que a viabilidade venha antes da qualidade (§5.2). | estimado a partir da instância | não existe na ITC, que só pontua soluções viáveis | estimado: 77299 na 2026/1 e 78475 na v2. |

Leitura dos valores utilizados frente à ITC 2019:

* **Os pesos da ITC são institucionais.** Segundo os autores, eles foram
  ajustados para que as soluções da competição correspondessem às produzidas
  pelo UniTime em cada instituição (Müller, Rudová e Müllerová, 2024, §5.7). Não
  há, portanto, um valor correto a copiar. O que se pode importar é o critério
  de calibração: comparar a solução do AG com a alocação aceita pela instituição.
* **Horário e sala.** Em todas as instituições da tabela, `room` vale 1 e `time`
  vale no mínimo o mesmo, o que os autores atribuem ao horário ser em geral mais
  importante que a sala. Na 2026/1, `time=1` e `room=2` invertem essa relação,
  sem efeito prático, porque nenhuma opção de horário é penalizada. A v2 adota o
  padrão da ITC, `time=3` (mediana) e `room=1` (valor de todas as
  instituições), aplicado por `dados/ajustar_instancia_2026_1.py`: uma aula fora
  do turno custa 18 e uma troca de sala custa 1.
* **Distribuição.** `distribution=10` está dentro da faixa da ITC. Os autores
  observam que o peso alto das restrições de distribuição compensa, em parte,
  penalidades médias menores. Na 2026/1 acontece o contrário: o `MaxDayLoad`
  conta slots excedentes, e as penalidades já são grandes antes do peso. Na
  solução de `resultados/instancia_2026_1_versao_1`, o `MaxDayLoad` das duas
  coortes de EC5 soma 3200 em F, contra 112 das trocas de sala e 0 de
  `MaxBreaks` e `WorkDay`. Esse valor é o mínimo possível para elas: 34
  horários semanais (340 slots) em 5 dias excedem 5 × 60 slots em pelo menos 40.
* **Sem referência externa.** `M` não tem correspondente na ITC e é estimado a
  partir da instância (§5.2). Fora ele, F não tem termo próprio: é a formulação
  da competição (§5.1).

## 6. Protocolo experimental

Metaheurísticas são estocásticas: uma execução isolada não é evidência. O script
`experimento.py` implementa o protocolo padrão — R execuções independentes com
sementes distintas, reportando média, desvio-padrão, mínimo e máximo, e
comparando contra uma linha de base aleatória com o **mesmo orçamento de
avaliações** (população × gerações), conforme Barr et al. (1995).

A semente é parâmetro explícito (`ConfigAG.semente`), garantindo
reprodutibilidade: duas
execuções com a mesma semente produzem exatamente o mesmo resultado. Para isso,
**todo** sorteio precisa passar pelo gerador semeado — inclusive o da seleção.
Por esse motivo a seleção por torneio é implementada no próprio módulo
(`AGTimetabling._torneio`) em vez de reaproveitar `deap.tools.selTournament`,
que sorteia pelo módulo `random` global e não é alcançado pela semente da
configuração (ver `HISTORICO.md`, §4.1).

**Rastreabilidade dos resultados.** Reprodutibilidade exige mais que a semente:
exige que o resultado sobreviva à execução seguinte. Por isso cada execução —
tanto de `ag_tupc.main` quanto de `experimento.py` — grava
seus artefatos num diretório versionado próprio
(`resultados/<instância>_versao_<n>/`), contendo a solução, a curva de
convergência, o resumo dos parâmetros e do custo decomposto, os metadados de
ambiente e a transcrição do terminal. O número de versão é o menor ainda livre,
de modo que nenhuma execução sobrescreve outra e a série completa de tentativas
fica disponível para o capítulo de resultados. É a recomendação explícita de
Barr et al. (1995) quanto ao registro de experimentos computacionais:
relatar não só o melhor valor, mas as condições e a dispersão que o produziram.

## 7. Validação da implementação

`testes.py` contém 50 casos. A maioria reproduz uma fórmula da §3.5 da
especificação, incluindo os casos-limite: `SameTime` com durações diferentes,
`SameDays` por inclusão de subconjunto, `Precedence` comparando semana antes de
dia, `MergeBlocks` no limiar S, e `SameAttendees` com tempo de deslocamento
exatamente igual à lacuna. A suíte cobre ainda a leitura da instância e a poda
de domínio, e verifica o fator de dominância M estimado.
Os casos acrescentados depois cobrem a única opção fora da especificação, as
regras de Deb (§5.2), inclusive a reprodutibilidade de uma execução do AG nesse
modo.

---

## Referências

BARR, R. S. et al. Designing and reporting on computational experiments with
heuristic methods. *Journal of Heuristics*, v. 1, n. 1, p. 9–32, 1995.

BURKE, E. K.; ELLIMAN, D. G.; WEARE, R. F. A genetic algorithm for university
timetabling. In: *AISB Workshop on Evolutionary Computing*, 1994.

COELLO COELLO, C. A. Theoretical and numerical constraint-handling techniques
used with evolutionary algorithms: a survey of the state of the art. *Computer
Methods in Applied Mechanics and Engineering*, v. 191, n. 11–12, p. 1245–1287,
2002.

DEB, K. An efficient constraint handling method for genetic algorithms.
*Computer Methods in Applied Mechanics and Engineering*, v. 186, n. 2–4,
p. 311–338, 2000.

EVEN, S.; ITAI, A.; SHAMIR, A. On the complexity of timetable and
multicommodity flow problems. *SIAM Journal on Computing*, v. 5, n. 4,
p. 691–703, 1976.

FORTIN, F.-A. et al. DEAP: evolutionary algorithms made easy. *Journal of
Machine Learning Research*, v. 13, p. 2171–2175, 2012.

GOLDBERG, D. E. *Genetic algorithms in search, optimization, and machine
learning*. Addison-Wesley, 1989.

GOLDBERG, D. E.; DEB, K. A comparative analysis of selection schemes used in
genetic algorithms. In: *Foundations of Genetic Algorithms 1*. Morgan Kaufmann,
1991, p. 69–93.

LEWIS, R. A survey of metaheuristic-based techniques for university timetabling
problems. *OR Spectrum*, v. 30, n. 1, p. 167–190, 2008.

MÜHLENBEIN, H. How genetic algorithms really work: mutation and hillclimbing.
In: *Parallel Problem Solving from Nature 2*. Elsevier, 1992, p. 15–25.

MÜLLER, T.; RUDOVÁ, H.; MÜLLEROVÁ, Z. University course timetabling and
International Timetabling Competition 2019. In: *Proceedings of PATAT 2018*,
p. 5–31. Disponível em: <https://www.itc2019.org/papers/itc2019-patat2018.pdf>.

MÜLLER, T.; RUDOVÁ, H.; MÜLLEROVÁ, Z. Real-world university course timetabling
at the International Timetabling Competition 2019. *Journal of Scheduling*,
2024. DOI 10.1007/s10951-023-00801-w.

RUDOLPH, G. Convergence analysis of canonical genetic algorithms. *IEEE
Transactions on Neural Networks*, v. 5, n. 1, p. 96–101, 1994.

SYSWERDA, G. Uniform crossover in genetic algorithms. In: *Proceedings of the
3rd International Conference on Genetic Algorithms*, 1989, p. 2–9.
