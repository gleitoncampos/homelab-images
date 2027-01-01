# Radarr estável (canal master), montado a partir do tarball da release, no molde de
# home-operations/containers: a imagem deles segue o canal develop (pre-release). Versão nova é
# trocada à mão aqui (tag do image.yaml, URL e sha256 do asset na release do GitHub).
FROM alpine:3.24@sha256:f59abe656b692d901e184be3445e084786602108599d2a51d229c0f5a48c71bf

SHELL ["/bin/ash", "-o", "pipefail", "-c"]

ENV DOTNET_EnableDiagnostics=0 \
    PGGSSENCMODE=disable \
    RADARR__UPDATE__BRANCH=master

# hadolint ignore=DL3018
RUN apk add --no-cache ca-certificates catatonit icu-libs krb5-libs libintl tzdata \
    && wget -qO /tmp/app.tar.gz https://github.com/Radarr/Radarr/releases/download/v7.1.2.11103/Radarr.master.7.1.2.11103.linux-musl-core-x64.tar.gz \
    && echo "6d23340b64319ed37b330db478c232148c6496c5742459daef09b36eb4e3f07f  /tmp/app.tar.gz" | sha256sum -c - \
    && mkdir -p /app/bin /config \
    && tar xzf /tmp/app.tar.gz -C /app/bin --strip-components=1 --no-same-owner \
    && rm -rf /tmp/app.tar.gz /app/bin/Radarr.Update \
    # UpdateMethod=docker desliga o atualizador interno: versão muda só na imagem.
    && printf 'UpdateMethod=docker\nBranch=master\nPackageVersion=7.1.2.11103\nPackageAuthor=[gleitoncampos](https://github.com/gleitoncampos/homelab-images)\n' > /app/package_info \
    && chown 1000:1000 /config

USER 1000:1000
WORKDIR /config
VOLUME ["/config"]
EXPOSE 7878

ENTRYPOINT ["/usr/bin/catatonit", "--", "/app/bin/Radarr", "--nobrowser", "--data=/config"]
