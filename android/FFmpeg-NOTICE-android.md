<!-- Android variant of FFmpeg-NOTICE.md (owner 2026-10-29: LGPL 2.1 on Android). -->
# FFmpeg in alkemyo (AUTOMAIL)

alkemyo's playback engine, AUTOMAIL, uses FFmpeg (https://ffmpeg.org) to read media files and network streams and to
decode audio and subtitles; on Android, video is decoded by the system's MediaCodec, and by FFmpeg where the device has no
decoder for it. AV1 is then decoded by dav1d (https://code.videolan.org/videolan/dav1d, BSD-2-Clause, `dav1d-COPYING.txt` in
this folder), which is linked into `libavcodec.so`.

- Licence: GNU Lesser General Public License, version 2.1 or later (LGPL-2.1-or-later). The texts are in this folder
  (`LGPL-2.1.txt` and FFmpeg's own `FFmpeg-LICENSE.md`). FFmpeg was configured without
  `--enable-gpl`, `--enable-nonfree` or `--enable-version3`, and with no TLS library; `ffmpeg-receipt.json` beside the libraries records the exact
  configure line and FFmpeg's own licence flags.
- Version and source: the unmodified FFmpeg release named in `ffmpeg-receipt.json` (`ffmpeg`, `source_url` and
  `source_sha256`). alkemyo makes no changes to FFmpeg's source. That source, with the build scripts and configure
  line, is published at https://github.com/DeepDaddyTTV/alkemyo-open-source, and you can also request it, or the
  other materials the LGPL requires for relinking, by emailing alkemyomedia@gmail.com, for at least three years from
  the date of this release.
- Replacing it: FFmpeg ships as separate shared libraries (`libavformat.so`, `libavcodec.so`, `libavutil.so` and
  `libswresample.so` in the app's native library folder). You may replace them with
  your own compatible build of the same major versions, and relink alkemyo with it for your own use (Terms of
  Service, section 4). alkemyo's own media layer (`libalkemyo_media.so`) loads them as shared libraries and is not
  itself LGPL code. No GPL component is part of alkemyo on Android.
- FFmpeg is a trademark of Fabrice Bellard, originator of the FFmpeg project.
