#!/usr/bin/env python3
"""Comparação visual, lado a lado, da grade oficial com uma grade gerada.

Para cada turma, grava uma figura TikZ com a semana da grade oficial (a
alocação original registrada na instância) à esquerda e a de uma solução à
direita, na codificação da figura de EC5 da monografia:

* encontros de disciplinas obrigatórias em azul e de optativas em laranja,
  tracejados;
* asterisco no encontro fora da sala da grade oficial (sala de penalidade
  diferente de zero);
* faixa cinza no turno designado da turma (`regras_*.json`);
* encontros simultâneos de subturmas diferentes lado a lado, em faixas, com a
  subturma indicada por S1, S2 ou S3, como no texto (G1/G2, T1/T2/T3 e
  Grupo 1/Grupo 2 na instância).

Imprime também, por turma e no total, os encontros obrigatórios fora do turno
designado, os encontros fora da sala da grade oficial e as janelas
(`MaxBreaks`) das duas grades, que devem bater com os números da monografia.

    python comparar_grades.py ../dados/2026_1/instancia_2026_1.xml \\
        ../resultados/instancia_2026_1_versao_1/solucao.xml \\
        --rotulo "Semente 1004" -o comparacao_figuras.tex
"""

from __future__ import annotations

import argparse
import json
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

from ag_tupc.dominios import Alelo
from ag_tupc.leitor import ler_instancia
from ag_tupc.modelo import Instancia, bits_para_mascara
from ag_tupc.original import extrair_alocacao_original
from ag_tupc.restricoes import violacoes

REGRAS_PADRAO = Path(__file__).resolve().parent.parent / "dados" / "2026_1" / "regras_2026_1.json"
DIAS = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"]

# geometria (cm): dois painéis lado a lado cabem nos 16 cm da mancha
LARGURA_PAINEL = 7.0
INTERVALO_PAINEIS = 0.95
CM_POR_SLOT = 0.04
MARGEM = 0.03


@dataclass
class Encontro:
    aula: str
    disciplina: str
    subturma: str  # "" para encontro da turma inteira
    optativa: bool
    dia: int
    inicio: int
    fim: int
    fora_do_turno: bool
    fora_da_sala: bool


def turma_de(aula: str) -> str:
    return aula.split("::", 1)[0]


def nome_subturma(grupo: str) -> str:
    """G1/T1/Grupo 1 -> S1; U (turma inteira) -> ''."""
    if grupo in ("U", ""):
        return ""
    m = re.search(r"(\d+)$", grupo)
    return f"S{m.group(1)}" if m else grupo


def alelos_da_solucao(caminho: str, inst: Instancia) -> list[Alelo]:
    """Atribuição da solução na ordem de `inst.ordem_aulas`, com as penalidades."""
    raiz = ET.parse(caminho).getroot()
    por_aula: dict[str, Alelo] = {}
    for el in raiz.findall("class"):
        aid = el.get("id", "")
        aula = inst.aulas[aid]
        dias = bits_para_mascara(el.get("days", ""))
        inicio = int(el.get("start", "0"))
        semanas = bits_para_mascara(el.get("weeks", ""))
        tempo = next(
            (t for t in aula.tempos if (t.dias, t.inicio, t.semanas) == (dias, inicio, semanas)),
            None,
        )
        if tempo is None:
            raise ValueError(f"horário de {aid} fora das opções da aula")
        sala = el.get("room", "")
        penal_sala = next((o.penalidade for o in aula.salas if o.sala == sala), 0)
        por_aula[aid] = Alelo(
            tempo=tempo, sala=sala, penal_tempo=tempo.penalidade, penal_sala=penal_sala
        )
    faltando = [aid for aid in inst.ordem_aulas if aid not in por_aula]
    if faltando:
        raise ValueError(f"solução sem {len(faltando)} aulas: {faltando[:3]}...")
    return [por_aula[aid] for aid in inst.ordem_aulas]


