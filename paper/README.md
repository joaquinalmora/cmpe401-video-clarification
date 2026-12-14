# Finding the Moment

[Read the December paper](../output/pdf/finding-the-moment.pdf) · [LaTeX source](main.tex) · [Experiment reports](../docs/submission-checklist.md)

Build from this directory with a TeX installation that includes TikZ, titlesec, booktabs, microtype, fancyhdr and the Times fonts. The two passes resolve figure, table and bibliography references.

```sh
pdflatex -halt-on-error main.tex
pdflatex -halt-on-error main.tex
```

The build produces `main.pdf` in this directory. The [submission copy](../output/pdf/finding-the-moment.pdf) is named `finding-the-moment.pdf`.

The [slide source](../docs/presentation/finding-the-moment-20261124.tex) builds with pdfLaTeX. Earlier paper sources in `docs/paper/` predate the December experiments.
