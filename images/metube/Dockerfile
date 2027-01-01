FROM ghcr.io/alexta69/metube:2026.12.24@sha256:fe1db8c44aab65141376a7e4057fee1bc42e5ed3277cada2432cf83992566132
# O upstream começa como root e o entrypoint só então troca para PUID:PGID com gosu. Com USER ele
# não faz chown nem usa gosu: o que for montado em /downloads, TEMP_DIR e STATE_DIR precisa ser
# gravável por 1001:100, o dono da pasta de destino no NAS.
USER 1001:100
