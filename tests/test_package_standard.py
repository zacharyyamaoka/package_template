"""The package-standard linter: a fresh package passes it, and each way of leaving the standard fails exactly its check.

    uv run --with copier --with pytest pytest -q tests/test_package_standard.py
"""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

TEMPLATE = Path(__file__).resolve().parents[1]
NETWORK_OR_SIBLINGS = {"PS303", "PS402"}   # need sibling repos / GitHub: covered by running it on real packages


@pytest.fixture(scope="module")
def fresh(tmp_path_factory) -> Path:
    target = tmp_path_factory.mktemp("lint") / "pkg-lint"
    subprocess.run(["copier", "copy", "--trust", "--defaults", "--vcs-ref=HEAD", "-d", "name=pkg-lint",
                    "-d", "one_line=pkg-lint: text in → text out", str(TEMPLATE), str(target)],
                   check=True, capture_output=True)
    return target


def failures(root: Path) -> dict[str, str]:
    os.environ["PACKAGE_STANDARD_TEMPLATE"] = str(TEMPLATE)
    from repo_review.processor import process

    _, results = process(root, select={"PS"}, ignore=NETWORK_OR_SIBLINGS)
    return {r.name: r.err_msg for r in results if r.result is False}


def test_a_fresh_package_meets_the_standard(fresh):
    assert failures(fresh) == {}


@pytest.mark.parametrize(
    ("check", "break_it", "message"),
    [
        ("PS201", lambda p: (p / "README.md").write_text(
            (p / "README.md").read_text().replace("## Built on", "## Install\n\npip\n\n## Built on")), "Install"),
        ("PS205", lambda p: (p / "README.md").write_text((p / "README.md").read_text() + "\nThanks!\n"), "Thanks!"),
        ("PS101", lambda p: (p / "docs/how-to/index.md").unlink(), "docs/how-to/index.md"),
        ("PS102", lambda p: (p / "tools/package_graph.py").write_text((p / "tools/package_graph.py").read_text() + "#\n"),
         "tools/package_graph.py"),
        ("PS502", lambda p: (p / "LICENSE").write_text("All rights reserved\n"), "MIT"),
        ("PS302", lambda p: (p / "package.toml").write_text(
            (p / "package.toml").read_text() + '\n[[built_on]]\nname = "pillow"\nkind = "stock"\n'), "pillow"),
        ("PS001", lambda p: (p / ".copier-answers.yml").unlink(), "copier-answers"),
    ],
)
def test_each_departure_fails_exactly_its_check(fresh, tmp_path, check, break_it, message):
    package = tmp_path / "pkg-lint"
    subprocess.run(["cp", "-a", str(fresh), str(package)], check=True)
    break_it(package)
    found = failures(package)
    assert set(found) == {check}, found
    assert message in found[check]
