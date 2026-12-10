# Feedback on this template (newest first; the full record lives in Zach's vault, Settings/Feedback/rate/)

- **2026-12-10 · Bad · docs gallery** — Every gallery card must show a readable picture of that example's real result:
  every `examples/plot_*.py` draws a figure (the package's own image output, or matplotlib from the real values it
  printed; 16:10, large text). `tools/mkdocs_hooks/gallery_cards.py` makes a print-only example fail
  `mkdocs build --strict`, and tags thumbnails `pz-ignore` so pan & zoom never wraps a card. Before calling a docs
  change done, open gallery/ (and every page type the change touches) as a reader would — enabling zoom for all
  images was checked on diagram pages only and broke the gallery.
  <sub>rate note: `rate - Dec 10 2026, 10.05.37AM.md` · [open](obsidian://advanced-uri?vault=zach_brain&filepath=Settings%2FFeedback%2Frate%2Frate%20-%20Dec%2010%202026%2C%2010.05.37AM.md&openmode=true)</sub>
