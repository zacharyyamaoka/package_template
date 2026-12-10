"""Render the template the way a new package would, then hold the generated package to its own checks:
its tests, the package-graph check (Built on and Used by both ways), and a --strict docs build.

    uv run --with copier --with pytest pytest -q tests/        (slow: installs the docs stack once)
"""

from __future__ import annotations

import html
import os
import re
import subprocess
from pathlib import Path

TEMPLATE = Path(__file__).resolve().parents[1]


def render(root: Path, name: str, languages: str, built_on: str = "") -> Path:
    target = root / name
    subprocess.run(["copier", "copy", "--trust", "--defaults", "--vcs-ref=HEAD", "-d", f"name={name}",
                    "-d", f"one_line={name}: text in → text out", "-d", f"languages={languages}",
                    str(TEMPLATE), str(target)], check=True, capture_output=True)
    if built_on:
        with (target / "package.toml").open("a", encoding="utf-8") as manifest:
            manifest.write(built_on)
    return target


def run(cwd: Path, *command: str) -> subprocess.CompletedProcess:
    return subprocess.run(command, cwd=cwd, capture_output=True, text=True,
                          env={**os.environ, "NO_MKDOCS_2_WARNING": "1", "VIRTUAL_ENV": ""})


def test_generated_packages_pass_their_own_checks(tmp_path):
    first = render(tmp_path, "pkg-a", '["python","js"]')
    second = render(tmp_path, "pkg-b", '["python"]',
                    '\n[[built_on]]\nname = "pkg-a"\nkind = "ours"\nfor = "the shouting"\n')
    assert (first / "js" / "package.json").exists() and not (second / "js").exists()
    assert not (first / "cpp").exists(), "a lane that was not asked for is not rendered"
    # WHY (Zach, 2026-12-10): one language = files at the root; a second language turns on the python/ js/ lanes.
    assert (first / "python" / "src" / "pkg_a").is_dir() and not (first / "src").exists()
    assert (second / "src" / "pkg_b").is_dir() and not (second / "python").exists()
    assert not any(path.is_symlink() for path in second.rglob("*")), "the template's links become real files"
    for package in (first, second):
        project = "python" if (package / "python").is_dir() else "."
        assert run(package, "python3", "tools/package_graph.py", "--write", "--roots", str(tmp_path)).returncode == 0
        graph = run(package, "python3", "tools/package_graph.py", "--check")
        assert graph.returncode == 0, graph.stderr
        tests = run(package, "uv", "run", "--project", project, "--group", "dev", "pytest", "-q", f"{project}/tests")
        assert tests.returncode == 0, tests.stdout + tests.stderr
        docs = run(package, "uv", "run", "--project", project, "--group", "docs", "mkdocs", "build", "--strict")
        assert docs.returncode == 0, docs.stdout[-2000:] + docs.stderr[-2000:]
    decisions = Path.home() / "zach_brain" / "Settings" / "Scripts" / "decisions.py"
    for package in (first, second):
        agents = (package / "AGENTS.md").read_text(encoding="utf-8")
        assert "<!-- decisions:begin -->" in agents, "the decisions block is generated into AGENTS.md"
        if decisions.exists():
            lint = run(package, "python3", str(decisions), "check", str(package))
            assert lint.returncode == 0, lint.stdout + lint.stderr
        site = (package / "site" / "peps" / "index.html").read_text(encoding="utf-8")
        assert "0001" in site and "follows the package standard" in site, "the Decisions page lists the records"
    assert "0001 · pkg-a follows the package standard" in (first / "README.md").read_text(encoding="utf-8")
    for package, module in ((first, "pkg_a"), (second, "pkg_b")):
        site = package / "site"
        model = (site / "explanation" / "domain-model" / "index.html").read_text(encoding="utf-8")
        text = html.unescape(re.sub(r"<[^>]+>", "", model))
        assert "def hello(name: str) -> str: ..." in text and 'class="mermaid"' in model and "classDiagram" in model, \
            "the domain model is generated from the code, as Python stubs and as blocks"
        assert "language-python" in model or 'class="highlight"' in model, "the Python stubs are syntax-highlighted"
        home = (site / "index.html").read_text(encoding="utf-8")
        assert 'class="hero"' in home and 'class="mermaid"' in home, "the home page leads with a picture (system diagram)"
        assert "panzoom-box" in home, "diagrams and images can be opened full screen and zoomed"
        assert "stylesheets/extra.css" in home and (site / "stylesheets" / "extra.css").exists()
        assert "--md-code-bg-color" in (site / "stylesheets" / "extra.css").read_text(encoding="utf-8"), \
            "gallery output uses Material's code colours (readable in dark mode)"
    used_by = (first / "README.md").read_text(encoding="utf-8").split("## Used by")[1]
    assert "pkg-b" in used_by and "the shouting" in used_by, "Used by is the reverse of the other package's built_on"


def test_gallery_cards_show_a_picture(tmp_path):
    """Every gallery card shows the example's real figure, never the placeholder; thumbnails are not pan & zoom boxes.

    WHY (Zach, /rate bad 2026-12-10: "please ensure that all the gallery thumbnails show something sensible").
    """
    package = render(tmp_path, "pkg-g", '["python"]')
    docs = run(package, "uv", "run", "--project", ".", "--group", "docs", "mkdocs", "build", "--strict")
    assert docs.returncode == 0, docs.stdout[-2000:] + docs.stderr[-2000:]
    index = (package / "site" / "gallery" / "index.html").read_text(encoding="utf-8")
    assert 'class="pz-ignore"' in index and "panzoom-box" not in index, "cards are links, not zoom boxes"
    assert (package / "docs" / "gallery" / "images" / "mkd_glr_plot_01_basics_001.png").exists()
    # The ruler goes red: an example that only prints fails the strict build, naming itself.
    (package / "examples" / "plot_02_text_only.py").write_text('"""\n02 · Only text\n===============\n\nPrints.\n"""\nprint("hi")\n')
    docs = run(package, "uv", "run", "--project", ".", "--group", "docs", "mkdocs", "build", "--strict")
    assert docs.returncode != 0 and "plot_02_text_only" in docs.stdout + docs.stderr


def test_graph_check_goes_red_when_built_on_drifts(tmp_path):
    package = render(tmp_path, "pkg-c", '["python"]')
    assert run(package, "python3", "tools/package_graph.py", "--check").returncode == 0
    with (package / "package.toml").open("a", encoding="utf-8") as manifest:
        manifest.write('\n[[built_on]]\nname = "numpy"\nkind = "stock"\nfor = "arrays"\n')
    assert run(package, "python3", "tools/package_graph.py", "--check").returncode == 1
