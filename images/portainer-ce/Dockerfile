FROM portainer/portainer-ce:2.39.9@sha256:cd8bb20d0f607f083767c1afe72ec1c77df913b65eed20d325eb3fcf723f374a
# O upstream roda como root e não tem /data: o WORKDIR cria o diretório já do uid, para o volume
# novo nascer gravável.
USER 65532:65532
WORKDIR /data
WORKDIR /
