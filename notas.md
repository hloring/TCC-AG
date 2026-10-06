# Notas

Anotações do autor sobre o que falta no modelo. Cada item traz o texto
original em citação e, abaixo dele, a situação verificada no código, nas
instâncias 2026/1 e 2026/1 v2 e na monografia em 06/10/2026.

| # | Anotação | Situação |
|---|---|---|
| 1 | Peso utilizado | pesos do `<optimization>` justificados pela ITC 2019; `M` é cota estrita de S; falta justificar as penalidades das suaves |
| 2 | Restrições fracas | mantidas como na instância; lacunas só pelo `MaxBreaks`; falta justificar os valores, que não têm origem registrada |
| 3 | Aulas casadas | resolvido: são os dois horários da mesma aula, garantidos pelo domínio |
| 4 | Preferências de horário | implementado na v2 (turno de origem da coorte); falta decidir a regra e justificar o valor 6 |
| 5 | Penalidade por tipo | decidido manter a contagem da ITC 2019 |
| 6 | Evitar ajustes manuais | Deb ligado ao AG (`--deb`); falta a comparação empírica, com o código atual |
| 7 | Justificar tudo que foi usado | quadro em `FUNDAMENTACAO.md` §0; faltam os parâmetros do AG, as penalidades das suaves e o valor 6 |

Há ainda pendências que não vêm das anotações; estão no fim deste arquivo.

## 1. Peso utilizado

> avaliar o peso utilizado e o por que

* A função objetivo é `F(x) = M·H(x) + S(x)`, em que `S` é a função da ITC
  2019 sem o termo de alunos ([`FUNDAMENTACAO.md`](FUNDAMENTACAO.md) §5.1). O
  termo de ociosidade e o peso `W_o` foram removidos.
* Os pesos do `<optimization>` estão tabelados e justificados em
  [`FUNDAMENTACAO.md`](FUNDAMENTACAO.md) §5.5, com base na Tabela 5 de Müller,
  Rudová e Müllerová (2024). A v2 usa `time=3` (mediana das instituições da
  ITC) e `room=1` (valor de todas elas); `distribution=10` já estava dentro da
  faixa da ITC (5 a 30).
* Os pesos da ITC são institucionais: foram ajustados para reproduzir a grade
  aceita em cada instituição. O critério de calibração que se pode importar é
  comparar a solução do AG com a alocação original.
* `M` é estimado a partir da instância (`_estimar_dominancia`): 134939 na
  2026/1 e 136115 na v2. Desde 06/10/2026 a estimativa usa uma cota por tipo
  de restrição e é uma cota estrita de S (`FUNDAMENTACAO.md` §5.2); a anterior
  (77299 e 78475) não cobria as restrições agregadas. M é recalculado a partir
  dos pesos, então mudar um peso não exige ajustar M.
* **Falta:** justificar as penalidades 4, 3 e 2 das restrições suaves (item 2)
  e, se for o caso, fazer um estudo de sensibilidade dos pesos.

## 2. Restrições fracas

> restrições fracas

* Levantadas em [`FUNDAMENTACAO.md`](FUNDAMENTACAO.md) §5.4: `MaxDayLoad(60)`,
  `MaxBreaks(2,12)` e `WorkDay(126)` nas 20 coortes, mais a penalidade por troca
  de sala. A v2 não as altera.
* **Decidido:** as lacunas entre aulas são penalizadas única e exclusivamente
  pelo `MaxBreaks` (§5.1). A ociosidade saiu da função objetivo, então as duas
  não coexistem mais. Consequências: lacunas de menos de 1 h não custam, só a
  3ª lacuna longa do dia em diante custa, e as lacunas dos professores deixam
  de custar.
* O `MaxDayLoad` domina o custo: o das duas coortes de EC5 custa no mínimo 3200
  em F em qualquer solução, porque 34 horários semanais não cabem em 5 dias de
  5 h (§5.5 e seção "Limite inferior do custo de qualidade" da monografia). Na
  solução de `resultados/instancia_2026_1_versao_1`, obtida ainda com a
  ociosidade, ele somou exatamente 3200, contra 112 das trocas de sala.
* **Falta:** justificar os parâmetros (60, 12, 126) e as penalidades (4, 3, 2),
  que não têm origem registrada.

## 3. Aulas casadas

> atender a aulas casadas

* A geminação é garantida pelo domínio: cada opção `<time>` de uma aula já é
  um bloco de dois horários seguidos (ex.: M3-M4), então o AG não consegue
  separá-los ([`FUNDAMENTACAO.md`](FUNDAMENTACAO.md) §3.2).
* 91 das 93 aulas são blocos. As exceções são TCC I (EC9) e TCC II (EC10), com
  um único horário semanal, como na alocação original.
  `dados/ajustar_instancia_2026_1.py` lista as exceções a cada regeneração.
* A instância não tem restrições que prendam uma aula a outra (`SameDays`,
  `SameStart`, `SameTime` ou `Precedence`).
* **Decidido (06/10/2026):** "aulas casadas" são os dois horários da mesma
  aula, o que o domínio já garante. Não é preciso declarar restrições entre
  aulas diferentes no XML.

## 4. Preferências de horário

> preferencias de horarios (turmas iniciais de manha)

