"""AlkemyoASS's libraries compiled from their pinned source, with debug info: libass, FreeType, HarfBuzz, FriBidi and libunibreak.

apple/pins/ass-source.json pins each archive (version, URL, SHA-256, licence). The options are those of the MPVKit archives the
framework was linked from before 0.59.0 (FreeType with the system's zlib and without HarfBuzz, plain HarfBuzz, libass with CoreText,
iconv, libunibreak and its ARM64 assembly), so text renders the same; what changes is that the symbols can be read back from a crash
report (the archive's dSYM is no longer empty). Only clang and ar are used, one object per source file, so there is no configure step
and no extra build tool. apple_player.build_ass links the result. Keep this file Python 3.9 compatible.
"""
import concurrent.futures, hashlib, json, os, pathlib, re, subprocess, tarfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
SPEC = ROOT / 'apple/pins/ass-source.json'
CACHE = pathlib.Path(os.environ.get('ALKEMYO_PLAYER_CACHE', str(ROOT / 'cache'))) / 'ass-sources'

LIBASS_CONFIG = {'ARCH_AARCH64': '1', 'CONFIG_ASM': '1', 'CONFIG_CORETEXT': '1', 'CONFIG_ICONV': '1', 'CONFIG_LARGE_TILES': '0',
                 'CONFIG_UNIBREAK': '1', 'HAVE_FSTAT': '1', 'HAVE_STRDUP': '1', 'HAVE_STRNDUP': '1'}
FRIBIDI_CONFIG = {'HAVE_MEMMOVE': '1', 'HAVE_MEMSET': '1', 'HAVE_STRDUP': '1', 'HAVE_STDLIB_H': '1', 'HAVE_STRING_H': '1', 'HAVE_MEMORY_H': '1',
                  'HAVE_STRINGS_H': '1', 'HAVE_SYS_TIMES_H': '1', 'STDC_HEADERS': '1', 'HAVE_STRINGIZE': '1'}
FREETYPE_BASE = ['base', 'bbox', 'bdf', 'bitmap', 'cid', 'debug', 'fstype', 'gasp', 'glyph', 'gxval', 'init', 'mm', 'otval', 'patent', 'pfr',
                 'stroke', 'synth', 'system', 'type1', 'winfnt']
FREETYPE_MODULES = ['autofit/autofit', 'bdf/bdf', 'bzip2/ftbzip2', 'cache/ftcache', 'cff/cff', 'cid/type1cid', 'gzip/ftgzip', 'lzw/ftlzw', 'pcf/pcf',
                    'pfr/pfr', 'psaux/psaux', 'pshinter/pshinter', 'psnames/psnames', 'raster/raster', 'sdf/sdf', 'sfnt/sfnt', 'smooth/smooth',
                    'svg/svg', 'truetype/truetype', 'type1/type1', 'type42/type42', 'winfonts/winfnt']
UNIBREAK = ['eastasianwidthdata', 'eastasianwidthdef', 'emojidata', 'emojidef', 'graphemebreak', 'graphemebreakdata', 'indicconjunctbreakdata',
            'linebreak', 'linebreakdata', 'linebreakdef', 'unibreakbase', 'unibreakdef', 'wordbreak', 'wordbreakdata']


def digest(path):
    return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()


def spec():
    return json.loads(SPEC.read_text(encoding='utf-8'))['sources']


def source(entry):
    """The unpacked, checksum-verified source of one library."""
    archive = CACHE / 'downloads' / entry['url'].rsplit('/', 1)[1]
    if not archive.exists():
        archive.parent.mkdir(parents=True, exist_ok=True)
        partial = archive.with_name(archive.name + '.part')
        subprocess.run(['curl', '--fail', '--location', '--silent', '--show-error', '--retry', '3', entry['url'], '-o', str(partial)], check=True)
        partial.replace(archive)
    if digest(archive) != entry['sha256']: raise RuntimeError(entry['name'] + ' source checksum mismatch')
    root = CACHE / 'sources' / entry['sha256'][:16]; folder = root / entry['folder']; done = root / 'complete'
    if not done.exists():
        root.mkdir(parents=True, exist_ok=True)
        with tarfile.open(archive) as tar: tar.extractall(root, **({'filter': 'data'} if hasattr(tarfile, 'data_filter') else {}))
        done.write_text(entry['sha256'] + '\n', encoding='utf-8')
    return folder


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists() or path.read_text(encoding='utf-8') != text: path.write_text(text, encoding='utf-8')


def defines(values):
    return ''.join('#define ' + k + ' ' + v + '\n' for k, v in values.items())


