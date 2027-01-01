# Lidarr do canal develop (pre-release), versão fixada, por escolha do dono em 31/12: a estável traz
# .NET sem suporte. Migração de banco de versão major não volta: backup de /config antes de trocar.
# Montado a partir do tarball da release, no molde de home-operations/containers. Versão nova é
# trocada à mão aqui (tag do image.yaml, URL e sha256 do asset na release do GitHub).
FROM alpine:3.24@sha256:f59abe656b692d901e184be3445e084786602108599d2a51d229c0f5a48c71bf

SHELL ["/bin/ash", "-o", "pipefail", "-c"]

ENV DOTNET_EnableDiagnostics=0 \
    PGGSSENCMODE=disable \
    LIDARR__UPDATE__BRANCH=develop

# hadolint ignore=DL3018
RUN apk add --no-cache ca-certificates catatonit chromaprint ffmpeg icu-libs krb5-libs libintl sqlite-libs tzdata \
    && wget -qO /tmp/app.tar.gz https://github.com/Lidarr/Lidarr/releases/download/v4.0.0.5292/Lidarr.develop.4.0.0.5292.linux-musl-core-x64.tar.gz \
    && echo "621f3780a6e5a9c4ae47b2b67e57f09546d5c1d8216c8bac65383dd87c4abdec  /tmp/app.tar.gz" | sha256sum -c - \
    && mkdir -p /app/bin /config \
    && tar xzf /tmp/app.tar.gz -C /app/bin --strip-components=1 --no-same-owner \
    && rm -rf /tmp/app.tar.gz /app/bin/Lidarr.Update /app/bin/fpcalc \
    # UpdateMethod=docker desliga o atualizador interno: versão muda só na imagem.
    && printf 'UpdateMethod=docker\nBranch=develop\nPackageVersion=4.0.0.5292\nPackageAuthor=[gleitoncampos](https://github.com/gleitoncampos/homelab-images)\n' > /app/package_info \
    && chown 1000:1000 /config

USER 1000:1000
WORKDIR /config
VOLUME ["/config"]
EXPOSE 8686

ENTRYPOINT ["/usr/bin/catatonit", "--", "/app/bin/Lidarr", "--nobrowser", "--data=/config"]
