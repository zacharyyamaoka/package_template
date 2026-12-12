#!/usr/bin/env python3
"""Lint every package on this machine against the standard and write one HTML report (a package x check grid).

    python3 ~/package_template/tools/build_lint_report.py            # every ~/<repo> with a package.toml
    python3 ~/package_template/tools/build_lint_report.py ~/robot_drivers ~/driver_moteus --out /tmp/r.html
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import os
import subprocess
from pathlib import Path

TEMPLATE = Path(__file__).resolve().parents[1]


def lint(package: Path) -> dict:
    env = {**os.environ, "PACKAGE_STANDARD_TEMPLATE": str(TEMPLATE)}
    result = subprocess.run(
        ["uv", "run", "--quiet", "--project", str(TEMPLATE), "package-standard", "--format", "json", str(package)],
        capture_output=True, text=True, env=env, timeout=600,
    )
    try:
        return json.loads(result.stdout)["checks"]
    except (json.JSONDecodeError, KeyError):
        return {"ERROR": {"result": False, "description": "linter crashed", "err_msg": result.stderr[-2000:]}}


def md(text: str) -> str:
    """The linter's messages are small Markdown: bullets and `code`. Enough to read them, nothing more."""
    out = []
    for line in html.escape(text).splitlines():
        line = line.replace("`", "\x00")
        parts = line.split("\x00")
        line = "".join(f"<code>{p}</code>" if i % 2 else p for i, p in enumerate(parts))
        out.append(f"<li>{line[2:]}</li>" if line.startswith("- ") else f"<p>{line}</p>")
    return "\n".join(out).replace("</p>\n<li>", "</p><ul><li>").replace("</li>\n<p>", "</li></ul><p>") + (
        "</ul>" if out and out[-1].startswith("<li>") else "")


def build(results: dict[str, dict], out: Path) -> None:
    ids = sorted({cid for checks in results.values() for cid in checks}, key=lambda c: (c[:2] != "PS", c))
    descriptions = {cid: next(c[cid]["description"] for c in results.values() if cid in c) for cid in ids}
    mark = lambda r: ("pass", "✓") if r is True else ("skip", "–") if r is None else ("fail", "✗")  # noqa: E731
    def grid(prefix: str) -> str:
        cols = [c for c in ids if c.startswith(prefix)]
        head = "".join(f'<th title="{html.escape(descriptions[c])}">{c}</th>' for c in cols)
        body = []
        for name, checks in sorted(results.items()):
            fails = sum(1 for c in cols if checks.get(c, {}).get("result") is False)
            cells = "".join(
                f'<td class="{mark(checks[c]["result"])[0]}">{mark(checks[c]["result"])[1]}</td>' if c in checks
                else "<td></td>" for c in cols)
            body.append(f'<tr><th><a href="#{name}">{name}</a></th><td class="n">{fails}</td>{cells}</tr>')
        return f'<div class="wrap"><table><thead><tr><th>package</th><th>✗</th>{head}</tr></thead><tbody>{"".join(body)}</tbody></table></div>'

    details = []
    for name, checks in sorted(results.items()):
        fails = [c for c in ids if checks.get(c, {}).get("result") is False]
        body = "".join(
            f'<div class="f"><b>{c}</b> {html.escape(descriptions[c])}<div class="m">{md(checks[c]["err_msg"])}</div></div>'
            for c in fails) or "<p>Meets the standard.</p>"
        details.append(f'<details id="{name}"><summary><b>{name}</b> · {len(fails)} failing</summary>{body}</details>')
    clean = sum(1 for checks in results.values() if not any(v.get("result") is False for v in checks.values()))
    rules = "".join(f"<tr><td>{c}</td><td>{html.escape(d)}</td></tr>" for c, d in descriptions.items())
    out.write_text(f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Package standard lint</title>
<style>
:root{{--bg:#fff;--fg:#1f2328;--mut:#59636e;--line:#d1d9e0;--pass:#1a7f37;--fail:#cf222e;--card:#f6f8fa}}
@media (prefers-color-scheme:dark){{:root{{--bg:#0d1117;--fg:#e6edf3;--mut:#9198a1;--line:#30363d;--pass:#3fb950;--fail:#f85149;--card:#161b22}}}}
body{{background:var(--bg);color:var(--fg);font:15px/1.5 system-ui,sans-serif;max-width:1100px;margin:0 auto;padding:24px 16px}}
h1{{margin:0 0 4px}} .sub{{color:var(--mut)}} code,pre{{background:var(--card);border-radius:4px;padding:1px 5px;font-size:13px}}
pre{{padding:10px;overflow-x:auto}} .wrap{{overflow-x:auto}} table{{border-collapse:collapse;font-size:13px}}
th,td{{border:1px solid var(--line);padding:4px 7px;text-align:center}} tbody th{{text-align:left;white-space:nowrap}}
td.pass{{color:var(--pass)}} td.fail{{color:var(--fail);font-weight:700}} td.skip{{color:var(--mut)}} td.n{{font-weight:700}}
details{{border:1px solid var(--line);border-radius:6px;margin:6px 0;padding:6px 10px}} summary{{cursor:pointer}}
.f{{margin:8px 0}} .m{{color:var(--mut);margin-left:14px}} .m p{{margin:2px 0}} .m ul{{margin:2px 0}}
.rules td{{text-align:left}} a{{color:inherit}}
</style></head><body>
<h1>Package standard lint: package + docs</h1>
<p class="sub">{dt.date.today()} · {len(results)} packages on this machine · {clean} meet the standard today ·
template <code>{subprocess.run(["git", "-C", str(TEMPLATE), "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()}</code></p>
<p>Run it on any package, from anywhere:</p>
<pre>uvx --from git+https://github.com/zacharyyamaoka/package_template package-standard ~/my-package</pre>
<p><b>PS</b> checks compare the package with the template rendered for its own <code>.copier-answers.yml</code>, so
they follow the template. <b>PD</b> checks hold the docs content to Zach's stated docs preferences; each failure ends
with his words. Docs only: <code>package-standard --select PD</code> (add <code>--build</code> for
<code>mkdocs build --strict</code>). ✓ pass · ✗ fail · – skipped (no gh, or the check doesn't apply). Hover a column for its rule.</p>
<h2>Package (PS)</h2>{grid("PS")}<h2>Docs (PD)</h2>{grid("PD")}
<h2>What each package needs</h2>{''.join(details)}
<h2>The rules</h2><table class="rules">{rules}</table>
</body></html>""")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("packages", nargs="*", type=Path)
    parser.add_argument("--out", type=Path, default=TEMPLATE / "reports" / f"package-standard-lint-{dt.date.today()}.html")
    args = parser.parse_args()
    packages = args.packages or sorted(
        p.parent for p in Path.home().glob("*/package.toml") if (p.parent / ".git").is_dir())
    results = {p.name: lint(p) for p in packages}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    build(results, args.out)
    print(args.out)


if __name__ == "__main__":
    main()
