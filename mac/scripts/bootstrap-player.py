#!/usr/bin/env python3
"""Fetch checksum-pinned LGPL MPVKit archives and build a replaceable arm64 dylib."""
import concurrent.futures, ctypes, hashlib, json, os, pathlib, plistlib, runpy, subprocess, zipfile
ROOT=pathlib.Path(__file__).resolve().parent.parent
RUNTIME=ROOT/'output/runtime'; CACHE=pathlib.Path.home()/'Library/Caches/AlkemyoPlayer'; LIBS=CACHE/'arm64'
RUNTIME.mkdir(parents=True,exist_ok=True); CACHE.mkdir(parents=True,exist_ok=True); LIBS.mkdir(parents=True,exist_ok=True)
manifest=json.loads((ROOT/'scripts/player-dependencies.json').read_text())
# TLS is Apple's (FFmpeg --enable-securetransport), so OpenSSL and gnutls with its gmp/nettle are not linked and FFmpeg
# stays LGPL 2.1. The pinned entries stay in player-dependencies.json for the record.
UNLINKED={'Libcrypto','Libssl','gnutls','gmp','nettle','hogweed'}
manifest['dependencies']=[d for d in manifest['dependencies'] if d['name'] not in UNLINKED]
def digest(path):
    path=pathlib.Path(path)
    h=hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
    return h.hexdigest()
def fetch(dep):
    name=dep['name']; archive=CACHE/(name+'.xcframework.zip')
    if not archive.exists() or digest(archive)!=dep['sha256']:
        subprocess.run(['curl','--fail','--location','--silent','--show-error','--retry','3',dep['url'],'-o',str(archive)],check=True)
    if digest(archive)!=dep['sha256']:
        raise RuntimeError('Checksum mismatch: '+name)
    with zipfile.ZipFile(archive) as z:
        info=plistlib.loads(z.read(name+'.xcframework/Info.plist'))
        lib=next(l for l in info['AvailableLibraries'] if l['SupportedPlatform']=='macos' and not l.get('SupportedPlatformVariant') and 'arm64' in l['SupportedArchitectures'])
        prefix=name+'.xcframework/'+lib['LibraryIdentifier']+'/'+lib['LibraryPath']+'/'
        choices=[p for p in z.namelist() if p in [prefix+'Versions/A/'+name,prefix+name,prefix.rstrip('/')]]
        binary=max(choices,key=lambda p:z.getinfo(p).file_size)
        fat=LIBS/(name+'.fat.a'); fat.write_bytes(z.read(binary))
        output=LIBS/(name+'.a')
        subprocess.run(['lipo',str(fat),'-thin','arm64','-output',str(output)],check=True)
    print('Verified '+name,flush=True)
    return str(output)
with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
    libraries=list(pool.map(fetch,manifest['dependencies']))
