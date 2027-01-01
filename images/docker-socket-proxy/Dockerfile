FROM tecnativa/docker-socket-proxy:v0.5.0@sha256:753044cb0851ce53ab44c2504872ff02ae37be9c294fa8abea3754074e61eab4
# O upstream roda como root e continua (exceção de rootless no image.yaml). O LABEL gera manifesto
# próprio: sem instrução nenhuma o Copacetic recusa esta imagem ("exactly one source").
LABEL org.opencontainers.image.source="https://github.com/gleitoncampos/homelab-images"
