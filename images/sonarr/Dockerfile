# Sonarr do canal develop (pre-release), versão fixada, por escolha do dono em 31/12: a estável traz
# .NET sem suporte. Migração de banco de versão major não volta: backup de /config antes de trocar.
# Montado a partir do tarball da release, no molde de home-operations/containers. Versão nova é
# trocada à mão aqui (tag do image.yaml, URL e sha256 do asset na release do GitHub).
FROM alpine:3.24@sha256:f59abe656b692d901e184be3445e084786602108599d2a51d229c0f5a48c71bf

SHELL ["/bin/ash", "-o", "pipefail", "-c"]

ENV DOTNET_EnableDiagnostics=0 \
    PGGSSENCMODE=disable \
    SONARR__UPDATE__BRANCH=develop

# hadolint ignore=DL3018
RUN apk add --no-cache ca-certificates catatonit icu-libs krb5-libs libintl sqlite-libs tzdata \
    && wget -qO /tmp/app.tar.gz https://github.com/Sonarr/Sonarr/releases/download/v5.0.0.3250/Sonarr.develop.5.0.0.3250.linux-musl-x64.tar.gz \
    && echo "8a05ceba5f4f3d095de772f177dc26630cf5231ed5f391cdb7c93a51b0c7b414  /tmp/app.tar.gz" | sha256sum -c - \
    && mkdir -p /app/bin /config \
    && tar xzf /tmp/app.tar.gz -C /app/bin --strip-components=1 --no-same-owner \
    && rm -rf /tmp/app.tar.gz /app/bin/Sonarr.Update \
    # UpdateMethod=docker desliga o atualizador interno: versão muda só na imagem.
    && printf 'UpdateMethod=docker\nBranch=develop\nPackageVersion=5.0.0.3250\nPackageAuthor=[gleitoncampos](https://github.com/gleitoncampos/homelab-images)\n' > /app/package_info \
    && chown 1000:1000 /config

USER 1000:1000
WORKDIR /config
VOLUME ["/config"]
EXPOSE 8989

ENTRYPOINT ["/usr/bin/catatonit", "--", "/app/bin/Sonarr", "--nobrowser", "--data=/config"]
