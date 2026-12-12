"""The docs checks (family "package-docs", ids PD…): the package's docs site holds to Zach's stated docs preferences.

The package checks (PS…) ask "is the machinery there?"; these ask "is the content written the way he wants it?". Each
rule quotes the preference it enforces, so a failure explains itself. They read the docs *sources* (docs/*.md,
examples/plot_*.py), so they run in seconds without building the site; PD901 builds it (`--build`).
"""
from __future__ import annotations

import ast
import functools
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

import yaml

from .fixtures import Standard

FAMILY = "package-docs"
DOCS = "https://github.com/zacharyyamaoka/package_template#the-package-standard-linter"

# Pages written by a hook or generator at build time: what they hold is the code's, not prose to lint.
GENERATED = {"explanation/domain-model.md", "explanation/graph.md", "peps/index.md", "reference/index.md"}
# A list of what is in and out of scope is the clearest form of that page; it has nothing to draw.
NO_PICTURE = {"explanation/scope.md"}
PICTURE = re.compile(
    r"!\[[^\]]*\]\([^)]+\)"            # ![alt](image)
    r"|<img\b|<video\b|<iframe\b"       # raw media
    r"|^\s*```\s*mermaid"               # a Mermaid diagram
    r"|--8<--\s*\"[^\"]*\.(?:svg|png|html)\""  # a snippet-included figure
    r"|--8<--\s*\"README\.md:hero\"",
    re.M,
)
IMAGE_LINK = re.compile(r"!\[([^\]]*)\]\(\s*<?([^)\s>]+)>?[^)]*\)")
MD_LINK = re.compile(r"(?<!!)\[[^\]]+\]\(\s*<?([^)\s>#]+\.md)(#[^)\s>]*)?>?[^)]*\)")
TODO = re.compile(r"\bTODO\b")
RADIANS = re.compile(r"(?<![\w.])-?\d+(?:\.\d+)?\s*(?:m?rad)\b(?!/)")
DEGREES_NEAR = re.compile(r"deg|°")


class _Check:
    family = FAMILY
    url = DOCS
    requires: set[str] = set()


def _docs(root: Any) -> Path:
    return Path(str(root)) / "docs"


def _text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return ""


def _pages(root: Any) -> dict[str, str]:
    """Every hand-written docs page (relative path → text): not generated pages, not the built gallery."""
    docs = _docs(root)
    if not docs.is_dir():
        return {}
    pages = {}
    for path in sorted(docs.rglob("*.md")):
        rel = path.relative_to(docs).as_posix()
        if rel.startswith("gallery/") or rel in GENERATED:
            continue
        pages[rel] = _text(path)
    return pages


def _prose(markdown: str) -> str:
    """The page with fenced code, inline code, HTML comments and frontmatter blanked (line numbers kept)."""
    markdown = re.sub(r"\A---\n.*?\n---\n", lambda m: "\n" * m.group(0).count("\n"), markdown, flags=re.S)
    markdown = re.sub(r"<!--.*?-->", lambda m: "\n" * m.group(0).count("\n"), markdown, flags=re.S)
    out, fence = [], None
    for line in markdown.splitlines():
        stripped = line.lstrip()
        marker = re.match(r"(`{3,}|~{3,})", stripped)
        if fence is None and marker:
            fence = marker.group(1)
            out.append("")
            continue
        if fence is not None:
            if stripped.startswith(fence):
                fence = None
            out.append("")
            continue
        out.append(re.sub(r"`[^`]*`", "", line))
    return "\n".join(out)


def _lead(markdown: str) -> str:
    """The page up to its first `##` section: what a reader sees before scrolling."""
    body = re.sub(r"\A---\n.*?\n---\n", "", markdown, flags=re.S)
    match = re.search(r"^## ", body, re.M)
    return body[: match.start()] if match else body


def _bullets(items: list[str]) -> str:
    return "\n".join(f"- {item}" for item in items)


def _examples(root: Any) -> list[Path]:
    base = Path(str(root))
    for folder in (base / "examples", base / "python" / "examples"):
        if folder.is_dir():
            return sorted(p for p in folder.glob("*.py") if p.name != "__init__.py")
    return []


# ── PD1: the pages are written, not the template's stubs ────────────────────────────────────────────────────────


class PD101(_Check):
    "No docs page still holds the template's `TODO` placeholders (write the page, or delete the line)."

    @staticmethod
    def check(root: Any) -> bool | str | None:
        found = [f"`docs/{rel}`:{text[: m.start()].count(chr(10)) + 1}"
                 for rel, text in _pages(root).items() for m in TODO.finditer(_prose(text))]
        return not found or f"Unfilled placeholders:\n{_bullets(found[:20])}"


