import os
import re
import subprocess
from pathlib import Path

import yaml

ORCA = Path(__file__).resolve().parent.parent / "images" / "orca"
SCRIPTS = ("entrypoint.sh", "homelab-guard", "wrappers/terraform", "wrappers/ansible-playbook")


def ler(nome):
    return (ORCA / nome).read_text()


def test_orca_base_debian_13_com_digest():
    assert re.search(r"^FROM debian:13[^\s]*@sha256:[0-9a-f]{64}", ler("Dockerfile"), re.M)


def test_orca_tarball_com_sha256_conferido():
    d = ler("Dockerfile")
    assert "v1.4.323" in d
    assert re.search(r"sha256sum -c|echo .*[0-9a-f]{64}", d)


def test_orca_claude_code_e_codex_fixos():
    d = ler("Dockerfile")
    assert "@anthropic-ai/claude-code@2.1.332" in d
    assert "@openai/codex@0.175.0" in d


def test_orca_roda_sem_root():
    assert re.search(r"^USER\s+(orca|1000)", ler("Dockerfile"), re.M)


def test_orca_sem_supervise():
    assert "--supervise" not in ler("Dockerfile") + ler("entrypoint.sh")


def test_orca_serve_com_no_pairing():
    assert "--no-pairing" in ler("entrypoint.sh")


def test_orca_so_o_cliente_docker():
    d = ler("Dockerfile")
    assert "docker-ce " not in d and "docker-ce-cli" in d


def test_orca_nenhum_segredo_na_imagem():
    for nome in ("Dockerfile", *SCRIPTS):
        assert not re.search(r"(?i)(token|senha|password|secret)\s*=", ler(nome)), nome


def test_orca_scripts_sem_jinja():
    for nome in SCRIPTS:
        assert not re.search(r"\{\{|\{%", ler(nome)), nome


def test_orca_smoke_confere_no_pairing():
    dados = yaml.safe_load(ler("image.yaml"))
    assert (dados["upstream"], dados["tag"], dados["visibilidade"]) == ("proprio", "1.4.323", "privado")
    assert dados["teste"]["entrypoint"] == "orca-ide"
    assert dados["teste"]["comando"] == ["serve", "--help"]
    assert dados["teste"]["saida"] == "--no-pairing"


def guard(cwd, **env):
    return subprocess.run(
        ["bash", str(ORCA / "homelab-guard")],
        capture_output=True,
        text=True,
        cwd=cwd,
        env={"PATH": os.environ["PATH"], **env},
    )


def test_orca_guard_sem_env_recusa(tmp_path):
    proc = guard(tmp_path)
    assert proc.returncode == 1
    assert "HOMELAB_NAS_MOUNT" in proc.stderr


def test_orca_guard_fora_do_share_recusa(tmp_path):
    proc = guard(
        tmp_path,
        HOMELAB_NAS_MOUNT=str(tmp_path),
        HOMELAB_DIR=str(tmp_path),
        HOMELAB_ARQUIVOS_LOCAIS="arquivo",
    )
    assert proc.returncode == 1
    assert "esperado smb2" in proc.stderr
