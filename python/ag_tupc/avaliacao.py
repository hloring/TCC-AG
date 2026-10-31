"""Função objetivo do AG.

Formulação
----------
Seja x = (g_1, ..., g_n) um indivíduo e A(x) a atribuição decodificada. O
problema é de **minimização**:

    F(x) = M · H(x)  +  S(x)

    S(x) = w_t · Σ_i p_tempo(x_i) + w_r · Σ_i p_sala(x_i) + w_d · Σ_{c ∈ C_s} pen_c · v_c(x)

    H(x) = Σ_{c ∈ C_r} v_c(x)  +  ConflitosDeSala(x)

onde:
  * `C_r` e `C_s` são os conjuntos de restrições de distribuição rígidas e
    suaves; `v_c` é a contagem de violações da seção 3.5 da ITC 2019;
  * `w_t, w_r, w_d` são os pesos de `<optimization>` (seção 3.6);
  * `M` é o **fator de dominância**: escolhido de modo que M > sup(S), com
    uma cota por tipo de restrição (`_estimar_dominancia`), ele
    induz a ordem lexicográfica "viabilidade antes de qualidade" sobre um
    escalar único. É a penalização estática de alta magnitude discutida por
    Coello Coello (2002, §3.1); a alternativa sem
    parâmetro são as regras de viabilidade de Deb (2000), implementadas aqui
    como modo opcional de comparação.

S(x) é a função objetivo da ITC 2019 sem o termo de alunos. As lacunas entre
aulas só seriam penalizadas por restrições `MaxBreaks`; na instância 2026/1 elas
têm penalidade zero e, por isso, ficam fora de `suaves` e de M.

Restrições **unárias** (tempo/sala permitidos, sala disponível) não aparecem em
F: elas foram eliminadas por restrição de domínio em `dominios.py`.

Nota sobre o critério de alunos da ITC 2019: ele pressupõe *student sectioning*
individual. No modelo de coortes (turma fechada) adotado aqui, o agrupamento é
dado e o conflito de alunos colapsa em `NotOverlap` sobre a coorte — por isso o
termo `student` não é somado separadamente.
"""

from __future__ import annotations

from dataclasses import dataclass

from .dominios import Alelo
from .modelo import Instancia, Restricao, conta_bits
from .restricoes import divide_por_semanas, violacoes


@dataclass
class Parametros:
    """Parâmetros da função objetivo."""

    fator_dominancia: float | None = None  # None => estimado automaticamente
    regras_viabilidade: bool = False  # Deb (2000) em vez de penalização escalar


