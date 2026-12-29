# Project T.H.R.U.S.T. Windows localization installer

This repository contains the VN Revival installer source for Project
T.H.R.U.S.T. on Windows. The combined installer supports Private 0.8.3d and
Steam Demo 0.8.1 (Steam build 26630951). Each edition carries 30 language packs
and uses the game's native language selection.

## Build the combined release archive

Use .NET 8, Python 3.9 or later, Git, and the x64 MinGW-w64 compiler and resource
compiler. The builder checks the SHA-256 of both input installers and the four
original Unity managed references from either supported edition. It rebuilds
the script layout module and game bindings for both editions. The interface
corrections extend the cluster maps using existing font glyphs and bring the
verified Russian, Hindi and Thai Steam Demo menu labels into Private. The
original game is obtained separately from its developer.

```sh
python3 -B installer/build_both_editions.py \
  /path/to/THRUST-Windows-Installer-0.8.3d-r2.zip \
  /path/to/THRUST-Steam-Demo-26630951-Windows-Installer-r3.zip \
  /path/to/new-installer.zip --unity-managed /path/to/game/Managed \
  --public-source-commit "$(git rev-parse HEAD)"
```

The published checkout embeds its verified Git commit in
`vnrevival-release.json`. Run from the clean public main source. The output
ZIP requires the matching original Windows game edition.

## Build the earlier Private-only installer

Use Python 3.9 or later, Git, and the x64 MinGW-w64 compiler and resource
compiler. The defaults match Homebrew on Apple Silicon. Set `WINDOWS_CC`
and `WINDOWS_WINDRES` to use a different tool installation.

The recipe expects the matching original Windows game archive and a verified
GameStyle installer ZIP as the localization payload input. A released ZIP
with the same localization payload may also be used to rebuild the launcher.
The original game is obtained separately from its developer. The source
checkout contains the installer code and the lock of the payload input hashes.

Run from a clean checkout with the output path outside the checkout.

```sh
python3 -B installer/build_windows.py \
  "/path/to/original-game.zip" "/path/to/new-installer.zip" \
  --release-payload "/path/to/verified-installer.zip"
```

The builder validates the original game and the exact payload entries,
compiles the installer, imports the game icon from the original executable,
and embeds the Git source commit in `vnrevival-release.json`.
