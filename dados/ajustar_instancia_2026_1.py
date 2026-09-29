#!/usr/bin/env python3
"""Deriva a instância 2026/1 v2 a partir da original, com as decisões de `notas.md`.

O script que gerou `2026_1/instancia_2026_1.xml` não está no repositório. Em vez
de editar o XML à mão, as mudanças do modelo são aplicadas por este script, que
lê a instância original e grava uma nova. Assim a original fica intacta, cada
mudança fica registrada em código e a v2 pode ser regerada a qualquer momento:

    python3 ajustar_instancia_2026_1.py

Mudanças (os números remetem a `notas.md`):

* **Item 4, preferência de horário.** Cada coorte (prefixo do id da classe,
  `EC3::...` → `EC3`) prefere o turno em que a maioria das suas aulas está na
  alocação original, marcada no XML pelo comentário "alocação original". Toda
  opção `<time>` fora desse turno recebe `penalty=PENALIDADE_FORA_DO_TURNO`. O
  turno preferido é derivado dos dados, e não digitado, para que nenhuma coorte
  dependa de ajuste manual.
* **Item 1, pesos de `<optimization>`.** `time` e `room` passam ao padrão das
  instituições da ITC 2019 (Müller, Rudová e Müllerová, 2024, Tabela 5): `room=1`,
  como em todas elas, e `time=3`, a mediana. A original tem `time=1` e `room=2`,
  que invertem a relação da ITC, em que o horário pesa ao menos o mesmo que a
  sala. `distribution` e `student` não mudam (ver `FUNDAMENTACAO.md` §5.5).
* **Item 2, restrições suaves.** Nada é alterado: `MaxDayLoad`, `MaxBreaks` e
  `WorkDay` ficam como declarados na instância original. `MaxBreaks` é o único
  critério que penaliza lacunas (ver `FUNDAMENTACAO.md` §5.1 e §5.4).
* **Item 3, encontros geminados.** Nada é alterado: a geminação já é garantida
  pelo domínio, porque as opções `<time>` das aulas são blocos de dois horários.
  O script apenas lista as aulas cujas opções não são blocos, para que a
  exceção fique visível a cada regeneração.

A edição é feita linha a linha, e não com ElementTree, para preservar o DOCTYPE
e os comentários explicativos da instância original.
"""

from __future__ import annotations

import argparse
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

AQUI = Path(__file__).resolve().parent
ORIGINAL = AQUI / "2026_1" / "instancia_2026_1.xml"
SAIDA = AQUI / "2026_1" / "instancia_2026_1_v2.xml"

# pesos de <optimization> no padrão da ITC 2019: room=1 em todas as
# instituições e time=3, a mediana
PESO_TEMPO, PESO_SALA = 3, 1

# uma aula fora do turno preferido custa 6 × peso `time` (3) = 18 em F
PENALIDADE_FORA_DO_TURNO = 6

# fronteiras dos turnos em slots de 5 min contados da meia-noite: T1 começa no
# slot 156 (13:00) e N1 no 219 (18:15)
INICIO_TARDE, INICIO_NOITE = 156, 219

# blocos de dois horários têm 19 slots ou mais (N1-N2 = 19, M2-M3 = 23)
MIN_BLOCO = 19

RE_CLASSE = re.compile(r'<class id="([^"]+)"[^/]*limit=')
RE_TEMPO = re.compile(r'<time days="\d+" start="(\d+)" length="(\d+)"[^>]*penalty="(\d+)"')
RE_PROBLEMA = re.compile(r'(<problem name=")([^"]+)(")')
RE_OTIMIZACAO = re.compile(r'<optimization time="\d+" room="\d+"')


def turno(inicio: int) -> str:
    if inicio < INICIO_TARDE:
        return "manhã"
    if inicio < INICIO_NOITE:
        return "tarde"
    return "noite"


def coorte(id_classe: str) -> str:
    return id_classe.split("::")[0]


