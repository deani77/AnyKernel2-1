# Host-only restore_file regression

Run on Linux with Python 3, Bash, and BusyBox:

    python3 tests/host/test_restore_file.py tools/ak3-core.sh

The test extracts only the actual restore_file function and invokes it against
temporary text fixtures. It does not source or run AnyKernel's installer or
access a boot image/partition. Tests cover successful restoration, metadata,
missing backup/target, retry after an injected copy error, directory and
directory-symlink targets, whitespace/glob/option-like filenames, and injected
cleanup failure. Both GNU utilities and BusyBox 1.36.1 are exercised.

On the pinned base 41f04bdb4ee30a44e429c2c1131d5e8bb32b15f1 the suite passes
12/26 cases. The change passes all 26. The packaged ARM BusyBox and on-device
installer behavior have not been validated.
