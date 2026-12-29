#!/usr/bin/env python3
"""Builds the pinned libass that AUTOMAIL links on Windows, so ASS and SSA subtitles keep their positions, styles and fonts.

AUTOMAIL draws every ASS line itself with libass instead of
flattening it to plain text or handing the file to another engine. Linux links the distribution's libass; Windows has none,
so this cross-builds it with MinGW-w64 from the pinned release archives in windows/automail-libass-source.json:

- FreeType (FTL), HarfBuzz (MIT) and libass (ISC) as static libraries, linked into alkemyo_automail.dll.
- FriBidi (LGPL 2.1 or later) as its own shared DLL (libfribidi-0.dll) beside it, so it stays replaceable.
- libass finds system fonts through DirectWrite (Windows' own font list) and fonts embedded in the file; no fontconfig.
- No zlib, PNG, bzip2, Brotli, glib, ICU or cairo: nothing else is pulled in.

It writes libass-receipt.json (the source hashes, the configure lines and the hash of every library) and each project's
licence text next to the libraries.

Usage: build-libass.py --target windows-x64 --out DIR [--archives DIR] [--jobs N]
"""
import argparse
import hashlib
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tarfile
import urllib.request

HERE = pathlib.Path(__file__).resolve().parent
PIN = HERE / 'automail-libass-source.json'
TARGETS = ('windows-x64',)
TRIPLE = 'x86_64-w64-mingw32'
ORDER = ('freetype', 'fribidi', 'harfbuzz', 'libass')
# Licences the Windows package may carry for these four (never GPL; FreeType is taken under its FTL, not the GPL 2).
LICENCES = {'freetype': 'FTL', 'harfbuzz': 'MIT', 'fribidi': 'LGPL-2.1-or-later', 'libass': 'ISC'}
SHARED = ('fribidi',)


