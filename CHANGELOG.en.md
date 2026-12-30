# Changelog

GameDeck's versions, newest first. The installable package of each version is on the [releases](https://github.com/GaetRekt/GameDeck/releases) page.

[Français](CHANGELOG.md) · **English**

## 2.2.0-rc943 — 30 December 2026

- **A source that is down is named**: when a source's list does not answer, the Catalog says which one, and that the game is not at fault. Before, it claimed the game's file was no longer on the server.
- **The game's details stay open when an install ends**: “Play” takes the place of “Install”, already under the focus. Before, they closed and you were back on the grid. If you had left them, the “… is installed” banner still waits for you in the Catalog.
- **“From a file”**: the install is followed in Downloads, on the same card as the others, with the focus on it, then “Play”. “Pick the executable” no longer shows when there is nothing to choose. “Play” also starts a game that is not in the Catalog.
- **At the start of a download**, the card says “Getting ready…” instead of “Progress not given”.
- **With SplitDeck**: a game that takes three or four players “can be played by more than two”. A game confirmed for two is still said for two.

## 2.2.0-rc942 — 30 December 2026

- **“All games” opens on the newest ones**: by release date, the latest first, and no longer on the games already installed. “Sort” says “Release date”, “Name” or “Installed first”. The order you choose is kept from one start to the next; in a search, the results stay by relevance.
- **Go to a letter**: the “Letter” button opens a grid from “#” to “Z”. One press leads to the first game of that letter, without going through the other pages, with your filters and your search. The list is then sorted by name, and the window says so. “#” holds numbers and other alphabets.
- **Sorting by name follows the reading order**: accents and the punctuation before a name no longer count. “Éclair” is at E, no longer after Z.
- **A game's description never empty for a matter of language**: on a French console, when Steam has no French text, the game's details show the English one, and say so.
- **Unknown version**: when GameDeck does not know which version of a game is installed, the game's details simply say so and offer “Choose a version…”. Nothing is updated without your choice and your confirmation.
- **Repository page**: it says better what GameDeck can install (archives, installers, disc images) and what it does not check for you.

## 2.2.0-rc941 — 30 December 2026

- **A game whose files are gone is no longer said installed**: when its folder was deleted by hand, its cover and its page say “Files missing”. The page offers “Reinstall”, or “Remove from the list” after a question: nothing is deleted from the drive. A game on an unplugged drive stays among the installed ones. The panel counts these games apart.
- **The online catalog stays there when it is slow**: its last rows show at once, and GameDeck asks for them again behind the page. Before, the Selection and Découvrir lost them for as long as the service took more than a few seconds to answer. A source that is down is no longer asked again at every letter of a search.
- **The controller answers as in Découvrir**: LB / RB from a game open the next section without leaving the games, and ≡ opens the game's menu: install or play, view the game, go to a row, Catalog settings. Back in the Selection, the game you had left at the end of a row stands whole, no longer cut at the edge.
- **Your lists and settings better protected**: a failed read of the drive can no longer empty the library or another list. What you turned off in Steam's pages no longer comes back while GameDeck starts. GameDeck finishes saving when Decky stops it, even if Decky no longer answers.
- **Safer plugin updates**: a pre-version follows the pre-versions without any setting, and the stable channel says how many it leaves out instead of “up to date”. The whole address of a repository is enough, whatever its server. An automatic install that fails waits before it tries again. A version that cannot start gives way to the previous one. The messages follow Steam's language.
- **The right program of Unreal games**: it is chosen by itself even when the game and its folder do not have the same name. An archive placed beside a game and Unreal's crash reporter are no longer offered.
- **Steam collections**: “Catalog” and “Catalog · installed” agree, community clients included. “Catalog · to install” counts only the games Steam shows; once empty it stays in place, for the tabs that use it.
- **Shorter Settings**: one or two sentences per setting. The three save settings say what each of them does: “Copy at the end of each session”, “Allow going back to before a session” and “Add the Catalog's games to Ludusavi”.
- **On screen**: a game without a wide picture shows its cover as tall as the scene, on a ground of its own colors. Consoles have the same names as in Découvrir (“Nintendo Switch”, “Super Nintendo”, “PlayStation 2”). The name of the page stays whole at the top of the Settings column. In the Quick Access menu, the panel is called “Catalog”.
- **A palette or colors chosen before this version** are to be chosen again, once, in Settings › Appearance.

## 2.2.0-rc940 — 30 December 2026

- **“Catalog” and “Settings” whole at the head of the column**: the name of the page is measured in the weight it is drawn in, then made just small enough to fit, never under 24 px. Without a theme and at the largest text size, the French “Paramètres” ran slightly past the column. The measure is now the one of the module shared with NovaHome: the name behaves as Découvrir's does.
- **Repository page made precise**: what each of the console's other plugins adds, the channel to choose to receive pre-releases, the kinds of sources, what goes out on the network, and what the installers' sandbox really protects.

## 2.2.0-rc939 — 29 December 2026

