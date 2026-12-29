# Layer: database

## Objetivo
Criar o banco de dados da aplicação: **MySQL HeatWave Always Free**, na subnet privada.

## Recursos criados
| Recurso | Nome | Propósito |
|---|---|---|
| `oci_mysql_mysql_db_system` | `mysql-app` | Shape `MySQL.Free`, 50 GB, **sem alta disponibilidade**; admin `dbadmin` |

## State
Remoto — key `database/<região>.tfstate`. Lê `global` (compartment), `network` (subnet privada) e `security` (senha do admin).

## Como a senha chega ao banco
1. A camada `security` gera a senha com `random_password` e a guarda no Vault, em base64.
2. Esta camada lê o segredo com `data "oci_secrets_secretbundle"` e decodifica (`base64decode`) dentro de um `sensitive(...)`.
3. A senha vai para `admin_password` do banco. Fica marcada como sensível no plan, mas, como qualquer valor usado por um recurso, **existe no state** — por isso o bucket de state é privado e versionado.

## Pontos de atenção
- O bloco tem o comentário "pontos de custo: não altere sem conferir": `shape_name`, tamanho e HA decidem se continua gratuito.
- O banco **não** tem IP público. Acesso administrativo: Bastion + túnel SSH ([problemas comuns](../troubleshooting.md#acessar-a-vm-e-o-banco-pelo-bastion)).
- O schema e o usuário da aplicação **não** são criados aqui: veja o passo 8 do [guia](../getting-started.md).
- Nenhuma política de backup está configurada no código ([limitações](../known-limitations.md)).

## Outputs
`db_system_id`, `db_private_ip` (usado pelo `appvm`), `db_port`, `db_mysql_version`.

Related: [security](security.md), [network](network.md), [appvm](appvm.md)
