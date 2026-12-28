FROM binwiederhier/ntfy:v2.38.4@sha256:109bdc09ada118b9664f1c768b005501ba35a40d7989f26b51751ef5f16e542f
# O upstream roda como root. A porta 80 continua valendo (net.ipv4.ip_unprivileged_port_start=0 no
# Docker); server.yml e /var/lib/ntfy precisam pertencer ao uid 65534.
USER 65534:65534
