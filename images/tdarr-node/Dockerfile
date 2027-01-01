FROM ghcr.io/haveagitgat/tdarr_node:3.14.00@sha256:4487beb6578ebbdfdcc28e28320e5c02265af372356384df646a5a721f8f3c4b
# O upstream roda como root e continua (exceção de rootless no image.yaml). O LABEL gera manifesto
# próprio: sem instrução nenhuma o Copacetic recusa esta imagem ("exactly one source").
LABEL org.opencontainers.image.source="https://github.com/gleitoncampos/homelab-images"
