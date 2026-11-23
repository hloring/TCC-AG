#!/usr/bin/env python3
"""Calibração dos parâmetros do AG por grade fatorial de orçamento fixo.

Reproduz a calibração descrita na monografia: cada combinação de tamanho de
população P, probabilidade de mutação p_m, probabilidade de cruzamento p_c e
tamanho de torneio k é executada R vezes com o mesmo orçamento nominal de
avaliações, de modo que G = orçamento / P e uma população maior recebe menos
gerações. As sementes (padrão 5000 a 5009) são diferentes das dos experimentos
(1000 em diante), para que os parâmetros não sejam escolhidos sobre as mesmas
execuções que serão relatadas.

As configurações são ordenadas pelo número de execuções viáveis e, em seguida,
pela mediana de F. O teste de Mann e Whitney (1947) bilateral compara cada
configuração com a primeira do ranking.

    python calibracao.py ../dados/2026_1/instancia_2026_1.xml --resultados ../resultados

Grava em `resultados/<instancia>_calibracao_versao_<n>/`:

    execucoes.csv   uma linha por execução (configuração, semente, F, H, S, tempo)
    ranking.csv     uma linha por configuração, na ordem do ranking
    efeitos.csv     execuções viáveis e mediana de F por valor de cada parâmetro
    resumo.md       as duas tabelas acima em Markdown
    log.txt         transcrição do terminal
"""

from __future__ import annotations

import argparse
import itertools
import math
import statistics
import time

from ag_tupc.ag import AGTimetabling, ConfigAG
from ag_tupc.avaliacao import Avaliador
from ag_tupc.dominios import construir_dominios
from ag_tupc.leitor import ler_instancia
from ag_tupc.resultados import (
    NOME_LOG,
    Tee,
    ambiente_em_texto,
    descrever_ambiente,
    nova_pasta,
)

PARAMETROS = ("populacao", "pm", "pc", "torneio")


def mann_whitney(x: list[float], y: list[float]) -> float:
    """Valor-p bilateral do teste U de Mann e Whitney (1947).

    Usa a aproximação normal com correção de empates e de continuidade, a mesma
    de `scipy.stats.mannwhitneyu(..., method="asymptotic")`.
    """
    n1, n2 = len(x), len(y)
    valores = sorted((v, g) for g, amostra in enumerate((x, y)) for v in amostra)
    postos = [0.0] * len(valores)
    empates = 0.0
    i = 0
    while i < len(valores):
        j = i
        while j + 1 < len(valores) and valores[j + 1][0] == valores[i][0]:
            j += 1
        for k in range(i, j + 1):
            postos[k] = (i + j) / 2 + 1
        t = j - i + 1
        empates += t**3 - t
        i = j + 1
    r1 = sum(p for p, (_, g) in zip(postos, valores) if g == 0)
    u = r1 - n1 * (n1 + 1) / 2
    n = n1 + n2
    media = n1 * n2 / 2
    var = n1 * n2 / 12 * ((n + 1) - empates / (n * (n - 1)))
    if var == 0:
        return 1.0
    z = (abs(u - media) - 0.5) / math.sqrt(var)
    return min(1.0, math.erfc(max(z, 0.0) / math.sqrt(2)))


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Calibração dos parâmetros do AG-TUPC")
    p.add_argument("instancia")
    p.add_argument("--repeticoes", type=int, default=10)
    p.add_argument("--semente-inicial", type=int, default=5000)
    p.add_argument("--orcamento", type=int, default=36_000)
    p.add_argument("--populacoes", type=int, nargs="+", default=[60, 120, 240])
    p.add_argument("--pms", type=float, nargs="+", default=[0.2, 0.5, 1.0])
    p.add_argument("--pcs", type=float, nargs="+", default=[0.7, 0.9])
    p.add_argument("--torneios", type=int, nargs="+", default=[2, 3, 5])
    p.add_argument("--elite", type=int, default=ConfigAG().n_elite)
    p.add_argument(
        "--resultados",
        default="resultados",
        help="pasta base onde a calibração ganha um subdiretório (padrão: resultados)",
    )
    p.add_argument("--versao", type=int, help="número de versão explícito")
    a = p.parse_args(argv)

    pasta = nova_pasta(a.resultados, a.instancia, a.versao, sufixo="calibracao")
    with Tee(pasta / NOME_LOG):
        return _executar(a, pasta)


