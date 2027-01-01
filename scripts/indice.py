"""Gera o índice de releases que o customDatasource do Renovate consome: <nome>.json por imagem.

O releaseTimestamp é a primeira vez que a versão apareceu no índice, e o índice publicado é a
única memória disso: erro de leitura que não seja 404 aborta antes de gravar qualquer arquivo.

Uso: python3 scripts/indice.py --entrada <dir> --url <base> [--raiz <dir>] --saida <dir>
     [--agora AAAA-MM-DDTHH:MM:SSZ]
"""

import argparse
import json
import re
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import yaml


def mesclar(anterior: dict, atuais: dict[str, tuple[str, str]], agora: str) -> dict:
    """Junta o índice publicado, {nome: {"releases": [...]}}, com {nome: (versão, digest)}."""
    saida = {}
    for nome in sorted(anterior.keys() | atuais.keys()):
        releases = {r["version"]: dict(r) for r in anterior.get(nome, {"releases": []})["releases"]}
        if nome in atuais:
            versao, digest = atuais[nome]
            # Rebuild da mesma versão troca o digest e mantém a data.
            data = releases[versao]["releaseTimestamp"] if versao in releases else agora
            releases[versao] = {"version": versao, "releaseTimestamp": data, "digest": digest}
        for r in releases.values():
            if not re.fullmatch(r"sha256:[0-9a-f]{64}", r["digest"]):
                raise ValueError(f"{nome} {r['version']}: digest inválido: {r['digest']!r}")
        saida[nome] = {
            "releases": sorted(
                releases.values(), key=lambda r: (r["releaseTimestamp"], r["version"])
            )
        }
    return saida


def baixar(url):
    """Índice publicado, ou None se ele ainda não existe."""
    try:
        with urllib.request.urlopen(url, timeout=30) as resposta:
            return json.load(resposta)
    except urllib.error.HTTPError as erro:
        if erro.code == 404:
            return None
        raise


def publicadas(entrada, raiz, nomes):
    """{nome: (tag, digest)} das imagens que o relatório viu publicadas neste run."""
    atuais = {}
    for nome in nomes:
        caminho = entrada / nome / "estado.json"
        if not caminho.is_file():
            continue
        estado = json.loads(caminho.read_text())
        if estado["publicada"]:
            meta = yaml.safe_load((raiz / "images" / nome / "image.yaml").read_text())
            atuais[nome] = (meta["tag"], estado["digest"])
    return atuais


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--entrada", type=Path, required=True)
    parser.add_argument("--url", required=True)
    parser.add_argument("--raiz", type=Path, default=Path(__file__).resolve().parent.parent)
    parser.add_argument("--saida", type=Path, required=True)
    parser.add_argument("--agora", default=f"{datetime.now(timezone.utc):%Y-%m-%dT%H:%M:%SZ}")
    args = parser.parse_args()

    # Todas as imagens, não só as deste run: o deploy troca o site inteiro.
    nomes = sorted(d.name for d in (args.raiz / "images").iterdir() if d.is_dir())
    anterior = {}
    for nome in nomes:
        indice = baixar(f"{args.url}/{nome}.json")
        if indice is not None:
            anterior[nome] = indice
    indices = mesclar(anterior, publicadas(args.entrada, args.raiz, nomes), args.agora)

    args.saida.mkdir(parents=True, exist_ok=True)
    for nome, indice in indices.items():
        (args.saida / f"{nome}.json").write_text(json.dumps(indice, indent=2) + "\n")


if __name__ == "__main__":
    main()
