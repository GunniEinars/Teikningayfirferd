"""Freeze / verify the message catalogue keys (EV-15B).

A stored message is ``(key, params)``. If a key's Icelandic template or placeholder set
changes after findings were stored, those stored messages would render different Icelandic
text; the read side then refuses to attach English (it checks ``render('is') == stored text``)
and the finding silently falls back to Icelandic. To keep that from happening unnoticed:

* an existing key's Icelandic template and placeholders are FROZEN (a wording fix that changes
  the Icelandic text needs a NEW key; the old key stays for already stored messages);
* the English template may change (that is the point of storing messages, not strings);
* a new key must be added to the snapshot explicitly.

Usage (from ``bim_review_engine``)::

    python tools/ev15b_catalogue_snapshot.py --write   # after adding keys
    python tools/ev15b_catalogue_snapshot.py --check   # exit 1 when a frozen key changed
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT = ROOT / "tests" / "golden" / "ev15b_catalogue_snapshot.json"
sys.path.insert(0, str(ROOT))


def current() -> dict[str, dict]:
    from bim_engine import messages as m

    out: dict[str, dict] = {}
    for key in m.registry_keys():
        is_text, _en = m.template_pair(key)
        out[key] = {
            "is_sha256": hashlib.sha256(is_text.encode("utf-8")).hexdigest(),
            "placeholders": sorted(set(re.findall(r"\{(\w+)", is_text))),
        }
    return out


def main(argv: list[str]) -> int:
    mode = argv[1] if len(argv) > 1 else "--check"
    now = current()
    if mode == "--write":
        SNAPSHOT.write_text(json.dumps(now, indent=1, sort_keys=True), encoding="utf-8")
        print(f"wrote {len(now)} keys")
        return 0
    frozen = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    problems = [k for k in frozen if k not in now or now[k] != frozen[k]]
    unlisted = [k for k in now if k not in frozen and not k.startswith("t.")]
    for key in problems:
        print("CHANGED OR REMOVED:", key)
    for key in unlisted:
        print("NOT IN SNAPSHOT (run --write):", key)
    return 1 if problems or unlisted else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
