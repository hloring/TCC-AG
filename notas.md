# Notas

Anotações do autor sobre o que falta no modelo. Cada item traz o texto
original em citação e, abaixo dele, a situação verificada no código e nas
instâncias 2026/1 e 2026/1 v2 em 29/09/2026.

| # | Anotação | Situação |
|---|---|---|
| 1 | Peso utilizado | pesos do `<optimization>` justificados pela ITC 2019; falta justificar as penalidades das suaves |
| 2 | Restrições fracas | mantidas como na instância; lacunas só pelo `MaxBreaks`; falta justificar os valores |
| 3 | Aulas casadas | garantidas pelo domínio; confirmar se o sentido é esse |
| 4 | Preferências de horário | implementado na v2 (turno de origem da coorte) |
| 5 | Penalidade por tipo | decidido manter a contagem da ITC 2019 |
| 6 | Evitar ajustes manuais | Deb ligado ao AG (`--deb`); falta a comparação empírica |
| 7 | Justificar tudo que foi usado | quadro em `FUNDAMENTACAO.md` §0; faltam os itens pendentes e o §8 |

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
* `M` é estimado a partir da instância (`_estimar_dominancia`): 77299 na
  2026/1 e 78475 na v2.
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
* O `MaxDayLoad` domina o custo: na solução de
  `resultados/instancia_2026_1_versao_1`, o das duas coortes de EC5 soma 3200 em
  F, contra 112 das trocas de sala. Esse valor é inevitável, porque 34 horários
  semanais não cabem em 5 dias de 5 h (§5.5).
* **Falta:** justificar os parâmetros (60, 12, 126) e as penalidades (4, 3, 2),
  que vêm de `dados/gerar_instancia_exemplo.py` sem justificativa.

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
* **Falta:** confirmar com o orientador se "aulas casadas" são os dois horários
  da mesma aula (já atendido) ou aulas diferentes que precisam ficar juntas
  (exigiria declarar essas restrições no XML; o código já as avalia).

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

* O fator `M` é estimado automaticamente (`_estimar_dominancia`).
* As regras de viabilidade de Deb (2000), que dispensam `M`, estão ligadas à
  seleção por torneio: `--deb` em `ag_tupc.main` e em `experimento.py`
  (`AGTimetabling._chave`, `Avaliador.chave_deb_de_custo`).
* A preferência de turno (item 4) é derivada dos dados pelo script, e não
  digitada por coorte.
* Mesmo com Deb, continuam os pesos entre os critérios de qualidade (penalidades
  suaves e `<optimization>`); eles recaem nos itens 1 e 2.
* **Falta:** comparar empiricamente Deb com a penalização escalar, rodando o
  `experimento.py` com e sem `--deb`.

## 7. Justificar tudo que foi usado

> tem que justificar tudo que foi usado, desde o itc 2019, deap, deb e etc

* [`FUNDAMENTACAO.md`](FUNDAMENTACAO.md) §0 lista cada escolha do código com a
  justificativa resumida, a seção onde ela é desenvolvida e a situação
  (justificada, ressalva ou pendente). ITC 2019, AG, Python, DEAP e Deb estão
  justificados, com apoio nas referências do TCC I (Abdipoor et al., 2023;
  Chen et al., 2021; Dunke e Nickel, 2023; Steiner, Pferschy e Schaerf, 2025).
* **Falta (pendente):** os valores dos parâmetros do AG (§4.1); a taxa de
  mutação efetiva, que é 0,2/n por gene e não o 1/n citado (§4); os parâmetros
  e as penalidades das restrições suaves (§5.4); o valor `penalty="6"` da
  preferência de turno.
* **Falta (proposta do TCC I, §8):** a implementação difere da metodologia da
  monografia em nove pontos: modelo PLIM, híbridos AG+TS e SA+TS, construção e
  reparo, pesos com a coordenação, calibração fatorial, 30 execuções, taxa de
  violação das fracas, teste de Wilcoxon e comparação com a grade da
  instituição. Cada um precisa ser justificado no TCC II ou implementado.
