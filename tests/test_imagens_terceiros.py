"""Imagens de terceiros: confere o formato, não o valor, porque o Renovate sobe a versão sozinho."""

import re
from pathlib import Path

import pytest
import yaml

RAIZ = Path(__file__).resolve().parent.parent


TERCEIROS = [
    "traefik",
    "portainer-ce",
    "portainer-agent",
    "pause",
    "prometheus",
    "node-exporter",
    "cadvisor",
    "grafana",
    "pve-exporter",
    "nut-exporter",
    "blackbox-exporter",
    "json-exporter",
    "alertmanager",
    "ntfy",
    "loki",
    "alloy",
    "securo-backend",
    "securo-frontend",
    "redis",
    "pgvector",
    "metube",
    "paperless-ngx",
    "postgres",
    "valkey",
    "gallery-server",
    "gallery-ml",
    "postgres-vectorchord",
    "sonarr",
    "radarr",
    "prowlarr",
    "lidarr",
    "bazarr",
    "qbittorrent",
    "sabnzbd",
    "jellyfin",
    "seerr",
    "byparr",
    "cleanuparr",
    "recyclarr",
    "gluetun",
    "navidrome",
    "tdarr",
    "tdarr-node",
]


@pytest.mark.parametrize("nome", TERCEIROS)
def test_terceiro_from_com_tag_e_digest_e_target(nome):
    diretorio = RAIZ / "images" / nome
    dados = yaml.safe_load((diretorio / "image.yaml").read_text())
    base = re.search(r"^FROM\s+(\S+)", (diretorio / "Dockerfile").read_text(), re.M)[1]
    esperado = rf"{re.escape(dados['upstream'])}:{re.escape(dados['tag'])}@sha256:[0-9a-f]{{64}}"

    assert re.fullmatch(esperado, base)
    assert re.search(rf'^target "{nome}" \{{', (RAIZ / "docker-bake.hcl").read_text(), re.M)
