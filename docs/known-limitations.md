# Limitações conhecidas

Este é um projeto de **aprendizado e portfólio**. Listar o que não está ideal é parte do trabalho: cada item abaixo foi observado no código e tem um caminho de correção.

## Segurança

| Item | Onde | Correção sugerida |
|---|---|---|
| A policy do CI é ampla: `manage all-resources in tenancy` | `core/foundation` | Restringir por compartment e por tipo de recurso. |
| O Bastion aceita sessões de `0.0.0.0/0` por padrão | `core/network` (`bastion_allowed_cidrs`) | Definir o(s) seu(s) CIDR(s) de administração. |
| O `nsg-private` tem regras para as portas `6443` e `10250` (Kubernetes), sem uso | `core/network` | Remover as regras `private_ingress_k8s`. |
| O `foundation` cria o usuário do CI com um e-mail de exemplo (`svc-github-actions@example.com`) | `core/foundation` | Usar `--service-user-email` no `configure.py`. |

## Operação

| Item | Detalhe |
|---|---|
| **Sem lock de state** | O backend S3-compatível está configurado sem trava. Dois `apply` simultâneos na mesma camada podem corromper o state. |
| **`apply-on-merge` não respeita a ordem de dependência** | As camadas alteradas num mesmo PR são aplicadas **em paralelo** (matriz do GitHub Actions). Se um PR mudar duas camadas dependentes (por exemplo `database` e `appvm`), uma pode ler outputs antigos da outra. Prefira um PR por camada, na ordem do [guia](getting-started.md). |
| **Sem política de backup do MySQL no código** e sem teste de restauração | Configurar a política de backup do MySQL na camada `database` e ensaiar uma restauração. |
| **IP público do NLB não é reservado** | Recriar o balanceador muda o IP; o registro DNS precisa ser atualizado. Um IP público reservado resolveria. |
| **`.terraform.lock.hcl` está no `.gitignore`** | As versões dos providers não ficam fixadas no repositório (só a faixa `~> 8.0`). Versionar o arquivo dá builds reproduzíveis. |
| **Bootstrap não alcança VMs existentes** | O `user_data` é ignorado no `lifecycle`; para mudar a VM em execução é preciso copiar os arquivos (por exemplo `app-deploy.sh`) ou recriá-la. |
| **`acme_staging` aparece duas vezes** no `templatefile` da VM | O valor `"false"` (o último) vence. É inofensivo, mas deve ser deixado uma vez só. Para testar HTTPS sem gastar o limite do Let's Encrypt, use `"true"` temporariamente. |
| **Sem formatação padronizada** | `tofu fmt -check` aponta `core/foundation`, `core/global` e `core/security` (espaços e tabs misturados). Rodar `tofu fmt -recursive layer` resolve. |

## Reuso

- Os valores do autor original estão **fixos** no código (namespace, bucket, domínio, imagem, chave SSH). O `scripts/configure.py` troca tudo num fork; a parametrização completa exigiria *backend partial configuration* e mudanças no CI.
- O schema `diagramcode` e o usuário `diagramcode_app` têm nomes fixos em `app-deploy.sh`.
- O banco e o usuário da aplicação são criados **à mão** uma vez (passo 8 do [guia](getting-started.md)); não estão no OpenTofu.

## Pontos a melhorar (ideias)

- Um workflow de validação (`tofu validate` e `fmt -check`) rodando em todo PR.
- Alarme de orçamento e de saúde (alertas do Prometheus/Grafana).
- Reservar o IP público e usar certificado/DNS gerenciado pela OCI.
- Separar ambientes (`dev` e `prod`) reaproveitando as camadas.

Related: [arquitetura](architecture.md), [primeiros passos](getting-started.md), [README](../README.md)
