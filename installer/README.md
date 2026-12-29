# T.H.R.U.S.T. Private 0.8.3d Windows installer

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

The initial extracted installer ZIP was exercised in Windows 11 with a clean copy of
the pinned game. The native installer selected Arabic, installed the complete
payload, and launched the game. The game log confirmed the Arabic LangPack at
startup. A second install selected Hindi, and both its launch and a later direct
restart loaded Hindi. The test verified the 30 installed LangPack hashes, the
patched file hashes and preservation of neighboring files and game settings.
A deliberate sharing lock on the settings file verified rollback after the
game files had been changed. The tested ZIP and native game logs are indexed by
`dist/0.8.3d/installer-verification.json`.
