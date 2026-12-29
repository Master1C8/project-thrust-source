# Project T.H.R.U.S.T. Windows localization installer

This repository contains the VN Revival installer source for Project
T.H.R.U.S.T. Private 0.8.3d. The installer carries 30 language packs and
uses the game's native language selection on Windows.

## Build the release archive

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
