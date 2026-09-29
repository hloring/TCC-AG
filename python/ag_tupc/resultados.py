"""Organização dos artefatos de saída: uma pasta própria por execução.

Motivação
---------
Uma metaheurística é estocástica: o mesmo código, sobre a mesma instância, produz
resultados diferentes a cada semente. Guardar `solucao.xml` num diretório único
sobrescreve a execução anterior e destrói o rastro experimental — exatamente o
que Barr et al. (1995) apontam como falha recorrente em experimentos
computacionais com heurísticas.

Por isso cada execução recebe um diretório versionado e autocontido:

    resultados/
      instancia_2026_1_versao_1/
        solucao.xml         solução no formato <solution> da ITC 2019
        convergencia.csv    melhor/média/pior por geração, rígidas do melhor
        grade_coortes.html  grade horária, uma tabela por coorte
        grade_salas.html    a mesma grade, uma tabela por sala
        resumo.md           parâmetros, custo decomposto e ambiente
        execucao.json       os mesmos dados em forma legível por máquina
        log.txt             transcrição do que foi impresso no terminal
      instancia_2026_1_versao_2/
        ...

O número de versão é o menor inteiro ainda livre dentro da pasta base, de modo
que nenhuma execução jamais sobrescreve outra e a ordem cronológica fica legível
no próprio nome do diretório.
"""

from __future__ import annotations

import json
import platform
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

NOME_SOLUCAO = "solucao.xml"
NOME_CONVERGENCIA = "convergencia.csv"
NOME_GRADE_COORTES = "grade_coortes.html"
NOME_GRADE_SALAS = "grade_salas.html"
NOME_RESUMO = "resumo.md"
NOME_EXECUCAO = "execucao.json"
NOME_LOG = "log.txt"


def rotulo_da_instancia(caminho: str | Path) -> str:
    """`dados/2026_1/instancia_2026_1.xml` -> `instancia_2026_1`."""
    return Path(caminho).stem


def nova_pasta(
    base: str | Path,
    instancia: str | Path,
    versao: int | None = None,
    sufixo: str = "",
) -> Path:
    """Cria e devolve `base/<instancia>[_<sufixo>]_versao_<n>`.

    Com `versao=None` usa o menor inteiro ainda livre (nunca sobrescreve). Com
    `versao=n` explícito, usa exatamente esse número e falha se já existir — o
    erro é preferível a apagar um resultado por engano.
    """
    base = Path(base)
    prefixo = rotulo_da_instancia(instancia) + (f"_{sufixo}" if sufixo else "")

    if versao is not None:
        destino = base / f"{prefixo}_versao_{versao}"
        if destino.exists():
            raise FileExistsError(
                f"{destino} já existe; escolha outra versão ou omita --versao "
                "para numerar automaticamente"
            )
        destino.mkdir(parents=True)
        return destino

    n = 1
    while True:
        destino = base / f"{prefixo}_versao_{n}"
        try:
            destino.mkdir(parents=True)
            return destino
        except FileExistsError:
            n += 1


class Tee:
    """Duplica a saída do terminal em um arquivo de log.

    Serve para que o `log.txt` da pasta guarde exatamente o que o operador viu
    no terminal, incluindo a curva de convergência impressa a cada 25 gerações.
    """

    def __init__(self, caminho: Path):
        self._arquivo = open(caminho, "w", encoding="utf-8")
        self._original = sys.stdout
        sys.stdout = self

    def write(self, texto: str) -> int:
        self._original.write(texto)
        self._arquivo.write(texto)
        return len(texto)

    def flush(self) -> None:
        self._original.flush()
        self._arquivo.flush()

    def fechar(self) -> None:
        sys.stdout = self._original
        self._arquivo.close()

    def __enter__(self) -> "Tee":
        return self

    def __exit__(self, *_exc) -> None:
        self.fechar()


