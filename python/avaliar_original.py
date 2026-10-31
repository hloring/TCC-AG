#!/usr/bin/env python3
"""Avalia, no modelo, a grade montada pela coordenação (alocação original).

    python avaliar_original.py ../dados/2026_1/instancia_2026_1_v2.xml \
        --resultados ../resultados

A alocação original está registrada na própria instância (ver
`ag_tupc/original.py`). O programa a reconstrói, verifica se cada par
(horário, sala) pertence ao domínio da aula e a avalia pela mesma função
objetivo usada nas soluções do AG, com as violações rígidas e o custo de
qualidade decompostos por critério e por tipo de restrição. Também relata a
carga semanal, a maior carga diária e a jornada mais longa de cada coorte.

Cada execução grava em `<resultados>/<instancia>_original_versao_<n>/`:

    solucao.xml         a alocação original no formato <solution> da ITC 2019
    grade_coortes.html  grade horária, uma tabela por coorte
    grade_salas.html    a mesma grade, uma tabela por sala
    avaliacao.json      custo decomposto, restrições por tipo e coortes
    resumo.md           o mesmo conteúdo em Markdown
    log.txt             transcrição do terminal
"""

from __future__ import annotations

import argparse
import json

from ag_tupc.avaliacao import Avaliador
from ag_tupc.dominios import construir_dominios
from ag_tupc.escritor import montar_solucao_de_alelos, salvar
from ag_tupc.grade import gravar_grades
from ag_tupc.leitor import ler_instancia
from ag_tupc.original import (
    carga_e_jornada,
    coortes,
    extrair_alocacao_original,
    fora_do_dominio,
)
from ag_tupc.resultados import (
    NOME_GRADE_COORTES,
    NOME_GRADE_SALAS,
    NOME_LOG,
    NOME_SOLUCAO,
    Tee,
    nova_pasta,
)

DIAS = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"]


def avaliar(caminho: str):
    """Relatório da alocação original; devolve (relatório, instância, avaliador, atribuição)."""
    inst = ler_instancia(caminho)
    dom = construir_dominios(inst)
    av = Avaliador(inst, dom)
    at = extrair_alocacao_original(caminho, inst)
    c = av.custo_de_alelos(at)

    fora_turno = sum(1 for a in at if a.penal_tempo > 0)
    fora_sala = sum(1 for a in at if a.penal_sala > 0)
    por_tipo = [
        {"tipo": t, "rigida": r, **v}
        for (t, r), v in sorted(av.violacoes_por_tipo(at).items(), key=lambda x: (not x[0][1], x[0][0]))
    ]
    por_coorte = []
    for rotulo, aulas in coortes(caminho):
        semanal, carga, jornada, dia = carga_e_jornada(inst, at, aulas)
        por_coorte.append(
            {
                "coorte": rotulo,
                "carga_semanal": semanal,
                "maior_carga_diaria": carga,
                "jornada_mais_longa": jornada,
                "dia_jornada_mais_longa": DIAS[dia] if dia >= 0 else "",
            }
        )
    return {
        "instancia": inst.nome,
        "arquivo": caminho,
        "aulas": inst.n_aulas,
        "pesos": {
            "tempo": inst.peso_tempo,
            "sala": inst.peso_sala,
            "distribuicao": inst.peso_distribuicao,
        },
        "fora_do_dominio": [{"aula": a, "motivo": m} for a, m in fora_do_dominio(inst, dom, at)],
        "viavel": c.total_rigidas == 0,
        "rigidas": {
            "total": c.total_rigidas,
            "distribuicao": c.violacoes_rigidas,
            "conflitos_sala": c.conflitos_sala,
        },
        "qualidade": {
            "S": av.suave_ponderada(c),
            "horario": inst.peso_tempo * c.penal_tempo,
            "sala": inst.peso_sala * c.penal_sala,
            "distribuicao": inst.peso_distribuicao * c.penal_distribuicao,
            "penal_tempo": c.penal_tempo,
            "penal_sala": c.penal_sala,
            "penal_distribuicao": c.penal_distribuicao,
            "aulas_fora_do_turno": fora_turno,
            "aulas_fora_da_sala_original": fora_sala,
        },
        "fator_dominancia": av.M,
        "objetivo_F": av.escalar(c),
        "restricoes_por_tipo": por_tipo,
        "coortes": por_coorte,
    }, inst, av, at


