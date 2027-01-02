# homelab-images

[![publicar](https://github.com/gleitoncampos/homelab-images/actions/workflows/publicar.yml/badge.svg)](https://github.com/gleitoncampos/homelab-images/actions/workflows/publicar.yml)

Fábrica de imagens de container endurecidas de um homelab: cada imagem é construída, corrigida,
verificada, assinada e publicada em `ghcr.io/gleitoncampos/<nome>` por uma pipeline do GitHub.

> Imagens em `images/`, uma por diretório, todas públicas: próprias (`orca`, `scf-agenda`,
> `sonarr`, `radarr`, `lidarr`), fork com patch (`muse4ai`), build do repositório de origem
> (`meridian`) e as demais de terceiro endurecidas
> (`hermes` e as das stacks do homelab).

## Documentação

| Pergunta | Documento |
|---|---|
| Como coloco uma imagem nova na fábrica? | [docs/adicionar-imagem.md](docs/adicionar-imagem.md) |
| Por que a cadeia reprovou e como aceito uma CVE? | [docs/gate-e-vex.md](docs/gate-e-vex.md) |
| O que cada workflow faz e quando dispara? | [docs/workflows.md](docs/workflows.md) |
| Como uma imagem publicada é atualizada? | [docs/atualizacao.md](docs/atualizacao.md) |
| Como o homelab usa uma imagem da fábrica? | [docs/consumo-no-homelab.md](docs/consumo-no-homelab.md) |

## Cadeia

1. Lint do Dockerfile (hadolint).
2. Build (buildx/bake).
3. Scan (Trivy).
4. Patch dos pacotes do sistema operacional (Copacetic).
5. Novo scan e gate de vulnerabilidade.
6. Verificação da imagem final (Dockle).
7. SBOM (Syft) e provenance SLSA.
8. Publicação no GHCR, assinatura cosign keyless e atestações.
9. SARIF na aba Security e dados do relatório.

Em PR, a cadeia vai até o passo 6, gera o SBOM e não publica: provenance, publicação, assinatura,
atestações e SARIF ficam para a `main`.

O gate bloqueia CVE CRITICAL ou HIGH de pacote do sistema operacional com correção que sobra
depois do patch, e toda imagem roda sem root salvo exceção declarada. Regras completas em
[docs/gate-e-vex.md](docs/gate-e-vex.md).

## Como ler o relatório

O [relatório](https://gleitoncampos.github.io/homelab-images/) é uma página no GitHub Pages deste
repositório, com uma linha por imagem:

| Informação | O que significa |
|---|---|
| Upstream e tag | De onde a imagem vem e qual versão está publicada |
| Digest | Identificador imutável; é por ele que a imagem deve ser consumida |
| CVEs por severidade | Contagem do último scan |
| Rootless | "sim", ou a exceção com o motivo |
| Data do último scan | Quando o estado foi conferido |
| Exceções vigentes | Aceites do `vex.json` e até quando valem |
| Aguardando upstream | CVE de aplicação cuja correção depende de versão nova do upstream |
| Publicada | Se a imagem já está no registro |

## Como verificar a assinatura

Troque `<nome>`, `<tag>` e `<digest>` pelos valores do relatório:

```sh
cosign verify \
  --certificate-identity=https://github.com/gleitoncampos/homelab-images/.github/workflows/cadeia.yml@refs/heads/main \
  --certificate-oidc-issuer=https://token.actions.githubusercontent.com \
  --certificate-github-workflow-repository=gleitoncampos/homelab-images \
  --certificate-github-workflow-ref=refs/heads/main \
  ghcr.io/gleitoncampos/<nome>:<tag>@<digest>
gh attestation verify oci://ghcr.io/gleitoncampos/<nome>@<digest> --repo gleitoncampos/homelab-images
```

A identidade é exata: só passa o que foi assinado pelo workflow `cadeia.yml` na branch `main`,
disparado por este repositório. O `cadeia.yml` é reutilizável, e a identidade sozinha também
casaria com outro repositório que o chamasse.

## Desenvolvimento

Com [uv](https://docs.astral.sh/uv/):

```sh
uv run --with-requirements requirements-dev.txt python -m pytest -q
uv run --with-requirements requirements-dev.txt python scripts/validar.py
```

## Licença

[MIT](LICENSE) para o código deste repositório. Cada imagem mantém a licença do seu upstream,
declarada no `image.yaml`. O fonte de
componentes GPL fica indicado no `licenca` do `image.yaml` de cada imagem.