class PD102(_Check):
    "Hand-written explanation pages are this package's own words, not the template's starter text."

    @staticmethod
    def check(root: Any, standard: Standard) -> bool | str | None:
        rendered = standard.rendered
        if rendered is None:
            return None
        same = []
        for path in sorted((rendered / "docs").rglob("*.md")):
            rel = path.relative_to(rendered / "docs").as_posix()
            # Index pages and generated pages are template machinery; the rest are seeds the package must grow.
            if rel in GENERATED or rel.endswith("index.md") or rel.startswith(("peps/", "gallery/")):
                continue
            mine = _docs(root) / rel
            if mine.is_file() and _text(mine).strip() == _text(path).strip():
                same.append(f"`docs/{rel}`")
        return not same or f"Still the template's starter page, word for word:\n{_bullets(same)}"


class PD103(_Check):
    "How-to has at least one guide (`docs/how-to/<goal>.md`), one goal per page, titled with the goal."

    @staticmethod
    def check(root: Any) -> bool | str | None:
        folder = _docs(root) / "how-to"
        if not folder.is_dir():
            return None  # PS101 reports the missing folder
        guides = [p for p in folder.glob("*.md") if p.name != "index.md"]
        return bool(guides) or ("`docs/how-to/` has only its index. Add a page per goal a reader comes with "
                                "(\"Record a run\", \"Add a new motor\"), steps plus a picture of the result.")


# ── PD2: show, don't tell ────────────────────────────────────────────────────────────────────────────────────────


class PD201(_Check):
    "Every page that explains something leads with a picture (image, video or Mermaid) before its first `##`."
    why = 'Zach, 2026-12-10: "A picture is worth 1000 words, wherever possible include diagrams, videos, images".'

    @staticmethod
    def check(root: Any) -> bool | str | None:
        bare = [
            f"`docs/{rel}`" for rel, text in _pages(root).items()
            if rel.startswith(("explanation/", "how-to/", "tutorial/"))
            and not rel.endswith("index.md")
            and rel not in NO_PICTURE
            and not PICTURE.search(_lead(text))
        ]
        if (_docs(root) / "index.md").is_file() and not PICTURE.search(_lead(_text(_docs(root) / "index.md"))):
            bare.insert(0, "`docs/index.md` (the home page's hero)")
        return not bare or f"No picture before the first section:\n{_bullets(bare)}"


class PD202(_Check):
    "`system.md` and `contract.md` draw this package's real parts and contract, not the template's placeholder diagram."

    @staticmethod
    def check(root: Any, standard: Standard) -> bool | str | None:
        system = _docs(root) / "explanation" / "system.md"
        if system.is_file() and not PICTURE.search(_text(system)):
            return "`docs/explanation/system.md` has no diagram: add a Mermaid flowchart of the parts and the data flow."
        if standard.rendered is None:
            return None
        fence = re.compile(r"```mermaid\n(.*?)```", re.S)
        stale = []
        for page in ("explanation/system.md", "explanation/contract.md"):
            template = {block.strip() for block in fence.findall(_text(standard.rendered / "docs" / page))}
            mine = {block.strip() for block in fence.findall(_text(_docs(root) / page))}
            if template & mine:
                stale.append(f"`docs/{page}`")
        return not stale or f"Still the template's placeholder diagram (redraw it with the real parts):\n{_bullets(stale)}"


class PD203(_Check):
    "The hero (`docs/assets/hero.png`) is a picture of the real thing, not the template's \"no figure yet\" placeholder."

    @staticmethod
    def check(root: Any, standard: Standard) -> bool | str | None:
        mine = _docs(root) / "assets" / "hero.png"
        if standard.rendered is None or not mine.is_file():
            return None
        placeholder = standard.rendered / "docs" / "assets" / "hero.png"
        if placeholder.is_file() and placeholder.read_bytes() == mine.read_bytes():
            return ("`docs/assets/hero.png` is still the placeholder. Make the first gallery example "
                    "(`examples/plot_01_*.py`) draw a figure, build the docs once and commit the refreshed hero.")
        return True


