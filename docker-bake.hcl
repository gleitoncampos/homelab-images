group "default" {
  targets = []
}

target "orca" {
  context   = "images/orca"
  platforms = ["linux/amd64"]
}

target "scf-agenda" {
  context   = "images/scf-agenda"
  platforms = ["linux/amd64"]
}

target "hermes" {
  context   = "images/hermes"
  platforms = ["linux/amd64"]
}

# Construída do fork: o mesmo SHA do contexto_git no image.yaml.
target "muse4ai" {
  context    = "https://github.com/gleitoncampos/muse4ai.git#dfcca61c49b54784ff64a0216cc5d014a2b21ae7"
  dockerfile = "docker/Dockerfile"
  platforms  = ["linux/amd64"]
  # O Dockerfile do fork usa só tag: cada FROM é trocado pelo mesmo nome preso ao digest.
  contexts = {
    "node:24-bookworm" = "docker-image://node:24-bookworm@sha256:94e2ee3f505eff24c7ce2b866a6df9285f9652c42c9beefd1070ec3effc13e1f"
    "ubuntu:24.04"     = "docker-image://ubuntu:24.04@sha256:541f4bc68ba6724c7bbf055e3f8e9fd1be134f690a5521a22e7904249ed82f09"
  }
}

# Construída do repositório de origem, no SHA do contexto_git no image.yaml (tag meridian-v1.101.0).
target "meridian" {
  context   = "https://github.com/rynfar/meridian.git#f2e23cc7470ea2ea6bee24aa0896bcc3411941f7"
  platforms = ["linux/amd64"]
  contexts = {
    "oven/bun:1"     = "docker-image://oven/bun:1@sha256:01967713f1169462f5d7a800801b3371a1061262bb44b9425a9049cee5d8eed8"
    "node:22-alpine" = "docker-image://node:22-alpine@sha256:83d923b3c7447fd998cbada9d918d67f64efc7375a104f4ce681f0e8cd496400"
  }
}

target "traefik" {
  context   = "images/traefik"
  platforms = ["linux/amd64"]
}

target "portainer-ce" {
  context   = "images/portainer-ce"
  platforms = ["linux/amd64"]
}

target "portainer-agent" {
  context   = "images/portainer-agent"
  platforms = ["linux/amd64"]
}

target "pause" {
  context   = "images/pause"
  platforms = ["linux/amd64"]
}

target "prometheus" {
  context   = "images/prometheus"
  platforms = ["linux/amd64"]
}

target "node-exporter" {
  context   = "images/node-exporter"
  platforms = ["linux/amd64"]
}

target "cadvisor" {
  context   = "images/cadvisor"
  platforms = ["linux/amd64"]
}

target "grafana" {
  context   = "images/grafana"
  platforms = ["linux/amd64"]
}

target "pve-exporter" {
  context   = "images/pve-exporter"
  platforms = ["linux/amd64"]
}

target "nut-exporter" {
  context   = "images/nut-exporter"
  platforms = ["linux/amd64"]
}

target "blackbox-exporter" {
  context   = "images/blackbox-exporter"
  platforms = ["linux/amd64"]
}

target "json-exporter" {
  context   = "images/json-exporter"
  platforms = ["linux/amd64"]
}

target "alertmanager" {
  context   = "images/alertmanager"
  platforms = ["linux/amd64"]
}

target "ntfy" {
  context   = "images/ntfy"
  platforms = ["linux/amd64"]
}

target "loki" {
  context   = "images/loki"
  platforms = ["linux/amd64"]
}

target "alloy" {
  context   = "images/alloy"
  platforms = ["linux/amd64"]
}

target "redis" {
  context   = "images/redis"
  platforms = ["linux/amd64"]
}

target "pgvector" {
  context   = "images/pgvector"
  platforms = ["linux/amd64"]
}

target "securo-backend" {
  context   = "images/securo-backend"
  platforms = ["linux/amd64"]
}

target "securo-frontend" {
  context   = "images/securo-frontend"
  platforms = ["linux/amd64"]
}

target "metube" {
  context   = "images/metube"
  platforms = ["linux/amd64"]
}

target "paperless-ngx" {
  context   = "images/paperless-ngx"
  platforms = ["linux/amd64"]
}

target "postgres" {
  context   = "images/postgres"
  platforms = ["linux/amd64"]
}

target "valkey" {
  context   = "images/valkey"
  platforms = ["linux/amd64"]
}

target "gallery-server" {
  context   = "images/gallery-server"
  platforms = ["linux/amd64"]
}

target "gallery-ml" {
  context   = "images/gallery-ml"
  platforms = ["linux/amd64"]
}

target "postgres-vectorchord" {
  context   = "images/postgres-vectorchord"
  platforms = ["linux/amd64"]
}

target "sonarr" {
  context   = "images/sonarr"
  platforms = ["linux/amd64"]
}

target "radarr" {
  context   = "images/radarr"
  platforms = ["linux/amd64"]
}

target "prowlarr" {
  context   = "images/prowlarr"
  platforms = ["linux/amd64"]
}

target "lidarr" {
  context   = "images/lidarr"
  platforms = ["linux/amd64"]
}

target "bazarr" {
  context   = "images/bazarr"
  platforms = ["linux/amd64"]
}

target "qbittorrent" {
  context   = "images/qbittorrent"
  platforms = ["linux/amd64"]
}

target "sabnzbd" {
  context   = "images/sabnzbd"
  platforms = ["linux/amd64"]
}

target "jellyfin" {
  context   = "images/jellyfin"
  platforms = ["linux/amd64"]
}

target "seerr" {
  context   = "images/seerr"
  platforms = ["linux/amd64"]
}

target "byparr" {
  context   = "images/byparr"
  platforms = ["linux/amd64"]
}

target "cleanuparr" {
  context   = "images/cleanuparr"
  platforms = ["linux/amd64"]
}

target "recyclarr" {
  context   = "images/recyclarr"
  platforms = ["linux/amd64"]
}

target "gluetun" {
  context   = "images/gluetun"
  platforms = ["linux/amd64"]
}

target "navidrome" {
  context   = "images/navidrome"
  platforms = ["linux/amd64"]
}

target "docker-socket-proxy" {
  context   = "images/docker-socket-proxy"
  platforms = ["linux/amd64"]
}

target "tinyproxy" {
  context   = "images/tinyproxy"
  platforms = ["linux/amd64"]
}

target "openbot" {
  context   = "images/openbot"
  platforms = ["linux/amd64"]
}
