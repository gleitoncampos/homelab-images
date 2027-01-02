import json
import os
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

import pytest
import yaml

IMAGENS = Path(__file__).resolve().parent.parent / "images"
ORCA = IMAGENS / "orca"
HERMES = IMAGENS / "hermes"
MUSE4AI = IMAGENS / "muse4ai"
MERIDIAN = IMAGENS / "meridian"
SCRIPTS = ("entrypoint.sh", "homelab-guard", "orca-claude-code", "wrappers/terraform", "wrappers/ansible-playbook")


def ler(nome):
    return (ORCA / nome).read_text()


def test_orca_base_debian_13_com_digest():
    assert re.search(r"^FROM debian:13[^\s]*@sha256:[0-9a-f]{64}", ler("Dockerfile"), re.M)


def test_orca_tarball_com_sha256_conferido():
    d = ler("Dockerfile")
    assert "v1.4.323" in d
    assert re.search(r"sha256sum -c|echo .*[0-9a-f]{64}", d)


def test_orca_imagem_sem_claude_code():
    """Proprietário, sem redistribuição: não pode ir numa imagem pública."""
    d = ler("Dockerfile").replace("\\\n", " ")
    instalacoes = [l for l in d.splitlines() if l.startswith("RUN") and "npm install" in l]
    assert instalacoes and not any("@anthropic-ai/claude-code" in l for l in instalacoes)


def test_orca_codex_e_claude_code_com_versao_fixa():
    d = ler("Dockerfile")
    assert "@openai/codex@0.175.0" in d
    assert re.search(r"^ENV CLAUDE_CODE_VERSION=2\.1\.332$", d, re.M)


def test_orca_path_do_home_vem_depois_do_path_da_imagem():
    """Na frente, um binário no volume passaria por cima dos wrappers de proteção."""
    (path,) = re.findall(r'^ENV PATH="([^"]*)"$', ler("Dockerfile"), re.M)
    partes = path.split(":")
    assert partes.index("/home/orca/.local/bin") > partes.index("$PATH")


def test_orca_entrypoint_instala_claude_code_antes_do_serve_sem_travar():
    e = ler("entrypoint.sh")
    chamada = re.search(r"^orca-claude-code \|\| ", e, re.M)
    assert chamada and chamada.start() < e.index("\nexec ")


@pytest.fixture
def claude_code(tmp_path):
    """Roda o orca-claude-code com npm e claude falsos."""
    log = tmp_path / "npm.log"
    binarios, home = tmp_path / "bin", tmp_path / "home"
    binarios.mkdir()
    (home / ".local" / "bin").mkdir(parents=True)

    def roda(instalada=None, npm_rc=0):
        log.write_text("")
        falso(binarios / "npm", f"printf '%s\\n' \"$*\" >> '{log}'\nexit {npm_rc}\n")
        if instalada:
            falso(home / ".local" / "bin" / "claude", f"echo '{instalada} (Claude Code)'\n")
        env = {"PATH": f"{binarios}:{os.environ['PATH']}", "HOME": str(home), "CLAUDE_CODE_VERSION": "2.1.332"}
        r = subprocess.run(["bash", str(ORCA / "orca-claude-code")], capture_output=True, text=True, env=env)
        return r, log.read_text().splitlines()

    roda.instalacao = f"install -g --prefix {home}/.local --no-fund --no-audit @anthropic-ai/claude-code@2.1.332"
    return roda


def test_orca_claude_code_na_versao_nao_chama_npm(claude_code):
    r, chamadas = claude_code(instalada="2.1.332")
    assert (r.returncode, chamadas) == (0, [])


# 2.1.3320: versão que só contém a fixada como prefixo não conta.
@pytest.mark.parametrize("instalada", [None, "2.1.331", "2.1.3320"])
def test_orca_claude_code_ausente_ou_em_outra_versao_instala(claude_code, instalada):
    r, chamadas = claude_code(instalada=instalada)
    assert (r.returncode, chamadas) == (0, [claude_code.instalacao])


def test_orca_claude_code_falha_do_npm_sai_com_erro(claude_code):
    r, chamadas = claude_code(npm_rc=1)
    assert r.returncode != 0 and chamadas == [claude_code.instalacao]
    assert r.stderr.startswith("orca-claude-code: ")


def test_orca_roda_sem_root():
    assert re.search(r"^USER\s+(orca|1000)", ler("Dockerfile"), re.M)


def test_orca_sem_supervise():
    assert "--supervise" not in ler("Dockerfile") + ler("entrypoint.sh")


def test_orca_serve_com_no_pairing():
    assert "--no-pairing" in ler("entrypoint.sh")


def test_orca_so_o_cliente_docker():
    d = ler("Dockerfile")
    assert "docker-ce " not in d and "docker-ce-cli" in d


