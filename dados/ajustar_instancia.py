#!/usr/bin/env python3
"""Gera a instância de um semestre a partir do levantamento e do arquivo de regras.

    python3 ajustar_instancia.py                       # semestre 2026/1
    python3 ajustar_instancia.py --levantamento 2026_2/levantamento_2026_2.xml \
        --regras 2026_2/regras_2026_2.json --saida 2026_2/instancia_2026_2.xml

O levantamento (`<semestre>/levantamento_<semestre>.xml`) registra o que vem da
grade publicada: encontros, opções de horário e de sala, indisponibilidades,
professores (por código) e turmas. O arquivo de regras
(`<semestre>/regras_<semestre>.json`) registra os parâmetros das restrições
que não vêm da grade. Este script não contém nenhum dado do curso: lê os dois
arquivos e grava a instância, que é a entrada única do avaliador e do AG. Um novo
semestre exige um novo levantamento e um novo arquivo de regras, e não uma
mudança de código.

Regras aplicadas (chaves do JSON):

* **`pesos`.** Pesos `time` e `room` de `<optimization>`. `distribution` e
  `student` ficam como no levantamento.
* **`turno`.** O turno designado das turmas até o período `ultimo_periodo_manha` é
  a manhã, e o das demais, a tarde. A turma é o prefixo do id da classe
  (`EC3::...` → `EC3`). Toda opção `<time>` fora do turno designado recebe
  `penalty=penalidade_fora_do_turno`, exceto as de optativas. Os limites dos
  turnos vêm de `malha`.
* **`optativas`.** Disciplinas optativas de cada turma. Os encontros delas
  continuam na restrição `NotOverlap` forte da turma, mas saem das restrições
  listadas em `restricoes_de_carga` e não recebem a penalidade de turno.
* **`janelas`.** Tipo e penalidade das restrições `MaxBreaks` das turmas, que
  substituem as do levantamento.
* **`choques_entre_agrupamentos`.** Turmas com dois agrupamentos de subturmas
  (por exemplo, EC3: G1/G2 e T1/T2/T3). Para cada par formado por uma subturma
  de cada agrupamento, uma `NotOverlap` forte reúne só os encontros específicos
  das duas subturmas (ids com `|<subturma>|`); os encontros comuns já estão na
  `NotOverlap` de cada coorte. Nenhuma coorte nova é criada.
* **Encontros geminados.** Nada é alterado: a geminação já é garantida pelo
  domínio. O script apenas lista as aulas com opções menores que
  `malha.min_bloco`, para que a exceção fique visível a cada regeneração.

A edição é feita linha a linha, e não com ElementTree, para preservar o DOCTYPE
e os comentários explicativos do levantamento.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
LEVANTAMENTO = AQUI / "2026_1" / "levantamento_2026_1.xml"
REGRAS = AQUI / "2026_1" / "regras_2026_1.json"
SAIDA = AQUI / "2026_1" / "instancia_2026_1.xml"

RE_CLASSE = re.compile(r'<class id="([^"]+)"[^/]*limit=')
RE_TEMPO = re.compile(r'<time days="\d+" start="(\d+)" length="(\d+)"[^>]*penalty="(\d+)"')
RE_PROBLEMA = re.compile(r'(<problem name=")([^"]+)(")')
RE_OTIMIZACAO = re.compile(r'<optimization time="\d+" room="\d+"')
RE_DISTRIBUICAO = re.compile(r'<distribution type="([A-Za-z]+)[^"]*"[^>]*>\s*<!-- coorte: (EC\d+)')
RE_REF_CLASSE = re.compile(r'<class id="([^"]+)"\s*/>')
RE_MAXBREAKS = re.compile(r'<distribution type="MaxBreaks\(\d+,\d+\)" penalty="\d+">')
RE_COMENTARIO_MAXBREAKS = re.compile(r"^(\s*)MaxBreaks\(\d+,\d+\): penalidade 0\.")


def ler_regras(caminho: Path) -> dict:
    regras = json.loads(caminho.read_text(encoding="utf-8"))
    regras["optativas"] = {k: tuple(v) for k, v in regras["optativas"].items() if not k.startswith("_")}
    return regras


def turno(inicio: int, malha: dict) -> str:
    if inicio < malha["inicio_tarde"]:
        return "manhã"
    if inicio < malha["inicio_noite"]:
        return "tarde"
    return "noite"


def coorte(id_classe: str) -> str:
    return id_classe.split("::")[0]


def disciplina(id_classe: str) -> str:
    """`EC5::Tec. Prog.|U|1` → `Tec. Prog.`."""
    return id_classe.split("::", 1)[1].split("|", 1)[0]


def turnos_preferidos(linhas: list[str], regras: dict) -> dict[str, str]:
    """Turno designado de cada turma: manhã até `ultimo_periodo_manha`, tarde depois."""
    ultimo = regras["turno"]["ultimo_periodo_manha"]
    preferido = {}
    for linha in linhas:
        m = RE_CLASSE.search(linha)
        if m:
            c = coorte(m.group(1))
            preferido[c] = "manhã" if int(c[2:]) <= ultimo else "tarde"
    return preferido


def aulas_nao_geminadas(linhas: list[str], regras: dict) -> list[str]:
    """Classes com alguma opção de tempo menor que um bloco de dois horários."""
    saida, classe = [], None
    for linha in linhas:
        m = RE_CLASSE.search(linha)
        if m:
            classe = m.group(1)
            continue
        m = RE_TEMPO.search(linha)
        if m and classe and int(m.group(2)) < regras["malha"]["min_bloco"] and classe not in saida:
            saida.append(classe)
    return saida


def ajustar(linhas: list[str], preferido: dict[str, str], regras: dict):
    """Pesos de <optimization> e penalidade de turno nas opções <time>."""
    pesos, penal = regras["pesos"], regras["turno"]["penalidade_fora_do_turno"]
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
                f'<optimization time="{pesos["time"]}" room="{pesos["room"]}"', linha, count=1
            )

        m = RE_TEMPO.search(linha)
        if m and classe:
            if m.group(3) != "0":
                raise ValueError(f"penalidade de tempo inesperada em {classe}: {linha.strip()}")
            optativa = disciplina(classe) in regras["optativas"].get(coorte(classe), ())
            if not optativa and turno(int(m.group(1)), regras["malha"]) != preferido[coorte(classe)]:
                linha = linha.replace('penalty="0"', f'penalty="{penal}"', 1)
                n_penalizadas += 1
        saida.append(linha)
    return saida, n_penalizadas


def separar_optativas(linhas: list[str], regras: dict) -> tuple[list[str], int]:
    """Tira os encontros de optativas das restrições de carga, jornada e intervalos da turma.

    A restrição `NotOverlap` da turma não muda: o choque entre optativa e
    obrigatória continua proibido. Falha se alguma optativa não for encontrada,
    para que um nome errado não passe em silêncio.
    """
    optativas, de_carga = regras["optativas"], tuple(regras["restricoes_de_carga"])
    saida: list[str] = []
    turma = None  # turma da restrição de carga aberta, se houver
    removidas = 0
    encontradas: set[tuple[str, str]] = set()
    for linha in linhas:
        m = RE_DISTRIBUICAO.search(linha)
        if m:
            turma = m.group(2) if m.group(1) in de_carga else None
        elif "</distribution>" in linha:
            turma = None
        elif turma in optativas:
            r = RE_REF_CLASSE.search(linha)
            if r and disciplina(r.group(1)) in optativas[turma]:
                encontradas.add((turma, disciplina(r.group(1))))
                removidas += 1
                continue
        saida.append(linha)
    faltando = {(t, d) for t, ds in optativas.items() for d in ds} - encontradas
    if faltando:
        raise ValueError(f"optativas não encontradas nas restrições da turma: {sorted(faltando)}")
    return saida, removidas


def ajustar_janelas(linhas: list[str], regras: dict) -> tuple[list[str], int]:
    """Troca tipo e penalidade das restrições MaxBreaks pelos de `janelas`."""
    j = regras["janelas"]
    novo = f'<distribution type="{j["tipo"]}" penalty="{j["penalidade"]}">'
    saida, n = [], 0
    for linha in linhas:
        if RE_MAXBREAKS.search(linha):
            linha = RE_MAXBREAKS.sub(novo, linha, count=1)
            n += 1
        else:
            m = RE_COMENTARIO_MAXBREAKS.match(linha)
            if m:
                # comentário do levantamento sobre a MaxBreaks original: a linha
                # seguinte o continua e também é substituída
                saida.append(
                    f"{m.group(1)}{j['tipo']}: penalidade {j['penalidade']} por janela de uma"
                    " hora ou mais"
                )
                saida.append(f"{m.group(1)}  entre aulas do mesmo dia (definida em regras_*.json).")
                continue
            if saida and saida[-1].endswith("(definida em regras_*.json).") and "nas soluções do AG" in linha:
                continue
        saida.append(linha)
    if n == 0:
        raise ValueError("nenhuma restrição MaxBreaks encontrada no levantamento")
    return saida, n


def relacionar_agrupamentos(linhas: list[str], regras: dict) -> tuple[list[str], int]:
    """NotOverlap forte entre os encontros específicos de subturmas de agrupamentos diferentes."""
    agrupamentos = {
        k: v for k, v in regras.get("choques_entre_agrupamentos", {}).items() if not k.startswith("_")
    }
    ids = [m.group(1) for linha in linhas if (m := RE_CLASSE.search(linha))]
    novas: list[str] = []
    for turma, (agr_a, agr_b) in agrupamentos.items():
        for a in agr_a:
            for b in agr_b:
                enc = [i for i in ids if coorte(i) == turma and (f"|{a}|" in i or f"|{b}|" in i)]
                if not any(f"|{a}|" in i for i in enc) or not any(f"|{b}|" in i for i in enc):
                    raise ValueError(f"subturma sem encontros específicos: {turma} {a} × {b}")
                novas.append(f'    <distribution type="NotOverlap" required="true">   <!-- agrupamentos: {turma} {a} × {b} -->')
                novas += [f'      <class id="{i}"/>' for i in enc]
                novas.append("    </distribution>")
    if not novas:
        return linhas, 0
    fim = max(k for k, linha in enumerate(linhas) if "</distributions>" in linha)
    bloco = ["    <!-- rígidas: subturmas de agrupamentos diferentes da mesma turma (regras_*.json) -->"] + novas
    return linhas[:fim] + bloco + linhas[fim:], sum(1 for x in novas if "<distribution " in x)


def cabecalho(preferido: dict[str, str], regras: dict, nome_regras: str, nome_lev: str) -> list[str]:
    turnos = ", ".join(f"{c} {t}" for c, t in sorted(preferido.items(), key=lambda x: int(x[0][2:])))
    optativas = ", ".join(f"{t} {d}" for t, ds in regras["optativas"].items() for d in ds)
    pesos, j = regras["pesos"], regras["janelas"]
    return [
        "<!--",
        f"  Gerada por dados/ajustar_instancia.py a partir de {nome_lev} e {nome_regras}.",
        "  Não edite à mão: altere o levantamento ou as regras e regenere.",
        f"  Pesos de <optimization>: time=\"{pesos['time']}\" e room=\"{pesos['room']}\".",
        f"  Critério de turno: penalty=\"{regras['turno']['penalidade_fora_do_turno']}\" nas opções <time> fora do turno",
        f"  designado da turma ({turnos}).",
        f"  Optativas ({optativas}): sem penalidade de turno e fora de {', '.join(regras['restricoes_de_carga'])} da turma.",
        f"  Janelas: {j['tipo']} com penalty=\"{j['penalidade']}\" em cada turma ou subturma.",
        "  Subturmas de agrupamentos diferentes: NotOverlap forte entre os encontros específicos de cada par.",
        "  Demais restrições de distribuição: iguais às do levantamento.",
        "-->",
    ]


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--levantamento", type=Path, default=LEVANTAMENTO)
    p.add_argument("--regras", type=Path, default=REGRAS)
    p.add_argument("--saida", type=Path, default=SAIDA)
    a = p.parse_args(argv)

    regras = ler_regras(a.regras)
    linhas = a.levantamento.read_text(encoding="utf-8").splitlines()
    preferido = turnos_preferidos(linhas, regras)
    novas, n_pen = ajustar(linhas, preferido, regras)
    novas, n_opt = separar_optativas(novas, regras)
    novas, n_jan = ajustar_janelas(novas, regras)
    novas, n_agr = relacionar_agrupamentos(novas, regras)

    # nome do problema e cabeçalho identificam a instância gerada
    for i, linha in enumerate(novas):
        if RE_PROBLEMA.search(linha):
            novas[i] = RE_PROBLEMA.sub(lambda m: m.group(1) + regras["nome_instancia"] + m.group(3), linha)
            novas[i:i] = cabecalho(preferido, regras, a.regras.name, a.levantamento.name)
            break

    a.saida.write_text("\n".join(novas) + "\n", encoding="utf-8")

    print(f"turno designado por turma: {preferido}", file=sys.stderr)
    print(f"opções <time> penalizadas: {n_pen}", file=sys.stderr)
    print(f"encontros de optativas tirados de {regras['restricoes_de_carga']}: {n_opt}", file=sys.stderr)
    print(f"restrições de janelas ({regras['janelas']['tipo']}): {n_jan}", file=sys.stderr)
    print(f"restrições entre subturmas de agrupamentos diferentes: {n_agr}", file=sys.stderr)
    print(f"aulas não geminadas (opções menores que um bloco): {aulas_nao_geminadas(linhas, regras)}", file=sys.stderr)
    print(f"gravado em {a.saida}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
