"""Valida images/<nome>/ e o docker-bake.hcl. Uso: python3 scripts/validar.py [--raiz <dir>]"""

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path

import yaml


def texto(v):
    return isinstance(v, str) and bool(v.strip())


def lista_de_textos(v):
    return isinstance(v, list) and all(isinstance(i, str) for i in v)


def texto_ou_nulo(v):
    return v is None or isinstance(v, str)


CAMPOS = {
    "upstream": (texto, "texto não vazio"),
    "tag": (texto, "texto não vazio"),
    "contexto_git": (texto_ou_nulo, "texto ou null"),
    "visibilidade": (lambda v: v in ("publico", "privado"), "publico ou privado"),
    "licenca": (texto, "texto não vazio"),
    "rootless": (lambda v: v is True or isinstance(v, dict), "true ou {motivo, mitigacao}"),
    "teste": (lambda v: isinstance(v, dict), "um mapa"),
}

CAMPOS_TESTE = {
    "comando": (lista_de_textos, "lista de textos"),
    "entrypoint": (texto_ou_nulo, "texto ou null"),
    "saida": (texto, "texto não vazio"),
    "tmpfs": (lista_de_textos, "lista de textos"),
}


def checar_campos(dados, campos, prefixo=""):
    for campo, (vale, esperado) in campos.items():
        if campo not in dados:
            yield f"campo {prefixo}{campo} ausente"
        elif not vale(dados[campo]):
            yield f"campo {prefixo}{campo} deve ser {esperado}"


PALAVRA = re.compile(r"""(?:"(?:\\.|[^"\\])*"|'[^']*'|\\.|[^\s"'\\])+""")
HEREDOC = re.compile(r"""\d*<<(-?)(["']?)([A-Za-z_][\w.-]*)\2""")


def instrucoes(conteudo):
    """Uma instrução por item: junta continuações e salta comentários e corpos de heredoc."""
    linhas = iter(conteudo.splitlines())
    partes = []
    for linha in linhas:
        if not linha.strip() or linha.lstrip().startswith("#"):
            continue
        if linha.rstrip().endswith("\\"):
            partes.append(linha.rstrip()[:-1])
            continue
        instrucao, partes = "".join([*partes, linha]), []
        yield instrucao
        if instrucao.split()[0].upper() not in ("RUN", "COPY", "ADD"):
            continue
        for palavra in PALAVRA.findall(instrucao):
            if heredoc := HEREDOC.fullmatch(palavra):
                for corpo in linhas:
                    if (corpo.lstrip("\t") if heredoc[1] else corpo) == heredoc[3]:
                        break
    if partes:
        yield "".join(partes)


def ler_dockerfile(caminho):
    """Devolve (imagens externas dos FROM, imagem e último USER do estágio final)."""
    externas, estagios, estagio = [], {}, {"imagem": None, "usuario": None}
    for partes in filter(None, map(str.split, instrucoes(caminho.read_text()))):
        instrucao = partes[0].upper()
        if instrucao == "USER" and len(partes) > 1:
            estagio["usuario"] = partes[1]
        elif instrucao == "FROM":
            args = [p for p in partes[1:] if not p.startswith("--")]
            if not args:
                raise ValueError("FROM sem imagem")
            anterior = estagios.get(args[0].lower())
            if anterior:
                estagio = dict(anterior)  # herda a imagem e o USER
            else:
                estagio = {"imagem": args[0], "usuario": None}
                if args[0] != "scratch":
                    externas.append(args[0])
            if len(args) == 3 and args[1].upper() == "AS":
                estagios[args[2].lower()] = estagio
    return externas, estagio["imagem"], estagio["usuario"]


def validar_rootless(rootless):
    motivo = rootless.get("motivo")
    mitigacao = rootless.get("mitigacao")
    if not texto(motivo):
        yield "exceção de rootless sem motivo"
    if not (mitigacao and lista_de_textos(mitigacao) and all(map(texto, mitigacao))):
        yield "exceção de rootless sem mitigacao"


def contextos_do_bake(bake, nome):
    """Contextos nomeados do target: {nome no FROM: origem}."""
    bloco = re.search(rf'^target "{nome}" \{{\n(.*?)^\}}', bake, re.MULTILINE | re.DOTALL)
    mapa = bloco and re.search(r"^\s*contexts\s*=\s*\{(.*?)\}", bloco[1], re.MULTILINE | re.DOTALL)
    return dict(re.findall(r'^\s*"([^"]+)"\s*=\s*"([^"]*)"', mapa[1], re.MULTILINE)) if mapa else {}


