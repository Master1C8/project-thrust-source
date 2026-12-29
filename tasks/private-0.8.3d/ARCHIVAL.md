# Private 0.8.3d recovery

The [private editable source snapshot](https://github.com/Master1C8/project-thrust-source)
contains the exact committed inputs for the 30 localized packs and the build
recipes. The [public installer repository](https://github.com/Master1C8/project-thrust-localization)
contains the smaller Windows launcher source. Its release build is pinned to
`7a5ae1bd46b03080b172b0c4f33601b490a0fcad`.

GitHub Release `storage-recovery-0.8.3d` in the public installer repository is
a maintainer-only draft. It stores the exact Windows ZIP, the 180 original
gallery PNGs, the older extraction required by the port recipe, the legacy
font inputs as deltas, and compact acceptance evidence. The accepted site's
attachment is ModFiles 206, in the hidden VN Revival game draft.

## Recover the installer

Use an empty output directory and authenticated GitHub CLI access to the
maintainer draft. Download the original game separately from its developer or
use the owner's already retained copy.

```sh
gh release download storage-recovery-0.8.3d \
  --repo Master1C8/project-thrust-localization --dir "$recovery"
git clone https://github.com/Master1C8/project-thrust-localization "$launcher_source"
git -C "$launcher_source" checkout 7a5ae1bd46b03080b172b0c4f33601b490a0fcad
python3 -B "$launcher_source/installer/build_windows.py" "$original_game" \
  "$recovery/rebuilt-installer.zip" \
  --release-payload "$recovery/THRUST-Windows-Installer-0.8.3d.zip"
shasum -a 256 "$recovery/THRUST-Windows-Installer-0.8.3d.zip"
```

The original `Project_T.H.R.U.S.T._Private_0.8.3d.zip` has SHA-256
`69a44d481de394527f04b2e977d6def38f0aa7361ec6d5771995e5be6e59b614`.
The accepted Windows ZIP is 19,368,039 bytes with SHA-256
`4f0e56f12eaed2dd6c23dedfc0e87695e8b62acebf8c8a35d5966319140cb954`.
The build uses the original archive to recover the game icon and the accepted
ZIP to recover the checksum-pinned 43-member localization payload. The
Homebrew MinGW-w64 14.0.0 toolchain and Python 3.9 reproduce the archived ZIP.

## Recover the translation build inputs

Extract `THRUST-0.8.3d-Editing-Inputs.zip` to a temporary directory. Verify
the extracted source inputs against its `input-manifest.json`, then copy the
relative paths under `english-0.8.3/export` and `dist/0.8.3` into a clean
editable source checkout. Run the migration recipe in [README.md](README.md).
The `evidence/` subdirectory carries the compact Windows, site and gallery
records. The canonical glossary source remains in SiteForMods.

The legacy font ZIP has SHA-256
`584f89ca788a014b9b2588c9482988b8cdec63d9f2d7c34a1fe8537c19011d97`.
Its `font-restore.json` pins both the source and restored checksums and
records the two destination paths. Use the same xdelta 3.3.0 as the installer
builder. For each entry run `xdelta3 -D -d -s original.assets file.vcdiff restored.assets`
with `original.assets` extracted from the original 0.8.3d game's
`sharedassets0.assets`. Verify the restored hash before copying to its
destination. The current patched asset can be recovered using the same command
with `Resources/LocalizationPayload/Fonts/original.vcdiff` in the final ZIP.
