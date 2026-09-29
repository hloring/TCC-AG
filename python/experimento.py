#!/usr/bin/env python3
"""Protocolo experimental: R execuções independentes + linha de base aleatória.

Metaheurísticas são estocásticas, logo uma execução isolada não é evidência.
O protocolo padrão na literatura de timetabling é repetir R execuções com
sementes distintas e reportar média, desvio-padrão e melhor valor, comparando
contra uma referência de mesmo orçamento de avaliações (Rossi-Doria et al.,
2003, "A comparison of the performance of different metaheuristics on the
timetabling problem", PATAT; Barr et al., 1995, "Designing and reporting on
computational experiments with heuristic methods", Journal of Heuristics 1:9–32).

Como em `ag_tupc.main`, o experimento inteiro é gravado em pasta própria:

    resultados/instancia_2026_1_experimento_versao_1/
      execucoes.csv        uma linha por repetição (semente, F, ociosidade, ...)
      convergencia.csv     curva de todas as repetições, com coluna `execucao`
      melhor_solucao.xml   a melhor solução entre as R repetições
      resumo.md            estatísticas agregadas e comparação com a linha de base
      experimento.json     os mesmos dados em forma legível por máquina
      log.txt              transcrição do terminal

    python experimento.py ../dados/instancia_exemplo.xml \
        --coortes ../dados/coortes_exemplo.json --repeticoes 10
"""

from __future__ import annotations

import argparse
import json
import platform
import random
import statistics
import time
from datetime import datetime

from ag_tupc.ag import AGTimetabling, ConfigAG
from ag_tupc.avaliacao import Avaliador, Parametros, coortes_de_restricoes
from ag_tupc.dominios import construir_dominios
from ag_tupc.escritor import montar_solucao, salvar
from ag_tupc.leitor import ler_instancia
from ag_tupc.resultados import NOME_LOG, Tee, nova_pasta


def linha_de_base(av: Avaliador, amostras: int, semente: int):
    """Melhor de `amostras` indivíduos aleatórios uniformes no domínio.

    É a referência de mesmo orçamento: se o AG não superar a amostragem
    aleatória com o mesmo número de avaliações da função objetivo, o operador
    genético não está contribuindo.
    """
    rng = random.Random(semente)
    tam = [len(d) for d in av.dominios]
    melhor, custo = None, None
    for _ in range(amostras):
        ind = [rng.randrange(t) for t in tam]
        f = av.escalar(av.custo(ind))
        if melhor is None or f < melhor:
            melhor, custo = f, av.custo(ind)
    return melhor, custo


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Protocolo experimental do AG-TUPC")
    p.add_argument("instancia")
    p.add_argument("--coortes")
    p.add_argument("--repeticoes", type=int, default=10)
    p.add_argument("--populacao", type=int, default=120)
    p.add_argument("--geracoes", type=int, default=300)
    p.add_argument("--peso-ociosidade", type=float, default=1.0)
    p.add_argument("--folga-tolerada", type=int, default=3)
    p.add_argument("--teto-lacuna", type=int, default=288)
    p.add_argument("--semente-inicial", type=int, default=1000)
    p.add_argument(
        "--deb",
        action="store_true",
        help="comparar indivíduos pelas regras de viabilidade de Deb (2000), sem M",
    )
    p.add_argument(
        "--fator-dominancia",
        type=float,
        help="fixa M em vez de estimá-lo a partir da instância",
    )
    p.add_argument(
        "--workday-por-dia",
        action="store_true",
        help="WorkDay suave conta uma violação por dia, e não por par (desvio da ITC 2019)",
    )
    p.add_argument(
        "--resultados",
        default="resultados",
        help="pasta base onde o experimento ganha um subdiretório (padrão: resultados)",
    )
    p.add_argument("--versao", type=int, help="número de versão explícito")
    a = p.parse_args(argv)

    pasta = nova_pasta(a.resultados, a.instancia, a.versao, sufixo="experimento")
    with Tee(pasta / NOME_LOG):
        return _executar(a, pasta)


