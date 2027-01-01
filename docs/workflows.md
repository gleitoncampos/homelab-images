# O que cada workflow faz e quando dispara

| Workflow | Dispara em | Faz |
|---|---|---|
| `pr.yml` | todo pull request | `make check` e a cadeia das imagens afetadas, sem publicar |
| `publicar.yml` | push na `main` que toca a cadeia; `workflow_dispatch` | cadeia das imagens afetadas com publicação, depois o relatório |
| `cadeia.yml` | só chamado (`workflow_call`) | a cadeia de uma imagem; publica se `publicar: true` |
| `rescan.yml` | diário às 09:00 UTC; `workflow_dispatch` | scan das imagens publicadas; republica a que o gate bloqueia; relatório |
| `relatorio.yml` | só chamado | monta e publica a página do relatório no GitHub Pages |

## Quais imagens entram

O `scripts/matriz.py` decide pelos arquivos alterados:

- arquivo em `images/<nome>/` → só essa imagem;
- arquivo em `scripts/`, ou `docker-bake.hcl`, `Makefile`, `requirements-ci.txt`,
  `.github/workflows/cadeia.yml` → todas;
- `workflow_dispatch` do `publicar` com `imagem` vazia, ou primeiro push de uma branch → todas;
- `workflow_dispatch` com `imagem` → só ela (o nome é validado contra `images/`).

No push, o filtro `paths` do `publicar` tem a mesma lista: mudança só em docs não publica nada.

## pr.yml

- `matriz`, `check` e `imagens` (a `cadeia.yml` com `publicar: false`, uma por imagem, sem
  `fail-fast`).
- `conclusion` agrega tudo num check só, para usar como check obrigatório.
- Permissão: só `contents: read`.

## publicar.yml

- Só publica a partir da `main`: o dispatch em outra branch não roda nenhum job.
- Permissões do job `imagens`: `packages: write` (GHCR), `id-token: write` (OIDC do cosign
  keyless e das atestações), `attestations: write`, `security-events: write` (SARIF).
- Concorrência: uma fila por imagem (`publicar-imagem-<nome>`), sem cancelar. Push e
  republicação do rescan da mesma imagem rodam um depois do outro, e a tag móvel fica com o último.
- O `relatorio` roda mesmo se alguma imagem falhou, para a página mostrar o que de fato está
  publicado.

## cadeia.yml

1. Libera disco do runner (`insightsengineering/disk-space-reclaimer`): o runner não comporta as
   imagens maiores sem isso.
2. Liga o containerd image store no Docker do runner, que o Copacetic exige para corrigir
   imagem não publicada.
3. `make cadeia IMG=<nome>`: lint, build, scan, patch, gate, rootless, smoke, Dockle, SBOM. Os
   mesmos alvos rodam na máquina local, que também precisa do containerd image store.
4. Só com `publicar: true` na `main`:
   1. push da tag imutável `<tag>-r<N>`, com `N` = número do run do `publicar`;
   2. para imagem `privado`, sonda de pull anônimo: se o GHCR aceitar, para (o pacote precisa ser
      tornado privado antes);
   3. `cosign sign` keyless no digest;
   4. atestação de provenance SLSA e do SBOM, gravadas no registro;
   5. tag móvel `<tag>` apontando para o mesmo digest, conferido depois da cópia;
   6. SARIF do scan na aba Security, categoria `imagem-<nome>`; sobe mesmo se um passo anterior
      falhou.
5. Em sucesso, `out/<nome>/estado.json`. Sempre, sucesso ou falha, o artefato `cadeia-<nome>`
   com o que houver em `out/<nome>/`. Sem `estado.json`, o relatório escaneia a imagem no
   registro.

A tag móvel só anda depois da assinatura e das atestações. Quem consome pela tag nunca pega
digest sem assinatura.

O job só roda neste repositório (`github.repository`): outro repositório que chame o
`cadeia.yml` não assina com esta identidade.

## rescan.yml

Para cada imagem com tag móvel publicada:

1. puxa a imagem e roda o mesmo Trivy do `Makefile`;
2. roda o gate com o `vex.json` atual;
3. se o gate bloqueia, dispara `publicar.yml` com `imagem=<nome>`.

Imagem não publicada é pulada. Erro de autenticação ou de rede numa imagem marca o job como
falho, sem parar as outras. No fim chama o `relatorio`, com os dados do dia.

## relatorio.yml

Junta o `estado.json` e o `resumo.json` dos artefatos do run. Imagem sem `estado.json` no run é
escaneada no registro. Gera a página com `scripts/relatorio.py` e, com `scripts/indice.py`, o índice de releases
em `renovate/<nome>.json` ([atualizacao.md](atualizacao.md)); publica os dois no GitHub Pages
(ambiente `github-pages`). Se faltar o estado de alguma imagem, a página sai sem ela e o job
falha depois do deploy.

## Rodar à mão

- Republicar uma imagem: `gh workflow run publicar.yml --ref main -f imagem=<nome>`.
- Republicar todas: `gh workflow run publicar.yml --ref main`.
- Rescan agora: `gh workflow run rescan.yml --ref main`.

Para publicar de novo, use um dispatch novo, não o "Re-run" do GitHub: o `N` da tag `-r<N>` é o
número do run, que o re-run mantém, e a tag imutável seria sobrescrita.
