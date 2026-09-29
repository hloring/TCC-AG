#!/usr/bin/env python3
"""Testes de conformidade com a especificação da ITC 2019.

Cada caso reproduz uma das fórmulas da seção 3.5 de Müller, Rudová e Müllerová
(2018). Rodar com:  python3 testes.py
"""

import random
import sys

from ag_tupc.ag import AGTimetabling, ConfigAG
from ag_tupc.avaliacao import Avaliador, Custo, Parametros
from ag_tupc.dominios import Alelo, construir_dominios
from ag_tupc.leitor import ler_instancia
from ag_tupc.modelo import (
    Instancia,
    OpcaoTempo,
    Restricao,
    bits_para_mascara,
    conta_bits,
    mascara_para_bits,
    primeiro_bit,
)
from ag_tupc.restricoes import _blocos, violacoes, violacoes_workday_por_dia

FALHAS = []


def checa(cond, msg):
    if cond:
        print(f"  ok   {msg}")
    else:
        print(f"  FALHA {msg}")
        FALHAS.append(msg)


def al(dias, inicio, dur, semanas="1", sala="R1"):
    return Alelo(
        tempo=OpcaoTempo(
            dias=bits_para_mascara(dias),
            inicio=inicio,
            duracao=dur,
            semanas=bits_para_mascara(semanas),
        ),
        sala=sala,
        penal_tempo=0,
        penal_sala=0,
    )


INST = Instancia(nome="t", nr_dias=7, nr_semanas=1, slots_por_dia=288)


def v(tipo, params, atribs):
    return violacoes(Restricao(tipo, params, True, 0, []), atribs, INST)


print("== bitstrings ==")
checa(bits_para_mascara("1010100") == 0b0010101, "bit 0 = segunda-feira")
checa(mascara_para_bits(0b0010101, 7) == "1010100", "round-trip da bitstring")
checa(primeiro_bit(bits_para_mascara("0010100")) == 2, "first(x) = menor índice")
checa(conta_bits(bits_para_mascara("1010100")) == 3, "countNonzeroBits")

print("== sobreposição (seção 3.1) ==")
a = al("1000000", 90, 10)
b = al("1000000", 95, 10)
c = al("0100000", 95, 10)
d = al("1000000", 100, 10)
checa(a.tempo.sobrepoe(b.tempo), "mesmo dia e slots cruzados -> sobrepõe")
checa(not a.tempo.sobrepoe(c.tempo), "dias disjuntos -> não sobrepõe")
checa(not a.tempo.sobrepoe(d.tempo), "fim == início -> não sobrepõe (meio aberto)")

