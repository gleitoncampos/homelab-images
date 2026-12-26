import json
import subprocess
import sys
from pathlib import Path

import yaml

RAIZ = Path(__file__).resolve().parent.parent
CONTAGEM = {"CRITICAL": 0, "HIGH": 2, "MEDIUM": 1, "LOW": 0, "UNKNOWN": 0}
ITEM = {"id": "CVE-2026-0001", "pacote": "libx", "severidade": "HIGH", "corrigida_em": "1.1"}


def gravar(caminho, dados):
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(json.dumps(dados))


def imagem(tmp_path, nome, rootless=True, publicada=True, com_resumo=True, vex=None):
    diretorio = tmp_path / "images" / nome
    diretorio.mkdir(parents=True)
    (diretorio / "image.yaml").write_text(
        yaml.safe_dump({"upstream": f"exemplo/{nome}", "tag": "1.0", "rootless": rootless})
    )
    if vex:
        statements = [
            {"vulnerability": {"name": c}, "status": "not_affected", "validade": v} for c, v in vex
        ]
        gravar(diretorio / "vex.json", {"statements": statements})
    entrada = tmp_path / "entrada" / nome
    estado = {
        "nome": nome,
        "digest": "sha256:abc" if publicada else "",
        "user": "1000",
        "data_scan": "2026-12-26",
        "publicada": publicada,
    }
    gravar(entrada / "estado.json", estado)
    if com_resumo:
        gravar(entrada / "resumo.json", {"contagem": CONTAGEM, "aguardando_upstream": [ITEM]})


def relatorio(tmp_path):
    saida = tmp_path / "site"
    proc = subprocess.run(
        [
            sys.executable, str(RAIZ / "scripts" / "relatorio.py"),
            "--entrada", str(tmp_path / "entrada"),
            "--raiz", str(tmp_path),
            "--saida", str(saida),
            "--hoje", "2026-12-26",
        ],
        capture_output=True,
        text=True,
    )
    assert (proc.returncode, proc.stderr) == (0, "")
    return json.loads((saida / "dados.json").read_text()), (saida / "index.html").read_text()


def test_dados_tem_uma_linha_por_imagem(tmp_path):
    imagem(tmp_path, "beta")
    imagem(
        tmp_path,
        "alfa",
        vex=[("CVE-2026-0002", "2026-12-25"), ("CVE-2026-0003", "2026-12-26")],
    )
    dados, pagina = relatorio(tmp_path)
    assert [d["nome"] for d in dados] == ["alfa", "beta"]
    assert dados[0] == {
        "nome": "alfa",
        "upstream": "exemplo/alfa",
        "tag": "1.0",
        "digest": "sha256:abc",
        "contagem": CONTAGEM,
        "rootless": True,
        "data_scan": "2026-12-26",
        "vex": [{"cve": "CVE-2026-0003", "validade": "2026-12-26"}],
        "aguardando_upstream": [ITEM],
        "publicada": True,
    }
    assert pagina.count("<tr>") == 3
    assert "CVE-2026-0003 até 2026-12-26" in pagina
    assert "CVE-2026-0002" not in pagina


def test_vex_affected_nao_aparece_como_vigente(tmp_path):
    imagem(tmp_path, "alfa")
    statements = [
        {"vulnerability": {"name": nome}, "status": status, "validade": "9999-12-31"}
        for nome, status in (("CVE-2026-0004", "affected"), ("CVE-2026-0005", "false_positive"))
    ]
    gravar(tmp_path / "images" / "alfa" / "vex.json", {"statements": statements})
    dados, pagina = relatorio(tmp_path)
    assert dados[0]["vex"] == [{"cve": "CVE-2026-0005", "validade": "9999-12-31"}]
    assert "CVE-2026-0004" not in pagina


def test_excecao_rootless_aparece_com_motivo(tmp_path):
    motivo = "precisa abrir porta baixa"
    imagem(tmp_path, "alfa", rootless={"motivo": motivo, "mitigacao": ["cap-drop"]})
    dados, pagina = relatorio(tmp_path)
    assert dados[0]["rootless"] == {"motivo": motivo}
    assert f"exceção: {motivo}" in pagina


def test_imagem_nao_publicada_aparece_marcada(tmp_path):
    imagem(tmp_path, "alfa", publicada=False, com_resumo=False)
    dados, pagina = relatorio(tmp_path)
    assert dados[0]["publicada"] is False
    assert dados[0]["contagem"] is None
    assert dados[0]["aguardando_upstream"] is None
    assert "não publicada" in pagina


def test_html_escapa_texto(tmp_path):
    imagem(tmp_path, "alfa", rootless={"motivo": "<script>x()</script>", "mitigacao": ["m"]})
    _, pagina = relatorio(tmp_path)
    assert "<script>" not in pagina
    assert "&lt;script&gt;x()&lt;/script&gt;" in pagina
