# alkemyo 0.59.2 build 1 sources

These are the exact upstream sources behind the media libraries in alkemyo 0.59.2 build 1 for iPhone, iPad, Apple TV, Mac and Android. They are the assets of the `v0.59.2-tf1` GitHub Release in this repository. What changed since `v0.59.1-tf2`:
- **mpv on iPhone, iPad and Apple TV** has a new patch, `apple/patches/0004-keep-sound-when-the-output-changes.patch`: when headphones or another sound output are connected, the sound that is already waiting is played again at its own time, so nothing of the film is skipped. `libmpv_alkemyo.c` now gives a downloaded picture its time, so mpv draws the right subtitles on it.
- **dav1d 1.5.3**, the AV1 decoder, is now linked statically into `libavcodec.so` on Android. `android/build-android-dav1d.sh` builds it.
- **FFmpeg on Android** is built with more sound and video decoders, for files the device itself can't decode. The list is in `android/build-ffmpeg.py`.

The library versions and their source archives are the same as in `v0.59.1-tf2`.

On iPhone, iPad and Apple TV they make
`AlkemyoFFmpeg.framework` (FFmpeg), `AlkemyoMPV.framework` (mpv, with the libraries below linked statically inside it)
and `AlkemyoASS.framework` (libass with FreeType, HarfBuzz, FriBidi and libunibreak, as one replaceable library).
`AlkemyoASS.framework` is compiled straight from these sources by `apple/apple_ass.py`. Each archive is an asset of the `v0.59.2-tf1` GitHub Release in this repository. `manifest.json` has the same list in
machine-readable form, and `SHA256SUMS` lets you check the downloads with `shasum -a 256 -c SHA256SUMS`.

The same files are the sources for more platforms:
- **Mac:** `libalkemyo-mpv.dylib`. FFmpeg is compiled from this source. The other libraries come from the same MPVKit archives listed below. Its mpv is MPVKit 1.0.0's build of mpv 0.41.0, not the one compiled for iPhone, iPad and Apple TV. `MPVKit-288527df.tar.gz` has its build recipe and its three mpv patches (`Sources/BuildScripts/patch/libmpv`), which apply to mpv 0.41.0.
- **Android:** FFmpeg's shared libraries and `libfribidi.so`, plus dav1d inside `libavcodec.so` and libass, FreeType and HarfBuzz inside `libalkemyo_media.so`, all compiled from these sources.
- **Windows, alkemyo's own engine:** its FFmpeg DLLs (`avcodec-62.dll`, `avformat-62.dll`, `avutil-60.dll`, `swresample-6.dll`, with zlib linked statically inside the first two) are built from `ffmpeg-8.1.2.tar.xz` and `zlib-1.3.1.tar.gz` by `android/build-ffmpeg.py --target windows-x64`. `libfribidi-0.dll` is built from `fribidi-1.0.16.tar.xz` by `windows/build-libass.py`. That script also builds the libass 0.17.3 (ISC), FreeType 2.13.3 (FTL) and HarfBuzz 10.1.0 (MIT) linked into `alkemyo_automail.dll`; those three versions differ from the ones listed below, and `windows/automail-libass-source.json` has their addresses and checksums.

`libmpv-2.dll` on Windows and the player libraries on Linux are built from the pins in this repository's `windows/` and `linux/` folders, not from the archives above. On Windows, `windows/dependencies.json` names libmpv-2.dll's mpv, FFmpeg and builder sources and the LGPL sources of the libraries linked statically into it (LAME, OpenAL Soft, libssh, soxr, FriBidi, libbluray, libudfread, uchardet, libplacebo and GNU libiconv), with their checksums in `windows/SHA256SUMS`; every alkemyo Windows package also carries those archives in its `SourceArchives` folder.

`AlkemyoASS.framework` is one of the three replaceable frameworks and has five archives of its own: `libass-0.17.5.tar.xz`, `freetype-2.14.3.tar.xz`, `harfbuzz-14.2.0.tar.xz`, `fribidi-1.0.16.tar.xz` and `libunibreak-6.1.tar.gz`.

Our changes to mpv are in `apple/patches/` (`libmpv_alkemyo.c`, `alkemyo_native_buffer.h`, the tvOS AVFoundation audio patch `0003` and the sound output patch `0004`). `apple/apple_player.py` also makes these small edits to the unpacked mpv source, in `prepare_mpv_source`:
- `video/out/vo_libmpv.c`: registers the render backend from `libmpv_alkemyo.c` and uses its driver capabilities.
- `meson.build`: compiles `libmpv_alkemyo.c`, adds the OpenGLES framework and names the library `AlkemyoMPV`.
- `audio/out/ao_avfoundation.m`: renames the class `AVObserver` to `AlkemyoNativeMPVAVObserver`, so it can't clash with another mpv in the same app.

To rebuild the frameworks and use your own copy, follow `RELINK.md`.

