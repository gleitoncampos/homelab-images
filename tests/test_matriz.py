import json
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def matriz(tmp_path, *arquivos, todas=False):
    for nome in ("beta", "alfa"):
        (tmp_path / "images" / nome).mkdir(parents=True)
    (tmp_path / "images" / ".gitkeep").touch()
    lista = tmp_path / "arquivos.txt"
    lista.write_text("".join(f"{a}\n" for a in arquivos))
    args = ["--arquivos", str(lista), *(["--todas"] if todas else [])]
    proc = subprocess.run(
        [sys.executable, str(RAIZ / "scripts" / "matriz.py"), *args],
        cwd=tmp_path,
        capture_output=True,
        text=True,
    )
    assert (proc.returncode, proc.stderr) == (0, "")
    return json.loads(proc.stdout)


def test_so_a_imagem_alterada(tmp_path):
    assert matriz(tmp_path, "images/beta/Dockerfile", "", "images/.gitkeep") == ["beta"]


def test_script_alterado_reconstroi_todas(tmp_path):
    assert matriz(tmp_path, "scripts/gate.py") == ["alfa", "beta"]


def test_bake_alterado_reconstroi_todas(tmp_path):
    assert matriz(tmp_path, "docker-bake.hcl") == ["alfa", "beta"]


def test_makefile_alterado_reconstroi_todas(tmp_path):
    assert matriz(tmp_path, "Makefile") == ["alfa", "beta"]


def test_cadeia_alterada_reconstroi_todas(tmp_path):
    assert matriz(tmp_path, ".github/workflows/cadeia.yml") == ["alfa", "beta"]


def test_requirements_do_ci_reconstroi_todas(tmp_path):
    assert matriz(tmp_path, "requirements-ci.txt") == ["alfa", "beta"]


def test_readme_nao_reconstroi_nada(tmp_path):
    assert matriz(tmp_path, "README.md") == []


def test_diretorio_apagado_nao_entra(tmp_path):
    assert matriz(tmp_path, "images/gama/Dockerfile", "images/alfa/image.yaml") == ["alfa"]


def test_todas_lista_todos_os_diretorios(tmp_path):
    assert matriz(tmp_path, todas=True) == ["alfa", "beta"]
