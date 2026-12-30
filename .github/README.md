<p align="center">
  <img src="../assets/logo.svg" alt="GameDeck logo" width="128" height="128">
</p>

# GameDeck

**A catalog and a library of PC games built into Steam's Game Mode, designed for the controller.**

Version **2.2.0-rc943** · Plugin for [Decky Loader](https://decky.xyz/) · MIT license · [Français](../README.md) · **English**

<!-- ai-notice -->
> [!IMPORTANT]
> **Made with AI, as a draft.** The code and documentation in this repository were written with the help of artificial intelligence. This is not a finished product: it is here to suggest ideas and to show what is possible. Try it, borrow from it, build on it; it comes with no warranty and no promise of support.

GameDeck adds a full-screen Catalog to Steam: you browse the games published by the sources you have configured, install them with one press, and they join your Steam library with their artwork, ready to launch. Download, unpacking, Windows installer, Proton, shortcut and updates: everything is done with the controller, without a keyboard or a desktop. Its aim is to know how to install as many formats as possible: archives, installers and disc images. It provides neither games nor sources.

> [!WARNING]
> **Experimental project.** GameDeck changes quickly and comes with no warranty. Preferably install it on a test machine, and keep a backup of your data before each update.

![The Catalog as it opens: the game in focus in a scene, the first row whole](../assets/screenshots/selection.jpg)

| All games | Game page |
| --- | --- |
| ![All games, the newest first: the search, “Filtres” (Filters), “Trier” (Sort), “Lettre” (Letter), then two whole rows of games with their platform and their year](../assets/screenshots/all-games.jpg) | ![A game's details, laid out as Découvrir's and with the same facts: the game in a scene across the width, “Installer” (Install) with its size and its versions, no Steam price nor offer, the reviews, the controller, the modes, four screenshots](../assets/screenshots/game-page.jpg) |
| **Install window** | **Moods and categories** |
| ![The install window: the size, the platform, the disk, the planned Proton and the ProtonDB rating, and “Install”](../assets/screenshots/install.jpg) | ![Under the Selection's rows: the moods, then the categories with their number of games](../assets/screenshots/categories.jpg) |
| **Third-party clients** | **Settings** |
| ![Third-party and standalone clients: the cover of each one's game, a drawn card for those without one, and what the console has of it](../assets/screenshots/community-clients.jpg) | ![Settings › General in full screen: the seven sections on the left, the open one in chalk white as the console's settings](../assets/screenshots/settings.jpg) |
| **Selection, without any theme** | **Downloads, without any theme** |
| ![The Selection without a theme: the same page, its first row whole as it opens](../assets/screenshots/selection-no-theme.jpg) | ![Downloads without a theme: “Browse the Catalog” under the focus, “While a game runs”, “From a file or removable media”](../assets/screenshots/downloads-no-theme.jpg) |

The screenshots show the interface in French; it is in English when Steam is.

The Selection, “All games”, the game's details and the install window show free games here, gathered for the pictures.

## Contents

- [Features](#features)
- [What GameDeck does not do](#what-gamedeck-does-not-do)
- [Compatibility](#compatibility)
- [Installation](#installation)
- [Getting started](#getting-started)
- [Writing a source](#writing-a-source)
- [Settings](#settings)
- [With the controller](#with-the-controller)
- [Privacy and security](#privacy-and-security)
- [Troubleshooting](#troubleshooting)
- [Building from source](#building-from-source)
- [License](#license)

## Features

### The Catalog

- **A full-screen view inside Steam**, opened from the Steam menu (**Catalog**) or from GameDeck's panel. Four sections in a bar on the left: **Selection**, **All games**, **Downloads** and **Third-party clients**; LB and RB move from one to the next.
- **The Selection shows its games as it opens**: the game you are on in large, with its size and how many versions it has, then a whole row of covers, titles included. ▼ goes on to the next row, which comes to the same place. Under each cover, the same line everywhere: the platform and the year (“PC · 2019”, “Switch · 2023”), and at its end what you have of the game, “Installed”, “Owned”, “Update” or the install under way. The size is in the scene, on the details and where you choose the version. The Catalog shows its sources only: no price, promotion or offer of the Steam Store and no row built on Steam — those are in Découvrir, NovaHome's shared store. The game's state, the large button, X and the first cell of the game's page follow one rule: what is on its way first, then what is installed, then what you own in your Steam library. A opens the details, X installs, plays or opens the library, Y searches.
- **Search and filters** over the whole catalog, served by a local index: a search answers without waiting for the network, and gives the best known games first. Two entries of one game make a single tile; an older game and its remake each keep their own, with their year when they share a name. “All games”, the results and the categories are the same page: one line (the search, “Filters”, “Sort”, “Letter”, the number of games), then two whole rows; LT and RT turn the pages.
- **“All games” opens on the newest ones**, by release date. “Sort” also offers the name or the installed games first, and your choice is kept. “Letter” leads straight to a letter from A to Z, or to “#” for numbers and other alphabets, with the filters and the search in place: the list is then sorted by name.
- **Details for each game**, laid out as Découvrir's in the shared store. What matters is there as they open: the game's picture, its name, genres, date, modes and what it is about; four cells, first the ways to have it (the Catalog with its size and how many versions, your Steam library when the game is there, the versions of another entry of the same game, the console versions when ROMDeck has them), then the player reviews, the controller, the modes or the critics; and four screenshots (A enlarges them, ◀ ▶ go from one to the next). Below: “About the game” (the text of the Steam page in your language, or the sources' one, and the table of facts; on a French console, a game without a French text shows the English one and says so), “Other sources” past four, “For this game” (its page in the library, similar games, favorites…) and, on request, the technical details (version, source, where the information comes from). The same page opens from the Selection and from “All games”. LB and RB never leave them; B closes them and gives the focus back to the tile. A game you already own on Steam says so and opens its game page; a game the console already has — installed by Steam or through a shortcut of the library — says “Play”, as in Découvrir. The description, the date, the genres, the modes, the controller and the languages follow the same rule as Découvrir's, from one module both plugins share.
- **Artwork and details** taken from Steam, and from SteamGridDB or IGDB if you give them a key. The pictures kept on disk are limited to 2 GB; those of games installed or in Steam always stay.
- **Proper pictures in the Steam library**: Steam's official pictures first when Steam knows the game, never a stretched cover nor a blurred background as the big picture (the whole cover is then set on its own blur), a logo and an icon. A pass checks GameDeck's shortcuts at start, then every week, and after each install; a picture you chose stays.
- **Adult content hidden** by default, based on Steam's and IGDB's data; a Catalog filter shows it.
- **In a shared store**: another plugin can bring the Catalog's games together with other sources' (open contract `nova.stores`). The Catalog gives it each game's full page, read on the console — only its own screenshots (IGDB, SteamGridDB, Steam) and summary, never a release's banners or notes —, and installing still goes through its own window: version, drive, confirmation. A game the library already starts through a shortcut is said installed there and starts through that shortcut.

### Download and install

- **A single press on “Install”** takes the recommended version and the disk that has room. The window says what the game runs on, “Linux” or “Windows · Proton”, and a game's own Linux build, offered as a direct download, comes before its Windows releases; the other versions, sources and methods stay within reach, folded.
- **Direct link, torrent or multi-part file.** An interrupted direct download resumes where it stopped when the server allows it, or from the next link when it gives the same file; without network, it waits and starts again by itself. Pause, resume and cancel follow the real state of the transfer; a cancelled transfer gives its room back, and an install that would not fit on the disk waits for the room instead of filling it.
- **Many install formats.** `.zip`, `.7z`, `.rar`, `.tar` (gz, bz2, xz) and `.zst` archives, in one or several volumes, even one inside another; `.iso` disc images; `.exe` and `.msi` Windows installers, without a window when the installer allows it, on screen otherwise; Linux programs, AppImages and GOG installers for Linux; games already installed, delivered as an archive. A heavily compressed version, long to unpack, is waited for as long as its installer works.
- **The install keeps to itself.** A Windows installer or a 7-Zip extraction runs in its own systemd unit, when the system has them, away from Decky: if memory runs short, only the install stops, and it starts again by itself once memory is back.
- **When a download ends**, “<game> is installed · Play” shows at the top of the Catalog, whichever section is open, with the focus on “Play” in Downloads.
- **While you play**, downloads go on, slow down to 2, 5 or 10 MB/s, or pause; installs run behind the game (disk throughput, priority) or wait until it ends; the catalog update stops and is taken up again after, or goes on. The three choices are in one place, also opened from the Downloads page.
- **Install from a file** already on a USB stick, a card or a disk (`.zip`, `.7z`, `.rar`, `.exe`, `.001` volumes): the file is read in place, never moved or deleted.
- **Optional debrid service** (TorBox or Real-Debrid): with your key, a game the service already holds is downloaded directly from it.
- **Human step**: when a file host requires a check (CAPTCHA, button, countdown), GameDeck does not get around it; it shows a QR code so that you complete it on your phone.

### In Steam

- **Installed games become Steam shortcuts** with cover, banner, logo and icon, optionally sorted into collections (“Catalog”, “Catalog · installed”, “Catalog · to install”, “Catalog · updates”). They follow Steam's language: renamed where they are, they keep their games and their place in the tabs.
- **Steam's Downloads page** also shows GameDeck's transfers; a game's page receives the Catalog's actions.
- **The page of an installed game** also says its last session (day, length, new achievements, screenshots) and Steam's verdict for the Steam Deck. A game linked to no Steam game offers “Choose the game on Steam…”: a list with pictures and names, and nothing is linked without your confirmation.
- **Windows games**: Proton (or GE-Proton, installed on demand) and one prefix per game; the common components a game needs can be set up at its first launch: “Play” answers at once, installs them, then starts the game. The program that is launched can be changed from the game's options when the automatic choice is not the right one. When it is in another folder and a single copy is there, “Use the new program” takes it in one press. Before installing, the window says the planned Proton, the game's known anti-cheat (AreWeAntiCheatYet's public list) and its ProtonDB rating when they are known. A game left on an older GE-Proton, or on a tool that is gone or unknown, is offered the newest GE-Proton installed (“Manage › Game’s Proton…”), game by game, with a way back; no tool is removed.
- **Unknown version**: when GameDeck does not know which version of a game is installed, the game's details say so and offer “Choose a version…”. Nothing is updated without your choice.
- **Game updates** from their source: files replaced, saves and settings kept, rollback to the previous version possible. An update keeps the game's platform (Linux or Windows), and an update you set aside is no longer offered. With **Automatic game updates** (off by default), the Catalog is checked once a day while the console is idle (no game or transfer running, within the chosen hours); the setting shows when it was last checked. An automatic update keeps the replaced version 14 days to go back to; without room for that copy, it waits for your go-ahead. Its end, done or failed, is said in Downloads and in the history.
- **Game saves**: before an uninstall, GameDeck says whether the saves have a copy and offers “Copy, then uninstall”. The copies made at the end of a game only replace copies of the same kind: a copy you made, or the one kept before a restore or an uninstall, stays.
- **A game whose folder is gone** (deleted by hand, for example) is no longer said installed: its page says “Files missing” and offers “Reinstall” or “Remove from the list”, which deletes nothing. An unplugged drive does not count as gone.
- **Everyday help**: the likely cause when a game stops at once, the games' language, a copy of the saves at the end of each session when their folder is set (and before each one, if you turn it on), the number of players online, and “Leftover cleanup” for what uninstalled games and abandoned downloads leave behind, after confirmation.
- **The console's buttons**: full screen, the buttons of the Catalog, of a game's page and of several of GameDeck's dialogs (the question before a removal, pictures, news, the launch mode, file hosts, a game that stops at once) are those of the console's other applications — an outline at rest, the hue's fill under the focus, the main button filled —, with or without a theme. In the Quick Access menu they stay Steam's.
- **A look of your choice** (**Settings › Appearance**): one palette among six — Waypoints by default, one color per place (sky blue for the Catalog, chalk white for its Settings as for the console's settings), Lamplight, Chalk, Slate, Mint 2026 or a custom hue, set with the controller with a guaranteed contrast —, the background color (graphite, brown, bluish or black), the text size, reduced motion and the density. The setting follows the console's, shared with the other applications that know it, or stays GameDeck's own. With no theme installed, GameDeck looks the same.

### Playing online

- **Third-party clients** (Plutonium, CB Launcher…) bound to an installed base game, with a “Play via …” button on the game's page.
- **Standalone clients** installed with one press together with their free game: OpenRA (Red Alert, Tiberian Dawn, Dune 2000), Odamex with Freedoom, CnCNet Tiberian Sun, Unreal Tournament and Unreal Tournament 2004 (OldUnreal), the Toontown Rewritten launcher.
- **Mode and server choice at launch**: a third-party client shortcut offers its game modes, and the list of public servers when the game can join them.

| Mode choice at launch | Public servers before launch |
| --- | --- |
| ![The mode choice when a third-party client shortcut starts](../assets/screenshots/launch-mode.jpg) | ![The list of a game's public servers](../assets/screenshots/servers.jpg) |

## What GameDeck does not do

- **It provides no games.** It reads the catalogs — the “sources” — you configure. Without a source, the Catalog is empty. Only use sources and content you have the right to use.
- **It solves no CAPTCHA.** It reads the page of the file hosts it knows to find the file's address; a human check stays yours.
- **It does not check your rights.** It removes no protection itself, but it installs a version as your source publishes it, even one its publisher modified, applies the Proton settings its files ask for, and finds its saves and achievements. Only add sources you are allowed to use.
- **It does not guarantee** that a published link, a downloaded file and a game that starts go together: a source may publish an incomplete file or a version that does not run on Linux.
- **It does not change the system**: no `pacman`, no `rpm-ostree`, no `steamos-readonly`. The tools it needs are installed in its own folders, without administrator rights.

## Compatibility

| Component | Supported |
| --- | --- |
| **Steam** | Game Mode, current client and previous client |
| **Decky Loader** | 3.x and 4.x |
| **Systems** | SteamOS, Bazzite, CachyOS and any distribution that runs Steam in Game Mode with Decky |
| **Processor** | x86-64 |
| **Languages** | French and English: it follows Steam's language (French when Steam is in French, English otherwise) |

Every version is tried on a machine running CachyOS (Handheld edition). The other systems are supported by design, without regular trials: feedback is welcome.

### With the other plugins

GameDeck works on its own and depends on no other plugin. It adds its elements to Steam's pages without replacing those of others, leaves aside the shortcuts created by another plugin or an emulator, and keeps its look with or without a theme. Each Steam integration has its own switch, and **Settings › General › Steam integrations** turns them all off at once.

| With | What it adds | Without it |
| --- | --- | --- |
| [NovaHome](https://github.com/GaetRekt/NovaHome) | Discover, its shared store, brings the Catalog's games together with the other sources'; its home follows GameDeck's transfers and achievements. | The Catalog opens on its own. |
| [ConsoleDeck](https://github.com/GaetRekt/ConsoleDeck) | GameDeck's notifications go through the console's queue, its games are on the Storage page, its phone pages in the phone remote. | GameDeck shows its notifications itself; its QR code is enough. |
| [MediaDeck](https://github.com/GaetRekt/MediaDeck) | While a video plays, GameDeck stops watching Steam's pages, as during a game. | Nothing changes. |
| [ROMDeck](https://github.com/GaetRekt/ROMDeck) | A game's page also offers its console versions. | The line is not shown. |
| [DeckLink](https://github.com/GaetRekt/DeckLink) | GameDeck tells it the current game and server, so that your friends can join you, and joins a friend's game when it asks. | Nothing is passed on. |
| [SplitDeck](https://github.com/GaetRekt/SplitDeck) | “Can be played by two on this console with SplitDeck” on the games concerned, “by more than two” when the game takes three or four; SplitDeck finds the games GameDeck installed. | The mention is not shown. |
| BC250 Nova theme ([BC250-Console](https://github.com/GaetRekt/BC250-Console)) | The same design across Steam's whole interface. | GameDeck keeps its look. |

### Catalog service

A source can be a plain JSON file served over HTTPS: no service is needed. A source can also go through a compatible catalog service, which then adds editorial selections, the resolution of file-host links behind an intermediate page, and a wider list of third-party clients.

## Installation

GameDeck is not distributed through Decky's store: it is installed from the ZIP file of its releases.

1. Install [Decky Loader](https://decky.xyz/) by following its documentation.
2. Download `GameDeck-<version>.zip` from the [releases](https://github.com/GaetRekt/GameDeck/releases) page. The `.sha256` file next to it checks the archive; the `-source.zip` file holds the sources.
3. In Decky's settings, turn on **Developer mode**, then, on the **Developer** page, choose **Install plugin from ZIP file** and the downloaded archive.
4. Open the Quick Access menu (the **…** button), then Decky's tab: GameDeck is there.

**Plugin updates**: in **Settings › General › Plugin updates**, set the repository's address (<https://github.com/GaetRekt/GameDeck>, typed on the phone through a QR code). The current versions are pre-releases (rc), and an installed pre-release follows the pre-releases by itself; if **Channel** is set to **stable versions**, the check says how many pre-releases it leaves out. GameDeck then checks for new versions, installs them on request and can go back to the previous one (“Go back to version …”). Automatic installation only accepts versions signed with an Ed25519 key you have configured.

**Uninstalling**: from Decky's list of plugins. Installed games, their prefixes and your settings stay on the disk, and so do the Steam shortcuts until you remove them.

## Getting started

1. **Choose a games folder** in **Settings › General › Storage**, on the disk you want (SD card, USB disk or internal disk).
2. **Add a source** from GameDeck's panel, **More › Sources**: its HTTPS address and a name. A long address is typed on the phone, through a QR code. Test the source, then sync it.
3. **Open the Catalog** from the Steam menu or GameDeck's panel, choose a game and press **Install**.
4. **Follow the install** in the **Downloads** section; when it ends, the game is in your Steam library.

For torrents, GameDeck installs and sets up its own qBittorrent instance (**Settings › Downloads**), or uses yours. The tools a path needs (7-Zip, UMU, a Proton…) are offered when that path needs them; a tool already present is reused.

## Writing a source

GameDeck can read several kinds of sources: a JSON manifest, the releases of a GitHub or Gitea repository, Flathub, itch.io (with butler), your GOG account (through Heroic's session), or a local or network folder.

A source is a JSON file served over **HTTPS**. The simplest format fits in a few lines:

```json
{
  "schema": 1,
  "games": [
    {
      "id": "supertux",
      "title": "SuperTux",
      "version": "0.7.0",
      "kind": "http",
      "url": "https://github.com/SuperTux/supertux/releases/download/v0.7.0/SuperTux-v0.7.0.glibc2.38-x86_64.AppImage",
      "filename": "SuperTux-v0.7.0.glibc2.38-x86_64.AppImage",
      "runner": "native",
      "executable": true
    }
  ]
}
```

A richer format (an `items` list instead of `games`; its `schema` and its fields are in `gamedeck/providers/manifest.py` and the files beside it) adds description, genres, platforms, artwork (`artwork`: `cover`, `hero`, `header`, `logo`, `icon`), screenshots and several methods per version (`uris`: direct link, torrent, multi-part archive with its volumes and their checksums).

A few rules:

- **Stable identifiers**: `id` does not change from one version to the next; the version goes in `version`, not in the title.
- **Exact data**: an unknown detail stays absent rather than guessed; `steam_appid` is only given when it really points to the game.
- **Files, never commands**: a source cannot provide a script or a command. File names and paths are sanitised, and nothing a source publishes can leave GameDeck's folders.
- **Checksums**: a `checksum` (`sha256:<hex>` or `sha512:<hex>`) is verified before the install.

## Settings

Settings are grouped into seven pages, in GameDeck's panel (**Settings**).

| Page | Content |
| --- | --- |
| **General** | Games folder and disks, Steam integrations, full-screen Catalog, notifications, plugin updates |
| **Downloads** | Automatic game installs, queue, “While a game runs”, qBittorrent, debrid service |
| **Games and launch** | Proton and Windows compatibility, first-launch help, in-game name, game updates |
| **Saves** | Copies of game saves, backup and restore of the Catalog |
| **Catalog and sources** | Sync at startup, cleanup of old entries, online catalog |
| **Appearance** | Palette, colors per place, background, game colors, text size, reduced motion, density; “Follow the console” or a setting of GameDeck's own |
| **Advanced** | Compatibility tools (Proton and packages), diagnostics, log, full view of every setting |

Long entries (a source's address, a service key) are typed on the phone: GameDeck shows a QR code that opens an entry page served by the machine on the local network, for the time of the entry. That page is not encrypted: use it on your home network only.

## With the controller

| Button | Action |
| --- | --- |
| **D-pad, left stick** | Move the focus |
| **A** | Confirm; Steam's legend says what A does |
| **B** | Go back; from the section bar, leave the Catalog |
| **LB / RB** | Previous or next section of the Catalog; from a game, you stay among the games |
| **≡** | On a game, its menu |
| **LT / RT** | Previous or next page of a list |

No keyboard entry is needed in the usual paths.

## Privacy and security

**What is kept on the machine.** Settings, the synced catalog, the search index and the transfer records in `~/homebrew/settings/GameDeck`; games in the chosen folder, their Windows prefixes next to them. The keys you give (debrid, SteamGridDB, IGDB) stay there and are never shown again. A Catalog backup (**Settings › Saves**) contains these keys: keep it private. For a GOG source, GameDeck reads Heroic's session on the machine and uses it with GOG; it does not copy it into its own settings.

**What goes out on the network.** What a path asks for:

- the addresses of the sources you added, and the file hosts of the version you install;
- game details and artwork: Steam, and SteamGridDB or IGDB when a key is given; PCGamingWiki, without a key, for a game Steam or IGDB did not identify;
- a game's public player count, asked of Steam while its page is open (can be turned off);
- the public server lists and the sites of third-party clients, when you open or install them;
- GOG, itch.io, Flathub or GitHub, if you added them as sources;
- before a Windows game is installed: AreWeAntiCheatYet's public anti-cheat list (once a week) and the game's ProtonDB rating (kept 30 days);
- the chosen debrid service, only with your key;
- the servers of the tools installed on demand (qBittorrent, 7-Zip, Proton, runtime packages), whose checksums are verified;
- the release repository you set, for plugin updates;
- when a download is cut: a bare connection to Steam or to 1.1.1.1, sending nothing, to know whether the network is there.

GameDeck sends **no telemetry**. The diagnostic report is only created when you ask for it, stays on the machine, and leaves out keys, tokens and signed links.

**Privileges.** The backend runs with Decky's `root` flag, so that it can update its own folder. Games, installers and tools always run under your account, never as root; Windows installers run in a Bubblewrap sandbox, without network: they see the disk read-only and write only to GameDeck's folders, the install folder, their prefix and a few temporary and cache folders. Without Bubblewrap, an installer shown on screen runs without that protection. Archives are extracted with a check of paths and symbolic links, and a deletion only ever touches a folder GameDeck manages.

## Troubleshooting

| Symptom | What to do |
| --- | --- |
| The Catalog is empty | Add a source (**More › Sources**), test it, then sync it. |
| A source does not sync | Check that the address uses HTTPS and returns the JSON itself (on a forge, the raw file's address). The last valid catalog is kept. |
| A download no longer moves | Open its line in **Downloads**: the state says what is missing (space, file host, human step on the phone). |
| A Windows game does not start | In the game's options, try another Proton version or another launch program; **Settings › Games and launch** offers first-launch help. |
| An install stopped for lack of memory | It resumes by itself once memory is back; quitting the running game speeds this up. |
| GameDeck is gone after an update | Reinstall the ZIP of the version you want from Decky's **Developer** page: settings and games stay. If GameDeck still opens, **Settings › General › Plugin updates › Go back to version …**. |

**Diagnostic report**: **Settings › Advanced › Diagnostics** creates an archive to attach to a report (versions, state of the tools, recent transfers, log), without keys or credentials; it is fetched on the phone through a QR code.

## Building from source

You need Node.js 20 or later, [pnpm](https://pnpm.io/) 9 and Python 3.11 or later.

```bash
pnpm install --frozen-lockfile
pnpm run build                 # builds dist/index.js
sudo bash scripts/install.sh   # copies the plugin to ~/homebrew/plugins/GameDeck and restarts Decky
```

`scripts/install.sh --no-restart` copies the plugin without restarting Decky.

| Path | Role |
| --- | --- |
| `src/` | Interface (TypeScript, React), loaded into Steam by Decky |
| `gamedeck/` | Backend (Python): sources, catalog, downloads, installs, Steam integration |
| `main.py` | The backend's entry point for Decky |
| `gamedeck_launch.py` | Launcher called by the Steam shortcuts of installed games |
| `gamedeck_update.py` | Plugin updates, kept outside the `gamedeck/` package so that a rollback still works if a version ships a broken package |
| `scripts/` | Build configuration (Rollup) and install script |
| `assets/` | Logo and screenshots |

`plugin.json` carries the version number; the [changelog](../CHANGELOG.en.md) describes each version.

## License

GameDeck is distributed under the [MIT license](../LICENSE). The third-party components built into the interface and their licenses are listed in [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md).
