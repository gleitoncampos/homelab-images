import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

WORKFLOWS = Path(__file__).resolve().parent.parent / ".github" / "workflows"

RECLAIMER = "insightsengineering/disk-space-reclaimer@dae9fabcb8febe09f6585471948acf9dc9a57489"
RECLAIMER_ENTRADAS = (
    "tools-cache",
    "android",
    "dotnet",
    "haskell",
    "large-packages",
    "swap-storage",
    "docker-images",
)


def ler(nome):
    return yaml.safe_load((WORKFLOWS / nome).read_text())


def todos():
    arquivos = sorted([*WORKFLOWS.glob("*.yml"), *WORKFLOWS.glob("*.yaml")])
    assert {"cadeia.yml", "pr.yml"} <= {a.name for a in arquivos}
    return {a.name: ler(a.name) for a in arquivos}


def passos():
    for workflow in todos().values():
        for job in workflow["jobs"].values():
            yield from job.get("steps", [])


def test_permissions_vazio_no_topo():
    for nome, workflow in todos().items():
        if nome != "cadeia.yml":
            assert workflow["permissions"] == {}, nome
            for id_job, job in workflow["jobs"].items():
                assert "permissions" in job, f"{nome}: {id_job}"


def test_cadeia_nao_declara_permissions():
    cadeia = ler("cadeia.yml")
    assert "permissions" not in cadeia
    for job in cadeia["jobs"].values():
        assert "permissions" not in job


def test_matriz_vazia_pula_imagens():
    jobs = ler("pr.yml")["jobs"]
    assert jobs["imagens"]["if"] == "needs.matriz.outputs.imagens != '[]'"
    # Só failure e cancelled derrubam: skipped (matriz vazia) passa.
    (passo,) = jobs["conclusion"]["steps"]
    assert passo["if"] == (
        "contains(needs.*.result, 'failure') || contains(needs.*.result, 'cancelled')"
    )
    assert passo["run"] == "exit 1"


def test_actions_pinadas_por_sha():
    for nome, workflow in todos().items():
        usos = []
        for job in workflow["jobs"].values():
            usos += [job.get("uses")] + [p.get("uses") for p in job.get("steps", [])]
        for uso in filter(None, usos):
            if not uso.startswith("./"):
                assert re.fullmatch(r"[^@\s]+@[0-9a-f]{40}", uso), f"{nome}: {uso}"
        for linha in (WORKFLOWS / nome).read_text().splitlines():
            if re.search(r"uses: (?!\./)", linha):
                assert re.search(r" # v\d+\.\d+\.\d+$", linha), f"{nome}: {linha}"


def test_reclaimer_e_o_primeiro_passo_do_build():
    builds = [
        job
        for workflow in todos().values()
        for job in workflow["jobs"].values()
        if any("make cadeia" in p.get("run", "") for p in job.get("steps", []))
    ]
    assert builds
    for job in builds:
        primeiro = job["steps"][0]
        assert primeiro["uses"] == RECLAIMER
        assert primeiro["with"] == {entrada: True for entrada in RECLAIMER_ENTRADAS}


def test_checkout_sem_credencial_persistida():
    checkouts = [p for p in passos() if p.get("uses", "").startswith("actions/checkout@")]
    assert checkouts
    for passo in checkouts:
        assert passo["with"]["persist-credentials"] is False


def test_pr_nunca_publica():
    pr = ler("pr.yml")
    chamadas = [j for j in pr["jobs"].values() if j.get("uses", "").endswith("cadeia.yml")]
    assert chamadas
    for job in chamadas:
        assert job["with"]["publicar"] is False
        assert job["permissions"] == {"contents": "read"}
    for job in pr["jobs"].values():
        assert set(job["permissions"].values()) <= {"read"}
    # `on` é booleano no YAML 1.1.
    assert pr[True] == "pull_request"
    assert ler("cadeia.yml")[True]["workflow_call"]["inputs"]["publicar"]["default"] is False


def test_conclusion_depende_de_todos():
    jobs = ler("pr.yml")["jobs"]
    assert sorted(jobs["conclusion"]["needs"]) == sorted(set(jobs) - {"conclusion"})
    assert jobs["conclusion"]["if"] == "always()"


def publica(passo):
    """Passo que escreve fora do runner: registry, assinatura, atestado ou code scanning."""
    return bool(
        re.search(r"cosign|attest|upload-sarif", passo.get("uses", ""))
        or re.search(
            r"\bcosign\b|\bdocker (image )?push\b|\bimagetools create\b", passo.get("run", "")
        )
    )