def validar_contextos(contextos):
    """Sem Dockerfile local, o digest das bases vem dos contexts do bake."""
    if not contextos:
        yield "contexto_git sem contexts no docker-bake.hcl"
    for nome, origem in contextos.items():
        if not re.fullmatch(rf"docker-image://{re.escape(nome)}@sha256:[0-9a-f]{{64}}", origem):
            yield f"contexts {nome} deve ser docker-image://{nome}@sha256:<64 hex>"


def validar_tag_e_from(dados, dockerfile):
    tag, contexto = dados["tag"], dados["contexto_git"]
    terceiro = dados["upstream"] != "proprio"
    externas, final = [], None
    if dockerfile.is_file():
        externas, final, _ = ler_dockerfile(dockerfile)
    if not all(re.search(r"@sha256:[0-9a-f]{64}$", ref) for ref in externas):
        yield "FROM sem digest"

    if not terceiro and contexto is not None:
        sha = re.search(r"#([0-9a-f]{40})$", contexto)
        if not sha:
            yield "contexto_git sem SHA de 40 caracteres"
        elif tag != sha[1][:7]:
            yield f"tag {tag} difere dos 7 primeiros caracteres do SHA ({sha[1][:7]})"
        return

    if not dockerfile.is_file():
        yield "Dockerfile ausente"
        return

    if not terceiro:
        token = rf"(?<![0-9.]){re.escape(tag)}(?!\.?\d)"
        if not re.search(token, dockerfile.read_text()):
            yield f"tag {tag} não aparece no Dockerfile"
        return

    if final is None:
        yield "Dockerfile sem FROM"
        return
    tag_from = final.split("@")[0].rsplit("/", 1)[-1].partition(":")[2]
    if tag != tag_from:
        yield f"tag {tag} difere da tag do FROM final ({tag_from or 'sem tag'})"


def validar_image_yaml(diretorio, bake):
    caminho = diretorio / "image.yaml"
    if not caminho.is_file():
        yield "image.yaml ausente"
        return
    try:
        dados = yaml.safe_load(caminho.read_text())
    except yaml.YAMLError:
        yield "image.yaml não é YAML válido"
        return
    if not isinstance(dados, dict):
        yield "image.yaml deve ser um mapa"
        return

    erros = list(checar_campos(dados, CAMPOS))
    if isinstance(dados.get("teste"), dict):
        erros += checar_campos(dados["teste"], CAMPOS_TESTE, "teste.")
    if erros:
        yield from erros
        return

    dockerfile = diretorio / "Dockerfile"
    try:
        yield from validar_tag_e_from(dados, dockerfile)
        if dados["contexto_git"] is not None:
            yield from validar_contextos(contextos_do_bake(bake, diretorio.name))

        if dados["rootless"] is not True:
            yield from validar_rootless(dados["rootless"])
        elif dockerfile.is_file():
            usuario = ler_dockerfile(dockerfile)[2]
            if usuario and usuario.split(":")[0] in ("root", "0"):
                yield f"rootless: true, mas o último USER é {usuario}"
    except ValueError as erro:
        yield str(erro)


def data_iso(v):
    if not (isinstance(v, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", v)):
        return False
    try:
        date.fromisoformat(v)
    except ValueError:
        return False
    return True


def validar_vex(diretorio):
    caminho = diretorio / "vex.json"
    if not caminho.is_file():
        return
    try:
        statements = json.loads(caminho.read_text()).get("statements", [])
        if not isinstance(statements, list):
            yield "vex.json: statements não é uma lista"
            return
        for n, statement in enumerate(statements, 1):
            if not data_iso(statement.get("validade")):
                nome = statement.get("vulnerability", {}).get("name", f"statement {n}")
                yield f"VEX {nome} sem validade em AAAA-MM-DD"
    except (json.JSONDecodeError, AttributeError, TypeError):
        yield "vex.json não é um documento OpenVEX válido"


def validar(raiz):
    """Gera pares (imagem, motivo), um por problema."""
    bake = raiz / "docker-bake.hcl"
    conteudo = bake.read_text() if bake.is_file() else ""
    targets = set(re.findall(r'^target "([a-z0-9-]+)"', conteudo, re.MULTILINE))
    diretorios = {d.name: d for d in (raiz / "images").glob("*") if d.is_dir()}

    for nome, diretorio in sorted(diretorios.items()):
        if nome not in targets:
            yield nome, "sem target no docker-bake.hcl"
        for motivo in (*validar_image_yaml(diretorio, conteudo), *validar_vex(diretorio)):
            yield nome, motivo
    for nome in sorted(targets - diretorios.keys()):
        yield nome, "target no docker-bake.hcl sem diretório em images/"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raiz", type=Path, default=Path(__file__).resolve().parent.parent)
    erros = list(validar(parser.parse_args().raiz))
    for nome, motivo in erros:
        print(f"ERRO {nome}: {motivo}")
    return 1 if erros else 0


if __name__ == "__main__":
    sys.exit(main())
