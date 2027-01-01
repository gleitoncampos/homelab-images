# Como uma imagem publicada é atualizada

Toda publicação gera uma tag imutável nova (`<tag>-r<N>`, com `N` = número do run) e move a tag
móvel (`<tag>`) para o digest novo. Tags antigas continuam no registro. O "Re-run" de um run
mantém o `N` e sobrescreve a tag: para publicar de novo, dispare um run novo.

Há três caminhos até uma publicação nova.

## 1. Renovate: mudança de origem

| O que muda | Onde | Como entra |
|---|---|---|
| Digest da base (mesma tag) | `FROM` em `images/**/Dockerfile` | merge automático depois do CI verde só no `orca`; nas demais, PR com revisão (tag repuxada pelo upstream não entra sem revisão) |
| Versão nova de imagem de terceiro | `FROM` e `tag` do `image.yaml`, no mesmo PR | merge automático depois do CI verde, sem espera: a espera fica com quem consome o índice de releases (abaixo) |
| Versão nova da base de imagem própria e do `hermes` | `FROM` em `images/**/Dockerfile` (no `hermes`, com a `tag` do `image.yaml` no mesmo PR) | espera 3 dias desde a publicação upstream e precisa de revisão (o `hermes` porque a licença cita o build do FFmpeg da base) |
| Base de fork | `contexts` no `docker-bake.hcl` (chave e valor juntos) | PR com revisão, inclusive só de digest; versão nova espera 3 dias |
| Ferramentas da cadeia | imagens `*_IMAGE` e `COPA_VERSAO` no `Makefile` | PR com revisão; no PR do Copacetic, atualizar `COPA_SHA256` à mão, ou o `patch` falha no `sha256sum` |
| Actions | `uses:` dos workflows, presas por digest | PR com revisão |

GHCR e Quay não informam data de publicação: para essas origens a espera de 3 dias não se aplica.

O merge na `main` dispara o `publicar` para as imagens afetadas (mudança no `Makefile` ou no
`docker-bake.hcl` reconstrói todas).

Os testes em `tests/test_imagens_proprias.py` fixam versão e tag do `orca`, do `hermes` e do
`muse4ai`: PR de versão nova delas só passa no `make check` com o teste atualizado no mesmo PR.
Nas de terceiro, `tests/test_imagens_terceiros.py` confere só o formato.

## Índice de releases

A cada relatório, o Pages publica
`https://gleitoncampos.github.io/homelab-images/renovate/<nome>.json` para cada imagem publicada,
no formato do `customDatasource` do Renovate: versão (a `tag`), digest e `releaseTimestamp`. O
`releaseTimestamp` é a primeira vez que a versão apareceu no índice; republicar a mesma versão
troca o digest e mantém a data. Com ele, o consumidor pode esperar dias contados da publicação na
fábrica, já que a versão nova de terceiro entra aqui sem espera.

Fica fora do Renovate e é atualizado à mão:

- versão de imagem própria (URL e `sha256` do binário no Dockerfile, e a `tag` no `image.yaml`);
- pacotes fixados dentro dos Dockerfiles (no `orca`: `@openai/codex`, `CLAUDE_CODE_VERSION`,
  Terraform, `docker-ce-cli`);
- o par `orca`/`hermes`: o `hermes` baixa o mesmo tarball do Orca (URL e `sha256`) para cliente e
  servidor andarem na mesma versão, então os dois sobem juntos;
- SHA do fork (`contexto_git` e `tag` no `image.yaml`, `context` no target do bake, os três
  juntos).

## 2. Rescan diário: correção nova sem mudança de origem

Todo dia às 09:00 UTC o `rescan` escaneia a tag móvel de cada imagem com o banco de CVE do dia.
Se aparecer CVE que bloqueia ([gate-e-vex.md](gate-e-vex.md)), ele dispara o `publicar` da
imagem.

A republicação usa a mesma base presa ao digest. O que muda é o patch: o Copacetic aplica a
versão corrigida dos pacotes do SO que já existir no dia, e pacotes instalados pelo Dockerfile
sem versão fixa vêm na versão atual.

Se a CVE ainda não tiver patch aplicável, a republicação falha no gate, o `publicar` fica
vermelho e a tag móvel continua no digest anterior. Saída: base nova, versão de pacote, ou aceite
por VEX.

Aceite vencido entra pelo mesmo caminho: a CVE volta a ser classificada no rescan seguinte e
bloqueia se cair na regra do gate.

## 3. Manual

`gh workflow run publicar.yml --ref main -f imagem=<nome>` refaz a cadeia e publica, mesmo sem
mudança. Serve para aplicar patch novo antes do rescan ou para refazer uma publicação que falhou
por motivo externo.

## Do lado de quem consome

Quem fixa a imagem por digest não recebe a atualização sozinho: o digest novo chega como PR do
Renovate do consumidor, que lê a tag móvel. No homelab, isso está em
[consumo-no-homelab.md](consumo-no-homelab.md).