def test_publicacao_so_com_input_publicar():
    publicadores = [p for p in passos() if publica(p)]
    # push, instalação do cosign, assinatura, dois atestados, tag móvel e SARIF.
    assert len(publicadores) == 7
    so_na_main = "inputs.publicar && github.ref == 'refs/heads/main'"
    for passo in publicadores:
        sarif = "upload-sarif" in passo.get("uses", "")
        assert passo.get("if") == (f"always() && {so_na_main}" if sarif else so_na_main), passo
    condicionais = [p["if"] for p in passos() if "inputs.publicar" in p.get("if", "")]
    assert all(so_na_main in c for c in condicionais), condicionais


def test_artefato_sobe_mesmo_com_falha_e_estado_so_em_sucesso():
    steps = ler("cadeia.yml")["jobs"]["cadeia"]["steps"]
    (envia,) = [p for p in steps if p.get("uses", "").startswith("actions/upload-artifact@")]
    assert envia["if"] == "always()"
    # Sem `overwrite`, o re-run de job que falhou esbarra no artefato já enviado.
    assert envia["with"]["overwrite"] is True
    (escreve,) = [p for p in steps if "estado.json" in p.get("run", "")]
    assert "if" not in escreve


def test_packages_write_so_onde_publica():
    com_escrita = [
        (nome, id_job)
        for nome, workflow in todos().items()
        for id_job, job in workflow["jobs"].items()
        if job.get("permissions", {}).get("packages") == "write"
    ]
    assert com_escrita == [("publicar.yml", "imagens")]
    job = ler("publicar.yml")["jobs"]["imagens"]
    assert job["uses"] == "./.github/workflows/cadeia.yml"
    assert job["with"]["publicar"] is True
    assert job["permissions"] == {
        "contents": "read",
        "packages": "write",
        "id-token": "write",
        "attestations": "write",
        "security-events": "write",
    }


def test_publicar_so_na_main():
    assert ler("publicar.yml")[True]["push"]["branches"] == ["main"]


def test_push_dispara_nos_arquivos_comuns_da_matriz(monkeypatch):
    monkeypatch.syspath_prepend(str(WORKFLOWS.parent.parent / "scripts"))
    from matriz import COMUNS

    assert set(COMUNS) <= set(ler("publicar.yml")[True]["push"]["paths"])


def test_dispatch_so_publica_da_main():
    # O dispatch aceita qualquer branch; quem barra é o `if` de cada job.
    jobs = ler("publicar.yml")["jobs"]
    assert jobs["matriz"]["if"] == "github.ref == 'refs/heads/main'"
    assert jobs["imagens"]["if"] == (
        "github.ref == 'refs/heads/main' && needs.matriz.outputs.imagens != '[]'"
    )


def test_assinatura_por_digest():
    (passo,) = [p for p in passos() if "cosign sign" in p.get("run", "")]
    assert passo["env"]["DIGEST"] == "${{ steps.push.outputs.digest }}"
    (comando,) = [l for l in passo["run"].splitlines() if "cosign sign" in l]
    assert comando.strip() == 'cosign sign --yes "ghcr.io/gleitoncampos/$IMG@$DIGEST"'


PERMISSOES_PAGES = {
    "contents": "read",
    "packages": "read",
    "pages": "write",
    "id-token": "write",
}


def jobs_com(chave, valor):
    return [
        (nome, id_job)
        for nome, workflow in todos().items()
        for id_job, job in workflow["jobs"].items()
        if job.get("permissions", {}).get(chave) == valor
    ]


def test_rescan_dispara_publicar_so_com_actions_write():
    rescan = ler("rescan.yml")
    assert rescan[True]["schedule"] == [{"cron": "0 9 * * *"}]
    assert "workflow_dispatch" in rescan[True]
    assert jobs_com("actions", "write") == [("rescan.yml", "rescan")]
    job = rescan["jobs"]["rescan"]
    assert job["permissions"] == {"contents": "read", "packages": "read", "actions": "write"}
    (passo,) = [p for p in job["steps"] if "gh workflow run" in p.get("run", "")]
    assert 'gh workflow run publicar.yml --ref main -f imagem="$nome"' in passo["run"]
    assert passo["env"]["GH_TOKEN"] == "${{ github.token }}"
    assert rescan["jobs"]["relatorio"]["needs"] == "rescan"
    assert rescan["jobs"]["relatorio"]["if"] == (
        "${{ !cancelled() && github.ref == 'refs/heads/main' }}"
    )


def test_rescan_so_na_main_e_sem_duplicata():
    rescan = ler("rescan.yml")
    assert rescan["jobs"]["rescan"]["if"] == "github.ref == 'refs/heads/main'"
    assert rescan["concurrency"] == {"group": "rescan", "cancel-in-progress": False}


