# Sonarr estável (canal main), montado a partir do tarball da release, no molde de
# home-operations/containers: a imagem deles segue o canal develop (pre-release). Versão nova é
# trocada à mão aqui (tag do image.yaml, URL e sha256 do asset na release do GitHub).
FROM alpine:3.24@sha256:f59abe656b692d901e184be3445e084786602108599d2a51d229c0f5a48c71bf

ENV DOTNET_EnableDiagnostics=0 \
    PGGSSENCMODE=disable \
    SONARR__UPDATE__BRANCH=main

ADD --checksum=sha256:549027593de725b132e9b87b06b5b9466506096270d45e047051005091dbfe31 \
    https://github.com/Sonarr/Sonarr/releases/download/v4.0.20.3014/Sonarr.main.4.0.20.3014.linux-musl-x64.tar.gz /tmp/app.tar.gz

# hadolint ignore=DL3018
RUN apk add --no-cache ca-certificates catatonit icu-libs krb5-libs libintl sqlite-libs tzdata \
    && mkdir -p /app/bin /config \
    && tar xzf /tmp/app.tar.gz -C /app/bin --strip-components=1 \
    && rm -rf /tmp/app.tar.gz /app/bin/Sonarr.Update \
    # UpdateMethod=docker desliga o atualizador interno: versão muda só na imagem.
    && printf 'UpdateMethod=docker\nBranch=main\nPackageVersion=4.0.20.3014\nPackageAuthor=[gleitoncampos](https://github.com/gleitoncampos/homelab-images)\n' > /app/package_info \
    && chown 1000:1000 /config

USER 1000:1000
WORKDIR /config
VOLUME ["/config"]
EXPOSE 8989

ENTRYPOINT ["/usr/bin/catatonit", "--", "/app/bin/Sonarr", "--nobrowser", "--data=/config"]
