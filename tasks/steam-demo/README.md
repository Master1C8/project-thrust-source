# Project T.H.R.U.S.T. Steam Demo installer

The Windows Steam demo is AppID `5050020`, build `26630951`, depot manifest
`3124116937666337539`. Its Unity bundle version is `Demo 0.8.1`. The Unity
launcher matches Private 0.8.3d, but the game assembly and font asset differ.
The installer checks the original or package-owned file hashes before patching.

The demo uses the existing Win32 installer and transactional PowerShell worker.
The managed patch routes demo language ZIPs to `Languages/VNRevival Steam Demo`
and writes the active language to `persistent-steam-demo.json`. The installer
seeds that file from the existing settings when present and leaves the shared
settings file and saves in place. The private edition keeps its existing paths.

## Build from verified inputs

Run [snapshot.ps1](snapshot.ps1) on Windows against the installed Steam demo,
passing a new workspace directory as `-OutputDirectory`. Copy the resulting
`stock` folder into the ignored build directory. The snapshot includes only the
files needed to extract, patch and verify the build. Keep the original Steam
installation and snapshot separate from the patched output.

From the canonical project root, provide the original Private 0.8.3d ZIP and
the published Private 0.8.3d-r2 installer ZIP. Build with Python 3.12, .NET 8
and MinGW-w64. Use a fresh output directory for each archived run.

```sh
run="$PWD/dist/steam-demo-26630951"
uv run --no-project --python 3.12 --with UnityPy==1.25.4 \
  --with TypeTreeGeneratorAPI==0.0.10 python -B english-0.8.3/extract.py \
  --version 0.8.3d "$private_original_zip" "$run/private-source"
uv run --no-project --python 3.12 --with UnityPy==1.25.4 \
  --with TypeTreeGeneratorAPI==0.0.10 python -B tasks/steam-demo/source.py \
  "$run/stock" "$run/demo-source"
dotnet publish extra-text/Patcher -c Release --no-self-contained \
  -p:UseAppHost=false -o "$run/tools"
dotnet "$run/tools/Patcher.dll" patch \
  "$run/stock/Managed/Assembly-CSharp.dll" "$run/patched-managed"
uv run --no-project --python 3.12 python -B tasks/steam-demo/packs.py \
  "$run/private-source" "$run/demo-source" "$private_r2_installer_zip" \
  "$run/tools/Patcher.dll" "$run/patched-managed/ui-template.tsv" "$run/demo-packs"
dotnet run --project extra-text/Tests -c Release -- --verify-packs "$run"/demo-packs/*.zip
uv run --no-project --python 3.12 --with UnityPy==1.25.4 \
  --with TypeTreeGeneratorAPI==0.0.10 --with fonttools==4.69.1 --with uharfbuzz==0.57.0 \
  python -B tasks/steam-demo/fonts.py "$run/stock" "$run/demo-packs" "$run/shaped" "$run/font-asset"
dotnet build extra-text/ScriptLayout -c Release -p:UnityManaged="$run/stock/Managed" \
  -p:ShapeMap="$run/shaped/shape-map.bin" -o "$run/patched-managed"
dotnet "$run/tools/Patcher.dll" patch-tmp "$run/stock/Managed/Unity.TextMeshPro.dll" \
  "$run/patched-managed/Thrust.ScriptLayout.dll" "$run/patched-managed/Unity.TextMeshPro.dll"
uv run --no-project --python 3.12 python -B tasks/steam-demo/build_installer.py \
  "$run/stock" "$run/demo-packs" "$run/patched-managed" "$run/font-asset" \
  "$PWD/dist/THRUST-Steam-Demo-26630951-Windows-Installer-r3.zip" --tool-cache "$run/delta-tools"
```

## Coverage

The local `demo-packs/coverage.json` binds each LangPack to its hash and lists
every serialized field where the released localization could not be reused
with a confirmed display binding. Shared UI replacements use exact English
keys. Dialogue and choice reuse requires matching source text and stable
identity or a unique match in the same graph, node and speaker context.

