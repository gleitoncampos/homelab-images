FROM ghcr.io/immich-app/postgres:19-vectorchord1.5.0@sha256:a1c18549fff597b92a7b7dbe25aac3f0a284195b2ca49d89a5fb15a1a226e0c3
# O upstream começa como root e o entrypoint só então troca para o usuário postgres. Já como
# postgres (999:999) ele não faz chown: o diretório de PGDATA precisa pertencer a esse uid.
USER 999:999
