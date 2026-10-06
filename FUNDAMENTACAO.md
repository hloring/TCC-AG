# Fundamentação científica do AG-TUPC

Documento que justifica cada decisão de projeto do código contra
a literatura. A numeração das seções acompanha a ordem de execução: formulação →
formato de dados → representação → operadores → função objetivo → protocolo
experimental → validação. O §0 resume todas as escolhas e a situação de cada
uma, e o §8 registra a mudança de metodologia em relação à proposta do TCC I.

## 0. Quadro das escolhas

Toda escolha usada no código, com a justificativa resumida e a seção onde ela é
desenvolvida. Na coluna "Situação", **justificada** quer dizer que há argumento
e referência; **ressalva** quer dizer que a justificativa existe, mas há um
ponto a resolver; **pendente** quer dizer que falta a justificativa, que é uma
decisão do autor.

| Escolha | Justificativa resumida | Seção | Situação |
|---|---|---|---|
| Metaheurística em vez de método exato | Timetabling é NP-completo (Even, Itai e Shamir, 1976) | §1 | justificada |
| Algoritmo genético | Técnica mais comum na revisão de Abdipoor et al. (2023), pela flexibilidade; precedente com a mesma representação (Burke, Elliman e Weare, 1994) | §1 | justificada |
| Abordagem *one-stage* | Viabilidade e qualidade otimizadas juntas (Lewis, 2008); as unárias saem pelo domínio e M ou Deb cuidam do resto | §1 | justificada |
| Formato da ITC 2019 | Validador oficial, 19 restrições declarativas, benchmark mais usado, slots de 5 min | §2 | justificada |
| Semana-tipo (`nrWeeks=1`) | A grade do curso se repete todas as semanas do semestre | §2 | justificada |
| Modelo de coortes, sem o termo `student` | Turma fechada: o conflito de alunos vira `NotOverlap` na coorte | §5.3 | justificada |
| Codificação direta | Domínio de cada aula já enumerado no XML; decodificação O(1) | §3.1 | justificada |
| Restrição de domínio para as unárias | Preserva a viabilidade e dispensa um peso (Coello Coello, 2002) | §3.2 | justificada |
| Geminação pelo domínio | Cada opção `<time>` já é um bloco de dois horários | §3.2 | justificada |
| AG geracional com elitismo | AG canônico (Goldberg, 1989); convergência com elitismo (Rudolph, 1994) | §4 | justificada |
| Seleção por torneio | Independe da escala de F (Goldberg e Deb, 1991) | §4 | justificada |
| Cruzamento uniforme | Codificação sem estrutura posicional (Syswerda, 1989) | §4 | justificada |
| Mutação por reamostragem no domínio | Preserva a viabilidade unária | §4 | ressalva: a taxa efetiva não é 1/n (§4) |
| Valores dos parâmetros do AG | Valores usuais, sem calibração | §4.1 | pendente |
| Python | Fixado na proposta do TCC I; ecossistema com o DEAP | §4 | justificada |
| DEAP | Framework publicado, com algoritmos explícitos e peças trocáveis | §4 | justificada |
| Torneio implementado no projeto | Reprodutibilidade pela semente | §4, §6 | justificada |
| F = M·H + S, com S da ITC 2019 | Mesma nota do validador oficial, exceto o termo de alunos | §5.1 | justificada |
| Lacunas só pelo `MaxBreaks` | Critério declarado na instância, sem termo próprio | §5.1 | justificada |
| Fator M estimado da instância | Evita M mal dimensionado (Coello Coello, 2002) | §5.2 | justificada |
| Regras de Deb (opção `--deb`) | Dispensam M; contraprova experimental | §5.2 | justificada |
| Pesos do `<optimization>` | Padrão das instituições da ITC (Müller, Rudová e Müllerová, 2024) | §5.5 | justificada |
| Parâmetros e penalidades das restrições suaves | Sem origem registrada | §5.4 | pendente |
| Preferência de turno na v2 | Turno derivado da alocação original, sem ajuste manual | §5.5 | ressalva: o valor `penalty="6"` não tem justificativa |
| Protocolo: R execuções e linha de base aleatória | Barr et al. (1995) | §6 | ressalva: falta teste estatístico e R ainda não foi fixado |
| Testes de conformidade | Cada fórmula da especificação verificada | §7 | justificada |

