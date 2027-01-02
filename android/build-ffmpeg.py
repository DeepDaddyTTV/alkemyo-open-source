#!/usr/bin/env python3
"""Builds the pinned LGPL FFmpeg that AUTOMAIL ships on Windows, Linux and Android.

Owner decision 2026-10-28 16:07Z ("Bundle LGPL FFmpeg on all three"): each of those apps carries its own FFmpeg as
replaceable shared libraries, built from the same release the Apple players use (scripts/player-ffmpeg-source.json).
The build is LGPL version 2.1 or later only (owner 2026-10-29 07:09Z: no GPL, no version3, and none of gnutls, gmp,
nettle or OpenSSL): the script refuses --enable-version3, GPL and nonfree, and checks FFmpeg's own config.h afterwards.
Windows reaches https through Schannel, Windows' own TLS. Linux uses the distribution's own gnutls (libgnutls30), linked
dynamically and declared in the package's Depends, never built here or bundled (Mac ruling 2026-10-30, as the shipped
.deb already does); the script refuses a gnutls library inside the install prefix. Android takes no TLS or bignum library
at all (FFmpeg there opens local and plain HTTP sources; TLS comes through alkemyo_media's own I/O) and links for 16 KB
pages. zlib is required everywhere: Matroska files pack picture subtitles with it (mkvmerge does so by default), and without
it such a track is empty. Linux and Android link the system's; Windows has none, so the pinned zlib
(android/automail-zlib-source.json) is built here first and linked in statically. A build whose config.h has no zlib is
refused. It writes a receipt (configure line, source hash,
the hash of every library) and the licence texts next to the libraries.

Usage: build-ffmpeg.py --target windows-x64|linux-x64|linux-arm64|android-arm64|android-arm|android-x86_64 --out DIR
                       [--archive ffmpeg-X.tar.xz] [--zlib-archive zlib-X.tar.gz] [--ndk DIR] [--tls-prefix DIR]
                       [--jobs N]
"""
import argparse, hashlib, json, os, pathlib, re, shutil, subprocess, sys, tarfile, urllib.request

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
PIN = ROOT / 'mac/scripts/player-ffmpeg-source.json'
ZLIB_PIN = HERE / 'automail-zlib-source.json'
MINGW = 'x86_64-w64-mingw32-'
TARGETS = ('windows-x64', 'linux-x64', 'linux-arm64', 'android-arm64', 'android-arm', 'android-x86_64')
ANDROID_API = 29
# Sound and subtitles; Android hands video to MediaCodec first.
ANDROID_DECODERS = ('aac', 'aac_latm', 'ac3', 'eac3', 'truehd', 'mlp', 'dca', 'flac', 'alac', 'opus', 'vorbis', 'mp3', 'mp3float', 'mp2',
                    'mp2float', 'mp1', 'mp1float', 'wmav1', 'wmav2', 'wmapro', 'wmalossless',
                    'pcm_u8', 'pcm_s8', 'pcm_s16le', 'pcm_s16be', 'pcm_s24le', 'pcm_s24be', 'pcm_s32le', 'pcm_s32be', 'pcm_f32le', 'pcm_f32be',
                    'pcm_f64le', 'pcm_f64be', 'pcm_bluray', 'pcm_dvd',
                    'ass', 'ssa', 'subrip', 'srt', 'webvtt', 'movtext', 'text', 'dvbsub', 'dvdsub', 'pgssub')
# Pictures the device has no MediaCodec for: AV1 by dav1d, linked in statically (build-android-dav1d.sh),
# the rest by FFmpeg itself. H.264, HEVC, VP8 and VP9 are here for the profiles a device's decoder refuses (10-bit H.264).
ANDROID_VIDEO_DECODERS = ('h264', 'hevc', 'vp8', 'vp9', 'libdav1d', 'mpeg1video', 'mpeg2video', 'mpeg4', 'msmpeg4v1', 'msmpeg4v2', 'msmpeg4v3',
                          'h263', 'flv', 'vc1', 'wmv1', 'wmv2', 'wmv3', 'theora', 'prores', 'mjpeg', 'mjpegb', 'ffv1', 'huffyuv', 'ffvhuff')