def recipe(folders, generated):
    """Each library's source files, include folders, options and language, in link order."""
    ass, freetype, harfbuzz, fribidi, unibreak = (folders[n] for n in ['Libass', 'Libfreetype', 'Libharfbuzz', 'Libfribidi', 'Libunibreak'])
    write(generated / 'ass/config.h', defines(dict(LIBASS_CONFIG, CONFIG_SOURCEVERSION='"' + next(e['version'] for e in spec() if e['name'] == 'Libass') + '"')))
    write(generated / 'fribidi/config.h', defines(FRIBIDI_CONFIG))
    version = next(e['version'] for e in spec() if e['name'] == 'Libfribidi'); major, minor, micro = version.split('.')
    values = {'configure_input': 'fribidi-config.h', 'PACKAGE': 'fribidi', 'PACKAGE_NAME': 'GNU FriBidi', 'PACKAGE_BUGREPORT': 'https://github.com/fribidi/fribidi/issues/new',
              'FRIBIDI_VERSION': version, 'FRIBIDI_MAJOR_VERSION': major, 'FRIBIDI_MINOR_VERSION': minor, 'FRIBIDI_MICRO_VERSION': micro,
              'FRIBIDI_INTERFACE_VERSION': '4', 'SIZEOF_INT': '4', 'FRIBIDI_MSVC_BUILD_PLACEHOLDER': '#undef FRIBIDI_BUILT_WITH_MSVC'}
    write(generated / 'fribidi/fribidi-config.h', re.sub(r'@(\w+)@', lambda m: values[m.group(1)], (fribidi / 'lib/fribidi-config.h.in').read_text(encoding='utf-8')))
    makefile = (ass / 'libass/meson.build').read_text(encoding='utf-8')
    listed = re.search(r"libass_src = files\((.*?)\)", makefile, re.S); assembly = re.search(r"src_aarch64 = files\((.*?)\)", makefile, re.S)
    ass_files = re.findall(r"'([^']+)'", listed.group(1)) + ['ass_coretext.c'] + re.findall(r"'([^']+)'", assembly.group(1))
    return [
        ('Libass', [ass / 'libass' / f for f in ass_files], [generated / 'ass', ass, ass / 'libass', freetype / 'include', harfbuzz / 'src', fribidi / 'lib', generated / 'fribidi', unibreak / 'src'],
         ['-std=gnu99', '-D_GNU_SOURCE', '-DPREFIX']),
        ('Libfreetype', [freetype / 'src/base' / ('ft' + f + '.c') for f in FREETYPE_BASE] + [freetype / 'src' / (f + '.c') for f in FREETYPE_MODULES], [freetype / 'include'],
         ['-DFT2_BUILD_LIBRARY', '-DFT_CONFIG_OPTION_SYSTEM_ZLIB']),
        ('Libharfbuzz', [harfbuzz / 'src/harfbuzz.cc'], [harfbuzz / 'src'], ['-std=c++17', '-fno-exceptions', '-fno-rtti', '-fno-threadsafe-statics', '-DHAVE_PTHREAD']),
        ('Libfribidi', sorted((fribidi / 'lib').glob('*.c')), [generated / 'fribidi', fribidi / 'lib'], ['-std=gnu99', '-DHAVE_CONFIG_H', '-DFRIBIDI_LIB_STATIC']),
        ('Libunibreak', [unibreak / 'src' / (f + '.c') for f in UNIBREAK], [unibreak / 'src'], ['-std=gnu99']),
    ]


def build(sdk, sdkpath, target, directory):
    """The five static libraries of one slice, in link order, with the public libass headers' folder and a record for the receipt."""
    entries = spec(); folders = {e['name']: source(e) for e in entries}
    directory = pathlib.Path(directory); libraries, records = [], []
    for name, files, includes, options in recipe(folders, directory / 'generated'):
        entry = next(e for e in entries if e['name'] == name)
        flags = ['-target', target, '-isysroot', sdkpath, '-O2', '-g', '-DNDEBUG', '-fPIC', '-fvisibility=hidden', '-ffile-prefix-map=' + str(CACHE) + '=ass-sources', '-w'] + options
        if name == 'Libass': flags.remove('-fvisibility=hidden')  # ass_* are the framework's interface
        include_flags = [flag for folder in includes for flag in ['-I', str(folder)]]
        config = ''.join(p.read_text(encoding='utf-8') for p in sorted((directory / 'generated').rglob('*.h')))
        stamp = json.dumps({'source': entry['sha256'], 'flags': flags, 'files': [f.name for f in files], 'config': hashlib.sha256(config.encode()).hexdigest(), 'builder': digest(__file__),
                            'clang': subprocess.check_output(['xcrun', '--sdk', sdk, 'clang', '--version'], text=True).splitlines()[0]}, sort_keys=True)
        objects = directory / 'objects' / (name + '-' + hashlib.sha256(stamp.encode()).hexdigest()[:12]); objects.mkdir(parents=True, exist_ok=True)
        library = objects / (name + '.a')
        if not library.exists():
            def compile_one(item):
                number, path = item; built = objects / ('%03d-%s.o' % (number, path.stem))
                driver = 'clang++' if path.suffix == '.cc' else 'clang'
                language = [f for f in flags if not (path.suffix == '.S' and f.startswith('-std='))]
                subprocess.run(['xcrun', '--sdk', sdk, driver] + language + include_flags + ['-c', str(path), '-o', str(built)], check=True)
                return built
            with concurrent.futures.ThreadPoolExecutor(max_workers=int(os.environ.get('ALKEMYO_JOBS', '4'))) as pool: built = list(pool.map(compile_one, enumerate(files)))
            partial = objects / (name + '.partial.a')
            if partial.exists(): partial.unlink()
            subprocess.run(['xcrun', '--sdk', sdk, 'ar', '-qc', str(partial)] + [str(b) for b in built], check=True, env=dict(os.environ, ZERO_AR_DATE='1'))
            subprocess.run(['xcrun', '--sdk', sdk, 'ranlib', str(partial)], check=True, stderr=subprocess.DEVNULL)
            partial.replace(library)
        libraries.append(library)
        records.append({'name': name, 'version': entry['version'], 'licence': entry['licence'], 'url': entry['url'], 'sha256': entry['sha256'], 'options': options,
                        'source_files': len(files), 'source_compiled': True, 'binary_sha256': digest(library)})
    return libraries, folders['Libass'] / 'libass', records
