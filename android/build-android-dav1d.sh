#!/bin/sh
# Builds dav1d (AV1, BSD-2-Clause) as a static, position-independent library for one Android ABI. build-ffmpeg.py links it into
# libavcodec.so (--dav1d-prefix), for devices without an AV1 decoder. The version and archive are Linux's pins (linux/linux-player-sources.json); the archive is
# checked against its sha256 before it is unpacked. The licence text goes to <prefix>/licenses for Dependency licenses.
# Needs meson and ninja on the build machine.
# Usage: build-android-dav1d.sh <ndk root> <arm64-v8a|armeabi-v7a|x86_64> <sources dir> <prefix>
#   <ndk root> "host" builds for this machine instead (a check of the recipe; never shipped).
set -eu
ndk=$1; abi=$2; sources=$3; prefix=$4
root=$(cd "$(dirname "$0")/.." && pwd)
mkdir -p "$sources" "$prefix"
sources=$(cd "$sources" && pwd); prefix=$(cd "$prefix" && pwd)
work=$(mktemp -d); trap 'rm -rf "$work"' EXIT
pin() { python3 -c 'import json, sys; print(json.load(open(sys.argv[1]))["sources"]["dav1d"][sys.argv[2]])' "$root/linux/linux-player-sources.json" "$1"; }
sha() { if command -v sha256sum >/dev/null; then sha256sum "$1" | cut -d' ' -f1; else shasum -a 256 "$1" | cut -d' ' -f1; fi; }
file="$sources/dav1d-$(pin version).tar.xz"
[ -f "$file" ] || curl -sSfL -o "$file" "$(pin mirror)"
[ "$(sha "$file")" = "$(pin sha256)" ] || { echo "$file: sha256 does not match the pin" >&2; exit 1; }
mkdir "$work/dav1d" && xz -dc "$file" | tar -x -C "$work/dav1d" --strip-components 1

# The x86_64 (emulator) build leaves the assembly out, so it needs no nasm; the ARM ones use the compiler's assembler.
asm=true; [ "$abi" = x86_64 ] && asm=false
set -- setup "$work/build" "$work/dav1d" --prefix "$prefix" --libdir lib --buildtype release --default-library static \
  -Db_staticpic=true -Dwrap_mode=nodownload -Denable_tools=false -Denable_tests=false -Denable_asm=$asm
if [ "$ndk" != host ]; then
  case "$(uname -s)" in Darwin) host=darwin-x86_64 ;; *) host=linux-x86_64 ;; esac
  case "$abi" in arm64-v8a) triple=aarch64-linux-android; cpu=aarch64 ;; armeabi-v7a) triple=armv7a-linux-androideabi; cpu=arm ;; x86_64) triple=x86_64-linux-android; cpu=x86_64 ;; *) echo "unknown ABI $abi" >&2; exit 2 ;; esac
  bin="$ndk/toolchains/llvm/prebuilt/$host/bin"
  machine=$cpu; [ "$cpu" = arm ] && machine=armv7a
  cat > "$work/android.ini" <<EOF
[binaries]
c = '$bin/${triple}29-clang'
ar = '$bin/llvm-ar'
strip = '$bin/llvm-strip'
pkg-config = 'pkg-config'

[host_machine]
system = 'android'
cpu_family = '$cpu'
cpu = '$machine'
endian = 'little'
EOF
  set -- "$@" --cross-file "$work/android.ini"
fi
meson "$@"
ninja -C "$work/build" install
mkdir -p "$prefix/licenses"
cp "$work/dav1d/COPYING" "$prefix/licenses/dav1d-COPYING.txt"
echo "$prefix"