def test_orca_docker_cli_e_terraform_com_versao_fixa():
    d = ler("Dockerfile")
    (linha,) = [l for l in d.splitlines() if "apt-get install" in l and "docker-ce-cli" in l]
    pacotes = [p for p in linha.split("--no-install-recommends")[1].split() if p != "\\"]
    assert len(pacotes) == 2
    assert re.fullmatch(r"docker-ce-cli=5:\d+\.\d+\.\d+-\S+", pacotes[0])
    assert re.fullmatch(r"terraform=\d+\.\d+\.\d+-1", pacotes[1])


def test_orca_chaves_apt_com_fingerprint_conferida():
    d = ler("Dockerfile")
    assert "gpg --show-keys --with-colons" in d
    # docs.docker.com (instalação no Debian) e hashicorp.com/security.
    for fpr in ("9DC858229FC7DD38854AE2D88D81803C0EBFCD88", "D55C0D1AC78A8D8126CB631CFC9CA96ACA026560"):
        assert fpr in d


def test_orca_nenhum_segredo_na_imagem():
    for nome in ("Dockerfile", *SCRIPTS):
        assert not re.search(r"(?i)(token|senha|password|secret)\s*=", ler(nome)), nome


def test_orca_scripts_sem_jinja():
    for nome in SCRIPTS:
        assert not re.search(r"\{\{|\{%", ler(nome)), nome


def test_orca_smoke_confere_no_pairing():
    dados = yaml.safe_load(ler("image.yaml"))
    assert (dados["upstream"], dados["tag"], dados["visibilidade"]) == ("proprio", "1.4.323", "publico")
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


def falso(caminho, corpo):
    caminho.write_text("#!/bin/bash\n" + corpo)
    caminho.chmod(0o755)
    return caminho


@pytest.fixture
def terraform(tmp_path):
    """Roda o wrapper com guard e terraform falsos.

    Os caminhos reais são fixos no wrapper de propósito (variável de ambiente
    seria um desvio da proteção): a cópia sob teste troca só essas duas linhas.
    """
    log = tmp_path / "chamadas.log"
    tf = falso(tmp_path / "terraform-real", f"""printf '%s\\n' "$*" >> '{log}'
if [ "$1" = show ]; then cat -- "$3"; fi
""")
    guard_falso = falso(tmp_path / "guard", "exit 0\n")
    texto = ler("wrappers/terraform")
    for var, novo in (("TF", tf), ("GUARD", guard_falso)):
        texto, n = re.subn(rf"^{var}=.*$", f"{var}='{novo}'", texto, flags=re.M)
        assert n == 1
    wrapper = falso(tmp_path / "terraform", texto)
    mnt, stack = tmp_path / "mnt", tmp_path / "stack"
    mnt.mkdir()
    stack.mkdir()
    (mnt / "terraform.tfstate").write_text("{}")
    (stack / "terraform.tfstate").symlink_to(mnt / "terraform.tfstate")
    # Outro recurso pode mudar; o alvo, só no-op ou read.
    outro = {"address": "b_t.m", "type": "b_t", "name": "m", "change": {"actions": ["update"]}}
    for nome, acoes in (
        ("ok", ["no-op"]),
        ("leitura", ["read"]),
        ("update", ["update"]),
        ("delete", ["delete"]),
        ("replace", ["delete", "create"]),
    ):
        recurso = {"address": "module.x.a_t.n", "type": "a_t", "name": "n", "change": {"actions": acoes}}
        (stack / nome).write_text(json.dumps({"resource_changes": [recurso, outro]}))

    def roda(*args, alvo="a_t.n", **extra):
        log.write_text("")
        env = {"PATH": os.environ["PATH"], "HOMELAB_NAS_MOUNT": str(mnt), "HOMELAB_ALVO_TF": alvo, **extra}
        r = subprocess.run(["bash", str(wrapper), *args], capture_output=True, text=True, env=env, cwd=stack)
        return r.returncode, log.read_text().splitlines()

    return roda


@pytest.mark.parametrize("args", [("destroy",), ("destroy", "-auto-approve"), ("apply",), ("apply", "-auto-approve")])
def test_orca_terraform_recusa_destroy_e_apply_sem_plano(terraform, args):
    rc, chamadas = terraform(*args)
    assert rc != 0 and chamadas == []


@pytest.mark.parametrize("plano", ["ok", "leitura"])
def test_orca_terraform_aplica_plano_sem_mudanca_no_alvo(terraform, plano):
    assert terraform("apply", plano) == (0, [f"show -json {plano}", f"apply {plano}"])


