"""Ponto de entrada: lê o XML, roda o AG, grava a solução.

    python -m ag_tupc.main instancia.xml -o solucao.xml --geracoes 300
"""

from __future__ import annotations

import argparse
import json
import time

from .ag import AGTimetabling, ConfigAG
from .avaliacao import Avaliador, Parametros, coortes_de_estudantes, coortes_de_restricoes
from .dominios import construir_dominios, relatorio_dominios
from .escritor import montar_solucao, salvar
from .leitor import ler_instancia


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="AG para UCTP no formato ITC 2019")
    p.add_argument("instancia")
    p.add_argument("-o", "--saida", default="solucao.xml")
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
    p.add_argument("--historico", help="grava o histórico de convergência em CSV")
    a = p.parse_args(argv)

    inst = ler_instancia(a.instancia)
    dom = construir_dominios(inst)
    print(f"instância: {inst.nome}")
    print(relatorio_dominios(inst, dom))

    if a.coortes:
        with open(a.coortes, encoding="utf-8") as f:
            coortes = json.load(f)
    else:
        coortes = coortes_de_restricoes(inst) or coortes_de_estudantes(inst)
    print(f"coortes consideradas na ociosidade: {len(coortes)}")

    av = Avaliador(
        inst,
        dom,
        coortes,
        Parametros(
            peso_ociosidade=a.peso_ociosidade,
            folga_tolerada=a.folga_tolerada,
            teto_lacuna=a.teto_lacuna,
        ),
    )
    print(f"fator de dominância M = {av.M:.0f}")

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
    print(f"  viável: {'sim' if custo.duras == 0 else 'NÃO'}")

    salvar(montar_solucao(inst, av, melhor, dt), a.saida)
    print(f"solução gravada em {a.saida}")

    if a.historico:
        with open(a.historico, "w", encoding="utf-8") as f:
            f.write("geracao,melhor,media,pior\n")
            for r in ag.historico:
                f.write(f"{r['geracao']},{r['melhor']},{r['media']},{r['pior']}\n")
        print(f"histórico gravado em {a.historico}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
