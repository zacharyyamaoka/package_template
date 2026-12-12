"""`package-standard [path…] [--pinned] [--build] [repo-review options]`: lint packages against the package standard.

A thin front on repo-review's own CLI (same --format, --show, --select, --ignore). It only adds the choice of
yardstick: the newest template (default) or `--pinned`, the version the package's .copier-answers.yml records.
"""
from __future__ import annotations

import os
import sys

from . import fixtures


def main(argv: list[str] | None = None) -> None:
    args = list(sys.argv[1:] if argv is None else argv)
    if "--pinned" in args:
        args.remove("--pinned")
        os.environ["PACKAGE_STANDARD_REF"] = "pinned"
    if "--build" in args:   # PD901: also build the site with `mkdocs build --strict` (slow: runs every example)
        args.remove("--build")
        os.environ["PACKAGE_STANDARD_BUILD"] = "1"
    if "--template" in args:
        at = args.index("--template")
        os.environ["PACKAGE_STANDARD_TEMPLATE"] = args[at + 1]
        del args[at : at + 2]
    if not any(a == "--select" or a.startswith("--select=") for a in args):
        args = ["--select", "PS,PD", *args]   # only our families (package + docs), even if other plugins are installed
    from repo_review.__main__ import main as repo_review_main

    try:
        repo_review_main(args)
    finally:
        fixtures.cleanup()


if __name__ == "__main__":
    main()
