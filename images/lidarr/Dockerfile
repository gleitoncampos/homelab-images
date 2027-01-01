# Lidarr estável (canal master), montado a partir do tarball da release, no molde de
# home-operations/containers: a imagem deles segue o canal develop (pre-release). Versão nova é
# trocada à mão aqui (tag do image.yaml, URL e sha256 do asset na release do GitHub).
FROM alpine:3.24@sha256:f59abe656b692d901e184be3445e084786602108599d2a51d229c0f5a48c71bf

ENV DOTNET_EnableDiagnostics=0 \
    PGGSSENCMODE=disable \
    LIDARR__UPDATE__BRANCH=master

ADD --checksum=sha256:2f794dba9d17809be273ac97483dfc76728b5f4f5023e9d2b45773ace77fc7ae \
    https://github.com/Lidarr/Lidarr/releases/download/v3.1.6.5079/Lidarr.master.3.1.6.5079.linux-musl-core-x64.tar.gz /tmp/app.tar.gz

# hadolint ignore=DL3018
RUN apk add --no-cache ca-certificates catatonit chromaprint ffmpeg icu-libs krb5-libs libintl sqlite-libs tzdata \
    && mkdir -p /app/bin /config \
    && tar xzf /tmp/app.tar.gz -C /app/bin --strip-components=1 \
    && rm -rf /tmp/app.tar.gz /app/bin/Lidarr.Update /app/bin/fpcalc \
    # UpdateMethod=docker desliga o atualizador interno: versão muda só na imagem.
    && printf 'UpdateMethod=docker\nBranch=master\nPackageVersion=3.1.6.5079\nPackageAuthor=[gleitoncampos](https://github.com/gleitoncampos/homelab-images)\n' > /app/package_info \
    && chown 1000:1000 /config

USER 1000:1000
WORKDIR /config
VOLUME ["/config"]
EXPOSE 8686

ENTRYPOINT ["/usr/bin/catatonit", "--", "/app/bin/Lidarr", "--nobrowser", "--data=/config"]
