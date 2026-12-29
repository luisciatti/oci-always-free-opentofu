#!/usr/bin/env python3
"""Personalize this repository for YOUR OCI tenancy (run once, on a fresh fork).

The code in `layer/` ships with the values of the original author hard-coded
(Object Storage namespace, state bucket, domain, container image, SSH key...).
OpenTofu `backend` blocks cannot use variables, so instead of a sea of
`-backend-config` flags this script rewrites those values in place.

    python3 scripts/configure.py --dry-run \
        --namespace mytenancyns --prefix myproj \
        --domain app.example.com --image-repo ghcr.io/me/my-backend \
        --ssh-key-file ~/.ssh/id_rsa.pub

Drop --dry-run to apply. Review `git diff` before committing.
Only the Python standard library is used.
"""
import argparse
import difflib
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Values shipped in the repository (what we replace).
ORIG_NAMESPACE = "gr3fdhs5ybbf"
ORIG_PREFIX = "oci-testhub"          # state bucket = <prefix>-tfstate, artifacts = <prefix>-app-artifacts
ORIG_DOMAIN = "diagramcode.online"
ORIG_IMAGE = "ghcr.io/luisciatti/web2-backend"
ORIG_REGION = "sa-saopaulo-1"
ORIG_EMAIL = "svc-github-actions@SEUDOMINIO.com"
SSH_KEY_RE = re.compile(r'(ssh_public_key\s*=\s*)"[^"\n]*"')

SSH_PREFIXES = ("ssh-rsa ", "ssh-ed25519 ", "ecdsa-sha2-")


def die(msg: str) -> None:
    print(f"error: {msg}", file=sys.stderr)
    sys.exit(2)


def check(value: str, pattern: str, what: str) -> str:
    if not re.fullmatch(pattern, value):
        die(f"{what} looks invalid: {value!r} (expected {pattern})")
    return value


def read_ssh_key(path: str) -> str:
    text = Path(path).expanduser().read_text(encoding="utf-8").strip()
    if "PRIVATE KEY" in text:
        die("that file is a PRIVATE key. Pass the .pub file instead, and never commit a private key.")
    if "\n" in text or not text.startswith(SSH_PREFIXES):
        die("the SSH key file must contain exactly one public key line (ssh-rsa / ssh-ed25519 / ecdsa-...).")
    if '"' in text:
        die("the SSH key contains a double quote, refusing to write it into HCL.")
    return text


def target_files() -> list[Path]:
    files = []
    for pattern in ("layer/**/*.tf", "layer/**/*.tftpl", "docs/**/*.md"):
        files += [p for p in ROOT.glob(pattern) if p.is_file()]
    return sorted(set(files))


def git_dirty() -> bool:
    try:
        out = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True, check=True)
        return bool(out.stdout.strip())
    except (OSError, subprocess.CalledProcessError):
        return False


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--namespace", required=True, help="Object Storage namespace (run: oci os ns get)")
    p.add_argument("--prefix", required=True, help="short project prefix for bucket names, e.g. myproj")
    p.add_argument("--domain", required=True, help="public domain that will point to the load balancer")
    p.add_argument("--image-repo", required=True, help="container image repository WITHOUT tag; the VM pulls <repo>:prod")
    p.add_argument("--ssh-key-file", required=True, help="path to your SSH PUBLIC key (.pub)")
    p.add_argument("--region", help=f"OCI region identifier (default in repo: {ORIG_REGION})")
    p.add_argument("--service-user-email", help="e-mail for the CI service user (format must be valid; need not be a real mailbox)")
    p.add_argument("--dry-run", action="store_true", help="show the diff and change nothing")
    p.add_argument("--force", action="store_true", help="run even if the git working tree has uncommitted changes")
    a = p.parse_args()

    check(a.namespace, r"[a-z0-9]{3,40}", "namespace")
    check(a.prefix, r"[a-z0-9][a-z0-9-]{1,40}", "prefix")
    check(a.domain, r"([a-z0-9]([a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,}", "domain")
    check(a.image_repo, r"[a-z0-9.-]+(:[0-9]+)?/[a-z0-9._/-]+", "image repo (no tag, lower case)")
    if a.region:
        check(a.region, r"[a-z]{2}-[a-z]+-[0-9]", "region")
    if a.service_user_email:
        check(a.service_user_email, r"[^@\s\"]+@[^@\s\"]+\.[^@\s\"]+", "service user e-mail")
    ssh_key = read_ssh_key(a.ssh_key_file)

    if not a.dry_run and not a.force and git_dirty():
        die("git working tree has uncommitted changes. Commit/stash them (or use --force) so you can review the diff.")

    simple = [
        (ORIG_NAMESPACE, a.namespace, "namespace"),
        (ORIG_PREFIX, a.prefix, "prefix"),
        (ORIG_DOMAIN, a.domain, "domain"),
        (ORIG_IMAGE, a.image_repo, "image repo"),
    ]
    if a.service_user_email:
        simple.append((ORIG_EMAIL, a.service_user_email, "service user e-mail"))
    if a.region and a.region != ORIG_REGION:
        simple.append((ORIG_REGION, a.region, "region"))

    counts = {name: 0 for _, _, name in simple}
    counts["ssh key"] = 0
    changed: dict[Path, tuple[str, str]] = {}

    for path in target_files():
        old = path.read_text(encoding="utf-8")
        new = old
        for src, dst, name in simple:
            n = new.count(src)
            if n:
                counts[name] += n
                new = new.replace(src, dst)
        new, n = SSH_KEY_RE.subn(lambda m: f'{m.group(1)}"{ssh_key}"', new)
        counts["ssh key"] += n
        if new != old:
            changed[path] = (old, new)

    missing = [name for name in ("namespace", "prefix", "domain", "image repo", "ssh key") if counts[name] == 0]
    if missing:
        die("did not find the original value(s) for: " + ", ".join(missing)
            + ". Was this repository already configured? Start from a fresh fork.")

    for path, (old, new) in changed.items():
        rel = path.relative_to(ROOT)
        if a.dry_run:
            sys.stdout.writelines(difflib.unified_diff(
                old.splitlines(True), new.splitlines(True), f"a/{rel}", f"b/{rel}", n=0))
        else:
            path.write_text(new, encoding="utf-8")

    verb = "would change" if a.dry_run else "changed"
    print(f"\n{verb} {len(changed)} file(s):")
    for name, n in counts.items():
        print(f"  {name:<22} {n} replacement(s)")
    if not a.service_user_email:
        print(f"  note: CI service user e-mail left as '{ORIG_EMAIL}'; set --service-user-email to change it.")
    if not a.dry_run:
        print("\nNext: review `git diff`, commit, then follow docs/getting-started.md (step 3 onwards).")


if __name__ == "__main__":
    main()
