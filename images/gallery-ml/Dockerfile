FROM ghcr.io/open-noodle/gallery-ml:v6.0.1@sha256:2c64508966e549cc78083119ec529e6b4ea5eec86e24f61be8db81fa6fcde67c
# O upstream roda como root. Como 1000:1000, o cache de modelos (MACHINE_LEARNING_CACHE_FOLDER,
# /cache) precisa ser gravável por esse uid e gid.
USER 1000:1000
