# T.H.R.U.S.T. Private 0.8.3d migration

For the offline Windows installer and its build instructions, see
[installer/README.md](../../installer/README.md).

This directory ports the existing 30 Private 0.8.3 translations to Private 0.8.3d.
The original translation files and their historical editorial receipts are versioned
under the original locale directories. The migration does not create editorial
approval for the new version.

## Pinned inputs

| Input | SHA-256 |
| --- | --- |
| Original 0.8.3d archive | `69a44d481de394527f04b2e977d6def38f0aa7361ec6d5771995e5be6e59b614` |
| Original 0.8.3d Assembly-CSharp.dll | `a54c9921e39e54a9b93d19367d1c5d11e625106fcf5e6a417b1235cbe9c4525f` |
| Patched DLL in the initial Windows install | `e2ca5a73597fea71f0eab45051b7b0f94052d3151005d1a10ec464e4dc86fd2e` |
| Patched font asset in the initial Windows install | `e026f3b66fbf5ed633260fb15f8355f451215846097ca0a89a0a7be179eca6d4` |

The migration matches existing wording by stable node identity, scene and speaker
evidence, or a shared native UI key. The source text and protected syntax must
match. New English fallback covers 95 editable fields per locale. The build report
records those IDs and the remaining pending display fields. The `0.8.3d` runtime
loads `ThrustExtra-0.8.3d.tsv` and retains separate support for the older format.

## Rebuild

Use the exact archive and extract its original DLL to a separate input directory.
Run from the canonical checkout root with Python 3.12 and .NET 8. Renaming the
archive or changing a manifest cannot select a different game version.

```sh
uv run --no-project --python 3.12 --with UnityPy==1.25.4 \
  --with TypeTreeGeneratorAPI==0.0.10 python -B english-0.8.3/extract.py \
  --version 0.8.3d "$archive" english-0.8.3/export/source-0.8.3d

dotnet publish extra-text/Patcher -c Release --no-self-contained -p:UseAppHost=false \
  -o dist/0.8.3d/tools
dotnet dist/0.8.3d/tools/Patcher.dll check-bindings "$original_dll"
dotnet dist/0.8.3d/tools/Patcher.dll patch "$original_dll" dist/0.8.3d/ported-patch
uv run --no-project --python 3.12 python -B tasks/private-0.8.3d/port.py \
  english-0.8.3/export/source-0.8.3d dist/0.8.3d/tools/Patcher.dll \
  "$original_dll" dist/0.8.3d/ported-packs

uv run --no-project --python 3.12 --with UnityPy==1.25.4 \
  --with TypeTreeGeneratorAPI==0.0.10 --with fonttools==4.63.0 \
  python -B tasks/private-0.8.3d/prepare_fonts.py "$archive" \
  dist/0.8.3/all-locales-verified/build-report.json dist/0.8.3d/font-patch-verified

dotnet run --project extra-text/Tests -c Release -- --verify-packs \
  dist/0.8.3d/ported-packs/*.zip
```

Use a separate test installation. Install both DLLs in the game's
`_Data/Managed` folder and `sharedassets0.assets` in `_Data`. Keep the original
DLL and asset available for rollback. The game finds the 30 archives in its
persistent data `Languages` folder. The added fonts use the [SIL OFL](fonts/OFL-1.1.txt)
and are pinned in [the font manifest](fonts/sources.json).

## Windows verification

The Windows test used the exact 30 installed archive hashes and the pinned font
and runtime files above. A temporary QA bridge drove the existing scene's
`LanguageSelect` component through its stock fill and selection handlers. Each
of the 30 choices activated its expected code, returned the exact authored
dialogue sample, and loaded the corresponding ExtraText lookup. English reset
succeeded. The sample renderer used the game's actual dialogue font and fallback
chain. It rendered a visible dialogue sample for all 30 locales with zero
replacement glyphs.

The initial dialogue metrics showed incorrect left-to-right letter placement in Arabic,
Persian and Hebrew. The Arabic sample also exceeded the diagnostic text box.
In Hindi the game used nominal glyphs where the licensed face's HarfBuzz result
used reordered vowel signs and conjuncts. Thai likewise missed contextual mark
variants and positioning in two tested clusters. The complex-script update below
addresses those rendering findings. The initial dropdown caption strings matched every selected option
and the measured text widths fit the caption boxes. The caption meshes were
inactive in that measurement, so visual appearance and scrolling of the
native dropdown remain unverified. The dialogue tests cover sample paragraphs.

The local evidence is in `dist/0.8.3d/qa`, including the 30 original Unity
screenshots, the renderer traces and the locale-selection logs. The temporary
bridge is absent from the release and is removed from the test installation on
completion.

## Complex-script rendering update for Windows

