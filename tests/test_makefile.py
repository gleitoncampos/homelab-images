import os
import re
import subprocess
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent

FERRAMENTAS = ("HADOLINT", "TRIVY", "DOCKLE", "SYFT", "ACTIONLINT", "ZIZMOR")
ALVOS = "check lint build scan patch gate rootless smoke dockle sbom cadeia".split()


def makefile():
    return (RAIZ / "Makefile").read_text()


def test_patch_tolera_falha_do_copa():
    receita = re.search(r"^patch:.*\n((?:\t.*\n)+)", makefile(), re.MULTILINE)[1]
    aviso = 'echo "::warning::copa falhou para $(IMG); imagem segue sem patch"'
    assert re.search(rf"\|\| \{{ {re.escape(aviso)}; docker tag [^;]+; \}}", receita)


def test_ferramentas_pinadas():
    linhas = [linha for linha in makefile().splitlines() if "_IMAGE :=" in linha]
    assert sorted(linha.split("_IMAGE")[0] for linha in linhas) == sorted(FERRAMENTAS)
    for linha in linhas:
        assert re.fullmatch(r"[A-Z_]+_IMAGE := \S+:\S+@sha256:[0-9a-f]{64}", linha), linha

    for alvo in ALVOS:
        assert re.search(rf"^{alvo}:", makefile(), re.MULTILINE), alvo


DOCKER_SBOM = """#!/bin/bash
printf '%s\\n' "$*" >> "$REGISTRO"
head -c "$TAMANHO" /dev/zero
"""


def rodar_sbom(tmp_path, tamanho):
    """Roda `make sbom` com um docker falso que escreve um SBOM de `tamanho` bytes."""
    repo, binarios = tmp_path / "repo", tmp_path / "bin"
    (repo / "images" / "x").mkdir(parents=True)
    (repo / "images" / "x" / "image.yaml").write_text("tag: '1'\n")
    (repo / "Makefile").write_text(makefile())
    binarios.mkdir()
    (binarios / "docker").write_text(DOCKER_SBOM)
    (binarios / "docker").chmod(0o755)
    socket = tmp_path / "docker.sock"
    socket.touch()
    registro = tmp_path / "chamadas"
    processo = subprocess.run(
        ["make", "-s", "sbom", "IMG=x", f"DOCKER_SOCK={socket}"],
        cwd=repo,
        env={
            **os.environ,
            "PATH": os.pathsep.join([str(binarios), os.environ["PATH"]]),
            "REGISTRO": str(registro),
            "TAMANHO": str(tamanho),
        },
        capture_output=True,
        text=True,
    )
    return processo, repo, registro.read_text().splitlines()


def test_sbom_sem_lista_de_arquivos_e_tmp_em_disco(tmp_path):
    processo, repo, chamadas = rodar_sbom(tmp_path, 10)
    assert processo.returncode == 0, processo.stderr
    (chamada,) = chamadas
    # O actions/attest recusa SBOM de 16 MiB ou mais: só pacotes, sem a lista de arquivos.
    assert "-e SYFT_FILE_METADATA_SELECTION=none " in chamada
    # Sem isto os arquivos voltam ao SPDX pela relação de posse com o pacote.
    assert "-e SYFT_RELATIONSHIPS_PACKAGE_FILE_OWNERSHIP=false " in chamada
    # /tmp em RAM estoura o runner com a imagem de 6 GB do hermes.
    assert "--tmpfs" not in chamada
    assert f"-v {repo}/out/.tmp:/tmp " in chamada
    assert (repo / "out" / ".tmp").is_dir()


def test_sbom_de_16_mib_reprova(tmp_path):
    limite = 16 * 1024 * 1024
    processo, repo, _ = rodar_sbom(tmp_path, limite - 1)
    assert processo.returncode == 0, processo.stderr
    processo, repo, _ = rodar_sbom(tmp_path / "outro", limite)
    assert processo.returncode != 0
    assert "ERRO sbom" in processo.stdout + processo.stderr