The inventory has 9,585 non-protected fields. Revision 2 fills the 34 missing
dialogue and choice fields in every locale. The source-bound text for those
fields is in [translations](translations/). It combines equivalent wording
from the existing localization with new translations for changed demo text.
The build checks each source hash and compares protected values before packaging.

Revision 3 adds all 88 distinct phone profile and hint strings to the game's
existing display dictionary. It reuses 67 exact matches from the Private
release and adds 21 Steam demo translations. The values stored in game state
and used by dialogue conditions are unchanged. It also adds 12 shared menu
keys, including the two clock dropdown options, and the Serbian gallery label
used in two places. The new source keys and authored text are maintained in
[display-source.json](display-source.json) and [display-translations](display-translations/).

All 43 gallery toggle names in build 26630951 equal their serialized catalogue
tags. The demo patch reads the toggle name when filtering. The caption remains
localized independently. Applying a new language restores original captions
first. Clock option captions refresh with language changes while the selected
index and the saved clock format retain their original meanings.

With the revision 2 packs available, run the focused display regression:

```sh
uv run --no-project --python 3.12 --with UnityPy==1.25.4 \
  --with TypeTreeGeneratorAPI==0.0.10 python -B tasks/steam-demo/verify_display.py \
  "$run/stock" "$run/demo-source" "$private_r2_installer_zip" "$r2_packs" "$run/demo-packs"
```

The regression checks the exact text additions, the 95 serialized phone values,
all 344 gallery catalogue entries and preservation of existing language pack
keys and values. The coverage report also continues to list rendering debug
templates, branding, prefab defaults and other fields that require separate
classification. Runtime interactions and screen layout have their own
acceptance checks.

## Windows acceptance

Revision 3 is 15,822,613 bytes, SHA-256
`0a35216c0b07708f63158ef1a2a92138c5dd7bd25a805803e2db9652bc53b6dd`.
The bundled payload passed digest checks for all 38 artifacts. The managed
runtime test read all 30 extended packs. ILVerify passed the five modified
gallery and clock methods against the stock Unity managed assemblies.
On Windows 11 ARM in Parallels, the delivered installer updated the registered
Steam demo and matched the installed hashes for all 30 packs and five game files.
Its Launch game button started the demo with the Russian pack selected.
The Unity log recorded 11,211 lines and 914 native choices, and the bus stop
screen displayed its Russian location label. This run confirms installation
and startup. The gallery combinations, phone routes and clock controls were
checked through the source and managed-code regressions.

For revision 2, the packaged language readers verified all 30 packs. The
staging helper passed fresh-install and previous-install fixture checks, including
rejection of a damaged original backup. Updates can rebuild the font asset from
the installer's hash-verified original backup after the previous installed file
passes ownership validation. The game runtime check below used revision 1.
Revision 2 is 15,583,225 bytes, SHA-256
`e57a33d6885cbb82f6faae00f5bc70413cc079c3477448225045c44c8a81dcdd`.

The revision 1 installer tested in Windows is 15,595,754 bytes, SHA-256
`de9aed91e2cd02ff3ac30bc5e252ff47cc47b43cf8c067715e9ab99cd4f7d9e4`.
On Windows 11 ARM in Parallels, the packaged PowerShell worker ran under the
interactive Steam user. It installed all 30 packs and the five game files
into the registered Steam demo and launched it with Russian selected. The
installed hashes matched the package and the shared settings and saves
matched the snapshot taken before installation. The new game log recorded
11,211 dialogue pages and 914 native choice keys loaded by the Russian pack.
The main menu showed «Продолжить», «Новая игра», «Галерея», «Авторы» and «Выйти».
The native installer opened successfully. Parallels did not deliver the
install-button interaction, so installation and launch were exercised
through the packaged worker.
