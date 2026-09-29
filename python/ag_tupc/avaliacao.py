"""Função objetivo do AG.

Formulação
----------
Seja x = (g_1, ..., g_n) um indivíduo e A(x) a atribuição decodificada. O
problema é de **minimização**:

    F(x) = W_o · Ocio(x)  +  M · H(x)  +  S(x)

    S(x) = w_t · Σ_i p_tempo(x_i) + w_r · Σ_i p_sala(x_i) + w_d · Σ_{c ∈ C_s} pen_c · v_c(x)

    H(x) = Σ_{c ∈ C_r} v_c(x)  +  ConflitosDeSala(x)

onde:
  * `Ocio(x)` é a ociosidade — soma, por coorte, dia e semana, das lacunas de
    relógio entre aulas consecutivas (o critério que o trabalho minimiza);
  * `C_r` e `C_s` são os conjuntos de restrições de distribuição rígidas e
    suaves; `v_c` é a contagem de violações da seção 3.5 da ITC 2019;
  * `w_t, w_r, w_d` são os pesos de `<optimization>` (seção 3.6);
  * `M` é o **fator de dominância**: escolhido de modo que M > sup(W_o·Ocio + S),
    ele induz a ordem lexicográfica "viabilidade antes de qualidade" sobre um
    escalar único. É a penalização estática de alta magnitude discutida por
    Richardson et al. (1989) e Coello Coello (2002, §3.1); a alternativa sem
    parâmetro são as regras de viabilidade de Deb (2000), implementadas aqui
    como modo opcional de comparação.

Restrições **unárias** (tempo/sala permitidos, sala disponível) não aparecem em
F: elas foram eliminadas por restrição de domínio em `dominios.py`.

Nota sobre o critério de alunos da ITC 2019: ele pressupõe *student sectioning*
individual. No modelo de coortes (turma fechada) adotado aqui, o agrupamento é
dado e o conflito de alunos colapsa em `NotOverlap` sobre a coorte — por isso o
termo `student` não é somado separadamente.

Nota sobre o WorkDay suave: com `Parametros.workday_por_dia`, `v_c` deixa de ser
a contagem por pares da ITC 2019 e passa a ser o número de dias violados. É um
desvio deliberado da especificação — o F interno deixa de coincidir com a nota
do validador oficial —, desligado por padrão.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .dominios import Alelo
from .modelo import Instancia
from .restricoes import divide_por_semanas, violacoes, violacoes_workday_por_dia


@dataclass
class Parametros:
    """Parâmetros da função objetivo."""

    peso_ociosidade: float = 1.0
    # lacunas de até `folga_tolerada` slots são intervalos regulares e não contam
    folga_tolerada: int = 3  # 15 min
    # lacunas de `teto_lacuna` slots ou mais são desconsideradas. O padrão 288
    # (um dia) significa "contar toda lacuna". Reduzi-lo é uma opção
    # institucional: p. ex. teto_lacuna=30 deixa de contabilizar o intervalo de
    # almoço como ociosidade. Note que a fronteira entre turnos NÃO precisa de
    # tratamento especial — M6 termina no slot 150 e T1 começa no 156, de modo
    # que a lacuna real (6 slots) já é pequena por construção.
    teto_lacuna: int = 288
    fator_dominancia: float | None = None  # None => estimado automaticamente
    regras_viabilidade: bool = False  # Deb (2000) em vez de penalização escalar
    # WorkDay suave contado por dia, e não por par (desvio da ITC 2019; ver
    # `restricoes.violacoes_workday_por_dia`). As rígidas continuam por par.
    workday_por_dia: bool = False


@dataclass
class Custo:
    """Decomposição do custo, para a análise de resultados do TCC."""

    ociosidade: int = 0
    violacoes_rigidas: int = 0
    conflitos_sala: int = 0
    penal_tempo: int = 0
    penal_sala: int = 0
    penal_distribuicao: int = 0

    @property
    def suave(self) -> int:
        return self.penal_tempo + self.penal_sala + self.penal_distribuicao

    @property
    def total_rigidas(self) -> int:
        """Violações rígidas de distribuição + conflitos de sala."""
        return self.violacoes_rigidas + self.conflitos_sala

    def __str__(self) -> str:
        return (
            f"ocio={self.ociosidade} rígidas={self.total_rigidas} "
            f"(dist={self.violacoes_rigidas} sala={self.conflitos_sala}) "
            f"suave={self.suave} (t={self.penal_tempo} s={self.penal_sala} "
            f"d={self.penal_distribuicao})"
        )


class Avaliador:
    """Pré-compila a instância e avalia indivíduos."""

    def __init__(
        self,
        inst: Instancia,
        dominios: list[list[Alelo]],
        coortes: dict[str, list[str]],
        params: Parametros | None = None,
    ):
        self.inst = inst
        self.dominios = dominios
        self.params = params or Parametros()

        idx = {aid: i for i, aid in enumerate(inst.ordem_aulas)}
        self.rigidas = [
            (r, [idx[a] for a in r.aulas if a in idx])
            for r in inst.restricoes
            if r.rigida
        ]
        self.suaves = [
            (r, [idx[a] for a in r.aulas if a in idx])
            for r in inst.restricoes
            if not r.rigida and r.penalidade > 0
        ]
        self.coortes = {
            nome: [idx[a] for a in aulas if a in idx] for nome, aulas in coortes.items()
        }
        self.indices_com_sala = [
            i for i, aid in enumerate(inst.ordem_aulas) if inst.aulas[aid].precisa_sala
        ]
        self.M = (
            self.params.fator_dominancia
            if self.params.fator_dominancia is not None
            else self._estimar_dominancia()
        )

    # ------------------------------------------------------------------ M
    def _estimar_dominancia(self) -> float:
        """Cota superior grosseira de W_o·Ocio + S, garantindo dominância."""
        i = self.inst
        max_t = sum(max((a.penal_tempo for a in d), default=0) for d in self.dominios)
        max_s = sum(max((a.penal_sala for a in d), default=0) for d in self.dominios)
        max_d = 0
        for r, ids in self.suaves:
            # n(n-1)/2 pares também limita a contagem por dia do WorkDay, que
            # nunca passa da contagem por pares
            n = len(ids)
            max_d += r.penalidade * max(1, n * (n - 1) // 2)
        # ociosidade máxima: todo o dia vago, para toda coorte, dia e semana
        max_o = (
            self.params.peso_ociosidade
            * self.params.teto_lacuna
            * max(1, len(self.coortes))
            * i.nr_dias
            * i.nr_semanas
        )
        return 1.0 + max_o + i.peso_tempo * max_t + i.peso_sala * max_s + (
            i.peso_distribuicao * max_d
        )

    # ------------------------------------------------------------- decode
    def decodificar(self, ind) -> list[Alelo]:
        return [self.dominios[i][g] for i, g in enumerate(ind)]

    # ---------------------------------------------------------- ociosidade
    def ociosidade(self, at: list[Alelo]) -> int:
        p = self.params
        total = 0
        for ids in self.coortes.values():
            for w in range(self.inst.nr_semanas):
                bw = 1 << w
                for d in range(self.inst.nr_dias):
                    bd = 1 << d
                    ivs = sorted(
                        (at[i].tempo.inicio, at[i].tempo.fim)
                        for i in ids
                        if (at[i].tempo.dias & bd) and (at[i].tempo.semanas & bw)
                    )
                    if len(ivs) < 2:
                        continue
                    fim = ivs[0][1]
                    for ini, f in ivs[1:]:
                        lacuna = ini - fim
                        if p.folga_tolerada < lacuna < p.teto_lacuna:
                            total += lacuna
                        fim = max(fim, f)
        return total // max(1, self.inst.nr_semanas)

    # ------------------------------------------------------ conflito sala
    def conflitos_de_sala(self, at: list[Alelo]) -> int:
        por_sala: dict[str, list[int]] = {}
        for i in self.indices_com_sala:
            por_sala.setdefault(at[i].sala, []).append(i)
        v = 0
        for ids in por_sala.values():
            for a in range(len(ids)):
                for b in range(a + 1, len(ids)):
                    if at[ids[a]].tempo.sobrepoe(at[ids[b]].tempo):
                        v += 1
        return v

    # --------------------------------------------------------------- custo
    def custo(self, ind) -> Custo:
        at = self.decodificar(ind)
        c = Custo()
        c.ociosidade = self.ociosidade(at)
        c.conflitos_sala = self.conflitos_de_sala(at)
        for r, ids in self.rigidas:
            c.violacoes_rigidas += violacoes(r, [at[i] for i in ids], self.inst)
        for r, ids in self.suaves:
            por_dia = self.params.workday_por_dia and r.tipo == "WorkDay"
            if por_dia:
                v = violacoes_workday_por_dia(r, [at[i] for i in ids], self.inst)
            else:
                v = violacoes(r, [at[i] for i in ids], self.inst)
            if v:
                p = r.penalidade * v
                # a contagem por dia soma sobre (dia, semana), como as agregadas
                if por_dia or divide_por_semanas(r.tipo):
                    p //= max(1, self.inst.nr_semanas)
                c.penal_distribuicao += p
        c.penal_tempo = sum(a.penal_tempo for a in at)
        c.penal_sala = sum(a.penal_sala for a in at)
        return c

    def escalar(self, c: Custo) -> float:
        i = self.inst
        suave = (
            i.peso_tempo * c.penal_tempo
            + i.peso_sala * c.penal_sala
            + i.peso_distribuicao * c.penal_distribuicao
        )
        return self.params.peso_ociosidade * c.ociosidade + self.M * c.total_rigidas + suave

    def avaliar(self, ind) -> tuple[float]:
        """Interface esperada pelo DEAP: devolve tupla."""
        return (self.escalar(self.custo(ind)),)

    # ------------------------------------------- Deb (2000): regras de viab.
    def chave_deb(self, ind) -> tuple[int, float]:
        """Chave de comparação sem parâmetro de penalização (Deb, 2000)."""
        return self.chave_deb_de_custo(self.custo(ind))

    def chave_deb_de_custo(self, c: Custo) -> tuple[int, float]:
        """Chave de Deb (2000) a partir de um custo já calculado.

        Ordena: (1) viáveis antes de inviáveis; (2) entre inviáveis, menor
        violação; (3) entre viáveis, menor objetivo. Inviáveis com o mesmo
        número de violações empatam: a regra não olha a qualidade delas.
        """
        if c.total_rigidas:
            return (c.total_rigidas, 0.0)
        i = self.inst
        obj = self.params.peso_ociosidade * c.ociosidade + (
            i.peso_tempo * c.penal_tempo
            + i.peso_sala * c.penal_sala
            + i.peso_distribuicao * c.penal_distribuicao
        )
        return (0, obj)


def coortes_de_estudantes(inst: Instancia) -> dict[str, list[str]]:
    """Deriva coortes das demandas de <students>, quando presentes.

    Cada estudante gera uma coorte com as aulas dos cursos que ele requisita —
    aproximação usada quando não há um agrupamento de turma explícito.
    """
    aulas_por_curso: dict[str, list[str]] = {}
    for aid, a in inst.aulas.items():
        aulas_por_curso.setdefault(a.curso, []).append(aid)
    return {
        f"aluno:{sid}": [a for c in cursos for a in aulas_por_curso.get(c, [])]
        for sid, cursos in inst.estudantes.items()
    }


def coortes_de_restricoes(inst: Instancia) -> dict[str, list[str]]:
    """Deriva coortes dos grupos de `NotOverlap`/`SameAttendees` rígidos.

    Fundamento: no modelo ITC 2019 o vínculo "mesmo público" é justamente o que
    `SameAttendees` e `NotOverlap` codificam (seção 4.2 do artigo, sobre a
    tradução de professores e turmas). Cada grupo rígido desses tipos com 2 ou
    mais aulas é tomado como uma coorte.
    """
    saida: dict[str, list[str]] = {}
    for k, r in enumerate(inst.restricoes):
        if r.rigida and r.tipo in ("NotOverlap", "SameAttendees") and len(r.aulas) > 1:
            saida[f"{r.tipo}#{k}"] = list(r.aulas)
    return saida