def encontros(inst: Instancia, at: list[Alelo], regras: dict) -> list[Encontro]:
    optativas = {k: set(v) for k, v in regras["optativas"].items() if not k.startswith("_")}
    saida = []
    for aid, a in zip(inst.ordem_aulas, at):
        resto = aid.split("::", 1)[1].split("|")
        disciplina, grupo = resto[0], (resto[1] if len(resto) > 1 else "U")
        for dia in range(inst.nr_dias):
            if (a.tempo.dias >> dia) & 1:
                saida.append(
                    Encontro(
                        aula=aid,
                        disciplina=disciplina,
                        subturma=nome_subturma(grupo),
                        optativa=disciplina in optativas.get(turma_de(aid), set()),
                        dia=dia,
                        inicio=a.tempo.inicio,
                        fim=a.tempo.fim,
                        fora_do_turno=a.penal_tempo > 0,
                        fora_da_sala=a.penal_sala > 0,
                    )
                )
    return saida


def janelas_por_turma(inst: Instancia, at: list[Alelo]) -> dict[str, int]:
    """Violações de `MaxBreaks` (janelas), somadas por turma."""
    idx = {aid: i for i, aid in enumerate(inst.ordem_aulas)}
    saida: dict[str, int] = {}
    for r in inst.restricoes:
        if r.tipo != "MaxBreaks" or not r.aulas:
            continue
        v = violacoes(r, [at[idx[a]] for a in r.aulas], inst)
        t = turma_de(r.aulas[0])
        saida[t] = saida.get(t, 0) + v
    return saida


def faixas(itens: list[Encontro]) -> dict[int, tuple[int, int]]:
    """Faixa e número de faixas de cada encontro de um dia (por `id()`).

    Como em `grade.py`: só encontros que se cruzam repartem a largura do dia, e
    a repartição vale apenas dentro do próprio aglomerado.
    """
    ordem = sorted(itens, key=lambda e: (e.inicio, e.fim, e.subturma, e.disciplina))
    aglomerados: list[list[Encontro]] = []
    limite = -1
    for e in ordem:
        if not aglomerados or e.inicio >= limite:
            aglomerados.append([])
            limite = e.fim
        aglomerados[-1].append(e)
        limite = max(limite, e.fim)
    saida: dict[int, tuple[int, int]] = {}
    for grupo in aglomerados:
        pistas: list[list[Encontro]] = []
        for e in grupo:
            for p in pistas:
                if p[-1].fim <= e.inicio:
                    p.append(e)
                    break
            else:
                pistas.append([e])
        for k, p in enumerate(pistas):
            for e in p:
                saida[id(e)] = (k, len(pistas))
    return saida


def hhmm(slot: int) -> str:
    return f"{slot * 5 // 60:02d}:{slot * 5 % 60:02d}"


def _tex(s: str) -> str:
    for a, b in (("\\", r"\textbackslash{}"), ("&", r"\&"), ("%", r"\%"), ("#", r"\#"),
                 ("_", r"\_"), ("$", r"\$"), ("{", r"\{"), ("}", r"\}")):
        s = s.replace(a, b)
    return s


def _rotulo(e: Encontro) -> str:
    nome = _tex(e.disciplina) + (r"$^{*}$" if e.fora_da_sala else "")
    return nome + (f" {e.subturma}" if e.subturma else "")


