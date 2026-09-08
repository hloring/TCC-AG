"""Leitor do XML de instância da ITC 2019.

Implementa a leitura de `<problem>` conforme Müller, Rudová e Müllerová (2018),
seção 3 e Apêndice. Usa `xml.etree.ElementTree` (parser DOM da biblioteca padrão),
suficiente para instâncias de porte institucional (~2.500 aulas).

O leitor também executa a **poda de domínio**: opções de sala cujo tempo colide
com uma indisponibilidade declarada da sala são removidas do domínio da aula.
Esse é um caso de *domain restriction* — a estratégia de tratamento de restrições
em que o operador genético nunca gera indivíduos inviáveis, em oposição à
penalização a posteriori (Michalewicz, 1996, cap. 15; Coello Coello, 2002, §3.2).
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET

from .modelo import (
    Aula,
    Instancia,
    OpcaoSala,
    OpcaoTempo,
    Restricao,
    Sala,
    bits_para_mascara,
)

_RE_TIPO = re.compile(r"^([A-Za-z]+)(?:\(([-0-9,\s]*)\))?$")


def _parse_tipo(bruto: str) -> tuple[str, tuple[int, ...]]:
    """"MaxBreaks(2,12)" -> ("MaxBreaks", (2, 12))."""
    m = _RE_TIPO.match(bruto.strip())
    if not m:
        raise ValueError(f"tipo de distribuição não reconhecido: {bruto!r}")
    nome, args = m.group(1), m.group(2)
    if not args:
        return nome, ()
    return nome, tuple(int(a) for a in args.split(",") if a.strip())


def _bool_attr(el: ET.Element, nome: str, padrao: bool) -> bool:
    v = el.get(nome)
    if v is None:
        return padrao
    return v.strip().lower() in ("true", "1", "yes")


def _tempo(el: ET.Element) -> OpcaoTempo:
    return OpcaoTempo(
        dias=bits_para_mascara(el.get("days", "")),
        inicio=int(el.get("start", "0")),
        duracao=int(el.get("length", "0")),
        semanas=bits_para_mascara(el.get("weeks", "")),
        penalidade=int(el.get("penalty", "0")),
    )


def ler_instancia(caminho: str, podar_indisponibilidade: bool = True) -> Instancia:
    raiz = ET.parse(caminho).getroot()
    if raiz.tag != "problem":
        raise ValueError("raiz do XML deve ser <problem>")

    inst = Instancia(
        nome=raiz.get("name", "sem-nome"),
        nr_dias=int(raiz.get("nrDays", "7")),
        nr_semanas=int(raiz.get("nrWeeks", "1")),
        slots_por_dia=int(raiz.get("slotsPerDay", "288")),
    )

    opt = raiz.find("optimization")
    if opt is not None:
        inst.peso_tempo = int(opt.get("time", "1"))
        inst.peso_sala = int(opt.get("room", "1"))
        inst.peso_distribuicao = int(opt.get("distribution", "1"))
        inst.peso_aluno = int(opt.get("student", "1"))

    # ---------------------------------------------------------------- salas
    for el in raiz.findall("./rooms/room"):
        s = Sala(id=el.get("id", ""), capacidade=int(el.get("capacity", "0")))
        for u in el.findall("unavailable"):
            s.indisponibilidades.append(_tempo(u))
        for t in el.findall("travel"):
            s.deslocamento[t.get("room", "")] = int(t.get("value", "0"))
        inst.salas[s.id] = s
    # deslocamentos são simétricos e listados só em um dos lados (seção 3.2)
    for sid, s in inst.salas.items():
        for outro, v in list(s.deslocamento.items()):
            if outro in inst.salas:
                inst.salas[outro].deslocamento.setdefault(sid, v)

    # ---------------------------------------------------------------- aulas
    for c in raiz.findall("./courses/course"):
        cid = c.get("id", "")
        for cfg in c.findall("config"):
            gid = cfg.get("id", "")
            for sp in cfg.findall("subpart"):
                spid = sp.get("id", "")
                for cl in sp.findall("class"):
                    a = Aula(
                        id=cl.get("id", ""),
                        limite=int(cl.get("limit", "0")),
                        pai=cl.get("parent"),
                        curso=cid,
                        config=gid,
                        subparte=spid,
                        precisa_sala=_bool_attr(cl, "room", True),
                    )
                    for t in cl.findall("time"):
                        a.tempos.append(_tempo(t))
                    for r in cl.findall("room"):
                        a.salas.append(
                            OpcaoSala(
                                sala=r.get("id", ""),
                                penalidade=int(r.get("penalty", "0")),
                            )
                        )
                    if not a.salas:
                        a.precisa_sala = False
                    a.indice = len(inst.ordem_aulas)
                    inst.aulas[a.id] = a
                    inst.ordem_aulas.append(a.id)

    # ---------------------------------------------------------- restrições
    for d in raiz.findall("./distributions/distribution"):
        tipo, params = _parse_tipo(d.get("type", ""))
        rigida = _bool_attr(d, "required", False)
        inst.restricoes.append(
            Restricao(
                tipo=tipo,
                parametros=params,
                rigida=rigida,
                penalidade=0 if rigida else int(d.get("penalty", "0")),
                aulas=[c.get("id", "") for c in d.findall("class")],
            )
        )

    # ----------------------------------------------------------- estudantes
    for st in raiz.findall("./students/student"):
        inst.estudantes[st.get("id", "")] = [
            c.get("id", "") for c in st.findall("course")
        ]

    if podar_indisponibilidade:
        podar_dominios(inst)
    return inst


def podar_dominios(inst: Instancia) -> dict[str, int]:
    """Restrição de domínio (não penalização).

    Remove do domínio de cada aula os pares (tempo, sala) impossíveis por
    indisponibilidade da sala. Como o cromossomo indexa apenas opções que
    sobreviveram, indivíduos que violem essa restrição unária jamais entram no
    espaço de busca — o que é preferível à penalização quando a restrição é
    local a um único gene (Michalewicz, 1996; Coello Coello, 2002).

    Retorna estatísticas de poda.
    """
    stats = {"pares_removidos": 0, "aulas_afetadas": 0}
    for a in inst.aulas.values():
        if not a.precisa_sala:
            continue
        antes = len(a.salas) * len(a.tempos)
        # uma opção de sala só é descartada se for inviável para TODOS os tempos;
        # a combinação restante é filtrada em tempo de amostragem (ver dominios.py)
        validas = [
            os_
            for os_ in a.salas
            if any(
                not inst.salas[os_.sala].indisponivel_em(t)
                for t in a.tempos
                if os_.sala in inst.salas
            )
        ]
        if len(validas) != len(a.salas):
            stats["aulas_afetadas"] += 1
            stats["pares_removidos"] += antes - len(validas) * len(a.tempos)
            a.salas = validas
    return stats
