FROM redis:8.12.1-alpine@sha256:cb0e32462c8623ecb76f888fce6042cba1266daf5daaae2d4dcff397f97af663
# O upstream começa como root e o entrypoint só então troca para o usuário redis. Já como redis
# (999:1000) ele não faz chown: o que for montado em /data precisa pertencer a esse uid e gid.
USER 999:1000
