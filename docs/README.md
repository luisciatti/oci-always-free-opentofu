# Documentação

| Documento | Para quê |
|---|---|
| [Primeiros passos](getting-started.md) | Subir o seu próprio ambiente, passo a passo |
| [Arquitetura](architecture.md) | Fluxo de tráfego, ciclo de deploy, dependências entre camadas, decisões de segurança |
| [Problemas comuns](troubleshooting.md) | Bastion, backend de state, deploy, ambiente local |
| [Limitações conhecidas](known-limitations.md) | O que não está ideal e como corrigir |

## Páginas por camada

Na ordem de aplicação. Cada página explica o que a camada cria, onde fica o state e por que as decisões foram tomadas.

| # | Camada | Página |
|---|---|---|
| 0 | `core/foundation` | [foundation](layers/foundation.md) |
| 1 | `core/global` | [global](layers/global.md) |
| 2 | `core/security` | [security](layers/security.md) |
| 3 | `core/network` | [network](layers/network.md) |
| 4 | `database` | [database](layers/database.md) |
| 5 | `environment` | [environment](layers/environment.md) |
| 6 | `application/appvm` | [appvm](layers/appvm.md) |
| 7 | `application/edge` | [edge](layers/edge.md) |

> As páginas de `foundation`, `global`, `security` e `network` foram escritas durante a construção e mostram os valores do projeto original (por exemplo, o nome do bucket). Num fork, o `scripts/configure.py` troca esses valores também aqui.

Voltar ao [README](../README.md).