class PD204(_Check):
    "Every image in the docs exists and has alt text (it is what a reader hears and what shows if the file is missing)."

    @staticmethod
    def check(root: Any) -> bool | str | None:
        problems = []
        docs = _docs(root)
        for rel, text in _pages(root).items():
            for match in IMAGE_LINK.finditer(_prose(text)):
                alt, target = match.group(1).strip(), match.group(2)
                line = text[: match.start()].count("\n") + 1
                if not alt:
                    problems.append(f"`docs/{rel}`:{line} `{target}` has no alt text")
                if re.match(r"[a-z]+:|/|#", target) or "gallery/" in target:
                    continue  # external, absolute, or built by the gallery
                if not (docs / rel).parent.joinpath(target.split("#")[0]).resolve().exists():
                    problems.append(f"`docs/{rel}`:{line} `{target}` does not exist")
        return not problems or _bullets(problems[:20])


class PD205(_Check):
    "Every link to another docs page resolves (a moved page leaves no dead link)."

    @staticmethod
    def check(root: Any) -> bool | str | None:
        dead = []
        docs = _docs(root)
        for rel, text in _pages(root).items():
            for match in MD_LINK.finditer(_prose(text)):
                target = match.group(1)
                if re.match(r"[a-z]+:", target) or target.lstrip("./").startswith("gallery/"):
                    continue  # external, or the gallery (built from the examples at docs time)
                if not (docs / rel).parent.joinpath(target).resolve().is_file():
                    line = text[: match.start()].count("\n") + 1
                    dead.append(f"`docs/{rel}`:{line} → `{target}`")
        return not dead or f"Dead links:\n{_bullets(dead[:20])}"


# ── PD3: the gallery and tutorial ────────────────────────────────────────────────────────────────────────────────


class PD301(_Check):
    "Gallery examples are `plot_01_…`, `plot_02_…` in reading order, each opening with a title (`===`) and a caption."
    why = 'Zach (template note): "use cases that goes from simple to more complex".'

    @staticmethod
    def check(root: Any) -> bool | str | None:
        examples = [p for p in _examples(root) if p.name.startswith("plot_")]
        if not examples:
            return "No gallery examples (`examples/plot_01_*.py`): the tutorial and the hero both come from them."
        problems = []
        for path in examples:
            if not path.name.startswith("plot_"):
                continue  # not a gallery example (00_vendor_only.py, hardware scripts): the gallery never runs it
            if not re.match(r"plot_\d{2}_\w+\.py$", path.name):
                problems.append(f"`{path.name}`: name it `plot_NN_<what>.py` so it sorts in reading order")
                continue
            try:
                doc = ast.get_docstring(ast.parse(_text(path))) or ""
            except SyntaxError:
                problems.append(f"`{path.name}`: does not parse")
                continue
            lines = [line for line in doc.splitlines()]
            if len(lines) < 2 or not re.fullmatch(r"=+", lines[1].strip()):
                problems.append(f"`{path.name}`: docstring needs a title line underlined with `===`")
            elif not any(line.strip() for line in lines[2:]):
                problems.append(f"`{path.name}`: docstring has a title but no caption saying what the picture shows")
        numbers = [int(p.name[5:7]) for p in examples if re.match(r"plot_\d{2}_", p.name)]
        first = min(numbers, default=1)   # plot_00_at_a_glance is a fair opener; 01 is the default
        if numbers and (first > 1 or sorted(numbers) != list(range(first, first + len(numbers)))):
            problems.append(f"numbers {sorted(numbers)} should run 01, 02, … with no gaps or repeats (reading order)")
        return not problems or _bullets(problems)


class PD302(_Check):
    "Every gallery example draws a picture of its real result (a card that only prints shows a placeholder)."
    why = 'Zach, /rate bad 2026-12-10: "please ensure that all the gallery thumbnails show something sensible".'

    @staticmethod
    def check(root: Any) -> bool | str | None:
        draws = re.compile(r"\bplt\.|matplotlib|\.savefig\(|\bimshow\(|PIL|Image\.|plotly|\.show\(\)")
        silent = [f"`{p.name}`" for p in _examples(root)
                  if p.name.startswith("plot_") and not draws.search(_text(p))]
        return not silent or f"Examples that draw nothing (no matplotlib / image output):\n{_bullets(silent)}"


# ── PD4: code shown in the docs is the code ──────────────────────────────────────────────────────────────────────


