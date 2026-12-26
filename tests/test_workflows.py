import re
from pathlib import Path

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
        or re.search(r"\bcosign\b|\bdocker (image )?push\b", passo.get("run", ""))
    )


def test_publicacao_so_com_input_publicar():
    publicadores = [p for p in passos() if publica(p)]
    # push, instalação do cosign, assinatura, dois atestados e SARIF.
    assert len(publicadores) == 6
    for passo in publicadores:
        assert "inputs.publicar" in passo.get("if", ""), passo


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
