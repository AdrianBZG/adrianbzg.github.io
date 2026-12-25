#!/usr/bin/env python3
"""Look for credentials before they become public.

    python3 .github/skills/protect-secrets/scripts/scan_secrets.py             # what the next push would publish
    python3 .github/skills/protect-secrets/scripts/scan_secrets.py --history   # and every commit on every branch

Reads the files git would commit, their staged versions, and every version of every file in the
commits that are not on the remote, together with their messages. A secret that a
later commit removed is still found, because pushing would publish both commits.

Says where a value is and what it looks like, never the value itself. Exits 1 if it finds
anything. Standard library only, Python 3.9+.
"""
import argparse
import math
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]

# Files that hold credentials by convention.
FILES = re.compile(
    r"(^|/)(\.env(\.[\w.-]+)?|\.npmrc|\.pypirc|\.netrc|\.git-credentials|\.htpasswd|id_(rsa|dsa|ecdsa|ed25519)"
    r"|[\w.-]*(secrets?|credentials?)\.(json|ya?ml|toml|ini|txt))$|\.(p12|pfx|jks|keystore|kdbx|ppk|har)$", re.I)

# Formats that providers publish so that leaks can be recognized.
FORMATS = {
    "private key": r"-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY(?: BLOCK)?-----",
    "GitHub token": r"\bgh[pousr]_[A-Za-z0-9_]{30,}|\bgithub_pat_\w{40,}",
    "Hugging Face token": r"\b(?:hf|api_org)_[A-Za-z0-9]{30,}",
    "OpenAI or Anthropic key": r"\bsk-(?=[\w-]*\d)[\w-]{24,}",
    "Google credential": r"\bAIza[\w-]{35}|\bGOCSPX-[\w-]{20,}|\bya29\.[\w-]{20,}",
    "AWS key": r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b",
    "Azure credential": r"\b[A-Za-z0-9]{52}JQQJ9[A-Za-z0-9]{10,}|(?i:account|sharedaccess)Key=[A-Za-z0-9+/]{40,}|[?&]sig=[\w%+/-]{30,}|\b[\w.~-]{3}\dQ~[\w.~-]{31,34}",
    "Slack or Discord credential": r"\bxox[a-z]-[\w-]{10,}|hooks\.slack\.com/services/\w+/\w+/\w+|discord(?:app)?\.com/api/webhooks/\d+/[\w-]+",
    "SendGrid, Stripe or Twilio key": r"\bSG\.[\w-]{16,}\.[\w-]{16,}|\b[rs]k_(?:live|test)_[A-Za-z0-9]{16,}|\bSK[0-9a-f]{32}\b",
    "package registry token": r"\bnpm_[A-Za-z0-9]{36}|\bpypi-[\w-]{50,}",
    "signed web token": r"\beyJ[\w-]{10,}\.eyJ[\w-]{10,}\.[\w-]{10,}",
    "password in a link": r"\b[a-z][a-z0-9+.-]*://[^\s/:@\"'<>]*:(?P<value>[^\s/@\"'<>]{3,})@",
    "authorization header": r"(?i:authorization)[\"']?\s*[:=,]\s*[\"'`]?(?i:bearer|basic|token)\s+(?P<value>[\w+/.=~-]{16,})",
    "internal Microsoft address": r"\b(?:[\w-]+\.)*corp\.microsoft\.com\b|\bmicrosoft(?:-my)?\.sharepoint(?:-df)?\.com\b|\bmicrosoft\.visualstudio\.com\b",
}
FORMATS = {kind: re.compile(pattern, re.ASCII) for kind, pattern in FORMATS.items()}

# A value assigned to a telling name: api_key = "...", PASSWORD=..., "client_secret": "..."
NAMED = re.compile(
    r"(?P<name>passw(?:or)?d|passphrase|secret|token|credential|(?:api|access|private|signing|encryption|account|auth)[_-]?key)[\w.-]{0,30}"
    r"[\"'`]?\s{0,3}(?::=|=>|[:=])\s{0,3}(?:(?P<quote>[\"'`])(?P<quoted>[^\"'`\s]{8,200})(?P=quote)|(?P<bare>[A-Za-z0-9+/_=~-]{16,200}))", re.I | re.ASCII)
# A long random string without a telling name.
RANDOM = re.compile(r"(?<![\w+/=.-])[A-Za-z0-9+/_-]{32,200}={0,2}(?![\w+/=-])", re.ASCII)
PLACEHOLDER = re.compile(r"example|sample|placeholder|change.?me|dummy|fake|redacted|hidden|your|xxx|^(?:pass(?:word|wd)?|pw|secret|token)$|\*\*\*|\.\.\.|[<>{}$()\[\]]", re.I)
CHECKSUM = re.compile(r"sha-?\d{3}\W{0,4}$|base64,$", re.I)


def entropy(value):
    return -sum(share * math.log2(share) for share in (value.count(c) / len(value) for c in set(value)))


def is_random(value):
    return bool(re.search(r"\d", value) and re.search(r"[a-z]", value) and re.search(r"[A-Z]", value)) and entropy(value) > 4.2