Use `dist/0.8.3d/script-rendering` for the updated files. The 30 existing
`ported-packs` ZIPs retain their original hashes. Install the files in
`script-rendering/Managed` into the matching game's `_Data/Managed` directory
and install `script-rendering/sharedassets0.assets` into `_Data`. Use the same
`Languages` directory and LangPacks as before. Back up the original files before
installing. The TextMesh Pro patch accepts only the original DLL with SHA-256
`046875ddd93b856075959e78c0fad7dbcd8b012ef78807b50d1bd24d19ff6275`.

The build uses HarfBuzz substitutions and positioning to draw whole script
clusters. The bundled map contains the runs in the existing Arabic, Persian,
Hebrew, Hindi and Thai packs. At runtime the TMP display buffer uses the cluster
glyphs while preserving the original UTF-16 slots for the dialogue animator and
save cursor. Windows ICU resolves bidi order per paragraph and visual order per
wrapped line. The originally left-aligned dropdown caption keeps its label
position to clear the arrow. Text input fields retain native editing behavior.
Script runs outside the built map, such as new free-form player input, fall back
to the original character rendering. Regenerate the map whenever these packs
change. The modified fonts use the included SIL OFL.

To rebuild, set `unity_managed` to the original 0.8.3d game's `Managed` directory
and `archive` to the pinned Windows ZIP. Run after building the ordinary
0.8.3d patch and packs described above. Use a new staging directory.

```sh
stage="$PWD/dist/0.8.3d/script-rebuild"
mkdir "$stage"
uv run --no-project --python 3.12 --with fonttools==4.69.1 \
  --with uharfbuzz==0.57.0 python -B tasks/private-0.8.3d/shape_fonts.py \
  dist/0.8.3d/ported-packs "$stage/fonts"
dotnet build extra-text/ScriptLayout -c Release \
  -p:UnityManaged="$unity_managed" -p:ShapeMap="$stage/fonts/shape-map.bin" \
  -o "$stage/managed"
dotnet "$PWD/dist/0.8.3d/tools/Patcher.dll" patch-tmp \
  "$unity_managed/Unity.TextMeshPro.dll" "$stage/managed/Thrust.ScriptLayout.dll" \
  "$stage/managed/Unity.TextMeshPro.dll"
uv run --no-project --python 3.12 --with UnityPy==1.25.4 \
  --with TypeTreeGeneratorAPI==0.0.10 --with fonttools==4.63.0 \
  python -B tasks/private-0.8.3d/prepare_fonts.py "$archive" \
  dist/0.8.3/all-locales-verified/build-report.json "$stage/assets" \
  --shaped-fonts "$stage/fonts"
```

The successful Windows run used the installed LangPack hashes, the native
language picker and the stock dialogue font. All five target languages passed
active caption and packaged dialogue checks. The rendered mixed-script samples
showed connected Arabic and Persian, right-aligned wrapped RTL lines, preserved
Latin and digit order, Hindi conjuncts, and Thai mark positioning. The native
typewriter completed Hindi and Thai samples and completed the Arabic skip path.
Russian passed as a control and the picker restored English. The native Arabic
caption cleared the dropdown arrow. Evidence covers these samples and controls;
the full game, other screen sizes and arbitrary player text were outside this run.
The artifact hashes, renderer traces and capture references are indexed in
`dist/0.8.3d/script-rendering/verification.json`.

## Gallery display fixes

The current Windows payload is in `dist/0.8.3d/display-fixes`. It uses the
same 30 LangPacks. The game enum runs from Monday at 0 through Sunday at 6.
The HUD resolves that value through
[`Weekdays.tsv`](../../extra-text/Runtime/Weekdays.tsv), using .NET 8
ICU day names for the pack cultures, including Serbian Cyrillic. The font
build includes weekday words in the same script-cluster map used for dialogue.

The Japanese and Chinese dialogue pager measures lines with the dialogue's
TMP component and wraps at ICU line-break boundaries. Authored text,
formatting tags and gameplay commands remain in the original order. The
shaped Hindi and Thai glyphs use their font advances. The temporary slots
reserved for shaping have zero advance from TMP character spacing.

Run the complex-script build above using the current patcher. Include its
`Assembly-CSharp.dll` and `Thrust.ExtraText.dll` in the new payload's
`Managed/` directory, along with the rebuilt `Thrust.ScriptLayout.dll` and
`Unity.TextMeshPro.dll`. Copy the rebuilt `sharedassets0.assets` and
`OFL-1.1.txt` to the payload root. Record the exact verified pack hashes
in the `langpacks` entry of the payload's `verification.json`.

For the gallery regression, open the courtroom and director's office on
Japanese, Simplified Chinese and Traditional Chinese. Check that the
previously overlong dialogue matches the same text and fits within the
panel. Check Hindi and Thai in the same scenes with the stock dialogue
spacing, including their marks and spaces between words. Verify the weekday
after switching languages, and keep the TMP text, glyph metrics and original
1920 × 1080 captures tied to the candidate hashes.