- **“PC port” as soon as Découvrir opens**: after a restart, the page of Super Mario Galaxy said “With an emulator” until a search had been made. How the game runs here, as a port or with an emulator, is now read at once in the console's catalog.
- **“Turok 2008” is no longer offered among the versions of Turok (2015)**: an older year written without brackets right after the name of the game is recognized too, where you choose the version. Games whose name ends on a number (Cyberpunk 2077, Anno 1800, FIFA 2005) keep all their versions.
- **No more red underline under the names of games**: the spelling checker is off in “Search everywhere” (GameDeck's panel), in the panel's other searches and in the name of a game installed from a file. It already was in the full-screen Catalog.

## 2.2.0-rc938 — 29 December 2026

- **Complete game pages in Découvrir**: a game opened from a row of the online catalog (Super Mario Galaxy, Portal 2…) shows its size, its screenshots and its date when the console's catalog knows them. These pages used to have no size and no screenshots. “Play” works from them too for an installed game. When a game's identity is in doubt, the page says nothing rather than showing another game's facts.
- **A game to come is no longer taken for an older one of the same name**: “Fable”, announced for 2027, was offered at 136–429 MB with versions put online since 2008. Découvrir no longer offers to install it. In the Catalog, those versions stay under their name, without the year or the cover of the game to come; Cyberwar, Disciples, Lurking, Quilt and Starcraft were in the same case. A version whose name says an older year (“Nocturne (1999)”) is no longer offered with those of the recent game, nor where you choose the version.
- **No false release date**: the page of “Soulcalibur II + HD pack” in Découvrir no longer gives the day the version was put online as the game's date.
- **On the first start**, the Catalog's index is rebuilt once; sizes may be missing in the meantime.

## 2.2.0-rc937 — 29 December 2026

- **The same line under every cover**: the platform and the year, “PC · 2019”, “Switch · 2023”, “PS2 · 2005”, or the platform alone when the year is not certain. No size under a cover any more: it stays in the scene, on the game's details and where you choose the version. What you have of the game (“Installed”, “Owned”, “Update”, “Installing 40%”) or “Add-on” stands apart at the end of the line, in words or by its sign alone when there is no room.
- **Installing from Découvrir** asks the Catalog's question at once (the recommended version, the disk): the details no longer open a second time. B goes back to the game in Découvrir. If it fails, a sentence says why, with “Try again” and “View game”.
- **Errors in words**: “HTTP 502” becomes “The online catalog is not answering. Try again in a few minutes.”, and “Install” becomes “Try again”. The code stays in the diagnostics.
- **Upright covers**: a game whose picture came from a download page takes the upright cover its other releases give (Mario Kart World, Paper Mario, Super Mario Bros. Wonder…), in Découvrir and on its details.
- **Every collection of the online catalog** is given to Découvrir, instead of the first three. “Steam Store” chosen as the preferred source in Découvrir means “Automatic” in the Catalog.
- **Settings in large text**: “Downloads” and “Games and launch” are written whole in the column, up to the largest text size.

## 2.2.0-rc936 — 29 December 2026

- **The Catalog shows its sources only**: no Steam price or promotion any more under the covers, in the Selection's scene or on a game's details; no “Steam Store” cell, “View on Steam”, “Get” or Y “Steam Store page”. X installs from the Catalog. The rows built on the Steam Store (Steam's 24-hour player peak, top sellers, most-wishlisted upcoming games) and the games without any source leave the Selection. Steam's offer stays in Découvrir, NovaHome's shared store, which keeps its prices and promotions.
- **What you have through Steam is still said**: a game installed, being installed or owned in your Steam library keeps “Play”, “See the download” or “View in library”; its cell is now called “Steam library”.

## 2.2.0-rc935 — 29 December 2026

- **Settings in the console's settings colors**: GameDeck's Settings (the open page, the switches, “Follow the console”) take the hue of the console's settings, as NovaHome's and ConsoleDeck's do: chalk white with the Waypoints palette. The rest of the Catalog keeps its blue. The hue can still be changed in Settings › Appearance, place by place.
- **Compatibility tools: one name**: the lines that sent you to “Runtimes & dependencies”, a page that does not exist under that name, now send you to “Compatibility tools”, at the bottom of Settings › Advanced; so do the installer's error message and the setup assistant's step.
- **Third-party clients without a cover: a drawn card**: Odamex, Toontown Rewritten and ElDewrito, whose game is not a Steam game, no longer show an empty grey box: a card in the Catalog's hue carries the client's name and its game's. Under every tile, the client's name then the game, as for the clients that have a cover.

## 2.2.0-rc934 — 28 December 2026

- **The Catalog's menu stays whole at large text**: “Catalog” and “Downloads” are no longer broken in two with a hyphen when the console's text is enlarged or the font is wider than the theme's. A word too wide is written a little smaller (never under 16 px for a line, 24 px for the title), and the menu's lines all keep one size.
- **ZIP and tar unpacking at low priority**: a ZIP or tar archive unpacked by GameDeck itself now gives way to the game, as 7-Zip already did (low processor priority, disk last). The rest of the plugin keeps its priority and answers as fast as before.

## 2.2.0-rc933 — 28 December 2026

- **Cancelling a download gives its room back**: the cancelled transfer's folder is deleted, even when an unpacking or a program was still writing in it at the moment of the cancel. GameDeck then waits until nothing works there any more and tries again by itself (a few seconds, then a few minutes later, and at the next start). A deletion that fails no longer makes the cancel fail. Only the transfer's own folder is deleted: never a followed link, nor a folder another transfer uses or that holds a game.
- **Abandoned downloads** (Storage): cancelled torrent transfers that had kept their files are offered there, with their title and size, beside the folders without a transfer. Nothing is deleted without your consent. A paused, ready or unfinished transfer never appears there.
- **Room checked before a setup**: a tracked setup (GOG, Inno Setup) that would not fit on the disk is no longer started. The line says “Not enough space: X GB needed, Y GB free” and the installation starts again by itself once the room is freed; the downloaded files are kept. What an earlier attempt had already written counts as available room. A setup that still stops on a nearly full disk says so (“Disk full: the setup stopped (code 5) with 143 MB free…”) instead of a bare exit code.

## 2.2.0-rc932 — 28 December 2026

- **.tar.gz, .tar.xz and .tar.bz2 archives**: they are unpacked in a single pass instead of two, 1.6 to 1.9 times as fast depending on the format, and the bar moves from the start. Each file goes through the same checks as before. A file that would not fit in the space free at the start is never written: the line waits for the space, as for the other archives.
- **Lighter unpacking**: the Downloads line is saved once a second at most, instead of four or five times. A cancel stops the unpacking at once, and the line keeps “Cancelled”.
- **Downloaded tools and pictures**: a server that only sends a few bytes now and then no longer holds the download forever. Past its time limit, a download must move at 32 KB/s on average at least, or it stops with a clear message.

## 2.2.0-rc931 — 27 December 2026

- **Catalog game details**: a console release without a date joins its game when it bears exactly its name and edition, as in Discover. Super Mario Galaxy's details now offer the Switch beside the Wii and the Wii U. A name shared by two different games joins nothing.
- **Steam in English**: a Steam offer without a readable price says “For purchase”, and the appearance settings use American spelling (“color”, “gray”).
- **Lighter interface**: 7.7 KB less loaded when Steam starts and 3.4 KB less when the screens open, with no change in behavior or look.

## 2.2.0-rc930 — 27 December 2026

- **Covers**: when Steam only has, for a game, a picture it makes from the game's banner (FINAL FANTASY XIII-2, LIGHTNING RETURNS), the Catalog's tile takes the game's cover from the online catalog, only if it carries the same Steam number. Otherwise Steam's picture stays. A slow or silent online catalog no longer holds up the page's other covers.
- **CB Launcher**: its line says which games it sets up by itself: Call of Duty 2, Call of Duty 4 and Modern Warfare 2 (single-player, multiplayer), Black Ops 4 (offline, online).
- **Steam in English**: the modes offered at launch (“Multiplayer”, “Offline”…), the size of a program after a stop and an install's target (“1.5 GB”), and the button names in messages (“Continue the install”) are written in English. So are the messages an earlier version had saved.

## 2.2.0-rc929 — 27 December 2026

- **Cut unpacking**: at start, GameDeck removes the hidden folders of a cut unpacking whose line has left the transfer list (cleared, or the game installed another way). This runs in the background and does not slow the opening. The folder of a line that may still resume stays, as does any folder that holds a game of the library or lies outside the games folders.

## 2.2.0-rc928 — 27 December 2026

- **Game saves**: the copies made at the end of a game only replace copies of the same kind. A copy you made, or the one kept before a restore or an uninstall, stays after ten games. The crash window and the achievements no longer wait for this copy to end.
- **Cancel**: a direct download cancelled while the host imposes a wait stays cancelled; a cancel is also heard during the wait before a new try, and stops the unpacking of a .zip or .tar at once. The hidden folders of a cut unpacking, and the folder of a one-off download that failed, no longer stay on the disk. A download you stop says “Cancelled”, never “aria2c exited 7”.
- **Direct downloads**: a full disk stops and says so, without a new try or another mirror; with a slow host, progress and pause follow the bytes received. A paused torrent no longer rewrites the transfer list at each look.
- **Play**: when Windows components are missing, “Play” answers at once, installs them, then starts the game; a second press starts nothing more. A game started by GameDeck gets the same arguments, language and library rules as from its Steam shortcut. A start that started nothing (drive unplugged, program missing) no longer counts toward “did not start the last three times”.
- **Repair, update, uninstall**: “Repair” waits until the game is closed, one repair at a time. An update downloaded while its game runs waits for the end of the game. A drive error in the middle of an uninstall is said in plain words, the game stays listed for a new try and the history records it.
- **Faster sheets and Catalog**: a sheet's French text comes sooner and a wait of GameDeck's own is no longer kept as Steam's answer; Discover's shelves no longer wait behind a probe of the server; the panel reads its preview during a sync; an “when available” alert is announced once.
- **All games**: “counter-strike 2” puts Counter-Strike 2 before Counter-Strike 2D. A tile without a size says the space Steam asks for, as an estimate (“≈ 12 GB”), read in the background.
- **Controller**: the focus comes back to the tile after the Steam Store page or the picture viewer; one press at a time on a sheet's main action; after “Install”, Downloads opens first.
- **Services**: a request sent to the debrid service or to a file host is no longer sent a second time after a time-out.

## 2.2.0-rc927 — 27 December 2026

- **Changing a game's Proton**: its CB Launcher or Plutonium association follows the new Proton. Its modes (Solo, Multiplayer…) are still offered and "Play" starts with the new Proton, with nothing to set up again. Nothing is downloaded for this.
- **Covers in "All games"**: The Legend of Zelda: Tears of the Kingdom shows its cover instead of its wide picture. FINAL FANTASY XIII-2 and LIGHTNING RETURNS take the portrait picture Steam gives them, the same as in the Steam library.

## 2.2.0-rc926 — 27 December 2026

- **Search in "All games"**: a game is also found under its later name, when one of its releases carries it ("counter-strike 2" finds Counter-Strike: Global Offensive).
- **Old console games**: the Catalogue's scene no longer gives as the year the day the pack was put online (Soulcalibur II + HD pack); as under the cover, it is the game's year or nothing.
- **A game's program**: GameDeck no longer reads nor writes a third-party launcher's file. A game whose launcher is in place stays "Installed"; only the game's own program is offered when it has moved to another folder.
- **Sturdier Catalogue**: a request to the catalogue whose id holds an unreadable character, or a number too large, gets an answer instead of an error, and the catalogue's index is no longer erased because of it.

## 2.2.0-rc925 — 26 December 2026

- **A game whose program is in another folder**: when a single copy of it is in the game's folder, the button "Use the new program" takes the place of "Repair the install". No file of the game is touched. With several copies, the choice is yours.
- **All games**: every page is full, with no gap, and no game is skipped or shown twice from one page to the next.
- **Under the covers**: a console game made ready for PC says its size too; the line is never empty any more.
- **Names and pictures**: no more author or version in parentheses, the same lettering as the rest of the page, and the original game's cover for a new take that has none of its own.
- **Preferred source**: the one you chose in Discover applies to the Catalog too.
- **A game's sheet**: a game installed by Steam is "On this console", as in Discover, and the number of versions is said only once it is known.
- **A game's page in Steam**: "About the game" stops at the end of a sentence; the "Catalog" label no longer touches the "Play" button.

## 2.2.0-rc924 — 26 December 2026

- **Cleaning up never removes an installed game any more**: when an update held a setup with a window, “Finish” removed the game's folder, saves included. Every cleanup now refuses a folder that is, or holds, a game of the library; and nothing is cleaned until the update has succeeded.
- **Updating a game added from your Steam library**: an update counts only when it reaches the file Steam launches. A package of another form (a Linux version for a Windows game, for instance) was laid beside the game and said to be done. By itself, the Catalog no longer applies it, it only offers it; when you apply it, the line says “Update laid beside the game, to choose” and the game keeps its version. A version shown by mistake no longer is.
- **Search**, in “All games” as from Home: known games first, wherever the word stands in their name. “mario” gives Super Mario Odyssey and Galaxy, “final fantasy” the series; titles nobody recognised come after, add-ons last.
- **LB and RB**: the section takes the focus at the press, its page follows.
- **What is on its way comes first**: an update being downloaded is said before “Update” and “Installed”, with its progress. A first download by Steam says “Installing”, and X goes to the game's page.
- **A game free on Steam**: X and the first cell of its page say “Get” and open its Steam page; the Catalog's copy comes next.
- **“Owned”**: only for games your Steam account really owns.
- **Under the covers**: Steam's promotion, else the size, else the year. The full price is read in the scene and on the game's page, which say it as soon as it is known.
- **Pictures**: no more logo alone on black as a backdrop; a cover from the online catalogue replaces a wide picture set in a tall frame. An old console game is no longer dated from the day it was put online.
- **A game's page in Steam**: the friends section has a single frame, without zeros when no friend has the game.
- **Catalogue update**: stopped by a game, it is taken up less than two minutes after the game ends, instead of a quarter of an hour.

## 2.2.0-rc923 — 26 December 2026

- **One answer per game, everywhere**: the line under the cover, the large button, X and the first cell of the game's page say the same thing, in the same order as Découvrir. A game you own on Steam offers “View in library” first; the Catalog comes next. An update under way comes before “Play”.
- **Prices and promotions under the covers**: Steam's price (“−60% €19.99”) when it is known, else the size, else the year. The page says that price as soon as it opens, and the order of its cells no longer depends on which source answers first: Catalog, Steam, consoles.
- **Opens on a game, whichever way you come**: from the home too, the Catalog opens on the game you left, or on the first one, instead of the menu.
- **Pages that no longer change as you look**: no more passing English on a French console; while Steam is awaited, the places of the description, the cells and the screenshots are kept.
- **Games without a picture**: the cover of the only game of that exact name in the online catalog; otherwise a page with a row of games of the same name or the same kind. B goes back to the page you came from.
- **Pictures**: no more small picture stretched into a blurred banner, no more screenshot shown twice; a logo too dark gives way to the game's name.
- **“Third-party clients”**: the same page as “All games”, with covers and two whole rows.
- **Search**: a name you type looks through the whole Catalog, without silently keeping the genre chosen before. With no result, “Clear the search” is under the focus.
- **Names**: without ® or ™, without a year said twice or a note left by a source.
- **“While a game runs”**: one place to choose what happens to downloads, installs and the catalog update, in Settings › Downloads and from the Downloads page. Choices already made do not change.
- **Catalog update**: at low priority; it stops when a game starts and is taken up again afterwards, at rest. A setting lets it go on.
- **Install**: the recommended version says its size when an equal one gives it (God of War said “Size not given”).

## 2.2.0-rc922 — 25 December 2026

- **The Selection opens on its games**: the chosen game shown large, with its logo, its reviews, what it is about, its size and its price on Steam, then a whole row of covers, titles included, and the name of the next row. ▼ brings each row to that same place. The search bar, the rotating banner and “Browse games” no longer sit above the games; moods and categories have their own page under the rows.
- **Tiles**: the cover alone, filling its frame, then one useful line (the install under way, “Update”, “Installed”, “Owned”, the size or the year) and the title on two lines. A game without a picture gets a card with its name.
- **“All games”, search, moods and categories**: the same page everywhere. One line with the search, “Filters”, “Sort” and the page number, then two whole rows. LT and RT turn the pages; so do ▼ and ▲ at the edge, in the same column. Filters and sort open in Steam's own menus. Sort by title or by year.
- **A game's page**: the picture, the essentials, the ways to get it with their size or their price, the reviews and four screenshots as it opens, as in Découvrir. “About the game” shows the text of the Steam page, no longer only its opening line.
- **Controller buttons**: A always opens the game's page; X plays, installs or shows the download, as the large button says; Y searches; ≡ opens the store options.
- **Downloads**: every button is as wide as its words, none is cut any more. One line per game (“18.9 of 45 GB · 42% · done around 3:20 PM”), with its bar, running or paused; Y pauses or resumes. “Cancel” is now “Stop”.
- **Sizes**: counted the way Steam counts them, so the same figure shows on the tile, the game's page, the install window and the downloads.
- **Recommended version**: a collection of several games is no longer offered first for one of them (“God of War Collection” came before the versions of God of War). It stays under “Other versions”.
- **Memory**: the catalog is updated in a program of its own, which gives all its memory back when it ends; the service no longer reads the whole catalog.
- The first time it opens after the update, “All games” prepares its list: the page may stay empty for a few seconds, once.

## 2.2.0-rc921 — 25 December 2026

- **Console versions**: a “®” or “™” in the name Steam gives no longer makes them disappear from the page (Black Ops 6: PS5 and PS4). Searches on PCGamingWiki and SteamGridDB no longer send these marks either. Several versions for the same console take one line (“2 versions”).
- **Game already on the console**: a library shortcut that bears the name Steam gives counts too; the page and the tile then say “Installed” and “Play”, as in Découvrir (HITMAN World of Assassination).
- **Uncertain year, no year**: an entry whose versions name two different games no longer says any. Two games of the same name on a page say theirs when it is certain (“Resident Evil 2 (2019)” beside “Resident Evil 2 (1998)”).
- **Same names as in Découvrir**: the game's name, without the version or what the archive adds (“Metro Redux”, “RESIDENT EVIL 1”).
- **“All games”**: the search also reads the name several versions of a game give (“metro 2033” finds METRO 2033 Redux). An add-on says so on its tile and comes after the games found.
- **A single page**: “Previous” and “Next” are no longer shown when there is nothing to turn.
- **Pictures kept on disk**: while some are left to remove, a pass every ten minutes instead of every hour. Nothing else changes: 400 at most per pass, never those of a game installed or in Steam, never during a game or a transfer.

## 2.2.0-rc920 — 25 December 2026

- **One game, one tile**: two Catalog entries that are the same game are shown once in a search, on a page of “All games”, in the shelves and in the shared store (The Witcher 3 and its Remastered edition, two “Grand Theft Auto” from 1997). On its page, “Catalog · 5 other versions” opens those of the other entry. An older game and its remake each keep their own tile, and so do two games that might not be the same.
- **Same name, same year everywhere**: the name Steam gives the game and the year it first came out, never the year Steam began to sell it (“Resident Evil 2 (1998)”, “Resident Evil 4 (2005)”). The page of a game sold again later gives both (Ninja Gaiden Sigma: released in 2007, on Steam since 10 June 2021).
- **Steam game found**: an entry known only to IGDB joins the game Steam sells under that name, when the year is the same or when it is sold again in a collection (Ninja Gaiden Sigma). One wrong title among the versions no longer loses the number (Metro 2033 Redux).
- **HITMAN 3**: “HITMAN World of Assassination”, with its logo, its price and its console versions, wherever you open it from.
- **Console versions**: looked for under every name of the game; a later release counts too (Resident Evil 4 on PS3 and Xbox 360).
- **Dark logos**: a dark logo of a single colour is drawn light instead of giving way to the title (Mini Metro).
- **Genres**: one word per genre (“RPG”).
- **Bottom of the Selection**: the number of games is under the name of the category; the “Refresh the page” button fits on one line.

## 2.2.0-rc919 — 25 December 2026

- **“Choose the game on Steam…”**: in the Community tab of a game linked to no Steam game, and in its advanced options. A list of eight games at most, with their picture and name, and “Search another name…”. Nothing is linked without a confirmation that names both games; when the chosen game already is another entry of the Catalog, it says the two become one and opens on “Cancel”. An uncertain automatic match opens this list, and a Steam number typed by hand goes through the same question.
- **Two entries joined**: the installed game keeps its Steam shortcut, its play time and the date it was last played. They were lost when it joined an entry that was not installed.
- **“Last played”** in the Activity tab: the day and the length (“Yesterday · 1 h 12 min”), the new achievements and the screenshots of that session. The length is kept from this version on.
- **PC compatibility**: Steam's verdict for the Steam Deck (“Verified on Steam Deck”), beside the ProtonDB rating.
- **Packs and collections**: they show their own pictures, no longer those of the one game whose Steam number they carry (Ninja Gaiden: Master Collection, HITMAN 3). A collection Steam sells under that exact name has its Steam facts back.
- **Companies**: each one once, without a leftover legal form; a publisher named among the developers beside the studio is no longer called a developer. Same rule in the game's page and in the shared store.
- **Age**: only the rating of the console's country.
- **Pictures**: a recent game (Call of Duty: Black Ops 6) has its large, sharp picture; a tile no longer keeps the cover of the Steam number the game had before.
- **Titles**: “(GTA)” is no longer repeated after “Grand Theft Auto”; “Back to the Selection” fits on one line.
- **Waiting transfer**: the line says “Waiting for the network” or “Downloader stopped”, and that it goes on by itself; no more speed, sources or minutes without progress at that moment. A download taken up again after the console was turned off no longer stays “waiting”.
- **Search in “All games”**: “call of duty black ops” finds “Call of Duty: Black Ops” and “baldurs gate” finds “Baldur's Gate”; the colon and the apostrophe had to be typed. The typed text stays light on the dark field instead of turning black.
- **LB and RB**: a grid no longer makes the page be laid out twice.

## 2.2.0-rc918 — December 25, 2026

- **A direct download keeps what it received**: after a cut, it goes on from the next link when both give the same file (same length, same last mebibyte); otherwise it starts again. Only new bytes count towards the limit on attempts, and the line says where the file resumes.
- **A night without network**: the download waits (“Waiting for the network · 40 GB kept”) and starts again by itself, instead of ending on an error. After 24 hours without network, it stops as before.
- **Memory**: a game the catalog does not know no longer makes it read the whole catalog again. The service keeps about 250 MB instead of 1 GB and more, and the game's page no longer waits.
- **LB and RB**: the rubrics and the search stay in place, only the page changes; the Selection comes back at once, without asking again for what it has just received.
- **Start**: the compact catalog reaches Steam by pages, three times lighter; a change sends only the games concerned.
- **At rest**: an identical answer no longer draws anything again, and background checks go down to one read a minute while a game runs.
- **Sleep**: a transfer that has received nothing for five minutes no longer keeps the console awake.
- **Steam's numbers, prices and dates**: asked only for the tiles close to the screen, and kept for twelve hours; the pages you open keep their share of the questions Steam accepts.
- **“Manage with the Catalog”** really completes the page in the background; it only adds missing pictures, never in place of the shortcut's own.
- **Shortcuts**: the one of a game to install is removed only when the game is really owned or lent on Steam, no longer just because Steam knows the game.
- **Standalone client**: when its page is left during the installation, its shortcut is still created and a notification says it is done.
- **Search**: the game of that exact name in the local catalog completes an online search that no longer lists it (Resident Evil 4 from 2005); “Σ” and “Sigma” are the same word; “IO Interactive A” is no longer a company name.
- **Catalog pictures**: the folder is limited to 2 GB. From the next day on, and slowly, the pictures of games neither installed nor in Steam and unused for a month are removed; they are downloaded again on demand.
- **qBittorrent stopped**: the speed goes to zero and the line says so, instead of keeping the last speed.
- **Speed limit while playing**: it also applies to a file already coming through aria2.

## 2.2.0-rc917 — December 24, 2026

- **One Steam game per game**: the sheet, the tiles, the carousel and the merged store tie a game to the same Steam game. A pack or a collection (“HITMAN 3: The Disruptor Pack / HITMAN World of Assassination”, “Ninja Gaiden: Master Collection”) is tied to none; a number Steam has since given to another game is replaced by the one the Steam Store sells today (Call of Duty: Black Ops 6), and the sheet keeps nothing of the old one.
- **Steam Store**: the line appears only for a game Steam sells (with its price) or the library holds, never empty.
- **Tiles and carousel**: the genres are the sheet’s (the Steam Store’s for a game on Steam) and the title follows the name Steam gives the game.
- **Description**: the same Steam text as Discover (Metro 2033: its page’s text when Steam has no short description).
- **Game modes outside Steam**: one table, shared with NovaHome (“Single-player · Co-op”).
- **Damaged titles**: a title whose letters were lost (“Ninja Gaiden ?”) no longer appears; a build number is no longer shown as a version.
- **Installed**: the tile of a game present through a library shortcut carries the “Installed” pill, as its sheet does.
- **Back to the Selection**: the lower rows come back a few at a time, without a long task.

## 2.2.0-rc916 — December 24, 2026

- **A game already on the console**: a game installed by Steam or in the library through a shortcut says “Play” on the Catalog's details, as in Découvrir (“On this console · Installed by Steam”, “Library · Installed”); a game owned on Steam and not installed offers “Install with Steam”; “Install from the Catalog” is no longer offered for a game the console already has.
- **The same texts as Découvrir**: the description, the date, the genres, the modes, the controller, the languages (with subtitles) and the qualities line follow one module shared with NovaHome. Resident Evil 4 (2005) says “2005” and “On Steam: since February 28, 2014” on both sides; sentences shouted in capitals are left out, names get their casing back, quotation marks follow the language.
- **Pictures**: tiles, the carousel and details only show the game's own pictures (IGDB, SteamGridDB, Steam), never a download site's banner.
- **Logos**: at Découvrir's size, the visible part of the logo, up to 96 px high for a compact logo.
- **Technical details**: one date on the page, no more “Origin not given” nor “Installed version” for a game that is not installed.
- **Titles**: a title cut short by its source is closed; a title written in another alphabet stays out of the shared store; a pack or a collection is no longer taken for a single Steam game.
- **Back to the Selection**: B from a game's details no longer re-reads the layout of every row.
- **Friends who own this game**: a section of the page, drawn like the others.
- **English**: English quotation marks in English texts.

## 2.2.0-rc915 — 24 December 2026

- **The same facts everywhere**: a game says the same things on the Catalog's details page and in Discover. “Critics” is the Steam Store's Metacritic score when Steam gives one, else IGDB's critics, never both; “Player reviews” takes Steam's label (“Very positive, 93% of 612,345”); genres are the Steam Store's in Steam's language; each company is named once, without its legal form (“Developer and publisher: FromSoftware” when it is the same); the date is the one Steam gives (“February 25, 2022”).
- **Description**: Steam's short description, without its slogan in capitals or its headings; a text badly written by a source, or a download site's blurb, is never shown.
- **Steam Store**: the line says how the game runs (“Windows · Proton”), the sale and when it ends, then the price, with one action (“View in the Steam Store”, “Install with Steam” for a game already owned).
- **Console versions**: when ROMDeck has the same game on a console, the details page offers it under “On console”.
- **One details page**: the same page and buttons whether it opens from the Selection or from “All games”; the main button says “Install from the Catalog”, as Discover does; “Similar games” is everywhere.
- **Technical details**: a table like “About the game”; the version's site is named there only; “Refresh the information” is a line of the page.
- **Back**: B from a details page gives the focus straight back to the tile, without going through the left menu.
- **Pictures**: a tile of the merged store uses the game's own pictures only (IGDB, SteamGridDB, Steam).

## 2.2.0-rc914 — 24 December 2026

- **A game's details, as in Découvrir**: the game in a scene across the whole width, under a veil (its logo or its title, “Catalog · Installed”, its genres, its year, its publisher), one main button (“Play” or “Install”), then “Other sources” with the Steam Store's price and its sale, “For this game” (its page in the library, similar games, a version set aside, favourites), “About the game” and “Screenshots”.
- **About the game**: the description in a readable column beside the table of facts, in Steam's language or not at all (no more English text on a French console), never in capitals (“DEVENEZ 007” becomes “Devenez 007”), without a title line or a web address. The table says the same things as Découvrir, with the same words and dates: release (“March 24, 2023”), studio, genres, critics, game modes, controller, age rating, languages.
- **Screenshots**: one stop for the row; A enlarges them, ◀ ▶ go from one to the next. Only pictures of the game itself (IGDB, SteamGridDB, Steam) are shown, never a download site's.
- **Technical details**: no more size shown as a version (“From 16.8 GB”) nor a note in brackets (“V 447 [43.0.-1.0]”); the source is named as players know it.
- **Install**: a “Linux” release of a game Steam only sells for Windows is said “Windows · Wine included” (the Windows game delivered with its own Wine), never as a Linux port.
- **Achievements**: GameDeck follows the console's quiet hours as they are set, its rest and “Do not disturb”; at such a moment an achievement is said without a sound, and never through Steam's own notification (which rings at any hour) when Achievement Customizer is installed.
- **Catalog search**: ▲ from the search field no longer leads to Steam's own search.
- **Full-screen settings**: settings with a few values have the console's list; the text entry and pairing windows have the console's buttons.

## 2.2.0-rc913 — 24 December 2026

- **A game's details**: the Catalogue's sheet has the same layout as Découvrir's — the game in a scene, its main action, then “Other sources” (its Steam Store page), “About the game”, “Screenshots” and the technical details on request, in one column. LB and RB no longer leave it; B closes it, Y opens the Steam Store page.
- **True data**: a version is shown only when it is one. “Version From 16.8 GB” becomes “Installed on December 3, 2026”, a dated build is read by its date and an overlong version is shortened. A release counts as Linux only when its files say so, and a game already in the Steam library says “In your library”.
- **One vocabulary**: “details” for the store, “game page” for the library, “Steam Store page” for Steam's own. The torrent downloader, the source modules and adding to Steam are named in plain words; the technical names stay in the technical details.
- **Install**: the Hypervisor edition installs in a single press, its conditions written above the button.
- **Buttons**: the launch, file host and early-stop windows wear the console's buttons. The Settings have their own full-screen page, opened from the panel.
- **Achievements**: no sound from GameDeck during the quiet hours (11 pm – 8 am) or during a trial.
- **Selection**: ◀ ▶ on the featured game's “View” button move the focus instead of changing the game.
- **Look**: the logo takes the Waypoints palette's colours; the console's shared kit moves to 4.1.0.

## 2.2.0-rc912 — 24 December 2026

- **Icons**: when Steam answers for a game with another game's entry without its icon (Call of Duty: Modern Warfare 3 and its multiplayer), the icon is asked from that game. The pictures' pass runs once more after this update, for the icons it had not found.

## 2.2.0-rc911 — 23 December 2026

- **Automatic updates: always a copy to go back to**: an automatic update applied later by its installer (an Inno Setup installer run aside, an installer shown on screen) kept the version it replaced only when it was applied at once; it now keeps its copy in every case, even after GameDeck restarts during the installer. An update you apply yourself still follows the setting.
- **An adopted game keeps its tile**: when the Catalog is added to Steam, a game whose shortcut you adopted (its Proton settings, its prefix and its pictures) keeps it, even hidden; no second tile is created for it any more.
- **Icons**: a game whose icon Steam files under another number (Call of Duty: Modern Warfare 3) gets its own; a picture or an icon that could not be set is asked for again an hour later, no longer a week later.
- **Shared store**: the size given for a Catalog game is its whole versions', without its updates nor a tiny entry (Baldur's Gate 3: 80 to 160 GB, no longer “from 202 MB”).

## 2.2.0-rc910 — 23 December 2026

- **In the shared store, only the game**: the screenshots given for a Catalog game are IGDB's, SteamGridDB's or Steam's, never a download site's banners (Undertale showed four “Pre-Installed”, “Reviews”… pictures). The summary is never a release's notes (“… Gold Edition Notes: - Items contained…”) nor, for an English reader, a text in another script.
- **A game already here through a shortcut**: a game Steam's library already starts through a shortcut (installed by hand or by another launcher) reads “Installed · Library shortcut” in the shared store, and “Play” starts that shortcut; “Install from the Catalog” is no longer offered a second time. A console game's shortcut (an emulator, Consoles) or one of GameDeck's launchers does not count.
- **A quick press is no longer lost**: an A pressed on “Install” while the page still links the game (“Linking to the catalog…”) opens the install question as soon as the game is known.
- **On a game's Steam page**, “Another edition · Catalog” says “Looking for versions…” instead of “Downloading…” while nothing downloads, and the question opens without waiting more than 3 s for Steam's information.
- **Appearance** (shared kit 4.0.1): on a hue's line, ◀ ▶ and Y only preview it; A saves it, B gives back the one before. In the Quick Access menu, ▼ then ▶ no longer changes the whole console's hue by accident.

## 2.2.0-rc909 — 23 December 2026

- **The console's buttons, with or without a theme**: full screen, Steam's grey square buttons give way to those of the console's other applications, as in Discover — an outline at rest, the hue's fill and a slight growth under the focus, the main button filled (“Play”, “Install”), a transfer's “Cancel” and the confirmation of a removal in red. This holds for every rubric of the Catalog, a game's page, All games, third-party clients, servers, “From a file…” and GameDeck's dialogs (the question before a removal, pictures, news); the install window and the launch's dialogs keep Steam's for now. In the Quick Access menu the buttons stay Steam's; inside Steam's own game page, GameDeck's panels keep that page's buttons.
- **Shared widths**: the Selection takes the whole width, All games and third-party clients a gallery's, Downloads and its transfers a settings page's, as in the console's other applications.

## 2.2.0-rc908 — 23 December 2026

- **A look of your choice** (**Settings › Appearance**, one more page): the section shared by the console's applications. The setting follows the console's (“Follow the console”) or stays GameDeck's own. Six palettes: Waypoints by default, Lamplight, Chalk, Slate, Mint 2026 and Custom; the preview shows as soon as the focus reaches a card, A chooses, B gives back what was there. The hue of each place (with the D-pad), the ink of the background, the text size, reduced motion and the density are set there too. The page is there even when GameDeck is installed alone.
- **Rigel blue by default**: GameDeck belongs to the “stores” place. Its screens, its panel and its install window take that place's hue in the chosen palette, with or without a theme, instead of the former mint green. The mint stays available (Mint 2026).
- **No colour written in GameDeck any more**: everything goes through the console's colours. No more coloured glow under the main button nor gradient under the focus, and colours are no longer derived from Steam's buttons.
- **The drawn cards** of standalone clients (OpenRA, Odamex…) are drawn again once, in amber on the graphite ink, without a glow.

## 2.2.0-rc907 — 23 December 2026

- **Before a Windows game is installed**, the window says the planned Proton, the game's known anti-cheat and how it fares on Linux (AreWeAntiCheatYet's public list), and its ProtonDB rating, each only when known. The list is read at most once a week and the rating kept 30 days: nothing is asked at each press.
- **One recent GE-Proton advised**: a game left on an older GE-Proton, on a tool no longer installed or on an unknown tool is offered the newest GE-Proton installed: “Manage › Game’s Proton…” on its page, or Compatibility in its options. The change is made game by game, after a confirmation, and the same place goes back to the former tool. Nothing changes for every game at once, no tool is removed, and a game whose fix needs a Proton 10 keeps its own.
- **Safer automatic game updates**: an update applied by itself keeps the version it replaces for 14 days (“Manage › Restore the previous version”). On the game's drive the files are moved, not copied: the copy takes no more room than the old version did. When the copy does not fit, the update is not applied and waits for your go-ahead. The setting stays off by default.
- **An update is said**: its end, done or failed, is written in the history (versions, automatic or not, copy kept, or “the game stays at version …”), and the Downloads line says “Automatic update complete · previous version kept” or “Update not applied: the game stays at version …”. No extra notification.

