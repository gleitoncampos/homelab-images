FROM ghcr.io/druggeri/nut_exporter:3.3.0@sha256:9ae7f98b45ee1c55b093e762132e6f12de8eee9ac915dcd074a9c021d24e2a0f
# O upstream roda como root; o exporter só abre conexão TCP com o upsd e escuta em 9199.
USER 65534:65534
