"""Construção do domínio de cada aula e codificação do cromossomo.

Representação adotada
---------------------
Codificação **direta** (Burke, Elliman e Weare, 1994; Lewis, 2008, §3): cada
gene corresponde a uma aula do problema e seu alelo é o índice de um par
(opção de tempo, opção de sala) dentro do domínio pré-computado daquela aula.

    x = (g_1, ..., g_n),  g_i ∈ {0, ..., |D_i| - 1},  D_i = domínio da aula i

Consequências:

1. Toda restrição **unária** (tempo permitido, sala permitida, sala disponível
   naquele horário) é satisfeita por construção. É a técnica de *restrição de
   domínio* / preservação de viabilidade, indicada quando a restrição é local a
   um gene, em vez de penalização na aptidão (Michalewicz, 1996, cap. 15;
   Coello Coello, 2002, §3.2). O operador de mutação sorteia dentro de D_i, de
   modo que a viabilidade unária é invariante da busca.
2. Restam para a função de aptidão apenas as restrições **n-árias**
   (distribuição, ocupação de sala), que dependem de mais de um gene.
"""

from __future__ import annotations

from dataclasses import dataclass

from .modelo import Instancia, OpcaoSala, OpcaoTempo

_SEM_SALA = OpcaoSala(sala="", penalidade=0)


@dataclass(frozen=True)
class Alelo:
    """Um valor possível para um gene: uma atribuição completa de uma aula."""

    tempo: OpcaoTempo
    sala: str
    penal_tempo: int
    penal_sala: int


def construir_dominios(inst: Instancia) -> list[list[Alelo]]:
    """Devolve, para cada aula (na ordem de `inst.ordem_aulas`), seu domínio."""
    dominios: list[list[Alelo]] = []
    for aid in inst.ordem_aulas:
        a = inst.aulas[aid]
        d: list[Alelo] = []
        salas = a.salas if a.precisa_sala else [_SEM_SALA]
        for t in a.tempos:
            for os_ in salas:
                if os_.sala:
                    sala = inst.salas.get(os_.sala)
                    if sala is None or sala.indisponivel_em(t):
                        continue  # poda: par (tempo, sala) inviável
                d.append(
                    Alelo(
                        tempo=t,
                        sala=os_.sala,
                        penal_tempo=t.penalidade,
                        penal_sala=os_.penalidade,
                    )
                )
        if not d:
            raise ValueError(
                f"aula {aid} ficou com domínio vazio após a poda; "
                "a instância é inviável como declarada"
            )
        dominios.append(d)
    return dominios


def relatorio_dominios(inst: Instancia, dominios: list[list[Alelo]]) -> str:
    tam = [len(d) for d in dominios]
    livres = sum(1 for t in tam if t > 1)
    espaco = 1
    for t in tam:
        espaco *= t
    return (
        f"aulas={len(tam)} | domínio médio={sum(tam) / len(tam):.1f} | "
        f"mín={min(tam)} máx={max(tam)} | genes livres={livres} | "
        f"|espaço de busca| ≈ 10^{len(str(espaco)) - 1}"
    )
