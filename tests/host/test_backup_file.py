#!/usr/bin/env python3
"""Test only the extracted backup_file helper, never the installer."""
import argparse
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import tempfile

parser = argparse.ArgumentParser()
parser.add_argument("source", type=Path)
args = parser.parse_args()
match = re.search(r"^backup_file\(\) \{.*?(?:\n\}|; \})",
                  args.source.read_text(), re.M | re.S)
assert match
helper = match.group()
restore = re.search(r"^restore_file\(\) \{.*?(?:\n\}|; \})",
                    args.source.read_text(), re.M | re.S)
assert restore
cases = ["normal", "existing-backup", "missing-source", "directory-source",
         "directory-backup", "symlink-directory-backup", "dangling-backup",
         "symlink-file-backup", "symlink-source", "space-name", "glob-name",
         "dash-name", "metadata", "partial-copy", "retry-copy", "mktemp-failure",
         "publish-failure", "competing-backup", "competing-directory", "competing-dangling", "roundtrip"]
results = []
original = b"original file content\n"
for shell in ("bash", "busybox"):
    cmd = ["bash"] if shell == "bash" else ["busybox", "ash"]
    tool = "command" if shell == "bash" else "busybox"
    for case in cases:
        with tempfile.TemporaryDirectory(prefix="backup-file-") as td:
            d = Path(td)
            name = {"space-name":"init file.rc", "glob-name":"init[1].rc",
                    "dash-name":"-init.rc"}.get(case, "init.rc")
            src = d / name
            dest = d / (name + "~")
            if case == "directory-source":
                src.mkdir()
            elif case == "symlink-source":
                (d/"actual").write_bytes(original)
                src.symlink_to(d/"actual")
            elif case != "missing-source":
                src.write_bytes(original)
                src.chmod(0o640)
                os.utime(src, (1234567890, 1234567890))
            if case == "existing-backup":
                dest.write_bytes(b"existing")
            if case == "directory-backup":
                dest.mkdir()
            if case == "symlink-directory-backup":
                (d/"existing-dir").mkdir()
                dest.symlink_to(d/"existing-dir")
            if case == "dangling-backup":
                dest.symlink_to(d/"missing")
            if case == "symlink-file-backup":
                (d/"existing").write_bytes(b"existing")
                dest.symlink_to(d/"existing")
            if case == "glob-name":
                (d/"init1.rc").write_bytes(b"decoy")
            def invoke(fail=""):
                wrappers = f"""
cp() {{
  if [ "$FAIL" = copy ]; then
    for last in "$@"; do :; done
    printf partial > "$last"
    return 7
  fi
  {tool} cp "$@"
}}
mktemp() {{
  [ "$FAIL" = mktemp ] && return 8
  {tool} mktemp "$@"
}}
ln() {{
  [ "$FAIL" = publish ] && return 9
  if [ "$FAIL" = competing ] || [ "$FAIL" = competingdir ] || [ "$FAIL" = competinglink ]; then
    for last in "$@"; do :; done
    case "$FAIL" in
      competing) printf competing > "$last";;
      competingdir) mkdir "$last";;
      competinglink) {tool} ln -s missing "$last";;
    esac
  fi
  {tool} ln "$@"
}}
rm() {{ {tool} rm "$@"; }}
"""
                return subprocess.run(cmd+["-c",wrappers+"\n"+helper+'\nbackup_file "$1"', "test", name],
                    cwd=d,env={**os.environ,"FAIL":fail},capture_output=True,text=True,timeout=10)
            failure = {"partial-copy":"copy","retry-copy":"copy","mktemp-failure":"mktemp",
                       "publish-failure":"publish","competing-backup":"competing",
                       "competing-directory":"competingdir","competing-dangling":"competinglink"}.get(case,"")
            r = invoke(failure)
            if case == "roundtrip":
                backup_ok = r.returncode == 0 and dest.is_file() and dest.read_bytes() == original
                src.write_bytes(b"modified")
                restored = subprocess.run(cmd+["-c",restore.group()+'\nrestore_file "$1"', "test", name],
                                          cwd=d, capture_output=True,text=True,timeout=10)
                ok = (backup_ok and restored.returncode == 0 and not dest.exists()
                      and src.read_bytes() == original)
                results.append({"shell":shell,"case":case,"pass":bool(ok),"status":restored.returncode})
                continue
            temps = lambda: list(d.glob(name.replace("[","[[]")+"~.??????"))
            if case == "existing-backup":
                ok = r.returncode != 0 and dest.read_bytes() == b"existing"
            elif case == "directory-backup":
                ok = r.returncode != 0 and dest.is_dir() and not any(dest.iterdir())
            elif case == "symlink-directory-backup":
                ok = r.returncode != 0 and dest.is_symlink() and not any((d/"existing-dir").iterdir())
            elif case == "dangling-backup":
                ok = r.returncode != 0 and dest.is_symlink() and not (d/"missing").exists()
            elif case == "symlink-file-backup":
                ok = r.returncode != 0 and dest.is_symlink() and (d/"existing").read_bytes()==b"existing"
            elif case in ("missing-source","directory-source"):
                ok = r.returncode != 0 and not dest.exists() and not dest.is_symlink()
            elif case in ("partial-copy","retry-copy","mktemp-failure","publish-failure"):
                code = {"copy":7,"mktemp":8,"publish":9}[failure]
                ok = r.returncode==code and not dest.exists() and not dest.is_symlink() and not temps()
                if case == "retry-copy":
                    r2 = invoke()
                    ok = ok and r2.returncode==0 and dest.is_file() and dest.read_bytes()==original
            elif case == "competing-backup":
                ok = r.returncode!=0 and dest.is_file() and dest.read_bytes()==b"competing"
            elif case == "competing-directory":
                ok = r.returncode!=0 and dest.is_dir() and not any(dest.iterdir())
            elif case == "competing-dangling":
                ok = r.returncode!=0 and dest.is_symlink() and not (d/"missing").exists()
            else:
                ok = r.returncode==0 and dest.is_file() and not dest.is_symlink() and dest.read_bytes()==original
                if case == "metadata" and ok:
                    ok = stat.S_IMODE(dest.stat().st_mode)==0o640 and int(dest.stat().st_mtime)==1234567890
                if case == "glob-name":
                    ok = ok and (d/"init1.rc").read_bytes()==b"decoy" and not (d/"init1.rc~").exists()
            ok = ok and not temps()
            if src.is_file(): ok = ok and src.read_bytes()==original
            results.append({"shell":shell,"case":case,"pass":bool(ok),"status":r.returncode})
print(json.dumps(results,indent=2))
print(f"{sum(r['pass'] for r in results)}/{len(results)} passed")
raise SystemExit(0 if all(r["pass"] for r in results) else 1)