def test_pages_permissoes_minimas():
    relatorio = ler("relatorio.yml")
    assert "workflow_call" in relatorio[True]
    (job,) = relatorio["jobs"].values()
    assert job["permissions"] == PERMISSOES_PAGES
    assert job["concurrency"] == "pages"
    assert job["environment"]["name"] == "github-pages"
    chamadas = [("publicar.yml", "relatorio"), ("rescan.yml", "relatorio")]
    assert jobs_com("pages", "write") == sorted([*chamadas, ("relatorio.yml", "relatorio")])
    for nome, id_job in chamadas:
        chamada = ler(nome)["jobs"][id_job]
        assert chamada["uses"] == "./.github/workflows/relatorio.yml"
        assert chamada["permissions"] == PERMISSOES_PAGES
    publicar = ler("publicar.yml")["jobs"]["relatorio"]
    assert publicar["needs"] == ["matriz", "imagens"]
    assert publicar["if"] == "${{ !cancelled() && github.ref == 'refs/heads/main' }}"


def test_rerun_nao_duplica_o_artefato_do_pages():
    # O artefato da tentativa anterior fica no run: nome fixo deixa o deploy com dois e ele falha.
    steps = ler("relatorio.yml")["jobs"]["relatorio"]["steps"]
    (upload,) = [p for p in steps if p.get("uses", "").startswith("actions/upload-pages-artifact@")]
    (deploy,) = [p for p in steps if p.get("uses", "").startswith("actions/deploy-pages@")]
    nome = upload.get("with", {}).get("name", "")
    assert "${{ github.run_attempt }}" in nome
    assert deploy.get("with", {}).get("artifact_name") == nome


def test_rescan_e_relatorio_logam_no_ghcr():
    for nome, id_job in (("rescan.yml", "rescan"), ("relatorio.yml", "relatorio")):
        job = ler(nome)["jobs"][id_job]
        assert job["permissions"]["packages"] == "read"
        steps = job["steps"]
        logins = [
            i
            for i, p in enumerate(steps)
            if p.get("uses", "").startswith("docker/login-action@")
            and p["with"]["registry"] == "ghcr.io"
        ]
        scans = [
            i for i, p in enumerate(steps) if re.search(r"(?i)trivy\S*\s+image\b", p.get("run", ""))
        ]
        assert logins and scans, nome
        assert logins[0] < scans[0], nome


def test_estado_json_sempre_gerado():
    steps = ler("cadeia.yml")["jobs"]["cadeia"]["steps"]
    ((escreve, passo),) = [
        (i, p) for i, p in enumerate(steps) if "estado.json" in p.get("run", "")
    ]
    (envia,) = [
        i for i, p in enumerate(steps) if p.get("uses", "").startswith("actions/upload-artifact@")
    ]
    assert "if" not in passo
    assert escreve < envia
    for chave in ("nome", "digest", "user", "data_scan", "publicada"):
        assert re.search(rf"\b{chave}:", passo["run"]), chave


def regras_do_renovate():
    renovate = json.loads((WORKFLOWS.parent.parent / "renovate.json").read_text())
    assert "automerge" not in renovate
    return renovate["packageRules"]


def regra_de_automerge(tipo):
    (regra,) = [
        r
        for r in regras_do_renovate()
        if r.get("automerge") is True and tipo in r["matchUpdateTypes"]
    ]
    return regra


def test_renovate_automerge_so_em_images():
    com_automerge = [r for r in regras_do_renovate() if r.get("automerge") is True]
    assert [(r["matchManagers"], r["matchUpdateTypes"]) for r in com_automerge] == [
        (["dockerfile"], ["digest", "pinDigest"]),
        (["dockerfile", "custom.regex"], ["major", "minor", "patch"]),
    ]
    for regra in com_automerge:
        assert regra["platformAutomerge"] is True


def test_renovate_digest_entra_sozinho_so_na_base_do_orca():
    # Nas imagens de terceiro o FROM é o próprio app: tag repuxada pelo upstream mudaria o
    # conteúdo sem mudar a versão no índice, e chegaria sem quarentena.
    assert regra_de_automerge("digest")["matchFileNames"] == ["images/orca/**"]


