#!/usr/bin/env python3
"""Host-only regressions. Extract ONLY insert_file, never source/install AK3."""
import argparse
import json
import pathlib
import shutil
import subprocess
import tempfile

parser = argparse.ArgumentParser()
parser.add_argument("--source", type=pathlib.Path, default=pathlib.Path(__file__).resolve().parents[2] / "tools/ak3-core.sh")
parser.add_argument("--json", type=pathlib.Path)
args = parser.parse_args()
source = args.source.read_text()
start = source.index("insert_file() {")
end = source.index("\n}", start) + 2
helper = source[start:end] + "\n"
BASE = "head\nANCHOR\ntail\n"
PATCH = "INSERTED\n"
# mode, anchor, search marker, target text (None = missing), patch exists, expected success, expected content
cases = [
    ("before-middle", "before", "ANCHOR", "INSERTED", BASE, True, True, "head\nINSERTED\n\nANCHOR\ntail\n"),
    ("space-path", "before", "ANCHOR", "INSERTED", BASE, True, True, "head\nINSERTED\n\nANCHOR\ntail\n"),
    ("after-middle", "after", "ANCHOR", "INSERTED", BASE, True, True, "head\nANCHOR\nINSERTED\n\ntail\n"),
    ("before-first", "before", "head", "INSERTED", BASE, True, True, "INSERTED\n\nhead\nANCHOR\ntail\n"),
    ("after-first", "after", "head", "INSERTED", BASE, True, True, "head\nINSERTED\n\nANCHOR\ntail\n"),
    ("before-last", "before", "tail", "INSERTED", BASE, True, True, "head\nANCHOR\nINSERTED\n\ntail\n"),
    ("after-last", "after", "tail", "INSERTED", BASE, True, True, "head\nANCHOR\ntail\nINSERTED\n"),
    ("missing-before", "before", "ABSENT", "INSERTED", BASE, True, False, BASE),
    ("missing-after", "after", "ABSENT", "INSERTED", BASE, True, False, BASE),
    ("missing-patch", "after", "ANCHOR", "INSERTED", BASE, False, False, BASE),
    ("invalid-mode", "other", "ANCHOR", "INSERTED", BASE, True, False, BASE),
    ("invalid-marker", "after", "ANCHOR", "[", BASE, True, False, BASE),
    ("invalid-anchor", "after", "[", "INSERTED", BASE, True, False, BASE),
    ("missing-target", "after", "ANCHOR", "INSERTED", None, True, False, None),
    ("already-present", "after", "ABSENT", "INSERTED", "head\nINSERTED\ntail\n", False, True, "head\nINSERTED\ntail\n"),
    ("first-of-two", "before", "ANCHOR", "INSERTED", "head\nANCHOR\nANCHOR\ntail\n", True, True, "head\nINSERTED\n\nANCHOR\nANCHOR\ntail\n"),
    ("empty-target", "after", "ANCHOR", "INSERTED", "", True, False, ""),
]
results = []
assert shutil.which("busybox"), "host BusyBox required"
# Run both with BusyBox ash; use explicit applet paths to guarantee separate sed/grep/cut implementations.
for applets, prefix in [("busybox", "busybox "), ("gnu", "/usr/bin/")]:
    harness = 'PATCH="$1"; . "$2"; shift 2; '
    harness += "; ".join(f'{name}() {{ {prefix}{name} "$@"; }}' for name in ("grep", "sed", "cut"))
    harness += '; insert_file "$@"'
    for name, mode, anchor, marker, data, has_patch, good, expected in cases:
        with tempfile.TemporaryDirectory(prefix="ak3-insert-") as directory:
            d = pathlib.Path(directory)
            (d / "helper.sh").write_text(helper)
            f = d / "fixture"
            # Test the existing conventional path plus paths containing spaces.
            if name == "space-path":
                f = d / "fixture with spaces"
            if data is not None:
                f.write_text(data)
            patch = d / "snippet"
            if has_patch:
                patch.write_text(PATCH)
            result = subprocess.run(["busybox", "ash", "-c", harness, "fixture", str(d), str(d/"helper.sh"), str(f), marker, mode, anchor, "snippet"], timeout=5, capture_output=True, text=True)
            actual = f.read_text() if f.exists() else None
            ok = (result.returncode == 0) == good and actual == expected
            # Check successful once-only insertions are idempotent.
            if ok and good and actual is not None:
                r2 = subprocess.run(["busybox", "ash", "-c", harness, "fixture", str(d), str(d/"helper.sh"), str(f), marker, mode, anchor, "snippet"], timeout=5, capture_output=True, text=True)
                ok = r2.returncode == 0 and f.read_text() == actual
            results.append(dict(applets=applets, case=name, pass_=ok, exit=result.returncode))
            print(f"{applets:7} {name:18} {'PASS' if ok else 'FAIL'}")
passed = sum(r["pass_"] for r in results)
summary = dict(passed=passed, total=len(results), cases=results)
if args.json:
    args.json.write_text(json.dumps(summary, indent=2)+"\n")
print(f"{passed}/{len(results)} passed")
raise SystemExit(0 if passed == len(results) else 1)
