#!/bin/sh
# Builds libass and what it needs (FriBidi, FreeType, HarfBuzz) as static, position-independent libraries for one Android
# ABI, for build-android-media.sh's ALKEMYO_HAVE_LIBASS (ABI 4: full ASS/SSA rendering, automailSubtitleFormatsPolicy).
# Versions are the Apple player's pins (scripts/apple-source-manifest.py). Every archive is checked against its sha256
# below before it is unpacked. No fontconfig (Android has none): system fonts come from the default font that
# alkemyo_media.c names on Android, after the file's own embedded fonts. HarfBuzz is built without libstdc++.
# libass (ISC), FreeType (FTL) and HarfBuzz (MIT) are linked into libalkemyo_media.so; FriBidi (LGPL-2.1) stays its own
# shared library, lib/libfribidi.so (unversioned soname, 16 KB pages), packaged beside it like FFmpeg's. The four licence
# texts go to <prefix>/licenses for Dependency licenses.
# Needs meson, ninja and xz on the build machine.
# Usage: build-android-libass.sh <ndk root> <arm64-v8a|armeabi-v7a|x86_64> <sources dir> <prefix>
#   <sources dir> holds the four archives under the names below (they are downloaded there when missing).
#   <ndk root> "host" builds for this machine instead (a check of the recipe; never shipped).
set -eu
ndk=$1; abi=$2; sources=$3; prefix=$4
mkdir -p "$sources" "$prefix"
sources=$(cd "$sources" && pwd); prefix=$(cd "$prefix" && pwd)
work=$(mktemp -d); trap 'rm -rf "$work"' EXIT

# name|file|sha256|url
archives='fribidi|fribidi-1.0.16.tar.xz|1b1cde5b235d40479e91be2f0e88a309e3214c8ab470ec8a2744d82a5a9ea05c|https://github.com/fribidi/fribidi/releases/download/v1.0.16/fribidi-1.0.16.tar.xz
freetype|freetype-2.14.3.tar.xz|36bc4f1cc413335368ee656c42afca65c5a3987e8768cc28cf11ba775e785a5f|https://download.savannah.gnu.org/releases/freetype/freetype-2.14.3.tar.xz
harfbuzz|harfbuzz-14.2.0.tar.xz|94017020f96d025bb66ae91574e4cf334bcad23e8175a8a40565b3721bc2eaff|https://github.com/harfbuzz/harfbuzz/releases/download/14.2.0/harfbuzz-14.2.0.tar.xz
libass|libass-0.17.5.tar.xz|2dca25c0e0c837ddf00b52011b3f82cac1e4ddd3ad018227806b0c2288864acc|https://github.com/libass/libass/releases/download/0.17.5/libass-0.17.5.tar.xz'

sha() { if command -v sha256sum >/dev/null; then sha256sum "$1" | cut -d' ' -f1; else shasum -a 256 "$1" | cut -d' ' -f1; fi; }
echo "$archives" | while IFS='|' read -r name file sum url; do
  [ -f "$sources/$file" ] || curl -sSfL -o "$sources/$file" "$url"
  [ "$(sha "$sources/$file")" = "$sum" ] || { echo "$file: sha256 does not match the pin" >&2; exit 1; }
  mkdir -p "$work/$name" && xz -dc "$sources/$file" | tar -x -C "$work/$name" --strip-components 1
done

cross=; cc=cc
if [ "$ndk" != host ]; then
  case "$(uname -s)" in Darwin) host=darwin-x86_64 ;; *) host=linux-x86_64 ;; esac
  case "$abi" in arm64-v8a) triple=aarch64-linux-android; cpu=aarch64 ;; armeabi-v7a) triple=armv7a-linux-androideabi; cpu=arm ;; x86_64) triple=x86_64-linux-android; cpu=x86_64 ;; *) echo "unknown ABI $abi" >&2; exit 2 ;; esac
  bin="$ndk/toolchains/llvm/prebuilt/$host/bin"
  cross="$work/android.ini"; cc="$bin/${triple}29-clang"
  cat > "$cross" <<EOF
[binaries]
c = '$bin/${triple}29-clang'
cpp = '$bin/${triple}29-clang++'
ar = '$bin/llvm-ar'
strip = '$bin/llvm-strip'
pkg-config = 'pkg-config'

[host_machine]
system = 'android'
cpu_family = '$cpu'
cpu = '$cpu'
endian = 'little'
EOF
fi

export PKG_CONFIG_LIBDIR="$prefix/lib/pkgconfig" PKG_CONFIG_PATH=
build() { # name, meson options...
  name=$1; shift
  set -- setup "$work/$name/build" "$work/$name" --prefix "$prefix" --libdir lib --buildtype release \
    --default-library static -Db_staticpic=true -Dwrap_mode=nodownload "$@"
  [ -n "$cross" ] && set -- "$@" --cross-file "$cross"
  meson "$@"
  ninja -C "$work/$name/build" install
}
build fribidi -Ddocs=false -Dbin=false -Dtests=false -Ddeprecated=false
# FriBidi as a shared library of its own (LGPL-2.1: replaceable), from the static build: an unversioned soname, as Android's
# loader needs, and 16 KB pages. libass is built against it; build-android-media.sh links to the .so.
"$cc" -shared -o "$prefix/lib/libfribidi.so" -Wl,--whole-archive "$prefix/lib/libfribidi.a" -Wl,--no-whole-archive \
  -Wl,-soname,libfribidi.so -Wl,--no-undefined -Wl,-z,max-page-size=16384 -Wl,--build-id=sha1
rm "$prefix/lib/libfribidi.a"
build freetype -Dharfbuzz=disabled -Dpng=disabled -Dzlib=disabled -Dbzip2=disabled -Dbrotli=disabled -Dtests=disabled
build harfbuzz -Dfreetype=enabled -Dglib=disabled -Dgobject=disabled -Dcairo=disabled -Dchafa=disabled -Dicu=disabled \
  -Dgraphite2=disabled -Dpng=disabled -Dzlib=disabled -Dtests=disabled -Dintrospection=disabled -Ddocs=disabled \
  -Dutilities=disabled -Dbenchmark=disabled -Dsubset=disabled -Draster=disabled -Dvector=disabled -Dgpu=disabled \
  -Dwith_libstdcxx=false
# The x86_64 (emulator) build leaves libass's assembly out, so it needs no nasm; arm64 uses the compiler's assembler.
# libass has no 32-bit ARM assembly, so armeabi-v7a builds the C paths too.
asm=enabled; [ "$abi" = x86_64 ] || [ "$abi" = armeabi-v7a ] && asm=disabled
build libass -Dfontconfig=disabled -Ddirectwrite=disabled -Dcoretext=disabled -Dlibunibreak=disabled \
  -Drequire-system-font-provider=false -Dasm=$asm -Dtest=disabled -Dcompare=disabled -Dprofile=disabled -Dfuzz=disabled \
  -Dcheckasm=disabled
mkdir -p "$prefix/licenses"
cp "$work/libass/COPYING" "$prefix/licenses/libass-ISC.txt"
cp "$work/freetype/docs/FTL.TXT" "$prefix/licenses/FreeType-FTL.txt"
cp "$work/harfbuzz/COPYING" "$prefix/licenses/HarfBuzz-MIT.txt"
cp "$work/fribidi/COPYING" "$prefix/licenses/FriBidi-LGPL-2.1.txt"
echo "$prefix"