def test_renovate_versao_em_images_sem_espera_e_o_resto_com_3_dias():
    # A espera de 14 dias mora em quem consome o índice; a última regra que casa vence.
    regras = regras_do_renovate()
    versao = ["major", "minor", "patch"]
    (geral, imagens) = [i for i, r in enumerate(regras) if r.get("matchUpdateTypes") == versao]
    assert geral < imagens
    assert "matchManagers" not in regras[geral] and "matchFileNames" not in regras[geral]
    assert (regras[geral]["automerge"], regras[geral]["minimumReleaseAge"]) == (False, "3 days")
    assert regras[imagens]["minimumReleaseAge"] is None
    (proprio,) = [r for r in regras if r.get("matchPackageNames") == ["proprio"]]
    assert proprio["enabled"] is False


def test_renovate_versao_fica_fora_do_automerge_em_propria_e_no_hermes():
    # Própria: o bump de base não muda a versão no índice e chegaria sem quarentena.
    # hermes: a `licenca` cita o build do FFmpeg da base, que um bump pode trocar.
    imagens = WORKFLOWS.parent.parent / "images"
    proprias = {
        a.parent.name
        for a in imagens.glob("*/image.yaml")
        if yaml.safe_load(a.read_text())["upstream"] == "proprio"
    }
    positivos, exclusoes = [], set()
    for padrao in regra_de_automerge("major")["matchFileNames"]:
        exclusoes.add(padrao) if padrao.startswith("!") else positivos.append(padrao)
    assert positivos == ["images/**"]
    assert exclusoes == {f"!images/{nome}/**" for nome in proprias | {"hermes"}}


def test_indice_de_releases_entra_no_site_antes_do_upload():
    steps = ler("relatorio.yml")["jobs"]["relatorio"]["steps"]
    (relatorio,) = [i for i, p in enumerate(steps) if "scripts/relatorio.py" in p.get("run", "")]
    ((i, passo),) = [
        (i, p) for i, p in enumerate(steps) if "scripts/indice.py" in p.get("run", "")
    ]
    (upload,) = [
        i for i, p in enumerate(steps) if p.get("uses", "").startswith("actions/upload-pages-artifact@")
    ]
    assert relatorio < i < upload
    # Sem `if` nem `continue-on-error`: índice ilegível segura o deploy, e o publicado fica.
    assert "if" not in passo and "continue-on-error" not in passo
    for argumento in (
        '--entrada "$RUNNER_TEMP/entrada"',
        "--url https://gleitoncampos.github.io/homelab-images/renovate",
        '--saida "$RUNNER_TEMP/site/renovate"',
    ):
        assert argumento in passo["run"]


def test_concurrency_do_publicar_por_imagem():
    # O GitHub guarda um só run pendente por grupo: um grupo único perderia republicações do rescan.
    concurrency = ler("publicar.yml")["concurrency"]
    assert "${{ inputs.imagem }}" in concurrency["group"]
    assert "${{ github.ref }}" in concurrency["group"]
    assert concurrency.get("cancel-in-progress", False) is False
    # Sem `queue: max`, um pendente novo cancela o anterior do mesmo grupo.
    assert concurrency["queue"] == "max"


def rodar_matriz(tmp_path, imagem):
    """Roda o passo da matriz do dispatch com o input `imagem`."""
    for nome in ("alfa", "Maiuscula", "$(shell id)"):
        (tmp_path / "images" / nome).mkdir(parents=True)
    (run,) = [p["run"] for p in ler("publicar.yml")["jobs"]["matriz"]["steps"] if "run" in p]
    saida = tmp_path / "github_output"
    saida.touch()
    processo = subprocess.run(
        ["bash", "-e", "-c", run],
        cwd=tmp_path,
        env={
            **os.environ,
            "IMAGEM": imagem,
            "EVENTO": "workflow_dispatch",
            "GITHUB_OUTPUT": str(saida),
        },
        capture_output=True,
        text=True,
    )
    return processo, saida.read_text()


def test_dispatch_aceita_imagem_existente(tmp_path):
    processo, saida = rodar_matriz(tmp_path, "alfa")
    assert (processo.returncode, saida) == (0, 'imagens=["alfa"]\n'), processo.stderr


@pytest.mark.parametrize("imagem", ["$(shell id)", "Maiuscula", "nao-existe", "alfa/.."])
def test_dispatch_recusa_imagem_invalida(tmp_path, imagem):
    processo, saida = rodar_matriz(tmp_path, imagem)
    assert processo.returncode == 1
    assert "::error::imagem inválida" in processo.stdout
    assert saida == ""


