"""The `standard` fixture: package_template rendered for this package, the yardstick every check compares against.

Where the template comes from: $PACKAGE_STANDARD_TEMPLATE (a local checkout or a git URL), default the GitHub repo.
Which version: $PACKAGE_STANDARD_REF = "latest" (default: the template's newest commit, i.e. "is this the standard
today?") or "pinned" (the commit in the package's .copier-answers.yml: "is this the standard it says it follows?" —
what CI uses, so a template change never turns every package's CI red at once).
"""
from __future__ import annotations

import functools
import os
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

DEFAULT_TEMPLATE = "https://github.com/zacharyyamaoka/package_template"
_MADE: list[Path] = []   # temp dirs this process made (cleanup removes only these)


@dataclass(frozen=True)
class Standard:
    """The template rendered for one package, plus what is known about the package's template version."""

    rendered: Path | None          # None when rendering failed; `error` says why
    answers: dict[str, Any]        # the package's copier answers ({} if it has none)
    answers_from: str              # ".copier-answers.yml" or "package.toml (no answers file)"
    ref: str                       # template commit the yardstick was rendered at
    latest: str                    # template's newest commit
    pinned: str                    # the package's _commit ("" if none)
    behind: int | None             # commits the pinned version is behind latest (None if unknown)
    error: str = ""
    owned: tuple[str, ...] = field(default=())


def _read_yaml(path: Path) -> dict[str, Any]:
    try:
        return yaml.safe_load(path.read_text()) or {}
    except (OSError, yaml.YAMLError):
        return {}


def _answers_for(root: Path) -> tuple[dict[str, Any], str]:
    answers_file = root / ".copier-answers.yml"
    if answers_file.is_file():
        return _read_yaml(answers_file), ".copier-answers.yml"
    # A package that adopted the standard by hand: rebuild the answers from what it says about itself.
    import tomllib

    try:
        facts = tomllib.loads((root / "package.toml").read_text())
    except (OSError, tomllib.TOMLDecodeError):
        facts = {}
    answers = {"name": facts.get("name") or root.name, "one_line": facts.get("one_line", "")}
    if facts.get("languages"):
        answers["languages"] = facts["languages"]
    return answers, "package.toml (no .copier-answers.yml)"


def _git(*args: str, cwd: Path | None = None) -> str:
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=True).stdout.strip()


@functools.cache
def _template_checkout() -> Path:
    """A local git checkout of the template (the given one, or a fresh partial clone, made once per process)."""
    source = os.environ.get("PACKAGE_STANDARD_TEMPLATE", DEFAULT_TEMPLATE)
    if source.startswith("gh:"):
        source = "https://github.com/" + source[3:]
    if Path(source).expanduser().is_dir():
        return Path(source).expanduser()
    clone = Path(tempfile.mkdtemp(prefix="package-standard-template-"))
    _MADE.append(clone)
    _git("clone", "-q", "--filter=blob:none", source, str(clone))
    return clone


@functools.cache
def _render(checkout: Path, ref: str, answers_items: tuple[tuple[str, str], ...]) -> Path:
    from copier import run_copy

    made = Path(tempfile.mkdtemp(prefix="package-standard-render-"))
    _MADE.append(made)
    out = made / "package"
    data = {key: yaml.safe_load(value) for key, value in answers_items}
    run_copy(
        str(checkout), str(out), data=data, defaults=True, unsafe=True, skip_tasks=True, quiet=True,
        # WHY None for the working tree of a local checkout: the template's own tests lint against the template as edited.
        vcs_ref=None if ref == "WORKTREE" else ref,
    )
    return out


def standard(root: Any) -> Standard:
    """Fixture: the template rendered with this package's answers (see module docstring)."""
    root = Path(str(root))
    answers, answers_from = _answers_for(root)
    pinned = str(answers.get("_commit", "") or "")
    try:
        checkout = _template_checkout()
        latest = _git("rev-parse", "--short", "HEAD", cwd=checkout)
        dirty = bool(_git("status", "--porcelain", cwd=checkout))  # copier treats any change as dirty
        behind = None
        if pinned:
            try:
                behind = int(_git("rev-list", "--count", f"{pinned}..HEAD", cwd=checkout))
            except subprocess.CalledProcessError:
                behind = None
        mode = os.environ.get("PACKAGE_STANDARD_REF", "latest")
        if mode == "pinned" and pinned:
            ref = pinned
        else:
            ref = "WORKTREE" if dirty else latest
        data = tuple(sorted((k, yaml.safe_dump(v)) for k, v in answers.items() if not str(k).startswith("_")))
        rendered = _render(checkout, ref, data)
        return Standard(rendered, answers, answers_from, ref, latest, pinned, behind)
    except Exception as error:  # noqa: BLE001 — every check then skips with this reason instead of crashing the run
        return Standard(None, answers, answers_from, "", "", pinned, None, error=f"{type(error).__name__}: {error}")


def cleanup() -> None:
    """Remove the temp renders (the CLI calls it at exit)."""
    while _MADE:
        shutil.rmtree(_MADE.pop(), ignore_errors=True)
