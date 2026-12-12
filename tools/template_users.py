#!/usr/bin/env python3
"""Write (or check) this template's README "Used by" table: every package generated from package_template.

WHY (Zach, 2026-12-11): "all the repos using the stock repo should kinda like maybe register themselves on my stock repo
page, so it also has a Used by table that shows all the things that are using it". A package registers itself by the
file copier already writes into it, `.copier-answers.yml` (`_src_path` names this template, `_commit` the version it is
on); nothing is hand-kept here (decentralized self-description: the package declares, the hub aggregates).

    python3 tools/template_users.py --write            # scan ~/* and ~/bam_ws/src/*/*, rewrite the README table
    python3 tools/template_users.py --check            # exit 1 if the table is stale
    python3 tools/template_users.py --roots ~/a ~/b    # other roots (each scanned one level down)
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
import tomllib
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
MARKER = re.compile(r"(<!-- template-users[^>]*-->\n)(.*?)(<!-- /template-users -->)", re.S)
DEFAULT_ROOTS = [Path("~"), Path("~/bam_ws/src/*")]


def answers_of(text: str) -> dict[str, str]:
    """The flat `key: value` lines of a copier answers file (stdlib only: no YAML parser)."""
    return {key: value.strip().strip("'\"") for key, value in re.findall(r"^([\w]+):[ \t]*(.*)$", text, re.M)}


def git(folder: Path, *args: str) -> str | None:
    out = subprocess.run(["git", "-C", str(folder), *args], capture_output=True, text=True)
    return out.stdout.strip() if out.returncode == 0 else None


def github_url(folder: Path) -> str | None:
    url = git(folder, "remote", "get-url", "origin") or ""
    match = re.match(r"(?:git@github\.com:|https://github\.com/)(.+?)(?:\.git)?/?$", url)
    return f"https://github.com/{match.group(1)}" if match else None


def landed(folder: Path, name: str) -> str | None:
    """A file as landed on origin/main (what the package has registered), else the checkout's copy.

    WHY (2026-12-11): main checkouts lag their origin (peers' dirty trees are never pulled for them), so reading the
    working tree listed migrated packages at their old template version and old links."""
    text = git(folder, "show", f"origin/main:{name}")
    if text is not None:
        return text + "\n"
    path = folder / name
    return path.read_text(encoding="utf-8") if path.is_file() else None


def users(roots: list[Path]) -> list[dict]:
    """One entry per repo (worktrees, lanes and second clones of one GitHub repo collapse; the main checkout wins)."""
    folders: set[Path] = set()
    for root in roots:
        expanded = root.expanduser()
        bases = sorted(Path(expanded.anchor).glob(str(expanded.relative_to(expanded.anchor)))) if "*" in str(root) else [expanded]
        for base in bases:
            for answers in base.glob("*/.copier-answers*.yml"):
                folders.add(answers.parent.resolve())
    found: dict[str, dict] = {}
    for folder in sorted(folders):
        if folder == REPO or "/.claude/worktrees/" in str(folder):
            continue
        answers = {}
        for path in sorted(folder.glob(".copier-answers*.yml")):
            candidate = answers_of(landed(folder, path.name) or path.read_text(encoding="utf-8"))
            if "package_template" in candidate.get("_src_path", ""):
                answers = candidate
                break
        if not answers:
            continue
        package = {}
        manifest = landed(folder, "package.toml")
        if manifest:
            try:
                package = tomllib.loads(manifest)
            except tomllib.TOMLDecodeError:
                package = {}
        github = github_url(folder)
        key = github or git(folder, "rev-parse", "--path-format=absolute", "--git-common-dir") or str(folder)
        # Two clones of one GitHub repo (~/x and ~/bam_ws/src/core/x): the one whose origin/main is newest wins.
        main = int(git(folder, "log", "-1", "--format=%ct", "origin/main") or 0)
        if key in found and found[key]["main"] >= main:
            continue
        links = package.get("links", {})
        found[key] = {
            "name": package.get("name") or answers.get("name") or folder.name,
            "url": links.get("docs") or links.get("github") or github,
            "kind": answers.get("kind", "library"),
            "one_line": package.get("one_line") or answers.get("one_line", ""),
            "commit": answers.get("_commit", ""),
            "main": main,
        }
    return sorted(found.values(), key=lambda row: row["name"].lower())


def version_cell(commit: str, head: str | None) -> str:
    if not commit:
        return "?"
    if head is None:
        return f"`{commit}`"
    if git(REPO, "merge-base", "--is-ancestor", head, commit) is not None:
        return f"`{commit}` current"
    behind = git(REPO, "rev-list", "--count", f"{commit}..{head}")
    return f"`{commit}` {behind} behind" if behind else f"`{commit}`"


def table(rows: list[dict]) -> str:
    if not rows:
        return "_No package generated from this template was found under the scanned roots._\n"
    # The template version a package is on comes from its own `.copier-answers.yml`, compared with the newest commit
    # that changed template/ ("current" = nothing newer to `copier update` to).
    head = git(REPO, "log", "-1", "--format=%h", "--", "template")
    lines = ["| Part | Kind | What it is | Template |", "|---|---|---|---|"]
    for row in rows:
        name = f"[{row['name']}]({row['url']})" if row["url"] else row["name"]
        lines.append(f"| {name} | {row['kind']} | {row['one_line'].replace('|', '/')} | {version_cell(row['commit'], head)} |")
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--roots", nargs="*", type=Path, default=DEFAULT_ROOTS)
    args = parser.parse_args()
    readme_path = REPO / "README.md"
    readme = readme_path.read_text(encoding="utf-8")
    if not MARKER.search(readme):
        print("template-users: README has no <!-- template-users --> markers", file=sys.stderr)
        return 1
    new = MARKER.sub(lambda m: m.group(1) + table(users(args.roots)) + m.group(3), readme)
    if args.write:
        readme_path.write_text(new, encoding="utf-8")
        print(f"wrote {readme_path.name}: Used by")
    elif args.check and new != readme:
        print("template-users: README Used by is stale: run tools/template_users.py --write", file=sys.stderr)
        return 1
    elif not args.check:
        print(table(users(args.roots)), end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
