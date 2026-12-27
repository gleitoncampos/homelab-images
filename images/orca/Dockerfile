# Orca headless (orca serve) com os CLIs dos agentes. Nenhum segredo entra na imagem:
# chave SSH, login das contas e pareamento vivem no HOME montado em runtime.
FROM debian:13@sha256:db311a288aef4e4e0a3c2c1de9a948150774c7a16ac449fc117c899faff8902c

# Tarball do servidor da release v1.4.323; sha256 do orca-server-sha256sums.txt dela.
ARG ORCA_SHA256=ad32d7b57e9004c9cf1b7be5bdee18b1103ca2bc397a367e4735786ea8a17e9f

SHELL ["/bin/bash", "-o", "pipefail", "-c"]

# hadolint ignore=DL3008
RUN apt-get update \
    && apt-get upgrade -y \
    && apt-get install -y --no-install-recommends \
        ansible ca-certificates curl gh git gpg make nodejs npm openssh-client \
        python3-cryptography python3-venv rsync \
    && install -d -m 0755 /etc/apt/keyrings \
    && curl -fsSL -o /etc/apt/keyrings/docker.asc https://download.docker.com/linux/debian/gpg \
    && curl -fsSL -o /etc/apt/keyrings/hashicorp.asc https://apt.releases.hashicorp.com/gpg \
    # Fingerprints publicados: docs.docker.com (instalação no Debian) e hashicorp.com/security.
    && for chave in docker.asc:9DC858229FC7DD38854AE2D88D81803C0EBFCD88 \
                    hashicorp.asc:D55C0D1AC78A8D8126CB631CFC9CA96ACA026560; do \
        fpr=$(gpg --show-keys --with-colons "/etc/apt/keyrings/${chave%%:*}" | awk -F: '$1 == "pub" {p = 1; next} $1 == "fpr" && p {print $10; p = 0}'); \
        [ "$fpr" = "${chave#*:}" ] || { echo "fingerprint de ${chave%%:*} difere: '$fpr'" >&2; exit 1; }; \
    done \
    && echo "deb [arch=amd64 signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/debian trixie stable" \
        > /etc/apt/sources.list.d/docker.list \
    && echo "deb [arch=amd64 signed-by=/etc/apt/keyrings/hashicorp.asc] https://apt.releases.hashicorp.com trixie main" \
        > /etc/apt/sources.list.d/hashicorp.list \
    && apt-get update \
    && apt-get install -y --no-install-recommends docker-ce-cli=5:29.10.2-1~debian.13~trixie terraform=1.17.3-1 \
    && rm -rf /var/lib/apt/lists/* \
    # A collection awx não é usada e o nome settings.py dela reprova o Dockle (CIS-DI-0010).
    && rm -r /usr/lib/python3/dist-packages/ansible_collections/awx

# O claude-code não entra na imagem (proprietário): o orca-claude-code o instala no HOME em runtime.
# Autoupdate desligado: a versão muda só aqui.
ENV CLAUDE_CODE_VERSION=2.1.332
ENV PATH="$PATH:/home/orca/.local/bin"

# hadolint ignore=DL3016
RUN npm install -g @openai/codex@0.175.0 \
    && rm -r /root/.npm \
    && install -d -m 0755 /etc/claude-code \
    && echo '{"env": {"DISABLE_AUTOUPDATER": "1"}}' > /etc/claude-code/managed-settings.json

RUN curl -fsSL -o /tmp/orca.tar.gz \
        https://github.com/stablyai/orca/releases/download/v1.4.323/orca-server-linux-x64.tar.gz \
    && echo "${ORCA_SHA256}  /tmp/orca.tar.gz" | sha256sum -c - \
    && install -d -m 0755 /opt/orca/1.4.323 \
    && tar -xzf /tmp/orca.tar.gz -C /opt/orca/1.4.323 --strip-components=1 --no-same-owner \
    && rm /tmp/orca.tar.gz \
    && ln -s 1.4.323 /opt/orca/current \
    && ln -s /opt/orca/current/bin/orca-ide /usr/local/bin/orca-ide \
    && groupadd -g 1000 orca \
    && useradd -u 1000 -g orca -m -s /bin/bash orca

COPY --chmod=0755 entrypoint.sh /usr/local/bin/orca-entrypoint
COPY --chmod=0755 homelab-guard orca-claude-code wrappers/terraform wrappers/ansible-playbook /usr/local/bin/

# A decisão da fábrica é USER orca (uid 1000).
# hadolint ignore=DL3066
USER orca
WORKDIR /home/orca
EXPOSE 6768
ENTRYPOINT ["/usr/local/bin/orca-entrypoint"]
