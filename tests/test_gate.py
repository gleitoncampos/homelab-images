import json
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
FIXTURES = RAIZ / "tests" / "fixtures" / "gate"
ITEM = {"id": "CVE-2026-0001", "pacote": "libx", "severidade": "HIGH", "corrigida_em": "1.1"}
ZERO = {"CRITICAL": 0, "HIGH": 0, "MEDIUM": 0, "LOW": 0, "UNKNOWN": 0}
BUCKETS = ("bloqueios", "aguardando_upstream", "sem_correcao", "aceitas_vex", "avisos")


def gate(tmp_path, trivy, vex="ausente", hoje="2026-12-26"):
    saida = tmp_path / "resumo.json"
    args = [
        "--trivy", str(FIXTURES / f"{trivy}.json"),
        "--vex", str(FIXTURES / f"{vex}.json"),
        "--saida", str(saida),
    ]
    if hoje:
        args += ["--hoje", hoje]
    proc = subprocess.run(
        [sys.executable, str(RAIZ / "scripts" / "gate.py"), *args],
        capture_output=True,
        text=True,
    )
    assert all(linha.startswith("BLOQUEIO ") for linha in proc.stderr.splitlines())
    assert bool(proc.stderr) == (proc.returncode == 1)
    return proc.returncode, json.loads(saida.read_text())


def resumo(severidade=None, **buckets):
    contagem = dict(ZERO)
    if severidade:
        contagem[severidade] = 1
    return {**{b: [] for b in BUCKETS}, **buckets, "contagem": contagem}


def test_os_high_com_correcao_bloqueia(tmp_path):
    assert gate(tmp_path, "os_high_com_correcao") == (1, resumo("HIGH", bloqueios=[ITEM]))


def test_bloqueio_diz_o_motivo_no_stderr(tmp_path, monkeypatch, capsys):
    monkeypatch.syspath_prepend(str(RAIZ / "scripts"))
    import gate as modulo

    args = [
        "gate.py",
        "--trivy", str(FIXTURES / "os_high_com_correcao.json"),
        "--vex", str(FIXTURES / "ausente.json"),
        "--saida", str(tmp_path / "resumo.json"),
    ]
    monkeypatch.setattr(sys, "argv", args)
    assert modulo.main() == 1
    instalada = json.loads((FIXTURES / "os_high_com_correcao.json").read_text())["Results"][0][
        "Vulnerabilities"
    ][0]["InstalledVersion"]
    assert capsys.readouterr().err == f"BLOQUEIO CVE-2026-0001 libx {instalada} -> 1.1\n"


def test_os_critical_sem_correcao_nao_bloqueia(tmp_path):
    item = {**ITEM, "severidade": "CRITICAL", "corrigida_em": ""}
    assert gate(tmp_path, "os_critical_sem_correcao") == (
        0,
        resumo("CRITICAL", sem_correcao=[item]),
    )


def test_lang_high_com_correcao_vai_para_aguardando_upstream(tmp_path):
    assert gate(tmp_path, "lang_high_com_correcao") == (
        0,
        resumo("HIGH", aguardando_upstream=[ITEM]),
    )


def test_medium_com_correcao_nao_bloqueia(tmp_path):
    assert gate(tmp_path, "os_medium_com_correcao") == (0, resumo("MEDIUM"))


def test_vex_valido_aceita(tmp_path):
    esperado = (0, resumo("HIGH", aceitas_vex=[ITEM]))
    assert gate(tmp_path, "os_high_com_correcao", "vex_2026-12-26") == esperado
    assert gate(tmp_path, "os_high_com_correcao", "vex_false_positive") == esperado


def test_vex_vencido_volta_a_bloquear(tmp_path):
    assert gate(tmp_path, "os_high_com_correcao", "vex_2026-12-25") == (
        1,
        resumo("HIGH", bloqueios=[ITEM]),
    )


def test_vex_com_outro_status_nao_aceita(tmp_path):
    assert gate(tmp_path, "os_high_com_correcao", "vex_affected") == (
        1,
        resumo("HIGH", bloqueios=[ITEM]),
    )


def test_hoje_padrao_e_a_data_do_dia(tmp_path):
    assert gate(tmp_path, "os_high_com_correcao", "vex_2000-01-01", hoje=None)[0] == 1
    assert gate(tmp_path, "os_high_com_correcao", "vex_9999-12-31", hoje=None)[0] == 0


def test_vex_de_cve_ausente_gera_aviso(tmp_path):
    assert gate(tmp_path, "results_ausente", "vex_9999-12-31") == (
        0,
        resumo(avisos=["VEX cita CVE-2026-0001 ausente do scan"]),
    )


def test_vulnerabilities_null_conta_zero(tmp_path):
    assert gate(tmp_path, "vulnerabilities_null") == (0, resumo())


def test_results_ausente_conta_zero(tmp_path):
    assert gate(tmp_path, "results_ausente") == (0, resumo())


def test_cve_repetida_em_dois_results_conta_uma_vez(tmp_path):
    assert gate(tmp_path, "cve_repetida") == (1, resumo("HIGH", bloqueios=[ITEM]))


def test_vex_de_outra_cve_nao_libera_o_bloqueio(tmp_path):
    assert gate(tmp_path, "os_high_com_correcao", "vex_outra_cve") == (
        1,
        resumo("HIGH", bloqueios=[ITEM], avisos=["VEX cita CVE-2026-9999 ausente do scan"]),
    )
