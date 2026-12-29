# libass in alkemyo's AUTOMAIL (Windows)

AUTOMAIL draws ASS and SSA subtitles with these open-source projects, built from their unmodified release archives
(versions and hashes in `libass-receipt.json`):

- **libass**, ISC licence (`libass-ISC.txt`), linked into `alkemyo_automail.dll`.
- **FreeType**, used under the FreeType License (`freetype-FTL.txt`), linked into `alkemyo_automail.dll`.
  Portions of this software are copyright © The FreeType Project (www.freetype.org). All rights reserved.
- **HarfBuzz**, MIT licence (`harfbuzz-MIT.txt`), linked into `alkemyo_automail.dll`.
- **GNU FriBidi**, GNU Lesser General Public License 2.1 or later (`fribidi-LGPL-2.1-or-later.txt`). It ships as its
  own `libfribidi-0.dll` beside `alkemyo_automail.dll`, unmodified, and you may replace it with your own build of
  FriBidi 1.0.x. Its source is the release archive named in `libass-receipt.json` (https://github.com/fribidi/fribidi).