## 2.2.0-rc906 — 23 December 2026

- **One game, one sheet in a shared store**: when another plugin brings together the games of several sources (open contract `nova.stores`), each Catalog game tells what lets it be recognised elsewhere: its IGDB id, its year, and a title that keeps what makes it another product (“Resident Evil 2 (2019)”, “Remake”, “+ HD Project”). A row named after an edition its game does not have (“… The Complete Edition”) never lends the game's Steam number.
- **“Install from the Catalog” in that store** opens the game's install window at once: version, drive, confirmation. B there goes back to the store, on the same line; so does an install started, and the line follows its progress. Nothing is installed without that window.
- **“Play” in that store** starts the game as “Play” on its page does: through its Steam shortcut, otherwise through GameDeck.
- **A complete page**: the store gets the Catalog's information, read on the console without any network call: release date, studios, genres, game modes, size (from the smallest to the largest version) and number of versions, installed version, critics' rating, logo and screenshots. A game being installed shows its progress and opens its row in Downloads.
- **An install waiting for room no longer holds the next ones**: a game ready after it installs if it fits on the drive, then the waiting one is tried again.

## 2.2.0-rc905 — 23 December 2026

- **Game pictures in the Steam library**: a big picture that was a stretched cover (300 × 450), a picture too small or the blurred blue background of a store page now counts as missing, and a repair pass replaces it. Steam's official pictures come first when the Steam game is sure; otherwise an artwork, never a screenshot of the game; failing that, the whole cover set on its own blur, in the big picture's band. A 16:9 picture or a 3:4 box already in place only gives way to Steam's official one.
- **Logos and icons**: Steam's official logo where one is missing, and the game's Steam icon on GameDeck's shortcuts that had none.
- **Unreal Tournament and UT2004 (OldUnreal)** wear their Steam game's official pictures instead of a card with their title only; what Steam lacks keeps the console's card.
- **After an install**, pictures put off while you were browsing are set again a minute later, when idle (SuperTux had no big picture).
- **A composed picture shows its blur**: a cover set in a frame sat on plain black, the veil's colour not being read; the picture's blur now shows around it.
- The pass only touches GameDeck's shortcuts (Catalog and third-party clients), never another plugin's nor yours, and a picture you chose stays.

