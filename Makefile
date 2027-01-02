# Cadeia local da fábrica; o CI chama estes mesmos alvos.
# Uso: make check | make cadeia IMG=<nome> [HOJE=AAAA-MM-DD]

# O digest fecha a linha: sem aspas nem comentário depois.
HADOLINT_IMAGE := hadolint/hadolint:v2.17.0@sha256:fcfb13bca1f605f3eb57d6afe57feb3451d1d4cbdfee1d3bdeeb3e7275b0f569
TRIVY_IMAGE := aquasec/trivy:0.77.0@sha256:6c905f47039ccead7e05e9c452b9a880e02d5a410d7eb6b70fa71fd9f7f54a36
DOCKLE_IMAGE := goodwithtech/dockle:v0.4.15@sha256:eade932f793742de0aa8755406c7677cd7696f8675b6180926f7eeffa7abe6b9
SYFT_IMAGE := anchore/syft:v1.58.0@sha256:1be4f32a53fdf0e20751603b88a26853044648089a017cc5cad7f5778a9fda03
ACTIONLINT_IMAGE := rhysd/actionlint:1.7.12@sha256:b1934ee5f1c509618f2508e6eb47ee0d3520686341fec936f3b79331f9315667
ZIZMOR_IMAGE := ghcr.io/zizmorcore/zizmor:1.33.1@sha256:ecd3ffe6158de1322e05a044ed43749bee12b1dccb7e1a7859bc6ac4b2a1c516

# Copacetic roda no host porque precisa do buildkit dele. Binário linux/amd64 da release.
COPA_VERSAO := 0.16.0
COPA_SHA256 := 49fcebeaf5456b7aaaf9f9d2d03d89601e87138107d6567dd1e7b19ad81fa196
COPA := out/.bin/copa-$(COPA_VERSAO)

PYTHON ?= python3
# Trivy, Dockle e Syft leem a imagem local por este socket, com o usuário do host para out/ não
# ficar com arquivo de root. Em docker rootless, sobrescreva:
#   DOCKER_SOCK=$XDG_RUNTIME_DIR/docker.sock DOCKER_USER=0:0
DOCKER_SOCK ?= /var/run/docker.sock
DOCKER_USER ?= $(shell id -u):$(shell id -g)

BUILD = homelab-images/$(IMG):build
PATCHED = homelab-images/$(IMG):patched
OUT = out/$(IMG)

# /tmp em disco, não em RAM: os scanners extraem ali a imagem, e a do hermes passa de 6 GB.
COM_DOCKER = docker run --rm --user $(DOCKER_USER) \
	--group-add $(shell stat -c %g $(DOCKER_SOCK)) \
	-v $(DOCKER_SOCK):/var/run/docker.sock -v $(CURDIR)/out/.tmp:/tmp -e HOME=/tmp
TRIVY_CACHE = -v $(CURDIR)/out/.trivy-cache:/cache
TRIVY = $(COM_DOCKER) $(TRIVY_CACHE) $(TRIVY_IMAGE) --cache-dir /cache

define CVE_SO_CORRIGIVEL_PY
import json, sys
resultados = json.load(open(sys.argv[1])).get("Results") or []
print(sum(bool(v.get("FixedVersion"))
          for r in resultados if r.get("Class") == "os-pkgs"
          for v in r.get("Vulnerabilities") or []))
endef

define ROOTLESS_PY
import sys, yaml
excecao = yaml.safe_load(open(sys.argv[1]))["rootless"]
usuario = sys.argv[2]
if usuario.split(":")[0] not in ("", "0", "root"):
    print(f"rootless: USER {usuario}")
elif isinstance(excecao, dict) and excecao.get("motivo") and excecao.get("mitigacao"):
    print(f"rootless: exceção aceita: {excecao['motivo']}")
else:
    sys.exit(f"ERRO rootless: a imagem roda como root (USER '{usuario}') sem exceção no image.yaml")
endef

define SMOKE_PY
import re, subprocess, sys, yaml
teste = yaml.safe_load(open(sys.argv[1]))["teste"]
cmd = ["docker", "run", "--rm", "--pull", "never", "--read-only", "--cap-drop", "ALL",
       "--security-opt", "no-new-privileges"]
for caminho in teste["tmpfs"]:
    cmd += ["--tmpfs", caminho]