---

## 1. Formulação e complexidade

O *University Course Timetabling Problem* (UCTP) consiste em atribuir a cada
evento acadêmico um horário e uma sala, respeitando restrições rígidas de
recurso e otimizando critérios de qualidade. A versão de decisão do problema de
timetabling é NP-completa já em formulações bastante simplificadas (Even, Itai e
Shamir, 1976). Isso justifica o recurso a metaheurísticas em vez de
métodos exatos: para instâncias reais o espaço de busca é intratável
(na instância 2026/1, ≈10²⁰¹ combinações com 93 aulas).

O levantamento de Lewis (2008) classifica as metaheurísticas para timetabling em
três famílias (*one-stage*, *two-stage* e *relaxation*). A abordagem adotada
aqui é *one-stage*: viabilidade e qualidade são otimizadas simultaneamente, com
as restrições rígidas dominando a função de aptidão via fator de escala (§5.2).
O precedente direto de AG para timetabling universitário é Burke, Elliman e
Weare (1994), cuja representação é a adotada aqui (§3.1).

**Por que um algoritmo genético.** Entre as metaheurísticas, o AG foi escolhido
por três razões:

1. Na revisão de Abdipoor et al. (2023), as abordagens baseadas em AG foram as
   técnicas mais comuns do levantamento, o que os autores atribuem à
   flexibilidade do AG para se adaptar a instâncias diferentes. Chen et al.
   (2021) observam, no mesmo sentido, que os métodos do estado da arte são pouco
   usados em instituições reais, talvez pela pouca flexibilidade. Uma instância
   real, com as particularidades do campus, é justamente o caso deste trabalho.
2. Há precedente direto com a mesma representação (Burke, Elliman e Weare,
   1994).
3. O AG já era o componente principal da proposta do TCC I (§8).

A mesma revisão registra a limitação conhecida: AGs nem sempre encontram
soluções viáveis sob limite de tempo estrito (Abdipoor et al., 2023). O modelo
responde a isso de duas formas: elimina as restrições unárias pelo domínio
(§3.2) e faz a viabilidade dominar a aptidão (§5.2).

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

A escolha acompanha a literatura recente. Na revisão de Abdipoor et al. (2023),
os conjuntos da ITC são os benchmarks mais usados para o UCTP. A edição de 2019
é a mais recente e a mais complexa, e os autores apontam o número ainda pequeno
de publicações sobre ela como uma lacuna de pesquisa. Chen et al. (2021) também
sugerem avaliar os métodos nesse conjunto. Dunke e Nickel (2023) observam que a
edição de 2019 foi concebida para aproximar o problema da realidade, com
resolução de cinco minutos. Steiner, Pferschy e Schaerf (2025) a descrevem como
amplamente reconhecida pela diversidade de características de timetabling que
abrange.

A resolução de cinco minutos pesa em favor da ITC 2019 frente a formatos com
períodos discretos de tamanho fixo, como o da ITC 2007. Ela representa
diretamente a malha do campus: blocos de durações diferentes (M2–M3 atravessa o
intervalo de 15 min) e a lacuna real entre turnos (ver a observação abaixo).