print("== restrições binárias ==")
checa(v("SameStart", (), [a, al("0100000", 90, 20)]) == 0, "SameStart ignora dias")
checa(v("SameStart", (), [a, b]) == 1, "SameStart viola com início diferente")
checa(
    v("SameTime", (), [al("1000000", 90, 10), al("1000000", 88, 20)]) == 0,
    "SameTime: a mais curta contida na mais longa",
)
checa(v("DifferentTime", (), [a, b]) == 1, "DifferentTime viola ao cruzar no dia")
checa(v("DifferentTime", (), [a, d]) == 0, "DifferentTime ok se fim <= início")
checa(
    v("SameDays", (), [al("1010100", 90, 10), al("1000100", 90, 10)]) == 0,
    "SameDays: subconjunto de dias é válido",
)
checa(
    v("SameDays", (), [al("1010000", 90, 10), al("0100000", 90, 10)]) == 1,
    "SameDays viola se não há inclusão",
)
checa(v("DifferentDays", (), [a, c]) == 0, "DifferentDays ok com dias disjuntos")
checa(v("DifferentDays", (), [a, b]) == 1, "DifferentDays viola no mesmo dia")
checa(v("Overlap", (), [a, b]) == 0, "Overlap satisfeito quando há sobreposição")
checa(v("NotOverlap", (), [a, b]) == 1, "NotOverlap viola quando há sobreposição")
checa(
    v("SameRoom", (), [al("1000000", 90, 10, sala="X"), al("1000000", 90, 10, sala="Y")])
    == 1,
    "SameRoom",
)
checa(
    v("DifferentRoom", (), [al("1000000", 90, 10, sala="X"), al("1000000", 90, 10, sala="X")])
    == 1,
    "DifferentRoom",
)
checa(v("Precedence", (), [a, d]) == 0, "Precedence: a antes de d")
checa(v("Precedence", (), [d, a]) == 1, "Precedence viola na ordem invertida")
checa(
    v("Precedence", (), [al("0100000", 200, 10), al("1000000", 90, 10)]) == 1,
    "Precedence compara primeiro o dia",
)
checa(v("WorkDay", (20,), [a, d]) == 0, "WorkDay(20): span 90..110 = 20 <= 20")
checa(v("WorkDay", (19,), [a, d]) == 1, "WorkDay(19) viola")
jornada_longa = [al("1000000", 84, 20), al("1000000", 90, 20), al("1000000", 199, 20)]
wd = Restricao("WorkDay", (126,), False, 2, [])
checa(v("WorkDay", (126,), jornada_longa) == 2, "WorkDay(126) por par: A-C e B-C violam")
checa(
    violacoes_workday_por_dia(wd, jornada_longa, INST) == 1,
    "WorkDay(126) por dia: os dois pares estão no mesmo dia -> 1",
)
checa(
    violacoes_workday_por_dia(
        wd, jornada_longa + [al("0100000", 84, 20), al("0100000", 199, 20)], INST
    )
    == 2,
    "WorkDay(126) por dia: segunda e terça violadas -> 2",
)
checa(v("MinGap", (0,), [a, d]) == 0, "MinGap(0) ok com aulas coladas")
checa(v("MinGap", (5,), [a, d]) == 1, "MinGap(5) viola com lacuna 0")

print("== restrições agregadas ==")
tres_dias = [al("1000000", 90, 10), al("0100000", 90, 10), al("0010000", 90, 10)]
checa(v("MaxDays", (3,), tres_dias) == 0, "MaxDays(3) com 3 dias")
checa(v("MaxDays", (2,), tres_dias) == 1, "MaxDays(2): 1 dia excedente")
mesma_seg = [al("1000000", 90, 10), al("1000000", 110, 10), al("1000000", 130, 10)]
checa(v("MaxDayLoad", (30,), mesma_seg) == 0, "MaxDayLoad(30): carga 30")
checa(v("MaxDayLoad", (25,), mesma_seg) == 5, "MaxDayLoad(25): 5 slots excedentes")
checa(
    _blocos([(90, 100), (103, 113), (130, 140)], 5) == [(90, 113), (130, 140)],
    "MergeBlocks funde lacuna < S e separa lacuna >= S",
)
checa(v("MaxBreaks", (2, 5), mesma_seg) == 0, "MaxBreaks(2,5): 3 blocos <= R+1")
checa(v("MaxBreaks", (1, 5), mesma_seg) == 1, "MaxBreaks(1,5): 1 intervalo excedente")
checa(v("MaxBreaks", (0, 5), mesma_seg) == 2, "MaxBreaks(0,5): 2 intervalos excedentes")
checa(v("MaxBreaks", (0, 15), mesma_seg) == 0, "MaxBreaks(0,15): lacunas de 10 não contam como intervalo")
checa(v("MaxBlock", (25, 5), mesma_seg) == 0, "MaxBlock(25,5): blocos de 10 slots")
checa(v("MaxBlock", (25, 15), mesma_seg) == 1, "MaxBlock(25,15): bloco único de 50 slots excede 25")
checa(
    v("MaxBlock", (15, 25), [al("1000000", 90, 10), al("1000000", 105, 10)]) == 1,
    "MaxBlock(15,25): bloco de 25 slots excede 15",
)

print("== SameAttendees com tempo de deslocamento ==")
from ag_tupc.modelo import Sala  # noqa: E402