## 2.2.0-rc904 — 23 December 2026

- **Install window**: B steps back one notch. An open fold (“Other versions and methods”, “Technical details”) folds first, with the focus on its title; then B goes back to the list of versions if you had opened it; only then does it close the window. The main button's legend says what A does (“A Install”), the game's title is written once, and the drive is called “Internal storage”.
- **After “Quit”**, a game started from its Catalog page brings you back to that page, not to the Steam page of its shortcut.
- **“<game> is installed”**: from the search, ▼ goes through this moment before the page.
- **Steam page of a game you own**: Steam's “Install” is the button to choose, and the page says so; the Catalog's offer steps aside (“Another edition · Catalog”).
- **One question, one dialog**: removing a third-party client, deleting one of its spaces, restoring a game's previous version or uninstalling it go through a confirmation dialog, instead of “Press again to confirm”.
- **Everyday words**: the “Community clients” section becomes “Third-party clients” and fits on one line; “Picked from the Catalog”; no more hook, Decky, Wine, Ludusavi, launcher, provider, rollback, torrent, ETA or workers on the everyday screens (they stay in the technical details).
- **Readable from the couch**: no text under 16 px full screen, the Catalog's pills included, and no word broken between two letters; colours follow the console's tokens (one palette, dark).
- **Aligned**: on a game's Steam page the Catalog's panel takes Steam's margin instead of touching the edge; in the Quick Access menu a screen's title lines up with its sections; “From a file” says “an archive or a setup program” rather than extensions.

