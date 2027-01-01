# AnyKernel3 fork-only insert_file regression (Pop, 2 Jan 2027)

The helper in `tools/ak3-core.sh` originally treats a missing anchor as line zero (or one after applying the offset). With BusyBox sed, `0r` can read the snippet after multiple lines. In the "before first line" case the old implementation likewise inserts repeatedly. A missing snippet can leave a blank line and still report success. The candidate validates the target, search status, position, patch file and anchor before any edit; it handles insertion before the first line without address 0. It preserves existing whitespace for normal insertion and the idempotent marker check. Missing/invalid inputs return nonzero with the original text unchanged in our host fixtures.

Run:
```sh
python3 tests/host/test_insert_file.py
```

Fixture harness extracts only `insert_file` into a disposable text file. BusyBox ash runs the helper twice for applicable successful cases, with explicit BusyBox and GNU grep/sed/cut implementations. No whole AK3 script is sourced, no binaries shipped in the Android installer are executed, no kernel or update image is built, and no devices are accessed. Host BusyBox 1.36.1, ShellCheck 0.9.0.

- Baseline fork master `41f04bdb4ee30a44e429c2c1131d5e8bb32b15f1`: 18/34 fixtures pass.
- Candidate: 34/34 fixtures pass, including first/last/middle anchors, missing anchors and snippet, invalid position/regex, empty/missing file, path with spaces and idempotence.
- Extracted candidate: ShellCheck Bash warning/error severity clean (approximation; BusyBox dynamic tests used for real host behavior). Entire script parses using BusyBox ash `-n`; Git diff check clean.
- The function still uses two in-place sed edits; this change is not a transactional I/O solution, nor proof of safety for arbitrary files or recovery/device behavior.

Keep this branch on the user's fork. Pop's native host fixtures are complete and Codex has verified the exact candidate. Windows is available if a further independent check is needed; no merge into the fork's default branch without Deen's decision. Do not submit upstream.

Independent Qwen, Gemma4, Granite advisory reviews returned after a 26.84% five-minute GPU gate. Qwen suggested permitting empty targets despite missing anchor; rejected against intended no-mutation behavior. Gemma4 misread baseline failures as candidate failures; Granite approved but miscounted case totals. The actual test JSON and source take precedence over advisory model claims.
