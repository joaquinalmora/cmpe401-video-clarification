# Course paper

`main.tex` is the working copy of the course paper. It builds locally with `pdflatex main.tex` and is mirrored to the Overleaf project [CMPE 401 - Video Project Paper](https://www.overleaf.com/project/6b06003134d533e229601a6f).

Push local changes with:

```sh
olcli push . --project 6b06003134d533e229601a6f
```

Pull edits made on Overleaf with `olcli pull 6b06003134d533e229601a6f .` before editing locally. Dated snapshots of earlier versions are in `docs/paper/`.