## 2.2.0-rc903 — 23 December 2026

- **An install that lacks room waits instead of failing**: the Downloads line says “Waiting for room on the drive” and how much is missing. The downloaded archive is kept, and the install starts again by itself as soon as the room comes back: after a game is uninstalled, or at the next pass of the watch. “Retry” starts it right away, from the controller.
- **An installer is no longer stopped for being long** (a heavily compressed version, for instance): only an installer that has neither computed nor written anything for twenty minutes is stopped. The folder it had started is then removed, the archive is kept, and the message says plainly what happened and what to do.
- **No more editions without a file to download**: a link that needs an account on the source's site (archives kept for members) is no longer offered nor tried, even among the hosts of a way resolved at the click; when no other way is left, the edition is set aside for seven days instead of showing in the version list.
- **An A pressed right on arriving on a game's page** is no longer lost: only the press that opened the page, still held, is ignored; a new press acts at once.
- **Place names**: “Open the Catalog full screen”; “Multiplayer” instead of “Play together”.
- **The demo game is no longer shipped**: the “GameDeck Demo” source only served the tests.

## 2.2.0-rc902 — 23 December 2026

- **The Catalog's rail is the console's own**: the rubric whose line keeps the focus opens by itself, ▶ only enters the open rubric (on another line it opens it and the focus stays on the line), B from the content comes back to the rubric's line, and ◀ from the content lands on the open rubric instead of the nearest one.
- **Full-screen Settings**: the same rail, the same moves; B in a page comes back to its line.
- **Switches**: a setting that turns on or off shows the console's switch; its state is no longer written in words beside its name, and A's legend says “Turn on” or “Turn off”.
- **A game's compatibility** changes through a confirmation window instead of “Press twice”.
- **Quick Access menu**: one back arrow at the top, Decky's; GameDeck's pages show their title only.
- **“<game> is installed”**: when an install ends while you wait on the game's page, the page gives way to that moment and “Play” takes the focus; if you are elsewhere, the focus stays where you are.

