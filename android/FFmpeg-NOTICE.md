# FFmpeg in alkemyo (AUTOMAIL)

alkemyo's playback engine, AUTOMAIL, uses FFmpeg (https://ffmpeg.org) to read media files and network streams and to
decode audio, subtitles and, on Windows and Linux, video.

- Licence: GNU Lesser General Public License, version 2.1 or later (LGPL-2.1-or-later). The texts are in this folder
  (`LGPL-2.1.txt` and FFmpeg's own `FFmpeg-LICENSE.md`). FFmpeg was configured without `--enable-gpl`,
  `--enable-nonfree` and `--enable-version3`; `ffmpeg-receipt.json` beside the libraries records the exact configure
  line and FFmpeg's own licence flags.
- Version and source: the unmodified FFmpeg release named in `ffmpeg-receipt.json` (`ffmpeg`, `source_url` and
  `source_sha256`). alkemyo makes no changes to FFmpeg's source. The same source is available from alkemyo on request
  for at least three years from the date of this release.
- Replacing it: FFmpeg ships as separate shared libraries (Windows: `avcodec-*.dll`, `avformat-*.dll`, `avutil-*.dll`,
  `swresample-*.dll` beside `alkemyo_automail.dll`; Linux: `libav*.so.*` and `libswresample.so.*` in the application
  folder; Android: `libav*.so` and `libswresample.so` in the app's native library folder). You may replace them with
  your own compatible build of the same major versions.
- zlib: on Windows, `avcodec-*.dll` and `avformat-*.dll` contain the unmodified zlib release named in
  `ffmpeg-receipt.json` (`zlib`), under the zlib licence (`zlib-LICENSE.txt` in this folder).
  (C) 1995-2022 Jean-loup Gailly and Mark Adler. Linux uses the system's zlib.
- FFmpeg is a trademark of Fabrice Bellard, originator of the FFmpeg project.
