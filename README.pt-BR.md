# oci-always-free-opentofu

> **Infraestrutura como código** (OpenTofu) em camadas e guiada por CI para uma stack web completa no **Always Free da Oracle Cloud Infrastructure**: rede privada, MySQL gerenciado, segredos no Vault, borda HTTPS, deploy por *pull* com rollback automático e monitoramento com Prometheus + Grafana.

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![OpenTofu](https://img.shields.io/badge/OpenTofu-%E2%89%A5%201.11-5c4ee5)
![OCI](https://img.shields.io/badge/Oracle%20Cloud-Always%20Free-f80000)
![CI](https://img.shields.io/badge/CI-GitHub%20Actions-2088ff)

[English](README.md) · **Português**

Esta é a infraestrutura de uma aplicação full-stack real (backend Spring Boot e frontend web) que rodou em produção numa conta OCI de **custo zero**. Nasceu como projeto de faculdade (nota máxima) e foi feita para ser lida: cada camada tem uma página explicando **o que** cria e **por quê**, incluindo os erros que apareceram no caminho.

- **Código da aplicação:** [luisciatti/web2_fullstack](https://github.com/luisciatti/web2_fullstack)
- **Demonstração:** <https://diagramcode.online> (Always Free, sem garantia de disponibilidade)

## O que você encontra

| | |
|---|---|
| **Privado por padrão** | A VM da aplicação e o banco **não têm IP público**. O único acesso é o balanceador HTTPS (usuários) e o Bastion da OCI (administração). |
| **Sem segredos no código** | Senhas e o segredo do JWT são gerados pelo OpenTofu, guardados no Vault da OCI e lidos em tempo de execução pela VM via **instance principal**, limitada a dois segredos. |
| **State em camadas** | Oito camadas independentes, cada uma com seu state remoto; uma camada só enxerga o que a outra exporta explicitamente. |
| **Entrega por PR** | O pull request comenta o `tofu plan` de cada camada alterada; o merge aplica. |
| **Deploy que se recupera** | A VM busca a imagem `prod` a cada 5 minutos, checa a saúde e faz **rollback** (lembrando a versão ruim) se falhar. |
| **Observabilidade** | Prometheus + Grafana com dashboard da API já provisionado, atrás de HTTPS. |

## Arquitetura

```mermaid
flowchart TB
  user(["Usuários"]) -->|"HTTPS 443"| nlb
  admin(["Admin"]) -.->|"SSH com port forwarding"| bastion

  subgraph oci["Região OCI - compartment cmp-app"]
    subgraph vcn["VCN 10.0.0.0/16"]
      subgraph pub["Subnet pública 10.0.1.0/24"]
        nlb["Network Load Balancer<br/>TCP 80 e 443"]
      end
      subgraph prv["Subnet privada 10.0.2.0/24 - sem IP público"]
        vm["vm-app (Ampere A1)<br/>Caddy, container da app,<br/>Prometheus, Grafana"]
        db[("MySQL HeatWave Free")]
      end
      bastion["Serviço Bastion"]
    end
    vault["Vault + chave KMS<br/>senhas do banco, segredo JWT"]
    state[("Object Storage<br/>bucket de tfstate")]
  end

  nlb --> vm
  vm --> db
  vm -.->|"instance principal, lê 2 segredos"| vault
  bastion -.-> vm
  registry[("Registro de containers<br/>imagem com tag prod")] -.->|"baixada a cada 5 min"| vm
  ci["GitHub Actions<br/>OpenTofu"] -->|"plan e apply"| oci
  ci -->|"state remoto"| state
```

Mais detalhes (fluxo de tráfego, ciclo de deploy, dependências entre camadas): [docs/architecture.md](docs/architecture.md).

## Camadas

Aplique nesta ordem. Cada camada guarda seu state no bucket criado pelo `foundation`.

| # | Camada | Cria | Doc |
|---|---|---|---|
| 0 | `core/foundation` | Bucket de state (com versionamento), grupo, usuário de serviço e policy do CI. **Aplicada à mão, state local.** | [foundation](docs/layers/foundation.md) |
| 1 | `core/global` | Compartment `cmp-app` | [global](docs/layers/global.md) |
| 2 | `core/security` | Vault, chave KMS por software, segredos gerados (admin do banco, app, JWT) | [security](docs/layers/security.md) |
| 3 | `core/network` | VCN, subnets pública e privada, gateways, tabelas de rota, security lists, dois NSGs, Bastion | [network](docs/layers/network.md) |
| 4 | `database` | MySQL HeatWave **Free** (50 GB) na subnet privada | [database](docs/layers/database.md) |
| 5 | `environment` | Bucket privado para artefatos da aplicação | [environment](docs/layers/environment.md) |
| 6 | `application/appvm` | Dynamic group + policy, a VM e o bootstrap via cloud-init (Docker, Caddy, timer de deploy, monitoramento) | [appvm](docs/layers/appvm.md) |
| 7 | `application/edge` | Network Load Balancer (80/443) à frente da VM | [edge](docs/layers/edge.md) |

## Consumo do Always Free

Tudo cabe nos limites Always Free (confira os limites atuais na [página da Oracle](https://docs.oracle.com/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm); eles mudam):

| Recurso | Uso aqui | Limite Always Free |
|---|---|---|
| Compute Ampere A1 | 1 OCPU, 6 GB de RAM | até 4 OCPUs e 24 GB no total |
| Boot volume | 50 GB | 200 GB de block storage no total |
| MySQL HeatWave | `MySQL.Free`, 50 GB, sem HA | 1 sistema gratuito |
| Network Load Balancer | 1 | 1 |
| Vault | vault padrão, chave **por software** (chave HSM é paga) | segredos e versões de chave gratuitos, com limite |
| Object Storage | buckets de state e de artefatos | 20 GB |

## CI/CD

```mermaid
flowchart LR
  pr["Pull request<br/>em layer/**"] --> detect["Detecta as<br/>camadas alteradas"]
  detect --> plan["tofu validate + plan<br/>por camada"]
  plan --> comment["Plan comentado<br/>no PR"]
  comment --> merge["Revisão e merge"]
  merge --> apply["tofu apply por<br/>camada alterada"]
  manual["Execução manual:<br/>Deploy Core"] --> one["plan ou apply<br/>de uma camada"]
```

- `pr-plan.yml`: faz o plan só das camadas que o PR tocou e comenta o resultado.
- `apply-on-merge.yml`: aplica as mesmas camadas na `main`. **Fazer merge de uma mudança em `layer/` altera infraestrutura de verdade.**
- `deploy-core.yml`: plan ou apply manual de uma camada (usado no primeiro bootstrap).
- O `foundation` fica de fora do CI de propósito (ovo e galinha: ele cria o backend de state e o usuário do CI).

## Use no seu projeto

Este repositório vem com os valores do autor original (namespace do Object Storage, domínio, imagem, chave SSH). O `scripts/configure.py` troca tudo pelos seus, num fork novo:

```bash
python3 scripts/configure.py --dry-run \
  --namespace <seu-namespace-do-os> --prefix <nome-curto> \
  --domain app.exemplo.com --image-repo ghcr.io/<voce>/<seu-backend> \
  --ssh-key-file ~/.ssh/id_ed25519.pub
```

Depois siga o passo a passo: **[docs/getting-started.md](docs/getting-started.md)** (a maior parte da espera é o provisionamento da OCI e a propagação do DNS).

**Traga a sua aplicação.** A VM executa `<image-repo>:prod` e espera um container que escute na `8080`, exponha `/actuator/health` e `/actuator/prometheus` e leia `DB_URL`, `DB_USERNAME`, `DB_PASSWORD` e `JWT_SECRET` do ambiente. A imagem precisa poder ser baixada sem credenciais. Detalhes em [docs/layers/appvm.md](docs/layers/appvm.md).

## Estrutura do repositório

```text
.
├── layer/                  Código OpenTofu, uma pasta por camada (tabela acima)
│   └── application/appvm/  VM, cloud-init, script de deploy, arquivos do monitoramento
├── docs/                   Arquitetura, primeiros passos, páginas por camada, problemas comuns
├── scripts/configure.py    Personaliza um fork (namespace, domínio, imagem, chave SSH, região)
├── examples/env.example    Modelo do arquivo local de credenciais (layer/.env)
└── .github/workflows/      Plan no PR, apply no merge, deploy manual
```

## Limitações conhecidas

Registradas de propósito: é um projeto de aprendizado e portfólio, não uma plataforma endurecida. As principais:

- A policy do CI é ampla (`manage all-resources in tenancy`) e a lista do Bastion aceita `0.0.0.0/0` por padrão.
- Sem *lock* de state no backend compatível com S3: não rode dois applies na mesma camada ao mesmo tempo.
- Nenhuma política de backup do MySQL está configurada no código e nenhuma restauração foi testada.
- O IP público do balanceador não é reservado; recriá-lo exige atualizar o DNS.

Lista completa, com o raciocínio e as correções: [docs/known-limitations.md](docs/known-limitations.md).

## Licença

[MIT](LICENSE). Sem vínculo com a Oracle. Recursos de nuvem podem gerar custo se você sair dos limites Always Free; confira os limites do seu tenancy antes de aplicar.
