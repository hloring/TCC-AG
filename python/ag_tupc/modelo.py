"""Modelo de dados da instância ITC 2019.

Referência normativa: Müller, T.; Rudová, H.; Müllerová, Z. (2018).
"University course timetabling and International Timetabling Competition 2019".
PATAT 2018, seções 3.1–3.6.

Convenções do formato (seção 3.1 do artigo):
  * um slot = 5 min contados da meia-noite (slotsPerDay = 288);
  * `days` e `weeks` são bitstrings; o bit de índice 0 é segunda-feira / 1ª semana;
  * duas aulas se sobrepõem se, e somente se, compartilham ao menos uma semana,
    ao menos um dia e têm interseção no intervalo [start, start+length).

Como `start` já é um índice absoluto de tempo real, toda aritmética de intervalo,
span e ociosidade feita sobre slots é aritmética de relógio. Isso resolve
automaticamente a não-contiguidade entre turnos (M6→T1, T6→N1): a diferença
`start_{k+1} - end_k` é o intervalo real em slots, não um salto de índice de
período.
"""

from __future__ import annotations

from dataclasses import dataclass, field


def bits_para_mascara(s: str) -> int:
    """Converte a bitstring do XML em inteiro. Índice 0 da string = bit 0."""
    m = 0
    for i, c in enumerate(s):
        if c == "1":
            m |= 1 << i
    return m


def mascara_para_bits(m: int, n: int) -> str:
    """Inverso de `bits_para_mascara`, com `n` posições."""
    return "".join("1" if (m >> i) & 1 else "0" for i in range(n))


def primeiro_bit(m: int) -> int:
    """Índice do primeiro bit não nulo (função `first(x)` do artigo). -1 se m == 0."""
    return (m & -m).bit_length() - 1 if m else -1


def conta_bits(m: int) -> int:
    """`countNonzeroBits(x)` do artigo."""
    return bin(m).count("1")


@dataclass(frozen=True)
class OpcaoTempo:
    """Elemento <time> de uma <class>."""

    dias: int          # máscara de dias
    inicio: int        # slot de início (absoluto no dia)
    duracao: int       # comprimento em slots
    semanas: int       # máscara de semanas
    penalidade: int = 0

    @property
    def fim(self) -> int:
        return self.inicio + self.duracao

    def sobrepoe(self, o: "OpcaoTempo") -> bool:
        """Sobreposição temporal segundo a seção 3.1 do artigo."""
        return (
            (self.dias & o.dias) != 0
            and (self.semanas & o.semanas) != 0
            and self.inicio < o.fim
            and o.inicio < self.fim
        )


@dataclass(frozen=True)
class OpcaoSala:
    """Elemento <room> dentro de uma <class>."""

    sala: str
    penalidade: int = 0


@dataclass
class Sala:
    """Elemento <room> de <rooms>."""

    id: str
    capacidade: int = 0
    indisponibilidades: list[OpcaoTempo] = field(default_factory=list)
    deslocamento: dict[str, int] = field(default_factory=dict)

    def indisponivel_em(self, t: OpcaoTempo) -> bool:
        return any(t.sobrepoe(u) for u in self.indisponibilidades)

    def viagem_ate(self, outra: str) -> int:
        return 0 if outra == self.id else self.deslocamento.get(outra, 0)


@dataclass
class Aula:
    """Elemento <class>: a unidade a ser alocada (evento)."""

    id: str
    limite: int = 0
    pai: str | None = None
    curso: str = ""
    config: str = ""
    subparte: str = ""
    precisa_sala: bool = True
    tempos: list[OpcaoTempo] = field(default_factory=list)
    salas: list[OpcaoSala] = field(default_factory=list)
    # índice na população; preenchido pelo leitor
    indice: int = -1


@dataclass
class Restricao:
    """Elemento <distribution>.

    `tipo` é o nome puro (ex.: "MaxBreaks") e `parametros` a tupla de inteiros
    extraída dos parênteses (ex.: MaxBreaks(2,12) -> (2, 12)).
    """

    tipo: str
    parametros: tuple[int, ...]
    rigida: bool
    penalidade: int
    aulas: list[str]


@dataclass
class Instancia:
    nome: str
    nr_dias: int
    nr_semanas: int
    slots_por_dia: int
    peso_tempo: int = 1
    peso_sala: int = 1
    peso_distribuicao: int = 1
    peso_aluno: int = 1
    salas: dict[str, Sala] = field(default_factory=dict)
    aulas: dict[str, Aula] = field(default_factory=dict)
    ordem_aulas: list[str] = field(default_factory=list)
    restricoes: list[Restricao] = field(default_factory=list)
    # aluno -> lista de cursos requisitados
    estudantes: dict[str, list[str]] = field(default_factory=dict)

    def aula_por_indice(self, i: int) -> Aula:
        return self.aulas[self.ordem_aulas[i]]

    @property
    def n_aulas(self) -> int:
        return len(self.ordem_aulas)