PROTOCOLS = ('file', 'http', 'https', 'httpproxy', 'tcp', 'tls', 'crypto', 'data')
# 0.59.0 dvrRecordingModePolicy remux (remuxContainer mp4, alkemyo_media_remux): the one muxer, for a live fragmented MP4
# recording rewritten into one MP4 without re-encoding. spdif is the IEC 61937 packer automail_spdif.c opens with
# av_guess_format("spdif") for AC-3/E-AC-3/DTS/TrueHD passthrough; without it every passthrough open fails.
MUXERS = ('mp4', 'spdif')
FORBIDDEN = ('--enable-gpl', '--enable-nonfree', '--enable-version3', '--enable-openssl', '--enable-gmp', '--enable-libtls')
# gnutls only on Linux, against the distribution's shared library.
SYSTEM_GNUTLS_TARGETS = ('linux-x64', 'linux-arm64')
# Android (owner 2026-10-29): no TLS or bignum library either (mbedtls and gmp force version 3 in FFmpeg's configure):
# https and tls stay off in FFmpeg there.
ANDROID_FORBIDDEN = ('--enable-version3', '--enable-mbedtls', '--enable-openssl', '--enable-gnutls', '--enable-gmp',
                     '--enable-libtls', '--enable-nettle')
# Android 15 devices may use 16 KB pages; every shared library is linked for them.
ANDROID_PAGE_SIZE = 16384


def configure_args(target, prefix, ndk=None, tls_prefix=None, zlib_prefix=None, dav1d_prefix=None):
    """The configure line for one target: shared, no programs, no devices or filters, the MP4 muxer only, explicit hardware and TLS."""
    if target not in TARGETS:
        raise ValueError(f'unknown target {target}')
    args = [f'--prefix={prefix}', '--enable-shared', '--disable-static', '--disable-programs', '--disable-doc',
            '--disable-debug', '--disable-autodetect', '--disable-avdevice', '--disable-avfilter', '--disable-swscale',
            '--disable-encoders', '--disable-muxers', '--enable-muxer=' + ','.join(MUXERS), '--disable-devices', '--disable-protocols',
            '--enable-protocol=' + ','.join(PROTOCOLS)]
    # zlib (packed Matroska tracks, gzip over HTTP): the system's on Linux and Android, a pinned static build on Windows.
    args += ['--enable-zlib']
    if target == 'windows-x64':
        if not zlib_prefix:
            raise ValueError('Windows needs the static zlib prefix')
        args += [f'--extra-cflags=-I{zlib_prefix}/include', f'--extra-ldflags=-L{zlib_prefix}/lib']
    if target == 'windows-x64':
        # Schannel is Windows' own TLS; D3D11VA is the decoder alkemyo_video asks for.
        args += ['--target-os=mingw32', '--arch=x86_64', f'--cross-prefix={MINGW}', '--enable-w32threads', '--enable-d3d11va',
                 '--enable-schannel']
    elif target.startswith('linux-'):
        arch = 'x86_64' if target == 'linux-x64' else 'aarch64'
        # https through the system's gnutls, linked dynamically (never OpenSSL; never a bundled or static gnutls).
        args += [f'--arch={arch}', '--enable-pthreads', '--enable-gnutls']
        if target == 'linux-x64':
            args += ['--enable-vaapi']
        else:
            args += ['--enable-cross-compile', '--target-os=linux', '--cross-prefix=aarch64-linux-gnu-']
    else:
        if not ndk:
            raise ValueError('Android targets need --ndk')
        if not dav1d_prefix:
            raise ValueError('Android targets need --dav1d-prefix (build-android-dav1d.sh)')
        # android-arm is armeabi-v7a: 32-bit Android, which many Google TVs run even on 64-bit chips (owner's TCL, 2026-12-08).
        arch, triple = {'android-arm64': ('aarch64', 'aarch64-linux-android'), 'android-arm': ('arm', 'armv7a-linux-androideabi'),
                        'android-x86_64': ('x86_64', 'x86_64-linux-android')}[target]
        bin_dir = android_bin_dir(ndk)
        args += ['--enable-cross-compile', '--target-os=android', f'--arch={arch}', f'--cc={bin_dir}/{triple}{ANDROID_API}-clang',
                 f'--cxx={bin_dir}/{triple}{ANDROID_API}-clang++', f'--ar={bin_dir}/llvm-ar', f'--nm={bin_dir}/llvm-nm',
                 f'--ranlib={bin_dir}/llvm-ranlib', f'--strip={bin_dir}/llvm-strip', '--enable-pthreads', '--disable-decoders',
                 '--enable-decoder=' + ','.join(ANDROID_DECODERS + ANDROID_VIDEO_DECODERS), f'--extra-ldflags=-Wl,-z,max-page-size={ANDROID_PAGE_SIZE}',
                 '--enable-libdav1d', '--pkg-config=pkg-config', '--pkg-config-flags=--static']
        if tls_prefix:
            # Mbed TLS would force LGPL version 3 (FFmpeg's EXTERNAL_LIBRARY_VERSION3_LIST); Android streams over TLS come
            # through alkemyo_media's own I/O instead.
            raise ValueError('Android builds take no TLS library: FFmpeg stays LGPL 2.1 there')
        args += ['--disable-protocol=https,tls']
        if target == 'android-arm':
            # ARMv7-A with NEON (every armeabi-v7a Android device since API 21 has it), Thumb-2 code.
            args += ['--cpu=armv7-a', '--enable-neon', '--enable-thumb']
        if target == 'android-x86_64':
            # The emulator's (and some Chromebooks') ABI: C paths only. The hand-written x86 assembly would need nasm and carries
            # text relocations on Android.
            args += ['--disable-x86asm']
        for bad in ANDROID_FORBIDDEN:
            if bad in args:
                raise ValueError(f'{bad} is not allowed on Android: FFmpeg ships there under the LGPL 2.1 only')
    if '--enable-gnutls' in args and target not in SYSTEM_GNUTLS_TARGETS:
        raise ValueError(f'--enable-gnutls is allowed only on Linux, against the system library')
    for bad in FORBIDDEN:
        if bad in args:
            raise ValueError(f'{bad} is not allowed: alkemyo ships FFmpeg under the LGPL 2.1 only')
    return args


