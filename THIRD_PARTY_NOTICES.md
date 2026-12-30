# Third-party notices

This file is shipped at the root of the installable plugin, next to `plugin.json`.

## Code built into the interface (`dist/index.js`)

| Library | Version | Licence | Notice |
|---|---|---|---|
| [qrcode-generator](https://github.com/kazuhikoarase/qrcode-generator) | 1.4.4 | MIT | Copyright (c) 2009 Kazuhiko Arase. The word 'QR Code' is registered trademark of DENSO WAVE INCORPORATED. |
| [react-icons](https://github.com/react-icons/react-icons) | 5.7.0 | MIT | Copyright 2018 kamijin_fanta. |
| Font Awesome Free 5 icons (through react-icons) | 5.15 | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) | Fonticons, Inc. — https://fontawesome.com/license/free. Icons are used unmodified. |
| [@decky/api](https://github.com/SteamDeckHomebrew/loader-api) | 1.2.0 | LGPL-2.1 | SteamDeckHomebrew Team. The library is used unmodified; its source is at the address above, and GameDeck's own source and build steps (README, « Building from source ») let anyone rebuild the interface with another version of it. |

`@decky/ui`, React and React DOM are provided by Steam and Decky Loader at run time and are not part of this file.

The MIT licence, which applies to qrcode-generator and react-icons under the copyright lines above:

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

## Hydra Launcher

GameDeck's hoster and download resolvers follow implementation patterns of Hydra Launcher. They were
adapted to GameDeck's Python and security architecture rather than copied as a runtime dependency.

Hydra Launcher is distributed under the MIT License:

MIT License

Copyright (c) 2024 Los Broxas

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

## Data read by the backend (`gamedeck/core/install_proton_facts.py`)

The anti-cheat facts shown before an installation come from [AreWeAntiCheatYet](https://github.com/AreWeAntiCheatYet/AreWeAntiCheatYet)'s public `games.json`, under the MIT licence (Copyright © 2021 Starz0r, Curve); GameDeck keeps a small index of it (status and anti-cheat names by Steam AppID and name). The ProtonDB rating comes from [ProtonDB](https://www.protondb.com)'s public summaries. Neither is shipped with GameDeck.

## Method adapted in the backend (`gamedeck/core/start_menu_links.py`)

The way a game's program is found from the shortcuts its installer made (Start Menu and desktops of the prefix, a target read as UTF-16 then Latin-1 text, resolved without regard to case, setups and uninstallers left out) follows `defaults/scripts/disks_exe.py` of [SkullKey](https://github.com/Necrosiak/SkullKey), under the BSD 3-Clause licence below. GameDeck's code is its own; the notice is kept as the licence asks.

```
BSD 3-Clause License

Copyright (c) 2026, Necrosiak
Original Copyright (c) 2023, Eben Bruyns
Original Copyright (c) 2022-2023, Steam Deck Homebrew

All rights reserved.

Redistribution and use in source and binary forms, with or without
modification, are permitted provided that the following conditions are met:

1. Redistributions of source code must retain the above copyright notice, this
   list of conditions and the following disclaimer.

2. Redistributions in binary form must reproduce the above copyright notice,
   this list of conditions and the following disclaimer in the documentation
   and/or other materials provided with the distribution.

3. Neither the name of the copyright holder nor the names of its
   contributors may be used to endorse or promote products derived from
   this software without specific prior written permission.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"
AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE
FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL
DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR
SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER
CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY,
OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE
OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
```
