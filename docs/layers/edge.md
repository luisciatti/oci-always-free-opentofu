# Layer: application/edge

## Objetivo
Expor a aplicação à internet por um **Network Load Balancer** público, sem dar IP público à VM.

## Recursos criados
| Recurso | Nome | Propósito |
|---|---|---|
| `oci_network_load_balancer_network_load_balancer` | `nlb-main` | Na subnet **pública**, com o `nsg-public` |
| `oci_network_load_balancer_backend_set` | `bs-http`, `bs-https` | Um por porta (`for_each`), política `FIVE_TUPLE`, *health check* TCP |
| `oci_network_load_balancer_backend` | — | Aponta para o IP privado da `vm-app`, portas 80 e 443 |
| `oci_network_load_balancer_listener` | `ls-http`, `ls-https` | Escuta TCP em 80 e 443 |

## State
Remoto — key `application/edge/<região>.tfstate`. Lê `global`, `network` e `appvm` (usa `vm_private_ip`).

## Pontos importantes
- É um balanceador de **camada 4**: repassa TCP. O TLS termina no **Caddy**, dentro da VM, que renova o certificado sozinho.
- O `for_each` sobre `{ http = 80, https = 443 }` evita repetir três recursos duas vezes.
- O IP público **não é reservado**: se o NLB for recriado, o IP muda e o DNS precisa ser atualizado.

## Output
`nlb_public_ip`: o IP para o registro **A** do seu domínio.

Related: [appvm](appvm.md), [network](network.md), [arquitetura](../architecture.md)
