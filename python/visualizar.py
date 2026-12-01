#!/usr/bin/env python3
"""Gera a grade horária em HTML a partir da instância e de uma solução.

    python visualizar.py ../dados/2026_1/instancia_2026_1.xml \
        ../resultados/instancia_2026_1_versao_1/solucao.xml -o grade.html

A implementação está em `ag_tupc/grade.py`, para que `ag_tupc.main` possa gravar
as grades dentro da pasta de resultado de cada execução sem duplicar código.
Este arquivo permanece como interface de linha de comando avulsa, útil para
redesenhar a grade de uma solução já existente.
"""

from ag_tupc.grade import main

if __name__ == "__main__":
    raise SystemExit(main())
