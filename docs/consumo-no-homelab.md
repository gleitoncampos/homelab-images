# Como o homelab usa uma imagem da fábrica

O repositório [gleitoncampos/homelab](https://github.com/gleitoncampos/homelab) implanta as stacks
com Ansible. Ele aceita imagem da fábrica só com digest e assinatura conferida no deploy.

## Forma do ref

```
ghcr.io/gleitoncampos/<nome>:<tag>@sha256:<64 hex>
```

A tag é para leitura e para o Renovate. O que sobe é o digest. Ref sem digest, ou com variável
não resolvida (`${…}`, `{{ … }}`), reprova o deploy.

## Verificação no deploy

A task `IaC/ansible/tasks/verificar_imagens.yml` roda antes de cada deploy de stack, para cada
imagem:

| Imagem | Exigência |
|---|---|
| da fábrica | ref na forma acima e `cosign verify` com sucesso contra a identidade da cadeia |
| de terceiro | o ref sem digest está em `IaC/ansible/vars/imagens_pendentes_fabrica.yml` |

O cosign roda no próprio host, em container, com a identidade exata:

| Variável do inventário | Valor |
|---|---|
| `fabrica_identidade` | `https://github.com/gleitoncampos/homelab-images/.github/workflows/cadeia.yml@refs/heads/main` |
| `fabrica_emissor` | `https://token.actions.githubusercontent.com` |
| `fabrica_repositorio` | `gleitoncampos/homelab-images` |
| `fabrica_cosign_image` | imagem do cosign, presa ao digest |

Assinatura ausente, de outro workflow, de outra branch ou de outro repositório faz o cosign sair
com erro, e o play para antes de tocar a stack. É o `cosign verify` do README (identidade,
emissor e repositório), sem o `--certificate-github-workflow-ref` e sem o
`gh attestation verify`: as atestações não são conferidas no deploy.

O cosign roda sem credencial de registro: o consumo de imagem `privado` da fábrica não está
coberto.

Nas stacks que o Portainer implanta a partir do git, o compose é lido no commit exato e as
imagens dele são verificadas antes do deploy. Depois do deploy, o commit que o Portainer registra
é comparado com o verificado.

## Lista de pendências

`imagens_pendentes_fabrica.yml` é a lista de imagens de terceiro que o deploy ainda aceita sem
passar pela fábrica. A lista só deve diminuir. Ao migrar uma imagem para a fábrica:

1. publicar a imagem aqui ([adicionar-imagem.md](adicionar-imagem.md));
2. no homelab, num PR só: trocar o ref pelo ref da fábrica com digest e tirar a imagem da lista.
   O ref fica no compose da stack ou, para as ferramentas do host de GPU, em
   `IaC/ansible/inventories/prod/group_vars/gpu/10-defaults.yml` (verificado pelo
   `08-gpu-host.yml`).

O `make gates-imagens-fabrica` do homelab confere as duas pontas: toda imagem implantada é da
fábrica ou está na lista, e nenhum item da lista está sobrando.

## Atualização

O Renovate do homelab acompanha `ghcr.io/gleitoncampos/**`. Quando a tag móvel muda de digest
(publicação nova, patch do rescan), ele abre PR com o digest novo, com o rótulo `fabrica`, sem a
espera de dias e sem aprovação no dashboard: a imagem já passou pela cadeia. O PR sai na janela
semanal do Renovate do homelab (sábado de madrugada, horário de Brasília), não na hora.

O Renovate do homelab lê a tag móvel no GHCR, sem o índice de releases
([atualizacao.md](atualizacao.md#índice-de-releases)): não há espera contada da publicação na
fábrica.

O controle contra comprometimento de origem é o merge humano no homelab, para todo digest novo.
Na fábrica, versão nova de imagem de terceiro (menos o `hermes`) entra por merge automático e o
rescan republica sem PR; passam por revisão a versão de imagem própria, do fork e do `hermes`, e o
digest de base (menos o do `orca`).
