"""Ponto de entrada: lê o XML, roda o AG e grava a execução em pasta própria.

    python -m ag_tupc.main ../dados/2026_1/instancia_2026_1.xml --geracoes 300

Cada execução cria `resultados/<instancia>_versao_<n>/` com a solução, a curva
de convergência, as duas grades horárias em HTML, o resumo em Markdown, os
metadados em JSON e a transcrição do terminal. A numeração é automática, de modo
que nenhuma execução sobrescreve outra (ver `resultados.py`).
"""

from __future__ import annotations

import argparse
import json
import time

from .ag import AGTimetabling, ConfigAG
from .avaliacao import Avaliador, Parametros, coortes_de_estudantes, coortes_de_restricoes
from .dominios import construir_dominios, relatorio_dominios
from .escritor import montar_solucao, salvar
from .grade import gravar_grades
from .leitor import ler_instancia
from .resultados import (
    NOME_CONVERGENCIA,
    NOME_GRADE_COORTES,
    NOME_GRADE_SALAS,
    NOME_LOG,
    NOME_SOLUCAO,
    Execucao,
    Tee,
    nova_pasta,
)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="AG para UCTP no formato ITC 2019")
    p.add_argument("instancia")
    p.add_argument(
        "--resultados",
        default="resultados",
        help="pasta base onde cada execução ganha um subdiretório (padrão: resultados)",
    )
    p.add_argument(
        "--versao",
        type=int,
        help="número de versão explícito; por padrão usa o menor ainda livre",
    )
    p.add_argument("--coortes", help="JSON {nome: [id_aula, ...]}")
    p.add_argument("--populacao", type=int, default=100)
    p.add_argument("--geracoes", type=int, default=300)
    p.add_argument("--pc", type=float, default=0.9)
    p.add_argument("--pm", type=float, default=0.2)
    p.add_argument("--torneio", type=int, default=3)
    p.add_argument("--elite", type=int, default=2)
    p.add_argument("--semente", type=int, default=42)
    p.add_argument("--peso-ociosidade", type=float, default=1.0)
    p.add_argument("--folga-tolerada", type=int, default=3)
    p.add_argument("--teto-lacuna", type=int, default=288)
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
        "--sem-grades",
        action="store_true",
        help="não gerar as grades horárias em HTML",
    )
    a = p.parse_args(argv)

    pasta = nova_pasta(a.resultados, a.instancia, a.versao)
    with Tee(pasta / NOME_LOG):
        return _executar(a, pasta)


def _executar(a, pasta) -> int:
    print(f"pasta de resultado: {pasta}")

    inst = ler_instancia(a.instancia)
    dom = construir_dominios(inst)
    print(f"instância: {inst.nome}")
    print(relatorio_dominios(inst, dom))

    if a.coortes:
        with open(a.coortes, encoding="utf-8") as f:
            coortes = json.load(f)
        origem_coortes = a.coortes
    else:
        coortes = coortes_de_restricoes(inst) or coortes_de_estudantes(inst)
        origem_coortes = "derivadas de NotOverlap/SameAttendees rígidos"
    print(f"coortes consideradas na ociosidade: {len(coortes)}")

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
    print(
        f"fator de dominância M = {av.M:.0f}"
        f" ({'fixado' if a.fator_dominancia is not None else 'estimado'})"
    )
    print(f"comparação: {'regras de Deb (2000)' if a.deb else 'escalar F'}")

    ag = AGTimetabling(
        av,
        ConfigAG(
            tamanho_populacao=a.populacao,
            geracoes=a.geracoes,
            prob_cruzamento=a.pc,
            prob_mutacao=a.pm,
            torneio=a.torneio,
            n_elite=a.elite,
            semente=a.semente,
        ),
    )
    t0 = time.perf_counter()
    melhor, custo = ag.executar()
    dt = time.perf_counter() - t0

    print(f"\nmelhor solução em {dt:.1f}s")
    print(f"  {custo}")
    print(f"  viável: {'sim' if custo.total_rigidas == 0 else 'NÃO'}")

    caminho_solucao = pasta / NOME_SOLUCAO
    salvar(montar_solucao(inst, av, melhor, dt), str(caminho_solucao))
    print(f"solução gravada em {caminho_solucao}")

    with open(pasta / NOME_CONVERGENCIA, "w", encoding="utf-8", newline="") as f:
        f.write("geracao,melhor,media,pior,rigidas_melhor\n")
        for r in ag.historico:
            f.write(
                f"{r['geracao']},{r['melhor']},{r['media']},{r['pior']},"
                f"{r['rigidas_melhor']}\n"
            )
    print(f"convergência gravada em {pasta / NOME_CONVERGENCIA}")

    if not a.sem_grades:
        n = gravar_grades(
            inst,
            caminho_solucao,
            pasta / NOME_GRADE_COORTES,
            pasta / NOME_GRADE_SALAS,
        )
        print(f"grades gravadas ({n} aulas desenhadas)")

    tam = [len(d) for d in dom]
    espaco = 1
    for t in tam:
        espaco *= t
    Execucao(
        instancia=a.instancia,
        pasta=pasta,
        parametros={
            "populacao": a.populacao,
            "geracoes": a.geracoes,
            "prob_cruzamento": a.pc,
            "prob_mutacao": a.pm,
            "torneio": a.torneio,
            "elite": a.elite,
            "semente": a.semente,
            "peso_ociosidade": a.peso_ociosidade,
            "folga_tolerada": a.folga_tolerada,
            "teto_lacuna": a.teto_lacuna,
            "regras_viabilidade": a.deb,
            "fator_dominancia_fixo": a.fator_dominancia,
            "workday_por_dia": a.workday_por_dia,
            "avaliacoes": a.populacao * a.geracoes,
        },
        instancia_info={
            "nome": inst.nome,
            "aulas": inst.n_aulas,
            "salas": len(inst.salas),
            "restricoes": len(inst.restricoes),
            "dias": inst.nr_dias,
            "semanas": inst.nr_semanas,
            "coortes": len(coortes),
            "origem_das_coortes": origem_coortes,
            "dominio_medio": round(sum(tam) / len(tam), 1),
            "ordem_do_espaco_de_busca": f"10^{len(str(espaco)) - 1}",
            "pesos_optimization": {
                "time": inst.peso_tempo,
                "room": inst.peso_sala,
                "distribution": inst.peso_distribuicao,
                "student": inst.peso_aluno,
            },
        },
        custo={
            "ociosidade": custo.ociosidade,
            "violacoes_rigidas": custo.violacoes_rigidas,
            "conflitos_sala": custo.conflitos_sala,
            "total_rigidas": custo.total_rigidas,
            "penal_tempo": custo.penal_tempo,
            "penal_sala": custo.penal_sala,
            "penal_distribuicao": custo.penal_distribuicao,
            "suave": custo.suave,
        },
        viavel=custo.total_rigidas == 0,
        fator_dominancia=av.M,
        objetivo=av.escalar(custo),
        segundos=dt,
    ).gravar()
    print(f"resumo e metadados gravados em {pasta}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
