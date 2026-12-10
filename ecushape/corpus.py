"""One walk of a corpus directory: corpus.tsv plus images/."""

from __future__ import annotations

import os
from pathlib import Path


def families(path: Path) -> dict[str, str]:
    out = {}
    for line in path.read_text(encoding="utf-8").splitlines()[1:]:
        cols = line.split("\t")
        if len(cols) >= 4:
            out[cols[0]] = cols[3]
    return out


def bins(corpus: Path):
    """Yield (image, family, path) for every images/**/*.bin."""
    fam = families(corpus / "corpus.tsv")
    for path in sorted((corpus / "images").rglob("*.bin")):
        image = path.name[:-4]
        yield image, fam.get(image, ""), path


def default_corpus() -> Path:
    """Sibling of this checkout. ECU_CORPUS overrides it."""
    return Path(__file__).resolve().parents[1].parent / "ecu-corpus"


def open_corpus(path: Path | None, prog: str) -> Path:
    if path is None:
        env = os.environ.get("ECU_CORPUS")
        path = Path(env) if env else default_corpus()
    if not (path / "corpus.tsv").is_file() or not (path / "images").is_dir():
        raise SystemExit(f"{prog}: {path} needs corpus.tsv and images/")
    return path
