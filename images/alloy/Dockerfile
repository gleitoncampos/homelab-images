FROM grafana/alloy:v1.22.1@sha256:4572ce4de9bbd0d4b5d2165c404f243f25b6ad688b3e41bcb533103b9462459f
# O upstream roda como root, mas traz o usuário alloy (dono de /var/lib/alloy). O socket do Docker
# exige o GID do grupo docker do host, que o stack informa em `user: "473:<gid>"`.
USER 473:473
