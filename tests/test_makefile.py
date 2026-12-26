import re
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