**Semana-tipo.** A instância usa `nrWeeks="1"`: a grade do curso se repete
todas as semanas do semestre, então distinguir semanas não acrescentaria
informação. O formato continua permitindo calendários por semana, caso a
instituição precise deles.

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
| Linguagem | Python | Fixada desde a proposta do TCC I. O ecossistema científico do Python oferece um framework evolutivo publicado (o DEAP, abaixo) e leitura de XML na biblioteca padrão, e o código fica curto e legível para quem avalia o trabalho. O custo é o desempenho de uma linguagem interpretada, que não impediu as execuções do protocolo experimental (`HISTORICO.md` §5). |
| Framework | DEAP | Fortin et al. (2012), *JMLR* 13:2171–2175. O objetivo declarado do DEAP é a prototipação rápida, com algoritmos explícitos e estruturas de dados transparentes: o laço do AG fica escrito no próprio projeto, e o DEAP fornece os tipos de indivíduo e aptidão e o registro dos operadores. Isso permitiu trocar peças sem abandonar o framework: a seleção por torneio é implementada no próprio módulo, e não pelo `selTournament` do DEAP, por uma razão de reprodutibilidade (`HISTORICO.md` §4.1), e a comparação entre indivíduos pode usar as regras de Deb (§5.2). Por ser publicado em periódico, o framework é citável como qualquer referência. |

**Ressalva sobre a taxa de mutação.** A taxa 1/n por gene é aplicada só aos
filhos sorteados para mutação, com probabilidade `prob_mutacao = 0,2`
(`ConfigAG`). A taxa efetiva por gene é, portanto, 0,2/n, e um filho recebe em
média 0,2 alteração. A recomendação de Mühlenbein (1992) é de 1/n por gene em
cada filho, isto é, uma alteração em média. **Pendente:** ou a mutação passa a
ser aplicada a todo filho (`--pm 1`), ou o texto justifica o valor 0,2.

### 4.1 Valores dos parâmetros

Os operadores acima têm justificativa; os valores numéricos dos parâmetros, não.
São valores usuais, sem calibração.

| Parâmetro | Valor padrão | Onde | Situação |
|---|---|---|---|
| Tamanho da população | 100 (`ag_tupc.main`); 120 (`experimento.py`) | `--populacao` | pendente; os dois scripts deveriam usar o mesmo padrão |
| Número de gerações | 300 | `--geracoes` | pendente |
| Probabilidade de cruzamento | 0,9 | `--pc` | pendente |
| Probabilidade de mutação por indivíduo | 0,2 | `--pm` | pendente (ver a ressalva acima) |
| Tamanho do torneio | 3 | `--torneio` | pendente; o tamanho controla a pressão seletiva (Goldberg e Deb, 1991) |
| Tamanho da elite | 2 | `--elite` | pendente; basta 1 para a garantia de Rudolph (1994) |
| Número de execuções | 10 | `--repeticoes` | pendente |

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

A cota soma o pior caso de cada termo de S, calculado sobre os domínios:

    M = 1 + w_t · Σ_c max p_tempo + w_r · Σ_c max p_sala + w_d · Σ_k pen_k · v̄_k

em que v̄_k é a maior contagem de violações da restrição suave k, já dividida
por `nrWeeks` nos tipos em que o custo é dividido (`_max_penalidade`):

| Tipo | v̄_k | Por quê |
|---|---|---|
| por pares (15 tipos) | n(n−1)/2 | no máximo uma violação por par (Müller, Rudová e Müllerová, 2018, §3.5) |
| `MaxDayLoad(S)` | max(0, Σ_c max_t dur_t·\|dias_t\| − S) | carga semanal máxima das aulas, concentrada num só dia |
| `MaxBreaks(R,S)` | max(0, E − (R+1)) | cada encontro forma no máximo um bloco |
| `MaxBlock(M,S)` | E | idem; conta no máximo um bloco por encontro |
| `MaxDays(D)` | max(0, nrDays − D) | não há mais que `nrDays` dias |

E = Σ_c max_t \|dias_t\| é o número máximo de encontros semanais das aulas da
restrição. As três agregadas por dia contam Σ_d max(0, x_d − L), com x_d ≥ 0 e
L ≥ 0, e essa soma não passa de max(0, Σ_d x_d − L): por isso basta o caso em
que toda a semana cai num só dia. A soma sobre as semanas é no máximo
`nrWeeks` vezes a cota semanal, e a divisão inteira por `nrWeeks` no custo a
reduz de novo à cota semanal.