## 2.2.0-rc901 — 23 December 2026

- **Automatic updates that really run**: once a day, while the console is idle (no game or transfer running, within the chosen hours), the Catalog is checked and newer versions of installed games are downloaded and applied. The setting shows when it was last checked. An update you set aside is still not offered.
- **An edition its source no longer publishes** is no longer started: GameDeck takes the newest one from the same source when you had not picked a precise edition, otherwise it says so and offers to choose another version.
- **One game per Steam game**: the official Linux build and the Windows releases of the same game are on the same page. The install window says what the game runs on (“Linux” or “Windows · Proton”), and the game's own Linux build, offered as a direct download, comes first (a “Linux” version remade by a third party keeps its place by date).
- **A version listed once** when two Catalog sources lead to the same release.
- **Unreal games started by a small bootstrap** (`<Name>.exe` at the top, the real program in `<Project>/Binaries/Win64/`): the bootstrap is chosen automatically, even when the two names differ.
- **The Catalog panel on a Steam game page** sits inside the page, under “Install”, “Update” or “Resume”, and no longer above the top bar; ▼ from “Install” enters it instead of jumping to the tabs, and the panel comes up above the button legend.
- **“<game> is installed · Play”** also shows outside Downloads, its legend says “Later”, and “Later” hands control back to the page; an A pressed right as a page opens is no longer lost without an answer.
- **Place names**: “Steam Store” for Steam's store, “Catalog” for GameDeck's, “Images” for the screenshots tab of a game page.

