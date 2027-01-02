# alkemyo open-source components

This repository contains the open-source media libraries that alkemyo ships: the **LGPL** ones, plus the others they link to. For each alkemyo build it provides the exact source, our changes, the build scripts and the steps to rebuild and relink. It is how alkemyo meets the source and relinking terms of the GNU Lesser General Public License.

alkemyo itself, including its AUTOMAIL playback engine, is proprietary. It is **not** in this repository, and nothing here licenses it.

## What each platform ships

| Platform | Component | Version | Licence | How it's linked |
|---|---|---|---|---|
| iPhone, iPad, Apple TV | FFmpeg (AlkemyoFFmpeg.framework) | 8.1.2 | LGPL 2.1 or later (`--disable-gpl --disable-nonfree`) | dynamic framework; from 0.59.1 build 2 with dav1d 1.5.3 (BSD 2-Clause) linked statically inside it |
| iPhone, iPad, Apple TV | mpv (AlkemyoMPV.framework) | 0.41.0, commit 41f6a645 | LGPL 2.1 or later (`-Dgpl=false`) | dynamic framework; libass, FriBidi, HarfBuzz, FreeType, libunibreak, libplacebo, Little CMS, libdovi, uchardet and libbluray are linked statically inside it |
| iPhone, iPad, Apple TV (from 0.58.0) | libass with FreeType, HarfBuzz, FriBidi and libunibreak (AlkemyoASS.framework) | 0.17.5 | ISC (FriBidi LGPL 2.1 or later; FreeType FTL, HarfBuzz MIT, libunibreak Zlib) | dynamic framework, used by alkemyo's AUTOMAIL engine |
| Linux | FFmpeg, mpv, libplacebo, dav1d, libdisplay-info | 8.1.2, 0.41.0, 7.360.1, 1.5.3, 0.2.0 | LGPL 2.1+ (dav1d BSD-2-Clause, libdisplay-info MIT) | shared libraries next to the app (`$ORIGIN`) |
| Windows | libmpv-2.dll (mpv with FFmpeg) | mpv-dev-lgpl 20261003 git-413ff0b1cd | LGPL 2.1 or later | DLL next to the app |
| Windows | FFmpeg for alkemyo's own engine (avcodec-62.dll, avformat-62.dll, avutil-60.dll, swresample-6.dll) | 8.1.2 | LGPL 2.1 or later | DLLs next to the app; zlib 1.3.1 (Zlib) is linked statically inside avcodec and avformat |
| Windows | FriBidi (libfribidi-0.dll) | 1.0.16 | LGPL 2.1 or later | DLL next to the app |
| Windows | libass, FreeType, HarfBuzz | 0.17.3, 2.13.3, 10.1.0 | ISC, FTL, MIT | linked into alkemyo's own engine (alkemyo_automail.dll) |
| Mac | mpv with FFmpeg and the libraries they use (libalkemyo-mpv.dylib) | 0.41.0, 8.1.2 | LGPL 2.1 or later | one replaceable dynamic library in the app's `Frameworks` folder |
| Android | FFmpeg (libavformat, libavcodec, libavutil, libswresample) | 8.1.2 | LGPL 2.1 or later | shared libraries in the APK; from 0.59.2 with dav1d 1.5.3 (BSD 2-Clause) linked statically inside libavcodec |
| Android | FriBidi (libfribidi.so) | 1.0.16 | LGPL 2.1 or later | shared library in the APK |
| Android | libass, FreeType, HarfBuzz | 0.17.5, 2.14.3, 14.2.0 | ISC, FTL, MIT | linked into alkemyo's own media library |

## Layout

