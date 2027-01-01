import json
import os
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from indice import mesclar

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "indice.py"

ANTES = "2026-01-01T00:00:00Z"
AGORA = "2026-02-01T00:00:00Z"


def digest(n):
    return f"sha256:{n:064x}"


def release(versao, data, n):
    return {"version": versao, "releaseTimestamp": data, "digest": digest(n)}


def test_versao_nova_recebe_agora():
    assert mesclar({}, {"alfa": ("1.0", digest(1))}, AGORA) == {
        "alfa": {"releases": [release("1.0", AGORA, 1)]}
    }


def test_versao_existente_mantem_data_e_troca_digest():
    anterior = {"alfa": {"releases": [release("1.0", ANTES, 1)]}}
    assert mesclar(anterior, {"alfa": ("1.0", digest(2))}, AGORA) == {
        "alfa": {"releases": [release("1.0", ANTES, 2)]}
    }


def test_versao_antiga_e_imagem_sem_digest_atual_permanecem():
    anterior = {
        "alfa": {"releases": [release("1.0", ANTES, 1)]},
        "beta": {"releases": [release("5", ANTES, 5)]},
    }
    assert mesclar(anterior, {"alfa": ("1.1", digest(2))}, AGORA) == {
        "alfa": {"releases": [release("1.0", ANTES, 1), release("1.1", AGORA, 2)]},
        "beta": {"releases": [release("5", ANTES, 5)]},
    }


def test_saida_ordenada_e_estavel():
    anterior = {"beta": {"releases": [release("2", AGORA, 2), release("9", ANTES, 9)]}}
    atuais = {"beta": ("2", digest(2)), "alfa": ("1", digest(1))}
    saida = mesclar(anterior, atuais, "2026-03-01T00:00:00Z")
    assert list(saida) == ["alfa", "beta"]
    assert [r["version"] for r in saida["beta"]["releases"]] == ["9", "2"]
    assert mesclar(saida, atuais, "2026-04-01T00:00:00Z") == saida
    # Não altera o que recebeu.
    assert anterior["beta"]["releases"][0] == release("2", AGORA, 2)


@pytest.mark.parametrize(
    "ruim", ["", "sha256:" + "0" * 63, "sha256:" + "A" * 64, "sha512:" + "0" * 64, digest(1) + "\n"]
)
def test_digest_fora_do_formato_e_erro(ruim):
    with pytest.raises(ValueError, match="digest"):
        mesclar({}, {"alfa": ("1.0", ruim)}, AGORA)
    anterior = {"alfa": {"releases": [{**release("0.9", ANTES, 1), "digest": ruim}]}}
    with pytest.raises(ValueError, match="digest"):
        mesclar(anterior, {}, AGORA)


@pytest.fixture
def publicado():
    """Pages falso em 127.0.0.1: {nome: (status, corpo)}; o que não estiver lá é 404."""
    respostas = {}

    class Pages(BaseHTTPRequestHandler):
        def do_GET(self):
            nome = self.path.removeprefix("/renovate/").removesuffix(".json")
            status, corpo = respostas.get(nome, (404, ""))
            self.send_response(status)
            self.end_headers()
            self.wfile.write(corpo.encode())

        def log_message(self, *args):
            pass

    servidor = ThreadingHTTPServer(("127.0.0.1", 0), Pages)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{servidor.server_port}/renovate", respostas
    servidor.shutdown()
    servidor.server_close()


def montar(tmp_path, imagens):
    """imagens = {nome: estado.json ou None}; todas com tag 1.0."""
    for nome, estado in imagens.items():
        (tmp_path / "images" / nome).mkdir(parents=True)
        (tmp_path / "images" / nome / "image.yaml").write_text('tag: "1.0"\n')
        if estado is not None:
            (tmp_path / "entrada" / nome).mkdir(parents=True)
            (tmp_path / "entrada" / nome / "estado.json").write_text(json.dumps(estado))
    (tmp_path / "entrada").mkdir(exist_ok=True)


def rodar(tmp_path, url):
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--raiz", str(tmp_path), "--entrada", str(tmp_path / "entrada"),
         "--url", url, "--saida", str(tmp_path / "saida"), "--agora", AGORA],
        capture_output=True,
        text=True,
        # O servidor é local: proxy do ambiente não entra no caminho.
        env={**os.environ, "no_proxy": "127.0.0.1"},
    )


def saidas(tmp_path):
    return {a.stem: json.loads(a.read_text()) for a in (tmp_path / "saida").glob("*.json")}


def publicada(n):
    return {"digest": digest(n), "publicada": True}


def test_cli_escreve_um_indice_por_imagem_com_publicacao(tmp_path, publicado):
    url, respostas = publicado
    montar(
        tmp_path,
        {
            "nova": publicada(1),
            "antiga": publicada(3),
            # Sem estado neste run (falha) e nunca publicada: a primeira mantém o índice.
            "falhou": None,
            "naopub": {"digest": "", "publicada": False},
        },
    )
    for nome in ("antiga", "falhou"):
        respostas[nome] = (200, json.dumps({"releases": [release("1.0", ANTES, 2)]}))
    processo = rodar(tmp_path, url)
    assert processo.returncode == 0, processo.stderr
    assert saidas(tmp_path) == {
        "nova": {"releases": [release("1.0", AGORA, 1)]},
        "antiga": {"releases": [release("1.0", ANTES, 3)]},
        "falhou": {"releases": [release("1.0", ANTES, 2)]},
    }


@pytest.mark.parametrize(
    "resposta",
    [
        (500, ""),
        (503, ""),
        (403, ""),
        (200, "<html>"),
        (200, "{}"),
        (200, '{"releases": [{"version": "1.0"}]}'),
    ],
)
def test_cli_leitura_com_erro_nao_grava_nada(tmp_path, publicado, resposta):
    url, respostas = publicado
    montar(tmp_path, {"alfa": publicada(1), "beta": publicada(2)})
    respostas["beta"] = resposta
    assert rodar(tmp_path, url).returncode != 0
    assert not (tmp_path / "saida").exists()


def test_cli_falha_de_rede_nao_grava_nada(tmp_path):
    montar(tmp_path, {"alfa": publicada(1)})
    # Porta 1 em loopback: conexão recusada.
    assert rodar(tmp_path, "http://127.0.0.1:1/renovate").returncode != 0
    assert not (tmp_path / "saida").exists()
