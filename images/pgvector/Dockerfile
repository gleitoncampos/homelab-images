FROM pgvector/pgvector:0.8.7-pg16-bookworm@sha256:018b4a92e634c3a5715f613dd43497e3d8028ae051be7ba6fd127bcffb0e7957
# O upstream começa como root e o entrypoint só então troca para o usuário postgres. Já como
# postgres (999:999) ele não faz chown: o diretório de PGDATA precisa pertencer a esse uid.
USER 999:999
