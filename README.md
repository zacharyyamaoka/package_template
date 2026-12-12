# package_template

Zach's standard shape for a software package: a one-screen README card (hero, quick start, built on, used by), a Diátaxis docs site on MkDocs Material
with a gallery, decision records, and a generated Built on / Used by graph. One language: src/ tests/ examples/ at
the root. More than one: a folder per language (python/ js/ cpp/), Python first.

```bash
uvx copier copy --trust gh:zacharyyamaoka/package_template ~/my-package
```

Inside a package, `uvx copier update --trust` pulls template changes and keeps the package's own edits.

| Decision | Pick | Why (source: zach_brain "Standard Software Package Git Templates.md", 2026-12-10) |
|---|---|---|
| Organization | A2: Diátaxis folders; language lanes only when there are two languages | one language: src/ tests/ examples/ at the root; more: python/ js/ cpp/ (mjbots/moteus shape, minus `lib/`). Python first, the readable source |
| README | A · Card (Zach, 2026-12-11: "really slim it down... most of the stuff should be in the documentation") | the cover page, in order: title, hero (`docs/assets/hero.png` = the first gallery example's first figure, copied by every docs build; a "no figure yet" placeholder until then), bold one-line, links (Docs · Gallery · API · Decisions), `## Quick start` (one pip line + an example), `## Built on`, `## Used by`, MIT. Scope, docs map, decisions and the driver success ladder live in docs/ |
| Docs site | MkDocs Material, tabs per kind of doc + gallery | migrate to Zensical once it is out of beta and runs plugins |
| Single source | README sections are snippets the docs home includes | written once |
| Graph | package.toml `built_on`; Used by inverted by tools/package_graph.py from other packages' `built_on` and every pyproject.toml that depends on this distribution (dependencies, extras, dependency groups), one row per repo (worktrees and lanes collapse) | never hand-kept |
| Kind | `library` (default) or `driver`: a hardware driver with discovery, messages, a firmware twin over a robot_models model, a lazy real backend, the robot_models part, replay, RobotDx diagnostics and the D0-D4 success ladder (`contract`: servo / camera_rgbd; `vendor_sdk`: the pinned `real` extra) | Zach, Daily Note 2026-12-10: "we want each driver to basically base the same things"; robot_models' conformance suite runs in every generated driver's tests |

`tests/test_template.py` renders the template into a temp dir and runs the generated package's tests, graph check and
strict docs build;
`tests/test_driver_kind.py` renders both driver contracts, runs their tests, and checks a twin that drops commands goes red.

## GitHub About link

Every repo's About link points at its docs site: `python3 ~/package_template/tools/link_docs_homepage.py --apply`
(dry run without `--apply`). New packages try it at `copier copy`; the daily user timer `link-docs-homepage.timer`
(`tools/systemd/`) links any site that went live since. Only URLs answering 200 are linked; custom homepages are kept.
