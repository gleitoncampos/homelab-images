import subprocess
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
FIXTURES = RAIZ / "tests" / "fixtures" / "validar"


def validar(caso):
    proc = subprocess.run(
        [sys.executable, str(RAIZ / "scripts" / "validar.py"), "--raiz", str(FIXTURES / caso)],
        capture_output=True,
        text=True,
    )
    assert proc.stderr == ""
    return proc.returncode, proc.stdout.splitlines()


def test_imagem_valida_passa():
    assert validar("valida") == (0, [])


def test_sem_imagens_passa():
    assert validar("sem_imagens") == (0, [])


def test_campo_obrigatorio_ausente_reprova():
    assert validar("campo_ausente") == (1, ["ERRO x: campo licenca ausente"])


def test_from_sem_digest_reprova():
    assert validar("from_sem_digest") == (1, ["ERRO x: FROM sem digest"])


def test_rootless_excecao_completa_passa():
    assert validar("excecao_completa") == (0, [])


def test_rootless_excecao_sem_motivo_reprova():
    assert validar("excecao_sem_motivo") == (1, ["ERRO x: exceção de rootless sem motivo"])


def test_rootless_excecao_sem_mitigacao_reprova():
    assert validar("excecao_sem_mitigacao") == (1, ["ERRO x: exceção de rootless sem mitigacao"])


def test_user_root_com_rootless_true_reprova():
    assert validar("user_root") == (1, ["ERRO x: rootless: true, mas o último USER é 0:0"])


def test_vex_sem_validade_reprova():
    assert validar("vex_sem_validade") == (
        1,
        ["ERRO x: VEX CVE-2026-0001 sem validade em AAAA-MM-DD"],
    )


def test_diretorio_sem_target_no_bake_reprova():
    assert validar("diretorio_sem_target") == (1, ["ERRO x: sem target no docker-bake.hcl"])


def test_target_sem_diretorio_reprova():
    assert validar("target_sem_diretorio") == (
        1,
        ["ERRO y: target no docker-bake.hcl sem diretório em images/"],
    )


def test_tag_diferente_do_from_reprova():
    assert validar("tag_diferente") == (
        1,
        ["ERRO x: tag v3.13.2 difere da tag do FROM final (v3.14.0)"],
    )


def test_tag_do_from_segue_o_estagio_final():
    assert validar("tag_estagio_final") == (0, [])


def test_contexto_git_tag_e_sha7():
    assert validar("contexto_git_ok") == (0, [])
    assert validar("contexto_git_tag_errada") == (
        1,
        ["ERRO x: tag abcdef0 difere dos 7 primeiros caracteres do SHA (0123456)"],
    )


def test_proprio_sem_digest_passa():
    assert validar("proprio") == (0, [])


def test_proprio_tag_fora_do_dockerfile_reprova():
    assert validar("proprio_tag_ausente") == (1, ["ERRO x: tag 1.1.0 não aparece no Dockerfile"])


def test_proprio_from_externo_sem_digest_reprova():
    assert validar("proprio_from_sem_digest") == (1, ["ERRO x: FROM sem digest"])


def test_proprio_tag_casa_como_token():
    assert validar("proprio_tag_token") == (1, ["ERRO x: tag 1.0.0 não aparece no Dockerfile"])


def test_user_root_no_estagio_final_reprova():
    erro = (1, ["ERRO x: rootless: true, mas o último USER é root"])
    assert validar("user_root_estagio_final") == erro
    assert validar("user_root_herdado") == erro
    assert validar("user_root_so_no_build") == (0, [])


def test_proprio_tag_com_prefixo_v_e_nome_de_arquivo_passa():
    assert validar("proprio_tag_prefixo_v") == (0, [])
    assert validar("proprio_tag_nome_arquivo") == (0, [])


SHA = "a" * 64


def repo(tmp_path, dockerfile, vex=None):
    """Repositório mínimo com uma imagem `x` de terceiro, tag v1."""
    imagem = tmp_path / "images" / "x"
    imagem.mkdir(parents=True)
    (tmp_path / "docker-bake.hcl").write_text('target "x" {}\n')
    (imagem / "image.yaml").write_text(
        "upstream: ex.com/x\ntag: v1\ncontexto_git: null\nvisibilidade: publico\n"
        "licenca: MIT\nrootless: true\n"
        'teste: {comando: [], entrypoint: null, saida: "x", tmpfs: []}\n'
    )
    (imagem / "Dockerfile").write_text(dockerfile)
    if vex is not None:
        (imagem / "vex.json").write_text(vex)
    return tmp_path


FROM = f"FROM ex.com/x:v1@sha256:{SHA}\n"