def _executar(a, pasta) -> int:
    print(f"pasta de resultado: {pasta}")
    inst = ler_instancia(a.instancia)
    av = Avaliador(inst, construir_dominios(inst))
    sementes = [a.semente_inicial + r for r in range(a.repeticoes)]
    grade = list(itertools.product(a.populacoes, a.pms, a.pcs, a.torneios))
    print(
        f"instância: {inst.nome}; M = {av.M:.0f}; {len(grade)} configurações × "
        f"{a.repeticoes} execuções; orçamento {a.orcamento} avaliações; "
        f"sementes {sementes[0]}–{sementes[-1]}\n"
    )

    linhas_exec = [
        "configuracao,populacao,geracoes,pm,pc,torneio,semente,"
        "objetivo,total_rigidas,custo_qualidade,segundos\n"
    ]
    configs = []
    tempos: list[float] = []
    for n, (pop, pm, pc, k) in enumerate(grade, start=1):
        geracoes = a.orcamento // pop
        fs, viaveis = [], 0
        for semente in sementes:
            t0 = time.perf_counter()
            ag = AGTimetabling(
                av,
                ConfigAG(
                    tamanho_populacao=pop,
                    geracoes=geracoes,
                    prob_cruzamento=pc,
                    prob_mutacao=pm,
                    torneio=k,
                    n_elite=a.elite,
                    semente=semente,
                ),
            )
            _, c = ag.executar(verboso=False)
            dt = time.perf_counter() - t0
            tempos.append(dt)
            f = av.escalar(c)
            fs.append(f)
            viaveis += c.total_rigidas == 0
            linhas_exec.append(
                f"{n},{pop},{geracoes},{pm},{pc},{k},{semente},"
                f"{f},{c.total_rigidas},{av.suave_ponderada(c)},{dt:.2f}\n"
            )
        cfg = {
            "configuracao": n,
            "populacao": pop,
            "geracoes": geracoes,
            "pm": pm,
            "pc": pc,
            "torneio": k,
            "viaveis": viaveis,
            "mediana": statistics.median(fs),
            "media": statistics.mean(fs),
            "fs": fs,
        }
        configs.append(cfg)
        print(
            f"{n:>3}/{len(grade)} P={pop:<4} G={geracoes:<4} pm={pm:<4} pc={pc:<4} "
            f"k={k}  viáveis={viaveis}/{a.repeticoes}  mediana F={cfg['mediana']:.1f}",
            flush=True,
        )

    ranking = sorted(configs, key=lambda c: (-c["viaveis"], c["mediana"]))
    for pos, c in enumerate(ranking, start=1):
        c["posicao"] = pos
        c["p_contra_primeira"] = (
            1.0 if pos == 1 else mann_whitney(ranking[0]["fs"], c["fs"])
        )

    efeitos = []
    for nome in PARAMETROS:
        for valor in sorted({c[nome] for c in configs}):
            grupo = [c for c in configs if c[nome] == valor]
            todas = [f for c in grupo for f in c["fs"]]
            efeitos.append(
                {
                    "parametro": nome,
                    "valor": valor,
                    "viaveis": sum(c["viaveis"] for c in grupo),
                    "execucoes": len(todas),
                    "mediana": statistics.median(todas),
                }
            )

    (pasta / "execucoes.csv").write_text("".join(linhas_exec), encoding="utf-8")
    (pasta / "ranking.csv").write_text(
        "posicao,configuracao,populacao,geracoes,pm,pc,torneio,viaveis,"
        "mediana,media,p_contra_primeira\n"
        + "".join(
            f"{c['posicao']},{c['configuracao']},{c['populacao']},{c['geracoes']},"
            f"{c['pm']},{c['pc']},{c['torneio']},{c['viaveis']},{c['mediana']},"
            f"{c['media']},{c['p_contra_primeira']}\n"
            for c in ranking
        ),
        encoding="utf-8",
    )
    (pasta / "efeitos.csv").write_text(
        "parametro,valor,viaveis,execucoes,mediana\n"
        + "".join(
            f"{e['parametro']},{e['valor']},{e['viaveis']},{e['execucoes']},"
            f"{e['mediana']}\n"
            for e in efeitos
        ),
        encoding="utf-8",
    )
    ambiente = descrever_ambiente()
    (pasta / "resumo.md").write_text(
        _markdown(a, inst.nome, sementes, ranking, efeitos, tempos, ambiente),
        encoding="utf-8",
    )

    melhor = ranking[0]
    print(
        f"\nmelhor configuração: P={melhor['populacao']} pm={melhor['pm']} "
        f"pc={melhor['pc']} k={melhor['torneio']} "
        f"(viáveis={melhor['viaveis']}/{a.repeticoes}, mediana F={melhor['mediana']:.1f})"
    )
    print(
        f"tempo: {len(tempos)} execuções, total={sum(tempos) / 3600:.2f} h, "
        f"média={statistics.mean(tempos):.1f}s por execução"
    )
    print(f"ambiente: {ambiente_em_texto(ambiente)}")
    print(f"ranking, efeitos e resumo gravados em {pasta}")
    return 0


def _markdown(a, nome, sementes, ranking, efeitos, tempos, ambiente) -> str:
    linhas = [
        f"# Calibração — {nome}",
        "",
        f"* **Instância:** `{a.instancia}`",
        f"* **Ambiente:** {ambiente_em_texto(ambiente)}",
        f"* **Orçamento por execução:** {a.orcamento} avaliações (G = orçamento / P)",
        f"* **Execuções por configuração:** {a.repeticoes}, "
        f"sementes {sementes[0]}–{sementes[-1]}",
        f"* **Elite:** {a.elite}",
        f"* **Tempo:** {len(tempos)} execuções em {sum(tempos):.1f} s "
        f"({sum(tempos) / 3600:.2f} h); média de {statistics.mean(tempos):.1f} s, "
        f"mínimo de {min(tempos):.1f} s e máximo de {max(tempos):.1f} s por execução",
        "",
        "## Efeito de cada parâmetro",
        "",
        "| Parâmetro | Valor | Execuções viáveis | Mediana de F |",
        "|---|---|---|---|",
    ]
    linhas += [
        f"| {e['parametro']} | {e['valor']} | {e['viaveis']}/{e['execucoes']} | "
        f"{e['mediana']:.1f} |"
        for e in efeitos
    ]
    linhas += [
        "",
        "## Ranking (viáveis, depois mediana de F)",
        "",
        "| # | P | G | p_m | p_c | k | viáveis | mediana F | p contra a 1ª |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    linhas += [
        f"| {c['posicao']} | {c['populacao']} | {c['geracoes']} | {c['pm']} | "
        f"{c['pc']} | {c['torneio']} | {c['viaveis']}/{a.repeticoes} | "
        f"{c['mediana']:.1f} | {c['p_contra_primeira']:.4f} |"
        for c in ranking
    ]
    linhas.append("")
    return "\n".join(linhas)


if __name__ == "__main__":
    raise SystemExit(main())
