FROM ghcr.io/google/cadvisor:v0.61.1@sha256:9def5b7a01cbf75bad93197bacc08f8e9139223c02083c940dbbd4811a48fb1b
# O upstream roda como root e continua (exceção de rootless no image.yaml). O LABEL gera manifesto
# próprio: sem instrução nenhuma o Copacetic recusa esta imagem ("exactly one source").
LABEL org.opencontainers.image.source="https://github.com/gleitoncampos/homelab-images"
