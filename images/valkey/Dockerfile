FROM valkey/valkey:9.2.2-alpine@sha256:63acba13b60aa26caba528dd1db935fc635607daf043cd49f76162187059784c
# O upstream começa como root e o entrypoint só então troca para o usuário valkey. Já como valkey
# (999:1000) ele não faz chown: o que for montado em /data precisa pertencer a esse uid e gid.
USER 999:1000