## 2.2.0-rc900 — 23 December 2026

- **Diagnostic report**: its header simply says what GameDeck is and where to start reading; it no longer points to files that are not in the package.
- **Code comments**: read again one by one where the previous clean-up left a broken sentence, a date, an audit label or a pointer to an unpublished document; they explain what the code does and why.
- **Licence notices**: the exact versions of `@decky/api` (1.2.0) and `react-icons` (5.7.0), and a pointer to the right section of the README.

## 2.2.0-rc899 — 23 December 2026

- **One page per game**, from Selection, search and Discover: it opens with the focus on “Install”, or on “Play” for an installed game, however long it takes to load; A's legend says “Play”.
- **The Selection carousel stops while the focus is on it**, and its button says “View <game>”.
- **End of a download**: “<game> is installed · Play” shows in Downloads, with the focus on “Play”.
- **An empty Downloads page** simply says “No download in progress”; coming back to it from the dock opens the Catalog's main section.
- **The Catalog's collections follow Steam's language**: they are renamed where they are, with their games and their place in the tabs, instead of being created a second time.
- **A version set aside stays aside** after a full synchronisation of the Catalog, and a version that carries other names after “/” (a build number, a date) is no longer taken for a new one.
- **The console certification screen** is no longer in the settings.
- **Code comments** explain the code, without version labels or trial dates.