def test_jobs_instalam_dependencia_com_hash():
    for nome in ("cadeia.yml", "relatorio.yml", "rescan.yml"):
        instalacoes = [
            linha.strip()
            for job in ler(nome)["jobs"].values()
            for p in job.get("steps", [])
            for linha in p.get("run", "").splitlines()
            if "pip install" in linha
        ]
        assert instalacoes == ["pip install --require-hashes -r requirements-ci.txt"], nome
    raiz = WORKFLOWS.parent.parent
    ci = (raiz / "requirements-ci.txt").read_text().replace("\\\n", " ").split()
    assert ci[0] in (raiz / "requirements-dev.txt").read_text().split()
    assert ci[0].startswith("pyyaml==")
    assert ci[1:] and all(re.fullmatch(r"--hash=sha256:[0-9a-f]{64}", h) for h in ci[1:])


DOCKER_FALSO = """#!/bin/bash
ref=${@: -1}
case "$1" in
  buildx)
    case "$4" in
      *a-auth*) echo "ERROR: unexpected status: 401 Unauthorized" >&2; exit 1 ;;
      *c-naopub*) echo "ERROR: $4: not found" >&2; exit 1 ;;
      *c-manifesto*) echo "ERROR: MANIFEST_UNKNOWN: manifest unknown" >&2; exit 1 ;;
      *g-rede*) echo "ERROR: read tcp 10.0.0.1:40412->10.0.0.2:443: connection reset by peer" >&2; exit 1 ;;
      *h-helper*) echo 'ERROR: exec: "docker-credential-x": executable file not found in $PATH' >&2; exit 1 ;;
    esac ;;
  pull)
    [[ $2 != *b-pull* ]] || exit 1
    echo "pull $2" ;;
  image)
    if [[ $2 == rm ]]; then
      echo "$ref" >> "$RUNNER_TEMP/removidas"
    elif [[ "$4" == *RepoDigests* ]]; then
      printf '%s@sha256:%064d\\n' "${ref%:*}" 1
    else
      echo 1000
    fi ;;
  run)
    case "$ref" in
      *b-gate2*) echo '{"Results": [], "marca": "GATE2"}' ;;
      *d-bloqueada*)
        echo '{"Results": [{"Class": "os-pkgs", "Vulnerabilities": [{"VulnerabilityID": "CVE-0",' \\
          '"PkgName": "p", "InstalledVersion": "1", "Severity": "HIGH", "FixedVersion": "2"}]}]}' ;;
      *) echo '{"Results": []}' ;;
    esac ;;
esac
"""

IMAGENS_FALSAS = ("a-auth", "b-gate2", "b-pull", "c-manifesto", "c-naopub", "d-bloqueada", "e-limpa", "f-artefato", "g-rede", "h-helper")


def rodar_loop(tmp_path, workflow, job):
    """Roda o `run:` que consulta o registro, com docker e gh falsos e imagens fictícias."""
    raiz = WORKFLOWS.parent.parent
    repo, binarios, temp = tmp_path / "repo", tmp_path / "bin", tmp_path / "temp"
    for diretorio in (repo, binarios, temp):
        diretorio.mkdir()
    shutil.copy(raiz / "Makefile", repo)
    shutil.copytree(raiz / "scripts", repo / "scripts")
    # O gate real só sai 0 ou 1: a marca no JSON do Trivy força a saída 2.
    gate = repo / "scripts" / "gate.py"
    gate.write_text(
        gate.read_text().replace(
            "sys.exit(main())",
            'sys.exit(2 if "GATE2" in open(sys.argv[2]).read() else main())',
        )
    )
    for nome in IMAGENS_FALSAS:
        (repo / "images" / nome).mkdir(parents=True)
        (repo / "images" / nome / "image.yaml").write_text(
            f'upstream: ghcr.io/exemplo/{nome}\ntag: "1"\nrootless: true\n'
        )
    # Artefato único do run, extraído direto em `path`; só o relatório o usa.
    (temp / "artefatos").mkdir()
    (temp / "artefatos" / "estado.json").write_text(
        json.dumps(
            {
                "nome": "f-artefato",
                "digest": "",
                "user": "1000",
                "data_scan": "2026-01-01",
                "publicada": False,
            }
        )
    )
    # Artefato de cadeia que falhou: sobe sem estado.json.
    (temp / "artefatos" / "cadeia-e-limpa").mkdir()
    (temp / "artefatos" / "cadeia-e-limpa" / "resumo.json").write_text("{}")
    (binarios / "docker").write_text(DOCKER_FALSO)
    (binarios / "gh").write_text('#!/bin/bash\necho "gh $*"\n')
    for binario in binarios.iterdir():
        binario.chmod(0o755)
    (run,) = [
        p["run"]
        for p in ler(workflow)["jobs"][job]["steps"]
        if "imagetools inspect" in p.get("run", "")
    ]
    caminho = os.pathsep.join([str(binarios), str(Path(sys.executable).parent), os.environ["PATH"]])
    saida = tmp_path / "github_output"
    saida.touch()
    processo = subprocess.run(
        ["bash", "-e", "-c", run],
        cwd=repo,
        env={**os.environ, "PATH": caminho, "RUNNER_TEMP": str(temp), "GITHUB_OUTPUT": str(saida)},
        capture_output=True,
        text=True,
    )
    return processo, temp, saida.read_text()


