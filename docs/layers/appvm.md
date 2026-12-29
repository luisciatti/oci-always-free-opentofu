# Layer: application/appvm

## Objetivo
Cria a máquina que roda a aplicação e tudo ao lado dela (proxy HTTPS, monitoramento), e dá a ela **só** a permissão de que precisa para ler dois segredos. É a camada com mais lógica de operação: o `user_data` (cloud-init) instala e configura a VM sozinha no primeiro boot.

## Recursos criados
| Recurso | Nome | Propósito |
|---|---|---|
| `oci_identity_dynamic_group` | `dg-app-vm` | Agrupa as instâncias do compartment `cmp-app` |
| `oci_identity_policy` | `policy-app-vm-secrets` | O grupo pode **ler `secret-bundles`** somente dos dois segredos da aplicação (JWT e senha do banco da aplicação) |
| `oci_core_instance` | `vm-app` | `VM.Standard.A1.Flex`, 1 OCPU, 6 GB, boot de 50 GB, Ubuntu 24.04, **subnet privada, sem IP público**, `nsg-private` |

## State
Remoto — key `application/appvm/<região>.tfstate`. Lê os states de `global`, `security`, `network` e `database`.

## O que o bootstrap faz (`bootstrap.sh.tftpl`)
No primeiro boot, o cloud-init:
1. Instala Docker e a OCI CLI (em um `venv`).
2. Grava `/etc/app/deploy.conf` com **só IDs e endereços** (host do banco, OCIDs dos segredos, imagem, domínio). Nenhum segredo.
3. Instala o `app-deploy.sh` e um **timer systemd** que o executa 2 min após o boot e depois a cada 5 min.
4. Copia os arquivos de monitoramento para `/opt/monitoring` (cada um chega compactado em base64 pelo `templatefile`) e sobe Prometheus + Grafana.
5. Faz o primeiro deploy.

## O deploy (`files/app-deploy.sh`)
1. **Trava** com `flock` (uma execução por vez).
2. Garante a rede Docker `web2` e o **Caddy** (HTTPS automático; escreve o `Caddyfile` a partir de `DOMAIN` e `ACME_STAGING`; responde `404` em `/actuator/*`).
3. `docker pull <imagem>:prod`. Se a imagem já está rodando, termina.
4. Se a versão já falhou antes (marcador em `/var/lib/app-deploy.failed`), ignora até sair outra.
5. Guarda a versão atual como `previous` (para rollback).
6. Lê os segredos pelo Vault com **instance principal** (com *retry*, porque a policy do IAM demora a propagar) e gera `/etc/app/app.env` com permissão restrita.
7. Sobe o container e espera `/actuator/health` por até 90 s.
8. Se falhar: marca a versão como ruim e **volta para a anterior**.

## Contrato da aplicação
Para a sua imagem funcionar aqui, ela precisa:

| Requisito | Detalhe |
|---|---|
| Tag e acesso | `<image-repo>:prod`, baixável **sem login** (o script não faz `docker login`) |
| Porta | escutar em `8080` |
| Saúde | `GET /actuator/health` responder 2xx |
| Métricas | `/actuator/prometheus` (o Prometheus coleta a cada 15 s) |
| Variáveis | `DB_URL` (`jdbc:mysql://<host>:3306/diagramcode`), `DB_USERNAME` (`diagramcode_app`), `DB_PASSWORD`, `JWT_SECRET` |

Os nomes do schema e do usuário do banco estão **fixos** em `app-deploy.sh`; para usar outros, edite o script.

## Monitoramento
Prometheus e Grafana rodam como containers na rede `web2`. Prometheus é privado; o Grafana sai pelo Caddy em `/grafana/` (ou por túnel SSH em `localhost:3000/grafana/`). A senha do `admin` do Grafana é **gerada na VM** em `/etc/app/monitoring.env`. Veja [files/monitoring/README.md](../../layer/application/appvm/files/monitoring/README.md).

## Decisões e por quês
- **Pull em vez de push:** o CI não precisa de SSH nem de credencial da VM; o pior caso de um CI comprometido não inclui entrar na máquina.
- **`ignore_changes` em `user_data` e `source_id`:** uma imagem Ubuntu mais nova ou uma edição no bootstrap não destroem a VM. O custo: o bootstrap só vale para VMs **novas**.
- **Policy por segredo:** `where any {target.secret.id = ..., target.secret.id = ...}` em vez de ler o compartment inteiro.

## Outputs
`instance_id`, `private_ip`, `vm_private_ip` (usado pelo `edge`), `dynamic_group_id`, `dynamic_group_name`, `policy_id`.

Related: [edge](edge.md), [database](database.md), [security](security.md), [arquitetura](../architecture.md), [problemas comuns](../troubleshooting.md)
