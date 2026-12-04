"""The family's documents cut into numbered passages, each with where it came from. Code only.

A passage is one sentence of a guide (.md / .txt), or one 'field: value' of a metadata record (.json).
For judgement parts (architecture D4), qwen gets all passages numbered and names the ones its verdict
rests on; code checks the numbers exist and writes the locator into the evidence.
Metadata: every text field is kept, except machine fields (ids, links, emails), so nothing is chosen by name.
"""

import json
import re
from pathlib import Path

from gtke import cards

SENTENCE_END = re.compile(r"(?<=[.;])\s+(?=[A-Z])")
MACHINE = re.compile(r"id|url|email|help", re.I)
UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-", re.I)


def _text(path):
    out = []
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = line.strip().lstrip("#").strip()
        out += [(f"line {n}", s.strip()) for s in SENTENCE_END.split(line) if s.strip()]
    return out


def _meta(path):
    rec = json.loads(path.read_text(encoding="utf-8"))
    rec = rec.get("result", rec)
    return [(f"field {k}", f"{k}: {v.strip()}") for k, v in rec.items()
            if isinstance(v, str) and v.strip() and not MACHINE.search(k) and not UUID.match(v.strip())]


def _pdf(path):
    """Sentences of a PDF guide, page by page. Needs pypdf; without it the PDF is skipped (no crash)."""
    try:
        from pypdf import PdfReader
    except ImportError:
        return []
    out = []
    for n, page in enumerate(PdfReader(str(path)).pages, 1):
        text = " ".join((page.extract_text() or "").split())
        out += [(f"page {n}", s.strip()) for s in SENTENCE_END.split(text) if len(s.split()) >= 4]
    return out


def passages(card, sources=cards.SOURCES):
    """[{'n': 1, 'source': 'SRC_..__Analysis.md', 'where': 'line 3', 'text': '...'}, ...]"""
    out = []
    for name in card.get("documents", []):
        path = Path(sources) / name
        read = _meta if name.endswith(".json") else _pdf if name.lower().endswith(".pdf") else _text
        out += [(name, w, t) for w, t in read(path)
                if name.endswith(".json") or len(t.split()) >= 4 or t.rstrip().endswith((".", ";"))]   # no headings
    return [{"n": i, "source": s, "where": w, "text": t} for i, (s, w, t) in enumerate(out, 1)]


def numbered(ps):
    """The passages as qwen will read them: '[3] text'."""
    return "\n".join(f"[{p['n']}] {p['text']}" for p in ps)