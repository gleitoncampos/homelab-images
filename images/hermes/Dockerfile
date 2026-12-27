# Hermes Agent com o CLI do Orca no PATH. Só o cliente: o servidor roda na imagem orca e o
# pareamento vive no HOME montado em runtime. ENTRYPOINT, USER e CMD são os da base (s6-overlay).
FROM nousresearch/hermes-agent:v1.1.1@sha256:ddd4943cdf27b97202d3d045490bc4413cddfffd7d91ba7b04f06964b977ec6f

# Mesmo tarball de images/orca (release v1.4.323), para CLI e servidor andarem na mesma versão.
ARG ORCA_SHA256=ad32d7b57e9004c9cf1b7be5bdee18b1103ca2bc397a367e4735786ea8a17e9f

SHELL ["/bin/bash", "-o", "pipefail", "-c"]

RUN curl -fsSL -o /tmp/orca.tar.gz \
        https://github.com/stablyai/orca/releases/download/v1.4.323/orca-server-linux-x64.tar.gz \
    && echo "${ORCA_SHA256}  /tmp/orca.tar.gz" | sha256sum -c - \
    && install -d -m 0755 /opt/orca/1.4.323 \
    && tar -xzf /tmp/orca.tar.gz -C /opt/orca/1.4.323 --strip-components=1 --no-same-owner \
    && rm /tmp/orca.tar.gz \
    && ln -s 1.4.323 /opt/orca/current \
    && ln -s /opt/orca/current/bin/orca-ide /usr/local/bin/orca
