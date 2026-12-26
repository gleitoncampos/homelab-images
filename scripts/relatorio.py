"""Gera o relatório estático das imagens: dados.json e index.html.

Uso: python3 scripts/relatorio.py --entrada <dir> [--raiz <dir>] --saida <dir> [--hoje AAAA-MM-DD]
"""

import argparse
import json
from datetime import date
from html import escape
from pathlib import Path
from string import Template

import yaml

from gate import ler_vex, vigentes

COLUNAS = (
    "Imagem",
    "Upstream",
    "Tag",
    "Digest",
    "CVEs por severidade",
    "Rootless",
    "Último scan",
    "Exceções vigentes",
    "Aguardando upstream",
    "Publicada",
)

PAGINA = Template("""<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Estado das imagens</title>
<style>
body { font-family: system-ui, sans-serif; margin: 2rem; }
.tabela { overflow-x: auto; }
table { border-collapse: collapse; }
th, td { border: 1px solid #ccc; padding: .4rem .6rem; text-align: left; vertical-align: top; }
th { background: #f2f2f2; }
</style>
</head>
<body>
<h1>Estado das imagens</h1>
<div class="tabela">
<table>
<thead>
<tr>$cabecalho</tr>
</thead>
<tbody>
$linhas
</tbody>
</table>
</div>
</body>
</html>
""")


def coletar(entrada, raiz, hoje):
    """Devolve um dicionário por subdiretório de entrada, em ordem de nome."""
    imagens = []
    for diretorio in sorted(d for d in entrada.iterdir() if d.is_dir()):
        nome = diretorio.name
        estado = json.loads((diretorio / "estado.json").read_text())
        caminho = diretorio / "resumo.json"
        resumo = json.loads(caminho.read_text()) if caminho.is_file() else {}
        meta = yaml.safe_load((raiz / "images" / nome / "image.yaml").read_text())
        statements = ler_vex(raiz / "images" / nome / "vex.json")
        rootless = meta["rootless"]
        imagens.append(
            {
                "nome": nome,
                "upstream": meta["upstream"],
                "tag": meta["tag"],
                "digest": estado["digest"],
                "contagem": resumo.get("contagem"),
                "rootless": True if rootless is True else {"motivo": rootless["motivo"]},
                "data_scan": estado["data_scan"],
                "vex": [
                    {"cve": s["vulnerability"]["name"], "validade": s["validade"]}
                    for s in vigentes(statements, hoje)
                ],
                "aguardando_upstream": resumo.get("aguardando_upstream"),
                "publicada": estado["publicada"],
            }
        )
    return imagens


def celulas(imagem):
    """Texto de cada coluna, ainda sem escape."""
    contagem, aguardando = imagem["contagem"], imagem["aguardando_upstream"]
    rootless = imagem["rootless"]
    return (
        imagem["nome"],
        imagem["upstream"],
        imagem["tag"],
        imagem["digest"] or "—",
        "—" if contagem is None else ", ".join(f"{s} {n}" for s, n in contagem.items()),
        "sim" if rootless is True else f"exceção: {rootless['motivo']}",
        imagem["data_scan"] or "—",
        ", ".join(f"{v['cve']} até {v['validade']}" for v in imagem["vex"]) or "nenhuma",
        "—"
        if aguardando is None
        else ", ".join(f"{i['id']} ({i['pacote']})" for i in aguardando) or "nenhuma",
        "sim" if imagem["publicada"] else "não publicada",
    )


def renderizar(imagens):
    linhas = (
        "<tr>" + "".join(f"<td>{escape(str(c))}</td>" for c in celulas(i)) + "</tr>"
        for i in imagens
    )
    return PAGINA.substitute(
        cabecalho="".join(f"<th>{c}</th>" for c in COLUNAS),
        linhas="\n".join(linhas),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--entrada", type=Path, required=True)
    parser.add_argument("--raiz", type=Path, default=Path(__file__).resolve().parent.parent)
    parser.add_argument("--saida", type=Path, required=True)
    parser.add_argument("--hoje", type=date.fromisoformat, default=date.today())
    args = parser.parse_args()

    imagens = coletar(args.entrada, args.raiz, args.hoje)
    args.saida.mkdir(parents=True, exist_ok=True)
    (args.saida / "dados.json").write_text(json.dumps(imagens, ensure_ascii=False, indent=2) + "\n")
    (args.saida / "index.html").write_text(renderizar(imagens))


if __name__ == "__main__":
    main()
