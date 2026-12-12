"""The package-standard checks (family "package-standard", ids PS…).

Each check compares the package with the template rendered for it (the `standard` fixture), so the rules follow the
template. A check's docstring is its failure message; returning a string fails with that string; None skips.
Exceptions in one package: `[tool.repo-review] ignore = ["PS102"]` in its pyproject.toml, with a WHY comment.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import tomllib
from pathlib import Path
from typing import Any

import yaml

from .fixtures import Standard

FAMILY = "package-standard"
DOCS = "https://github.com/zacharyyamaoka/package_template#the-package-standard-linter"
UPDATE = "run `uvx copier update --trust` in the package"

# Paths the package owns outright: the template only seeds them (starter code, tests, examples).
PACKAGE_OWNED_PARTS = {"src", "tests", "examples"}
# Paths the template owns outright: the package should carry them byte for byte (machinery, not content).
TEMPLATE_OWNED = (
    "tools/package_graph.py",
    "tools/mkdocs_hooks/",
    "docs/stylesheets/",
    "docs/javascripts/",
    ".github/workflows/docs.yml",
)


def _rendered(standard: Standard) -> Path | None:
    return standard.rendered


def _files(base: Path) -> set[str]:
    return {p.relative_to(base).as_posix() for p in base.rglob("*") if p.is_file() and ".git" not in p.parts}


def _text(path: Path) -> str:
    try:
        return path.read_text()
    except OSError:
        return ""





def _h2(readme: str) -> list[str]:
    in_fence = False
    headings = []
    for line in readme.splitlines():
        if line.startswith("```"):
            in_fence = not in_fence
        elif not in_fence and line.startswith("## "):
            headings.append(line[3:].strip())
    return headings


def _bullets(items: list[str]) -> str:
    return "\n".join(f"- `{item}`" for item in items)


class _Check:
    family = FAMILY
    requires: set[str] = set()
    url = DOCS


# ── PS0: made from the template, at today's version ──────────────────────────────────────────────────────────────


class PS001(_Check):
    "Made from package_template: `.copier-answers.yml` exists and its `_src_path` is package_template."

    @staticmethod
    def check(root: Any, standard: Standard) -> bool | str:
        if standard.answers_from != ".copier-answers.yml":
            return ("No `.copier-answers.yml`: this package adopted the standard by hand, so `copier update` can't bring "
                    "it template changes. Re-run `uvx copier copy --trust gh:zacharyyamaoka/package_template .` over it "
                    "(it keeps your files, asks before overwriting) to record the answers.")
        source = str(standard.answers.get("_src_path", ""))
        return "package_template" in source or f"`_src_path` is `{source}`, not package_template."


class PS002(_Check):
    "On the template's newest version."

    requires = {"PS001"}

    @staticmethod
    def check(standard: Standard) -> bool | str | None:
        if not standard.latest:
            return None
        if standard.behind is None and standard.ref == "WORKTREE":
            return None  # made from an uncommitted template (copier's temp commit): no version to compare
        if standard.behind is None:
            return f"`_commit: {standard.pinned}` is not in the template's history; {UPDATE}."
        if standard.behind:
            return (f"{standard.behind} template commit(s) behind (on `{standard.pinned}`, newest `{standard.latest}`): "
                    f"{UPDATE}.")
        return True


# ── PS1: the standard's files ────────────────────────────────────────────────────────────────────────────────────


class PS101(_Check):
    "Has every file the standard gives a package (docs tabs, decisions, tools, workflow, README, LICENSE, package.toml)."

    @staticmethod
    def check(root: Any, standard: Standard) -> bool | str | None:
        rendered = _rendered(standard)
        if rendered is None:
            return None
        root = Path(str(root))
        required = {
            path for path in _files(rendered)
            if not PACKAGE_OWNED_PARTS.intersection(Path(path).parts) and path != ".copier-answers.yml"
        }
        missing = sorted(path for path in required if not (root / path).is_file())
        return not missing or f"Missing standard files ({UPDATE}, or add them):\n{_bullets(missing)}"


class PS102(_Check):
    "Template machinery (tools/, mkdocs hooks, docs CSS/JS, the docs workflow) is the template's, byte for byte."

    @staticmethod
    def check(root: Any, standard: Standard) -> bool | str | None:
        rendered = _rendered(standard)
        if rendered is None:
            return None
        root = Path(str(root))
        owned = sorted(p for p in _files(rendered) if p.startswith(TEMPLATE_OWNED))
        drifted = [p for p in owned if (root / p).is_file() and (root / p).read_bytes() != (rendered / p).read_bytes()]
        return not drifted or (
            f"Differs from the template ({UPDATE}; fix the template instead of the copy, or ignore PS102 with a WHY "
            f"in pyproject `[tool.repo-review]`):\n{_bullets(drifted)}"
        )


# ── PS2: the README is the card ──────────────────────────────────────────────────────────────────────────────────


class PS201(_Check):
    "README `##` sections are exactly the card's (Quick start, Built on, Used by); everything else lives in docs/."

    @staticmethod
    def check(root: Any, standard: Standard) -> bool | str | None:
        rendered = _rendered(standard)
        if rendered is None:
            return None
        want = _h2(_text(rendered / "README.md"))
        have = _h2(_text(Path(str(root)) / "README.md"))
        if have == want:
            return True
        extra = [h for h in have if h not in want]
        missing = [h for h in want if h not in have]
        lines = [f"README sections are {have}, the card's are {want}."]
        if extra:
            lines.append("Move into docs/ (tutorial, how-to, reference or explanation):\n" + _bullets(extra))
        if missing:
            lines.append("Add:\n" + _bullets(missing))
        return "\n".join(lines)


class PS202(_Check):
    "README opens with the title and the hero image `docs/assets/hero.png`, and the image is committed."

    @staticmethod
    def check(root: Any) -> bool | str:
        root = Path(str(root))
        readme = _text(root / "README.md")
        problems = []
        if not readme.lstrip().startswith("# "):
            problems.append("the first line is not a `# title`")
        if "](docs/assets/hero.png)" not in readme:
            problems.append("no `![…](docs/assets/hero.png)` hero")
        if not (root / "docs/assets/hero.png").is_file():
            problems.append("`docs/assets/hero.png` is not there (every docs build writes it from the first gallery "
                            "figure: build the docs and commit it)")
        return not problems or "; ".join(problems) + "."


class PS203(_Check):
    "README carries package.toml's `one_line` in bold."

    @staticmethod
    def check(root: Any) -> bool | str | None:
        root = Path(str(root))
        try:
            one_line = tomllib.loads(_text(root / "package.toml")).get("one_line", "")
        except tomllib.TOMLDecodeError:
            return None
        if not one_line:
            return "package.toml has no `one_line`."
        flat = " ".join(_text(root / "README.md").split())
        return f"**{' '.join(one_line.split())}**" in flat or f"README has no bold `**{one_line}**` line."


class PS204(_Check):
    "README has the links row (Docs · Gallery · API · Decisions) and the snippet markers the docs home includes."

    @staticmethod
    def check(root: Any, standard: Standard) -> bool | str | None:
        rendered = _rendered(standard)
        if rendered is None:
            return None
        want_text = _text(rendered / "README.md")
        have_text = _text(Path(str(root)) / "README.md")
        problems = []
        for label in re.findall(r"\[([^\]]+)\]\(https://[^)]*github\.io[^)]*\)", want_text.split("## ")[0]):
            if f"[{label}](" not in have_text:
                problems.append(f"links row has no `{label}` link")
        for marker in re.findall(r"--8<-- \[start:([\w-]+)\]", want_text):
            if f"[start:{marker}]" not in have_text or f"[end:{marker}]" not in have_text:
                problems.append(f"no `--8<-- [start:{marker}]`/`[end:{marker}]` snippet markers")
        return not problems or "\n".join(f"- {p}" for p in problems)


class PS205(_Check):
    "README ends with the license line, as the card does."

    @staticmethod
    def check(root: Any, standard: Standard) -> bool | str | None:
        rendered = _rendered(standard)
        if rendered is None:
            return None
        last = lambda text: next((l.strip() for l in reversed(text.splitlines()) if l.strip()), "")  # noqa: E731
        want, have = last(_text(rendered / "README.md")), last(_text(Path(str(root)) / "README.md"))
        return have == want or f"README's last line is `{have}`, the card ends with `{want}`."


# ── PS3: package.toml and the graph ──────────────────────────────────────────────────────────────────────────────


class PS301(_Check):
    "package.toml (schema package/1) has name, one_line, languages, links.github and links.docs."

    @staticmethod
    def check(root: Any) -> bool | str:
        try:
            facts = tomllib.loads(_text(Path(str(root)) / "package.toml"))
        except tomllib.TOMLDecodeError as error:
            return f"package.toml does not parse: {error}"
        missing = [key for key in ("schema", "name", "one_line", "languages") if not facts.get(key)]
        missing += [f"links.{key}" for key in ("github", "docs") if not facts.get("links", {}).get(key)]
        if facts.get("schema") and facts["schema"] != "package/1":
            missing.append(f"schema = \"package/1\" (has {facts['schema']!r})")
        return not missing or "package.toml lacks: " + ", ".join(missing)


class PS302(_Check):
    "Every package.toml built_on entry has a name, kind = stock | ours, and what it is `for`."

    requires = {"PS301"}

    @staticmethod
    def check(root: Any) -> bool | str:
        facts = tomllib.loads(_text(Path(str(root)) / "package.toml"))
        problems = []
        for i, entry in enumerate(facts.get("built_on", []), 1):
            label = entry.get("name", f"entry {i}")
            if not entry.get("name"):
                problems.append(f"built_on {i} has no name")
            if entry.get("kind") not in ("stock", "ours"):
                problems.append(f"`{label}`: kind is {entry.get('kind')!r}, not stock or ours")
            if not entry.get("for"):
                problems.append(f"`{label}`: no `for` (what it is used for, one phrase)")
        return not problems or "\n".join(f"- {p}" for p in problems)


class PS303(_Check):
    "README's Built on / Used by sections are what tools/package_graph.py generates (`--check` passes)."

    requires = {"PS301"}

    @staticmethod
    def check(root: Any) -> bool | str | None:
        root = Path(str(root))
        if not (root / "tools/package_graph.py").is_file():
            return None
        result = subprocess.run(
            ["python3", "tools/package_graph.py", "--check", "--roots", str(root.parent)],
            cwd=root, capture_output=True, text=True, timeout=300,
        )
        if result.returncode == 0:
            return True
        tail = (result.stdout + result.stderr).strip().splitlines()[-6:]
        return ("Graph sections are stale: `python3 tools/package_graph.py --write --roots ~`.\n```\n"
                + "\n".join(tail) + "\n```")


# ── PS4: the docs site ───────────────────────────────────────────────────────────────────────────────────────────


class _AnyTagLoader(yaml.SafeLoader):
    pass


_AnyTagLoader.add_multi_constructor("", lambda loader, suffix, node: None)


def _mkdocs(path: Path) -> dict[str, Any]:
    try:
        return yaml.load(_text(path), Loader=_AnyTagLoader) or {}  # noqa: S506 — SafeLoader subclass
    except yaml.YAMLError:
        return {}


def _nav_titles(config: dict[str, Any]) -> list[str]:
    return [next(iter(item)) if isinstance(item, dict) else str(item) for item in config.get("nav") or []]


class PS401(_Check):
    "mkdocs.yml: Material theme, the standard tabs (Home, Tutorial, Gallery, How-to, Reference, Explanation) and hooks."

    @staticmethod
    def check(root: Any, standard: Standard) -> bool | str | None:
        rendered = _rendered(standard)
        if rendered is None:
            return None
        want, have = _mkdocs(rendered / "mkdocs.yml"), _mkdocs(Path(str(root)) / "mkdocs.yml")
        if not have:
            return "mkdocs.yml is missing or does not parse."
        problems = []
        if (have.get("theme") or {}).get("name") != "material":
            problems.append("theme is not `material`")
        # WHY package.toml's docs link, not the rendered site_url: the repo name can differ from the distribution
        # name (robot_diagnostics vs robot-diagnostics), and package.toml is where the package says where its site is.
        try:
            docs_url = tomllib.loads(_text(Path(str(root)) / "package.toml")).get("links", {}).get("docs")
        except tomllib.TOMLDecodeError:
            docs_url = None
        if docs_url and (have.get("site_url") or "").rstrip("/") != docs_url.rstrip("/"):
            problems.append(f"site_url is {have.get('site_url')!r}, package.toml links.docs is {docs_url!r}")
        want_tabs, have_tabs = _nav_titles(want), _nav_titles(have)
        missing_tabs = [t for t in want_tabs if t not in have_tabs]
        if missing_tabs:
            problems.append(f"nav lacks tabs {missing_tabs} (has {have_tabs})")
        missing_hooks = [h for h in want.get("hooks") or [] if h not in (have.get("hooks") or [])]
        if missing_hooks:
            problems.append(f"hooks lack {missing_hooks}")
        missing_plugins = [
            name for name in (_plugin_names(want) - _plugin_names(have))
        ]
        if missing_plugins:
            problems.append(f"plugins lack {sorted(missing_plugins)}")
        return not problems or "\n".join(f"- {p}" for p in problems)


def _plugin_names(config: dict[str, Any]) -> set[str]:
    return {next(iter(p)) if isinstance(p, dict) else str(p) for p in config.get("plugins") or []}


class PS402(_Check):
    "GitHub's About link points at the docs site (fix: `python3 ~/package_template/tools/link_docs_homepage.py --apply`)."

    @staticmethod
    def check(root: Any) -> bool | str | None:
        try:
            docs = tomllib.loads(_text(Path(str(root)) / "package.toml")).get("links", {})
        except tomllib.TOMLDecodeError:
            return None
        github, want = docs.get("github", ""), docs.get("docs", "")
        match = re.match(r"https://github\.com/([^/]+/[^/]+?)/?$", github)
        if not (match and want and shutil.which("gh")):
            return None  # offline, no gh, or no GitHub repo: nothing to check
        result = subprocess.run(["gh", "repo", "view", match.group(1), "--json", "homepageUrl"],
                                capture_output=True, text=True, timeout=60)
        if result.returncode != 0:
            return None
        have = json.loads(result.stdout).get("homepageUrl", "")
        if not have:
            return (f"GitHub About has no link; set it to {want} "
                    "(`python3 ~/package_template/tools/link_docs_homepage.py --apply <repo>` once the site is live).")
        return True  # a custom homepage (robotmsgs.com) is a deliberate pick, so any link passes


# ── PS5: Python packaging ────────────────────────────────────────────────────────────────────────────────────────


class PS501(_Check):
    "pyproject's `docs` dependency group pins what the template pins (every package's site looks the same)."

    @staticmethod
    def check(root: Any, standard: Standard) -> bool | str | None:
        rendered = _rendered(standard)
        if rendered is None:
            return None
        found = [p for p in ("pyproject.toml", "python/pyproject.toml") if (rendered / p).is_file()]
        if not found:
            return None
        group = lambda path: {  # noqa: E731
            re.sub(r"\s+", "", req.split("#")[0])
            for req in tomllib.loads(_text(path)).get("dependency-groups", {}).get("docs", [])
        }
        want, have = group(rendered / found[0]), group(Path(str(root)) / found[0])
        missing = sorted(want - have)
        return not missing or f"`{found[0]}` docs group lacks (or pins differently):\n{_bullets(missing)}"


class PS502(_Check):
    "LICENSE is the MIT license."

    @staticmethod
    def check(root: Any) -> bool | str:
        text = _text(Path(str(root)) / "LICENSE")
        return "MIT License" in text or "LICENSE is missing or not MIT."


ALL = (PS001, PS002, PS101, PS102, PS201, PS202, PS203, PS204, PS205, PS301, PS302, PS303, PS401, PS402, PS501, PS502)


def repo_review_checks() -> dict[str, _Check]:
    return {cls.__name__: cls() for cls in ALL}


def repo_review_families() -> dict[str, dict[str, Any]]:
    return {
        FAMILY: {
            "name": "Package standard (package_template)",
            "order": -10,
            "description": "The package compared with package_template rendered for its own answers.",
        }
    }
