# Arquitetura

Visão geral de como as peças se encaixam. A tabela de camadas e o diagrama de alto nível estão no [README](../README.md); aqui ficam o fluxo de tráfego, o ciclo de deploy, as dependências entre camadas e as decisões de segurança.

## Fluxo de uma requisição

```mermaid
sequenceDiagram
  participant U as Usuário
  participant N as NLB (subnet pública)
  participant C as Caddy (vm-app)
  participant A as App (container, :8080)
  participant D as MySQL HeatWave

  U->>N: HTTPS 443 (TCP)
  N->>C: repassa TCP sem terminar TLS
  Note over C: Caddy termina o TLS (Let's Encrypt)
  C->>A: reverse proxy para app:8080
  A->>D: JDBC na subnet privada
  D-->>A: dados
  A-->>C: resposta
  C-->>U: resposta HTTPS
```

- O **NLB** é de camada 4: repassa TCP em `80` e `443` e **não** termina TLS. Quem termina é o Caddy, que renova o certificado sozinho.
- O Caddy responde **404** para `/actuator/*` (o endpoint de métricas e saúde não fica público); o Prometheus fala com a aplicação direto, pela rede Docker `web2`.
- A VM e o banco ficam na **subnet privada**, sem IP público. A saída para a internet (pull de imagens, pacotes) passa pelo NAT Gateway; o acesso a serviços da OCI (como o Object Storage) usa o Service Gateway.

## Ciclo de deploy (pull, não push)

Não há SSH nem credencial de deploy no CI. A VM é quem busca a versão nova.

```mermaid
flowchart TD
  t["Timer systemd<br/>a cada 5 min"] --> pull["docker pull imagem:prod"]
  pull --> same{"Mesma imagem<br/>já em execução?"}
  same -->|"sim"| done["Nada a fazer"]
  same -->|"não"| failed{"Esta versão já<br/>falhou antes?"}
  failed -->|"sim"| skip["Ignora até sair outra"]
  failed -->|"não"| keep["Guarda a atual como previous"]
  keep --> secrets["Lê segredos no Vault<br/>(instance principal)"]
  secrets --> run["Sobe o container novo"]
  run --> health{"/actuator/health<br/>ok em até 90 s?"}
  health -->|"sim"| ok["Deploy concluído"]
  health -->|"não"| rb["Marca a versão como ruim<br/>e volta para previous"]
```

Detalhes do script: [layers/appvm.md](layers/appvm.md).

## Dependências entre camadas

Cada seta é um `terraform_remote_state`: a camada da ponta **lê os outputs** da camada de origem. Nenhuma camada lê o state de outra diretamente, só o que foi exportado.

```mermaid
flowchart LR
  F["core/foundation<br/>(state local)"] -.->|"cria o bucket de state"| G
  G["core/global"] --> S["core/security"]
  G --> N["core/network"]
  G --> E["environment"]
  G --> DB["database"]
  N --> DB
  S --> DB
  G --> V["application/appvm"]
  S --> V
  N --> V
  DB --> V
  G --> ED["application/edge"]
  N --> ED
  V --> ED
```

A ordem de `apply` na prática: `global`, depois `security` e `network`, depois `database`, `environment`, `appvm` e por fim `edge`.

## Decisões de segurança

| Decisão | Por quê |
|---|---|
| VM e banco **sem IP público** | Reduz a superfície de ataque; administração só pelo Bastion, com sessões que expiram (máx. 3 h). |
| Segredos **gerados** pelo OpenTofu (`random_password`) e guardados no Vault | Ninguém digita ou vê a senha; ela nunca vai para o Git nem para `.tfvars`. Os outputs expõem só o **ID** do segredo. |
| **Instance principal** com policy mínima | A VM lê **apenas** os dois segredos da aplicação (JWT e senha do banco da aplicação), não o Vault inteiro. |
| Chave KMS **por software** | Always Free; HSM é pago. |
| NSGs em vez de só security lists | Regras anexadas ao recurso (VM, NLB), não à subnet inteira. |
| `lifecycle.ignore_changes` em `user_data` e imagem da VM | Evita recriar a VM (e perder dados locais) por mudança de bootstrap ou por uma imagem Ubuntu mais nova. Em contrapartida, mudanças no bootstrap **não** chegam a uma VM existente. |

O que ainda não é ideal está em [known-limitations.md](known-limitations.md).

Related: [README](../README.md), [primeiros passos](getting-started.md), [camadas](layers/appvm.md)