INST.salas = {"X": Sala("X"), "Y": Sala("Y")}
INST.salas["X"].deslocamento["Y"] = 4
INST.salas["Y"].deslocamento["X"] = 4
x = al("1000000", 90, 10, sala="X")
y = al("1000000", 102, 10, sala="Y")
z = al("1000000", 104, 10, sala="Y")
checa(v("SameAttendees", (), [x, y]) == 1, "lacuna 2 < deslocamento 4 -> viola")
checa(v("SameAttendees", (), [x, z]) == 0, "lacuna 4 >= deslocamento 4 -> ok")

print("== leitor + domínios + ociosidade ==")
inst = ler_instancia("../dados/instancia_exemplo.xml")
dom = construir_dominios(inst)
checa(inst.n_aulas == 29, f"29 aulas lidas (obtido {inst.n_aulas})")
checa(all(len(d) > 0 for d in dom), "nenhum domínio vazio")
sem_indisp = all(
    not inst.salas[a.sala].indisponivel_em(a.tempo)
    for d in dom
    for a in d
    if a.sala
)
checa(sem_indisp, "poda de domínio elimina todo par (tempo, sala) indisponível")

coortes = {}
for aid in inst.ordem_aulas:
    coortes.setdefault(aid.split("_")[0], []).append(aid)
av = Avaliador(inst, dom, coortes, Parametros(folga_tolerada=3, teto_lacuna=288))

# ociosidade em uma atribuição construída à mão: M1-M2 e M5-M6 na segunda
manual = [al("1000000", 84, 20), al("1000000", 130, 20)]
av2 = Avaliador(inst, dom, {"g": inst.ordem_aulas[:2]}, Parametros(folga_tolerada=3))
av2.coortes = {"g": [0, 1]}
checa(av2.ociosidade(manual) == 26, f"lacuna M2->M5 = 26 slots (obtido {av2.ociosidade(manual)})")
manual2 = [al("1000000", 84, 20), al("1000000", 107, 20)]
checa(av2.ociosidade(manual2) == 0, "lacuna de 3 slots é intervalo regular, não ociosidade")

rng = random.Random(1)
ind = [rng.randrange(len(d)) for d in dom]
c = av.custo(ind)
checa(c.ociosidade >= 0 and c.total_rigidas >= 0, f"custo de indivíduo aleatório: {c}")
checa(av.M > 0, f"fator de dominância estimado M = {av.M:.0f}")
av_dia = Avaliador(inst, dom, coortes, Parametros(workday_por_dia=True))
c_dia = av_dia.custo(ind)
checa(
    c_dia.penal_distribuicao <= c.penal_distribuicao
    and c_dia.ociosidade == c.ociosidade
    and c_dia.total_rigidas == c.total_rigidas,
    f"WorkDay por dia só reduz a parcela de distribuição "
    f"({c.penal_distribuicao} -> {c_dia.penal_distribuicao})",
)

print("== regras de viabilidade de Deb (2000) ==")
viavel_ruim = Custo(ociosidade=10_000, penal_distribuicao=500)
inviavel_bom = Custo(ociosidade=0, violacoes_rigidas=1)
inviavel_pior = Custo(ociosidade=0, violacoes_rigidas=1, conflitos_sala=1)
checa(
    av.chave_deb_de_custo(viavel_ruim) < av.chave_deb_de_custo(inviavel_bom),
    "Deb: viável de objetivo alto vem antes de inviável de objetivo baixo",
)
checa(
    av.chave_deb_de_custo(inviavel_bom) < av.chave_deb_de_custo(inviavel_pior),
    "Deb: entre inviáveis, menos violações vem antes",
)
av_deb = Avaliador(inst, dom, coortes, Parametros(regras_viabilidade=True))
cfg_curta = ConfigAG(tamanho_populacao=20, geracoes=10, semente=7)
r1 = AGTimetabling(av_deb, cfg_curta).executar(verboso=False)
r2 = AGTimetabling(av_deb, cfg_curta).executar(verboso=False)
checa(
    list(r1[0]) == list(r2[0]) and str(r1[1]) == str(r2[1]),
    "Deb: mesma semente reproduz o mesmo melhor indivíduo",
)

print()
if FALHAS:
    print(f"{len(FALHAS)} FALHA(S)")
    sys.exit(1)
print("todos os testes passaram")
