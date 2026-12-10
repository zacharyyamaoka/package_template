"""A generated driver package's docs build --strict, and its gallery cards show the firmware twin's real result.

WHY (Zach, /rate bad 2026-12-10: "please ensure that all the gallery thumbnails show something sensible"): the driver
kind's example only printed, so its card was mkdocs-gallery's placeholder, and the gallery_cards hook (6973038) makes
that a strict-build warning. Kept apart from tests/test_driver_kind.py, which is frozen.

    uv run --with copier --with pytest pytest -q tests/test_driver_docs.py      (slow: installs the docs stack)
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

TEMPLATE = Path(__file__).resolve().parents[1]


def render(root: Path, name: str, **answers: str) -> Path:
    target = root / name
    data = {"one_line": f"{name}: commands in -> device feedback out", "languages": '["python"]', **answers}
    args = [arg for key, value in data.items() for arg in ("-d", f"{key}={value}")]
    subprocess.run(["copier", "copy", "--trust", "--defaults", "--vcs-ref=HEAD", "-d", f"name={name}", *args,
                    str(TEMPLATE), str(target)], check=True, capture_output=True)
    return target


def run(cwd: Path, *command: str) -> subprocess.CompletedProcess:
    return subprocess.run(command, cwd=cwd, capture_output=True, text=True,
                          env={**os.environ, "NO_MKDOCS_2_WARNING": "1", "VIRTUAL_ENV": ""})


@pytest.mark.parametrize("contract", ["servo", "camera_rgbd"])
def test_driver_docs_build_strict_with_a_picture_on_every_card(tmp_path, contract):
    name = f"driver-docs-{contract.replace('_', '-')}"
    package = render(tmp_path, name, kind="driver", contract=contract, vendor_sdk="")
    docs = run(package, "uv", "run", "--project", ".", "--group", "docs", "mkdocs", "build", "--strict")
    assert docs.returncode == 0, docs.stdout[-3000:] + docs.stderr[-3000:]
    images = package / "docs" / "gallery" / "images"
    figure = images / "mkd_glr_plot_01_firmware_twin_001.png"
    assert figure.exists(), "the firmware twin example draws its result"
    thumb = images / "thumb" / "mkd_glr_plot_01_firmware_twin_thumb.png"
    assert thumb.exists() and thumb.stat().st_size > 20_000, "the card is the figure, not the placeholder"
    index = (package / "site" / "gallery" / "index.html").read_text(encoding="utf-8")
    assert "plot_01_firmware_twin" in index
