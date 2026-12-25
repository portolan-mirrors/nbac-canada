#!/usr/bin/env python3
"""The data upload contract: two gates, and no reimplementation.

tools/upload_data.py walks a staging directory that sits outside the published
catalog. It admits a file only when both gates pass. The path gate admits only
files under data_dir. The extension gate admits only the suffixes in
PUBLISHABLE_SUFFIXES.

This gate also checks that the script refuses an unedited config and that it
exits with a message when data_dir is absent.

No network, no AWS, no credentials.

Run: python3 tests/test_upload_data.py
"""
import io
import sys
import tempfile
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import upload_data  # noqa: E402
from upload_data import (  # noqa: E402
    PUBLISHABLE_SUFFIXES,
    collect_data_uploads,
    data_root,
    is_data_publishable,
    unedited_sentinels,
)

errors: list[str] = []


def check(condition: bool, message: str) -> None:
    if not condition:
        errors.append(message)


def write(path: Path, text: str = "x") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


def exit_message(call) -> str:
    """Run a call that must exit, and return the message it exits with."""
    out, err = io.StringIO(), io.StringIO()
    try:
        with redirect_stdout(out), redirect_stderr(err):
            call()
    except SystemExit as exc:
        return str(exc.code)
    return ""


# --- the extension allow-list ------------------------------------------
check(".parquet" in PUBLISHABLE_SUFFIXES, "parquet is publishable")
check(".pmtiles" in PUBLISHABLE_SUFFIXES, "pmtiles is publishable")
check(".geojson" not in PUBLISHABLE_SUFFIXES, "geojson scratch never uploads")
check(is_data_publishable(Path("a/roads.parquet")), "parquet passes")
check(is_data_publishable(Path("a/roads.PARQUET")), "suffix case is ignored")
check(is_data_publishable(Path("a/tiles.pmtiles")), "pmtiles passes")
check(not is_data_publishable(Path("a/scratch.geojson")), "geojson is barred")
check(not is_data_publishable(Path("a/notes.md")), "markdown is barred")
check(not is_data_publishable(Path("a/roads.parquet.tmp")), "tmp is barred")
check(not is_data_publishable(Path("a/.hidden/x.parquet")), "dotdir is barred")

# --- the path gate and the walk ----------------------------------------
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)

    # Staged data. Both gates pass for the first two.
    write(root / "staging/roads/part-0.parquet")
    write(root / "staging/roads/part-1.parquet")
    write(root / "staging/tiles/roads.pmtiles")
    write(root / "staging/dem/tile.tif")

    # Staged scratch. The extension gate bars it.
    write(root / "staging/scratch/roads.geojson")
    write(root / "staging/scratch/notes.md")
    write(root / "staging/.work/tmp.parquet")

    # Outside the staging tree. The path gate bars it.
    write(root / "catalog/catalog.json")
    write(root / "elsewhere/stray.parquet")
    write(root / "stray-at-root.pmtiles")

    config = {
        "write_prefix": "s3://a-bucket/a/prefix",
        "public_base": "https://data.example.org/a/prefix",
        "publish_dir": "catalog",
        "data_dir": "staging",
    }
    uploads = collect_data_uploads(config, root)
    keys = {u.key for u in uploads}

    expected = {
        "a/prefix/roads/part-0.parquet",
        "a/prefix/roads/part-1.parquet",
        "a/prefix/tiles/roads.pmtiles",
        "a/prefix/dem/tile.tif",
    }
    check(keys == expected, f"upload set wrong.\n  extra:   {keys - expected}"
                            f"\n  missing: {expected - keys}")

    # Content types come from publish.py, not from a second table.
    types = {u.key: u.content_type for u in uploads}
    check(
        types["a/prefix/roads/part-0.parquet"]
        == "application/vnd.apache.parquet",
        "parquet content type comes from publish.py",
    )
    check(
        types["a/prefix/tiles/roads.pmtiles"] == "application/vnd.pmtiles",
        "pmtiles content type comes from publish.py",
    )

    # The bare-prefix case: no prefix at all.
    flat = dict(config, write_prefix="s3://a-bucket")
    check(
        {u.key for u in collect_data_uploads(flat, root)}
        == {k.removeprefix("a/prefix/") for k in expected},
        "keys are wrong when write_prefix names no prefix",
    )

    # An absolute data_dir works too.
    absolute = dict(config, data_dir=str(root / "staging"))
    check(
        {u.key for u in collect_data_uploads(absolute, root)} == expected,
        "an absolute data_dir walks the same tree",
    )

    # --- an absent or wrong data_dir exits with a message ---------------
    message = exit_message(lambda: data_root(dict(config, data_dir=""), root))
    check("data_dir" in message, f"an empty data_dir names the key: {message}")
    check("\n" in message, "the empty data_dir message says what to do")

    no_key = {k: v for k, v in config.items() if k != "data_dir"}
    check(
        "data_dir" in exit_message(lambda: data_root(no_key, root)),
        "an absent data_dir names the key",
    )

    missing = dict(config, data_dir="no-such-directory")
    check(
        "does not exist" in exit_message(lambda: data_root(missing, root)),
        "a data_dir that does not exist says so",
    )

# --- a config with no data_dir exits cleanly ---------------------------
# main() must report the missing key instead of raising a traceback. Stub
# the config rather than read the repository's own: a catalog that stages
# data sets data_dir, and this check has to hold for that catalog too.
argv = sys.argv
sys.argv = ["upload_data.py"]
real_load = upload_data.load_config
upload_data.load_config = lambda *a, **k: {
    "write_prefix": "s3://a-bucket/a/prefix",
    "public_base": "https://example.org/a/prefix",
    "publish_dir": "catalog",
}
try:
    message = exit_message(upload_data.main)
