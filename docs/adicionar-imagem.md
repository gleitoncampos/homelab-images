# Como adicionar uma imagem à fábrica

Cada imagem é um diretório em `images/<nome>/` mais um target com o mesmo nome no
`docker-bake.hcl`. O `<nome>` vira o repositório `ghcr.io/gleitoncampos/<nome>` e precisa casar com
`[a-z0-9-]+`.

```
images/<nome>/
  Dockerfile     # ausente só no fork (o Dockerfile vem do fork)
  image.yaml     # metadados lidos pela cadeia
  vex.json       # aceites de CVE (OpenVEX)
  .dockleignore  # opcional: regras do Dockle aceitas para esta imagem
```

## Três tipos de imagem

| Tipo | `upstream` | `contexto_git` | De onde vem o Dockerfile | Regra da `tag` |
|---|---|---|---|---|
| Terceiro endurecido | repositório da imagem de origem (ex.: `nousresearch/hermes-agent`) | `null` | `images/<nome>/Dockerfile`, com `FROM <upstream>:<tag>@sha256:…` | igual à tag do `FROM` final |
| Própria | `proprio` | `null` | `images/<nome>/Dockerfile` | precisa aparecer no Dockerfile (a versão que ele instala) |
| Fork com patch | `proprio` | `https://github.com/<fork>.git#<sha de 40>` | do fork, no SHA fixado | os 7 primeiros caracteres do SHA |

Exemplos no repositório: `hermes` (terceiro), `orca` (própria), `muse4ai` (fork).

Em todos os tipos, todo `FROM` externo precisa de digest (`@sha256:<64 hex>`). No fork, quem
fixa o digest é o bake (ver abaixo), porque o Dockerfile é de terceiro.

## Passo a passo

1. **Diretório e Dockerfile.** Crie `images/<nome>/`. Para terceiro e própria, escreva o
   Dockerfile com a base presa ao digest e um `USER` que não seja root no estágio final.
   Download dentro do build confere `sha256sum -c` (ver `images/orca/Dockerfile`).
2. **`image.yaml`.** Todos os campos são obrigatórios (`scripts/validar.py` confere):

   | Campo | Formato | Para que serve |
   |---|---|---|
   | `upstream` | texto, ou `proprio` | origem; o Renovate acompanha a tag quando não é `proprio` (precisa vir antes de `tag` no arquivo, ou o Renovate não lê a tag) |
   | `tag` | texto | versão publicada; vira a tag móvel `<tag>` e a imutável `<tag>-r<N>` |
   | `contexto_git` | `null` ou URL do fork com SHA | só para fork |
   | `visibilidade` | `publico` ou `privado` | `privado` faz a publicação parar se o pacote aceitar pull anônimo; o push da tag `-r<N>` já aconteceu nesse ponto, então crie o pacote privado no GHCR antes da primeira publicação |
   | `licenca` | texto | licença de cada componente e onde está o fonte de componente GPL |
   | `rootless` | `true`, ou `{motivo, mitigacao: [..]}` | exceção a rodar sem root, com motivo e lista de mitigações |
   | `teste` | mapa (abaixo) | smoke test da imagem final |

   O `teste` roda a imagem com `--read-only`, `--cap-drop ALL`, `no-new-privileges` e sem
   rede de pull (`--pull never`), e passa se o comando sair com 0 e a saída casar com a regex:

   | Campo | Formato |
   |---|---|
   | `comando` | lista de argumentos depois da imagem |
   | `entrypoint` | texto (`""` zera o entrypoint) ou `null` (mantém o da imagem) |
   | `saida` | regex procurada na saída (stdout e stderr juntos) |
   | `tmpfs` | lista de caminhos montados como tmpfs (o disco é só leitura) |

   Escolha um comando que carregue o binário principal sem precisar de rede nem de segredo
   (`--help`, versão).
3. **`vex.json`.** Comece com `statements` vazio, copiando o de outra imagem e trocando o
   `<nome>` no `@id`. Aceite de CVE: [gate-e-vex.md](gate-e-vex.md).
