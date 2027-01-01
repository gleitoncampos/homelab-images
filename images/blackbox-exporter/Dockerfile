FROM quay.io/prometheus/blackbox-exporter:v0.29.1@sha256:66eae352a79e6f677aeddd8c25a9bdb017586dc5fbd230f22329213d891f94bd
# O upstream roda como root. O ICMP usa o socket sem privilégio (net.ipv4.ping_group_range, que o
# Docker abre em todo container com rede própria).
USER 65534:65534