| Component | Version | Licence | Release asset | SHA-256 | Upstream |
|---|---|---|---|---|---|
| FFmpeg | 8.1.2 | LGPL-2.1-or-later | `ffmpeg-8.1.2.tar.xz` | `464beb5e7bf0c311e68b45ae2f04e9cc2af88851abb4082231742a74d97b524c` | https://ffmpeg.org/releases/ffmpeg-8.1.2.tar.xz |
| mpv | 0.41.0 (commit 41f6a645068483470267271e1d09966ca3b9f413) | LGPL-2.1-or-later | `mpv-41f6a645.tar.gz` | `068960e89211f2adc80af03f637fa393fb5e407d3dd23592c8fe8c5490bb7ae4` | https://github.com/mpv-player/mpv/archive/41f6a645068483470267271e1d09966ca3b9f413.tar.gz |
| dav1d | 1.5.3 | BSD-2-Clause | `dav1d-1.5.3.tar.xz` | `732010aa5ef461fa93355ed2c6c5fedb48ddc4b74e697eaabe8907eaeb943011` | https://downloads.videolan.org/pub/videolan/dav1d/1.5.3/dav1d-1.5.3.tar.xz |
| zlib (in alkemyo's own FFmpeg on Windows) | 1.3.1 | Zlib | `zlib-1.3.1.tar.gz` | `9a93b2b7dfdac77ceba5a558a580e74667dd6fede4585b91eefb60f03b72df23` | https://github.com/madler/zlib/releases/download/v1.3.1/zlib-1.3.1.tar.gz |
| libass | 0.17.5 | ISC | `libass-0.17.5.tar.xz` | `2dca25c0e0c837ddf00b52011b3f82cac1e4ddd3ad018227806b0c2288864acc` | https://github.com/libass/libass/releases/download/0.17.5/libass-0.17.5.tar.xz |
| FreeType | 2.14.3 | FTL | `freetype-2.14.3.tar.xz` | `36bc4f1cc413335368ee656c42afca65c5a3987e8768cc28cf11ba775e785a5f` | https://download.savannah.gnu.org/releases/freetype/freetype-2.14.3.tar.xz |
| HarfBuzz | 14.2.0 | MIT-Modern-Variant | `harfbuzz-14.2.0.tar.xz` | `94017020f96d025bb66ae91574e4cf334bcad23e8175a8a40565b3721bc2eaff` | https://github.com/harfbuzz/harfbuzz/releases/download/14.2.0/harfbuzz-14.2.0.tar.xz |
| FriBidi | 1.0.16 | LGPL-2.1-or-later | `fribidi-1.0.16.tar.xz` | `1b1cde5b235d40479e91be2f0e88a309e3214c8ab470ec8a2744d82a5a9ea05c` | https://github.com/fribidi/fribidi/releases/download/v1.0.16/fribidi-1.0.16.tar.xz |
| libunibreak | 6.1 | Zlib | `libunibreak-6.1.tar.gz` | `cc4de0099cf7ff05005ceabff4afed4c582a736abc38033e70fdac86335ce93f` | https://github.com/adah1972/libunibreak/releases/download/libunibreak_6_1/libunibreak-6.1.tar.gz |
| libplacebo | 7.360.1 | LGPL-2.1-or-later | `libplacebo-v7.360.1-with-submodules.tar.gz` | `697847d084a8817985ee9cf5c1e460d31230fbd064619963914f49321478df9b` | https://code.videolan.org/videolan/libplacebo/-/tree/v7.360.1 (commit cee9b076f2c63104ccfd497fa79c39a867293ec4, with submodules) |
| Little CMS | 2.17 | MIT | `lcms2-2.17.tar.gz` | `d11af569e42a1baa1650d20ad61d12e41af4fead4aa7964a01f93b08b53ab074` | https://github.com/mm2/Little-CMS/releases/download/lcms2.17/lcms2-2.17.tar.gz |
| libdovi (dovi_tool dolby_vision) | 3.3.2 | MIT | `dovi_tool-libdovi-3.3.2.tar.gz` | `8ccb1922d7dbb57bc4f2c15c10b90c462f7a5f292efe317c116db923728dd3f1` | https://github.com/quietvoid/dovi_tool/archive/refs/tags/libdovi-3.3.2.tar.gz |
| uchardet | 0.0.8 | MPL-1.1 | `uchardet-0.0.8.tar.xz` | `e97a60cfc00a1c147a674b097bb1422abd9fa78a2d9ce3f3fdcc2e78a34ac5f0` | https://www.freedesktop.org/software/uchardet/releases/uchardet-0.0.8.tar.xz |
| libbluray (with its bundled libudfread) | 1.4.0 | LGPL-2.1-or-later | `libbluray-1.4.0.tar.xz` | `77937baf07eadda4b2b311cf3af4c50269d2ea3165041f5843d96476c4c92777` | https://download.videolan.org/pub/videolan/libbluray/1.4.0/libbluray-1.4.0.tar.xz |
| MPVKit (build recipe and mpv patches, for the Mac's mpv) | 1.0.0 (commit 288527dffbc6d3e63cce147fc7b520c64a791603) | LGPL-3.0 | `MPVKit-288527df.tar.gz` | `671bf1f40a48f284016f69c0c5b35ded83f64fdcbb90f4751493974ae45b854a` | https://github.com/mpvkit/MPVKit/archive/288527dffbc6d3e63cce147fc7b520c64a791603.tar.gz |

The libplacebo asset is the `v7.360.1` tag with its submodules included, because the tag archive on the project's site
leaves them empty and the build uses fast_float and glad from them. Submodule commits:
- `3rdparty/Vulkan-Headers`: `450bd2232225d6c7728a4108055ac2e37cef6475`
- `3rdparty/fast_float`: `97b54ca9e75f5303507699d27c6b4f4efe4641a1`
- `3rdparty/glad`: `73db193f853e2ee079bf3ca8a64aa2eaf6459043`
- `3rdparty/jinja`: `15206881c006c79667fe5154fe80c01c65410679`
- `3rdparty/markupsafe`: `297fc8e356e6836a62087949245d09a28e9f1b13`

libbluray's archive includes the libudfread copy it builds in (`contrib/libudfread`, LGPL 2.1 or later). libdovi is
Rust: its archive has the `dolby_vision` crate and its `Cargo.lock`; the crates it depends on come from crates.io.

## Prebuilt static libraries

`AlkemyoASS.framework` uses none of these. dav1d inside `AlkemyoFFmpeg.framework`, and the libraries inside `AlkemyoMPV.framework` other than FFmpeg and mpv, are linked
from MPVKit's prebuilt static archives, pinned by sha256 in `apple/pins/prebuilt-dependencies.json`. Each was built from the upstream source above by the MPVKit recipe named here.

| Static library | Built by | Archive | SHA-256 |
|---|---|---|---|
| Libdav1d | https://github.com/mpvkit/libdav1d-build/tree/1.5.3 | https://github.com/mpvkit/libdav1d-build/releases/download/1.5.3/Libdav1d.xcframework.zip | `d1a32ae6a1f0193e9f05c44c9176844af7f6d2a58cb33843f6f1b8dfd9224083` |
| Libass | https://github.com/mpvkit/libass-build/tree/0.17.5 | https://github.com/mpvkit/libass-build/releases/download/0.17.5/Libass.xcframework.zip | `3f4c576d2818ceb4544aa2a20e1f55846511c5e706fd19adc3ea9fd842270498` |
| Libfreetype | https://github.com/mpvkit/libass-build/tree/0.17.5 | https://github.com/mpvkit/libass-build/releases/download/0.17.5/Libfreetype.xcframework.zip | `496ca62488530e14b1e4624d20ee2b237c0bd675cd70c19da578a5768302d02d` |
| Libharfbuzz | https://github.com/mpvkit/libass-build/tree/0.17.5 | https://github.com/mpvkit/libass-build/releases/download/0.17.5/Libharfbuzz.xcframework.zip | `aa8e0b9ca0387dac74e3e93c86e34d11982bb013b28022d0e6966a8427a35b2e` |
| Libfribidi | https://github.com/mpvkit/libass-build/tree/0.17.5 | https://github.com/mpvkit/libass-build/releases/download/0.17.5/Libfribidi.xcframework.zip | `bc15e097b892f2f90424e4a27ba287070cc2f98a74a4da10e6d2481d15cf5ff9` |
| Libunibreak | https://github.com/mpvkit/libass-build/tree/0.17.5 | https://github.com/mpvkit/libass-build/releases/download/0.17.5/Libunibreak.xcframework.zip | `940d9833cf4477d0a260d9f2b4066125bc0ff7bbc111ac3c90e774765b77a559` |
| Libplacebo | https://github.com/mpvkit/libplacebo-build/tree/7.360.1 | https://github.com/mpvkit/libplacebo-build/releases/download/7.360.1/Libplacebo.xcframework.zip | `2fa3d54cb81f302d6f11c7b2f509af30944381c3b11ee9d35096eb4637a6e2dd` |
| lcms2 | https://github.com/mpvkit/lcms2-build/tree/2.17.0 | https://github.com/mpvkit/lcms2-build/releases/download/2.17.0/lcms2.xcframework.zip | `dc0dce0606f6ab6841a8ec5a6bd4448e2f3ef00661a050460f806c9393dc6982` |
| Libdovi | https://github.com/mpvkit/libdovi-build/tree/3.3.2 | https://github.com/mpvkit/libdovi-build/releases/download/3.3.2/Libdovi.xcframework.zip | `e693e239808350868e79c5448ef9f02e2716bc822dd8632a41a368a1eae5ca7d` |
| Libuchardet | https://github.com/mpvkit/libuchardet-build/tree/0.0.8 | https://github.com/mpvkit/libuchardet-build/releases/download/0.0.8/Libuchardet.xcframework.zip | `ea4f548a230a755e059144657cc9e2ff563c1cdeae03974c38f8b6e1a40303fb` |
| Libbluray | https://github.com/mpvkit/libbluray-build/tree/1.4.0 | https://github.com/mpvkit/libbluray-build/releases/download/1.4.0/Libbluray.xcframework.zip | `bc037d34e2b0b5ab7f202fb371f5fb298136cc66fdf406c2172185d06f53f18d` |
