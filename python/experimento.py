#!/usr/bin/env python3
"""Protocolo experimental: N execuções independentes + linha de base aleatória.

Metaheurísticas são estocásticas, logo uma execução isolada não é evidência.
O protocolo padrão na literatura de timetabling é repetir R execuções com
sementes distintas e reportar média, desvio-padrão e melhor valor, comparando
contra uma referência (Rossi-Doria et al., 2003, "A comparison of the
performance of different metaheuristics on the timetabling problem", PATAT;
Barr et al., 1995, "Designing and reporting on computational experiments with
heuristic methods", Journal of Heuristics 1:9–32).

    python3 experimento.py ../dados/instancia_exemplo.xml \
        --coortes ../dados/coortes_exemplo.json --repeticoes 10
"""

from __future__ import annotations

import argparse
import json
import random
import statistics
import time

from ag_tupc.ag import AGTimetabling, ConfigAG
from ag_tupc.avaliacao import Avaliador, Parametros, coortes_de_restricoes
from ag_tupc.dominios import construir_dominios
from ag_tupc.leitor import ler_instancia


def linha_de_base(av: Avaliador, amostras: int, semente: int):
    """Melhor de `amostras` indivíduos aleatórios uniformes no domínio."""
    rng = random.Random(semente)
    tam = [len(d) for d in av.dominios]
    melhor, custo = None, None
    for _ in range(amostras):
        ind = [rng.randrange(t) for t in tam]
        f = av.escalar(av.custo(ind))
        if melhor is None or f < melhor:
            melhor, custo = f, av.custo(ind)
    return melhor, custo


def main():
    p = argparse.ArgumentParser()
    p.add_argument("instancia")
    p.add_argument("--coortes")
    p.add_argument("--repeticoes", type=int, default=10)
    p.add_argument("--populacao", type=int, default=120)
    p.add_argument("--geracoes", type=int, default=300)
    p.add_argument("--peso-ociosidade", type=float, default=1.0)
    a = p.parse_args()

    inst = ler_instancia(a.instancia)
    dom = construir_dominios(inst)
    coortes = (
        json.load(open(a.coortes, encoding="utf-8"))
        if a.coortes
        else coortes_de_restricoes(inst)
    )
    av = Avaliador(inst, dom, coortes, Parametros(peso_ociosidade=a.peso_ociosidade))

    orcamento = a.populacao * a.geracoes
    fb, cb = linha_de_base(av, orcamento, 0)
    print(f"linha de base aleatória ({orcamento} avaliações): F={fb:.1f} | {cb}\n")

    fs, ocios, tempos, viaveis = [], [], [], 0
    print(f"{'exec':>4} {'F':>12} {'ocio':>6} {'duras':>6} {'suave':>7} {'s':>6}")
    for r in range(a.repeticoes):
        t0 = time.perf_counter()
        ag = AGTimetabling(
            av,
            ConfigAG(
                tamanho_populacao=a.populacao,
                geracoes=a.geracoes,
                semente=1000 + r,
            ),
        )
        melhor, c = ag.executar(verboso=False)
        dt = time.perf_counter() - t0
        f = av.escalar(c)
        fs.append(f)
        ocios.append(c.ociosidade)
        tempos.append(dt)
        viaveis += c.duras == 0
        print(f"{r + 1:>4} {f:>12.1f} {c.ociosidade:>6} {c.duras:>6} {c.suave:>7} {dt:>6.1f}")

    dp = statistics.stdev(fs) if len(fs) > 1 else 0.0
    print(
        f"\nF: média={statistics.mean(fs):.2f} dp={dp:.2f} "
        f"mín={min(fs):.1f} máx={max(fs):.1f}"
    )
    print(f"ociosidade: média={statistics.mean(ocios):.2f} mín={min(ocios)}")
    print(f"soluções viáveis: {viaveis}/{a.repeticoes}")
    print(f"tempo médio: {statistics.mean(tempos):.1f}s")
    if fb > 0:
        print(f"redução sobre a linha de base: {100 * (1 - statistics.mean(fs) / fb):.1f}%")


if __name__ == "__main__":
    main()
