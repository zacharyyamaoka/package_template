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
    # WHY (Zach, 2026-12-11, "A · Card"): decisions live in docs/peps and the README links there; no list in the README.
    assert "## Decisions" not in (first / "README.md").read_text(encoding="utf-8")
    for package, module in ((first, "pkg_a"), (second, "pkg_b")):
        site = package / "site"
        model = (site / "explanation" / "domain-model" / "index.html").read_text(encoding="utf-8")
        text = html.unescape(re.sub(r"<[^>]+>", "", model))
        assert "def hello(name: str) -> str: ..." in text and 'class="mermaid"' in model and "classDiagram" in model, \
            "the domain model is generated from the code, as Python stubs and as blocks"
        assert "language-python" in model or 'class="highlight"' in model, "the Python stubs are syntax-highlighted"
        home = (site / "index.html").read_text(encoding="utf-8")
        assert 'class="hero"' in home and 'class="mermaid"' in home, "the home page leads with a picture (system diagram)"
        for moved in ("In scope:", "Where to go next", "Quick start", "Built on", "Used by"):
            assert moved in home, f"the docs home carries {moved!r} (the README is only the cover)"
        hero = package / "docs" / "assets" / "hero.png"
        figure = package / "docs" / "gallery" / "images" / f"mkd_glr_plot_01_basics_001.png"
        assert hero.read_bytes() == figure.read_bytes(), "the docs build makes the first gallery figure the README hero"
        assert (site / "assets" / "hero.png").exists()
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


def readme_blocks(readme: str) -> list[str]:
    """The README's visible top-level blocks, in order (HTML comments and blank lines dropped)."""
    visible = re.sub(r"<!--.*?-->", "", readme, flags=re.S)
    return [block.strip() for block in re.split(r"\n\s*\n", visible) if block.strip()]


def test_readme_is_a_card(tmp_path):
    """README = cover page: title, hero, summary, links, Quick start, Built on, Used by, MIT. Nothing else.

    WHY (Zach, 2026-12-11: "really slim it down... most of the stuff should be in the documentation"; picked proposal
    "A · Card", reports/readme-proposals/A-card.md).
    """
    package = render(tmp_path, "pkg-r", '["python"]')
    readme = (package / "README.md").read_text(encoding="utf-8")
    assert re.findall(r"^## (.+)$", readme, re.M) == ["Quick start", "Built on", "Used by"]
    blocks = readme_blocks(readme)
    assert blocks[0] == "# pkg-r"
    assert re.fullmatch(r"!\[[^\]]+\]\(docs/assets/hero\.png\)", blocks[1]), "the hero image comes right after the title"
    assert blocks[2].startswith("**pkg-r: text in → text out**"), "then the bold one-line summary"
    assert all(word in blocks[3] for word in ("[Docs]", "[Gallery]", "[API]", "[Decisions]")), "then the links row"
    assert blocks[-1] == "MIT"
    assert readme.count("pip install") == 1
    assert len(readme.splitlines()) < 60, f"the default README is {len(readme.splitlines())} lines; keep it a card"
    assert (package / "docs" / "assets" / "hero.png").stat().st_size > 1000, "a new package ships the placeholder hero"
    assert "In scope:" in (package / "docs" / "explanation" / "scope.md").read_text(encoding="utf-8")


def fake_repo(folder: Path, name: str, *, pyproject: str | None = None, package_toml: str | None = None) -> Path:
    folder.mkdir(parents=True)
    if pyproject is not None:
        (folder / "pyproject.toml").write_text(pyproject, encoding="utf-8")
    if package_toml is not None:
        (folder / "package.toml").write_text(package_toml, encoding="utf-8")
    subprocess.run(["git", "init", "-q", "-b", "main", str(folder)], check=True)
    subprocess.run(["git", "-C", str(folder), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q",
                    "--allow-empty", "-m", "init"], check=True)
    return folder


