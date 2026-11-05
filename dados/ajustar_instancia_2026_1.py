#!/usr/bin/env python3
"""Gera a instância 2026/1 a partir do levantamento, com preferência de turno e pesos ajustados.

O script que gerou `2026_1/levantamento_2026_1.xml`, o registro do levantamento
da grade do semestre, não está no repositório. Em vez de editar o XML à mão, as
mudanças do modelo são aplicadas por este script, que lê o levantamento e grava
`2026_1/instancia_2026_1.xml`. Assim o levantamento fica intacto, cada mudança
fica registrada em código e a instância pode ser regerada a qualquer momento:

    python3 ajustar_instancia_2026_1.py

Mudanças:

* **Preferência de horário.** As turmas iniciais, do 1º ao 5º período (EC1 a
  EC5), preferem a manhã, e as demais (EC7 a EC10) preferem a tarde. A turma é
  o prefixo do id da classe (`EC3::...` → `EC3`). Toda opção `<time>` fora do
  turno preferido recebe `penalty=PENALIDADE_FORA_DO_TURNO`, de modo que a aula
  pode ficar fora do turno, mas a um custo.
* **Pesos de `<optimization>`.** `time` e `room` passam ao padrão das
  instituições da ITC 2019 (Müller, Rudová e Müllerová, 2025, Tabela 5): `room=1`,
  como em todas elas, e `time=3`, a mediana. O levantamento tem `time=1` e `room=2`,
  que invertem a relação da ITC, em que o horário pesa ao menos o mesmo que a
  sala. `distribution` e `student` não mudam.
* **Restrições suaves.** Nada é alterado: `MaxDayLoad`, `MaxBreaks` e
  `WorkDay` ficam como declarados no levantamento, onde `MaxBreaks` tem
  penalidade zero.
* **Encontros geminados.** Nada é alterado: a geminação já é garantida
  pelo domínio, porque as opções `<time>` das aulas são blocos de dois horários.
  O script apenas lista as aulas cujas opções não são blocos, para que a
  exceção fique visível a cada regeneração.

A edição é feita linha a linha, e não com ElementTree, para preservar o DOCTYPE
e os comentários explicativos do levantamento.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
LEVANTAMENTO = AQUI / "2026_1" / "levantamento_2026_1.xml"
SAIDA = AQUI / "2026_1" / "instancia_2026_1.xml"

# nome do problema na instância gerada (o levantamento tem nome próprio)
NOME_INSTANCIA = "cefetmg-timoteo-ec-2026-1"

# pesos de <optimization> no padrão da ITC 2019: room=1 em todas as
# instituições e time=3, a mediana
PESO_TEMPO, PESO_SALA = 3, 1

# uma aula fora do turno preferido custa 6 × peso `time` (3) = 18 em F
PENALIDADE_FORA_DO_TURNO = 6

# turmas até este período preferem a manhã; as seguintes, a tarde
ULTIMO_PERIODO_MANHA = 5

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


def turnos_preferidos(linhas: list[str]) -> dict[str, str]:
    """Turno preferido de cada turma: manhã até o 5º período, tarde depois."""
    preferido = {}
    for linha in linhas:
        m = RE_CLASSE.search(linha)
        if m:
            c = coorte(m.group(1))
            preferido[c] = "manhã" if int(c[2:]) <= ULTIMO_PERIODO_MANHA else "tarde"
    return preferido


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
        "  Gerada por dados/ajustar_instancia_2026_1.py a partir de levantamento_2026_1.xml.",
        "  Não edite à mão: altere o script e regenere.",
        f"  Pesos de <optimization>: time=\"{PESO_TEMPO}\" e room=\"{PESO_SALA}\", padrão da ITC 2019.",
        f"  Preferência de horário: penalty=\"{PENALIDADE_FORA_DO_TURNO}\" nas opções <time> fora do turno",
        f"  preferido da turma ({turnos}).",
        "  Restrições de distribuição: iguais às do levantamento.",
        "-->",
    ]


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--entrada", type=Path, default=LEVANTAMENTO)
    p.add_argument("--saida", type=Path, default=SAIDA)
    a = p.parse_args(argv)

    linhas = a.entrada.read_text(encoding="utf-8").splitlines()
    preferido = turnos_preferidos(linhas)
    novas, n_pen = ajustar(linhas, preferido)

    # nome do problema e cabeçalho identificam a instância gerada
    for i, linha in enumerate(novas):
        if RE_PROBLEMA.search(linha):
            novas[i] = RE_PROBLEMA.sub(lambda m: m.group(1) + NOME_INSTANCIA + m.group(3), linha)
            novas[i:i] = cabecalho(preferido)
            break

    a.saida.write_text("\n".join(novas) + "\n", encoding="utf-8")

    print(f"turno preferido por turma: {preferido}", file=sys.stderr)
    print(f"opções <time> penalizadas: {n_pen}", file=sys.stderr)
    print(f"aulas não geminadas (opções menores que um bloco): {aulas_nao_geminadas(linhas)}", file=sys.stderr)
    print(f"gravado em {a.saida}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
