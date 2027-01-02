#!/usr/bin/env python3
"""Exercise the actual restore_file helper only; never source the installer."""
import argparse
import pathlib
import re
import subprocess
import tempfile
import os
import stat
import json

args = argparse.ArgumentParser()
args.add_argument("source", type=pathlib.Path)
a = args.parse_args()
source = a.source.read_text()
match = re.search(r'^restore_file\(\) \{.*?(?:\n\}|; \})', source, re.M | re.S)
assert match, "restore_file not found"
helper = match.group(0)
cases = ["normal", "missing-target", "missing-backup", "retry", "copy-failure",
         "directory-target", "directory-symlink-target", "space-name", "glob-name",
         "dash-name", "metadata", "remove-failure", "backup-directory"]
results = []
for shell in ("bash", "busybox"):
    for case in cases:
        with tempfile.TemporaryDirectory(prefix="restore-file-") as td:
            d = pathlib.Path(td)
            name = {"space-name": "init file.rc", "glob-name": "init[1].rc",
                    "dash-name": "-init.rc"}.get(case, "init.rc")
            target = d / name
            backup = d / (name + "~")
            if case != "missing-target" and case not in ("directory-target", "directory-symlink-target"):
                target.write_bytes(b"modified\n")
            if case == "directory-target":
                target.mkdir()
            if case == "directory-symlink-target":
                (d / "directory").mkdir()
                target.symlink_to(d / "directory", target_is_directory=True)
            if case == "backup-directory":
                backup.mkdir()
            elif case != "missing-backup":
                backup.write_bytes(b"original\n")
                backup.chmod(0o640)
                os.utime(backup, (1234567890, 1234567890))
            if case == "glob-name":
                (d / "init1.rc").write_bytes(b"decoy target\n")
                (d / "init1.rc~").write_bytes(b"decoy backup\n")
            def invoke(fail=""):
                prefix = "cp() { if [ \"$FAIL\" = copy ]; then return 7; fi; "
                prefix += "busybox cp \"$@\"; }\n" if shell == "busybox" else "command cp \"$@\"; }\n"
                prefix += "rm() { if [ \"$FAIL\" = remove ]; then return 9; fi; "
                prefix += "busybox rm \"$@\"; }\n" if shell == "busybox" else "command rm \"$@\"; }\n"
                cmd = ["busybox", "ash"] if shell == "busybox" else ["bash"]
                return subprocess.run(cmd + ["-c", prefix+helper+'\nrestore_file "$1"', "fixture", name],
                                      cwd=d, env={**os.environ, "FAIL":fail},capture_output=True,text=True)
            r=invoke("copy" if case in ("copy-failure","retry") else "remove" if case=="remove-failure" else "")
            if case in ("copy-failure", "retry"):
                ok = r.returncode == 7 and backup.is_file() and backup.read_bytes()==b"original\n" and target.read_bytes()==b"modified\n"
                if case == "retry":
                    r2=invoke()
                    ok = ok and r2.returncode==0 and not backup.exists() and target.read_bytes()==b"original\n"
            elif case in ("directory-target", "directory-symlink-target"):
                ok = r.returncode != 0 and backup.is_file() and backup.read_bytes()==b"original\n" and not any(target.iterdir())
            elif case=="backup-directory":
                ok = r.returncode != 0 and backup.is_dir() and target.read_bytes()==b"modified\n"
            elif case=="remove-failure":
                ok = r.returncode == 9 and backup.is_file() and target.read_bytes()==b"original\n"
            elif case=="missing-backup":
                ok = r.returncode==0 and not backup.exists() and target.read_bytes()==b"modified\n"
            else:
                ok = r.returncode==0 and not backup.exists() and target.is_file() and target.read_bytes()==b"original\n"
                if case=="glob-name":
                    ok = ok and (d / "init1.rc").is_file() and (d / "init1.rc~").is_file() and (d / "init1.rc").read_bytes()==b"decoy target\n" and (d / "init1.rc~").read_bytes()==b"decoy backup\n"
                if case=="metadata":
                    ok = ok and stat.S_IMODE(target.stat().st_mode)==0o640 and int(target.stat().st_mtime)==1234567890
            results.append({"shell":shell,"case":case,"pass":bool(ok),"status":r.returncode})
print(json.dumps(results,indent=2))
print(f"{sum(x['pass'] for x in results)}/{len(results)} passed")
raise SystemExit(0 if all(x["pass"] for x in results) else 1)
