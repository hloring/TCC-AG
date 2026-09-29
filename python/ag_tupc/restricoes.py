"""Avaliação das 19 restrições de distribuição da ITC 2019.

Cada predicado abaixo transcreve literalmente a formulação de Müller, Rudová e
Müllerová (2018), seção 3.5. As restrições dividem-se em duas famílias:

* **binarizáveis** — avaliadas sobre pares de aulas; se M pares violam, a
  penalidade total é `M × penalty`;
* **agregadas** (MaxDays, MaxDayLoad, MaxBreaks, MaxBlock) — avaliadas sobre o
  conjunto inteiro; para MaxDayLoad, MaxBreaks e MaxBlock a soma sobre
  (dia, semana) é multiplicada pela penalidade e só então dividida (divisão
  inteira) por `nrWeeks`.

Toda função retorna o *número de violações*, não a penalidade: a conversão em
custo é feita em `avaliacao.py`, o que permite usar a mesma contagem tanto no
termo rígido quanto no termo suave.
"""

from __future__ import annotations

from .dominios import Alelo
from .modelo import Instancia, Restricao, conta_bits, primeiro_bit

# --------------------------------------------------------------------------
# predicados binários — devolvem True quando o par SATISFAZ a restrição
# --------------------------------------------------------------------------


def _same_start(a: Alelo, b: Alelo, *_):
    return a.tempo.inicio == b.tempo.inicio


def _same_time(a: Alelo, b: Alelo, *_):
    ta, tb = a.tempo, b.tempo
    return (ta.inicio <= tb.inicio and tb.fim <= ta.fim) or (
        tb.inicio <= ta.inicio and ta.fim <= tb.fim
    )


def _different_time(a: Alelo, b: Alelo, *_):
    return a.tempo.fim <= b.tempo.inicio or b.tempo.fim <= a.tempo.inicio


def _same_days(a: Alelo, b: Alelo, *_):
    da, db = a.tempo.dias, b.tempo.dias
    return (da | db) == da or (da | db) == db


def _different_days(a: Alelo, b: Alelo, *_):
    return (a.tempo.dias & b.tempo.dias) == 0


def _same_weeks(a: Alelo, b: Alelo, *_):
    wa, wb = a.tempo.semanas, b.tempo.semanas
    return (wa | wb) == wa or (wa | wb) == wb


def _different_weeks(a: Alelo, b: Alelo, *_):
    return (a.tempo.semanas & b.tempo.semanas) == 0


def _overlap(a: Alelo, b: Alelo, *_):
    return a.tempo.sobrepoe(b.tempo)


def _not_overlap(a: Alelo, b: Alelo, *_):
    return not a.tempo.sobrepoe(b.tempo)


def _same_room(a: Alelo, b: Alelo, *_):
    return a.sala == b.sala


def _different_room(a: Alelo, b: Alelo, *_):
    return a.sala != b.sala


def _same_attendees(a: Alelo, b: Alelo, inst: Instancia, _p=()):
    ta, tb = a.tempo, b.tempo
    if (ta.dias & tb.dias) == 0 or (ta.semanas & tb.semanas) == 0:
        return True
    va = inst.salas[a.sala].viagem_ate(b.sala) if a.sala and b.sala else 0
    vb = inst.salas[b.sala].viagem_ate(a.sala) if a.sala and b.sala else 0
    return ta.fim + va <= tb.inicio or tb.fim + vb <= ta.inicio


def _precedence(a: Alelo, b: Alelo, *_):
    """Ordem: `a` deve preceder `b` (i < j na declaração da restrição)."""
    fa, fb = primeiro_bit(a.tempo.semanas), primeiro_bit(b.tempo.semanas)
    if fa < fb:
        return True
    if fa > fb:
        return False
    da, db = primeiro_bit(a.tempo.dias), primeiro_bit(b.tempo.dias)
    if da < db:
        return True
    if da > db:
        return False
    return a.tempo.fim <= b.tempo.inicio


def _work_day(a: Alelo, b: Alelo, inst: Instancia, p: tuple[int, ...]):
    S = p[0]
    ta, tb = a.tempo, b.tempo
    if (ta.dias & tb.dias) == 0 or (ta.semanas & tb.semanas) == 0:
        return True
    return max(ta.fim, tb.fim) - min(ta.inicio, tb.inicio) <= S


def _min_gap(a: Alelo, b: Alelo, inst: Instancia, p: tuple[int, ...]):
    G = p[0]
    ta, tb = a.tempo, b.tempo
    if (ta.dias & tb.dias) == 0 or (ta.semanas & tb.semanas) == 0:
        return True
    return ta.fim + G <= tb.inicio or tb.fim + G <= ta.inicio


