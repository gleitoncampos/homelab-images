#!/bin/bash
# Sobe o ssh-agent com socket fixo no home e entrega o processo ao `orca serve`.
# Env: HOME, FQDN_ORCA (obrigatória), DOCKER_HOST, ORCA_USER_DATA_PATH, CLAUDE_CODE_VERSION.
set -eu

: "${FQDN_ORCA:?FQDN_ORCA não definida}"

export SSH_AUTH_SOCK="$HOME/.ssh/agent.sock"
mkdir -p -m 700 "$HOME/.ssh"
# Socket órfão de um container anterior impede o bind.
rm -f "$SSH_AUTH_SOCK"
ssh-agent -a "$SSH_AUTH_SOCK" >/dev/null
# O provider do Terraform não passa pelo OpenSSH (AddKeysToAgent não dispara):
# a chave entra já no start. Sem chave, o agente fica.
if [ -f "$HOME/.ssh/id_ed25519" ]; then
  ssh-add "$HOME/.ssh/id_ed25519" </dev/null || echo "entrypoint: ssh-add falhou; agente sem chave" >&2
fi

orca-claude-code || echo "entrypoint: claude-code indisponível; Orca sobe sem ele" >&2

exec orca-ide serve --port 6768 --bind 0.0.0.0 --no-pairing --pairing-address "wss://${FQDN_ORCA}"
