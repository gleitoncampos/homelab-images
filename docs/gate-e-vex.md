# Por que a cadeia reprovou a imagem e como aceitar uma CVE

## Onde parou

A cadeia é `make cadeia IMG=<nome>`, com estes passos em ordem. Os arquivos de cada passo ficam
em `out/<nome>/`, que o CI sobe como artefato `cadeia-<nome>` mesmo quando falha.

| Passo | Reprova quando | O que fazer |
|---|---|---|
| `lint` | hadolint acusa o Dockerfile; no fork, `FROM` sem digest nos `contexts` | corrigir o Dockerfile ou o target do bake |
| `build` | o build quebra | — |
| `scan` | o Trivy não roda | — |
| `patch` | o download ou o `sha256` do Copacetic falha; falha do `copa patch` em si não reprova: a imagem segue sem patch e o gate decide | conferir `COPA_VERSAO` e `COPA_SHA256` no `Makefile` |
| `gate` | sobra CVE que bloqueia (abaixo) | atualizar a base ou o pacote, ou aceitar por VEX |
| `rootless` | o `USER` da imagem é root sem exceção no `image.yaml` | `USER` sem privilégio, ou a exceção ([adicionar-imagem.md](adicionar-imagem.md)) |
| `smoke` | o `teste` sai com código diferente de 0 ou a saída não casa | ajustar a imagem ou o `teste` |
| `dockle` | qualquer achado `WARN` ou acima | corrigir, ou aceitar no `.dockleignore` com o motivo; falso positivo de credencial em `DOCKLE_ACEITA_<nome>` ou `DOCKLE_CHAVE_<nome>` no `Makefile` |
| `sbom` | o SBOM passa de 16 MiB (limite do `actions/attest`) | — |

## A regra do gate

O `scripts/gate.py` lê o scan da imagem **depois do patch** (`out/<nome>/trivy-pos.json`) e
classifica cada CVE uma vez por pacote e versão:

| Situação | Classe no resumo | Bloqueia? |
|---|---|---|
| CVE aceita por statement vigente no `vex.json` | `aceitas_vex` | não |
| CRITICAL ou HIGH sem versão corrigida | `sem_correcao` | não |
| CRITICAL ou HIGH de pacote do sistema operacional, com versão corrigida | `bloqueios` | **sim** |
| CRITICAL ou HIGH de pacote de aplicação (npm, pip, Go…), com versão corrigida | `aguardando_upstream` | não |
| MEDIUM, LOW, UNKNOWN | só entra na `contagem` | não |

O motivo: correção de pacote do SO o Copacetic consegue aplicar; se ela sobrou, alguma coisa
impediu o patch. Correção de pacote de aplicação depende de versão nova do upstream, e fica à
vista no relatório.

Cada bloqueio sai no log como:

```
BLOQUEIO CVE-AAAA-NNNN <pacote> <versão instalada> -> <versão corrigida>
```

O resumo completo fica em `out/<nome>/resumo.json`.

## Antes de aceitar

Aceite é para CVE que não se aplica a esta imagem. Correção existente se resolve antes:

1. Base nova: o Renovate abre o PR do digest; dá para antecipar trocando o digest à mão.
2. Pacote instalado no Dockerfile: subir a versão.
3. Republicar: o patch é refeito a cada build (`workflow_dispatch` do `publicar`).

## Como aceitar uma CVE

Acrescente um statement ao `vex.json` da imagem:

```json
{
  "vulnerability": {"name": "CVE-2026-12345"},
  "status": "not_affected",
  "justification": "vulnerable_code_not_in_execute_path",
  "impact_statement": "A função vulnerável só roda no modo servidor, que esta imagem não usa.",
  "validade": "2027-03-31"
}
```

O gate lê só três campos:

| Campo | Regra |
|---|---|
| `vulnerability.name` | o ID como o Trivy mostra; o aceite vale para esse ID em qualquer pacote da imagem |
| `status` | só `not_affected` ou `false_positive` aceitam; qualquer outro status não muda nada |
| `validade` | `AAAA-MM-DD`, obrigatória em todo statement; vale até esse dia, inclusive |

`justification` e `impact_statement` seguem o OpenVEX e são para quem lê. Escreva o motivo de um
jeito que outra pessoa consiga conferir.

Quando a `validade` passa, a CVE volta a ser classificada pela tabela acima, e bloqueia se cair
na regra do gate. Nesse caso o rescan diário pega e tenta republicar
([atualizacao.md](atualizacao.md)); se nada mudou, a republicação falha no gate e a versão
publicada continua a anterior. Renove o aceite ou resolva a CVE.

Statement de CVE que não aparece mais no scan gera um aviso no resumo (`VEX cita … ausente do
scan`): é hora de removê-lo.

Para conferir o efeito de uma data sem esperar, rode o gate com outra data de hoje. O alvo `gate`
lê a imagem `homelab-images/<nome>:patched`, que precisa existir (uma `make cadeia IMG=<nome>`
antes, ou `build`, `scan` e `patch`):

```sh
make gate IMG=<nome> HOJE=2027-04-01
```
