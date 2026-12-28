FROM traefik:v3.7.23@sha256:ba775bcc536876fbb0e2ee9953fe5e2d6bc8e8b2c71f35ca5b6fb253e6317745
# O upstream roda como root. O socket do Docker exige o GID do grupo docker do host, que o stack
# informa em `user: "65532:<gid>"`; /data (acme.json) precisa pertencer ao uid 65532.
USER 65532:65532
