#!/usr/bin/env bash
# Run: bash .github/tests/file-getprop.sh
# Host-only: extract only the two property-reading functions.
root="$(cd "$(dirname "$0")/../.." && pwd)"
tmp="$(mktemp -d)" || exit 2
trap 'rm -rf "$tmp"' EXIT
pass=0
fail=0
run_case() {
    local label="$1" key="$2" contents="$3" expected="$4"
    printf '%s' "$contents" > "$tmp/test properties"
    printf '%s' "$expected" > "$tmp/expected"
    file_getprop "$tmp/test properties" "$key" > "$tmp/actual" 2>/dev/null
    local status=$?
    if [[ "$status" == 0 ]] && cmp -s "$tmp/expected" "$tmp/actual"; then
        printf 'PASS: %s %s\n' "$source" "$label"
        pass=$((pass+1))
    else
        printf 'FAIL: %s %s (exit %s)\n' "$source" "$label" "$status"
        fail=$((fail+1))
    fi
}
for source in tools/ak3-core.sh META-INF/com/google/android/update-binary; do
    fn="$(awk '/^file_getprop\(\) \{/ { if ($0 ~ /\}$/) { print; exit } inside=1 } inside { print } inside && /^\}$/ { exit }' "$root/$source")"
    [[ "$fn" == file_getprop* ]] || exit 2
    eval "$fn" || exit 2
    run_case dotted 'do.devicecheck' $'do.devicecheck=1\ndo_devicecheck=0\n' $'1\n'
    run_case absent 'ro.build.version.release' $'ro_build_version_release=99\n' ''
    run_case duplicate 'ro.build.version.release' $'ro.build.version.release=13\nro.build.version.release=14\nro-build-version-release=99\n' $'14\n'
    run_case equals 'kernel.string' $'kernel.string=foo=bar=baz\n' $'foo=bar=baz\n'
    run_case empty 'do.cleanup' $'do.cleanup=1\ndo.cleanup=\ndo_cleanup=0\n' $'\n'
    run_case prefix 'ro.product.device' $'ro.product.device=sun\nro.product.device.extra=moon\n' $'sun\n'
    run_case spaces 'kernel.string' $'kernel.string=  a kernel  \n' $'  a kernel  \n'
    run_case comments 'do.modules' $'do.modules=1\n# do.modules=0\n do.modules=0\n' $'1\n'
    run_case no_newline 'do.modules' 'do.modules=1' $'1\n'
    run_case literal 'demo[1]' $'demo[1]=yes\ndemo1=no\n' $'yes\n'
    run_case backslash 'demo\x' $'demo\\x=yes\ndemox=no\n' $'yes\n'
    file_getprop "$tmp/missing" 'do.modules' > "$tmp/actual" 2>/dev/null
    if [[ $? == 0 && ! -s "$tmp/actual" ]]; then
        printf 'PASS: %s missing file\n' "$source"
        pass=$((pass+1))
    else
        printf 'FAIL: %s missing file\n' "$source"
        fail=$((fail+1))
    fi
done
printf '%s passed, %s failed\n' "$pass" "$fail"
[[ "$fail" == 0 ]]
