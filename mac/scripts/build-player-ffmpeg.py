#!/usr/bin/env python3
"""Build checksum-pinned, broad-decoder LGPL FFmpeg for the replaceable Mac player.

All built-in decoders/demuxers are enabled where FFmpeg's non-GPL configuration
permits them. External decoder/TLS/text libraries remain the pinned MPVKit inputs.
The command-line tools are test/build tools and are not copied into Alkemyo.app.
"""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
import zipfile

ROOT = Path(__file__).resolve().parent.parent
# Autoconf/FFmpeg makefiles contain shell-expanded prefix flags. Keep build paths
# outside the checkout so repositories with spaces in their names are supported.
WORK = Path.home() / 'Library/Caches/AlkemyoPlayer/ffmpeg-expanded'
SOURCE_MANIFEST = ROOT / 'scripts/player-ffmpeg-source.json'


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def run(command, cwd=None, env=None, log=None):
    if log:
        with Path(log).open('w') as output:
            subprocess.run(command, cwd=cwd, env=env, stdout=output,
                           stderr=subprocess.STDOUT, check=True)
    else:
        subprocess.run(command, cwd=cwd, env=env, check=True)


def source(dep, name):
    downloads = WORK / 'downloads'
    downloads.mkdir(parents=True, exist_ok=True)
    archive = downloads / (name + '-' + dep['version'] + '.tar.xz')
    if not archive.exists() or digest(archive) != dep['sha256']:
        run(['curl', '--fail', '--location', '--silent', '--show-error',
             '--retry', '3', dep['url'], '-o', str(archive)])
    if digest(archive) != dep['sha256']:
        raise RuntimeError('Source checksum mismatch: ' + name)
    extraction = WORK / 'sources' / (name + '-' + dep['sha256'][:16])
    destination = extraction / (name + '-' + dep['version'])
    if not destination.exists():
        extraction.mkdir(parents=True, exist_ok=True)
        with tarfile.open(archive) as tar:
            for member in tar.getmembers():
                target = (destination.parent / member.name).resolve()
                if destination.parent.resolve() not in target.parents:
                    raise RuntimeError('Unsafe source archive member')
            tar.extractall(destination.parent)
    if not (destination / 'configure').exists():
        raise RuntimeError('Source configure script missing: ' + name)
    return destination


