FROM ghcr.io/paperless-ngx/paperless-ngx:3.6.3@sha256:51992fd0d2b070a52c55b389025ee13d80991f05828f3c07b360e15d6a58b517
# O upstream traz só eng, deu, fra, ita e spa. O PAPERLESS_OCR_LANGUAGES instala idioma no boot,
# o que exige root: o português entra aqui, no build.
USER root
RUN apt-get update \
    && apt-get install -y --no-install-recommends tesseract-ocr-por=1:4.1.0-2 \
    && rm -rf /var/lib/apt/lists/*
# Modo rootless documentado pelo upstream (s6 sem root, `user: UID:GID`). Já como paperless
# (1000:1000) o init não faz chown: data, media, consume e export precisam pertencer a esse uid.
USER 1000:1000
