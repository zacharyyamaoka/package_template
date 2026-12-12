"""Acceptance for the `driver` kind (frozen before it was built; the builder may not edit this file).

Zach, Daily Note 2026-12-10 "# Releasing the drivers": "It seems like we almost need a driver template though ... we want
each driver to basically base the same things. how do we make sure this is the case?" The template makes a driver start
with the shape the three real drivers converged on (driver_moteus 5acb4df, driver_realsense 7dc0e7a, driver_obsbot
5f584e6); robot_models' contract tests keep it there.

The shape (each piece is in all three real drivers):
- discovery.py: MATCHES + discover() over robot_msgs DeviceAddress (USB, Ethernet, CAN, serial: not USB-only)
- messages.py: robot_msgs <-> vendor types and back, pure functions (rung D1)
- firmware_twin.py: frozen FirmwareState + a pure step(state, command) -> (state, reply); what runs ON the device
- model.py: the one physics plug (`model=`, cameras also `scene=`); the physics is a robot_models model, never the driver's.
  WHY (Zach, 2026-12-10 16:00): "a twin copies software, a model approximates physics" - Plant -> Model, RigidJointPlant
  -> RigidJointModel.
- real.py: the vendor SDK, imported lazily (the package imports with no SDK installed)
- driver.py: one API, backend "real" | "firmware_twin"
- part.py: the robot_models contract outside (SERVO or CAMERA_RGBD) over any backend, so like_keras wraps it
- replay.py: replay a recorded real session on the twin; every accept / reject / clamp must match (rung D2)
- diagnostics.py + robotdx/<module>.toml: the RobotDx plugin (describe / diagnose / act)
- examples/00_vendor_only.py: the vendor SDK alone, none of our code (rung D0)
- docs/explanation/ladder.md "# Success ladder" (README until 2026-12-11): D0 vendor only, D1 our driver, D2 firmware twin, D3 like_keras component, D4 RobotDx

    uv run --with copier --with pytest pytest -q tests/test_driver_kind.py
"""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

import pytest

TEMPLATE = Path(__file__).resolve().parents[1]
SHARED = ("discovery", "messages", "firmware_twin", "model", "real", "driver", "part", "replay", "diagnostics")
RUNGS = ("D0", "D1", "D2", "D3", "D4")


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


def package_tests(package: Path) -> subprocess.CompletedProcess:
    return run(package, "uv", "run", "--project", ".", "--group", "dev", "pytest", "-q", "tests")


@pytest.mark.parametrize("contract", ["servo", "camera_rgbd"])
def test_driver_kind_renders_the_shared_shape_and_passes_its_contract(tmp_path, contract):
    name = f"driver-acme-{contract.replace('_', '-')}"
    package = render(tmp_path, name, kind="driver", contract=contract, vendor_sdk="")
    module = name.replace("-", "_")
    source = package / "src" / module
    for piece in SHARED:
        assert (source / f"{piece}.py").is_file(), f"every driver has {piece}.py"
    assert (package / "examples" / "00_vendor_only.py").is_file(), "rung D0: the vendor SDK alone"
    assert (package / "robotdx" / f"{module}.toml").is_file(), "the RobotDx plugin declaration ships in the package"

    # Moved from the README to docs (Zach, 2026-12-11: "most of the stuff should be in the documentation").
    ladder = (package / "docs" / "explanation" / "ladder.md").read_text(encoding="utf-8").split("# Success ladder", 1)
    assert len(ladder) == 2, "the docs carry the success ladder"
    for rung in RUNGS:
        assert re.search(rf"^\|\s*{rung}\b", ladder[1], re.M), f"ladder row {rung}"
    # WHY (Zach, 2026-12-10): rung 2+ are the same tests for every part of a type; the generated package runs robot_models'
    # own contract tests, it does not copy them.
    test_text = "\n".join(path.read_text(encoding="utf-8") for path in (package / "tests").glob("test_*.py"))
    assert "robot_models.interfaces.conformance" in test_text, "rung 2+ rulers come from robot_models, unchanged"
    assert "DeviceAddress" in (source / "discovery.py").read_text(encoding="utf-8"), "discovery is transport-agnostic"

    # The package imports with no vendor SDK and no robot_models installed beyond its declared deps.
    tests = package_tests(package)
    assert tests.returncode == 0, tests.stdout[-3000:] + tests.stderr[-3000:]
    assert re.search(r"\b\d+ passed\b", tests.stdout), tests.stdout[-500:]


def test_the_contract_tests_go_red_on_a_broken_twin(tmp_path):
    """The ruler can fail: a firmware twin whose step ignores every command must fail the generated tests."""
    package = render(tmp_path, "driver-broken", kind="driver", contract="servo", vendor_sdk="")
    twin = package / "src" / "driver_broken" / "firmware_twin.py"
    text = twin.read_text(encoding="utf-8")
    marker = "# MUTATION-POINT: command applied"
    assert marker in text, "firmware_twin.py marks the line that applies a command, so this mutant can drop it"
    lines = text.splitlines()
    index = next(i for i, line in enumerate(lines) if marker in line)
    indent = re.match(r"\s*", lines[index]).group(0)
    lines[index] = f"{indent}pass  # mutant: the command is dropped"
    twin.write_text("\n".join(lines) + "\n", encoding="utf-8")
    assert package_tests(package).returncode != 0, "a twin that ignores commands must not pass"


def test_library_kind_is_unchanged(tmp_path):
    package = render(tmp_path, "plain-lib")
    assert not (package / "src" / "plain_lib" / "firmware_twin.py").exists()
    assert not (package / "robotdx").exists()
    assert "## Success ladder" not in (package / "README.md").read_text(encoding="utf-8")
    assert not (package / "docs" / "explanation" / "ladder.md").exists()
