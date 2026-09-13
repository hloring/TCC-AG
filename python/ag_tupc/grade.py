"""Grade horária em HTML a partir da instância e de uma solução.

A solução da ITC 2019 guarda apenas `days`, `start`, `weeks` e `room`; a duração
de cada aula é recuperada casando esses atributos com a opção `<time>` declarada
na `<class>` correspondente da instância.

Uma aula com máscara de dias de vários bits ocupa o mesmo horário em cada um
desses dias e é desenhada uma vez por dia.

Este módulo é a biblioteca; a interface de linha de comando equivalente está em
`visualizar.py`, e `ag_tupc.main` a usa para gravar as duas grades dentro da
pasta de resultado de cada execução.
"""

from __future__ import annotations

import argparse
import html
import xml.etree.ElementTree as ET
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

from .leitor import ler_instancia
from .modelo import Instancia, bits_para_mascara

DIAS = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"]


def hhmm(slot: int) -> str:
    """Slot de 5 min contado da meia-noite -> 'HH:MM'."""
    return f"{slot * 5 // 60:02d}:{slot * 5 % 60:02d}"


@dataclass
class Alocacao:
    aula: str
    coorte: str
    curso: str
    sala: str
    dias: int
    inicio: int
    duracao: int

    @property
    def fim(self) -> int:
        return self.inicio + self.duracao


def coorte_de(aula_id: str, curso: str) -> str:
    """Prefixo antes de '::' (ex.: 'EC1::MC|U|1' -> 'EC1'); curso como reserva."""
    return aula_id.split("::", 1)[0] if "::" in aula_id else curso


def ler_solucao(caminho: str, inst: Instancia) -> list[Alocacao]:
    raiz = ET.parse(caminho).getroot()
    if raiz.tag != "solution":
        raise ValueError("raiz do XML deve ser <solution>")

    alocacoes: list[Alocacao] = []
    for el in raiz.findall("class"):
        aid = el.get("id", "")
        aula = inst.aulas.get(aid)
        if aula is None:
            raise ValueError(f"aula {aid!r} da solução não existe na instância")

        dias = bits_para_mascara(el.get("days", ""))
        inicio = int(el.get("start", "0"))
        semanas = bits_para_mascara(el.get("weeks", ""))
        for t in aula.tempos:
            if t.dias == dias and t.inicio == inicio and t.semanas == semanas:
                duracao = t.duracao
                break
        else:
            raise ValueError(f"tempo alocado a {aid!r} não consta do domínio da aula")

        alocacoes.append(
            Alocacao(
                aula=aid,
                coorte=coorte_de(aid, aula.curso),
                curso=aula.curso,
                sala=el.get("room", ""),
                dias=dias,
                inicio=inicio,
                duracao=duracao,
            )
        )
    return alocacoes


def detectar_conflitos(inst: Instancia, alocacoes: list[Alocacao]) -> set[str]:
    """Ids de aulas em sobreposição indevida.

    Sobreposição só é conflito quando as duas aulas disputam a mesma sala ou
    quando a instância proíbe explicitamente que coincidam (grupo rígido de
    `NotOverlap`/`SameAttendees`). Seções paralelas de uma mesma disciplina —
    T1/T2/G1/G2, público disjunto — coincidem por projeto e não são conflito.
    """
    proibido: dict[str, set[str]] = defaultdict(set)
    for r in inst.restricoes:
        if r.rigida and r.tipo in ("NotOverlap", "SameAttendees"):
            for x in r.aulas:
                proibido[x].update(y for y in r.aulas if y != x)

    ruins: set[str] = set()
    for i, a1 in enumerate(alocacoes):
        for a2 in alocacoes[i + 1 :]:
            if not (a1.dias & a2.dias) or a1.inicio >= a2.fim or a2.inicio >= a1.fim:
                continue
            if (a1.sala and a1.sala == a2.sala) or a2.aula in proibido[a1.aula]:
                ruins.add(a1.aula)
                ruins.add(a2.aula)
    return ruins


def _plural(n: int, palavra: str) -> str:
    return f"{n} {palavra}" if n == 1 else f"{n} {palavra}s"


def _rotulo(a: Alocacao) -> str:
    """'EC1::Lab. FPI|T1|1' -> 'Lab. FPI T1'."""
    resto = a.aula.split("::", 1)[-1]
    partes = resto.split("|")
    nome = partes[0]
    turma = partes[1] if len(partes) > 1 and partes[1] not in ("U", "") else ""
    return f"{nome} {turma}".strip()


