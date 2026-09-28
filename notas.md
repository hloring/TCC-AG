# Notas

Anotações do autor sobre o que falta no modelo. Cada item traz o texto
original em citação e, abaixo dele, a situação verificada no código e na
instância 2026/1 em 28/09/2026.

| # | Anotação | Situação |
|---|---|---|
| 1 | Peso utilizado | pendente |
| 2 | Restrições fracas | levantadas; falta justificar os valores |
| 3 | Aulas casadas | pendente |
| 4 | Preferências de horário | suportado pelo código; falta preencher na instância |
| 5 | Penalidade por tipo | pendente |
| 6 | Evitar ajustes manuais | alternativa implementada, mas não ligada ao AG |

## 1. Peso utilizado

> avaliar o peso utilizado e o por que

* Pesos em uso: `time=1`, `room=2` e `distribution=10` no `<optimization>` da
  instância; penalidades 4, 3 e 2 nas restrições suaves; `W_o = 1` na
  ociosidade. A escala que eles produzem está em
  [`FUNDAMENTACAO.md`](FUNDAMENTACAO.md) §5.4.
* Nenhum desses valores tem justificativa registrada. `W_o = 1` é o padrão do
  código, sem calibração.
* **Falta:** justificar cada valor ou fazer um estudo de sensibilidade (rodar o
  `experimento.py` variando `--peso-ociosidade` e comparar os resultados).

## 2. Restrições fracas

> restrições fracas

* Levantadas em [`FUNDAMENTACAO.md`](FUNDAMENTACAO.md) §5.4: `MaxDayLoad(60)`,
  `MaxBreaks(2,12)` e `WorkDay(126)` nas 20 coortes, mais a penalidade por troca
  de sala.
* Os parâmetros e as penalidades são os mesmos de
  `dados/gerar_instancia_exemplo.py`, onde aparecem sem justificativa.
* **Falta:** justificar os valores e decidir se `MaxBreaks` e a ociosidade
  devem coexistir, já que as duas penalizam as mesmas lacunas.

## 3. Aulas casadas

> atender a aulas casadas

* Hoje, 88 das 93 aulas já são declaradas como blocos de dois horários
  seguidos (ex.: M3-M4), então esses dois horários ficam juntos por construção.
* A instância não tem nenhuma restrição que prenda uma aula a outra
  (`SameDays`, `SameStart`, `SameTime` ou `Precedence`).
* **Falta:** definir quais aulas precisam ficar casadas e declarar essas
  restrições no XML.

## 4. Preferências de horário

> preferencias de horarios (turmas iniciais de manha)

* O código já suporta: é a penalidade nas opções `<time>` de cada aula
  (`penal_tempo`, com peso `time=1`).
* Hoje todas as opções têm `penalty="0"`, ou seja, o critério está inativo.
* **Falta:** preencher as penalidades na instância, por exemplo penalizando os
  horários da tarde e da noite para as turmas iniciais.

## 5. Penalidade por tipo de restrição

> penalidade seja por tipo de restrições (evitar penalidade por cada tipo de combinação)

* Hoje as restrições binarizáveis contam uma violação por par de aulas
  (`python/ag_tupc/avaliacao.py`, `Avaliador.custo`). Na instância 2026/1, a
  única suave desse tipo é `WorkDay`: um dia longo com várias aulas gera várias
  violações de uma vez.
* **Falta:** mudar a contagem para uma violação por restrição (ou por dia).
  Isso se afasta da contagem da ITC 2019 (`FUNDAMENTACAO.md` §2) e precisa ser
  registrado como decisão de projeto.

## 6. Evitar ajustes manuais

> evitar ponderar tudo, evitar ajustes manuais

* O fator `M`, que separa restrições rígidas de suaves, já é estimado
  automaticamente (`_estimar_dominancia`).
* As regras de viabilidade de Deb (2000), que dispensam esse fator, estão
  implementadas em `Avaliador.chave_deb`, mas nenhuma parte do código as usa. A
  opção `regras_viabilidade` existe em `Parametros` e também não é lida.
* Mesmo com Deb, continuam os pesos entre os critérios de qualidade
  (ociosidade, penalidades suaves e `<optimization>`); eles recaem nos itens 1
  e 2.
* **Falta:** ligar `chave_deb` à seleção por torneio e comparar empiricamente
  com a penalização escalar.
