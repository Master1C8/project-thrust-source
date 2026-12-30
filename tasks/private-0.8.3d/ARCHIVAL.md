# Project T.H.R.U.S.T. recovery

## Current Windows installer with automatic repair

The editable source is archived in
[Master1C8/project-thrust-source](https://github.com/Master1C8/project-thrust-source).
Use the maintainer-only GitHub draft `storage-recovery-autorepair-0.8.3d-r7`.
It stores the exact tested Windows ZIP and the pinned predecessor needed to
rebuild it. The [archive manifest](archive-autorepair.json) records both file
sizes and SHA-256 values, public upload 213, and the Windows recovery and launch
checks for Private 0.8.3d and Steam Demo 0.8.1 (Steam build 26630951).

Use authenticated GitHub CLI access to list the assets on the draft. If the
draft tag does not resolve through `gh release download`, find its ID with
`gh api repos/Master1C8/project-thrust-source/releases --paginate` and download
the two named assets by ID using
`gh api -H 'Accept: application/octet-stream' repos/Master1C8/project-thrust-source/releases/assets/<asset-id>`.
Use new files in an empty recovery directory and verify both hashes and sizes
against the archive manifest before rebuilding. The release's target commit
pins the editable tree and current recipe.

From that source revision, with Python 3.9.6, zlib 1.2.12 and MinGW-w64 GCC
16.2.0, run the same worker and launcher build used for the release:

```sh
python3 -B installer/build_both_editions.py --update-workers \
  "$recovery/THRUST-Windows-Installer-0.8.3d-r6-build-input.zip" \
  "$recovery/THRUST-Windows-AutoRepair-rebuilt.zip"
cmp "$recovery/THRUST-Windows-AutoRepair.zip" "$recovery/THRUST-Windows-AutoRepair-rebuilt.zip"
```

The packaged runtime, fonts and language packs come from the pinned predecessor.
Earlier recovery drafts below retain the standalone inputs and original source
snapshots for rebuilding edited translations. The original games are obtained
separately. Acceptance applies to the exact current ZIP verified on Windows.

## Earlier combined Windows installer

The [public source archive](https://github.com/Master1C8/project-thrust-source)
maintains the editable translations and both edition build recipes. Its maintainer
draft `storage-recovery-combined-0.8.3d` holds the accepted Windows ZIP, compact
recovery inputs and acceptance evidence. The same ZIP is VN Revival attachment
209. It supports Private 0.8.3d and Steam Demo 0.8.1, build 26630951.

| Asset | SHA-256 |
| --- | --- |
| `THRUST-Windows-Installer-0.8.3d-fast-launch.zip` | `3a938c32058a6473472e74eff685b03659add92fb75b2218cd5be46a5a45dde5` |
| Restored `THRUST-Windows-Installer-0.8.3d-ui-fixes.zip` | `eac6f2f22b131ed843159d54a2af7481a344653a929f47dae095eef00069b9cc` |
| Restored Private 0.8.3d-r2 installer | `caae0379da99892cc78a919925afe90a2a567f5bc760b7bcc63612eda580856b` |
| Restored Steam Demo revision 3 installer | `0a35216c0b07708f63158ef1a2a92138c5dd7bd25a805803e2db9652bc53b6dd` |

Download the draft assets with an authenticated GitHub account. The release
manifest records each asset's SHA-256 and byte count. The GitHub release API
also lists draft assets if the draft tag does not resolve in the release CLI.
From historical source commit `c9c563de0b82a60c68cbed80c2464258e97e0a7c`, use a new output directory and Python 3.9.6 with
zlib 1.2.12 to reproduce the accepted archive:

```sh
python3 -B tasks/private-0.8.3d/restore_combined.py \
  "$recovery/THRUST-Windows-Installer-0.8.3d-fast-launch.zip" \
  "$recovery/THRUST-Combined-Recovery-Inputs.zip" "$recovery/inputs" \
  --reproduce "$recovery/rebuilt.zip"
```

Recovery calls the standard worker builder with the provenance from the verified
release. The published build identifies public commit
`ff95234fc77bad07baf3a029b91c396753f4791c`. To build an edited working ZIP, run
`installer/build_both_editions.py --update-workers` with the restored combined
input and a new output path. To recompile the launcher and managed patches, pass
the two restored standalone ZIPs to
[`build_both_editions.py`](../../installer/build_both_editions.py) with
`--unity-managed` pointing to the original managed assemblies from a supported
game. The builder checks their four exact file hashes. The original games are
obtained independently. For editable text regeneration use the older Private
editing inputs below and the [Steam Demo recipe](../steam-demo/README.md).

The current acceptance archive retains site delivery, Windows launch checks,
interface geometry results and the Russian QA findings. Consult those findings
before making a new release claim. The verified Russian interface run covered
Private 0.8.3d at 1920×1080.

## Earlier standalone Private 0.8.3d recovery

The [public editable source snapshot](https://github.com/Master1C8/project-thrust-source)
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
