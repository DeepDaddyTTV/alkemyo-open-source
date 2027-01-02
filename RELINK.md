# Rebuilding and relinking

The LGPL lets you change these libraries and run alkemyo with your changed copy. Here is how to do that on each platform.

## Linux
1. Build the runtime with `linux/build-player-in-docker.sh`, which wraps `build-linux-player.py` on Ubuntu 22.04. It checks every tarball's sha256, checks that FFmpeg reports "LGPL version 2.1 or later" and that mpv's `gpl` option is off, and sets RUNPATH to `$ORIGIN`.
2. Either replace `libmpv.so.2` (and the FFmpeg `.so` files) in `/opt/alkemyo/lib`, or start alkemyo with `--private-runtime /path/to/libmpv.so.2`.
3. alkemyo needs the libmpv 2 client API (`mpv_client_api_version` major 2). A newer compatible build works.

## Windows
1. Build libmpv-2.dll with the LGPL configuration in `windows/dependencies.json` and `compile-lgpl-libmpv.patch`.
2. Replace `libmpv-2.dll` in the alkemyo folder. alkemyo records that the runtime is not the shipped one, but it doesn't refuse it. It needs only the libmpv 2 client API.
3. For the FFmpeg of alkemyo's own engine, run `python3 android/build-ffmpeg.py --target windows-x64 --out <folder>` on Linux with MinGW-w64 (`x86_64-w64-mingw32-gcc`), make and nasm. It needs `ffmpeg-8.1.2.tar.xz` and `zlib-1.3.1.tar.gz`; both are assets of the `v0.59.2-tf1` release, and the script downloads and checks them if you don't pass `--archive` and `--zlib-archive`. Then replace `avcodec-62.dll`, `avformat-62.dll`, `avutil-60.dll` and `swresample-6.dll` with the ones in `<folder>/windows-x64/bin`. Replace all four together, and keep the same FFmpeg major versions.
4. For FriBidi, run `python3 windows/build-libass.py --target windows-x64 --out <folder>` on the same system, with meson, ninja and pkg-config as well. Then replace `libfribidi-0.dll` with the one in `<folder>/windows-x64/bin`. Keep the same public C API.

## Mac
1. On an Apple silicon Mac with Xcode, run `python3 mac/scripts/bootstrap-player.py`. It downloads the pinned inputs, checks each sha256, compiles FFmpeg and writes `mac/output/runtime/libalkemyo-mpv.dylib`. It stops if the result isn't "LGPL version 2.1 or later".
2. Quit alkemyo and replace `Contents/Frameworks/libalkemyo-mpv.dylib` inside the app. Keep the same libmpv 2 client API.
3. Re-sign the library, then the app, with your own identity: `codesign --force --sign "<your identity>" <path>`. Changing the library breaks alkemyo's own signature, so features that need that signature may stop working.

## Android
1. Build dav1d with `android/build-android-dav1d.sh <ndk root> arm64-v8a <sources dir> <dav1d folder>` (`armeabi-v7a` for 32-bit devices), then FFmpeg with `android/build-ffmpeg.py --target android-arm64 --ndk <ndk root> --dav1d-prefix <dav1d folder> --out <folder>` (`android-arm` for 32-bit devices), and FriBidi with `android/build-android-libass.sh` (its first lines show the arguments). Both shell scripts need meson, ninja and `xz` on your PATH. All of them check the pinned sha256.
2. Unpack the APK and replace the matching `.so` files in `lib/<abi>/`. Keep the same FFmpeg major versions.
3. Repack it, align it with `zipalign`, and sign it with your own key using `apksigner`. Android treats a different key as a different app, so uninstall alkemyo first. That removes its data from the device.

## iPhone, iPad and Apple TV
You need a Mac with Xcode, Python 3.12 or newer (the `python3` that comes with macOS is too old: the builder unpacks with
`tarfile` filters), and these tools in one folder, as `bin/meson`, `bin/ninja` and `bin/pkg-config`: meson 1.4.2,
ninja 1.13.0 and pkgconf 2.5.1 (pinned in `apple/pins/ffmpeg-source.json`). For example:

```
python3.12 -m pip install --target ~/alkemyo-tools meson==1.4.2 ninja==1.13.0
```

then add `bin/meson` and `bin/ninja` wrappers that run them with that `PYTHONPATH`, and build pkgconf 2.5.1 into
`~/alkemyo-tools/bin/pkg-config`.