def _painel(
    linhas: list[str],
    titulo: str,
    itens: list[Encontro],
    x0: float,
    n_dias: int,
    inicio: int,
    fim: int,
    turno: tuple[int, int],
) -> None:
    larg_dia = LARGURA_PAINEL / n_dias
    y = lambda s: -(s - inicio) * CM_POR_SLOT  # noqa: E731
    xd = lambda d: x0 + d * larg_dia  # noqa: E731

    linhas.append(
        rf"\fill[gray!10] ({xd(0):.3f}, {y(turno[0]):.3f}) rectangle "
        rf"({xd(n_dias):.3f}, {y(turno[1]):.3f});"
    )
    for s in sorted({inicio, 156, 219, fim}):
        if inicio <= s <= fim:
            linhas.append(rf"\draw[gray!60] ({xd(0):.3f}, {y(s):.3f}) -- ({xd(n_dias):.3f}, {y(s):.3f});")
            linhas.append(rf"\node[cmphora] at ({x0 - 0.05:.3f}, {y(s):.3f}) {{{hhmm(s)}}};")
    for d in range(n_dias + 1):
        linhas.append(rf"\draw[gray!35] ({xd(d):.3f}, {y(inicio):.3f}) -- ({xd(d):.3f}, {y(fim):.3f});")
    for d in range(n_dias):
        linhas.append(rf"\node[cmpdia] at ({xd(d) + larg_dia / 2:.3f}, 0.12) {{{DIAS[d]}}};")
    linhas.append(rf"\node[cmptitulo] at ({x0 + LARGURA_PAINEL / 2:.3f}, 0.42) {{{_tex(titulo)}}};")

    for d in range(n_dias):
        do_dia = [e for e in itens if e.dia == d]
        pos = faixas(do_dia)
        for e in do_dia:
            k, n = pos[id(e)]
            w = larg_dia / n
            xa, xb = xd(d) + k * w + MARGEM, xd(d) + (k + 1) * w - MARGEM
            ya, yb = y(e.inicio), y(e.fim)
            estilo = "cmpopt" if e.optativa else "cmpobrig"
            fonte = "cmprot" if n == 1 else ("cmprotb" if n == 2 else "cmprotc")
            linhas.append(rf"\draw[{estilo}] ({xa:.3f}, {ya:.3f}) rectangle ({xb:.3f}, {yb:.3f});")
            linhas.append(
                rf"\node[{fonte}, text width={max(xb - xa - 0.02, 0.2):.3f}cm] at "
                rf"({(xa + xb) / 2:.3f}, {(ya + yb) / 2:.3f}) {{{_rotulo(e)}}};"
            )


ESTILOS = r"""\tikzset{
  cmpobrig/.style={fill=blue!14, draw=blue!60!black},
  cmpopt/.style={fill=orange!22, draw=orange!70!black, dashed},
  cmprot/.style={font=\fontsize{5.5}{6.2}\selectfont, inner sep=0pt, align=center},
  cmprotb/.style={font=\fontsize{4.6}{5.2}\selectfont, inner sep=0pt, align=center},
  cmprotc/.style={font=\fontsize{4}{4.5}\selectfont, inner sep=0pt, align=center},
  cmphora/.style={font=\tiny, anchor=east},
  cmpdia/.style={font=\scriptsize, anchor=base},
  cmptitulo/.style={font=\footnotesize\bfseries, anchor=south},
}"""