def _grade(
    titulo: str,
    itens: list[Alocacao],
    n_dias: int,
    inicio_grade: int,
    fim_grade: int,
    px_por_slot: float,
    mostrar: str,
    ruins: set[str],
) -> str:
    """Uma grade (um dia por coluna) para o conjunto de aulas dado."""
    por_dia: list[list[Alocacao]] = [[] for _ in range(n_dias)]
    n_encontros = 0
    for a in itens:
        for d in range(n_dias):
            if (a.dias >> d) & 1:
                por_dia[d].append(a)
                n_encontros += 1

    altura = (fim_grade - inicio_grade) * px_por_slot
    out = [
        f'<section class="coorte" data-nome="{html.escape(titulo)}">',
        f"<h2>{html.escape(titulo)} "
        f'<span class="cont">{_plural(len(itens), "aula")} · '
        f'{_plural(n_encontros, "encontro")}</span></h2>',
        '<div class="grade" style="--h:%.0fpx">' % altura,
        '<div class="reguas">',
    ]
    # régua de horas
    h0 = (inicio_grade * 5 + 59) // 60
    h1 = fim_grade * 5 // 60
    for h in range(h0, h1 + 1):
        topo = (h * 12 - inicio_grade) * px_por_slot
        out.append(f'<div class="hora" style="top:%.1fpx">{h:02d}:00</div>' % topo)
    out.append("</div>")

    for d in range(n_dias):
        out.append(f'<div class="dia"><header>{DIAS[d]}</header><div class="pista">')
        for h in range(h0, h1 + 1):
            topo = (h * 12 - inicio_grade) * px_por_slot
            out.append('<div class="linha" style="top:%.1fpx"></div>' % topo)
        # blocos simultâneos dividem a largura, mas só dentro do próprio
        # aglomerado: uma sobreposição às 15h não deve estreitar a manhã inteira
        aglomerados: list[list[Alocacao]] = []
        limite = -1
        for a in sorted(por_dia[d], key=lambda x: (x.inicio, x.fim)):
            if not aglomerados or a.inicio >= limite:
                aglomerados.append([])
                limite = a.fim
            aglomerados[-1].append(a)
            limite = max(limite, a.fim)

        for grupo in aglomerados:
            faixas: list[list[Alocacao]] = []
            for a in grupo:
                for f in faixas:
                    if f[-1].fim <= a.inicio:
                        f.append(a)
                        break
                else:
                    faixas.append([a])
            largura = 100 / len(faixas)
            posicao = {a.aula: i for i, f in enumerate(faixas) for a in f}
            for a in grupo:
                topo = (a.inicio - inicio_grade) * px_por_slot
                alt = a.duracao * px_por_slot
                esq = posicao[a.aula] * largura
                cls = "bloco" + (" conflito" if a.aula in ruins else "")
                sec = a.sala if mostrar == "sala" else a.coorte
                out.append(
                    f'<div class="{cls}" title="{html.escape(a.aula)}&#10;'
                    f"{hhmm(a.inicio)}–{hhmm(a.fim)}&#10;sala {html.escape(a.sala or '—')}\" "
                    'style="top:%.1fpx;height:%.1fpx;left:%.4f%%;width:%.4f%%">'
                    % (topo, alt, esq, largura)
                    + f'<b>{html.escape(_rotulo(a))}</b>'
                    f'<span class="meta">{hhmm(a.inicio)} · {html.escape(sec or "—")}</span>'
                    "</div>"
                )
        out.append("</div></div>")
    out.append("</div></section>")
    return "\n".join(out)


_CSS = """
:root{--bg:#fbfbfa;--fg:#1c1b19;--linha:#e6e4e0;--card:#fff;--mut:#6b675f;
      --bloco:#e8eef7;--borda:#3b6ea8;--txt:#16304d;--erro:#f6e0dd;--erroB:#b3453a}
*{box-sizing:border-box}
body{background:var(--bg);color:var(--fg);font:14px/1.45 ui-sans-serif,system-ui,sans-serif;
     margin:0;padding:24px}
h1{font-size:20px;margin:0 0 2px}
.sub{color:var(--mut);margin:0 0 18px}
.barra{position:sticky;top:0;z-index:5;background:var(--bg);padding:10px 0;
       border-bottom:1px solid var(--linha);margin-bottom:16px;display:flex;
       gap:10px;align-items:center;flex-wrap:wrap}
.barra input{padding:6px 10px;border:1px solid var(--linha);border-radius:6px;
             background:var(--card);color:var(--fg);min-width:220px;font:inherit}
.aviso{color:var(--erroB);font-weight:600}
.coorte{background:var(--card);border:1px solid var(--linha);border-radius:10px;
        padding:14px 16px 18px;margin-bottom:18px}
h2{font-size:15px;margin:0 0 10px;display:flex;gap:10px;align-items:baseline}
.cont{color:var(--mut);font-weight:400;font-size:12px}
.grade{display:grid;grid-template-columns:56px repeat(var(--nd),1fr);gap:6px;height:var(--h)}
.reguas{position:relative}
.hora{position:absolute;right:6px;transform:translateY(-50%);color:var(--mut);
      font-size:11px;font-variant-numeric:tabular-nums}
.dia{display:flex;flex-direction:column;min-width:0}
.dia>header{font-size:11px;text-transform:uppercase;letter-spacing:.06em;
            color:var(--mut);padding-bottom:4px}
.pista{position:relative;flex:1;border-left:1px solid var(--linha);min-width:0}
.linha{position:absolute;left:0;right:0;border-top:1px dashed var(--linha)}
.bloco{position:absolute;overflow:hidden;background:var(--bloco);
       border-left:3px solid var(--borda);border-radius:4px;padding:3px 5px;
       color:var(--txt);font-size:11px;line-height:1.25}
.bloco b{display:block;font-weight:600;white-space:nowrap;text-overflow:ellipsis;
         overflow:hidden}
.bloco .meta{color:var(--mut);font-size:10px}
.bloco.conflito{background:var(--erro);border-left-color:var(--erroB)}
.oculto{display:none}
@media(prefers-color-scheme:dark){:root:not([data-theme=light]){
  --bg:#171614;--fg:#eceae6;--linha:#332f2b;--card:#201e1b;--mut:#a09a91;
  --bloco:#1e3350;--borda:#5b90cf;--txt:#dce9f7;--erro:#42211d;--erroB:#e0736a}}
"""

