FROM ghcr.io/securo-finance/securo-backend:0.27.0@sha256:750157c00924bf3c7a792111bf3efb656df1c8b2a0ddab5b6135ecb5a048b505
# O upstream roda como root. Como 65534, os volumes de /app/data precisam pertencer a esse uid; o
# celery beat precisa de `--schedule /tmp/...` (/app é do root) e o plugins-runner continua com
# `user: "0:0"` no stack, senão os plugins rodam sem usuário isolado.
USER 65534:65534
# O HOME de 65534 é /nonexistent; o hf-xet grava em $HOME ao baixar o modelo de embeddings.
ENV HOME=/tmp