* Implementado na v2 por `dados/ajustar_instancia_2026_1.py`, sem edição
  manual do XML. Cada coorte prefere o turno em que está a maioria das suas
  aulas na alocação original; as opções `<time>` fora dele recebem
  `penalty="6"`, isto é, 18 em F com `time=3`. São 1981 opções penalizadas.
* Turnos derivados: manhã para EC1, EC2, EC4 e EC5; tarde para EC3, EC7, EC8,
  EC9 e EC10.
* A regra é mais geral que a anotação: nem todas as turmas iniciais ficam de
  manhã (EC3 fica à tarde, porque é onde já estava).
* **Falta:** decidir se a regra fica assim ou se passa a ser a literal
  ("turmas iniciais de manhã"), o que muda só a função `turnos_de_origem`; e
  justificar o valor 6.

## 5. Penalidade por tipo de restrição

> penalidade seja por tipo de restrições (evitar penalidade por cada tipo de combinação)

* O `WorkDay` é binarizável na ITC 2019: conta uma violação por par de aulas,
  então um dia longo com várias aulas gera várias violações
  (`python/ag_tupc/avaliacao.py`, `Avaliador.custo`).
* A contagem por dia chegou a ser implementada (`--workday-por-dia`) e foi
  removida (commit `e8ce21a`): ela fazia o F interno deixar de coincidir com a
  nota do validador oficial.
* **Decidido:** manter a contagem da ITC 2019. Na solução de
  `resultados/instancia_2026_1_versao_1` (obtida ainda com a ociosidade), o
  `WorkDay` custou 0, então a diferença tende a ser pequena na prática.

## 6. Evitar ajustes manuais

> evitar ponderar tudo, evitar ajustes manuais

* O fator `M` é estimado automaticamente (`_estimar_dominancia`) e, desde
  06/10/2026, garante a ordenação lexicográfica em todo o espaço de busca
  (item 1).
* As regras de viabilidade de Deb (2000), que dispensam `M`, estão ligadas à
  seleção por torneio: `--deb` em `ag_tupc.main` e em `experimento.py`
  (`AGTimetabling._chave`, `Avaliador.chave_deb_de_custo`).
* A preferência de turno (item 4) é derivada dos dados pelo script, e não
  digitada por coorte.
* Mesmo com Deb, continuam os pesos entre os critérios de qualidade (penalidades
  suaves e `<optimization>`); eles recaem nos itens 1 e 2.
* `resultados/` só tem as duas execuções de 08/09/2026 (`instancia_2026_1_versao_1`
  e `_versao_2`), feitas com a ociosidade e com o M daquela versão (149875), e
  nenhuma pasta de experimento. Nada ali corresponde ao código atual.
* **Falta:** comparar empiricamente Deb com a penalização escalar, rodando o
  `experimento.py` com e sem `--deb` nas duas instâncias, já com o código atual.
  O teste de Mann-Whitney previsto na metodologia da monografia ainda não está
  implementado no `experimento.py`.

## 7. Justificar tudo que foi usado

> tem que justificar tudo que foi usado, desde o itc 2019, deap, deb e etc

* [`FUNDAMENTACAO.md`](FUNDAMENTACAO.md) §0 lista cada escolha do código com a
  justificativa resumida, a seção onde ela é desenvolvida e a situação
  (justificada, ressalva ou pendente). ITC 2019, AG, Python, DEAP e Deb estão
  justificados, com apoio nas referências do TCC I (Abdipoor et al., 2023;
  Chen et al., 2021; Dunke e Nickel, 2023; Steiner, Pferschy e Schaerf, 2025).
* A taxa de mutação efetiva (0,2/n por gene, e não o 1/n citado) já está
  explicada na monografia (capítulo do algoritmo); falta decidir entre manter
  `p_m = 0,2` e justificá-lo ou usar `p_m = 1`.
* **Falta (pendente):**
  * os valores dos parâmetros do AG (§4.1). A população padrão é 100 em
    `ag_tupc.main` e 120 em `experimento.py`, e o número de execuções R não
    foi fixado: a monografia sugere 30, o padrão do `experimento.py` é 10;
  * os parâmetros e as penalidades das restrições suaves (§5.4);
  * o valor `penalty="6"` da preferência de turno.
* **Decidido:** a metodologia da proposta do TCC I (híbridos AG+TS e SA+TS,
  modelo PLIM) foi abandonada; o TCC II usa a implementação atual. As mudanças
  estão registradas em [`FUNDAMENTACAO.md`](FUNDAMENTACAO.md) §8 e no capítulo
  de metodologia da monografia (`monografia/tcc2/capitulos/metodologia.tex`),
  que traz a tabela de mudanças; falta conferir se os motivos descritos ali
  correspondem às razões da mudança.

## Outras pendências

Não vêm das anotações acima, mas afetam o modelo ou os resultados:

* **Coortes de EC3 e EC7.** Confirmar com a coordenação se os grupos G e T são
  independentes. Se forem, é preciso acrescentar coortes que combinem um grupo
  G e um grupo T, o que muda a instância. Convém decidir antes dos experimentos.
* **Alocação original.** Avaliá-la pela mesma função objetivo, para obter os
  valores de referência de H e S. Ela está marcada só nos comentários do XML, e
  não há script que faça essa avaliação.
* **Validador oficial.** Submeter as melhores soluções ao validador da ITC 2019
  e registrar a concordância com o custo calculado pelo sistema.