def removidas(temp):
    linhas = (temp / "removidas").read_text().splitlines()
    return [linha.removeprefix("ghcr.io/gleitoncampos/") for linha in linhas]


def erros(log):
    return re.findall(r"^::error::([^:]+):", log, re.MULTILINE)


def test_rescan_falha_de_uma_imagem_nao_interrompe_as_outras(tmp_path):
    processo, temp, _ = rodar_loop(tmp_path, "rescan.yml", "rescan")
    log = processo.stdout
    assert processo.returncode == 1, processo.stderr
    assert erros(log) == ["a-auth", "b-gate2", "b-pull", "g-rede", "h-helper"]
    assert re.findall(r"^gh .*imagem=(\S+)$", log, re.MULTILINE) == ["d-bloqueada"]
    assert "pull ghcr.io/gleitoncampos/e-limpa:1" in log
    for nome in ("c-manifesto", "c-naopub"):
        assert f"{nome}: não publicada, pulada" in log
    assert removidas(temp) == ["b-gate2:1", "d-bloqueada:1", "e-limpa:1", "f-artefato:1"]


def test_relatorio_falha_de_uma_imagem_nao_tira_as_outras_da_pagina(tmp_path):
    processo, temp, saida = rodar_loop(tmp_path, "relatorio.yml", "relatorio")
    # O passo passa para o Pages sair; quem derruba o job é o passo depois do deploy.
    assert processo.returncode == 0, processo.stderr
    assert erros(processo.stdout) == ["a-auth", "b-gate2", "b-pull", "g-rede", "h-helper"]
    assert saida == "falhas=a-auth b-gate2 b-pull g-rede h-helper\n"
    dados = json.loads((temp / "site" / "dados.json").read_text())
    assert {i["nome"]: i["publicada"] for i in dados} == {
        "c-manifesto": False,
        "c-naopub": False,
        "d-bloqueada": True,
        "e-limpa": True,
        "f-artefato": False,
    }
    assert removidas(temp) == ["b-gate2:1", "d-bloqueada:1", "e-limpa:1"]


def test_relatorio_falha_o_job_depois_do_deploy():
    steps = ler("relatorio.yml")["jobs"]["relatorio"]["steps"]
    ultimo = steps[-1]
    assert steps[-2]["uses"].startswith("actions/deploy-pages@")
    assert ultimo["if"] == "steps.entrada.outputs.falhas != ''"
    assert "exit 1" in ultimo["run"]


def passos_cadeia():
    return ler("cadeia.yml")["jobs"]["cadeia"]["steps"]


def indice(trecho, chave="run"):
    (i,) = [i for i, p in enumerate(passos_cadeia()) if trecho in p.get(chave, "")]
    return i


def test_containerd_image_store_antes_do_build():
    # Sem ele o Copa não corrige imagem só local.
    liga = indice("containerd-snapshotter")
    run = passos_cadeia()[liga]["run"]
    assert "/etc/docker/daemon.json" in run
    assert run.index("systemctl restart docker") < run.index("io.containerd.snapshotter")
    buildx = indice("docker/setup-buildx-action@", "uses")
    assert liga < buildx < indice("make cadeia")
    assert passos_cadeia()[buildx]["with"] == {"driver": "docker"}


def test_sbom_atestado_por_actions_attest():
    assert not [p for p in passos() if p.get("uses", "").startswith("actions/attest-sbom@")]
    (passo,) = [p for p in passos() if p.get("uses", "").startswith("actions/attest@")]
    assert passo["with"] == {
        "subject-name": "ghcr.io/gleitoncampos/${{ inputs.imagem }}",
        "subject-digest": "${{ steps.push.outputs.digest }}",
        "sbom-path": "out/${{ inputs.imagem }}/sbom.spdx.json",
        "push-to-registry": True,
    }


def test_tag_movel_so_depois_de_assinar_e_atestar():
    movel = indice("imagetools create")
    assert movel > max(
        indice("docker push"),
        indice("cosign sign"),
        indice("actions/attest-build-provenance@", "uses"),
        indice("actions/attest@", "uses"),
    )


DOCKER_REGISTRO = """#!/bin/bash
echo "$*" >> "$REGISTRO"
case "$*" in
  "image inspect"*) printf 'ghcr.io/gleitoncampos/alfa@sha256:%064d\\n' 1 ;;
  "buildx imagetools inspect"*) echo "$DIGEST_REMOTO" ;;
esac
"""

