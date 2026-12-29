# Layer: environment

## Objetivo
Recursos de ambiente que não pertencem à rede nem à aplicação em si. Hoje, apenas um bucket privado para artefatos.

## Recursos criados
| Recurso | Nome | Propósito |
|---|---|---|
| `oci_objectstorage_bucket` | `<prefix>-app-artifacts` | Bucket no compartment `cmp-app`, `access_type = NoPublicAccess` |

## State
Remoto — key `environment/<região>.tfstate`. Lê só o `global` (compartment).

## Observações
- O namespace do Object Storage vem de um *data source* (`oci_objectstorage_namespace`), então esta camada não depende de valor fixo para isso.
- Nenhuma outra camada deste repositório referencia o bucket ainda: ele existe como espaço privado para artefatos (por exemplo, binários ou *dumps*) e pode ser removido por quem não precisar.

## Outputs
`bucket_name`, `namespace`.

Related: [global](global.md), [arquitetura](../architecture.md)
