#!/usr/bin/env python3
"""Gera a versão em português de um XML no formato da ITC 2019.

    python3 traduzir_pt.py                 # instância e levantamento de 2026/1
    python3 traduzir_pt.py --entrada 2026_2/instancia_2026_2.xml \\
        --saida 2026_2/instancia_2026_2_pt.xml
    python3 traduzir_pt.py --verificar     # falha se alguma versão em português
                                           # estiver desatualizada

A tradução vai em um só sentido, da versão padrão para o português, e muda só
nomes: tags, atributos e tipos de restrição, pelos termos de `termos_pt.json`
(os da monografia, seção 5.5). Estrutura, valores e formatação não mudam. A
versão padrão continua a fonte única e é a que o avaliador e o AG leem; a versão
em português é um arquivo derivado, para leitura, e não deve ser editada à mão.

Nos comentários explicativos, as citações de tags (`<room>`), de atributos
seguidos de `=` (`capacity =`) e de tipos (`MaxDayLoad`) também são traduzidas,
assim como as frases da lista `comentarios.frases` do JSON. Rótulos curtos, como
`prof: P01` e `coorte: EC5 G1`, ficam como estão. O DOCTYPE da ITC 2019 sai,
porque o DTD descreve os nomes em inglês, e no lugar dele entra um comentário que
identifica o arquivo.

Tag, atributo ou tipo sem tradução geram erro, em vez de uma tradução parcial, e
a saída é conferida como XML bem formado. O script não contém nenhum dado do
curso.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

AQUI = Path(__file__).resolve().parent
TERMOS = AQUI / "termos_pt.json"
PARES_2026_1 = [
    (AQUI / "2026_1" / "instancia_2026_1.xml", AQUI / "2026_1" / "instancia_2026_1_pt.xml"),
    (AQUI / "2026_1" / "levantamento_2026_1.xml", AQUI / "2026_1" / "levantamento_2026_1_pt.xml"),
]

TOKEN = re.compile(r"<!--.*?-->|<\?.*?\?>|<!DOCTYPE[^>]*>|<[^>]+>", re.S)
TAG = re.compile(r"<(/?)([A-Za-z_][\w.-]*)(.*?)(/?)>", re.S)
ATRIBUTO = re.compile(r'(\s+)([A-Za-z_][\w.-]*)(\s*=\s*)"([^"]*)"')
TIPO = re.compile(r"([A-Za-z]+)(\(.*\))?")
DECLARACAO = re.compile(r"<\?xml[^>]*\?>\n?")


def ler_termos(caminho: Path = TERMOS) -> dict:
    return json.loads(Path(caminho).read_text(encoding="utf-8"))


def cabecalho(origem: str) -> str:
    return (
        "<!--\n"
        "  Versão em português do formato da ITC 2019: os nomes de elementos, atributos\n"
        "  e tipos de restrição estão traduzidos pelos termos de dados/termos_pt.json;\n"
        "  a estrutura e os valores são os da versão padrão.\n"
        f"  Gerada por dados/traduzir_pt.py a partir de {origem}.\n"
        "  Não edite à mão: a fonte única é a versão padrão, que é a que o avaliador e\n"
        "  o AG leem; altere-a e regenere esta. Sem DOCTYPE, porque o DTD da ITC 2019\n"
        "  descreve os nomes em inglês.\n"
        "-->"
    )


class Tradutor:
    """Traduz o texto de um XML da ITC 2019 pelos termos do JSON."""

    def __init__(self, termos: dict):
        self.docs = {t: termos[t] for t in ("instancia", "solucao")}
        self.tipos = termos["tipos"]
        com = termos["comentarios"]
        self.frases = [tuple(f) for f in com["frases"]]
        self.palavras = com["palavras"]

        elementos = {n: pt for d in self.docs.values() for n, pt in d["elementos"].items()}
        atributos = {
            n: pt
            for d in self.docs.values()
            for attrs in d["atributos"].values()
            for n, pt in attrs.items()
            if n != pt
        }
        # nos comentários, `room =` é sempre a sala; o booleano de <class> vem das frases
        atributos["room"] = "sala"
        self._tag_citada = re.compile(r"<(/?)(%s)>" % "|".join(sorted(elementos, key=len, reverse=True)))
        self._elementos_citados = elementos
        self._atributo_citado = re.compile(
            r"\b(%s)(\s*=)" % "|".join(sorted(atributos, key=len, reverse=True))
        )
        self._atributos_citados = atributos
        self._tipo_citado = re.compile(r"\b(%s)\b" % "|".join(sorted(self.tipos, key=len, reverse=True)))
        self._palavra = re.compile(r"\b(%s)\b" % "|".join(map(re.escape, self.palavras)))

    def documento(self, texto: str) -> str:
        """`instancia` ou `solucao`, pelo nome da raiz."""
        sem_extras = TOKEN.sub(
            lambda m: "" if m.group(0).startswith(("<!--", "<?", "<!")) else m.group(0), texto
        )
        raiz = re.search(r"<([A-Za-z_][\w.-]*)", sem_extras)
        for doc, d in self.docs.items():
            if raiz and raiz.group(1) == d["raiz"]:
                return doc
        raise ValueError(f"raiz sem tradução: {raiz.group(1) if raiz else '(vazia)'}")

    def tipo(self, valor: str) -> str:
        m = TIPO.fullmatch(valor)
        if not m or m.group(1) not in self.tipos:
            raise ValueError(f"tipo de restrição sem tradução: {valor}")
        return self.tipos[m.group(1)] + (m.group(2) or "")

    def tag(self, tok: str, doc: str) -> str:
        m = TAG.fullmatch(tok)
        if not m:
            raise ValueError(f"tag inesperada: {tok!r}")
        barra, nome, resto, fim = m.groups()
        elementos, atributos = self.docs[doc]["elementos"], self.docs[doc]["atributos"]
        if nome not in elementos:
            raise ValueError(f"elemento sem tradução: <{nome}>")
        attrs = atributos.get(nome, {})

        def traduz(a: re.Match) -> str:
            espaco, chave, igual, valor = a.groups()
            if chave not in attrs:
                raise ValueError(f"atributo sem tradução: <{nome} {chave}>")
            if nome == "distribution" and chave == "type":
                valor = self.tipo(valor)
            return f'{espaco}{attrs[chave]}{igual}"{valor}"'

        if ATRIBUTO.sub("", resto).strip():
            raise ValueError(f"atributo não reconhecido em {tok!r}")
        return f"<{barra}{elementos[nome]}{ATRIBUTO.sub(traduz, resto)}{fim}>"

    def comentario(self, tok: str) -> str:
        texto = tok
        for de, para in self.frases:
            texto = texto.replace(de, para)
        texto = self._tag_citada.sub(lambda m: f"<{m.group(1)}{self._elementos_citados[m.group(2)]}>", texto)
        texto = self._atributo_citado.sub(lambda m: self._atributos_citados[m.group(1)] + m.group(2), texto)
        texto = self._tipo_citado.sub(lambda m: self.tipos[m.group(1)], texto)
        return self._palavra.sub(lambda m: self.palavras[m.group(1)], texto)

    def traduzir(self, texto: str, origem: str = "a versão padrão") -> str:
        doc = self.documento(texto)
        partes, pos, com_cabecalho = [], 0, False
        for m in TOKEN.finditer(texto):
            partes.append(texto[pos:m.start()])
            tok = m.group(0)
            if tok.startswith("<!--"):
                partes.append(self.comentario(tok))
            elif tok.startswith("<!DOCTYPE"):
                partes.append(cabecalho(origem))
                com_cabecalho = True
            elif tok.startswith("<?"):
                partes.append(tok)
            else:
                partes.append(self.tag(tok, doc))
            pos = m.end()
        partes.append(texto[pos:])
        saida = "".join(partes)
        if not com_cabecalho:
            d = DECLARACAO.match(saida)
            fim = d.end() if d else 0
            saida = saida[:fim] + cabecalho(origem) + "\n" + saida[fim:]
        ET.fromstring(saida.encode("utf-8"))  # falha se o resultado não for XML bem formado
        return saida


def gerar(entrada: Path, tradutor: Tradutor) -> str:
    return tradutor.traduzir(entrada.read_text(encoding="utf-8"), origem=entrada.name)


def desatualizados(pares=PARES_2026_1, tradutor: Tradutor | None = None) -> list[Path]:
    """Versões em português que não correspondem à versão padrão atual."""
    tradutor = tradutor or Tradutor(ler_termos())
    return [
        saida
        for entrada, saida in pares
        if not saida.exists() or saida.read_text(encoding="utf-8") != gerar(entrada, tradutor)
    ]


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--entrada", type=Path, help="XML no formato padrão da ITC 2019")
    p.add_argument("--saida", type=Path, help="onde gravar a versão em português")
    p.add_argument("--termos", type=Path, default=TERMOS)
    p.add_argument(
        "--verificar",
        action="store_true",
        help="não grava: falha se alguma versão em português estiver desatualizada",
    )
    a = p.parse_args(argv)
    if (a.entrada is None) != (a.saida is None):
        p.error("--entrada e --saida vão juntos")
    pares = [(a.entrada, a.saida)] if a.entrada else PARES_2026_1
    tradutor = Tradutor(ler_termos(a.termos))

    if a.verificar:
        velhos = desatualizados(pares, tradutor)
        for s in velhos:
            print(f"desatualizada: {s}", file=sys.stderr)
        if not velhos:
            print("versões em português em dia com a versão padrão", file=sys.stderr)
        return 1 if velhos else 0

    for entrada, saida in pares:
        saida.write_text(gerar(entrada, tradutor), encoding="utf-8")
        print(f"gravado em {saida}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