DIGEST = "sha256:" + "0" * 63 + "1"


def rodar_publicacao(tmp_path, trecho, **env):
    """Roda o `run:` que contém `trecho` com um docker falso; devolve processo e chamadas."""
    imagem = tmp_path / "images" / "alfa"
    imagem.mkdir(parents=True)
    (imagem / "image.yaml").write_text('tag: "1.2"\n')
    binario = tmp_path / "docker"
    binario.write_text(DOCKER_REGISTRO)
    binario.chmod(0o755)
    caminho = os.pathsep.join([str(tmp_path), str(Path(sys.executable).parent), os.environ["PATH"]])
    processo = subprocess.run(
        ["bash", "-e", "-c", passos_cadeia()[indice(trecho)]["run"]],
        cwd=tmp_path,
        env={
            **os.environ,
            "PATH": caminho,
            "IMG": "alfa",
            "RUN_NUMBER": "7",
            "REGISTRO": str(tmp_path / "chamadas"),
            "GITHUB_OUTPUT": str(tmp_path / "saida"),
            **env,
        },
        capture_output=True,
        text=True,
    )
    return processo, (tmp_path / "chamadas").read_text().splitlines()


def test_push_so_da_tag_imutavel(tmp_path):
    processo, chamadas = rodar_publicacao(tmp_path, "docker push")
    assert processo.returncode == 0, processo.stderr
    imutavel = "ghcr.io/gleitoncampos/alfa:1.2-r7"
    assert chamadas[:2] == [f"tag homelab-images/alfa:patched {imutavel}", f"push {imutavel}"]
    assert [c for c in chamadas if c.startswith("push ")] == [f"push {imutavel}"]
    assert chamadas[2].endswith(imutavel)
    assert (tmp_path / "saida").read_text() == f"digest={DIGEST}\n"


@pytest.mark.parametrize("remoto, codigo", [(DIGEST, 0), ("sha256:" + "f" * 64, 1)])
def test_tag_movel_aponta_para_o_digest_assinado(tmp_path, remoto, codigo):
    processo, chamadas = rodar_publicacao(
        tmp_path, "imagetools create", DIGEST=DIGEST, DIGEST_REMOTO=remoto
    )
    assert processo.returncode == codigo, processo.stderr
    repo = "ghcr.io/gleitoncampos/alfa"
    assert chamadas[0] == (
        f"buildx imagetools create --prefer-index=false -t {repo}:1.2 {repo}@{DIGEST}"
    )
    assert chamadas[1].startswith(f"buildx imagetools inspect {repo}:1.2 ")


def test_cadeia_so_roda_neste_repositorio():
    # Num workflow_call, `github.repository` é o do chamador: outro repo não assina com esta identidade.
    job = ler("cadeia.yml")["jobs"]["cadeia"]
    assert job["if"] == "github.repository == 'gleitoncampos/homelab-images'"
    readme = (WORKFLOWS.parent.parent / "README.md").read_text()
    assert "--certificate-github-workflow-repository=gleitoncampos/homelab-images" in readme
    assert "--certificate-github-workflow-ref=refs/heads/main" in readme
    assert re.search(r"gh attestation verify .*--repo gleitoncampos/homelab-images", readme)


def test_publicacao_serializada_por_imagem():
    # Push e dispatch do rescan rodam o mesmo job: em paralelo, o último a terminar decide a móvel.
    job = ler("publicar.yml")["jobs"]["imagens"]
    assert job["concurrency"] == {
        "group": "publicar-imagem-${{ matrix.imagem }}",
        "cancel-in-progress": False,
    }


def test_scan_dos_workflows_cria_o_tmp_em_disco():
    # O Trivy do Makefile monta out/.tmp como /tmp; sem o diretório, o docker o cria como root.
    for nome, id_job in (("rescan.yml", "rescan"), ("relatorio.yml", "relatorio")):
        (run,) = [
            p["run"] for p in ler(nome)["jobs"][id_job]["steps"] if "print-trivy" in p.get("run", "")
        ]
        (mkdir,) = [l for l in run.splitlines() if "out/.trivy-cache" in l]
        assert "out/.tmp" in mkdir.split(), nome


