# Problemas comuns

Erros que apareceram durante a construção, com a causa e a correção.

## Acessar a VM e o banco pelo Bastion

A VM e o banco ficam na subnet privada. O caminho é **Bastion → VM (porta 22) → banco (porta 3306)**, com duas janelas de terminal que ficam abertas.

1. **Console OCI → Bastion → criar sessão** do tipo *Port forwarding* para o IP privado da VM, porta 22, colando a sua **chave pública**. Quando a sessão ficar `ACTIVE`, use *Copy SSH command* para obter o comando com o OCID real. Sessões expiram (no máximo 3 h); crie outra quando precisar.
2. **Túnel A** (para a VM). Troque os valores entre `<>` **sem** deixar os sinais:
   ```bash
   ssh -i ~/.ssh/<chave-privada> -o ServerAliveInterval=30 -N -L 2222:<ip-privado-da-vm>:22 -p 22 <ocid-da-sessao>@host.bastion.<regiao>.oci.oraclecloud.com
   ```
   Ele fica parado e **sem imprimir nada**: é o normal.
3. **Entrar na VM:** `ssh -i ~/.ssh/<chave-privada> -p 2222 ubuntu@127.0.0.1`
4. **Túnel B** (para o banco; só **depois** do A):
   ```bash
   ssh -i ~/.ssh/<chave-privada> -p 2222 -N -L 3307:<ip-privado-do-banco>:3306 ubuntu@127.0.0.1
   ```
   Seu cliente MySQL conecta em `127.0.0.1:3307`.

| Sintoma | Causa e correção |
|---|---|
| `Permission denied (publickey)` no túnel A | A sessão foi criada com **outra chave pública**, ou expirou. Crie uma sessão nova colando a pública da chave que você usa no `-i`. Confira com `ssh-keygen -y -f <chave-privada>`. |
| `Permission denied (publickey)` no passo 3 ou 4 | A **VM** só conhece a chave configurada no OpenTofu (`ssh_public_key`). A chave da sessão do Bastion e a da VM podem ser diferentes. |
| Funciona com `.pub` no `-i`? | Não use: o `-i` pede a chave **privada**. Com `.pub` ainda aparecem avisos de permissão (`0644 ... too open`). |
| Passphrase | Se a chave tem passphrase, o `ssh` pergunta (nada aparece enquanto digita). Sem ela, não há como usar a chave. |
| `Local TCP endpoint is unavailable` / porta 2222 ocupada | Já existe um túnel A aberto. Feche o antigo (Ctrl+C) antes de abrir outro. |
| Erro 10060 ou timeout no cliente MySQL | O túnel B não está aberto. Confira com `ss -ltn \| grep -E "2222\|3307"` (Linux/WSL) ou `netstat -ano \| findstr 3307` (Windows). |
| Conexão recusada no túnel B | O túnel A precisa estar aberto antes. |
| Comando copiado com `<privateKey>` ou `OCID_DA_SESSAO` | São marcadores: troque pelos valores reais. |
| `Access denied for user 'dbadmin'` | Senha errada. Causas comuns: copiou o conteúdo ainda em **base64**, ficou uma quebra de linha no fim, ou a versão do segredo difere da usada pelo banco. |

## Backend de state

- **`SignatureDoesNotMatch`:** a OCI é compatível com S3, mas não idêntica. O SDK que o backend usa passou a calcular checksums que a OCI não valida. Correção: `skip_s3_checksum = true` **e** as variáveis `AWS_REQUEST_CHECKSUM_CALCULATION=when_required` e `AWS_RESPONSE_CHECKSUM_VALIDATION=when_required` (o `setup-env.sh` e o CI já as definem; as duas coisas são necessárias).
- **`force_path_style` deprecado:** use `use_path_style = true`.
- **Variáveis `AWS_*` numa infra OCI:** são só o formato de credencial que o backend `s3` espera; aqui carregam a *Customer Secret Key* da OCI.

## Shell e ambiente local

- **`setup-env.sh` precisa de `source`:** `source layer/setup-env.sh`. Rodar com `./` não exporta as variáveis para o seu terminal. O script não usa `set -e` de propósito: num script *sourceado* isso encerraria o seu terminal ao primeiro erro.
- **`layer/.env` não existe num clone novo:** ele é ignorado pelo Git. Crie a partir de `examples/env.example`.

## Deploy da aplicação

| Sintoma | O que olhar |
|---|---|
| A aplicação não sobe depois do apply | Na VM: `sudo tail -f /var/log/app-bootstrap.log` (bootstrap) e `sudo journalctl -u app-deploy -n 100` (deploy). |
| Falha ao ler segredos nos primeiros minutos | A policy do IAM demora a propagar; o script tenta de novo e o timer repete a cada 5 min. |
| `deploy FALHOU, voltando para a versão anterior` | A nova imagem não ficou saudável em 90 s em `/actuator/health`. Veja `docker logs app`. A versão fica marcada como ruim até sair outra. |
| O HTTPS não emite certificado | O DNS ainda não aponta para o IP do balanceador, ou a porta 80/443 não está liberada. `docker logs caddy` mostra o motivo. |
| Esqueci a senha do Grafana | Está em `/etc/app/monitoring.env` na VM (usuário `admin`). |
| `Out of host capacity` ao criar a VM | Sem capacidade de Ampere A1 na região/AD naquele momento. Tente outra hora ou outra região. |

Related: [primeiros passos](getting-started.md), [arquitetura](architecture.md), [limitações](known-limitations.md)
