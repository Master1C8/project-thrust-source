# T.H.R.U.S.T. Windows installer

The combined ZIP contains one **THRUST Localization.exe** for both Private
0.8.3d and Steam Demo 0.8.1 (Steam build 26630951). Extract the ZIP, select a
language and click **Install localization**. When more than one installation
is detected, click **Game folder** and select the exact game directory. After
installation **Launch game** uses that same directory.

The launcher dispatches to the corresponding existing transactional worker.
Each edition retains its 30 LangPacks, file checks, profile settings, backups
and receipts. Both game launchers have the same SHA-256, so edition selection
uses the filename and matching data directory. The selected worker validates
the game files before modifying them. **Launch game** checks the executable,
the five shared installed files and the selected installed LangPack. It can
restore the selected language in the profile without rewriting the installation
receipt. **Install localization** verifies the full payload and all installed
destinations before committing any changes.

To ship the faster launch check with the exact previously built runtime and
LangPacks, replace the workers in the pinned combined archive:

```sh
python3 -B installer/build_both_editions.py --update-workers \
  dist/complex-interface-repair/artifacts/THRUST-Windows-Installer-0.8.3d-ui-fixes.zip \
  dist/THRUST-Windows-Installer-0.8.3d-fast-launch.zip
```

Build the combined package locally from the two exact, previously verified
installer ZIPs:

```sh
python3 -B installer/build_both_editions.py \
  dist/THRUST-Windows-Installer-0.8.3d-r2.zip \
  dist/THRUST-Steam-Demo-26630951-Windows-Installer-r3.zip \
  dist/THRUST-Windows-Installer-Private-and-Steam-Demo-r2.zip \
  --unity-managed dist/steam-demo-26630951/stock/Managed
```

The recipe compiles a single Windows launcher and verifies both source archives.
It rebuilds the script layout DLL for each edition and adds the checked interface
hooks to the game assemblies. It applies the Arabic UI correction to both
editions and imports the approved Russian, Hindi and Thai menu labels from the
Steam Demo packs into Private. The cluster-table additions reuse glyphs already
shipped in the fonts. Both editions bundle the current shared installer worker.
Font assets, remaining runtime dependencies and all unaffected LangPacks retain
their source bytes.
Pause buttons and clock options in Russian, Hindi and Thai fit the translated
caption to the available width.

Contact captions use the authored anchor when aligning a right-to-left line
against the text box would place it beyond the scroll viewport. Arabic, Persian
and Hebrew still use the normal glyph reordering. A regression check should exercise
the real phone contact prefab under its viewport mask: the Arabic glyphs can be
in the generated mesh and still be clipped on screen.
An isolated Windows Unity run with the bundled Steam Demo runtime checked
five caption rows each in Arabic, Persian, Hebrew and Russian. All 20 meshes
contained visible glyphs inside the original 395-unit viewport after layout.
The probe used the original contact prefab and tested the rendering path.

Arabic, Persian, Hebrew, Russian and Thai contact cards use separate columns
for labels and values. Their biographies and notes share a scrollable region
below the fixed name and statistics. The card uses the locale's reading direction
and restores the stock layout for other languages.
The contact-card regression opens the same profile in Russian or Thai, then
Arabic, then Hindi. Check that each statistic stays beside its own label after
the direction changes and that Hindi returns to the stock layout.
The history title is positioned within the visible canvas. The empty save
slot draws one centered localized caption over a neutral thumbnail. The
Arabic settings patch reuses the reviewed Steam Demo menu wording and replaces
ambiguous feet/inches punctuation with Arabic unit names while preserving all
three format arguments.

[The Windows dispatch test](tests/verify-both-editions.ps1) runs in a disposable
extraction with recording workers. It exercises automatic and explicit
selection, exact executable checks, ambiguity and the install/launch handoff.
The native Windows launcher also reached the Steam Demo recording worker
through both its Install localization and Launch game buttons.
Full-game acceptance for the combined ZIP is separate from the earlier
tests of its standalone payloads.

The [fast launch regression](tests/verify-fast-launch.ps1) exercises the
packaged workers with disposable profiles and a recorded launch handoff. It
checks seven file hashes on a normal launch, the full installation receipt,
profile repair and rejection of altered executable or active game files.

## Standalone Private 0.8.3d installer

Extract the entire ZIP and open **THRUST Localization.exe**. Select one of the
30 languages and click **Install localization**. If the game is in another
folder, use **Game folder** to select its extracted Windows Private 0.8.3d
directory. Click **Launch game** when installation finishes. The installer adds
all 30 native LangPacks and saves the selection as the game's
`persistent.json` `lastLanguagePack` value. The game reads that setting on
startup and can change it later through the native language menu.

The frontend adapts the Win32 launcher from
[The Murder of Sonic the Hedgehog localization](https://github.com/Master1C8/the-murder-of-sonic-the-hedgehog-localization/tree/d9213cfbc4b650f73be80e46c54a340f26fd941a/Windows).
The language picker, folder control, install worker and post-install launch
action follow that installer. This adapter uses the private Windows game's
executable fingerprint, its native LangPack folder and its startup setting.
Installation verifies the payload and actual game files, keeps original-file
backups and rolls back a partial update. Backups and the install receipt are
under `%LOCALAPPDATA%\VN Revival\Project THRUST\083d` in a directory specific
to the selected game path.

## Build

From the project root on Apple Silicon macOS, use Python 3.9 or later and
MinGW-w64 x64 GCC and windres. The defaults use the existing pack and renderer
outputs described in [the 0.8.3d rebuild guide](../tasks/private-0.8.3d/README.md).

```sh
python3 -B installer/build_windows.py \
  "$archive" dist/0.8.3d/THRUST-0.8.3d-Windows-Installer-GameStyle.zip
```

Use the pinned original Windows game ZIP. The builder pins its payload files,
the 30 LangPack hashes and xdelta 3.3.0 archives. It verifies the font delta
against the original asset and the two prior verified font revisions. It then
checks the completed ZIP. The application runs offline with Windows PowerShell.
The ZIP contains the installer, 30 LangPacks, runtime files and font deltas.
The installer palette and hexagonal pattern follow the game's title screen.
The build imports the full icon group from the pinned game executable and
compares the embedded installer icon against it byte for byte.

For the site archive, build from the clean public source checkout using
the verified GameStyle installer ZIP as the pinned localization payload.
Use the recipe in [PUBLIC-SOURCE.md](PUBLIC-SOURCE.md). Every payload member
is checked against `release-inputs.json` before the release manifest is written.

## Windows acceptance

Open the launcher extracted from the ZIP on Windows at 200% display scaling.
Open the language picker and use the mouse wheel and scrollbar to reach the
last row and return to the first. Check that the list contains 30 rows and that
Home and End reach both ends. Exit the picker without applying localization.

The initial extracted installer ZIP was exercised in Windows 11 with a clean copy of
the pinned game. The native installer selected Arabic, installed the complete
payload, and launched the game. The game log confirmed the Arabic LangPack at
startup. A second install selected Hindi, and both its launch and a later direct
restart loaded Hindi. The test verified the 30 installed LangPack hashes, the
patched file hashes and preservation of neighboring files and game settings.
A deliberate sharing lock on the settings file verified rollback after the
game files had been changed. The tested ZIP and native game logs are indexed by
`dist/0.8.3d/installer-verification.json`.
