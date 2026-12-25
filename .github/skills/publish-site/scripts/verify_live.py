#!/usr/bin/env python3
"""Wait until bazaga.ai serves the deployed commit, then list anything that still differs.

    python3 .github/skills/publish-site/scripts/verify_live.py [--timeout 600]

Compares every published file with origin/gh-pages. Exits 1 if some still differ when time runs
out. Standard library only, Python 3.9+.
"""
import argparse
import json
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
SITE, REPO = "https://bazaga.ai", "AdrianBZG/adrianbzg.github.io"
NOT_PAGES = re.compile(r"^\.|^(README\.md|LICENSE|Makefile|CNAME)$|\.map$")


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, check=True, capture_output=True).stdout


def fetch(url):
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.read()
    except urllib.error.HTTPError as error:
        return error.read()
    except OSError:
        return b""


def comparable(path, body):
    """Ignore Cloudflare's email protection, which rewrites mailto links in every page."""
    if path.endswith(".html"):
        body = re.sub(rb'<script data-cfasync="false" src="/cdn-cgi/[^>]*></script>', b"", body)
        body = re.sub(rb'href="(?:/cdn-cgi/l/email-protection#[0-9a-f]+|mailto:[^"]+)"', b'href="email"', body)
    return body.strip()


def build_status(commit):
    try:
        runs = json.loads(fetch(f"https://api.github.com/repos/{REPO}/actions/runs?head_sha={commit}&per_page=1"))["workflow_runs"]
        return f"GitHub Pages build: {runs[0]['conclusion'] or runs[0]['status']}, {runs[0]['html_url']}" if runs else "GitHub Pages has not started a build for this commit"
    except (KeyError, ValueError):
        return f"GitHub Pages build status is unavailable, see https://github.com/{REPO}/actions"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--timeout", type=int, default=600, help="seconds to wait (default 600)")
    args = parser.parse_args()

    git("fetch", "--quiet", "origin")
    commit = git("rev-parse", "origin/gh-pages").decode().strip()
    if git("rev-parse", "HEAD").decode().strip() != commit:
        sys.exit("The current commit is not on origin/gh-pages, so it has not been deployed. Run make deploy first.")

    files = {p: git("show", f"{commit}:{p}") for p in git("ls-tree", "-r", "--name-only", commit).decode().splitlines() if not NOT_PAGES.search(p)}
    keys = dict(re.findall(r"/(assets/[^\s\"'?#,)]+)\?v=(\d+)", "".join(body.decode() for path, body in files.items() if path.endswith(".html"))))

    def url(path):
        if path == "404.html":
            return f"{SITE}/no-such-page"
        if path == "robots.txt":  # cached for four hours and never versioned, so ask for a fresh copy
            return f"{SITE}/robots.txt?v={commit[:7]}"
        return f"{SITE}/{path[:-len('index.html')] if path.endswith('index.html') else path}" + (f"?v={keys[path]}" if path in keys else "")

    def is_live(path):
        # Ask past the cache first. Requesting the real address before the deploy is out would make
        # Cloudflare store the old file under the new ?v= key and serve it to visitors.
        address, expected = url(path), comparable(path, files[path])
        fresh = f"{address}{'&' if '?' in address else '?'}fresh={time.time_ns()}"
        return all(comparable(path, fetch(link)) == expected for link in (fresh, address))

    pending, started = list(files), time.monotonic()
    while True:
        with ThreadPoolExecutor(8) as pool:
            live = dict(zip(pending, pool.map(is_live, pending)))
        pending = [path for path in pending if not live[path]]
        waited = time.monotonic() - started
        if not pending or waited > args.timeout:
            break
        print(f"waiting for {len(pending)} of {len(files)} files ({waited:.0f}s)", flush=True)
        time.sleep(10)

    if not pending:
        print(f"{SITE} serves commit {commit[:7]}: all {len(files)} files match")
        return
    print(f"After {waited:.0f}s these still differ from commit {commit[:7]}:")
    for path in pending:
        unversioned = path.startswith("assets/") and path not in keys
        print(f"  {url(path)}" + ("  (may be a copy cached for up to four hours: a ?v= key or a new filename avoids that)" if unversioned else ""))
    sys.exit(build_status(commit))


if __name__ == "__main__":
    main()