- `LICENSES/`: the full texts of LGPL-2.1, LGPL-3.0 and GPL-3.0. LGPLv3 is a set of extra permissions on top of GPLv3, so both texts are kept. `Kometa-Anime-IDs-NOTICE.txt` names the sources of the anime ID list that alkemyo downloads from 0.59.2 on.
- `apple/`: the iOS and tvOS framework builder (`build.py`, which uses `apple_player.py`; it builds AlkemyoFFmpeg, AlkemyoMPV and AlkemyoASS), its pins and allow-list, and our mpv changes in `patches/`:
  - `libmpv_alkemyo.c`, an LGPL file built into mpv, and the `alkemyo_native_buffer.h` header it includes;
  - the tvOS AVFoundation audio patch (`0003`), and from 0.59.2 the patch that keeps the sound when the sound output changes (`0004`).
  `apple_ass.py` compiles AlkemyoASS's libraries from the sources pinned in `pins/ass-source.json`; `pins/prebuilt-dependencies.json` lists the archives (and their sha256) that the mpv framework statically links.
- `android/`: `build-android-dav1d.sh` (dav1d, from 0.59.2), `build-ffmpeg.py` (FFmpeg) and `build-android-libass.sh` (FriBidi, libass, FreeType and HarfBuzz), with the pinned versions and sha256.
- `mac/scripts/`: `bootstrap-player.py` (which uses `build-player-ffmpeg.py`) builds `libalkemyo-mpv.dylib`; `player-dependencies.json` and `player-ffmpeg-source.json` pin its inputs. FFmpeg is compiled from source. mpv and the other libraries are linked from MPVKit's prebuilt static archives. The OpenSSL, GnuTLS, Nettle and GMP entries are listed but not linked.
- `linux/`: `build-linux-player.py`, `linux-player-sources.json` (pinned tarballs, with sha256 and the mpv git tree id), and the Ubuntu 22.04 Docker entry point.
- `windows/`: the runtime's `dependencies.json`, the LGPL compile patch and SHA256SUMS. The URLs in `dependencies.json` (`sources` and `correspondingSources`) are the sources; each is pinned by sha256. The prebuilt runtime archive's upstream download may no longer be served, so every alkemyo Windows package also carries that archive and the source archives in its `SourceArchives` folder.
  The libraries of alkemyo's own Windows engine are separate. Their FFmpeg is built by `android/build-ffmpeg.py --target windows-x64` from `ffmpeg-8.1.2.tar.xz` and `zlib-1.3.1.tar.gz`, and `libfribidi-0.dll` by `windows/build-libass.py` (pins in `windows/automail-libass-source.json`) from `fribidi-1.0.16.tar.xz`. All three archives are assets of the [`v0.59.1-tf2` release](https://github.com/DeepDaddyTTV/alkemyo-open-source/releases/tag/v0.59.1-tf2).
- `RELINK.md`: how to build your own copy of each library and use it with alkemyo.

## Exact sources

Each alkemyo build that ships these libraries gets a **GitHub Release** in this repository, tagged with the build (`build-57` for Build 57, `v0.58.0` for 0.58.0, `v0.59.1` for 0.59.1, `v0.59.1-tf2` for 0.59.1 build 2, `v0.59.2-tf1` for 0.59.2 build 1, `v0.59.0` for 0.59.0, `v0.59.0-tf1` to `v0.59.0-tf8` for the 0.59.0 test builds). Its assets are the exact upstream source archives used, listed with their sha256 in the build's folder (`build-57/`, `0.58.0/`, `0.59.0/`, `0.59.1/`, `0.59.1-build-2/` or `0.59.2-build-1/`: `README.md`, `manifest.json` and `SHA256SUMS`). The `apple/` builder on the release's tag is the one that matches that build. The builders refuse any archive whose checksum doesn't match.

Upstream sources:
- FFmpeg: https://ffmpeg.org/releases/ffmpeg-8.1.2.tar.xz
- mpv: https://github.com/mpv-player/mpv/tree/v0.41.0
- libplacebo: https://code.videolan.org/videolan/libplacebo
- FriBidi: https://github.com/fribidi/fribidi
- libbluray: https://code.videolan.org/videolan/libbluray
- The rest are listed in `apple/pins/apple-player-allowlist.json`.

## Contact

alkemyomedia@gmail.com, for source requests or questions about these components.
