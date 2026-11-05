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
* **Disciplinas optativas.** Pela matriz curricular de 2023 (Projeto Pedagógico
  do Curso de Engenharia de Computação, Quadro 13), parte das disciplinas
  ofertadas a uma turma é optativa: nem todo aluno da turma as cursa. Os
  encontros delas continuam na restrição `NotOverlap` forte da turma, porque a
  comissão não as deixa chocar com as obrigatórias, mas saem das restrições de
  carga diária (`MaxDayLoad`), de jornada (`WorkDay`) e de intervalos
  (`MaxBreaks`) da turma, que descrevem a rotina de quem cursa as obrigatórias,
  e não recebem a penalidade de turno: a comissão as põe fora do turno da
  turma justamente para não chocarem com as obrigatórias.
  As optativas de cada turma estão em `OPTATIVAS`: TE. Prog. C (EC4),
  Inglês II e Tec. Prog. (EC5), DM (EC7) e TEES. DBF (EC8).
* **Demais restrições suaves.** Limites e penalidades de `MaxDayLoad`,
  `MaxBreaks` e `WorkDay` ficam como declarados no levantamento, onde
  `MaxBreaks` tem penalidade zero.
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

# disciplinas optativas ofertadas a cada turma: as que não estão entre as
# obrigatórias do período na matriz curricular (Projeto Pedagógico do Curso,
# Quadro 13). No 5º período, por exemplo, as obrigatórias são SO, Lab. SO, MNC,
# CLP, AEDII, FE, EF-EOFM, DS e ESI; DM é Desenvolvimento Mobile, optativa do 7º;
# TE. Prog. C e TEES. DBF são tópicos especiais
OPTATIVAS = {
    "EC4": ("TE. Prog. C",),
    "EC5": ("Inglês II", "Tec. Prog."),
    "EC7": ("DM",),
    "EC8": ("TEES. DBF",),
}

# restrições da turma que descrevem a rotina de quem cursa as obrigatórias
RESTRICOES_DE_CARGA = ("MaxDayLoad", "WorkDay", "MaxBreaks")

RE_CLASSE = re.compile(r'<class id="([^"]+)"[^/]*limit=')
RE_TEMPO = re.compile(r'<time days="\d+" start="(\d+)" length="(\d+)"[^>]*penalty="(\d+)"')
RE_PROBLEMA = re.compile(r'(<problem name=")([^"]+)(")')
RE_OTIMIZACAO = re.compile(r'<optimization time="\d+" room="\d+"')
RE_DISTRIBUICAO = re.compile(r'<distribution type="([A-Za-z]+)[^"]*"[^>]*>\s*<!-- coorte: (EC\d+)')
RE_REF_CLASSE = re.compile(r'<class id="([^"]+)"\s*/>')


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
            optativa = disciplina(classe) in OPTATIVAS.get(coorte(classe), ())
            if not optativa and turno(int(m.group(1))) != preferido[coorte(classe)]:
                linha = linha.replace('penalty="0"', f'penalty="{PENALIDADE_FORA_DO_TURNO}"', 1)
                n_penalizadas += 1
        saida.append(linha)
    return saida, n_penalizadas


def disciplina(id_classe: str) -> str:
    """`EC5::Tec. Prog.|U|1` → `Tec. Prog.`."""
    return id_classe.split("::", 1)[1].split("|", 1)[0]


def separar_optativas(linhas: list[str]) -> tuple[list[str], int]:
    """Tira os encontros de optativas das restrições de carga, jornada e intervalos da turma.

    A restrição `NotOverlap` da turma não muda: o choque entre optativa e
    obrigatória continua proibido. Falha se alguma optativa de `OPTATIVAS` não
    for encontrada, para que um nome errado não passe em silêncio.
    """
    saida: list[str] = []
    turma = None  # turma da restrição de carga aberta, se houver
    removidas = 0
    encontradas: set[tuple[str, str]] = set()
    for linha in linhas:
        m = RE_DISTRIBUICAO.search(linha)
        if m:
            turma = m.group(2) if m.group(1) in RESTRICOES_DE_CARGA else None
        elif "</distribution>" in linha:
            turma = None
        elif turma in OPTATIVAS:
            r = RE_REF_CLASSE.search(linha)
            if r and disciplina(r.group(1)) in OPTATIVAS[turma]:
                encontradas.add((turma, disciplina(r.group(1))))
                removidas += 1
                continue
        saida.append(linha)
    faltando = {(t, d) for t, ds in OPTATIVAS.items() for d in ds} - encontradas
    if faltando:
        raise ValueError(f"optativas não encontradas nas restrições da turma: {sorted(faltando)}")
    return saida, removidas


def cabecalho(preferido: dict[str, str]) -> list[str]:
    turnos = ", ".join(f"{c} {t}" for c, t in sorted(preferido.items(), key=lambda x: int(x[0][2:])))
    optativas = ", ".join(f"{t} {d}" for t, ds in OPTATIVAS.items() for d in ds)
    return [
        "<!--",
        "  Gerada por dados/ajustar_instancia_2026_1.py a partir de levantamento_2026_1.xml.",
        "  Não edite à mão: altere o script e regenere.",
        f"  Pesos de <optimization>: time=\"{PESO_TEMPO}\" e room=\"{PESO_SALA}\", padrão da ITC 2019.",
        f"  Preferência de horário: penalty=\"{PENALIDADE_FORA_DO_TURNO}\" nas opções <time> fora do turno",
        f"  preferido da turma ({turnos}).",
        f"  Optativas ({optativas}): sem preferência de turno e fora de {', '.join(RESTRICOES_DE_CARGA)} da turma.",
        "  Demais restrições de distribuição: iguais às do levantamento.",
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
    novas, n_opt = separar_optativas(novas)

    # nome do problema e cabeçalho identificam a instância gerada
    for i, linha in enumerate(novas):
        if RE_PROBLEMA.search(linha):
            novas[i] = RE_PROBLEMA.sub(lambda m: m.group(1) + NOME_INSTANCIA + m.group(3), linha)
            novas[i:i] = cabecalho(preferido)
            break

    a.saida.write_text("\n".join(novas) + "\n", encoding="utf-8")

    print(f"turno preferido por turma: {preferido}", file=sys.stderr)
    print(f"opções <time> penalizadas: {n_pen}", file=sys.stderr)
    print(f"encontros de optativas tirados de {RESTRICOES_DE_CARGA}: {n_opt}", file=sys.stderr)
    print(f"aulas não geminadas (opções menores que um bloco): {aulas_nao_geminadas(linhas)}", file=sys.stderr)
    print(f"gravado em {a.saida}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