def turnos_de_origem(linhas: list[str]) -> dict[str, str]:
    """Turno em que está a maioria das aulas de cada coorte na alocação original."""
    contagem: dict[str, Counter] = defaultdict(Counter)
    classe = None
    for linha in linhas:
        m = RE_CLASSE.search(linha)
        if m:
            classe = m.group(1)
            continue
        m = RE_TEMPO.search(linha)
        if m and classe and "alocação original" in linha:
            contagem[coorte(classe)][turno(int(m.group(1)))] += 1
    return {c: n.most_common(1)[0][0] for c, n in contagem.items()}


def aulas_nao_geminadas(linhas: list[str]) -> list[str]:
    """Classes com alguma opção de tempo menor que um bloco de dois horários."""
    saida, classe = [], None
    for linha in linhas:
        m = RE_CLASSE.search(linha)
        if m:
            classe = m.group(1)
            continue
        m = RE_TEMPO.search(linha)
        if m and classe and int(m.group(2)) < MIN_BLOCO and classe not in saida:
            saida.append(classe)
    return saida


def ajustar(linhas: list[str], preferido: dict[str, str]):
    saida: list[str] = []
    classe = None
    n_penalizadas = 0
    for linha in linhas:
        m = RE_CLASSE.search(linha)
        if m:
            classe = m.group(1)
        elif "<distributions>" in linha:
            classe = None
        elif RE_OTIMIZACAO.search(linha):
            linha = RE_OTIMIZACAO.sub(
                f'<optimization time="{PESO_TEMPO}" room="{PESO_SALA}"', linha, count=1
            )

        m = RE_TEMPO.search(linha)
        if m and classe:
            if m.group(3) != "0":
                raise ValueError(f"penalidade de tempo inesperada em {classe}: {linha.strip()}")
            if turno(int(m.group(1))) != preferido[coorte(classe)]:
                linha = linha.replace('penalty="0"', f'penalty="{PENALIDADE_FORA_DO_TURNO}"', 1)
                n_penalizadas += 1
        saida.append(linha)
    return saida, n_penalizadas


def cabecalho(preferido: dict[str, str]) -> list[str]:
    turnos = ", ".join(f"{c} {t}" for c, t in sorted(preferido.items(), key=lambda x: int(x[0][2:])))
    return [
        "<!--",
        "  Gerada por dados/ajustar_instancia_2026_1.py a partir de instancia_2026_1.xml.",
        "  Não edite à mão: altere o script e regenere.",
        f"  Pesos de <optimization>: time=\"{PESO_TEMPO}\" e room=\"{PESO_SALA}\", padrão da ITC 2019.",
        f"  Preferência de horário: penalty=\"{PENALIDADE_FORA_DO_TURNO}\" nas opções <time> fora do turno",
        f"  de origem da coorte ({turnos}).",
        "  Restrições de distribuição: iguais às da instância original.",
        "-->",
    ]


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--entrada", type=Path, default=ORIGINAL)
    p.add_argument("--saida", type=Path, default=SAIDA)
    a = p.parse_args(argv)

    linhas = a.entrada.read_text(encoding="utf-8").splitlines()
    preferido = turnos_de_origem(linhas)
    novas, n_pen = ajustar(linhas, preferido)

    # nome do problema e cabeçalho identificam a variante
    for i, linha in enumerate(novas):
        if RE_PROBLEMA.search(linha):
            novas[i] = RE_PROBLEMA.sub(lambda m: m.group(1) + m.group(2) + "-v2" + m.group(3), linha)
            novas[i:i] = cabecalho(preferido)
            break

    a.saida.write_text("\n".join(novas) + "\n", encoding="utf-8")

    print(f"turno de origem por coorte: {preferido}", file=sys.stderr)
    print(f"opções <time> penalizadas: {n_pen}", file=sys.stderr)
    print(f"aulas não geminadas (opções menores que um bloco): {aulas_nao_geminadas(linhas)}", file=sys.stderr)
    print(f"gravado em {a.saida}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
