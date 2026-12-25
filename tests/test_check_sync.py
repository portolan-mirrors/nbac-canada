#!/usr/bin/env python3
"""tools/check_sync.py decides whether a publish may go ahead.

With --allow-behind it must pass when the bucket only lags git (a file
missing or older) and block when the bucket's `updated` is newer than git's
(a sync published and failed to commit). Without the flag any difference
fails. No network: fetch is stubbed.

    python3 tests/test_check_sync.py
"""
from __future__ import annotations

import io
import json
import sys
import tempfile
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import check_sync  # noqa: E402

errors: list[str] = []


def check(cond: bool, msg: str) -> None:
    print(("ok    " if cond else "FAIL  ") + msg)
    if not cond:
        errors.append(msg)


LOCAL = {"type": "Collection", "id": "c", "updated": "2026-12-01T00:00:00Z"}


def run(remote: bytes | None, allow_behind: bool) -> int:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "catalog").mkdir()
        (root / "catalog" / "collection.json").write_text(json.dumps(LOCAL))
        saved = check_sync.ROOT, check_sync.load_config, check_sync.fetch, sys.argv
        check_sync.ROOT = root
        check_sync.load_config = lambda *a, **k: {"public_base": "https://example.org/p",
                                                  "publish_dir": "catalog"}
        check_sync.fetch = lambda url: remote
        sys.argv = ["check_sync.py", *(["--allow-behind"] if allow_behind else [])]
        try:
            with redirect_stdout(io.StringIO()):
                return check_sync.main()
        finally:
            check_sync.ROOT, check_sync.load_config, check_sync.fetch, sys.argv = saved


same = json.dumps(LOCAL).encode()
older = json.dumps({**LOCAL, "updated": "2026-11-01T00:00:00Z"}).encode()
newer = json.dumps({**LOCAL, "updated": "2027-01-01T00:00:00Z"}).encode()
for name, remote, strict, behind in (("identical", same, 0, 0), ("missing", None, 1, 0),
                                     ("older", older, 1, 0), ("newer", newer, 1, 1)):
    check(run(remote, False) == strict, f"{name} bucket: exit {strict} without --allow-behind")
    check(run(remote, True) == behind, f"{name} bucket: exit {behind} with --allow-behind")

if errors:
    raise SystemExit(1)
print("check_sync decisions hold")