if teste["entrypoint"] is not None:
    cmd += ["--entrypoint", teste["entrypoint"]]
cmd += [sys.argv[2], *teste["comando"]]
proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                      errors="replace")
print(proc.stdout, end="")
if proc.returncode:
    sys.exit(f"ERRO smoke: o comando saiu com {proc.returncode}")
if not re.search(teste["saida"], proc.stdout):
    sys.exit(f"ERRO smoke: a saída não casa com {teste['saida']!r}")
print("smoke: ok")
endef

# Contexto do bake em git traz o Dockerfile de um fork: baixa o do mesmo SHA para o hadolint.
# Por ser de terceiro, só erro reprova; os avisos ficam no log.
define FORK_PY
import re, sys, urllib.request, yaml
contexto = yaml.safe_load(open(sys.argv[1]))["contexto_git"]
if contexto:
    m = re.fullmatch(r"https://github\.com/(.+?)\.git#([0-9a-f]{40})", contexto)
    if not m:
        sys.exit("ERRO lint: contexto_git fora do formato https://github.com/<fork>.git#<sha>")
    img = sys.argv[1].split("/")[-2]
    bake = open("docker-bake.hcl").read()
    bloco = re.search(rf'^target "{img}" \{{(.*?)^\}}', bake, re.M | re.S)
    arquivo = bloco and re.search(r'^\s*dockerfile\s*=\s*"([^"]+)"', bloco[1], re.M)
    url = f"https://raw.githubusercontent.com/{m[1]}/{m[2]}/{arquivo[1] if arquivo else 'Dockerfile'}"
    urllib.request.urlretrieve(url, sys.argv[2])
    # O bake só troca a base que casa pelo nome: FROM fora dos contexts viria pela tag móvel.
    sys.path.insert(0, "scripts")
    from pathlib import Path
    from validar import contextos_do_bake, ler_dockerfile
    contextos = contextos_do_bake(bake, img)
    soltas = [r for r in ler_dockerfile(Path(sys.argv[2]))[0] if "@sha256:" not in r and r not in contextos]
    if soltas:
        sys.exit(f"ERRO lint: base sem digest nos contexts: {', '.join(soltas)}")
endef

export CVE_SO_CORRIGIVEL_PY ROOTLESS_PY SMOKE_PY FORK_PY

.DEFAULT_GOAL := check
# A cadeia depende da ordem dos pré-requisitos.
.NOTPARALLEL:
.PHONY: check lint-workflows imagem lint build scan patch gate rootless smoke dockle sbom cadeia

