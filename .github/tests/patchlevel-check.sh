#!/usr/bin/env bash
# Run: bash .github/tests/patchlevel-check.sh
# Extract only the two date checks; mock properties and installer output.
root="$(cd "$(dirname "$0")/../.." && pwd)"
for name in do_levelcheck do_vendorlevelcheck; do
    fn="$(awk -v start="$name() {" '$0 == start {inside=1} inside{print} inside && /^\}$/{exit}' "$root/META-INF/com/google/android/update-binary")"
    [[ "$fn" == "$name"* ]] || exit 2
    eval "$fn" || exit 2
done
file_getprop() {
    case "$2" in
        supported.patchlevels|supported.vendorpatchlevels) printf '%s\n' "$configured";;
        ro.build.version.security_patch|ro.vendor.build.security_patch) printf '%s\n' "$reported";;
        *) return 1;;
    esac
}
ui_print() { :; }
abort() { exit 42; }
pass=0
fail=0
run_case() {
    local label="$1" configured="$2" reported="$3" expected="$4"
    ( "$name" )
    local status=$?
    if [[ "$status" == "$expected" ]]; then
        printf 'PASS: %s %s\n' "$name" "$label"
        pass=$((pass+1))
    else
        printf 'FAIL: %s %s: expected %s, got %s\n' "$name" "$label" "$expected" "$status"
        fail=$((fail+1))
    fi
}
for name in do_levelcheck do_vendorlevelcheck; do
    run_case disabled '' '' 1
    run_case in_range '2024-01 - 2024-12' '2024-06-05' 0
    run_case lower '2024-01 - 2024-12' '2024-01-01' 0
    run_case upper '2024-01 - 2024-12' '2024-12-05' 0
    run_case below '2024-01 - 2024-12' '2023-12-05' 42
    run_case above '2024-01 - 2024-12' '2025-01-05' 42
    run_case minimum_equal '2024-01 -' '2024-01-05' 0
    run_case minimum_below '2024-01 -' '2023-12-05' 42
    run_case maximum_equal '- 2024-12' '2024-12-05' 0
    run_case maximum_above '- 2024-12' '2025-01-05' 42
    run_case missing '2024-01 - 2024-12' '' 42
    run_case unreadable '2024-01 - 2024-12' 'unknown' 42
    run_case blank '2024-01 - 2024-12' '    ' 42
    run_case minimum_missing '2024-01 -' '' 42
    run_case maximum_missing '- 2024-12' '' 42
done
printf '%s passed, %s failed\n' "$pass" "$fail"
[[ "$fail" == 0 ]]
