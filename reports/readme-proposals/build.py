"""Render the README proposals with GitHub's own markdown renderer (gh api /markdown) into one offline report."""
import base64, html, json, pathlib, subprocess

HERE = pathlib.Path(__file__).parent
OUT = pathlib.Path("/home/bam/package_template/reports/media/readme-proposals-2026-12-11.html")
HERO = "data:image/png;base64," + base64.b64encode((HERE / "assets/hero.png").read_bytes()).decode()

CARDS = [
    ("current.md", "Today", "robot_diagnostics as it is: 265 lines, 14 sections — API, module table, tests, release gate, provenance all inline."),
    ("A-card.md", "A · Card", "Hero → one line → links → Quick start (install + 6-line example + its output) → Built on table → Used by row. The safe one: every standard section kept, each cut to its bones."),
    ("B-sandwich.md", "B · Sandwich", "Hero → one line → a single <i>Built on → this → Used by</i> row that places the package in the stack at a glance → install + 5-line example → one docs link. Shortest that still shows code."),
    ("C-poster.md", "C · Poster", "Centered hero, line and links, install, Built on / Used by as two link lines. No code at all: quick start is the first docs link. The README is a cover page."),
]


def render(md: str) -> str:
    out = subprocess.run(["gh", "api", "/markdown", "--input", "-"], input=json.dumps({"text": md, "mode": "gfm"}),
                         capture_output=True, text=True, check=True).stdout
    return out.replace('src="assets/hero.png"', f'src="{HERO}"')


cols = []
for name, title, blurb in CARDS:
    md = (HERE / name).read_text()
    lines = len(md.splitlines())
    cols.append(f"""<section class="col"><header><h2>{title}</h2><span class="n">{lines} lines</span><p>{blurb}</p>
<a class="src" href="../readme-proposals/{name}">{name}</a></header>
<div class="frame"><article class="markdown-body">{render(md)}</article></div></section>""")

css = (HERE / "gh.css").read_text()
OUT.write_text(f"""<!doctype html><html><head><meta charset="utf-8"><title>README proposals</title>
<style>{css}
body{{margin:0;background:#f6f8fa;font:14px/1.5 system-ui,sans-serif;color:#1f2328}}
.top{{padding:24px 32px 8px;max-width:1100px}} .top h1{{margin:0 0 8px;font-size:24px}}
.top ul{{margin:4px 0;padding-left:20px}}
.grid{{display:grid;grid-template-columns:repeat(4,minmax(360px,1fr));gap:16px;padding:16px 32px 48px;overflow-x:auto}}
.col header{{min-height:150px}} .col h2{{margin:0;display:inline;font-size:18px}} .n{{margin-left:8px;color:#59636e}}
.col p{{margin:6px 0;color:#424a53}} .src{{font-size:12px}}
.frame{{background:#fff;border:1px solid #d1d9e0;border-radius:6px;padding:24px;height:1100px;overflow:auto}}
.markdown-body{{font-size:13px}} .markdown-body img{{max-width:100%}}
</style></head><body>
<div class="top"><h1>README standard — 3 proposals</h1>
<p>Rendered by GitHub's own markdown renderer, each with robot_diagnostics' real content. Every proposal leads with a hero image: the first gallery example's first figure (already generated and strict-built, so it is real and never stale).</p>
<ul><li><b>Recommendation: A · Card</b> — keeps the quick start runnable-and-tested (tests/test_readme.py keeps working) and the generated Built on / Used by, and drops everything else to docs.</li>
<li>Everything removed (API, module table, Scope, Tests, Release gate, Provenance, Dependencies, Decisions) moves to docs pages; nothing is deleted.</li>
<li>Used by below is hand-filled from a pyproject grep: the generated section currently says <i>none</i> because package_graph.py only reads other repos' package.toml <code>built_on</code>, and 10+ packages depend on it.</li></ul></div>
<div class="grid">{''.join(cols)}</div></body></html>""")
print(OUT, OUT.stat().st_size)


# ---- Migration (2026-12-11, after Zach picked A): the landed READMEs, read from each repo's origin/main ----
BEFORE = {"robot_diagnostics": 266, "robot_components": 135, "robot_state_machine": 114, "robot_drivers": 158,
          "driver_moteus": 229, "driver_computer": 162, "driver_realsense": 259, "driver_obsbot": 342,
          "driver_chnspec": 156, "driver_hikrobot": 155, "driver_iot_relay": 156, "dataclass_values": 121}


def git_show(repo: str, path: str, binary: bool = False):
    folder = pathlib.Path("/home/bam") / repo
    out = subprocess.run(["git", "-C", str(folder.resolve()), "show", f"origin/main:{path}"], capture_output=True, check=True)
    return out.stdout if binary else out.stdout.decode()


def landed_card(repo: str) -> str:
    md = git_show(repo, "README.md")
    hero = "data:image/png;base64," + base64.b64encode(git_show(repo, "docs/assets/hero.png", True)).decode()
    return render(md).replace('src="docs/assets/hero.png"', f'src="{hero}"')


rows = []
for repo, before in BEFORE.items():
    folder = (pathlib.Path("/home/bam") / repo).resolve()
    sha = subprocess.run(["git", "-C", str(folder), "log", "-1", "--format=%h", "origin/main"], capture_output=True, text=True).stdout.strip()
    after = len(git_show(repo, "README.md").splitlines())
    rows.append(f"<tr><td>{repo}</td><td>{before}</td><td><b>{after}</b></td><td><code>{sha}</code></td></tr>")
template_readme = (HERE.parents[1] / "README.md").read_text()
users_md = "## Used by\n" + template_readme.split("\n## Used by\n", 1)[1].split("\n## GitHub About link")[0]
shown = ["robot_diagnostics", "driver_realsense", "robot_drivers"]
cards = "".join(f'<section class="col"><header><h2>{r}</h2><span class="n">as landed</span></header>'
                f'<div class="frame"><article class="markdown-body">{landed_card(r)}</article></div></section>' for r in shown)
migration = f"""<div class="top"><h1>Migrated: all 12 packages are cards</h1>
<p>Format A landed on every package generated from the template (robot_metrics: a peer's migration in flight). Every moved
section is a docs page; tests and strict docs builds show no new failures against each repo's origin/main.</p>
<table class="mig"><tr><th>Repo</th><th>README before</th><th>after</th><th>origin/main</th></tr>{''.join(rows)}</table>
<h2 style="margin-top:24px">package_template's own Used by (each package registers itself by its .copier-answers.yml)</h2>
<div class="frame" style="height:auto"><article class="markdown-body">{render(users_md)}</article></div></div>
<div class="grid" style="grid-template-columns:repeat(3,minmax(420px,1fr))">{cards}</div>
<hr style="margin:32px">"""
page = OUT.read_text()
page = page.replace('<div class="top"><h1>README standard', migration + '<div class="top"><h1>README standard', 1)
page = page.replace("</style>", ".mig{border-collapse:collapse;margin-top:8px}.mig td,.mig th{border:1px solid #d1d9e0;padding:4px 12px;text-align:left}</style>", 1)
OUT.write_text(page)
print("migration section", OUT.stat().st_size)