check: lint-workflows
	$(PYTHON) scripts/validar.py
	$(PYTHON) -m pytest -q tests
	@for f in images/*/Dockerfile; do \
		[ -e "$$f" ] || continue; \
		echo "hadolint $$f"; \
		docker run --rm -i $(HADOLINT_IMAGE) < "$$f" || exit 1; \
	done

lint-workflows:
	@if [ -z "$$(find .github/workflows -name '*.yml' -o -name '*.yaml' 2>/dev/null)" ]; then \
		echo "sem workflows em .github/workflows"; \
	else \
		docker run --rm --user $(DOCKER_USER) -v $(CURDIR):/repo:ro -w /repo $(ACTIONLINT_IMAGE) && \
		docker run --rm --user $(DOCKER_USER) -v $(CURDIR):/repo:ro -w /repo $(ZIZMOR_IMAGE) --offline .github/workflows; \
	fi

imagem:
	@test -n "$(IMG)" && test -f "images/$(IMG)/image.yaml" || \
		{ echo "ERRO: use IMG=<nome> de um diretório em images/"; exit 1; }
	@mkdir -p $(OUT) out/.trivy-cache out/.tmp

lint: imagem
	@mkdir -p $(OUT)/fork
	rm -f $(OUT)/fork/Dockerfile
	$(PYTHON) -c "$$FORK_PY" images/$(IMG)/image.yaml $(OUT)/fork/Dockerfile
	@achou=; for f in images/$(IMG)/Dockerfile $(OUT)/fork/Dockerfile; do \
		[ -e "$$f" ] || continue; achou=1; \
		limiar=; \
		[ "$$f" != $(OUT)/fork/Dockerfile ] || limiar="--failure-threshold error"; \
		echo "hadolint $$limiar $$f"; \
		docker run --rm -i $(HADOLINT_IMAGE) /bin/hadolint $$limiar - < "$$f" || exit 1; \
	done; \
	test -n "$$achou" || { echo "ERRO lint: nenhum Dockerfile para $(IMG)"; exit 1; }

# A base do openbot traz camadas sem compressão e a camada do COPY sai em gzip: o trivy com
# --image-src docker quebra na mistura ("archive/tar: invalid tar header"). Tudo sem compressão passa.
BAKE_SAIDA_openbot := type=docker,compression=uncompressed,force-compression=true

build: imagem
	docker buildx bake $(if $(BAKE_SAIDA_$(IMG)),--set '$(IMG).output=$(BAKE_SAIDA_$(IMG))',--load) \
		--set '$(IMG).tags=$(BUILD)' $(IMG)

scan: imagem
	$(TRIVY) image --image-src docker --format json $(BUILD) > $(OUT)/trivy-pre.json

# O binário só chega ao destino depois do sha256 conferido.
$(COPA):
	@mkdir -p $(@D)
	d=$$(mktemp -d) && \
	curl -fsSL -o "$$d/copa.tar.gz" \
		https://github.com/project-copacetic/copacetic/releases/download/v$(COPA_VERSAO)/copa_$(COPA_VERSAO)_linux_amd64.tar.gz && \
	echo "$(COPA_SHA256)  $$d/copa.tar.gz" | sha256sum -c - && \
	tar -xzf "$$d/copa.tar.gz" -C "$$d" copa && \
	mv "$$d/copa" $@

# Falha do copa não decide nada: o gate bloqueia se sobrar CVE corrigível.
patch: imagem $(COPA)
	@n=$$($(PYTHON) -c "$$CVE_SO_CORRIGIVEL_PY" $(OUT)/trivy-pre.json) || exit 1; \
	if [ "$$n" -gt 0 ]; then \
		echo "$$n CVE de SO corrigível: copa patch $(BUILD)"; \
		$(COPA) patch -i $(BUILD) -r $(OUT)/trivy-pre.json -t patched \
			|| { echo "::warning::copa falhou para $(IMG); imagem segue sem patch"; docker tag $(BUILD) $(PATCHED); }; \
	else \
		echo "sem CVE de SO corrigível: docker tag $(BUILD) $(PATCHED)"; \
		docker tag $(BUILD) $(PATCHED); \
	fi

gate: imagem
	rm -f $(OUT)/resumo.json
	$(TRIVY) image --image-src docker --format json $(PATCHED) > $(OUT)/trivy-pos.json
	docker run --rm --user $(DOCKER_USER) $(TRIVY_CACHE) -v $(CURDIR)/$(OUT):/out:ro $(TRIVY_IMAGE) \
		--cache-dir /cache convert --format sarif /out/trivy-pos.json > $(OUT)/trivy-pos.sarif
	$(PYTHON) scripts/gate.py --trivy $(OUT)/trivy-pos.json --vex images/$(IMG)/vex.json \
		$(if $(HOJE),--hoje $(HOJE)) --saida $(OUT)/resumo.json

rootless: imagem
	@u=$$(docker image inspect --format '{{.Config.User}}' $(PATCHED)) && \
		$(PYTHON) -c "$$ROOTLESS_PY" images/$(IMG)/image.yaml "$$u"

smoke: imagem
	$(PYTHON) -c "$$SMOKE_PY" images/$(IMG)/image.yaml $(PATCHED)

# Nome de arquivo que o CIS-DI-0010 toma por credencial: módulo settings.py das libs do Hermes.
DOCKLE_ACEITA_hermes := settings.py
# app/api/settings.py do Securo, mesmo falso positivo.
DOCKLE_ACEITA_securo-backend := settings.py
# settings.py de libs Python e do próprio paperless (documents/settings.py), mesmo falso positivo.
DOCKLE_ACEITA_paperless-ngx := settings.py
# settings.py do bazarr (api/system) e da plexapi que ele embute, mesmo falso positivo.
DOCKLE_ACEITA_bazarr := settings.py
# settings.py de libs Python do venv do byparr (courlan, dateparser, htmldate, trafilatura), mesmo falso positivo.
DOCKLE_ACEITA_byparr := settings.py
# ENV que o CIS-DI-0010 toma por credencial: `key=` é a impressão da chave GPG pública do apt do Postgres.
DOCKLE_CHAVE_pgvector := key
# `KEY_SHA512=` é o checksum publicado da chave de assinatura dos pacotes do nginx.
DOCKLE_CHAVE_securo-frontend := KEY_SHA512
# Mesma impressão da chave GPG do apt do Postgres que a do pgvector (as duas bases são a oficial).
DOCKLE_CHAVE_postgres := key
# ENV *_SECRETFILE do gluetun: valor é o caminho do arquivo de segredo (/run/secrets/...), não credencial.
# O dockle acusa só a primeira chave suspeita por linha de histórico, então todas entram.
DOCKLE_CHAVE_gluetun := OPENVPN_USER_SECRETFILE OPENVPN_PASSWORD_SECRETFILE WIREGUARD_CONF_SECRETFILE \
	WIREGUARD_PRIVATE_KEY_SECRETFILE WIREGUARD_PRESHARED_KEY_SECRETFILE WIREGUARD_ADDRESSES_SECRETFILE \
	OPENVPN_CLIENTCRT_SECRETFILE OPENVPN_CLIENTKEY_SECRETFILE OPENVPN_ENCRYPTED_KEY_SECRETFILE \
	OPENVPN_KEY_PASSPHRASE_SECRETFILE HTTPPROXY_USER_SECRETFILE HTTPPROXY_PASSWORD_SECRETFILE \
	SHADOWSOCKS_PASSWORD_SECRETFILE
DOCKLE_CHAVE_postgres-vectorchord := key
# `VALKEY_VERSION=` é a versão do Valkey; o CIS-DI-0010 casa o KEY do nome.
DOCKLE_CHAVE_valkey := VALKEY_VERSION
# `PAPERLESS_SECRET_KEY=build-time-dummy` do collectstatic no build do upstream; não fica no ENV da imagem.
DOCKLE_CHAVE_paperless-ngx := PAPERLESS_SECRET_KEY
# `SECRETS=0` é a flag do docker-socket-proxy que libera ou bloqueia a rota /secrets da API do Docker; não é credencial.
DOCKLE_CHAVE_docker-socket-proxy := SECRETS
# `AUTH_PASSWORD_FILE=` é o caminho (vazio por padrão) do arquivo de senha do tinyproxy; não é credencial.
DOCKLE_CHAVE_tinyproxy := AUTH_PASSWORD_FILE
# `CLAUDE_PROXY_PASSTHROUGH=1` é a flag do Meridian que devolve tool calls ao cliente; não é credencial.
DOCKLE_CHAVE_meridian := CLAUDE_PROXY_PASSTHROUGH

# O Dockle lê o .dockleignore do diretório de trabalho.
dockle: imagem
	$(COM_DOCKER) -v $(CURDIR)/images/$(IMG):/work:ro -w /work $(DOCKLE_IMAGE) \
		--exit-code 1 --exit-level warn $(addprefix --accept-file ,$(DOCKLE_ACEITA_$(IMG))) \
		$(addprefix --accept-key ,$(DOCKLE_CHAVE_$(IMG))) $(PATCHED)

# O actions/attest recusa SBOM a partir de 16 MiB: vai só a lista de pacotes, sem a de arquivos nem
# a relação de posse arquivo-pacote (que traz os arquivos de volta),
# e o tamanho é conferido aqui para quebrar já no PR.
sbom: imagem
	$(COM_DOCKER) -e SYFT_CHECK_FOR_APP_UPDATE=false -e SYFT_FILE_METADATA_SELECTION=none \
		-e SYFT_RELATIONSHIPS_PACKAGE_FILE_OWNERSHIP=false $(SYFT_IMAGE) \
		docker:$(PATCHED) -o spdx-json > $(OUT)/sbom.spdx.json
	@t=$$(stat -c %s $(OUT)/sbom.spdx.json) && [ "$$t" -lt 16777216 ] || \
		{ echo "ERRO sbom: $(OUT)/sbom.spdx.json tem $$t bytes; o actions/attest aceita menos de 16 MiB"; exit 1; }

cadeia: lint build scan patch gate rootless smoke dockle sbom