def figura(
    turma: str,
    oficial: list[Encontro],
    gerada: list[Encontro],
    rotulo_gerada: str,
    turno: tuple[int, int],
    nr_dias: int,
    contagens: dict[str, tuple[int, int]],
) -> str:
    todos = oficial + gerada
    n_dias = max(5, max(e.dia for e in todos) + 1)
    n_dias = min(n_dias, nr_dias)
    fim = 271 if max(e.fim for e in todos) > 219 else 219
    inicio = 84
    linhas = [
        r"\begin{figure}[!htbp]",
        r"  \centering",
        rf"  \caption{{Semana de {turma} na grade oficial e na melhor grade gerada "
        rf"({rotulo_gerada.lower()}).}}",
        rf"  \label{{fig:comp-{turma.lower()}}}",
        r"  \begin{tikzpicture}",
    ]
    corpo: list[str] = []
    _painel(corpo, "Grade oficial", oficial, 0.0, n_dias, inicio, fim, turno)
    _painel(corpo, rotulo_gerada, gerada, LARGURA_PAINEL + INTERVALO_PAINEIS, n_dias, inicio, fim, turno)
    linhas += ["    " + c for c in corpo]
    t_of, t_ge = contagens["turno"]
    s_of, s_ge = contagens["sala"]
    j_of, j_ge = contagens["janelas"]
    linhas += [
        r"  \end{tikzpicture}",
        rf"  \legend{{Fonte: Elaborado pelo autor. Encontros obrigatórios fora do turno: "
        rf"{t_of} na grade oficial e {t_ge} na gerada; fora da sala da grade oficial: "
        rf"{s_of} e {s_ge}; janelas: {j_of} e {j_ge}.}}",
        r"\end{figure}",
        "",
    ]
    return "\n".join(linhas)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("instancia")
    p.add_argument("solucao", help="solução no formato <solution> da ITC 2019")
    p.add_argument("--regras", default=str(REGRAS_PADRAO), help="regras_*.json do semestre")
    p.add_argument("--rotulo", default="Grade gerada", help="título do painel da solução")
    p.add_argument("-o", "--saida", default="comparacao_figuras.tex")
    a = p.parse_args(argv)

    inst = ler_instancia(a.instancia)
    regras = json.loads(Path(a.regras).read_text(encoding="utf-8"))
    malha, ultimo = regras["malha"], regras["turno"]["ultimo_periodo_manha"]

    at_of = extrair_alocacao_original(a.instancia, inst)
    at_ge = alelos_da_solucao(a.solucao, inst)
    enc_of, enc_ge = encontros(inst, at_of, regras), encontros(inst, at_ge, regras)
    jan_of, jan_ge = janelas_por_turma(inst, at_of), janelas_por_turma(inst, at_ge)

    turmas = sorted({turma_de(aid) for aid in inst.ordem_aulas}, key=lambda t: int(t[2:]))
    partes = [
        "% Gerado por TCC-AG/python/comparar_grades.py; não editar à mão.",
        f"% instância: {Path(a.instancia).name}; solução: {Path(a.solucao).name} ({a.rotulo})",
        ESTILOS,
        "",
    ]
    total = {"turno": [0, 0], "sala": [0, 0], "janelas": [0, 0]}
    print(f"{'turma':<6} {'fora do turno':>15} {'fora da sala':>14} {'janelas':>9}")
    for t in turmas:
        of = [e for e in enc_of if turma_de(e.aula) == t]
        ge = [e for e in enc_ge if turma_de(e.aula) == t]
        contagens = {
            "turno": (sum(e.fora_do_turno for e in of), sum(e.fora_do_turno for e in ge)),
            "sala": (sum(e.fora_da_sala for e in of), sum(e.fora_da_sala for e in ge)),
            "janelas": (jan_of.get(t, 0), jan_ge.get(t, 0)),
        }
        for k, (x, y) in contagens.items():
            total[k][0] += x
            total[k][1] += y
        print(
            f"{t:<6} {contagens['turno'][0]:>7} {contagens['turno'][1]:>7} "
            f"{contagens['sala'][0]:>6} {contagens['sala'][1]:>7} "
            f"{contagens['janelas'][0]:>4} {contagens['janelas'][1]:>4}"
        )
        manha = int(t[2:]) <= ultimo
        turno = (84, malha["inicio_tarde"]) if manha else (malha["inicio_tarde"], malha["inicio_noite"])
        partes.append(figura(t, of, ge, a.rotulo, turno, inst.nr_dias, contagens))
    print(
        f"{'total':<6} {total['turno'][0]:>7} {total['turno'][1]:>7} "
        f"{total['sala'][0]:>6} {total['sala'][1]:>7} "
        f"{total['janelas'][0]:>4} {total['janelas'][1]:>4}"
    )
    Path(a.saida).write_text("\n".join(partes), encoding="utf-8")
    print(f"figuras gravadas em {a.saida}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
