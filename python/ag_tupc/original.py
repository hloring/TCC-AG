"""Alocação original da coordenação, lida dos comentários da instância.

A instância 2026/1 guarda, para cada aula, a alocação que a coordenação usou no
semestre:

* o horário é a opção `<time>` seguida do comentário `alocação original`;
* a sala é a opção `<room>` de penalidade zero (as demais salas do mesmo tipo
  têm penalidade um).

A ITC 2019 não tem elemento para "a solução praticada", e o comentário não
altera a semântica da instância. Este módulo reconstrói essa grade como uma
atribuição completa, uma por aula, para que ela seja avaliada pela mesma função
objetivo das soluções do AG. Isso verifica a transcrição do levantamento e a
implementação do avaliador, e não valida o modelo: a viabilidade da grade oficial
é garantida pela construção da instância a partir dela.

A atribuição não passa pelo domínio podado (`dominios.py`), de propósito: se o
par (horário, sala) original estiver fora do domínio, por exemplo porque a sala
foi declarada indisponível naquele horário, isso é um achado sobre o modelo e
deve aparecer no relatório, não ser descartado.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET

from .dominios import Alelo
from .leitor import _tempo
from .modelo import Instancia

MARCA = "alocação original"


def _ler_com_comentarios(caminho: str) -> ET.Element:
    parser = ET.XMLParser(target=ET.TreeBuilder(insert_comments=True))
    return ET.parse(caminho, parser=parser).getroot()


def extrair_alocacao_original(caminho: str, inst: Instancia) -> list[Alelo]:
    """Devolve a alocação original na ordem de `inst.ordem_aulas`.

    Falha com `ValueError` se alguma aula não tiver exatamente um horário
    marcado e uma sala de penalidade zero.
    """
    raiz = _ler_com_comentarios(caminho)
    por_aula: dict[str, Alelo] = {}
    problemas: list[str] = []

    # só as <class> de <courses>; as de <distributions> são referências
    for cl in raiz.findall("./courses/course/config/subpart/class"):
        aid = cl.get("id", "")
        filhos = list(cl)
        tempos = [
            el
            for k, el in enumerate(filhos)
            if el.tag == "time"
            and k + 1 < len(filhos)
            and filhos[k + 1].tag is ET.Comment
            and MARCA in (filhos[k + 1].text or "")
        ]
        salas = [el for el in cl.findall("room") if el.get("penalty", "0") == "0"]
        precisa_sala = cl.get("room", "true") != "false" and cl.find("room") is not None

        if len(tempos) != 1:
            problemas.append(f"{aid}: {len(tempos)} horários marcados")
            continue
        if precisa_sala and len(salas) != 1:
            problemas.append(f"{aid}: {len(salas)} salas de penalidade zero")
            continue

        t = _tempo(tempos[0])
        sala = salas[0] if precisa_sala else None
        por_aula[aid] = Alelo(
            tempo=t,
            sala=sala.get("id", "") if sala is not None else "",
            penal_tempo=t.penalidade,
            penal_sala=int(sala.get("penalty", "0")) if sala is not None else 0,
        )

    faltando = [aid for aid in inst.ordem_aulas if aid not in por_aula]
    if problemas or faltando:
        detalhes = problemas + [f"{aid}: sem alocação original" for aid in faltando]
        raise ValueError(
            "alocação original incompleta na instância:\n  " + "\n  ".join(detalhes)
        )
    return [por_aula[aid] for aid in inst.ordem_aulas]


def fora_do_dominio(
    inst: Instancia, dominios: list[list[Alelo]], at: list[Alelo]
) -> list[tuple[str, str]]:
    """Aulas cuja atribuição não pertence ao domínio, com o motivo."""
    saida: list[tuple[str, str]] = []
    for aid, d, a in zip(inst.ordem_aulas, dominios, at):
        if a in d:
            continue
        aula = inst.aulas[aid]
        if a.tempo not in aula.tempos:
            motivo = "horário fora das opções da aula"
        elif a.sala and a.sala not in {o.sala for o in aula.salas}:
            motivo = f"sala {a.sala} fora das opções (ou indisponível em todos os horários)"
        elif a.sala and inst.salas[a.sala].indisponivel_em(a.tempo):
            motivo = f"sala {a.sala} indisponível nesse horário"
        else:
            motivo = "par (horário, sala) ausente do domínio"
        saida.append((aid, motivo))
    return saida


def indice_no_dominio(dominios: list[list[Alelo]], at: list[Alelo]) -> list[int] | None:
    """Indivíduo (índices de domínio) equivalente a `at`, se todos os pares existirem."""
    ind = []
    for d, a in zip(dominios, at):
        if a not in d:
            return None
        ind.append(d.index(a))
    return ind


def coortes(caminho: str) -> list[tuple[str, list[str]]]:
    """Coortes da instância: (rótulo, aulas), uma por restrição `MaxDayLoad`.

    O rótulo vem do comentário `coorte: ...` que abre cada `<distribution>`;
    sem ele, a coorte é numerada.
    """
    raiz = _ler_com_comentarios(caminho)
    saida = []
    for d in raiz.findall("./distributions/distribution"):
        if not d.get("type", "").startswith("MaxDayLoad"):
            continue
        rotulo = next(
            (
                (el.text or "").split("coorte:", 1)[1].strip()
                for el in d
                if el.tag is ET.Comment and "coorte:" in (el.text or "")
            ),
            f"coorte {len(saida) + 1}",
        )
        saida.append((rotulo, [c.get("id", "") for c in d.findall("class")]))
    return saida


def carga_e_jornada(
    inst: Instancia, at: list[Alelo], aulas: list[str]
) -> tuple[int, int, int, int]:
    """(carga semanal, maior carga diária, jornada mais longa, dia dela).

    Valores em slots de cinco minutos; o dia é o índice do bit (0 = segunda).
    A carga soma as durações das aulas do dia; a jornada vai do início da
    primeira aula ao fim da última.
    """
    idx = {aid: i for i, aid in enumerate(inst.ordem_aulas)}
    semanal, maior_carga, maior_jornada, dia_jornada = 0, 0, 0, -1
    for dia in range(inst.nr_dias):
        bit = 1 << dia  # bit 0 = primeiro caractere de days = segunda
        tempos = [at[idx[a]].tempo for a in aulas if at[idx[a]].tempo.dias & bit]
        if not tempos:
            continue
        carga = sum(t.duracao for t in tempos)
        jornada = max(t.fim for t in tempos) - min(t.inicio for t in tempos)
        semanal += carga
        maior_carga = max(maior_carga, carga)
        if jornada > maior_jornada:
            maior_jornada, dia_jornada = jornada, dia
    return semanal, maior_carga, maior_jornada, dia_jornada