# Um update in-place que reinicie a máquina também mata o processo no meio do apply.
@pytest.mark.parametrize("plano", ["update", "delete", "replace"])
def test_orca_terraform_recusa_plano_que_destroi_o_alvo(terraform, plano):
    rc, chamadas = terraform("apply", plano)
    assert rc != 0 and chamadas == [f"show -json {plano}"]


@pytest.mark.parametrize("alvo", ["", "a_t", ".n", "a_t.", "module.x.a_t.n", "a_t.n.x", "a_t.n[0]", "a_t .n"])
def test_orca_terraform_recusa_alvo_mal_formado(terraform, alvo):
    rc, chamadas = terraform("apply", "delete", alvo=alvo)
    assert rc != 0 and not any(c.startswith("apply") for c in chamadas)


@pytest.mark.parametrize("args", [
    ("state", "push", "x.tfstate"),
    ("state", "rm", "a_t.n"),
    ("state", "mv", "a_t.n", "a_t.m"),
    ("force-unlock", "123"),
    ("workspace", "new", "dev"),
    ("workspace", "select", "dev"),
    ("workspace", "select", "-or-create", "dev"),
])
def test_orca_terraform_recusa_mexer_no_state_e_no_workspace(terraform, args):
    rc, chamadas = terraform(*args)
    assert rc != 0 and chamadas == []


@pytest.mark.parametrize("args", [("state", "list"), ("workspace", "select", "default"), ("plan",)])
def test_orca_terraform_deixa_leitura_e_workspace_default(terraform, args):
    assert terraform(*args) == (0, [" ".join(args)])


def test_orca_terraform_recusa_tf_workspace_fora_do_default(terraform):
    # Fora do default o state vem de terraform.tfstate.d/, que o link não cobre.
    rc, chamadas = terraform("plan", TF_WORKSPACE="dev")
    assert rc != 0 and chamadas == []
    assert terraform("plan", TF_WORKSPACE="default") == (0, ["plan"])


def test_hermes_base_com_digest():
    d = (HERMES / "Dockerfile").read_text()
    assert re.search(r"^FROM nousresearch/hermes-agent:v1\.1\.1@sha256:[0-9a-f]{64}", d, re.M)


def test_hermes_nao_mexe_no_s6_overlay():
    d = (HERMES / "Dockerfile").read_text()
    assert not re.search(r"^(ENTRYPOINT|USER|CMD)\b", d, re.M)


def test_hermes_mesmo_orca_da_imagem_do_orca():
    """Cliente e servidor andam na mesma versão: URL e sha256 iguais aos do orca."""
    d = (HERMES / "Dockerfile").read_text()
    for padrao in (r"^ARG ORCA_SHA256=[0-9a-f]{64}$", r"https://github\.com/stablyai/orca/\S+\.tar\.gz"):
        assert re.search(padrao, d, re.M)[0] == re.search(padrao, ler("Dockerfile"), re.M)[0]
    assert "sha256sum -c" in d
    assert re.search(r"ln -s \S+/bin/orca-ide /usr/local/bin/orca\b", d)


def test_hermes_image_yaml():
    dados = yaml.safe_load((HERMES / "image.yaml").read_text())
    assert (dados["upstream"], dados["tag"], dados["visibilidade"]) == (
        "nousresearch/hermes-agent", "v1.1.1", "publico")
    assert dados["rootless"] == {
        "motivo": "s6-overlay exige PID 1 root e rebaixa os serviços",
        "mitigacao": ["cap_drop: ALL + cap_add mínimo"],
    }
    assert (dados["teste"]["entrypoint"], dados["teste"]["comando"]) == ("", ["orca", "--help"])


def test_hermes_dockle_aceites():
    linhas = (HERMES / ".dockleignore").read_text().splitlines()
    aceites = [linha for linha in linhas if linha and not linha.startswith("#")]
    assert aceites == ["CIS-DI-0001", "DKL-DI-0003", "DKL-DI-0005"]


def test_hermes_dockle_aceita_so_o_nome_settings_py():
    """Ignorar CIS-DI-0010 inteiro desligaria também a checagem de credencial em ENV."""
    makefile = (IMAGENS.parent / "Makefile").read_text()
    assert re.search(r"^DOCKLE_ACEITA_hermes := settings\.py$", makefile, re.M)
    assert "$(addprefix --accept-file ,$(DOCKLE_ACEITA_$(IMG)))" in makefile


def muse4ai_bake():
    bake = (IMAGENS.parent / "docker-bake.hcl").read_text()
    bloco = re.search(r'^target "muse4ai" \{\n(.*?)^\}', bake, re.M | re.S)
    assert bloco, "sem target muse4ai no docker-bake.hcl"
    return dict(re.findall(r'^\s*(\w+)\s*=\s*"([^"]*)"', bloco[1], re.M))


