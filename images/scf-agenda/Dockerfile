# Template OCI de CT LXC de sistema para a agenda do segundo-cerebro-feeder: systemd como PID 1
# sobe dockerd e cron; a agenda roda como o usuário scf. Nenhum segredo nem login entra na imagem:
# credencial do Claude, chave SSH, clone do feeder e estado vivem no HOME, num volume próprio do CT.
FROM debian:13@sha256:db311a288aef4e4e0a3c2c1de9a948150774c7a16ac449fc117c899faff8902c

LABEL org.opencontainers.image.version="1.0.0"

SHELL ["/bin/bash", "-o", "pipefail", "-c"]

# ifupdown: o Proxmox grava a rede do CT em /etc/network/interfaces.
# hadolint ignore=DL3008
RUN apt-get update \
    && apt-get upgrade -y \
    && apt-get install -y --no-install-recommends \
        ca-certificates cron curl git gpg ifupdown iproute2 nodejs npm openssh-client procps \
        python3 python3-venv sqlite3 systemd systemd-sysv tzdata \
    && install -d -m 0755 /etc/apt/keyrings \
    && curl -fsSL -o /etc/apt/keyrings/docker.asc https://download.docker.com/linux/debian/gpg \
    # Fingerprint publicado em docs.docker.com (instalação no Debian).
    && fpr=$(gpg --show-keys --with-colons /etc/apt/keyrings/docker.asc | awk -F: '$1 == "pub" {p = 1; next} $1 == "fpr" && p {print $10; p = 0}') \
    && { [ "$fpr" = 9DC858229FC7DD38854AE2D88D81803C0EBFCD88 ] || { echo "fingerprint da Docker difere: '$fpr'" >&2; exit 1; }; } \
    && echo "deb [arch=amd64 signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/debian trixie stable" \
        > /etc/apt/sources.list.d/docker.list \
    && apt-get update \
    && apt-get install -y --no-install-recommends \
        docker-ce=5:29.10.2-1~debian.13~trixie docker-ce-cli=5:29.10.2-1~debian.13~trixie \
        containerd.io docker-compose-plugin \
    && rm -rf /var/lib/apt/lists/* \
    && ln -sf /usr/share/zoneinfo/America/Sao_Paulo /etc/localtime \
    && echo America/Sao_Paulo > /etc/timezone \
    && systemctl enable docker.service cron.service \
    && groupadd -g 1000 scf \
    && useradd -u 1000 -g scf -G docker -m -s /bin/bash scf

# O claude-code não entra na imagem (proprietário): o scf-primeiro-acesso o instala no HOME.
# Autoupdate desligado: a versão muda só aqui.
ENV CLAUDE_CODE_VERSION=2.1.332
RUN install -d -m 0755 /etc/claude-code \
    && echo '{"env": {"DISABLE_AUTOUPDATER": "1"}}' > /etc/claude-code/managed-settings.json \
    && echo "CLAUDE_CODE_VERSION=${CLAUDE_CODE_VERSION}" > /etc/default/scf-agenda

# /usr/bin/claude: o cron da agenda roda com PATH=/usr/bin:/bin e o verificar chama "claude".
COPY --chmod=0755 scf-primeiro-acesso /usr/local/bin/
COPY --chmod=0755 claude /usr/bin/claude

# Sem USER: PID 1 é o systemd do CT (root); quem roda a agenda é o usuário scf (crontab dele).
STOPSIGNAL SIGRTMIN+3
CMD ["/sbin/init"]