FFmpeg's `configure` refuses paths with spaces. Clone this repository, and keep `--work`, `--tools` and the download
cache, in folders whose paths have no spaces. The cache is `cache/` inside the clone unless you set
`ALKEMYO_PLAYER_CACHE` to another folder.

1. Check out the tag for your alkemyo version (`v0.59.1` for 0.59.1, `v0.59.1-tf2` for 0.59.1 build 2, `v0.59.2-tf1` for 0.59.2 build 1, `v0.59.0` for 0.59.0, `v0.59.0-tf1` to `v0.59.0-tf8` for the 0.59.0 test builds, `v0.58.0`, or `build-57` for Build 57). Get the sources: download
   `ffmpeg-8.1.2.tar.xz` and `mpv-41f6a645.tar.gz` from that GitHub release (check them with `shasum -a 256 -c SHA256SUMS`), and put the FFmpeg archive at
   `<cache>/ffmpeg-expanded/downloads/ffmpeg-8.1.2.tar.xz`. Without it the builder downloads the same file from
   ffmpeg.org. From 0.59.0 test build 6, AlkemyoASS's libraries are compiled from the sources in `apple/pins/ass-source.json`.
   The libraries linked into AlkemyoMPV, and from 0.59.1 build 2 dav1d in AlkemyoFFmpeg, come from MPVKit's prebuilt archives, which the builder downloads from
   GitHub and checks against `apple/pins/prebuilt-dependencies.json`. Their sources are also release assets.
2. Build the frameworks:

   ```
   python3.12 apple/build.py ios --work ~/alkemyo-work --tools ~/alkemyo-tools --archive <folder>/mpv-41f6a645.tar.gz
   ```

   Use `tvos` instead of `ios` for Apple TV. This writes `AlkemyoFFmpeg.xcframework`, `AlkemyoMPV.xcframework` and (from
   0.58.0) `AlkemyoASS.xcframework` to `output/ios` (or `output/tvos`), with their build receipts. Make your changes to the sources or patches first. A build
   you can use has to keep the same public C API.
3. Get an alkemyo build you can re-sign. App Store and TestFlight copies are encrypted by Apple and can't be re-signed, so
   email alkemyomedia@gmail.com to receive an unencrypted .ipa of the same version and build, which we provide on request.
   Unpack it (`unzip <file>.ipa`). The app is `Payload/Alkemyo iPad.app` for iPhone and iPad and
   `Payload/alkemyo TV.app` for Apple TV.
4. Replace `Frameworks/AlkemyoFFmpeg.framework`, `Frameworks/AlkemyoMPV.framework` and (from 0.58.0)
   `Frameworks/AlkemyoASS.framework` inside the app with the device slices of your build, for example
   `output/ios/AlkemyoFFmpeg.xcframework/ios-arm64/AlkemyoFFmpeg.framework` (for Apple TV, `output/tvos/.../tvos-arm64/...`).
   You can replace just one of them. Delete each copied framework's `Headers` folder. Leave `AlkemyoAutomail.framework`
   as it is: it loads AlkemyoFFmpeg and AlkemyoASS from the app's `Frameworks` folder, so it uses your copies.
5. Re-sign with your own Apple development certificate and a provisioning profile for the app's bundle identifier and
   your device. Sign the replaced frameworks first, then the app with its entitlements, and put your profile in the app as
   `embedded.mobileprovision`:

   ```
   codesign -d --entitlements :- "Payload/Alkemyo iPad.app" > entitlements.plist
   codesign --force --sign "<your identity>" "Payload/Alkemyo iPad.app/Frameworks/AlkemyoFFmpeg.framework"
   codesign --force --sign "<your identity>" "Payload/Alkemyo iPad.app/Frameworks/AlkemyoMPV.framework"
   codesign --force --sign "<your identity>" "Payload/Alkemyo iPad.app/Frameworks/AlkemyoASS.framework"
   codesign --force --sign "<your identity>" --entitlements entitlements.plist "Payload/Alkemyo iPad.app"
   ```

   Edit `entitlements.plist` first so that the application identifier and team are yours. The Apple TV app also has a
   Top Shelf extension in `PlugIns/`: re-sign it the same way, with its own entitlements and profile, before the app.
6. Turn on Developer Mode on the device, then install the app with
   `xcrun devicectl device install app --device <device id> "Payload/Alkemyo iPad.app"`. alkemyo calls these frameworks
   only through their public C API, so a compatible build loads without changes to the app.

Apple's platform rules decide how you can install a re-signed app. This repository does not include, and will never include, alkemyo's signing keys.

## Help
If a step doesn't work for a released build, email alkemyomedia@gmail.com with the build number.