def test_used_by_counts_pyproject_dependents_once_each(tmp_path):
    """Used by = package.toml built_on edges AND pyproject dependencies / extras / groups, names normalized, one row
    per repo (worktrees and lanes collapse).

    WHY (2026-12-11): robot_diagnostics' README said "no package uses this" while ~10 repos depended on it in their
    pyproject.toml only.
    """
    roots = tmp_path / "home"
    target = fake_repo(roots / "pkg_d", "pkg-d", pyproject='[project]\nname = "Pkg_D"\nversion = "0"\n',
                       package_toml='schema = "package/1"\nname = "pkg-d"\none_line = "d"\n')
    (target / "tools").mkdir()
    (target / "tools" / "package_graph.py").write_bytes((TEMPLATE / "template" / "tools" / "package_graph.py").read_bytes())
    (target / "README.md").write_text("# pkg-d\n\nd\n\n## Built on\n\n<!-- package-graph:built-on -->\n<!-- /package-graph:built-on -->\n\n"
                                      "## Used by\n\n<!-- package-graph:used-by -->\n<!-- /package-graph:used-by -->\n", encoding="utf-8")
    fake_repo(roots / "runtime-user", "", pyproject='[project]\nname = "runtime-user"\ndependencies = ["pkg.d[viz]>=0.1; python_version>\'3.10\'"]\n')
    fake_repo(roots / "extra_user", "", pyproject='[project]\nname = "extra-user"\n[project.optional-dependencies]\nanalysis = ["PKG-D"]\n')
    lanes = fake_repo(roots / "lanes-user", "", pyproject='[project]\nname = "lanes-user"\n')
    (lanes / "python").mkdir()
    (lanes / "python" / "pyproject.toml").write_text('[project]\nname = "lanes-user"\n[dependency-groups]\ndev = ["pkg_d", {include-group = "x"}]\n')
    (lanes / "pyproject.toml").unlink()
    fake_repo(roots / "toml-user", "", package_toml='schema = "package/1"\nname = "toml-user"\none_line = "t"\n'
              '[[built_on]]\nname = "pkg-d"\nfor = "the checks"\n')
    fake_repo(roots / "near-miss", "", pyproject='[project]\nname = "near-miss"\ndependencies = ["pkg-dx", "not-pkg-d"]\n')
    # A lane of runtime-user (`<repo>-<suffix>`, its git common dir is runtime-user's) is the same user, listed once.
    subprocess.run(["git", "-C", str(roots / "runtime-user"), "worktree", "add", "-q", str(roots / "runtime-user-lane")], check=True)
    (roots / "runtime-user-lane" / "pyproject.toml").write_text((roots / "runtime-user" / "pyproject.toml").read_text())
    # A lane of this very package is not a user of it.
    subprocess.run(["git", "-C", str(target), "worktree", "add", "-q", str(roots / "pkg_d-fix")], check=True)
    (roots / "pkg_d-fix" / "pyproject.toml").write_text('[project]\nname = "pkg-d-fix"\ndependencies = ["pkg-d"]\n')

    assert run(target, "python3", "tools/package_graph.py", "--write", "--roots", str(roots)).returncode == 0
    used_by = (target / "README.md").read_text(encoding="utf-8").split("## Used by")[1]
    for user, how in (("runtime-user", "dependency"), ("extra-user", "`analysis` extra"), ("lanes-user", "`dev` group"),
                      ("toml-user", "the checks")):
        assert used_by.count(user) == 1, f"{user} listed exactly once:\n{used_by}"
        assert how in used_by, f"{user}: {how!r}"
    assert "near-miss" not in used_by and "pkg-d-fix" not in used_by and "lane" not in used_by.replace("lanes-user", "")
    assert "| Part | Kind | Used for |" in used_by, "Used by is a table, the same columns as Built on (Zach, 2026-12-11)"


def test_template_used_by_lists_every_generated_package_once(tmp_path):
    """The template's own README "Used by": each package registers itself by its `.copier-answers.yml` (Zach,
    2026-12-11: "all the repos using the stock repo should ... register themselves on my stock repo page")."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("template_users", TEMPLATE / "tools" / "template_users.py")
    users_module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(users_module)
    home = tmp_path / "home"
    answers = "_commit: abc1234\n_src_path: gh:zacharyyamaoka/package_template\nkind: driver\nname: pkg-x\none_line: x in, y out\n"
    fake_repo(home / "pkg_x", "", package_toml='schema = "package/1"\nname = "pkg-x"\none_line = "x in, y out"\n')
    (home / "pkg_x" / ".copier-answers.yml").write_text(answers)
    subprocess.run(["git", "-C", str(home / "pkg_x"), "worktree", "add", "-q", str(home / "pkg_x-lane")], check=True)
    (home / "pkg_x-lane" / ".copier-answers.yml").write_text(answers)
    fake_repo(home / "other", "", pyproject='[project]\nname = "other"\n')
    (home / "other" / ".copier-answers.yml").write_text("_src_path: gh:someone/else\nname: other\n")
    rows = users_module.users([home])
    assert [row["name"] for row in rows] == ["pkg-x"], rows
    assert rows[0]["kind"] == "driver" and rows[0]["commit"] == "abc1234"
    assert users_module.table(rows).startswith("| Part | Kind | What it is | Template |")


def test_links_use_the_snake_case_repo_name(tmp_path):
    """GitHub repos are snake_case while distributions are kebab: links built from the kebab name 404'd (2026-12-11)."""
    package = render(tmp_path, "pkg-snake", "[python]")
    for path in ("README.md", "mkdocs.yml", "package.toml"):
        text = (package / path).read_text(encoding="utf-8")
        assert "github.com/zacharyyamaoka/pkg_snake" in text or "github.io/pkg_snake" in text, path
        assert "github.com/zacharyyamaoka/pkg-snake" not in text and "github.io/pkg-snake" not in text, path