class PD401(_Check):
    'Code shown in a `=== "Source"` tab is pulled from the file (`--8<--`), and no heading sits inside a tab.'
    why = 'Zach, 2026-12-10: "lets do the tabs and where appropriate and helpful you can also add source link on the rows".'

    @staticmethod
    def check(root: Any) -> bool | str | None:
        problems = []
        for rel, text in _pages(root).items():
            lines = text.splitlines()
            for at, line in enumerate(lines):
                tab = re.match(r'^(\s*)=== "([^"]+)"', line)
                if not tab:
                    continue
                indent = len(tab.group(1))
                body = []
                for following in lines[at + 1:]:
                    if following.strip() and len(following) - len(following.lstrip()) <= indent:
                        break
                    body.append(following)
                if any(re.match(r"\s+#{1,6} ", b) for b in body):
                    problems.append(f"`docs/{rel}`:{at + 1} heading inside tab \"{tab.group(2)}\"")
                if tab.group(2).lower() == "source" and "--8<--" not in "\n".join(body):
                    problems.append(f"`docs/{rel}`:{at + 1} Source tab is a hand copy: pull the lines with `--8<--`")
        return not problems or _bullets(problems[:20])


class PD402(_Check):
    "Every code block names its language, so it is syntax-highlighted."
    why = 'Zach, /rate bad 2026-12-10: "make sure you\'re adding syntax highlighting to all your Python code from now on".'

    @staticmethod
    def check(root: Any) -> bool | str | None:
        bare = []
        for rel, text in _pages(root).items():
            fence = None
            for number, line in enumerate(text.splitlines(), 1):
                stripped = line.lstrip()
                marker = re.match(r"(`{3,}|~{3,})\s*(\S*)", stripped)
                if fence is None and marker:
                    fence = marker.group(1)
                    if not marker.group(2):
                        bare.append(f"`docs/{rel}`:{number}")
                elif fence is not None and stripped.startswith(fence) and not stripped[len(fence):].strip():
                    fence = None
        return not bare or f"Code blocks with no language (write ```python, ```bash, ```text …):\n{_bullets(bare[:20])}"


# Names that say nothing in the domain (Zach, 2026-07-22: "a pet peeve of mine are these random letters that don't
# mean anything in the domain"; 2026-12-04: "I don't know what dep stands for"). Loop counters and coordinates pass.
# q / qd / qdd are robotics' joint position / velocity / acceleration: the domain's own names.
ALLOWED_SHORT = set("ijkntxyzq_") | {"qd", "qdd", "dt"}
BANNED = {"dep", "tt", "st", "hs", "cfg", "res", "tmp", "obj", "val", "arr", "lst", "dct", "fn", "cb", "ctx", "mgr"}


class PD403(_Check):
    "Gallery examples use domain names, never meaningless letters or abbreviations (`a`, `b`, `dep`, `tt`)."
    why = 'Zach, 2026-07-22: "a pet peeve of mine are these random letters that don\'t mean anything in the domain".'

    @staticmethod
    def check(root: Any) -> bool | str | None:
        found = []
        for path in _examples(root):
            try:
                tree = ast.parse(_text(path))
            except SyntaxError:
                continue
            names = set()
            for node in ast.walk(tree):
                if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
                    names.add((node.id, node.lineno))
                elif isinstance(node, ast.arg):
                    names.add((node.arg, node.lineno))
            for name, line in sorted(names, key=lambda item: item[1]):
                if name in ALLOWED_SHORT:
                    continue
                if len(name) == 1 or name.lower() in BANNED:
                    found.append(f"`{path.name}`:{line} `{name}`")
        return not found or f"Names that say nothing in the domain:\n{_bullets(found[:25])}"


# ── PD5: units and words ─────────────────────────────────────────────────────────────────────────────────────────


class PD501(_Check):
    "Angles are shown in degrees: a value in rad carries its degrees beside it (`57° (1 rad)`)."
    why = 'Zach, 2026-11-11: "Please share all values in deg going forward. Degs are easier for me to see at a glance."'

    @staticmethod
    def check(root: Any) -> bool | str | None:
        found = []
        for rel, text in _pages(root).items():
            prose = _prose(text)
            for match in RADIANS.finditer(prose):
                around = prose[max(0, match.start() - 40): match.end() + 40]
                if not DEGREES_NEAR.search(around):
                    line = prose[: match.start()].count("\n") + 1
                    found.append(f"`docs/{rel}`:{line} `{match.group(0).strip()}`")
        for path in _examples(root):
            for number, line in enumerate(_text(path).splitlines(), 1):
                label = re.search(r"set_[xy]?label\(|set_title\(|\b(?:xlabel|ylabel|title)\(", line)
                if label and re.search(r"\bm?rad\b(?!/)", line[label.end():]) and not DEGREES_NEAR.search(line):
                    found.append(f"`{path.name}`:{number} plot label in radians")
        return not found or f"Angles in radians with no degrees beside them:\n{_bullets(found[:20])}"


