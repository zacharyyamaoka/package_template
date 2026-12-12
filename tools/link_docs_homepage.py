#!/usr/bin/env python3
"""Point every repo's GitHub "About" link at its docs site.

WHY (Zach, 2026-12-11): "I would like most of my GitHub repos ... following the standard template ones, to link to the
documentation here in the about thing ... All my repos should link there." GitHub's homepage field is a repo setting the
Actions GITHUB_TOKEN cannot write, so the docs workflow can't set it; this sweep does, with the signed-in `gh`.

Docs URL per repo, first that answers HTTP 200:
  1. its GitHub Pages site (the template's docs.yml deploys there)
  2. the `docs = "..."` line of its package.toml (the template's declared docs URL)
A URL that does not answer 200 is never linked (a dead About link is worse than none).
Existing non-empty homepages are kept (robotmsgs.com, data-ui.dev ...) unless --overwrite. Forks and archived repos are
skipped: their About link is upstream's.

  python3 tools/link_docs_homepage.py                 # every repo of the owner, dry run
  python3 tools/link_docs_homepage.py --apply         # write the links
  python3 tools/link_docs_homepage.py --apply robot_diagnostics driver_moteus
"""
from __future__ import annotations

import argparse
import base64
import json
import re
import subprocess
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor


def gh(*args: str) -> str | None:
    result = subprocess.run(["gh", *args], capture_output=True, text=True)
    return result.stdout if result.returncode == 0 else None


def answers_200(url: str) -> bool:
    try:
        with urllib.request.urlopen(urllib.request.Request(url, method="HEAD"), timeout=15) as response:
            return response.status == 200
    except (urllib.error.URLError, TimeoutError, ValueError):
        return False


def candidate_docs_urls(owner: str, repo: str) -> list[str]:
    urls = []
    pages = gh("api", f"repos/{owner}/{repo}/pages", "--jq", ".html_url")
    if pages and pages.strip():
        urls.append(pages.strip())
    package_toml = gh("api", f"repos/{owner}/{repo}/contents/package.toml", "--jq", ".content")
    if package_toml:
        text = base64.b64decode(package_toml).decode("utf-8", "replace")
        match = re.search(r'^docs\s*=\s*"([^"]+)"', text, re.MULTILINE)
        if match:
            urls.append(match.group(1))
    return urls


def plan_for(owner: str, repo: dict, overwrite: bool) -> tuple[str, str, str]:
    """(repo, action, detail) where action is link | keep | none."""
    name, current = repo["name"], repo["homepageUrl"] or ""
    if current and not overwrite:
        return name, "keep", current
    for url in candidate_docs_urls(owner, name):
        if answers_200(url):
            return name, ("keep" if url.rstrip("/") == current.rstrip("/") else "link"), url
    return name, "none", "no docs site answers 200"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("repos", nargs="*", help="repo names (default: every repo of the owner)")
    parser.add_argument("--owner", default="zacharyyamaoka")
    parser.add_argument("--apply", action="store_true", help="write the homepage (default: dry run)")
    parser.add_argument("--overwrite", action="store_true", help="replace an existing non-empty homepage")
    args = parser.parse_args()

    listing = gh("repo", "list", args.owner, "--limit", "1000", "--json", "name,homepageUrl,isFork,isArchived")
    if listing is None:
        print("gh repo list failed: is gh signed in?", file=sys.stderr)
        return 1
    repos = [r for r in json.loads(listing) if not r["isFork"] and not r["isArchived"]]
    if args.repos:
        repos = [r for r in repos if r["name"] in set(args.repos)]

    with ThreadPoolExecutor(max_workers=16) as pool:
        plans = sorted(pool.map(lambda r: plan_for(args.owner, r, args.overwrite), repos))

    failed = 0
    for name, action, detail in plans:
        if action == "link" and args.apply:
            ok = gh("repo", "edit", f"{args.owner}/{name}", "--homepage", detail) is not None
            failed += not ok
            action = "linked" if ok else "FAILED"
        if action != "none" or args.repos:
            print(f"{action:7} {name:40} {detail}")
    counts = {a: sum(1 for _, b, _ in plans if b == a) for a in ("link", "keep", "none")}
    print(f"\n{len(plans)} repos: {counts['link']} to link, {counts['keep']} already linked, {counts['none']} with no docs site"
          + ("" if args.apply else "  (dry run: --apply writes)"))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
