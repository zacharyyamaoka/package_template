"""The docs checks (PD…): a fresh package fails exactly the "write your content" rules, and each way of leaving Zach's
docs preferences fails exactly its check.

    uv run --with copier --with pytest pytest -q tests/test_docs_checks.py
"""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

TEMPLATE = Path(__file__).resolve().parents[1]
# A package straight from the template has not written its content yet: these say so, and nothing else may fail.
UNWRITTEN = {"PD101", "PD102", "PD103", "PD202", "PD203"}


@pytest.fixture(scope="module")
def fresh(tmp_path_factory) -> Path:
    target = tmp_path_factory.mktemp("docs") / "pkg-docs"
    subprocess.run(["copier", "copy", "--trust", "--defaults", "--vcs-ref=HEAD", "-d", "name=pkg-docs",
                    "-d", "one_line=pkg-docs: text in → text out", str(TEMPLATE), str(target)],
                   check=True, capture_output=True)
    return target


def failures(root: Path) -> dict[str, str]:
    os.environ["PACKAGE_STANDARD_TEMPLATE"] = str(TEMPLATE)
    from repo_review.processor import process

    _, results = process(root, select={"PD"}, ignore={"PD901"})
    return {r.name: r.err_msg for r in results if r.result is False}


def test_a_fresh_package_fails_only_the_unwritten_content_rules(fresh):
    assert set(failures(fresh)) == UNWRITTEN


def _append(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text((path.read_text() if path.exists() else "") + text)


def _example(package: Path) -> Path:
    return next((package / "examples").glob("plot_01_*.py"))


GUIDE = "# Record a run\n\n![The run, recorded](../assets/hero.png)\n\n## Steps\n\n"


@pytest.mark.parametrize(
    ("check", "break_it", "message"),
    [
        ("PD201", lambda p: _append(p / "docs/how-to/record-a-run.md", "# Record a run\n\nWords only.\n"),
         "record-a-run.md"),
        ("PD204", lambda p: _append(p / "docs/how-to/record-a-run.md", GUIDE + "![](../assets/hero.png)\n"),
         "no alt text"),
        ("PD204", lambda p: _append(p / "docs/how-to/record-a-run.md", GUIDE + "![A plot](../assets/gone.png)\n"),
         "does not exist"),
        ("PD205", lambda p: _append(p / "docs/how-to/record-a-run.md", GUIDE + "See [scope](../explanation/nope.md).\n"),
         "nope.md"),
        ("PD301", lambda p: _example(p).write_text(_example(p).read_text().replace("===============\n", "", 1)),
         "title"),
        ("PD302", lambda p: _append(p / "examples/plot_02_prints.py", '"""\n02 · Prints\n===========\n\nText.\n"""\n'
                                    'print("hi")\n'), "plot_02_prints.py"),
        ("PD401", lambda p: _append(p / "docs/how-to/record-a-run.md",
                                    GUIDE + '=== "Table"\n\n    | a |\n\n=== "Source"\n\n    ```python\n    x = 1\n    ```\n'),
         "hand copy"),
        ("PD402", lambda p: _append(p / "docs/how-to/record-a-run.md", GUIDE + "```\nplain\n```\n"), "record-a-run.md"),
        ("PD403", lambda p: _append(_example(p), "\nb = 2\n"), "`b`"),
        ("PD501", lambda p: _append(p / "docs/how-to/record-a-run.md", GUIDE + "The joint turns 1.2 rad.\n"), "1.2 rad"),
        ("PD601", lambda p: _append(p / "docs/peps/0002-a-call.md",
                                    "---\nid: \"0002\"\ntitle: A call\nstatus: accepted\ndate: 2026-12-12\n"
                                    "decided_by: Zach\n---\n\n# 0002\n\n## Context\n\n## Decision\n"), "Options"),
    ],
)
def test_each_departure_fails_exactly_its_check(fresh, tmp_path, check, break_it, message):
    package = tmp_path / "pkg-docs"
    subprocess.run(["cp", "-a", str(fresh), str(package)], check=True)
    break_it(package)
    found = failures(package)
    assert set(found) - UNWRITTEN - {"PD103"} == {check}, found
    assert message in found[check]


def test_a_written_page_passes_the_rules_a_how_to_needs(fresh, tmp_path):
    """The good form of the same page: a picture first, alt text, live links, a language on every fence, degrees."""
    package = tmp_path / "pkg-docs"
    subprocess.run(["cp", "-a", str(fresh), str(package)], check=True)
    _append(package / "docs/how-to/record-a-run.md",
            GUIDE + "See [scope](../explanation/scope.md). The joint turns 69° (1.2 rad).\n\n```bash\nls\n```\n")
    assert set(failures(package)) == UNWRITTEN - {"PD103"}