4. **Target no `docker-bake.hcl`.**

   ```hcl
   target "<nome>" {
     context   = "images/<nome>"
     platforms = ["linux/amd64"]
   }
   ```

   Para fork, o target aponta para o mesmo SHA do `contexto_git` e troca cada `FROM` do
   Dockerfile do fork pela mesma imagem presa ao digest:

   ```hcl
   target "<nome>" {
     context    = "https://github.com/<fork>.git#<sha de 40>"
     dockerfile = "docker/Dockerfile"   # caminho dentro do fork; padrão: Dockerfile
     platforms  = ["linux/amd64"]
     contexts = {
       "<imagem>:<tag>" = "docker-image://<imagem>:<tag>@sha256:<64 hex>"
     }
   }
   ```

   Nada confere automaticamente que o SHA do `context` é o mesmo do `contexto_git`: se divergirem,
   o lint confere um Dockerfile e o build usa outro.

   A chave de `contexts` é o nome exato que aparece no `FROM` do fork. O lint baixa o Dockerfile
   do fork no SHA do `image.yaml` e reprova `FROM` que não esteja em `contexts` nem tenha digest.
   No hadolint do Dockerfile do fork, só erro reprova; aviso fica no log.
5. **Dockle.** A cadeia reprova a partir de `WARN`. Regra que não se aplica vai no
   `.dockleignore` da imagem, com um comentário dizendo por quê (ver `images/hermes/.dockleignore`).
   Arquivo que o Dockle confunde com credencial vai em `DOCKLE_ACEITA_<nome>` no `Makefile`;
   chave de `ENV` que ele confunde com credencial, em `DOCKLE_CHAVE_<nome>`.
6. **Validar localmente.**

   ```sh
   make check                 # validar.py, pytest, hadolint e lint dos workflows
   make cadeia IMG=<nome>     # a cadeia inteira, sem publicar
   ```

   Pré-requisitos: as dependências de `requirements-dev.txt` (pyyaml, pytest) e o containerd image
   store ligado no Docker. Sem ele, o Copacetic não corrige imagem local: o patch falha com aviso,
   a imagem segue sem patch e o gate pode reprovar o que no CI passaria.
   Com docker rootless, passe `DOCKER_SOCK=$XDG_RUNTIME_DIR/docker.sock DOCKER_USER=0:0`.
7. **PR.** Como o PR mexe no `docker-bake.hcl`, ele roda a cadeia de **todas** as imagens, sem
   publicar. Depois do merge na `main`, o `publicar` reconstrói e republica todas (tag `-r<N>`
   nova e tag móvel movida em cada uma). Detalhe em [workflows.md](workflows.md).

## Renovate

- **Terceiro:** o `FROM` do Dockerfile e a `tag` do `image.yaml` são o mesmo pacote e saem no
  mesmo PR. Trocar só um dos dois quebra o `validar.py`. Versão nova entra por merge automático
  depois do CI verde, menos no `hermes`; digest novo da mesma tag passa por revisão.
- **Própria:** a versão fica no Dockerfile (URL e `sha256` do binário) e é atualizada à mão. O
  Renovate só cuida do digest da base.
- **Fork:** o Renovate atualiza as bases em `contexts`. O SHA do fork é trocado à mão, no
  `image.yaml` (`contexto_git` e `tag`) e no `context` do target, juntos.

Os testes em `tests/test_imagens_proprias.py` fixam versão e tag do `orca`, do `hermes` e do
`muse4ai`: troca de versão delas atualiza o teste no mesmo PR. Imagem de terceiro nova entra na
lista de `tests/test_imagens_terceiros.py`, que confere só o formato (`FROM` com a `tag` do
`image.yaml` e digest, target no bake), porque o Renovate sobe a versão sozinho.

Ciclo de atualização completo: [atualizacao.md](atualizacao.md).

## Imagem que precisa rodar como root

Declare a exceção no `image.yaml`:

```yaml
rootless:
  motivo: "s6-overlay exige PID 1 root e rebaixa os serviços"
  mitigacao: ["cap_drop: ALL + cap_add mínimo", "no-new-privileges"]
```

A mitigação é o que o consumidor aplica no deploy. Sem `motivo` e `mitigacao`, a cadeia reprova a
imagem que roda como root.