def digest(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def load_pins():
    pins = json.loads(PIN.read_text())
    if sorted(pins) != sorted(ORDER):
        raise ValueError(f'{PIN.name} must pin exactly {", ".join(ORDER)}')
    for name, pin in pins.items():
        if pin.get('licence') != LICENCES[name]:
            raise ValueError(f'{name} must be taken under {LICENCES[name]}, the pin says {pin.get("licence")}')
        if not pin.get('url', '').startswith('https://') or len(pin.get('sha256', '')) != 64:
            raise ValueError(f'{name}: the pin needs an https url and a sha256')
    return pins


def cross_file(prefix, path):
    """A meson cross file for MinGW-w64; pkg-config looks only inside the prefix being built."""
    path.write_text('\n'.join([
        '[binaries]', f"c = '{TRIPLE}-gcc'", f"cpp = '{TRIPLE}-g++'", f"ar = '{TRIPLE}-ar'", f"strip = '{TRIPLE}-strip'",
        f"windres = '{TRIPLE}-windres'", "pkg-config = 'pkg-config'", '',
        '[properties]', f"pkg_config_libdir = '{prefix}/lib/pkgconfig'", '',
        '[host_machine]', "system = 'windows'", "cpu_family = 'x86_64'", "cpu = 'x86_64'", "endian = 'little'", '']))


def meson_args(name, prefix, cross):
    """The meson line for one project: release, its library only (no tools, tests or docs), static unless it is FriBidi."""
    base = ['--cross-file', str(cross), f'--prefix={prefix}', '--libdir=lib', '--buildtype=release', '--wrap-mode=nofallback',
            '--default-library=' + ('shared' if name in SHARED else 'static')]
    if name == 'freetype':
        return base + ['-Dzlib=none', '-Dpng=disabled', '-Dbzip2=disabled', '-Dbrotli=disabled', '-Dharfbuzz=disabled', '-Dtests=disabled']
    if name == 'fribidi':
        return base + ['-Ddocs=false', '-Dbin=false', '-Dtests=false']
    if name == 'harfbuzz':
        return base + ['-Dfreetype=enabled', '-Dglib=disabled', '-Dgobject=disabled', '-Dcairo=disabled', '-Dchafa=disabled', '-Dicu=disabled',
                       '-Dgraphite=disabled', '-Dgdi=disabled', '-Ddirectwrite=disabled', '-Dtests=disabled', '-Dintrospection=disabled',
                       '-Ddocs=disabled', '-Dutilities=disabled', '-Dbenchmark=disabled']
    raise ValueError(f'{name} is not a meson project here')


def libass_configure(prefix):
    """libass: static, DirectWrite fonts (no fontconfig), its x86 assembly (nasm, as FFmpeg's build already needs)."""
    return [f'--host={TRIPLE}', f'--prefix={prefix}', '--enable-static', '--disable-shared', '--disable-fontconfig', '--enable-directwrite',
            '--disable-libunibreak', '--disable-coretext', '--enable-asm', '--disable-test', '--disable-compare', '--disable-profile',
            '--disable-fuzz']


def fetch(pin, name, archives):
    archive = archives / pathlib.Path(pin['url']).name
    if not archive.exists():
        urllib.request.urlretrieve(pin['url'], archive)
    if digest(archive) != pin['sha256']:
        sys.exit(f'{archive}: not the pinned {name} {pin["version"]} (sha256 mismatch)')
    return archive


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--target', required=True, choices=TARGETS)
    parser.add_argument('--out', required=True, type=pathlib.Path)
    parser.add_argument('--archives', type=pathlib.Path, help='folder holding the pinned source archives, when already downloaded')
    parser.add_argument('--jobs', type=int, default=os.cpu_count() or 2)
    args = parser.parse_args()

    pins = load_pins()
    out = args.out.resolve()
    work = out / 'work'
    work.mkdir(parents=True, exist_ok=True)
    archives = (args.archives or work).resolve()
    prefix = out / args.target
    if prefix.exists():
        sys.exit(f'refusing to overwrite {prefix}')
    cross = work / 'mingw-cross.txt'
    cross_file(prefix, cross)
    env = {**os.environ, 'PKG_CONFIG_LIBDIR': str(prefix / 'lib/pkgconfig'), 'PKG_CONFIG_PATH': ''}
    lines = {}
    for name in ORDER:
        pin = pins[name]
        archive = fetch(pin, name, archives)
        source = work / f'{name}-{pin["version"]}'
        if not source.exists():
            with tarfile.open(archive) as tar:
                tar.extractall(work, filter='data')
        build = work / f'build-{name}'
        shutil.rmtree(build, ignore_errors=True)
        if name == 'libass':
            build.mkdir()
            lines[name] = libass_configure(prefix)
            subprocess.run([str(source / 'configure')] + lines[name], cwd=build, env=env, check=True)
            subprocess.run(['make', f'-j{args.jobs}'], cwd=build, env=env, check=True)
            subprocess.run(['make', 'install'], cwd=build, env=env, check=True)
        else:
            lines[name] = meson_args(name, prefix, cross)
            subprocess.run(['meson', 'setup', str(build), str(source)] + lines[name], env=env, check=True)
            subprocess.run(['ninja', '-C', str(build), f'-j{args.jobs}', 'install'], env=env, check=True)

    # Only FriBidi may be a DLL; everything else links in statically. libtool archives are not shipped.
    for la in prefix.rglob('*.la'):
        la.unlink()
    dlls = sorted(p.name for p in (prefix / 'bin').glob('*.dll')) if (prefix / 'bin').is_dir() else []
    if len(dlls) != 1 or not dlls[0].startswith('libfribidi'):
        sys.exit(f'expected FriBidi as the only DLL, found {dlls}')
    for name in ('freetype', 'harfbuzz', 'ass'):
        if not (prefix / 'lib' / f'lib{name}.a').is_file():
            sys.exit(f'lib{name}.a was not built')

    licences = prefix / 'licenses'
    licences.mkdir()
    for name in ORDER:
        shutil.copy2(work / f'{name}-{pins[name]["version"]}' / pins[name]['licence_file'], licences / f'{name}-{pins[name]["licence"]}.txt')
    shutil.copy2(HERE / 'libass-NOTICE.md', licences / 'libass-NOTICE.md')
    libraries = sorted(p for p in prefix.rglob('*') if p.is_file() and p.suffix in ('.dll', '.a'))
    receipt = {
        'schema': 1, 'target': args.target, 'builder_sha256': digest(__file__),
        'sources': {name: {'version': pins[name]['version'], 'sha256': pins[name]['sha256'], 'licence': pins[name]['licence']} for name in ORDER},
        'configure': lines,
        'libraries': {str(p.relative_to(prefix)): digest(p) for p in libraries},
        'licenses': {p.name: digest(p) for p in sorted(licences.iterdir())},
    }
    (prefix / 'libass-receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')
    print(prefix)


if __name__ == '__main__':
    main()