Até 06/10/2026 a estimativa usava n(n−1)/2 para todas as restrições, o que não
é cota para as agregadas: uma coorte de 17 aulas de 20 slots num só dia excede
`MaxDayLoad(60)` em 280 slots, contra 136 pares, e o M antigo (77299 na 2026/1
e 78475 na v2) não garantia M > sup(S). Com a cota por tipo, M = 134939 na
2026/1 e 136115 na v2, e `testes.py` verifica o pior caso de cada tipo
agregado.

É a **penalidade estática de alta magnitude** (Coello Coello, 2002, §3.1), cujo
risco conhecido é M mal dimensionado: pequeno demais e a busca converge para
inviáveis; grande demais e a superfície de aptidão vira um platô que não
distingue graus de inviabilidade. Estimar M a partir das cotas da própria
instância, em vez de fixá-lo por tentativa, responde a esse risco.

A alternativa **sem parâmetro** são as regras de viabilidade de Deb (2000):
comparar dois indivíduos por (i) viável antes de inviável, (ii) entre inviáveis,
menor violação, (iii) entre viáveis, menor objetivo. Está ligada ao AG pela
opção `--deb`: a chave `Avaliador.chave_deb_de_custo` substitui F no torneio, na
escolha da elite e no registro do melhor indivíduo (`AGTimetabling._chave`).

**Por que as regras de Deb.** São quatro razões:

1. Dispensam o parâmetro M, o que responde diretamente ao objetivo de evitar
   ponderações manuais (`notas.md`, item 6).
2. Eliminam o risco de M mal dimensionado, que a estimativa automática só
   reduz.
3. Servem de contraprova no capítulo de resultados. O modo padrão continua
   sendo o escalar F; se os dois modos chegam a soluções equivalentes, a
   penalização escalar fica justificada empiricamente.
4. Encaixam na seleção já usada. Deb (2000) propôs as regras para o torneio, que
   só precisa comparar pares de indivíduos, sem um valor numérico de aptidão.

**O que esperar da comparação.** Como M > sup(S), o escalar F já ordena os
indivíduos lexicograficamente por (H, S): se H(a) < H(b), então
F(a) < M·H(a) + M ≤ M·H(b) ≤ F(b). As regras de Deb ordenam por
(H, S se H = 0). A única diferença está entre dois inviáveis com o mesmo número
de violações: F desempata pelo custo suave, e Deb os considera empatados (no
torneio, vence o primeiro sorteado). A diferença tende a aparecer nas primeiras
gerações, antes de a população ficar viável, e deve ser modesta.

**Adaptação ao modelo.** Deb (2000) mede a violação pela soma das magnitudes das
restrições violadas. Aqui a violação é H(x), uma contagem inteira (violações de
distribuição rígidas mais conflitos de sala), o que torna os empates entre
inviáveis mais frequentes que no artigo original.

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
  não têm origem registrada: o script que gerou a instância 2026/1 não está no
  repositório.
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
| `M` | `_estimar_dominancia`, ou `--fator-dominancia` | Não é peso de qualidade: multiplica as violações rígidas para que a viabilidade venha antes da qualidade (§5.2). | estimado a partir da instância | não existe na ITC, que só pontua soluções viáveis | estimado: 134939 na 2026/1 e 136115 na v2. |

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

A linha de base aleatória responde à pergunta mínima de qualquer
metaheurística: o AG faz melhor que sortear o mesmo número de soluções? Ela não
substitui a comparação com a grade da instituição: a alocação original está
marcada no XML, mas ainda não é avaliada pelo mesmo F. O script também não
aplica teste estatístico, necessário para comparar os dois modos de comparação
(escalar e Deb, §5.2) e as configurações de parâmetros (§4.1).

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

`testes.py` contém 55 casos. A maioria reproduz uma fórmula da §3.5 da
especificação, incluindo os casos-limite: `SameTime` com durações diferentes,
`SameDays` por inclusão de subconjunto, `Precedence` comparando semana antes de
dia, `MergeBlocks` no limiar S, e `SameAttendees` com tempo de deslocamento
exatamente igual à lacuna. A suíte cobre ainda a leitura da instância 2026/1 e a
poda de domínio, e verifica o fator de dominância M estimado, inclusive o pior caso
de cada restrição agregada (§5.2).
Os casos acrescentados depois cobrem a única opção fora da especificação, as
regras de Deb (§5.2), inclusive a reprodutibilidade de uma execução do AG nesse
modo.

