# package_template

Zach's standard shape for a software package: one README that maps the repo, a Diátaxis docs site on MkDocs Material
with a gallery, language lanes at the top (python/ first), and a generated Built on / Used by graph.

```bash
uvx copier copy --trust gh:zacharyyamaoka/package_template ~/my-package
```

Inside a package, `uvx copier update --trust` pulls template changes and keeps the package's own edits.

| Decision | Pick | Why (source: zach_brain "Standard Software Package Git Templates.md", 2026-12-10) |
|---|---|---|
| Organization | A2: Diátaxis folders + top-level language lanes | python/{src,tests,examples}; js/ and cpp/ are later ports (mjbots/moteus shape, minus `lib/`) |
| README | B2 + the standard headers | a light map: overview, install, quick start, scope, docs map, built on, used by |
| Docs site | MkDocs Material, tabs per kind of doc + gallery | migrate to Zensical once it is out of beta and runs plugins |
| Single source | README sections are snippets the docs home includes | written once |
| Graph | package.toml `built_on`; Used by inverted by tools/package_graph.py | never hand-kept |

`tests/test_template.py` renders the template into a temp dir and runs the generated package's tests, graph check and
strict docs build.
