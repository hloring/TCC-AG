#!/usr/bin/env python3
"""Gera uma instância ITC 2019 de teste com a malha de períodos do CEFET-MG.

Não é a instância do TCC — é um caso reduzido, com a mesma estrutura (períodos,
blocos de dois horários, salas comuns e laboratórios, coortes EC, docentes),
usado para validar leitor, avaliador e AG de ponta a ponta.

    python3 gerar_instancia_exemplo.py > instancia_exemplo.xml
"""

import random
import sys

NR_DIAS, NR_SEMANAS, SLOTS = 6, 1, 288

# blocos de dois períodos consecutivos: (rótulo, slot inicial, duração)
BLOCOS = [
    ("M1-M2", 84, 20), ("M3-M4", 107, 20), ("M5-M6", 130, 20),
    ("T1-T2", 156, 20), ("T3-T4", 179, 20), ("T5-T6", 199, 20),
    ("N1-N2", 219, 19), ("N3-N4", 241, 20),
]
MANHA = [0, 1, 2]
TARDE = [3, 4, 5]

SALAS_COMUNS = ["B37", "B39", "B34", "B09"]
LABS = ["B20", "B23", "B40", "B47"]

# (turma, disciplina, professor, precisa_lab, turno, n_encontros)
GRADE = [
    ("EC1", "CFVR", "Jozelmo", False, "M", 2),
    ("EC1", "FPI", "Pantuza", False, "M", 1),
    ("EC1", "LabFPI", "Pantuza", True, "M", 1),
    ("EC1", "IEC", "Viviane", False, "M", 1),
    ("EC1", "MC", "Viviane", False, "M", 1),
    ("EC3", "AOCI", "Bruno", False, "T", 2),
    ("EC3", "LabAOCI", "Bruno", True, "T", 1),
    ("EC3", "POO", "Luciano", False, "T", 1),
    ("EC3", "LabPOO", "Luciano", True, "T", 1),
    ("EC3", "FM", "Leonel", False, "T", 2),
    ("EC5", "AEDII", "Alessio", False, "M", 2),
    ("EC5", "SO", "Bruno", False, "M", 1),
    ("EC5", "LabSO", "Bruno", True, "M", 1),
    ("EC5", "MNC", "Rodrigo", True, "M", 2),
    ("EC5", "ESI", "Marcia", False, "M", 2),
    ("EC7", "IA", "Douglas", True, "T", 2),
    ("EC7", "Comp", "Alessio", False, "T", 2),
    ("EC7", "EngUsa", "Marcia", False, "T", 2),
    ("EC7", "SEII", "Elder", True, "T", 2),
]

INDISPONIBILIDADE = {  # sala -> [(dia, bloco)]
    "B37": [(0, 7), (1, 7), (2, 6)],
    "B39": [(3, 7), (4, 6)],
    "B34": [(0, 0), (1, 0)],
    "B09": [(2, 0), (3, 0)],
    "B20": [(0, 1), (4, 5)],
    "B23": [(1, 5), (3, 1)],
    "B40": [(2, 1), (4, 0)],
    "B47": [(0, 5), (2, 5)],
}


def dias_bits(d):
    return "".join("1" if i == d else "0" for i in range(NR_DIAS))


def main():
    rng = random.Random(7)
    out = []
    w = out.append
    w('<?xml version="1.0" encoding="UTF-8"?>')
    w(f'<problem name="cefet-timoteo-ec-teste" nrDays="{NR_DIAS}" '
      f'nrWeeks="{NR_SEMANAS}" slotsPerDay="{SLOTS}">')
    w('  <optimization time="1" room="2" distribution="10" student="1"/>')

    # ------------------------------------------------------------- salas
    w("  <rooms>")
    for s in SALAS_COMUNS + LABS:
        cap = 40 if s in SALAS_COMUNS else 25
        w(f'    <room id="{s}" capacity="{cap}">')
        for d, b in INDISPONIBILIDADE.get(s, []):
            _, ini, dur = BLOCOS[b]
            w(f'      <unavailable days="{dias_bits(d)}" start="{ini}" '
              f'length="{dur}" weeks="1"/>')
        w("    </room>")
    w("  </rooms>")

    # ------------------------------------------------------------- aulas
    aulas_por_turma, aulas_por_prof, encontros = {}, {}, {}
    w("  <courses>")
    cid = 0
    for turma, disc, prof, lab, turno, n in GRADE:
        cid += 1
        w(f'    <course id="C{cid}">')
        w(f'      <config id="G{cid}">')
        w(f'        <subpart id="S{cid}">')
        blocos = MANHA if turno == "M" else TARDE
        salas = LABS if lab else SALAS_COMUNS
        ids = []
        for k in range(n):
            aid = f"{turma}_{disc}_{k + 1}"
            ids.append(aid)
            aulas_por_turma.setdefault(turma, []).append(aid)
            aulas_por_prof.setdefault(prof, []).append(aid)
            w(f'          <class id="{aid}" limit="30">')
            for s in salas:
                w(f'            <room id="{s}" penalty="{rng.choice([0, 0, 1])}"/>')
            for d in range(3):  # segunda a quarta: domínio apertado, ociosidade inevitável
                for b in blocos:
                    _, ini, dur = BLOCOS[b]
                    w(f'            <time days="{dias_bits(d)}" start="{ini}" '
                      f'length="{dur}" weeks="1" '
                      f'penalty="{0 if b != blocos[-1] else 1}"/>')
            w("          </class>")
        encontros[(turma, disc)] = ids
        w("        </subpart>")
        w("      </config>")
        w("    </course>")
    w("  </courses>")

    # -------------------------------------------------------- restrições
    w("  <distributions>")
    for turma, ids in aulas_por_turma.items():
        w(f'    <!-- coorte {turma}: aulas da turma não se sobrepõem -->')
        w('    <distribution type="NotOverlap" required="true">')
        for a in ids:
            w(f'      <class id="{a}"/>')
        w("    </distribution>")
    for prof, ids in aulas_por_prof.items():
        if len(ids) > 1:
            w(f'    <!-- docente {prof} -->')
            w('    <distribution type="SameAttendees" required="true">')
            for a in ids:
                w(f'      <class id="{a}"/>')
            w("    </distribution>")
    for (turma, disc), ids in encontros.items():
        if len(ids) > 1:
            w('    <distribution type="DifferentDays" required="true">')
            for a in ids:
                w(f'      <class id="{a}"/>')
            w("    </distribution>")
    for turma, ids in aulas_por_turma.items():
        w('    <distribution type="MaxDayLoad(60)" penalty="4">')
        for a in ids:
            w(f'      <class id="{a}"/>')
        w("    </distribution>")
        w('    <distribution type="MaxBreaks(1,12)" penalty="3">')
        for a in ids:
            w(f'      <class id="{a}"/>')
        w("    </distribution>")
        w('    <distribution type="WorkDay(126)" penalty="2">')
        for a in ids:
            w(f'      <class id="{a}"/>')
        w("    </distribution>")
    w("  </distributions>")
    w("</problem>")
    sys.stdout.write("\n".join(out) + "\n")


if __name__ == "__main__":
    main()
