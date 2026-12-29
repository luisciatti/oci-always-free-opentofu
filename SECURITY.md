# Security

This is a learning and portfolio project. It is not a hardened product, and the [known limitations](docs/known-limitations.md) are listed openly.

## Reporting a problem

If you find a vulnerability or an exposed secret in this repository, please open a **private security advisory** (GitHub: *Security → Report a vulnerability*) instead of a public issue.

## If you fork or reuse this code

- Never commit `layer/.env`, `*.tfvars`, private keys or the content of Vault secrets. The `.gitignore` covers the usual files, but check `git diff` before every commit.
- Run `scripts/configure.py` with your own values and review the result; only a **public** SSH key belongs in the code.
- Restrict the Bastion allow-list (`bastion_allowed_cidrs`) and the CI policy before using this for anything beyond studying.
- Set a budget alert on your OCI tenancy.