_BINARIOS = {
    "SameStart": (_same_start, False),
    "SameTime": (_same_time, False),
    "DifferentTime": (_different_time, False),
    "SameDays": (_same_days, False),
    "DifferentDays": (_different_days, False),
    "SameWeeks": (_same_weeks, False),
    "DifferentWeeks": (_different_weeks, False),
    "Overlap": (_overlap, False),
    "NotOverlap": (_not_overlap, False),
    "SameRoom": (_same_room, False),
    "DifferentRoom": (_different_room, False),
    "SameAttendees": (_same_attendees, False),
    "Precedence": (_precedence, True),  # sensível à ordem de declaração
    "WorkDay": (_work_day, False),
    "MinGap": (_min_gap, False),
}

_AGREGADOS = {"MaxDays", "MaxDayLoad", "MaxBreaks", "MaxBlock"}

TIPOS_SUPORTADOS = set(_BINARIOS) | _AGREGADOS


# --------------------------------------------------------------------------
# blocos (MergeBlocks do artigo)
# --------------------------------------------------------------------------


def _blocos(intervalos: list[tuple[int, int]], S: int) -> list[tuple[int, int]]:
    """MergeBlocks: funde intervalos separados por no máximo S slots."""
    if not intervalos:
        return []
    intervalos = sorted(intervalos)
    saida = [list(intervalos[0])]
    for ini, fim in intervalos[1:]:
        if saida[-1][1] + S > ini:
            saida[-1][1] = max(saida[-1][1], fim)
        else:
            saida.append([ini, fim])
    return [(a, b) for a, b in saida]


def _por_dia_semana(atribs: list[Alelo], nr_dias: int, nr_semanas: int):
    """Gera (d, w, [(start, end), ...]) para cada dia e semana com aulas."""
    for w in range(nr_semanas):
        bw = 1 << w
        for d in range(nr_dias):
            bd = 1 << d
            ivs = [
                (x.tempo.inicio, x.tempo.fim)
                for x in atribs
                if (x.tempo.dias & bd) and (x.tempo.semanas & bw)
            ]
            if ivs:
                yield d, w, ivs


# --------------------------------------------------------------------------
# avaliação
# --------------------------------------------------------------------------


def violacoes(r: Restricao, atribs: list[Alelo], inst: Instancia) -> int:
    """Número de violações da restrição `r` dada a atribuição `atribs`.

    `atribs[k]` corresponde a `r.aulas[k]` (mesma ordem de declaração, exigida
    pelo Precedence).
    """
    if r.tipo in _BINARIOS:
        # O predicado sempre recebe o par na ordem de declaração (i < j), o que já
        # atende aos tipos sensíveis à ordem — Precedence é o único deles.
        pred, _sensivel_a_ordem = _BINARIOS[r.tipo]
        n = len(atribs)
        v = 0
        for i in range(n):
            for j in range(i + 1, n):
                if not pred(atribs[i], atribs[j], inst, r.parametros):
                    v += 1
        return v

    if r.tipo == "MaxDays":
        D = r.parametros[0]
        dias = 0
        for x in atribs:
            dias |= x.tempo.dias
        return max(0, conta_bits(dias) - D)

    if r.tipo == "MaxDayLoad":
        S = r.parametros[0]
        total = 0
        for _d, _w, ivs in _por_dia_semana(atribs, inst.nr_dias, inst.nr_semanas):
            carga = sum(f - i for i, f in ivs)
            total += max(0, carga - S)
        return total

    if r.tipo == "MaxBreaks":
        R, S = r.parametros[0], r.parametros[1]
        total = 0
        for _d, _w, ivs in _por_dia_semana(atribs, inst.nr_dias, inst.nr_semanas):
            total += max(0, len(_blocos(ivs, S)) - (R + 1))
        return total

    if r.tipo == "MaxBlock":
        M, S = r.parametros[0], r.parametros[1]
        total = 0
        for _d, _w, ivs in _por_dia_semana(atribs, inst.nr_dias, inst.nr_semanas):
            total += sum(1 for ini, fim in _blocos(ivs, S) if fim - ini > M)
        return total

    raise ValueError(f"tipo de restrição não suportado: {r.tipo}")


def violacoes_workday_por_dia(r: Restricao, atribs: list[Alelo], inst: Instancia) -> int:
    """WorkDay contado por (dia, semana), e não por par de aulas.

    **Desvio deliberado da ITC 2019**, que trata WorkDay como binarizável (uma
    violação por par). Aqui cada (dia, semana) conta no máximo uma violação: a
    do dia cuja jornada — da primeira à última aula — excede S. Como a jornada
    do dia é o maior intervalo entre pares, o dia é violado exatamente quando
    tem pelo menos um par violado (salvo o caso degenerado de uma aula sozinha
    mais longa que S); o que muda é só que vários pares do mesmo dia deixam de
    somar várias violações.
    """
    S = r.parametros[0]
    total = 0
    for _d, _w, ivs in _por_dia_semana(atribs, inst.nr_dias, inst.nr_semanas):
        if max(f for _, f in ivs) - min(i for i, _ in ivs) > S:
            total += 1
    return total


def divide_por_semanas(tipo: str) -> bool:
    """Tipos cuja penalidade suave é dividida (divisão inteira) por nrWeeks."""
    return tipo in ("MaxDayLoad", "MaxBreaks", "MaxBlock")