@dataclass
class Custo:
    """Decomposição do custo, para a análise de resultados do TCC."""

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
            f"rígidas={self.total_rigidas} "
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
        """Cota superior estrita de S (M > sup S), garantindo dominância."""
        i = self.inst
        max_t = sum(max((a.penal_tempo for a in d), default=0) for d in self.dominios)
        max_s = sum(max((a.penal_sala for a in d), default=0) for d in self.dominios)
        max_d = sum(self._max_penalidade(r, ids) for r, ids in self.suaves)
        return 1.0 + i.peso_tempo * max_t + i.peso_sala * max_s + (
            i.peso_distribuicao * max_d
        )

    def _max_penalidade(self, r: Restricao, ids: list[int]) -> int:
        """Maior valor que a restrição suave `r` pode somar a `penal_distribuicao`.

        As restrições por pares violam no máximo uma vez por par: n(n−1)/2
        (Müller, Rudová e Müllerová, 2018, §3.5). As agregadas contam por dia;
        numa semana, a soma sobre os dias não passa da contagem de um único dia
        que recebesse todos os encontros semanais das aulas, porque
        Σ_d max(0, x_d − L) ≤ max(0, Σ_d x_d − L) para x_d ≥ 0 e L ≥ 0. Se a
        cota semanal é X, a soma sobre as nrWeeks semanas é no máximo
        nrWeeks · X, e a divisão inteira por nrWeeks no custo deixa pen · X.
        """
        n, pen = len(ids), r.penalidade
        if r.tipo == "MaxDays":
            return pen * max(0, self.inst.nr_dias - r.parametros[0])
        if r.tipo not in ("MaxDayLoad", "MaxBreaks", "MaxBlock"):  # por pares
            return pen * (n * (n - 1) // 2)

        def pior_semana(f) -> int:
            """Σ_c max f(t) sobre as opções de horário t de cada aula c."""
            return sum(
                max((f(a.tempo) for a in self.dominios[i]), default=0) for i in ids
            )

        # um encontro por dia da opção de horário
        encontros = pior_semana(lambda t: conta_bits(t.dias))
        if r.tipo == "MaxDayLoad":
            carga = pior_semana(lambda t: t.duracao * conta_bits(t.dias))
            return pen * max(0, carga - r.parametros[0])
        if r.tipo == "MaxBreaks":  # cada encontro forma no máximo um bloco
            return pen * max(0, encontros - (r.parametros[0] + 1))
        return pen * encontros  # MaxBlock: no máximo um bloco por encontro

    # ------------------------------------------------------------- decode
    def decodificar(self, ind) -> list[Alelo]:
        return [self.dominios[i][g] for i, g in enumerate(ind)]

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
        return self.custo_de_alelos(self.decodificar(ind))

    def custo_de_alelos(self, at: list[Alelo]) -> Custo:
        """Custo de uma atribuição já decodificada, uma por aula.

        Separado de `custo` para avaliar grades que não vêm do AG, como a
        alocação original da coordenação, cujos pares (horário, sala) não
        precisam pertencer ao domínio podado.
        """
        c = Custo()
        c.conflitos_sala = self.conflitos_de_sala(at)
        for r, ids in self.rigidas:
            c.violacoes_rigidas += violacoes(r, [at[i] for i in ids], self.inst)
        for r, ids in self.suaves:
            v = violacoes(r, [at[i] for i in ids], self.inst)
            if v:
                p = r.penalidade * v
                if divide_por_semanas(r.tipo):
                    p //= max(1, self.inst.nr_semanas)
                c.penal_distribuicao += p
        c.penal_tempo = sum(a.penal_tempo for a in at)
        c.penal_sala = sum(a.penal_sala for a in at)
        return c

    def violacoes_por_tipo(self, at: list[Alelo]) -> dict[tuple[str, bool], dict]:
        """Violações e penalidade por (tipo, rígida) de restrição de distribuição.

        Inclui as suaves de penalidade zero (por exemplo `MaxBreaks`), que não
        entram em `custo`, para que o relatório mostre também quantas vezes
        elas seriam violadas. `penalidade` é a soma de `pen · v`, sem o peso
        `w_d`, como em `Custo.penal_distribuicao`.
        """
        idx = {aid: i for i, aid in enumerate(self.inst.ordem_aulas)}
        tabela: dict[tuple[str, bool], dict] = {}
        for r in self.inst.restricoes:
            ids = [idx[a] for a in r.aulas if a in idx]
            v = violacoes(r, [at[i] for i in ids], self.inst)
            p = 0 if r.rigida else r.penalidade * v
            if p and divide_por_semanas(r.tipo):
                p //= max(1, self.inst.nr_semanas)
            linha = tabela.setdefault(
                (r.tipo, r.rigida),
                {"restricoes": 0, "violadas": 0, "violacoes": 0, "penalidade": 0},
            )
            linha["restricoes"] += 1
            linha["violadas"] += 1 if v else 0
            linha["violacoes"] += v
            linha["penalidade"] += p
        return tabela

    def suave_ponderada(self, c: Custo) -> float:
        """S(x): penalidades suaves multiplicadas pelos pesos de <optimization>."""
        i = self.inst
        return (
            i.peso_tempo * c.penal_tempo
            + i.peso_sala * c.penal_sala
            + i.peso_distribuicao * c.penal_distribuicao
        )

    def escalar(self, c: Custo) -> float:
        return self.M * c.total_rigidas + self.suave_ponderada(c)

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
        return (0, self.suave_ponderada(c))