def android_bin_dir(ndk):
    """The NDK's LLVM tools for this host (prebuilt/darwin-x86_64 on macOS, also on Apple silicon; linux-x86_64 on Linux)."""
    prebuilt = pathlib.Path(ndk) / 'toolchains/llvm/prebuilt'
    host = 'darwin-x86_64' if sys.platform == 'darwin' else 'linux-x86_64'
    return prebuilt / host / 'bin'


def licence(target):
    """The licence every target's FFmpeg is configured under: LGPL 2.1 or later (owner 2026-10-29 07:09Z)."""
    if target not in TARGETS:
        raise ValueError(f'unknown target {target}')
    return 'LGPL-2.1-or-later'


def digest(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def licence_flags(config_h):
    """FFmpeg's own record of what it was configured as (config.h CONFIG_GPL, CONFIG_NONFREE, CONFIG_VERSION3)."""
    text = pathlib.Path(config_h).read_text()
    def flag(name):
        match = re.search(rf'#define\s+{name}\s+(\d)', text)
        if not match:
            raise ValueError(f'{name} missing from {config_h}')
        return int(match.group(1))
    return {'gpl': flag('CONFIG_GPL'), 'nonfree': flag('CONFIG_NONFREE'), 'version3': flag('CONFIG_VERSION3')}


def missing_decoders(config_components, wanted):
    """Wanted decoders this configure run left out. FFmpeg only warns about a name it doesn't know (mov_text is movtext there)."""
    text = pathlib.Path(config_components).read_text()
    return [name for name in wanted if not re.search(rf'^#define CONFIG_{name.upper()}_DECODER 1$', text, re.M)]


def zlib_flag(config_h):
    """Whether FFmpeg's configure really turned zlib on (config.h CONFIG_ZLIB)."""
    return re.search(r'^#define\s+CONFIG_ZLIB\s+1\b', pathlib.Path(config_h).read_text(), re.M) is not None


def fetch(pin, archive, name):
    """The pinned archive, downloaded when it is not there yet; anything but its checksum is refused."""
    if not archive.exists():
        urllib.request.urlretrieve(pin['url'], archive)
    if digest(archive) != pin['sha256']:
        sys.exit(f'{archive}: not the pinned {name} {pin["version"]} (sha256 mismatch)')
    return archive


def build_zlib(work, archive, jobs):
    """The pinned zlib as a static library for Windows: (its install prefix, its licence text)."""
    pin = json.loads(ZLIB_PIN.read_text())['zlib']
    fetch(pin, archive or work / f"zlib-{pin['version']}.tar.gz", 'zlib')
    source, prefix = work / f"zlib-{pin['version']}", work / 'zlib-windows-x64'
    if not source.exists():
        with tarfile.open(archive or work / f"zlib-{pin['version']}.tar.gz") as tar:
            tar.extractall(work, filter='data')
    subprocess.run(['make', '-f', 'win32/Makefile.gcc', f'PREFIX={MINGW}', f'-j{jobs}', 'libz.a'], cwd=source, check=True)
    # Its own install step builds zlib1.dll as well; only the static library may be there to link.
    for name, folder in (('libz.a', 'lib'), ('zlib.h', 'include'), ('zconf.h', 'include')):
        (prefix / folder).mkdir(parents=True, exist_ok=True)
        shutil.copy2(source / name, prefix / folder / name)
    return prefix, source / pin['licence_file']


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--target', required=True, choices=TARGETS)
    parser.add_argument('--out', required=True, type=pathlib.Path)
    parser.add_argument('--archive', type=pathlib.Path, help='the pinned source archive, when already downloaded')
    parser.add_argument('--ndk', help='Android NDK root (Android targets)')
    parser.add_argument('--tls-prefix', help='Mbed TLS install prefix (Android targets)')
    parser.add_argument('--zlib-archive', type=pathlib.Path, help='the pinned zlib archive, when already downloaded (Windows)')
    parser.add_argument('--dav1d-prefix', type=pathlib.Path, help="build-android-dav1d.sh's prefix for the same ABI (Android targets)")
    parser.add_argument('--jobs', type=int, default=os.cpu_count() or 2)
    args = parser.parse_args()

    pin = json.loads(PIN.read_text())['ffmpeg']
    # absolute(), not resolve(): a space-free link (~/alkemyo-android-ssd) stays the path, since FFmpeg's configure refuses
    # an out-of-tree build whose source path has a space ("External Mac Drive").
    out = args.out.absolute()
    work = out / 'work'
    work.mkdir(parents=True, exist_ok=True)
    archive = fetch(pin, args.archive or work / f"ffmpeg-{pin['version']}.tar.xz", 'FFmpeg')
    zlib_prefix, zlib_licence = build_zlib(work, args.zlib_archive, args.jobs) if args.target == 'windows-x64' else (None, None)
    source = work / f"ffmpeg-{pin['version']}"
    if not source.exists():
        with tarfile.open(archive) as tar:
            tar.extractall(work, filter='data')
    prefix = out / args.target
    build = work / ('build-' + args.target)
    build.mkdir(exist_ok=True)
    configure = configure_args(args.target, prefix, args.ndk, args.tls_prefix, zlib_prefix, args.dav1d_prefix)
    environment = dict(os.environ)
    if args.target.startswith('android-'):
        # Only the given dav1d is found, never a library of the build machine.
        environment.update(PKG_CONFIG_LIBDIR=str(args.dav1d_prefix.absolute() / 'lib/pkgconfig'), PKG_CONFIG_PATH='')
    subprocess.run([str(source / 'configure')] + configure, cwd=build, check=True, env=environment)
    flags = licence_flags(build / 'config.h')
    if flags['gpl'] or flags['nonfree'] or flags['version3']:
        sys.exit(f'configured as {flags}: refusing anything but LGPL version 2.1')
    if args.target.startswith('android-'):
        missing = missing_decoders(build / 'config_components.h', ANDROID_DECODERS + ANDROID_VIDEO_DECODERS)
        if missing:
            sys.exit(f'FFmpeg configured without these decoders: {missing}')
    if not zlib_flag(build / 'config.h'):
        sys.exit('configured without zlib: packed Matroska subtitles would be empty')
    subprocess.run(['make', f'-j{args.jobs}'], cwd=build, check=True)
    subprocess.run(['make', 'install'], cwd=build, check=True)
    bundled = sorted(p.name for p in prefix.rglob('*') if re.match(r'lib(gnutls|nettle|hogweed|gmp|ssl|crypto)\b', p.name))
    if bundled:
        sys.exit(f'refusing a bundled TLS or bignum library: {bundled} (Linux links the system gnutls dynamically)')
    if args.target.startswith('linux-'):
        # The libraries find each other (and alkemyo's) beside themselves, wherever the package puts them.
        for library in prefix.glob('lib/*.so.*'):
            if not library.is_symlink():
                subprocess.run(['patchelf', '--set-rpath', '$ORIGIN', str(library)], check=True)

    licences = prefix / 'licenses'
    licences.mkdir(exist_ok=True)
    for name in ('FFmpeg-LICENSE.md', 'LGPL-2.1.txt'):
        shutil.copy2(ROOT / 'LICENSES' / name, licences / name)
    if args.target.startswith('android-'):
        shutil.copy2(args.dav1d_prefix / 'licenses/dav1d-COPYING.txt', licences / 'dav1d-COPYING.txt')
    notice = 'FFmpeg-NOTICE-android.md' if args.target.startswith('android-') else 'FFmpeg-NOTICE.md'
    shutil.copy2(HERE / notice, licences / 'FFmpeg-NOTICE.md')
    if zlib_licence:
        shutil.copy2(zlib_licence, licences / 'zlib-LICENSE.txt')
    libraries = sorted(p for p in prefix.rglob('*') if p.is_file() and re.search(r'\.(dll|so(\.\d+)*|dll\.a)$', p.name))
    receipt = {
        'schema': 1, 'target': args.target, 'ffmpeg': pin['version'], 'source_url': pin['url'], 'source_sha256': pin['sha256'],
        'licence': licence(args.target), 'config': flags, 'configure': configure,
        'builder_sha256': digest(__file__),
        'libraries': {str(p.relative_to(prefix)): digest(p) for p in libraries},
    }
    if zlib_licence:
        receipt['zlib'] = {key: value for key, value in json.loads(ZLIB_PIN.read_text())['zlib'].items() if key in ('version', 'url', 'sha256', 'licence')}
    (prefix / 'ffmpeg-receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')
    print(prefix)


if __name__ == '__main__':
    main()
