# Host-only backup helper regression tests

Run from the repository root:

```sh
python3 tests/host/test_backup_file.py tools/ak3-core.sh
python3 tests/host/test_restore_file.py tools/ak3-core.sh
```

Requires Python 3, Bash, and a Linux BusyBox with the standard `cp`,
`mktemp`, `ln -T` and `rm` applets. The fixtures extract only the named
shell helpers and operate in disposable directories. They never source the
installer or run boot, kernel, partition or device commands. GNU tools and
BusyBox 1.36.1 are tested separately on Linux x86-64.

The backup regression covers ordinary files, existing and redirected backup
paths, filenames with spaces/globs/leading dashes, copied mode/time,
partial-copy failure, retry, temporary-file/publication failure, a competing
path created at publication, and backup/modify/restore. Atomic publication
uses an additional hard link in the same directory; the temporary name is
removed on completion or ordinary failure. The helper refuses filesystems
that do not support this operation. This does not establish power-loss
durability, verify the bundled ARM BusyBox on a device, or certify a
flashable installation.

Baseline: existing restore-file branch before changing backup_file, 17/42.
Candidate: 42/42 backup cases plus 26/26 existing restore cases.