## 8. Mudança de metodologia em relação ao TCC I

A metodologia da proposta do TCC I (`monografia/monografia-template1/metodologia.tex`)
foi abandonada. O TCC II usa a implementação descrita neste documento. As
principais mudanças, que o texto da monografia precisa refletir:

| Proposta do TCC I | TCC II |
|---|---|
| Modelo de Programação Linear Inteira Mista como referência de modelagem (Arias-Osorio e Mora-Esquivel, 2020) | Modelo declarativo no formato da ITC 2019, com validador oficial (§2) |
| Dois híbridos, AG+TS e SA+TS, com AG e SA puros como linha de base | AG puro, com duas formas de comparar indivíduos: escalar F e regras de Deb (§5.2) |
| Construção de soluções factíveis seguida de reparo (dois estágios, Almeida et al., 2023; Steiner, Pferschy e Schaerf, 2025) | *One-stage*: restrição de domínio para as unárias e M ou Deb para as demais (§1, §3.2) |
| Pesos definidos com a coordenação do curso | Pesos do padrão das instituições da ITC 2019 (§5.5) |
| Comparação entre os híbridos pelo teste de Wilcoxon | Comparações do AG consigo mesmo (escalar e Deb, configurações de parâmetros) e com a linha de base aleatória (§6) |

---

## Referências

ABDIPOOR, S.; YAAKOB, R.; GOH, S. L.; ABDULLAH, S. Meta-heuristic approaches
for the University Course Timetabling Problem. *Intelligent Systems with
Applications*, v. 19, 200253, 2023.

ALMEIDA, J.; FIGUEIRA, J. R.; FRANCISCO, A. P.; SANTOS, D. A hybrid
meta-heuristic for the generation of feasible large-scale course timetables
using instance decomposition. arXiv:2310.20334, 2023.

ARIAS-OSORIO, J.; MORA-ESQUIVEL, A. A solution to the university course
timetabling problem using a hybrid method based on genetic algorithms. *DYNA*,
v. 87, n. 215, p. 47–56, 2020.

BARR, R. S. et al. Designing and reporting on computational experiments with
heuristic methods. *Journal of Heuristics*, v. 1, n. 1, p. 9–32, 1995.

BURKE, E. K.; ELLIMAN, D. G.; WEARE, R. F. A genetic algorithm for university
timetabling. In: *AISB Workshop on Evolutionary Computing*, 1994.

CHEN, M. C.; SZE, S. N.; GOH, S. L.; SABAR, N. R.; KENDALL, G. A survey of
university course timetabling problem: perspectives, trends and opportunities.
*IEEE Access*, v. 9, p. 106515–106529, 2021.

COELLO COELLO, C. A. Theoretical and numerical constraint-handling techniques
used with evolutionary algorithms: a survey of the state of the art. *Computer
Methods in Applied Mechanics and Engineering*, v. 191, n. 11–12, p. 1245–1287,
2002.

DEB, K. An efficient constraint handling method for genetic algorithms.
*Computer Methods in Applied Mechanics and Engineering*, v. 186, n. 2–4,
p. 311–338, 2000.

DUNKE, F.; NICKEL, S. A matheuristic for customized multi-level multi-criteria
university timetabling. *Annals of Operations Research*, v. 328, n. 2,
p. 1313–1348, 2023.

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

STEINER, E.; PFERSCHY, U.; SCHAERF, A. Curriculum-based university course
timetabling considering individual course of studies. *Central European Journal
of Operations Research*, v. 33, n. 1, p. 277–314, 2025.

SYSWERDA, G. Uniform crossover in genetic algorithms. In: *Proceedings of the
3rd International Conference on Genetic Algorithms*, 1989, p. 2–9.
