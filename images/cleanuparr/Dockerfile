FROM ghcr.io/cleanuparr/cleanuparr:2.11.5@sha256:0280612b25c544389bd48e9c2ee638f5c64b4ee64d9670c43dc4f83b398c7cb8
# O upstream começa como root e o entrypoint só então cria o usuário PUID:PGID. Não sendo root, o
# entrypoint pula essa parte (modo rootless documentado): /config precisa ser gravável por 1000:1000.
USER 1000:1000
