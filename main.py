#!/usr/bin/env python3
"""Houseplant review entrypoint.

Reads the tournament-winning one-line houseplant review from entry_line.txt
in this program's own directory, validates it against the competition gate
(UTF-8 text, a single line, 1-199 characters), and writes it to
$MAKEFUN_OUTPUT_DIR/entry.txt (default /output/entry.txt).

Stdlib only. No network, no secrets, reads nothing outside this directory.
"""

import hashlib
import os
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE / "entry_line.txt"
MAX_CHARS = 199


def fail(message):
    print(f"error: {message}", file=sys.stderr)
    raise SystemExit(1)


def main():
    try:
        raw = SOURCE.read_bytes()
    except OSError as exc:
        fail(f"cannot read {SOURCE}: {exc}")

    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        fail(f"entry_line.txt is not valid UTF-8: {exc}")

    # The file holds the line plus its trailing newline; the judged line is
    # the content with that single trailing newline removed.
    line = text[:-1] if text.endswith("\n") else text

    if "\n" in line or "\r" in line:
        fail("entry must be a single line")
    if not line.strip():
        fail("entry must not be only whitespace")
    if not 1 <= len(line) <= MAX_CHARS:
        fail(f"entry is {len(line)} characters, must be 1-{MAX_CHARS}")

    # MAKEFUN_OUTPUT_DIR names the output directory; if it ends in .txt it
    # names the entry file itself. Default is the grader's /output/entry.txt.
    out = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    target = Path(out) if out.endswith(".txt") else Path(out) / "entry.txt"

    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        # The grader reads /output as a different user, so the output
        # directory must be readable and enterable by any user (0755).
        # Guarded: a chmod failure must not break the write path.
        try:
            os.chmod(target.parent, 0o755)
        except OSError:
            pass
        # Atomic write: stage in the same directory, then rename into place,
        # so a grader never observes a half-written entry.txt.
        fd, tmp_name = tempfile.mkstemp(
            prefix=".entry-", suffix=".tmp", dir=str(target.parent)
        )
        try:
            with os.fdopen(fd, "wb") as tmp:
                tmp.write(raw)
            # mkstemp creates the temp file mode 0600; os.replace keeps
            # that mode, and the grader reads entry.txt as another user,
            # so the file must end up readable by any user (0644).
            try:
                os.chmod(tmp_name, 0o644)
            except OSError:
                pass
            os.replace(tmp_name, target)
            try:
                os.chmod(target, 0o644)
            except OSError:
                pass
        except BaseException:
            try:
                os.unlink(tmp_name)
            except OSError:
                pass
            raise
    except OSError as exc:
        fail(f"cannot write {target}: {exc}")

    written = target.read_bytes()
    if written != raw:
        fail("verification failed: written bytes differ from entry_line.txt")
    if hashlib.sha256(written).hexdigest() != hashlib.sha256(raw).hexdigest():
        fail("verification failed: sha256 mismatch against entry_line.txt")

    # Report the modes the grader will see, so a permissions regression is
    # visible in the run log instead of surfacing only at grade time.
    try:
        file_mode = oct(os.stat(target).st_mode & 0o777)
        dir_mode = oct(os.stat(target.parent).st_mode & 0o777)
    except OSError:
        file_mode = dir_mode = "unknown"

    print(
        f"wrote {target} ({len(line)} chars, {len(raw)} bytes, "
        f"sha256 {hashlib.sha256(raw).hexdigest()[:16]}..., "
        f"file mode {file_mode}, dir mode {dir_mode})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