def _markdown(r: dict) -> str:
    q, h = r["qualidade"], r["rigidas"]
    linhas = [
        f"# Alocação original avaliada no modelo: {r['instancia']}",
        "",
        f"* **Arquivo:** `{r['arquivo']}`",
        f"* **Aulas:** {r['aulas']}",
        f"* **Pares fora do domínio:** {len(r['fora_do_dominio'])}",
        f"* **Viável:** {'sim' if r['viavel'] else 'não'}",
        f"* **Fator de dominância M:** {r['fator_dominancia']:.0f}",
        f"* **F = M·H + S:** {r['objetivo_F']:.0f}",
        "",
        "## Violações rígidas",
        "",
        f"| Parcela | Valor |\n|---|---|\n| distribuição | {h['distribuicao']} |"
        f"\n| conflitos de sala | {h['conflitos_sala']} |\n| **H** | **{h['total']}** |",
        "",
        "## Custo de qualidade (com os pesos da instância)",
        "",
        "| Critério | Valor |\n|---|---|",
        f"| horário ({q['aulas_fora_do_turno']} aulas com penalidade de horário) | {q['horario']} |",
        f"| sala ({q['aulas_fora_da_sala_original']} aulas fora da sala original) | {q['sala']} |",
        f"| distribuição | {q['distribuicao']} |",
        f"| **S** | **{q['S']:.0f}** |",
        "",
        "## Restrições de distribuição por tipo",
        "",
        "| Tipo | Natureza | Restrições | Violadas | Violações | Penalidade (sem w_d) |",
        "|---|---|---|---|---|---|",
    ]
    for t in r["restricoes_por_tipo"]:
        linhas.append(
            f"| {t['tipo']} | {'rígida' if t['rigida'] else 'suave'} | {t['restricoes']} "
            f"| {t['violadas']} | {t['violacoes']} | {t['penalidade']} |"
        )
    linhas += [
        "",
        "## Coortes (slots de cinco minutos)",
        "",
        "| Coorte | Carga semanal | Maior carga diária | Jornada mais longa | Dia |",
        "|---|---|---|---|---|",
    ]
    for c in r["coortes"]:
        linhas.append(
            f"| {c['coorte']} | {c['carga_semanal']} | {c['maior_carga_diaria']} "
            f"| {c['jornada_mais_longa']} | {c['dia_jornada_mais_longa']} |"
        )
    if r["fora_do_dominio"]:
        linhas += ["", "## Pares fora do domínio", ""]
        linhas += [f"* `{f['aula']}`: {f['motivo']}" for f in r["fora_do_dominio"]]
    return "\n".join(linhas) + "\n"


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Avalia a alocação original no modelo")
    p.add_argument("instancia")
    p.add_argument("--resultados", default="resultados", help="pasta base (padrão: resultados)")
    p.add_argument("--versao", type=int, help="número de versão explícito")
    p.add_argument("--sem-grades", action="store_true", help="não gerar as grades em HTML")
    a = p.parse_args(argv)

    pasta = nova_pasta(a.resultados, a.instancia, a.versao, sufixo="original")
    with Tee(pasta / NOME_LOG):
        r, inst, av, at = avaliar(a.instancia)
        print(f"pasta de resultado: {pasta}")
        print(f"instância: {r['instancia']} ({r['aulas']} aulas)")
        print(f"pares fora do domínio: {len(r['fora_do_dominio'])}")
        for f in r["fora_do_dominio"]:
            print(f"  {f['aula']}: {f['motivo']}")
        h, q = r["rigidas"], r["qualidade"]
        print(
            f"H = {h['total']} (distribuição {h['distribuicao']}, sala {h['conflitos_sala']})"
            f" -> {'viável' if r['viavel'] else 'INVIÁVEL'}"
        )
        print(
            f"S = {q['S']:.0f} (horário {q['horario']}, sala {q['sala']},"
            f" distribuição {q['distribuicao']})"
        )
        print(f"aulas com penalidade de horário: {q['aulas_fora_do_turno']}")
        for t in r["restricoes_por_tipo"]:
            print(
                f"  {t['tipo']:<14} {'rígida' if t['rigida'] else 'suave '}"
                f" {t['violadas']:>3}/{t['restricoes']:<3} violadas,"
                f" {t['violacoes']} violações, penalidade {t['penalidade']}"
            )
        for c in r["coortes"]:
            print(
                f"  {c['coorte']:<12} carga {c['carga_semanal']:>3}"
                f" | maior dia {c['maior_carga_diaria']:>3}"
                f" | jornada {c['jornada_mais_longa']:>3} ({c['dia_jornada_mais_longa']})"
            )

        caminho_solucao = pasta / NOME_SOLUCAO
        salvar(
            montar_solucao_de_alelos(inst, at, 0.0, "Alocação original da coordenação"),
            str(caminho_solucao),
        )
        if not a.sem_grades:
            gravar_grades(inst, caminho_solucao, pasta / NOME_GRADE_COORTES, pasta / NOME_GRADE_SALAS)
        with open(pasta / "avaliacao.json", "w", encoding="utf-8") as f:
            json.dump(r, f, ensure_ascii=False, indent=2)
        with open(pasta / "resumo.md", "w", encoding="utf-8") as f:
            f.write(_markdown(r))
        print(f"artefatos gravados em {pasta}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