@pytest.mark.parametrize("sha, erro", [
    ("0123456789abcdef0123456789abcdef01234567", None),
    ("0123456", "contexto_git sem SHA de 40 caracteres"),
    ("feat/docker", "contexto_git sem SHA de 40 caracteres"),
])
def test_contexto_git_exige_sha40(tmp_path, sha, erro):
    """Imagem com contexto_git não tem Dockerfile local, e a referência é o SHA inteiro."""
    repo_git(tmp_path, sha, {"ubuntu:24.04": f"docker-image://ubuntu:24.04@sha256:{SHA}"})
    assert validar(tmp_path) == ((1, [f"ERRO x: {erro}"]) if erro else (0, []))


def repo_git(tmp_path, sha, contexts):
    """Repositório mínimo com uma imagem `x` construída de um contexto git."""
    repo(tmp_path, FROM)
    (tmp_path / "images" / "x" / "Dockerfile").unlink()
    (tmp_path / "images" / "x" / "image.yaml").write_text(
        'upstream: proprio\ntag: "0123456"\n'
        f'contexto_git: "https://github.com/exemplo/fork.git#{sha}"\n'
        "visibilidade: publico\nlicenca: MIT\nrootless: true\n"
        'teste: {comando: [], entrypoint: null, saida: "x", tmpfs: []}\n'
    )
    linhas = "".join(f'    "{nome}" = "{valor}"\n' for nome, valor in contexts.items())
    (tmp_path / "docker-bake.hcl").write_text(f'target "x" {{\n  contexts = {{\n{linhas}  }}\n}}\n')
    return tmp_path


FIXADA = f"docker-image://ubuntu:24.04@sha256:{SHA}"
SEM_DIGEST = "contexts {0} deve ser docker-image://{0}@sha256:<64 hex>"


@pytest.mark.parametrize("contexts, erro", [
    ({"ubuntu:24.04": FIXADA}, None),
    ({}, "contexto_git sem contexts no docker-bake.hcl"),
    ({"ubuntu:24.04": "docker-image://ubuntu:24.04"}, SEM_DIGEST.format("ubuntu:24.04")),
    ({"node:24": FIXADA}, SEM_DIGEST.format("node:24")),
    ({"ubuntu:24.04": f"docker-image://ubuntu:24.04@sha256:{'a' * 63}"}, SEM_DIGEST.format("ubuntu:24.04")),
])
def test_contexto_git_exige_bases_com_digest(tmp_path, contexts, erro):
    repo_git(tmp_path, "0123456" + "0" * 33, contexts)
    assert validar(tmp_path) == ((1, [f"ERRO x: {erro}"]) if erro else (0, []))


@pytest.mark.parametrize(
    "dockerfile",
    [
        f"FROM \\\n  ex.com/x:v1@sha256:{SHA}\n",
        FROM + "USER \\\n# comentário no meio\n\n  root\n",
    ],
)
def test_continuacao_de_linha_e_uma_instrucao_so(tmp_path, dockerfile):
    codigo, saida = validar(repo(tmp_path, dockerfile))
    esperado = ["ERRO x: rootless: true, mas o último USER é root"] if "USER" in dockerfile else []
    assert (codigo, saida) == (bool(esperado), esperado)


def test_linha_continuada_nao_vira_instrucao(tmp_path):
    assert validar(repo(tmp_path, FROM + "RUN echo \\\n  USER root\n")) == (0, [])


@pytest.mark.parametrize(
    "heredoc",
    [
        "RUN <<EOF\nFROM outra\nUSER root\nEOF\n",
        "RUN <<-\"EOF\" bash\n\tUSER root\n\tEOF\n",
        "COPY <<a.txt <<b.txt /tmp/\nUSER root\na.txt\nUSER root\nb.txt\n",
    ],
)
def test_corpo_de_heredoc_nao_e_instrucao(tmp_path, heredoc):
    assert validar(repo(tmp_path, FROM + heredoc)) == (0, [])


@pytest.mark.parametrize("linha", ['RUN echo "a <<EOF"', "RUN echo $((1<<n))", "RUN cat <<<abc"])
def test_o_que_parece_heredoc_nao_esconde_o_resto(tmp_path, linha):
    assert validar(repo(tmp_path, f"{FROM}{linha}\nUSER root\n")) == (
        1,
        ["ERRO x: rootless: true, mas o último USER é root"],
    )


def test_from_com_platform_passa(tmp_path):
    dockerfile = FROM.replace("FROM ", "FROM --platform=linux/amd64 ")
    assert validar(repo(tmp_path, dockerfile)) == (0, [])


@pytest.mark.parametrize("linha", ["FROM --platform=linux/amd64", "FROM"])
def test_from_sem_imagem_reprova(tmp_path, linha):
    assert validar(repo(tmp_path, linha + "\n")) == (1, ["ERRO x: FROM sem imagem"])


@pytest.mark.parametrize("statements", ["{}", '""', "null", "1"])
def test_vex_statements_nao_lista_reprova(tmp_path, statements):
    caminho = repo(tmp_path, FROM, vex=f'{{"statements": {statements}}}')
    assert validar(caminho) == (1, ["ERRO x: vex.json: statements não é uma lista"])