def _executar(a, pasta) -> int:
    print(f"pasta de resultado: {pasta}")

    inst = ler_instancia(a.instancia)
    dom = construir_dominios(inst)
    if a.coortes:
        with open(a.coortes, encoding="utf-8") as f:
            coortes = json.load(f)
    else:
        coortes = coortes_de_restricoes(inst)
    av = Avaliador(
        inst,
        dom,
        coortes,
        Parametros(
            peso_ociosidade=a.peso_ociosidade,
            folga_tolerada=a.folga_tolerada,
            teto_lacuna=a.teto_lacuna,
            fator_dominancia=a.fator_dominancia,
            regras_viabilidade=a.deb,
            workday_por_dia=a.workday_por_dia,
        ),
    )

    orcamento = a.populacao * a.geracoes
    fb, cb = linha_de_base(av, orcamento, 0)
    print(f"instância: {inst.nome} ({inst.n_aulas} aulas, {len(coortes)} coortes)")
    print(
        f"fator de dominância M = {av.M:.0f}"
        f" ({'fixado' if a.fator_dominancia is not None else 'estimado'}); "
        f"comparação: {'regras de Deb (2000)' if a.deb else 'escalar F'}"
    )
    print(f"linha de base aleatória ({orcamento} avaliações): F={fb:.1f} | {cb}\n")

    fs, ocios, tempos, viaveis = [], [], [], 0
    geracoes_viavel: list[int] = []
    custos = []
    linhas_exec = [
        "execucao,semente,objetivo,ociosidade,total_rigidas,suave,segundos,"
        "geracao_viavel,penal_tempo,penal_sala,penal_distribuicao\n"
    ]
    linhas_conv = ["execucao,geracao,melhor,media,pior,rigidas_melhor\n"]
    melhor_global = None  # (F, indivíduo, custo, segundos)

    print(f"{'exec':>4} {'F':>12} {'ocio':>6} {'rígidas':>8} {'suave':>7} {'s':>6}")
    for r in range(a.repeticoes):
        semente = a.semente_inicial + r
        t0 = time.perf_counter()
        ag = AGTimetabling(
            av,
            ConfigAG(
                tamanho_populacao=a.populacao,
                geracoes=a.geracoes,
                semente=semente,
            ),
        )
        melhor, c = ag.executar(verboso=False)
        dt = time.perf_counter() - t0
        f = av.escalar(c)

        fs.append(f)
        ocios.append(c.ociosidade)
        custos.append(c)
        tempos.append(dt)
        viaveis += c.total_rigidas == 0
        if melhor_global is None or f < melhor_global[0]:
            melhor_global = (f, list(melhor), c, dt)

        # primeira geração em que o melhor indivíduo é viável (vazio se nunca)
        g_viavel = next(
            (reg["geracao"] for reg in ag.historico if reg["rigidas_melhor"] == 0), ""
        )
        if g_viavel != "":
            geracoes_viavel.append(g_viavel)
        linhas_exec.append(
            f"{r + 1},{semente},{f},{c.ociosidade},{c.total_rigidas},{c.suave},{dt:.2f},"
            f"{g_viavel},{c.penal_tempo},{c.penal_sala},{c.penal_distribuicao}\n"
        )
        for reg in ag.historico:
            linhas_conv.append(
                f"{r + 1},{reg['geracao']},{reg['melhor']},{reg['media']},{reg['pior']},"
                f"{reg['rigidas_melhor']}\n"
            )
        print(
            f"{r + 1:>4} {f:>12.1f} {c.ociosidade:>6} {c.total_rigidas:>8} "
            f"{c.suave:>7} {dt:>6.1f}"
        )

    dp = statistics.stdev(fs) if len(fs) > 1 else 0.0
    reducao = 100 * (1 - statistics.mean(fs) / fb) if fb > 0 else None
    print(
        f"\nF: média={statistics.mean(fs):.2f} dp={dp:.2f} "
        f"mín={min(fs):.1f} máx={max(fs):.1f}"
    )
    print(f"ociosidade: média={statistics.mean(ocios):.2f} mín={min(ocios)}")
    print(f"soluções viáveis: {viaveis}/{a.repeticoes}")
    if geracoes_viavel:
        print(
            f"geração da primeira solução viável: média="
            f"{statistics.mean(geracoes_viavel):.1f} mín={min(geracoes_viavel)} "
            f"máx={max(geracoes_viavel)}"
        )
    print(f"tempo médio: {statistics.mean(tempos):.1f}s")
    if reducao is not None:
        print(f"redução sobre a linha de base: {reducao:.1f}%")

    (pasta / "execucoes.csv").write_text("".join(linhas_exec), encoding="utf-8")
    (pasta / "convergencia.csv").write_text("".join(linhas_conv), encoding="utf-8")
    salvar(
        montar_solucao(inst, av, melhor_global[1], melhor_global[3]),
        str(pasta / "melhor_solucao.xml"),
    )

    dados = {
        "instancia": a.instancia,
        "pasta": pasta.name,
        "data_hora": datetime.now().isoformat(timespec="seconds"),
        "ambiente": {
            "python": platform.python_version(),
            "sistema": f"{platform.system()} {platform.release()}",
        },
        "parametros": {
            "repeticoes": a.repeticoes,
            "populacao": a.populacao,
            "geracoes": a.geracoes,
            "peso_ociosidade": a.peso_ociosidade,
            "folga_tolerada": a.folga_tolerada,
            "teto_lacuna": a.teto_lacuna,
            "regras_viabilidade": a.deb,
            "fator_dominancia_fixo": a.fator_dominancia,
            "workday_por_dia": a.workday_por_dia,
            "sementes": [a.semente_inicial + r for r in range(a.repeticoes)],
            "orcamento_de_avaliacoes": orcamento,
        },
        "instancia_info": {
            "nome": inst.nome,
            "aulas": inst.n_aulas,
            "salas": len(inst.salas),
            "restricoes": len(inst.restricoes),
            "coortes": len(coortes),
        },
        "fator_dominancia": av.M,
        "linha_de_base": {"objetivo": fb, "ociosidade": cb.ociosidade,
                          "total_rigidas": cb.total_rigidas, "suave": cb.suave},
        "objetivo": {
            "media": statistics.mean(fs),
            "desvio_padrao": dp,
            "minimo": min(fs),
            "maximo": max(fs),
        },
        "ociosidade": {"media": statistics.mean(ocios), "minimo": min(ocios)},
        # médias sem peso: F não é comparável entre pesos diferentes, os termos são
        "componentes_medios": {
            campo: statistics.mean(getattr(c, campo) for c in custos)
            for campo in (
                "ociosidade",
                "penal_tempo",
                "penal_sala",
                "penal_distribuicao",
                "suave",
                "total_rigidas",
            )
        },
        "solucoes_viaveis": f"{viaveis}/{a.repeticoes}",
        "geracao_viavel": (
            {
                "media": statistics.mean(geracoes_viavel),
                "minimo": min(geracoes_viavel),
                "maximo": max(geracoes_viavel),
            }
            if geracoes_viavel
            else None
        ),
        "segundos_por_execucao": {
            "media": statistics.mean(tempos),
            "total": sum(tempos),
        },
        "reducao_sobre_linha_de_base_pct": reducao,
    }
    (pasta / "experimento.json").write_text(
        json.dumps(dados, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    (pasta / "resumo.md").write_text(_markdown(dados, fs, ocios), encoding="utf-8")
    print(f"\nresumo e planilhas gravados em {pasta}")
    return 0


def _markdown(d: dict, fs: list[float], ocios: list[int]) -> str:
    par, ii, lb = d["parametros"], d["instancia_info"], d["linha_de_base"]
    obj = d["objetivo"]
    linhas = [
        f"# Experimento — {d['pasta']}",
        "",
        f"* **Instância:** `{d['instancia']}` "
        f"({ii['aulas']} aulas, {ii['salas']} salas, {ii['restricoes']} restrições, "
        f"{ii['coortes']} coortes)",
        f"* **Data e hora:** {d['data_hora']}",
        f"* **Ambiente:** Python {d['ambiente']['python']} · {d['ambiente']['sistema']}",
        f"* **Repetições:** {par['repeticoes']} execuções independentes, "
        f"sementes {par['sementes'][0]}–{par['sementes'][-1]}",
        f"* **Orçamento por execução:** {par['populacao']} × {par['geracoes']} = "
        f"{par['orcamento_de_avaliacoes']} avaliações",
        f"* **Fator de dominância:** M = {d['fator_dominancia']:.0f}"
        f" ({'fixado' if par['fator_dominancia_fixo'] is not None else 'estimado'})",
        f"* **Comparação entre indivíduos:** "
        f"{'regras de Deb (2000)' if par['regras_viabilidade'] else 'escalar F'}",
        f"* **Contagem do WorkDay suave:** "
        f"{'por dia' if par['workday_por_dia'] else 'por par (ITC 2019)'}",
        "",
        "## Resultado agregado",
        "",
        "| Métrica | Valor |",
        "|---|---|",
        f"| F médio | {obj['media']:.2f} |",
        f"| F desvio-padrão | {obj['desvio_padrao']:.2f} |",
        f"| F mínimo (melhor) | {obj['minimo']:.1f} |",
        f"| F máximo (pior) | {obj['maximo']:.1f} |",
        f"| ociosidade média | {d['ociosidade']['media']:.2f} |",
        f"| ociosidade mínima | {d['ociosidade']['minimo']} |",
        f"| penalidade de tempo média | {d['componentes_medios']['penal_tempo']:.1f} |",
        f"| penalidade de sala média | {d['componentes_medios']['penal_sala']:.1f} |",
        f"| penalidade de distribuição média | "
        f"{d['componentes_medios']['penal_distribuicao']:.1f} |",
        f"| soluções viáveis | {d['solucoes_viaveis']} |",
        (
            f"| geração da 1ª solução viável (média) | {d['geracao_viavel']['media']:.1f} |"
            if d["geracao_viavel"]
            else "| geração da 1ª solução viável | nenhuma |"
        ),
        f"| tempo médio por execução | {d['segundos_por_execucao']['media']:.1f} s |",
        "",
        "## Linha de base aleatória (mesmo orçamento)",
        "",
        f"Melhor de {par['orcamento_de_avaliacoes']} indivíduos sorteados "
        "uniformemente nos domínios:",
        "",
        f"* F = {lb['objetivo']:.1f}",
        f"* ociosidade = {lb['ociosidade']}, violações rígidas = "
        f"{lb['total_rigidas']}, suave = {lb['suave']}",
        "",
        (
            f"**Redução do AG sobre a linha de base: "
            f"{d['reducao_sobre_linha_de_base_pct']:.1f}%**"
            if d["reducao_sobre_linha_de_base_pct"] is not None
            else "_A linha de base já atingiu F = 0; a redução relativa não se aplica._"
        ),
        "",
        "## Execuções individuais",
        "",
        "| # | F | ociosidade |",
        "|---|---|---|",
    ]
    linhas += [f"| {i + 1} | {f:.1f} | {o} |" for i, (f, o) in enumerate(zip(fs, ocios))]
    linhas += [
        "",
        "Detalhamento completo em `execucoes.csv`; curvas de convergência de todas "
        "as repetições em `convergencia.csv` (coluna `execucao`).",
        "",
    ]
    return "\n".join(linhas)


if __name__ == "__main__":
    raise SystemExit(main())