def build(libraries, archive_cache):
    WORK.mkdir(parents=True, exist_ok=True)
    specification = json.loads(SOURCE_MANIFEST.read_text())
    dependency_manifest = json.loads((ROOT / 'scripts/player-dependencies.json').read_text())
    # No gnutls/gmp/nettle: TLS is Apple's SecureTransport, so FFmpeg stays LGPL 2.1 (gmp would force version 3).
    selected = {'Libdav1d', 'Libuavs3d', 'Libass', 'Libfreetype', 'Libfribidi', 'Libharfbuzz', 'Libunibreak'}
    dependency_recipe={'archives':{d['name']:d['sha256'] for d in dependency_manifest['dependencies'] if d['name'] in selected},
                       'builder_sha256':digest(__file__)}
    dependency_key=hashlib.sha256(json.dumps(dependency_recipe,sort_keys=True).encode()).hexdigest()[:16]
    prefix = WORK / 'dependencies' / dependency_key
    include = prefix / 'include'
    libdir = prefix / 'lib'
    pcdir = libdir / 'pkgconfig'
    for directory in [include, libdir, pcdir]:
        directory.mkdir(parents=True, exist_ok=True)
    by_name = {Path(p).stem: Path(p) for p in libraries}
    for dep in dependency_manifest['dependencies']:
        name = dep['name']
        if name not in selected:
            continue
        archive = Path(archive_cache) / (name + '.xcframework.zip')
        if digest(archive) != dep['sha256']:
            raise RuntimeError('Dependency checksum mismatch: ' + name)
        with zipfile.ZipFile(archive) as z:
            info = __import__('plistlib').loads(z.read(name + '.xcframework/Info.plist'))
            entry = next(l for l in info['AvailableLibraries'] if l['SupportedPlatform'] == 'macos'
                         and not l.get('SupportedPlatformVariant') and 'arm64' in l['SupportedArchitectures'])
            header_prefix = name + '.xcframework/' + entry['LibraryIdentifier'] + '/' + entry['LibraryPath'] + '/Headers/'
            for item in z.namelist():
                if not item.startswith(header_prefix) or item.endswith('/'):
                    continue
                relative = Path(item[len(header_prefix):])
                if relative.is_absolute() or '..' in relative.parts:
                    raise RuntimeError('Unsafe header path')
                target = include / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(z.read(item))
        shutil.copy2(by_name[name], libdir / (name + '.a'))

    sdk = subprocess.check_output(['xcrun', '--show-sdk-path'], text=True).strip()
    fontflags = '-framework CoreText -framework CoreGraphics -lc++ -liconv -lz -lbz2'

    def pc(name, version, libs, cflags='', extra=''):
        (pcdir / (name + '.pc')).write_text(
            'prefix=' + str(prefix) + '\nlibdir=${prefix}/lib\nincludedir=${prefix}/include\n'
            'Name: ' + name + '\nDescription: Pinned MPVKit static ' + name + '\nVersion: ' + version + '\n'
            'Libs: ' + ' '.join('${libdir}/' + n + '.a' for n in libs) + ' ' + extra + '\n'
            'Cflags: -I${includedir} ' + cflags + '\n')

    pc('dav1d', '1.5.3', ['Libdav1d'])
    pc('uavs3d', '1.2.1', ['Libuavs3d'])
    pc('libass', '0.17.5', ['Libass', 'Libfreetype', 'Libfribidi', 'Libharfbuzz', 'Libunibreak'], extra=fontflags)
    pc('freetype2', '2.14.3', ['Libfreetype'], '-I${includedir}/freetype2', fontflags)
    pc('fribidi', '1.0.16', ['Libfribidi'], '-I${includedir}/fribidi')
    pc('harfbuzz', '14.2.0', ['Libharfbuzz'], '-I${includedir}/harfbuzz', fontflags)
    (pcdir / 'libxml-2.0.pc').write_text(
        'Name: libxml2\nDescription: macOS SDK libxml2\nVersion: 2.9.13\n'
        'Libs: -lxml2\nCflags: -I' + sdk + '/usr/include/libxml2\n')

    tool_prefix = WORK / 'tools' / ('pkgconf-' + specification['pkgconf']['version'] + '-' + specification['pkgconf']['sha256'][:16])
    pkg_source = source(specification['pkgconf'], 'pkgconf')
    pkg = tool_prefix / 'bin/pkgconf'
    if not pkg.exists():
        run(['./configure', '--prefix=' + str(tool_prefix), '--disable-shared', '--disable-dependency-tracking'],
            cwd=pkg_source, log=WORK / 'pkgconf-configure.log')
        run(['make', '-j4'], cwd=pkg_source, log=WORK / 'pkgconf-build.log')
        run(['make', 'install'], cwd=pkg_source, log=WORK / 'pkgconf-install.log')

    src = source(specification['ffmpeg'], 'ffmpeg')
    destination = WORK / 'install'
    options = ['--prefix=' + str(destination), '--arch=arm64', '--target-os=darwin',
               '--cc=clang', '--cxx=clang++', '--enable-static', '--disable-shared',
               '--enable-pic', '--disable-gpl', '--disable-nonfree',
               '--disable-autodetect', '--disable-doc', '--disable-debug',
               '--disable-ffplay', '--enable-ffmpeg', '--enable-ffprobe',
               '--disable-outdevs', '--disable-indevs', '--enable-indev=lavfi',
               '--enable-network', '--enable-videotoolbox', '--enable-audiotoolbox',
               # Off with --disable-autodetect: packed MKV subtitles, PNG covers and gzip over HTTP need them.
               '--enable-zlib', '--enable-bzlib',
               '--enable-securetransport', '--enable-libdav1d', '--enable-libuavs3d',
               '--enable-libass', '--enable-libfreetype', '--enable-libfribidi',
               '--enable-libharfbuzz', '--enable-libxml2',
               # The pinned HarfBuzz archive omits its FreeType adapter (hb-ft).
               # mpv/libass subtitle rendering is retained; this CLI-only filter isn't.
               '--disable-filter=drawtext', '--pkg-config=' + str(pkg),
               '--pkg-config-flags=--static', '--extra-cflags=-mmacosx-version-min=14.0 -I' + str(include),
               '--extra-ldflags=-mmacosx-version-min=14.0 -L' + str(libdir)]
    fingerprint = {
        'sources': specification, 'options': options,
        'sdk': subprocess.check_output(['xcrun', '--show-sdk-version'], text=True).strip(),
        'compiler': subprocess.check_output(['clang', '--version'], text=True).splitlines()[0],
        'builder_sha256': digest(__file__),
        'dependencies': {n: digest(by_name[n]) for n in sorted(selected)},
        'dependency_archive_sha256': {d['name']: d['sha256'] for d in dependency_manifest['dependencies'] if d['name'] in selected},
        'pkg_config_sha256': {p.name: digest(p) for p in sorted(pcdir.glob('*.pc'))}
    }
    recipe_key=hashlib.sha256(json.dumps(fingerprint,sort_keys=True).encode()).hexdigest()[:16]
    build_dir=WORK/'builds'/recipe_key
    destination=WORK/'installs'/recipe_key
    build_dir.mkdir(parents=True,exist_ok=True)
    options[0]='--prefix='+str(destination)
    fingerprint['configure_command']=[str(src/'configure')]+options
    fingerprint['recipe_sha256']=recipe_key
    record = build_dir / 'build-inputs.json'
    fresh = not record.exists() or json.loads(record.read_text()) != fingerprint
    required = [destination / 'lib' / ('lib' + n + '.a') for n in
                ['avcodec', 'avdevice', 'avfilter', 'avformat', 'avutil', 'swresample', 'swscale']]
    env = dict(os.environ, PKG_CONFIG_LIBDIR=str(pcdir), PKG_CONFIG_PATH='',
               MACOSX_DEPLOYMENT_TARGET='14.0')
    if fresh or any(not p.exists() for p in required):
        print('Building broad LGPL FFmpeg ' + specification['ffmpeg']['version'], flush=True)
        run([str(src / 'configure')] + options, cwd=build_dir, env=env, log=WORK / 'configure.log')
        run(['make', '-j' + str(min(8, os.cpu_count() or 4))], cwd=build_dir, env=env, log=WORK / 'build.log')
        run(['make', 'install'], cwd=build_dir, env=env, log=WORK / 'install.log')
        record.write_text(json.dumps(fingerprint, indent=2) + '\n')
    return {p.name.removeprefix('lib').removesuffix('.a'): str(p) for p in required}, fingerprint


if __name__ == '__main__':
    archives = ROOT / 'output/runtime/archives'
    libraries = [str(p) for p in archives.glob('*.a') if not p.name.endswith('.fat.a')]
    result, record = build(libraries, Path.home() / 'Library/Caches/AlkemyoPlayer')
    print(json.dumps({'libraries': result, 'source': record['sources']}, indent=2))