@dataclass
class Execucao:
    """Metadados de uma execução, para o `resumo.md` e o `execucao.json`."""

    instancia: str
    pasta: Path
    parametros: dict
    instancia_info: dict
    custo: dict
    viavel: bool
    fator_dominancia: float
    objetivo: float
    segundos: float
    implementacao: str = "Python (DEAP)"

    def como_dicionario(self) -> dict:
        return {
            "instancia": self.instancia,
            "pasta": self.pasta.name,
            "implementacao": self.implementacao,
            "data_hora": datetime.now().isoformat(timespec="seconds"),
            "ambiente": {
                "python": platform.python_version(),
                "sistema": f"{platform.system()} {platform.release()}",
            },
            "parametros": self.parametros,
            "instancia_info": self.instancia_info,
            "fator_dominancia": self.fator_dominancia,
            "objetivo": self.objetivo,
            "viavel": self.viavel,
            "custo": self.custo,
            "segundos": round(self.segundos, 2),
        }

    def gravar(self) -> None:
        d = self.como_dicionario()
        (self.pasta / NOME_EXECUCAO).write_text(
            json.dumps(d, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        (self.pasta / NOME_RESUMO).write_text(_markdown(d), encoding="utf-8")


def _tabela(titulo: str, itens: dict) -> str:
    linhas = [f"### {titulo}", "", "| Campo | Valor |", "|---|---|"]
    linhas += [f"| `{k}` | {v} |" for k, v in itens.items()]
    return "\n".join(linhas) + "\n"


def _markdown(d: dict) -> str:
    c = d["custo"]
    partes = [
        f"# Execução — {d['pasta']}",
        "",
        f"* **Instância:** `{d['instancia']}`",
        f"* **Implementação:** {d['implementacao']}",
        f"* **Data e hora:** {d['data_hora']}",
        f"* **Ambiente:** Python {d['ambiente']['python']} · {d['ambiente']['sistema']}",
        f"* **Tempo de execução:** {d['segundos']} s",
        f"* **Solução viável (0 violações rígidas):** "
        f"{'sim' if d['viavel'] else 'NÃO'}",
        "",
        _tabela("Parâmetros do algoritmo", d["parametros"]),
        _tabela("Instância", d["instancia_info"]),
        "### Custo da melhor solução",
        "",
        "| Termo | Valor | Significado |",
        "|---|---|---|",
        f"| ociosidade | {c['ociosidade']} | soma das lacunas de relógio por coorte "
        "(critério minimizado) |",
        f"| violações rígidas de distribuição | {c['violacoes_rigidas']} | "
        "restrições `required=\"true\"` violadas |",
        f"| conflitos de sala | {c['conflitos_sala']} | pares de aulas na mesma sala "
        "em tempos sobrepostos |",
        f"| **total de violações rígidas** | **{c['total_rigidas']}** | "
        "deve ser 0 numa solução viável |",
        f"| penalidade de tempo | {c['penal_tempo']} | soma de `penalty` das opções "
        "`<time>` escolhidas |",
        f"| penalidade de sala | {c['penal_sala']} | soma de `penalty` das opções "
        "`<room>` escolhidas |",
        f"| penalidade de distribuição | {c['penal_distribuicao']} | restrições suaves "
        "violadas × `penalty` |",
        f"| **total suave** | **{c['suave']}** | soma das três penalidades acima |",
        "",
        f"Fator de dominância: **M = {d['fator_dominancia']:.0f}**  ",
        f"Valor da função objetivo: **F = {d['objetivo']:.1f}**",
        "",
        "### Arquivos desta pasta",
        "",
        "| Arquivo | Conteúdo |",
        "|---|---|",
        f"| `{NOME_SOLUCAO}` | solução no formato `<solution>` da ITC 2019 |",
        f"| `{NOME_CONVERGENCIA}` | melhor, média e pior aptidão por geração, e "
        "violações rígidas do melhor indivíduo |",
        f"| `{NOME_GRADE_COORTES}` | grade horária, uma tabela por coorte |",
        f"| `{NOME_GRADE_SALAS}` | grade horária, uma tabela por sala |",
        f"| `{NOME_RESUMO}` | este arquivo |",
        f"| `{NOME_EXECUCAO}` | os mesmos dados em JSON |",
        f"| `{NOME_LOG}` | transcrição do terminal |",
        "",
    ]
    return "\n".join(partes)
