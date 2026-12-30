FROM ghcr.io/open-noodle/gallery-server:v6.0.1@sha256:4189c0e8c5f92250df5616d05fdb1f0fb1a9632e9b906e7be2e63ad02a1f9035
# O upstream roda como root. Como node (1000:1000), o que for montado em /data (UPLOAD_LOCATION)
# e em /cache precisa ser gravável por esse uid e gid.
USER 1000:1000