def test_renovate_atualiza_os_contexts_do_bake():
    raiz = WORKFLOWS.parent.parent
    renovate = json.loads((raiz / "renovate.json").read_text())
    (gerente,) = [
        g for g in renovate["customManagers"] if "/^docker-bake\\.hcl$/" in g["managerFilePatterns"]
    ]
    assert gerente["datasourceTemplate"] == "docker"
    bake = (raiz / "docker-bake.hcl").read_text()
    achados = [
        m.groupdict()
        for padrao in gerente["matchStrings"]
        for m in re.finditer(padrao.replace("(?<", "(?P<"), bake)
    ]
    esperado = re.findall(
        r'^\s*"([^":]+):([^"]+)"\s*=\s*"docker-image://\1:\2@(sha256:[0-9a-f]{64})"$', bake, re.M
    )
    assert len(esperado) == 2
    assert [(a["depName"], a["currentValue"], a["currentDigest"]) for a in achados] == esperado
    # Chave e valor mudam juntos: o nome da chave é o FROM do fork.
    modelo = gerente["autoReplaceStringTemplate"]
    assert modelo.count("{{{depName}}}:{{{newValue}}}") == 2 and "{{{newDigest}}}" in modelo


CURL_FALSO = """#!/bin/bash
saida=/dev/null
url=
while [ $# -gt 0 ]; do
  case "$1" in
    -o) saida=$2; shift ;;
    -w|-H) shift ;;
    https://*) url=$1 ;;
  esac
  shift
done
echo "$url" >> "$REGISTRO"
case "$url" in
  */token\\?*) codigo=$CODIGO_TOKEN; [ "$codigo" != 200 ] || echo '{"token": "anonimo"}' > "$saida" ;;
  */manifests/*) codigo=$CODIGO_MANIFESTO ;;
esac
printf '%s' "$codigo"
[ "$codigo" != 000 ] || exit 7
"""


def rodar_sonda(tmp_path, visibilidade, token, manifesto):
    """Roda o `run:` da sonda de visibilidade com um curl falso."""
    imagem = tmp_path / "images" / "alfa"
    imagem.mkdir(parents=True)
    (imagem / "image.yaml").write_text(f'tag: "1.2"\nvisibilidade: {visibilidade}\n')
    binario = tmp_path / "curl"
    binario.write_text(CURL_FALSO)
    binario.chmod(0o755)
    registro = tmp_path / "chamadas"
    registro.touch()
    caminho = os.pathsep.join([str(tmp_path), str(Path(sys.executable).parent), os.environ["PATH"]])
    processo = subprocess.run(
        ["bash", "-e", "-o", "pipefail", "-c", passos_cadeia()[indice("ghcr.io/token")]["run"]],
        cwd=tmp_path,
        env={
            **os.environ,
            "PATH": caminho,
            "IMG": "alfa",
            "DIGEST": DIGEST,
            "RUNNER_TEMP": str(tmp_path),
            "REGISTRO": str(registro),
            "CODIGO_TOKEN": token,
            "CODIGO_MANIFESTO": manifesto,
        },
        capture_output=True,
        text=True,
    )
    return processo, registro.read_text().splitlines()


def test_sonda_de_visibilidade_entre_o_push_e_a_assinatura():
    passo = passos_cadeia()[indice("ghcr.io/token")]
    assert passo["if"] == "inputs.publicar && github.ref == 'refs/heads/main'"
    assert passo["env"] == {"IMG": "${{ inputs.imagem }}", "DIGEST": "${{ steps.push.outputs.digest }}"}
    assert "${{" not in passo["run"]
    assert indice("docker push") < indice("ghcr.io/token") < indice("cosign sign")


@pytest.mark.parametrize(
    "token, manifesto, codigo",
    [
        ("200", "200", 1),  # pull anônimo funciona: pacote público
        ("403", "-", 0),  # o registro nem dá token anônimo
        ("401", "-", 0),
        ("200", "401", 0),
        ("200", "403", 0),
        ("200", "404", 0),
        ("500", "-", 1),  # resposta inesperada: fail-closed
        ("000", "-", 1),
        ("200", "500", 1),
        ("200", "000", 1),
    ],
)
def test_sonda_barra_imagem_privada_publica(tmp_path, token, manifesto, codigo):
    processo, chamadas = rodar_sonda(tmp_path, "privado", token, manifesto)
    assert processo.returncode == codigo, processo.stdout + processo.stderr
    assert chamadas[0] == "https://ghcr.io/token?scope=repository:gleitoncampos/alfa:pull"
    if manifesto != "-":
        assert chamadas[1] == f"https://ghcr.io/v2/gleitoncampos/alfa/manifests/{DIGEST}"


def test_sonda_pula_imagem_publica(tmp_path):
    processo, chamadas = rodar_sonda(tmp_path, "publico", "200", "200")
    assert processo.returncode == 0, processo.stderr
    assert chamadas == []