_JS = """
const campo=document.getElementById('filtro');
campo.addEventListener('input',()=>{
  const q=campo.value.trim().toLowerCase();
  document.querySelectorAll('.coorte').forEach(s=>{
    const bate=!q||s.dataset.nome.toLowerCase().includes(q)||
      [...s.querySelectorAll('.bloco')].some(b=>b.title.toLowerCase().includes(q));
    s.classList.toggle('oculto',!bate);
  });
});
"""


def gerar_html(
    inst: Instancia,
    alocacoes: list[Alocacao],
    solucao: str,
    agrupar: str,
    px_por_slot: float,
) -> str:
    chave = (lambda a: a.sala or "(sem sala)") if agrupar == "sala" else (lambda a: a.coorte)
    mostrar = "coorte" if agrupar == "sala" else "sala"

    grupos: dict[str, list[Alocacao]] = defaultdict(list)
    for a in alocacoes:
        grupos[chave(a)].append(a)

    inicio = min(a.inicio for a in alocacoes)
    fim = max(a.fim for a in alocacoes)
    inicio -= inicio % 12
    fim += (12 - fim % 12) % 12

    ruins = detectar_conflitos(inst, alocacoes)
    corpo = [
        _grade(nome, grupos[nome], inst.nr_dias, inicio, fim, px_por_slot, mostrar, ruins)
        for nome in sorted(grupos, key=lambda s: (len(s), s))
    ]

    aviso = (
        f'<span class="aviso">{len(ruins)} aulas em conflito</span>'
        if ruins
        else '<span class="cont">sem conflitos de sala nem de público</span>'
    )
    return f"""<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Grade · {html.escape(inst.nome)}</title>
<style>{_CSS}.grade{{--nd:{inst.nr_dias}}}</style></head><body>
<h1>{html.escape(inst.nome)}</h1>
<p class="sub">{html.escape(solucao)} · {len(alocacoes)} aulas ·
{len(grupos)} {"salas" if agrupar == "sala" else "coortes"} ·
{hhmm(inicio)}–{hhmm(fim)}</p>
<div class="barra">
  <input id="filtro" placeholder="filtrar por coorte, aula ou sala…">
  {aviso}
</div>
{"".join(corpo)}
<script>{_JS}</script></body></html>
"""


def gravar_grades(
    inst: Instancia,
    caminho_solucao: str | Path,
    saida_coortes: str | Path,
    saida_salas: str | Path,
    px_por_slot: float = 2.2,
) -> int:
    """Grava as duas grades (por coorte e por sala) e devolve o nº de aulas."""
    alocacoes = ler_solucao(str(caminho_solucao), inst)
    rotulo = Path(caminho_solucao).name
    for destino, agrupar in ((saida_coortes, "coorte"), (saida_salas, "sala")):
        with open(destino, "w", encoding="utf-8") as f:
            f.write(gerar_html(inst, alocacoes, rotulo, agrupar, px_por_slot))
    return len(alocacoes)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Grade horária em HTML da solução")
    p.add_argument("instancia")
    p.add_argument("solucao")
    p.add_argument("-o", "--saida", default="grade.html")
    p.add_argument(
        "--agrupar",
        choices=("coorte", "sala"),
        default="coorte",
        help="uma grade por coorte (padrão) ou uma por sala",
    )
    p.add_argument("--px-por-slot", type=float, default=2.2, help="escala vertical")
    a = p.parse_args(argv)

    inst = ler_instancia(a.instancia)
    alocacoes = ler_solucao(a.solucao, inst)
    with open(a.saida, "w", encoding="utf-8") as f:
        f.write(gerar_html(inst, alocacoes, a.solucao, a.agrupar, a.px_por_slot))
    print(f"grade gravada em {a.saida} ({len(alocacoes)} aulas)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
