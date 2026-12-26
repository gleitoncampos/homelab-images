"""Matriz de imagens a reconstruir, a partir dos arquivos alterados.

Uso: python3 scripts/matriz.py --arquivos <um caminho por linha> [--todas]
Roda na raiz do repositório.
"""

import argparse
import json
import sys
from pathlib import Path

COMUNS = ("docker-bake.hcl", "Makefile", "requirements-ci.txt", ".github/workflows/cadeia.yml")


def matriz(alterados, imagens, todas=False):
    if todas or any(c.startswith("scripts/") or c in COMUNS for c in alterados):
        return sorted(imagens)
    citadas = {c.split("/")[1] for c in alterados if c.startswith("images/")}
    return sorted(citadas & imagens)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--arquivos", type=Path, required=True)
    parser.add_argument("--todas", action="store_true")
    args = parser.parse_args()

    imagens = {d.name for d in Path("images").iterdir() if d.is_dir()}
    print(json.dumps(matriz(args.arquivos.read_text().splitlines(), imagens, args.todas)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
