"""Escrita da solução no formato <solution> da ITC 2019 (seção 3.6)."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from xml.dom import minidom

from .avaliacao import Avaliador
from .dominios import Alelo
from .modelo import Instancia, mascara_para_bits


def montar_solucao(
    inst: Instancia,
    av: Avaliador,
    individuo,
    tempo_execucao: float,
    tecnica: str = "Algoritmo Genético (DEAP)",
    autor: str = "",
    instituicao: str = "CEFET-MG",
    pais: str = "BR",
) -> ET.Element:
    return montar_solucao_de_alelos(
        inst, av.decodificar(individuo), tempo_execucao, tecnica, autor,
        instituicao, pais,
    )


def montar_solucao_de_alelos(
    inst: Instancia,
    at: list[Alelo],
    tempo_execucao: float,
    tecnica: str,
    autor: str = "",
    instituicao: str = "CEFET-MG",
    pais: str = "BR",
) -> ET.Element:
    """Mesma escrita de `montar_solucao`, a partir de uma atribuição pronta."""
    raiz = ET.Element(
        "solution",
        {
            "name": inst.nome,
            "runtime": f"{tempo_execucao:.1f}",
            "cores": "1",
            "technique": tecnica,
            "author": autor,
            "institution": instituicao,
            "country": pais,
        },
    )
    for i, aid in enumerate(inst.ordem_aulas):
        a = at[i]
        attrs = {
            "id": aid,
            "days": mascara_para_bits(a.tempo.dias, inst.nr_dias),
            "start": str(a.tempo.inicio),
            "weeks": mascara_para_bits(a.tempo.semanas, inst.nr_semanas),
        }
        if a.sala:
            attrs["room"] = a.sala
        ET.SubElement(raiz, "class", attrs)
    return raiz


def salvar(raiz: ET.Element, caminho: str) -> None:
    bruto = ET.tostring(raiz, encoding="utf-8")
    texto = minidom.parseString(bruto).toprettyxml(indent="  ", encoding="UTF-8")
    with open(caminho, "wb") as f:
        f.write(texto)