def test_muse4ai_bake_aponta_o_mesmo_sha_do_image_yaml():
    dados = yaml.safe_load((MUSE4AI / "image.yaml").read_text())
    contexto = "https://github.com/gleitoncampos/muse4ai.git#dfcca61c49b54784ff64a0216cc5d014a2b21ae7"
    assert dados["contexto_git"] == muse4ai_bake()["context"] == contexto
    assert muse4ai_bake()["dockerfile"] == "docker/Dockerfile"
    assert (dados["upstream"], dados["tag"], dados["visibilidade"]) == ("proprio", "dfcca61", "publico")
    assert dados["rootless"] is True


def test_muse4ai_bases_do_fork_presas_por_digest():
    bake = (IMAGENS.parent / "docker-bake.hcl").read_text()
    for base in ("node:24-bookworm", "ubuntu:24.04"):
        valor = rf'"docker-image://{re.escape(base)}@sha256:[0-9a-f]{{64}}"'
        assert re.search(rf'^\s*"{re.escape(base)}"\s*=\s*{valor}$', bake, re.M), base


def rodar_fork_py(monkeypatch, tmp_path, dockerfile):
    """Executa o FORK_PY do Makefile; devolve as URLs que ele pediria."""
    makefile = (IMAGENS.parent / "Makefile").read_text()
    codigo = re.search(r"^define FORK_PY\n(.*?)^endef$", makefile, re.M | re.S)[1]
    pedidos = []
    # Guarda de rede: o download vira registro da URL.
    def baixar(url, destino):
        pedidos.append((url, destino))
        Path(destino).write_text(dockerfile)

    monkeypatch.setattr(urllib.request, "urlretrieve", baixar)
    monkeypatch.setattr(sys, "path", list(sys.path))
    monkeypatch.setattr(sys, "argv", ["-c", "images/muse4ai/image.yaml", str(tmp_path / "Dockerfile")])
    monkeypatch.chdir(IMAGENS.parent)
    exec(codigo, {})
    return pedidos


def test_muse4ai_lint_baixa_o_dockerfile_do_caminho_do_bake(monkeypatch, tmp_path):
    """O Dockerfile do fork fica em docker/, não na raiz do contexto."""
    dockerfile = "FROM node:24-bookworm AS build\nFROM ubuntu:24.04\nCOPY --from=build /a /a\n"
    assert rodar_fork_py(monkeypatch, tmp_path, dockerfile) == [(
        "https://raw.githubusercontent.com/gleitoncampos/muse4ai/"
        "dfcca61c49b54784ff64a0216cc5d014a2b21ae7/docker/Dockerfile",
        str(tmp_path / "Dockerfile"),
    )]


def test_muse4ai_dockle_aceita_so_a_camada_do_copa():
    linhas = (MUSE4AI / ".dockleignore").read_text().splitlines()
    assert [linha for linha in linhas if linha and not linha.startswith("#")] == ["DKL-DI-0005"]


def test_muse4ai_lint_reprova_base_do_fork_fora_dos_contexts(monkeypatch, tmp_path):
    """Base nova no fork sem entrada em contexts seria baixada pela tag móvel."""
    with pytest.raises(SystemExit, match="base sem digest nos contexts: debian:13"):
        rodar_fork_py(monkeypatch, tmp_path, "FROM debian:13\nFROM ubuntu:24.04\n")


def meridian_bake():
    bake = (IMAGENS.parent / "docker-bake.hcl").read_text()
    bloco = re.search(r'^target "meridian" \{\n(.*?)^\}', bake, re.M | re.S)
    assert bloco, "sem target meridian no docker-bake.hcl"
    return dict(re.findall(r'^\s*(\w+)\s*=\s*"([^"]*)"', bloco[1], re.M))


def test_meridian_bake_aponta_o_sha_da_tag_v1_101_0():
    dados = yaml.safe_load((MERIDIAN / "image.yaml").read_text())
    contexto = "https://github.com/rynfar/meridian.git#f2e23cc7470ea2ea6bee24aa0896bcc3411941f7"
    assert dados["contexto_git"] == meridian_bake()["context"] == contexto
    assert "dockerfile" not in meridian_bake()
    assert (dados["upstream"], dados["tag"], dados["visibilidade"]) == ("proprio", "f2e23cc", "publico")
    assert dados["rootless"] is True
    assert "1\\.101\\.0" in dados["teste"]["saida"]


def test_meridian_bases_presas_por_digest():
    bake = (IMAGENS.parent / "docker-bake.hcl").read_text()
    for base in ("oven/bun:1", "node:22-alpine"):
        valor = rf'"docker-image://{re.escape(base)}@sha256:[0-9a-f]{{64}}"'
        assert re.search(rf'^\s*"{re.escape(base)}"\s*=\s*{valor}$', bake, re.M), base