def is_password(name, value, quoted):
    if PLACEHOLDER.search(value):
        return False
    if quoted and name.lower().startswith("passw"):
        return True
    return bool(re.search(r"\d", value) and re.search(r"[A-Za-z]", value)) and entropy(value) > 2.8


def readable(content):
    """The text of a file. From binary files, only runs of plain characters."""
    if content[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return content.decode("utf-16", "replace"), True
    if b"\0" in content[:8000]:
        return "\n".join(run.decode("ascii") for run in re.findall(rb"[\x20-\x7e]{16,}", content)), False
    return content.decode("utf-8", "replace"), True


def find(content):
    """Yield (line, kind) for everything in `content` that looks like a secret."""
    text, is_text = readable(content)
    hits = {}
    for kind, pattern in FORMATS.items():
        for match in pattern.finditer(text):
            if not PLACEHOLDER.search(match.groupdict().get("value") or ""):
                hits.setdefault(match.start(), kind)
    if is_text:
        for match in NAMED.finditer(text):
            if is_password(match["name"], match["quoted"] or match["bare"], match["quoted"]):
                hits.setdefault(match.start(), f"{match['name'].lower()} with a value")
        for match in RANDOM.finditer(text):
            if is_random(match[0]) and not re.match(r"sha\d{3}-", match[0]) and not CHECKSUM.search(text[max(0, match.start() - 12):match.start()]):
                hits.setdefault(match.start(), "long random string")
    lines = {}
    for start, kind in sorted(hits.items()):
        lines.setdefault(text.count("\n", 0, start) + 1, []).append(kind)
    # The specific name wins when several patterns match on one line.
    return [(line if is_text else None, next((k for k in kinds if k in FORMATS), kinds[0])) for line, kinds in lines.items()]


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, check=True).stdout


def paths(*args):
    return [path for path in git(*args).decode("utf-8", "surrogateescape").split("\0") if path]


def files_to_commit():
    for path in paths("ls-files", "-z", "--cached", "--others", "--exclude-standard"):
        file = ROOT / path
        if file.is_file() and not file.is_symlink():
            yield path, path, file.read_bytes()
    for path in paths("diff", "--cached", "--name-only", "-z", "--diff-filter=ACMR"):
        yield path, f"{path} (staged)", git("cat-file", "blob", f":{path}")


def file_versions(revisions):
    """Every version of every file in these commits, each once."""
    with subprocess.Popen(["git", "cat-file", "--batch"], cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as reader:
        for entry in git("rev-list", "--objects", *revisions).decode("utf-8", "surrogateescape").splitlines():
            name, _, path = entry.partition(" ")
            reader.stdin.write(name.encode() + b"\n")
            reader.stdin.flush()
            _, kind, size = reader.stdout.readline().split()
            content = reader.stdout.read(int(size) + 1)[:-1]
            if kind == b"blob":
                yield path, name, content


def unpublished():
    """This branch, and master in case another one is checked out, because make deploy pushes master."""
    master = subprocess.run(["git", "rev-parse", "--verify", "--quiet", "refs/heads/master"], cwd=ROOT, capture_output=True)
    return ["HEAD", *(["refs/heads/master"] if master.returncode == 0 else []), "--not", "--remotes"]


def commit_of(blob, revisions):
    return git("log", "--format=%h", f"--find-object={blob}", *revisions).decode().split()[-1:] or ["?"]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--history", action="store_true", help="also read every commit on every branch")
    args = parser.parse_args()
    revisions = ["--all"] if args.history else unpublished()
    found, files = [], 0

    for path, label, content in files_to_commit():
        files += 1
        if FILES.search(path):
            found.append(f"{label}  a kind of file that holds credentials")
        found += [f"{label}{f':{line}' if line else ''}  {kind}" for line, kind in find(content)]

    commits = [entry.split(b"\0", 1) for entry in git("log", "--format=%h%x00%B%x01", *revisions).split(b"\1\n") if entry.strip()]
    for commit, message in commits:
        found += [f"message of commit {commit.decode()}  {kind}" for _, kind in find(message)]
    if commits:
        for path, blob, content in file_versions(revisions):
            hits = [f":{line}  {kind}" if line else f"  {kind}" for line, kind in find(content)]
            if FILES.search(path):
                hits.append("  a kind of file that holds credentials")
            if hits:
                commit = commit_of(blob, revisions)[0]
                found += [f"commit {commit}, {path}{hit}" for hit in hits]

    number = f"{len(commits)} commit{'' if len(commits) == 1 else 's'}"
    scope = f"{files} files and {number}" + (", the whole history" if args.history else " not pushed yet")
    if not found:
        print(f"PASS  no secrets in {scope}")
        return
    print(f"FAIL  possible secrets in {scope}")
    for line in dict.fromkeys(found):
        print(f"        {line}")
    print("\nThe values are hidden on purpose. What to do is in .github/skills/protect-secrets/SKILL.md.")
    sys.exit(1)


if __name__ == "__main__":
    main()