## 2.2.0-rc898 — 22 December 2026

- **A new logo**: a grid of covers, the focused one in mint. It also ships with the plugin's package.
- **A rewritten presentation page**, in French and in English: features, compatibility, installation, getting started, writing a source, settings, privacy, troubleshooting and building from source.
- **A changelog written for users**, in French and in English.
- **The repository now holds the plugin only**: its code, what builds it, its documentation, its licences, its logo and its screenshots.
- **The diagnostic report is named `RAPPORT_DIAGNOSTIC.md`** in the archive exported by **Settings › Advanced › Diagnostics**.
- **Cleaner code**: comments rewritten as technical explanations, dead code removed.

## 2.2.0-rc897 — 22 December 2026

- **An update you set aside is offered nowhere any more**: cancelling an update's transfer removes it at once from the “Update” badge, the “Catalog · updates” collection, the Quick Access counter and automatic updates, until the source publishes a newer version; the game's page can offer it again.
- **Titles written with a letter of another alphabet are recognised**: a shortcut named with a Cyrillic or Greek letter that looks like a Latin one (“Split Fictiоn”) finds its game in the Catalog again.
- **The Catalog opens on the section on screen**, with the focus on its line; coming back from “Previous” · “Next”, the focus returns to the column it came from.
- **A's legend says what A does** on a game's page: “Play”, “Open”, “Install”…
- **“Play” answers in plain words**, in French or in English, when the game is not installed, cannot be found or refuses to start.

## 2.2.0-rc896 — 22 December 2026

- **Installs on an SD card or a USB disk are throttled during a game too.**
- **A game's category is chosen from a list** in the Quick Access menu, with the current category ticked.

## 2.2.0-rc895 — 21 December 2026

- **A real game page** in “All games”: large picture, title, state, “Play” or “Install” first, then the other actions and the details.
- **B in the Catalog** goes back to the section bar, then leaves the Catalog.
- **An install no longer gets in the way of the running game**: during a game, every install is held to a bounded disk throughput and priority.
- **The shortcuts of games to install** stay in Steam's hidden games until they are installed.

## 2.2.0-rc894 — 20 December 2026

- **The shortcuts of games to install** are put in Steam's hidden games from the first start.

## 2.2.0-rc893 — 20 December 2026

- **Compatible with the new Steam client and Decky 4.**
- **One place for all games**: the Catalog's “All games” section shows installed games first; the filters are folded behind “Filters”.
- **Adult content left out of the Catalog** by default, based on Steam's and IGDB's data; a filter shows it.
- **Steam's add-ons** are recognised as such.
- **The shortcuts of games to install** are put in Steam's hidden games and shown again once the game is installed.
- **Titles keep their signs** (“N++”, “Pac-Man Museum+”).
- **Installing**: a self-extracting `.run` archive is unpacked without running its script; a script that would install system packages is never run.

## 2.2.0-rc892 — 20 December 2026

- **All the Catalog's games sorted**: installed games first; a title that is only an error message left by a source goes last; punctuation at the start of a title no longer decides its place.
- **The Quick Access menu** looks the same with or without a theme.
- **French typography**: non-breaking spaces before “:”, “;”, “!”, “?” and inside “”.

## 2.2.0-rc891 — 20 December 2026

- **A search answers at once**, without waiting for the details requested in the background.
- **Switches say “On” / “Off”** (“Activé” / “Désactivé” in French).
- **The files the service writes** belong to your account, no longer to root.
- **More accurate search**: the rarest word of a search is required; add-ons are recognised from the game's data.

## 2.2.0-rc890 — 20 December 2026

- **Search**: a typo never changes a number any more (“persona 4” no longer gives Persona 3 or 5); a one-word search is faster and uses less memory.

## 2.2.0-rc889 — 20 December 2026

- **A search in a fraction of a second**, even on a catalog of more than 30,000 games.
- **Every searched word counts**: a title that only holds some of them is no longer an answer; a typo is still found.
- **Add-ons and editions** recognised from their data.
- **Plain words** instead of technical terms in the settings and the diagnostics.

## 2.2.0-rc888 — 20 December 2026

- **The online catalog's console games** are filed under their console.
- **A multi-word search counts the words** and puts first the title that holds them all, in the order typed.
- **The game's name** is shown, never the name of one of its versions.
- **Plain words** in the install window and the settings, in French and in English.

## 2.2.0-rc887 — 20 December 2026

- **A clearer “Selection”**: each part of the page has its title and its state.
- **Plain words** in the install window and the Catalog.
- **One colour palette** for the whole interface.
- **The end of a game announces its achievements with a single sound.**
- **Search**: a short word counts as a whole word (“halo” puts Halo Infinite before Dahalo).
- **An install that runs short of memory** is stopped cleanly rather than pushed into swap.

## Earlier versions

The earlier 2.2.0 versions built most of GameDeck: the full-screen Catalog and its sections, one-press installs, direct, torrent and multi-part downloads, Windows installers in their own unit, game updates with rollback, community and standalone clients, integration with Steam's library and Downloads page, the debrid service, game saves, the interface in French and in English, and the plugin's signed updates. Their packages are still available on the [releases](https://github.com/GaetRekt/GameDeck/releases) page.