# Preserve the same mpv ABI and external library pins while replacing the curated
# FFmpeg archive set with our source-built broad-decoder LGPL configuration.
build_ffmpeg=runpy.run_path(str(ROOT/'scripts/build-player-ffmpeg.py'),run_name='alkemyo_ffmpeg_builder')['build']
ffmpeg_libraries,ffmpeg_record=build_ffmpeg(libraries,CACHE)
libraries=[ffmpeg_libraries.get(pathlib.Path(p).stem.removeprefix('Lib'),p) for p in libraries]
mpv=next(p for p in libraries if p.endswith('/Libmpv.a'))
frameworks=['AppKit','AVFoundation','AudioToolbox','CoreAudio','CoreVideo','CoreFoundation','CoreMedia','Metal','VideoToolbox','OpenGL','IOKit','IOSurface','QuartzCore','Security','SystemConfiguration','CoreGraphics','CoreText','Foundation','ScreenCaptureKit','Carbon','OSLog']
staged=RUNTIME/'libalkemyo-mpv-staged.dylib'
cmd=['clang++','-arch','arm64','-mmacosx-version-min=14.0','-dynamiclib','-Wl,-install_name,@rpath/libalkemyo-mpv.dylib','-Wl,-force_load,'+mpv,'-o',str(staged)]
cmd += [p for p in libraries if p!=mpv]
for f in frameworks: cmd+=['-framework',f]
# The Swift compatibility archives MPVKit's mpv auto-links: older Xcodes keep them under usr/lib, newer ones only in the toolchain.
developer=subprocess.check_output(['xcode-select','-p'],text=True).strip()
swift_libraries=['-L'+developer+suffix for suffix in ['/usr/lib/swift/macosx','/Toolchains/XcodeDefault.xctoolchain/usr/lib/swift/macosx'] if os.path.isdir(developer+suffix)]
cmd+=['-lbz2','-liconv','-lexpat','-lresolv','-lxml2','-lz','-lc++','-L/usr/lib/swift',*swift_libraries,'-lswiftCore','-lswiftFoundation','-lswiftAppKit','-Wl,-rpath,/usr/lib/swift']
subprocess.run(cmd,check=True)
subprocess.run(['codesign','--force','--sign','-',str(staged)],check=True)
runtime=ctypes.CDLL(str(staged))
verification={}
for name in ['avcodec_configuration','avformat_configuration','avcodec_license','avformat_license']:
    function=getattr(runtime,name);function.restype=ctypes.c_char_p
    verification[name]=function().decode()
runtime.mpv_create.restype=ctypes.c_void_p
runtime.mpv_set_option_string.argtypes=[ctypes.c_void_p,ctypes.c_char_p,ctypes.c_char_p]
runtime.mpv_initialize.argtypes=[ctypes.c_void_p]
runtime.mpv_get_property_string.argtypes=[ctypes.c_void_p,ctypes.c_char_p]
runtime.mpv_get_property_string.restype=ctypes.c_void_p
runtime.mpv_free.argtypes=[ctypes.c_void_p]
runtime.mpv_terminate_destroy.argtypes=[ctypes.c_void_p]
handle=runtime.mpv_create()
if not handle:raise RuntimeError('Runtime mpv allocation failed')
try:
    for name,value in [('vo','null'),('ao','null'),('idle','yes'),('terminal','no'),('config','no')]:
        if runtime.mpv_set_option_string(handle,name.encode(),value.encode())<0:
            raise RuntimeError('Runtime mpv verification option failed: '+name)
    if runtime.mpv_initialize(handle)<0:raise RuntimeError('Runtime mpv initialization failed')
    for name in ['mpv-version','mpv-configuration','ffmpeg-version']:
        pointer=runtime.mpv_get_property_string(handle,name.encode())
        if not pointer:raise RuntimeError('Runtime verification property unavailable: '+name)
        try:verification[name]=ctypes.string_at(pointer).decode()
        finally:runtime.mpv_free(pointer)
finally:runtime.mpv_terminate_destroy(handle)
if verification['avcodec_license']!='LGPL version 2.1 or later' or any(flag in verification['avcodec_configuration'] for flag in ['--enable-gpl','--enable-nonfree','--disable-decoders','--disable-demuxers']):
    raise RuntimeError('Runtime license or broad-decoder configuration validation failed')
os.replace(staged,RUNTIME/'libalkemyo-mpv.dylib')
manifest['architecture']='arm64'; manifest['link_command']=cmd
manifest['bootstrap_sha256']=digest(__file__)
manifest['ffmpeg_source_build']=ffmpeg_record
manifest['ffmpeg_library_sha256']={name:digest(path) for name,path in ffmpeg_libraries.items()}
manifest['dylib_sha256']=hashlib.sha256((RUNTIME/'libalkemyo-mpv.dylib').read_bytes()).hexdigest()
(RUNTIME/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
verification['dylib_sha256']=manifest['dylib_sha256']
(RUNTIME/'verified-build.json').write_text(json.dumps(verification,indent=2)+'\n')
print('Runtime ready: '+str(RUNTIME/'libalkemyo-mpv.dylib'))
