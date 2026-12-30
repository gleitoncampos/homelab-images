FROM postgres:18.7-trixie@sha256:6ffe8a1f493d046f17c6ba72238347d9b9c63bf90d1dd385ecee394942eaf8bc
# O upstream começa como root e o entrypoint só então troca para o usuário postgres. Já como
# postgres (999:999) ele não faz chown: o diretório de PGDATA precisa pertencer a esse uid.
USER 999:999
