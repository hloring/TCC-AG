"""Algoritmo genético (DEAP) para o UCTP no formato ITC 2019.

Escolhas de projeto e sua fundamentação
--------------------------------------
* **Modelo geracional com elitismo.** O esquema geracional é o AG canônico
  (Goldberg, 1989); a retenção dos `n_elite` melhores indivíduos (elitismo)
  torna a sequência do melhor indivíduo
  monotônica e é condição suficiente usual para convergência ao ótimo global em
  tempo infinito (Rudolph, 1994).
* **Seleção por torneio (k = 5).** Independe da escala do valor de aptidão —
  propriedade necessária aqui, porque o termo `M · H(x)` produz valores de
  magnitudes muito diferentes entre indivíduos viáveis e inviáveis, o que
  degradaria a seleção proporcional (roleta). Análise comparativa de esquemas
  de seleção em Goldberg e Deb (1991).
* **Cruzamento uniforme.** Cada gene é herdado de um dos pais com probabilidade
  1/2 (Syswerda, 1989). É preferível ao cruzamento de um ou dois pontos porque
  a codificação não tem estrutura de vizinhança posicional: genes adjacentes no
  vetor não são aulas relacionadas, de modo que blocos contíguos não constituem
  *building blocks* significativos.
* **Mutação por reamostragem no domínio.** O alelo é sorteado uniformemente em
  D_i, preservando por construção a viabilidade unária. Todo filho passa pela
  mutação (p_m = 1) e cada gene muda com probabilidade 1/n, de modo que um
  filho recebe em média uma alteração, a taxa recomendada para codificações de
  comprimento n (Mühlenbein, 1992).
* **Parâmetros.** Os padrões de `ConfigAG` são os da calibração descrita na
  monografia, feita na instância 2026/1 (P = 60, G = 600, p_c = 0,9,
  p_m = 1,0, k = 5, e = 2), reproduzível por `calibracao.py`.
* **Framework.** DEAP (Fortin et al., 2012, JMLR 13:2171–2175).

Comparação entre indivíduos
---------------------------
Por padrão, dois indivíduos são comparados pelo escalar F(x), que já embute o
fator de dominância M. Com `Parametros.regras_viabilidade` ligado, a comparação
passa a usar a chave de Deb (2000), `Avaliador.chave_deb_de_custo`, que dispensa
M. A troca vale nos três pontos onde o AG compara indivíduos: o torneio, a
escolha da elite e o registro do melhor. O `historico` continua gravando F nos
dois modos, para que as curvas de convergência sejam comparáveis.

Reprodutibilidade
-----------------
Todo sorteio do algoritmo passa por `self.rng`, um `random.Random` próprio,
semeado por `ConfigAG.semente`. Em particular, a seleção por torneio é
implementada aqui (`_torneio`) em vez de reaproveitar `deap.tools.selTournament`:
o operador do DEAP sorteia pelo módulo `random` **global**, que a semente da
configuração não alcança, de modo que duas execuções com a mesma semente
produziriam resultados diferentes. Com a implementação própria, a execução é
determinística dada a semente, como exige o protocolo experimental. O operador é o mesmo do DEAP: `k` sorteios com
reposição de `tournsize` candidatos, vencendo o de melhor aptidão.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

from deap import base, creator, tools

from .avaliacao import Avaliador

# criação dos tipos DEAP feita uma única vez por processo
if not hasattr(creator, "AptidaoMin"):
    creator.create("AptidaoMin", base.Fitness, weights=(-1.0,))
if not hasattr(creator, "Individuo"):
    creator.create("Individuo", list, fitness=creator.AptidaoMin)


@dataclass
class ConfigAG:
    tamanho_populacao: int = 60
    geracoes: int = 600
    prob_cruzamento: float = 0.9
    prob_mutacao: float = 1.0       # probabilidade de aplicar mutação ao indivíduo
    prob_gene: float | None = None  # probabilidade por gene; None => 1/n
    torneio: int = 5
    n_elite: int = 2
    semente: int | None = 42


class AGTimetabling:
    def __init__(self, avaliador: Avaliador, cfg: ConfigAG | None = None):
        self.av = avaliador
        self.cfg = cfg or ConfigAG()
        self.tam = [len(d) for d in avaliador.dominios]
        self.n = len(self.tam)
        self.rng = random.Random(self.cfg.semente)
        self.deb = avaliador.params.regras_viabilidade
        self.tb = self._montar_toolbox()
        self.historico: list[dict] = []

    # ------------------------------------------------------------- avaliação
    def _avaliar(self, ind):
        """Calcula o custo uma única vez e grava F e, com Deb, a chave."""
        c = self.av.custo(ind)
        ind.fitness.values = (self.av.escalar(c),)
        if self.deb:
            ind.chave = self.av.chave_deb_de_custo(c)

    def _chave(self, ind):
        """Critério de comparação: menor é melhor."""
        return ind.chave if self.deb else ind.fitness.values[0]

    # -------------------------------------------------------------- operadores
    def _gerar_individuo(self):
        return creator.Individuo(self.rng.randrange(t) for t in self.tam)

    def _mutar(self, ind):
        """Reamostragem uniforme no domínio de cada gene selecionado."""
        p = self.cfg.prob_gene if self.cfg.prob_gene is not None else 1.0 / self.n
        for i in range(self.n):
            if self.tam[i] > 1 and self.rng.random() < p:
                atual = ind[i]
                novo = self.rng.randrange(self.tam[i] - 1)
                ind[i] = novo if novo < atual else novo + 1  # garante mudança
        return (ind,)

    def _cruzar(self, a, b):
        """Cruzamento uniforme (Syswerda, 1989)."""
        for i in range(self.n):
            if self.rng.random() < 0.5:
                a[i], b[i] = b[i], a[i]
        return a, b

    def _torneio(self, pop, k):
        """Seleção por torneio (Goldberg e Deb, 1991), sorteando em `self.rng`.

        Equivalente a `deap.tools.selTournament`, mas sem depender do módulo
        `random` global — que a semente da configuração não alcança e que, por
        isso, tornaria a execução irreprodutível.
        """
        escolhidos = []
        for _ in range(k):
            melhor = self.rng.choice(pop)
            for _ in range(self.cfg.torneio - 1):
                c = self.rng.choice(pop)
                if self._chave(c) < self._chave(melhor):
                    melhor = c
            escolhidos.append(melhor)
        return escolhidos

    def _montar_toolbox(self):
        tb = base.Toolbox()
        tb.register("individuo", self._gerar_individuo)
        tb.register("populacao", tools.initRepeat, list, tb.individuo)
        tb.register("evaluate", self._avaliar)
        tb.register("mate", self._cruzar)
        tb.register("mutate", self._mutar)
        tb.register("select", self._torneio)
        return tb

    # ------------------------------------------------------------------ laço
    def executar(self, verboso: bool = True):
        cfg = self.cfg
        pop = self.tb.populacao(n=cfg.tamanho_populacao)
        for ind in pop:
            self.tb.evaluate(ind)

        # `sorted` e `min` são estáveis como `tools.selBest`: no modo escalar, a
        # escolha é idêntica à anterior à introdução de `_chave`.
        melhor = self.tb.clone(min(pop, key=self._chave))
        custo_melhor = self.av.custo(melhor)

        for g in range(1, cfg.geracoes + 1):
            elite = [
                self.tb.clone(i) for i in sorted(pop, key=self._chave)[: cfg.n_elite]
            ]

            filhos = self.tb.select(pop, len(pop) - cfg.n_elite)
            filhos = [self.tb.clone(i) for i in filhos]

            for i in range(1, len(filhos), 2):
                if self.rng.random() < cfg.prob_cruzamento:
                    self.tb.mate(filhos[i - 1], filhos[i])
                    del filhos[i - 1].fitness.values, filhos[i].fitness.values

            for ind in filhos:
                if self.rng.random() < cfg.prob_mutacao:
                    self.tb.mutate(ind)
                    if ind.fitness.valid:
                        del ind.fitness.values

            for ind in filhos:
                if not ind.fitness.valid:
                    self.tb.evaluate(ind)

            pop = elite + filhos

            atual = min(pop, key=self._chave)
            if self._chave(atual) < self._chave(melhor):
                melhor = self.tb.clone(atual)
                custo_melhor = self.av.custo(melhor)

            fits = [i.fitness.values[0] for i in pop]
            reg = {
                "geracao": g,
                "melhor": min(fits),
                "media": sum(fits) / len(fits),
                "pior": max(fits),
                # violações rígidas do melhor indivíduo até aqui; marca a
                # geração em que a viabilidade é atingida, qualquer que seja M
                "rigidas_melhor": custo_melhor.total_rigidas,
            }
            self.historico.append(reg)
            if verboso and (g % 25 == 0 or g == 1):
                print(
                    f"g{g:>4} F*={reg['melhor']:.1f} F̄={reg['media']:.1f} | {custo_melhor}",
                    flush=True,
                )

        return melhor, custo_melhor
