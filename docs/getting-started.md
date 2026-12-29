# Primeiros passos: subir o seu próprio ambiente

Guia para quem quer reproduzir esta infraestrutura numa conta OCI própria. Cada passo diz **o que fazer**, **por quê** e **como saber que deu certo**.

> [!WARNING]
> O `apply` cria recursos reais. Tudo aqui foi pensado para caber no Always Free, mas você é responsável pelos limites do seu tenancy. Confira o consumo na [página Always Free da Oracle](https://docs.oracle.com/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm) e crie um alerta de orçamento antes de começar.

## Pré-requisitos

- Conta OCI (Always Free) com capacidade de Ampere A1 na sua região. Se faltar capacidade, a criação da VM falha; tente outra região ou outro horário.
- [OpenTofu](https://opentofu.org/) 1.11 ou mais novo (o CI usa 1.12.5), [OCI CLI](https://docs.oracle.com/iaas/Content/API/SDKDocs/cliinstall.htm), Python 3, Git.
- Uma conta no GitHub e um **domínio** que você controle (para o certificado HTTPS).
- Uma **imagem de container** da sua aplicação, pública, com a tag `prod` (veja o [contrato da aplicação](layers/appvm.md#contrato-da-aplicação)).

## 1. Fork e valores que você vai precisar

1. Faça um fork (ou use o repositório como *template*) e clone.
2. Anote:
   - **OCID do tenancy** (Console → perfil → Tenancy).
   - **Região** (por exemplo `sa-saopaulo-1`).
   - **Namespace do Object Storage**: `oci os ns get`.
   - Uma **chave SSH pública** para entrar na VM: `ssh-keygen -t ed25519` e use o arquivo `.pub`.

**Mantenha o GitHub Actions desligado no fork até o passo 5.** Sem os segredos, os workflows só falhariam.

## 2. Trocar os valores do autor pelos seus

```bash
python3 scripts/configure.py --dry-run \
  --namespace <namespace> --prefix <nome-curto> \
  --domain app.exemplo.com --image-repo ghcr.io/<voce>/<seu-backend> \
  --ssh-key-file ~/.ssh/id_ed25519.pub --region <regiao>
```

O `--dry-run` mostra o diff sem alterar nada. Estando de acordo, rode sem ele, confira com `git diff` e faça o commit na `main` do **seu** fork.

Por que um script e não variáveis? Os blocos `backend "s3"` do OpenTofu não aceitam variáveis, e o mesmo bucket e endpoint aparecem em cada `terraform_remote_state`. Reescrever os valores num fork é o caminho mais simples e sem risco para o repositório original. O script se recusa a rodar duas vezes e rejeita chaves privadas.

Pronto quando: `grep -rnE "YOUR_NAMESPACE|app\.example\.com|REPLACE_WITH" layer` não retorna nada.

## 3. `foundation`: o bucket de state e o usuário do CI (à mão)

Esta é a única camada aplicada manualmente, com state **local**: ela cria o bucket que vai guardar o state de todas as outras (ovo e galinha). Veja [layers/foundation.md](layers/foundation.md).

```bash
cp examples/env.example layer/.env     # arquivo ignorado pelo Git; preencha depois do passo 4
cd layer/core/foundation
export TF_VAR_tenancy_ocid=<ocid-do-tenancy>
export TF_VAR_object_storage_namespace=<namespace>
tofu init
tofu apply
```

A autenticação do provider vem do seu `~/.oci/config` (perfil `DEFAULT`, de um usuário administrador). Pronto quando o bucket `<prefix>-tfstate` aparece no Console, com versionamento ativo.

## 4. Credenciais do usuário de serviço `svc-github-actions`

Por segurança, chaves privadas **não** passam pelo state. Gere no Console, no usuário `svc-github-actions`:

1. **API Key** (par de chaves): guarde a chave privada e o *fingerprint*. Usada pelo provider `oci` no CI.
2. **Customer Secret Key**: guarde o *access key* e o *secret*. Usadas pelo backend S3-compatível (por isso se chamam `AWS_*` nas variáveis). Veja o porquê em [layers/foundation.md](layers/foundation.md).

Preencha `layer/.env` com a Customer Secret Key e, para uso local, rode `source layer/setup-env.sh` (precisa de `source`, não de execução direta).

## 5. GitHub: environment, secrets e Actions

Os workflows de **plan em PR** e **apply no merge** vêm desligados: ligue-os criando a *variable* de repositório `ENABLE_CI` com o valor `true` (*Settings → Secrets and variables → Actions → Variables*). O **Deploy Core** (manual) funciona sempre.

Os workflows usam o *environment* **`teste-hub`** (você pode renomeá-lo nos três arquivos de `.github/workflows/`). Em *Settings → Environments*, crie-o e adicione:

| Secret | Valor |
|---|---|
| `OCI_TENANCY_OCID` | OCID do tenancy |
| `OCI_USER_OCID` | OCID do usuário `svc-github-actions` |
| `OCI_FINGERPRINT` | *fingerprint* da API Key |
| `OCI_PRIVATE_KEY` | conteúdo da chave privada da API Key |
| `OCI_REGION` | sua região |
| `AWS_ACCESS_KEY_ID` | *access key* da Customer Secret Key |
| `AWS_SECRET_ACCESS_KEY` | *secret* da Customer Secret Key |
| `OCI_NAMESPACE` | namespace do Object Storage |

Depois habilite o GitHub Actions no fork. Dica: proteja o environment com **revisores obrigatórios**; assim todo `apply` pede aprovação.

## 6. Aplicar as camadas, na ordem

Use *Actions → Deploy Core → Run workflow*, escolhendo a camada e a ação. **Sempre rode `plan` primeiro** e leia o resultado.

| Ordem | Camada | Observação |
|---|---|---|
| 1 | `core/global` | cria o compartment |
| 2 | `core/security` | Vault, chave e segredos gerados |
| 3 | `core/network` | rede e Bastion |
| 4 | `database` | o MySQL leva alguns minutos |
| 5 | `environment` | bucket de artefatos |
| 6 | `application/appvm` | a VM; o cloud-init roda no primeiro boot |
| 7 | `application/edge` | o balanceador |

Pronto quando o último `apply` termina sem erro. O IP público sai do output `nlb_public_ip` da camada `edge` (visível no log do `apply`).

## 7. DNS e HTTPS

Crie um registro **A** do seu domínio apontando para o `nlb_public_ip`. O Caddy, na VM, obtém o certificado Let's Encrypt automaticamente na primeira requisição HTTPS. Se testar muito, cuidado com o limite de emissões do Let's Encrypt (veja [limitações](known-limitations.md)).

## 8. Criar o schema e o usuário da aplicação no MySQL

O banco nasce só com o usuário administrador `dbadmin`. O schema `diagramcode` e o usuário `diagramcode_app` (nomes usados em `app-deploy.sh`) precisam ser criados uma vez, por um administrador, **pelo Bastion** (o banco não tem IP público). Os túneis estão descritos em [troubleshooting.md](troubleshooting.md#acessar-a-vm-e-o-banco-pelo-bastion).

As senhas estão no Vault (segredos `secret-db-admin-password` e `secret-db-app-password`); o conteúdo vem em base64:

```bash
oci secrets secret-bundle get --secret-id <ocid-do-segredo> \
  --query 'data."secret-bundle-content".content' --raw-output | base64 -d
```

Exemplo de SQL (ajuste os privilégios ao que a sua aplicação precisa; a aplicação original roda migrações Flyway, então precisa de DDL no schema):

```sql
CREATE DATABASE diagramcode;
CREATE USER 'diagramcode_app'@'%' IDENTIFIED BY '<senha-do-segredo-db-app>';
GRANT ALL PRIVILEGES ON diagramcode.* TO 'diagramcode_app'@'%';
```

Nunca cole senhas em chats, issues ou arquivos versionados.

## 9. Publicar a imagem e acompanhar o deploy

Publique a sua imagem com a tag `prod`. Em até 5 minutos o timer da VM baixa, sobe e confere a saúde. Para acompanhar, entre pela VM via Bastion e use `journalctl -u app-deploy` e `docker ps`. O Grafana fica em `https://<seu-dominio>/grafana/`; a senha do usuário `admin` foi gerada na VM em `/etc/app/monitoring.env`.

## Desmontar

Pelo Actions: **Deploy Core**, uma layer por vez, na ordem **inversa**. Rode antes `plan-destroy` para ver o que será removido e só então `destroy`.

| Ordem | Layer | Observação |
|---|---|---|
| 1 | `application/edge` | O IP público do balanceador é liberado |
| 2 | `application/appvm` | Apaga a VM e o disco: **os dados do banco não ficam nela**, mas os containers e logs somem |
| 3 | `database` | **Apaga os dados do MySQL.** Faça um `mysqldump` pelo Bastion antes, se precisar deles |
| 4 | `environment` | O bucket de artefatos precisa estar vazio |
| 5 | `core/network` | Só funciona depois de 1 a 3 (sem recursos presos nas subnets) |
| 6 | `core/security` | Vault e segredos entram em *exclusão agendada* (7 a 30 dias), não imediata |
| 7 | `core/global` | O compartimento só é apagado quando está vazio, e leva alguns minutos |
| 8 | `core/foundation` | **Manual e local** (state local): esvazie **todas as versões** do bucket de state (versionamento ligado) e depois `tofu destroy`. Não dá para rodar pelo Actions porque o state da própria camada está no bucket que ela apaga |

Depois: remova o registro DNS, apague as chaves do usuário de serviço se ainda existirem e confira no Console (*Governance → Tenancy Explorer*) que não sobrou nada.

Related: [arquitetura](architecture.md), [problemas comuns](troubleshooting.md), [limitações conhecidas](known-limitations.md), [README](../README.md)