# ── PD6: decisions ───────────────────────────────────────────────────────────────────────────────────────────────


class PD601(_Check):
    "Each decision record has its frontmatter (id, title, status, date, decided_by) and Context, Options, Decision."
    why = 'Zach, 2026-12-10: "I want to make decisions decison first class tracked in all my packages."'

    @staticmethod
    def check(root: Any) -> bool | str | None:
        folder = _docs(root) / "peps"
        if not folder.is_dir():
            return None
        problems = []
        records = sorted(p for p in folder.glob("*.md") if re.match(r"\d{4}-", p.name))
        if not records:
            return "No decision records: `docs/peps/0001-*.md` (adopting the standard) is the first."
        for path in records:
            text = _text(path)
            meta = {}
            if text.startswith("---"):
                try:
                    meta = yaml.safe_load(text.split("---", 2)[1]) or {}
                except yaml.YAMLError:
                    meta = {}
            missing = [k for k in ("id", "title", "status", "date", "decided_by") if not meta.get(k)]
            if missing:
                problems.append(f"`{path.name}`: frontmatter lacks {', '.join(missing)}")
            elif str(meta["id"]).zfill(4) != path.name[:4]:
                problems.append(f"`{path.name}`: id {meta['id']!r} does not match the file number")
            sections = re.findall(r"^## (.+)$", text, re.M)
            lacking = [s for s in ("Context", "Options", "Decision") if not any(h.startswith(s) for h in sections)]
            if lacking:
                problems.append(f"`{path.name}`: lacks section(s) {', '.join(lacking)}")
        return not problems or _bullets(problems)


# ── PD9: the site builds ─────────────────────────────────────────────────────────────────────────────────────────


class PD901(_Check):
    "`mkdocs build --strict` passes: every example runs and draws, every snippet resolves (only with `--build`)."

    @staticmethod
    def check(root: Any) -> bool | str | None:
        if os.environ.get("PACKAGE_STANDARD_BUILD") != "1" or not shutil.which("uv"):
            return None
        base = Path(str(root))
        project = base / "python" if (base / "python" / "pyproject.toml").is_file() else base
        site = Path(os.environ.get("TMPDIR", "/tmp")) / f"package-standard-site-{os.getpid()}-{base.name}"
        try:
            result = subprocess.run(
                ["uv", "run", "--quiet", "--project", str(project), "--group", "docs",
                 "mkdocs", "build", "--strict", "--site-dir", str(site)],
                cwd=base, capture_output=True, text=True, timeout=1800,
                env={**os.environ, "NO_MKDOCS_2_WARNING": "1", "NO_COLOR": "1"},
            )
        except subprocess.TimeoutExpired:
            return "`mkdocs build --strict` took over 30 min."
        finally:
            shutil.rmtree(site, ignore_errors=True)
        if result.returncode == 0:
            return True
        output = re.sub(r"\x1b\[[0-9;]*m", "", result.stdout + result.stderr)
        lines = [line for line in output.splitlines() if line.startswith(("WARNING", "ERROR"))]
        return "`mkdocs build --strict` fails:\n" + _bullets([f"`{line.strip()[:200]}`" for line in lines[:15]])


ALL = (PD101, PD102, PD103, PD201, PD202, PD203, PD204, PD205, PD301, PD302, PD401, PD402, PD403, PD501,
       PD601, PD901)


def _with_why(cls: type[_Check]) -> _Check:
    """The check, its failure message ending with the preference it enforces (so a failure explains itself)."""
    why = getattr(cls, "why", "")
    original = cls.check

    @functools.wraps(original)   # repo-review reads the fixtures a check wants from its signature
    def check(*args: Any, **kwargs: Any) -> bool | str | None:
        result = original(*args, **kwargs)
        return f"{result}\n\nWhy: {why}" if isinstance(result, str) and why else result

    return type(cls.__name__, (cls,), {"check": staticmethod(check), "__doc__": cls.__doc__})()


def repo_review_checks() -> dict[str, _Check]:
    return {cls.__name__: _with_why(cls) for cls in ALL}


def repo_review_families() -> dict[str, dict[str, Any]]:
    return {
        FAMILY: {
            "name": "Docs (Zach's docs preferences)",
            "order": -9,
            "description": "The docs site's content: written, shown not told, code pulled from code, degrees.",
        }
    }