finally:
    upload_data.load_config = real_load
    sys.argv = argv
check("data_dir" in message, f"a config with no data_dir exits on it: {message!r}")

# --- the sentinel guard ------------------------------------------------
check(
    unedited_sentinels({
        "write_prefix": "s3://EXAMPLE-BUCKET/EXAMPLE-PREFIX",
        "public_base": "https://example.invalid/EXAMPLE-PREFIX",
    }) != [],
    "an unedited config is refused",
)

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    write(root / "staging/roads/part-0.parquet")
    sentinel_config = {
        "write_prefix": "s3://EXAMPLE-BUCKET/EXAMPLE-PREFIX",
        "public_base": "https://example.invalid/EXAMPLE-PREFIX",
        "publish_dir": "catalog",
        "data_dir": str(root / "staging"),
    }
    out = io.StringIO()
    argv = sys.argv
    sys.argv = ["upload_data.py", "--confirm"]
    real_load = upload_data.load_config
    upload_data.load_config = lambda *a, **k: sentinel_config
    try:
        with redirect_stdout(out):
            code = upload_data.main()
    finally:
        upload_data.load_config = real_load
        sys.argv = argv
    check(code == 1, f"the sentinel guard refuses to upload, got {code}")
    check(
        "EXAMPLE-BUCKET" in out.getvalue(),
        "the guard names the sentinel it found",
    )

# --- create-only archives ------------------------------------------------
# A fake S3 that honours If-None-Match: * the way S3 does. create_only_all is
# the only thing between an archive and its replacement.
from botocore.exceptions import ClientError  # noqa: E402


class FakeS3:
    def __init__(self, objects: dict[str, bytes]):
        self.objects = objects

    def put_object(self, Bucket, Key, Body, ContentType, IfNoneMatch=None):
        if IfNoneMatch != "*":
            raise AssertionError("create-only upload without If-None-Match")
        if Key in self.objects:
            raise ClientError({"Error": {"Code": "PreconditionFailed"}}, "PutObject")
        self.objects[Key] = Body.read()

    def get_object(self, Bucket, Key):
        data = self.objects[Key]

        class B:
            def iter_chunks(self, n):
                for i in range(0, len(data), n):
                    yield data[i:i + n]
        return {"Body": B()}


class FakeSession:
    def __init__(self, s3):
        self.s3 = s3

    def client(self, name):
        return self.s3


with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    new_f = write(root / "a/new.parquet", "new")
    same_f = write(root / "a/same.parquet", "same")
    diff_f = write(root / "a/diff.parquet", "mine")
    s3 = FakeS3({"p/same.parquet": b"same", "p/diff.parquet": b"theirs"})
    ups = [upload_data.Upload(new_f, "p/new.parquet", "application/vnd.apache.parquet"),
           upload_data.Upload(same_f, "p/same.parquet", "application/vnd.apache.parquet"),
           upload_data.Upload(diff_f, "p/diff.parquet", "application/vnd.apache.parquet")]
    with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
        failed = upload_data.create_only_all(FakeSession(s3), "b", ups)
    check(s3.objects.get("p/new.parquet") == b"new", "create-only writes a new key")
    check(failed == ["p/diff.parquet"], f"only the key with other bytes fails, got {failed}")
    check(s3.objects["p/diff.parquet"] == b"theirs", "an existing archive is never replaced")

# --- main() refuses an empty --data-dir, an interrupted promotion, and
# --create-only with --force. The S3 calls are stubbed to succeed and record
# themselves, so a refusal (exit 1, no call) differs from a failed upload.
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    staged = root / "publish"
    other = root / "other"
    write(staged / "x/a.parquet")
    write(other / "x/b.parquet")
    good = {"write_prefix": "s3://bucket/prefix", "public_base": "https://example.org/prefix",
            "publish_dir": "catalog", "data_dir": str(other)}
    calls: list[str] = []
    stubs = {
        "load_config": lambda *a, **k: dict(good),
        "aws_session": lambda *a, **k: calls.append("session") or object(),
        "remote_index": lambda *a, **k: calls.append("index") or {},
        "upload_all": lambda s, b, ups: calls.append("upload") or [],
        "create_only_all": lambda s, b, ups: calls.append("create") or [],
    }
    saved = {k: getattr(upload_data, k) for k in stubs}
    argv = sys.argv
    for k, v in stubs.items():
        setattr(upload_data, k, v)
    try:
        def run(*args):
            calls.clear()
            sys.argv = ["upload_data.py", *args]
            out = io.StringIO()
            with redirect_stdout(out), redirect_stderr(out):
                code = upload_data.main()
            return code, out.getvalue()

        code, out = run("--confirm", "--data-dir", str(staged))
        check(code == 0 and "upload" in calls, f"the stubbed upload succeeds ({code}, {calls})")
        code, out = run("--confirm", "--data-dir", "")
        check(code == 1 and not calls and "--data-dir is empty" in out,
              f"an empty --data-dir is refused, not replaced by data_dir ({code}, {calls})")
        code, out = run("--confirm", "--create-only", "--force", "--data-dir", str(staged))
        check(code == 1 and "create" not in calls and "upload" not in calls and "contradict" in out,
              f"--create-only with --force is refused ({code}, {calls})")
        write(staged / ".promotion-incomplete", "")
        code, out = run("--confirm", "--data-dir", str(staged))
        check(code == 1 and not calls and ".promotion-incomplete" in out,
              f"a publish dir left mid-promotion is refused ({code}, {calls})")
    finally:
        for k, v in saved.items():
            setattr(upload_data, k, v)
        sys.argv = argv

if errors:
    print("\n".join(f"error  {e}" for e in errors))
    raise SystemExit(1)
print("OK: data upload contract holds")
