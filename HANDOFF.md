# Project T.H.R.U.S.T. Russian localization

[The shared localization guide](LOCALIZATION.md) describes the source inventory, extension, verification and version boundary for all locales.

## Current state

Windows **Private 0.8.3**, Unity 6000.0.58f2. This checkout is the canonical game-localization project. The existing owner selection is standard localization. The catalog source lists English as the official locale. The proposed pack uses `language=russian`, `code=ru` and `display_name=Русский`. These are separate fields. The later 0.8.3d build adds dialogue and requires fresh source and adapter verification. [Pinebrook Games release notes](https://pinebrook-games.itch.io/project-thrust-early-access/devlog/1879030/release-project-thrust-082g-public-and-083d-private)

| Locale | Phase | Translated / total | Glossary | Editorial | Fonts | Textures | Build | Runtime | Visual | Screenshot upload | Screenshot review | Release |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ru | local LangPack built | 11,359 / 11,359 bound fields (100% of fields and source words) | Existing accepted 212-entry Russian layer | Author review complete, independent review pending | needs-review | not-run | static-pass | not-run | not-run | not-run | not-run | not-run |

The [Russian text draft](ru-0.8.3/README.md) accounts for all 14,903 source-index entries. All 11,359 bound field occurrences have Russian wording. The draft stores 11,358 as JSONL and covers `level1:120:autoWinText` through the `Success?` row at `gene.bypassed`. All 28 ExtraText template rows were checked against their original keys and values.

There are 276 translated fields with pending display bindings and 3,268 preserved entries. The Russian notes give the exact counts and reasons, including anonymous speaker labels, engine diagnostics and dynamically populated defaults. The author checked the agreed glossary and the wording of dialogue branches and choices. Independent editorial review and runtime acceptance remain open. The game, installer and runtime probes were not run. The project remains open and source-only archival is pending.

The [local build receipt](ru-0.8.3/README.md#сборка-langpack) records the archive hash, counts and build command. Two builds produced identical ZIP bytes. The native parser comparison covered 13,859 dialogue pages, 1,040 choice keys and 359 UI keys. The standalone ExtraText library loaded all 1,067 choices and 28 UI rows directly from the archive and preserved fallback on source mismatches. In-memory inspection checked the original game's 27 UI hooks along with the choice, history and language-selection hooks. The 276 pending fields were left outside the ZIP.

## Source inventory and remaining decisions

- The initial English preview round trip preserved all ZIP member bytes and its 13,859 dialogue pages, 1,040 choice keys and 407 UI keys. The active extract has 485 UI keys after adding the gallery hints. The preview omits 26 labelled choice occurrences and merges one duplicate key and label. A synthetic UTF-8 ZIP preserved Cyrillic in all three dictionaries through the offline parser.
- The [static index](english-0.8.3/README.md#индекс-для-перевода) binds 11,359 eligible field occurrences to existing pack mechanisms and preserves the protected values of 11,200 serialized objects. Those occurrences contain 9,894 distinct original strings and approximately 143,493 English words after skipping supported controls and placeholders. Counts describe the indexed subset.
- There are 3,043 explicitly protected text-like occurrences, including 2,982 player-name tokens in speaker labels and 61 automatic-advance nodes. Another 352 occurrences lack a confirmed binding or have limitations in the current format. There are 149 additional TMP candidates with unconfirmed uses.
- All 20 existing special cases and 245 referenced objects matched the export by asset file, path ID and name. All 282 indexed dialogue, choice and label occurrences in those cases have Russian drafts, including four with pending display bindings. Additional discovery and independent editorial review remain open.
- The exact Windows ZIP reproduced all 11 original serialized asset families. The active export adds four families. The extra 428 locked-gallery hints contribute 78 new dictionary keys. The gene minigame scene supplies `Success?` for the bypass result, while the constructor default is `Bypassed`. Both strings now have exact-source bindings at the same site. The protected-field validator rejects modified branch state and tags, including the three exact fused `<vslow<i>` control occurrences.
- The [IL inventory command](extra-text/README.md#инвентаризация-строк-в-коде) identifies 599 literal occurrences and 366 distinct values in the original assembly. The display classification selects 30 IL occurrences, preserves the 569 others and retains save filename formats for a separate display mapping. The patcher compiles and checks the history, choice, language selection and 27 UI bindings in memory. Its template has 28 source rows. The static packaging check passed two distinct source values at the same site and rejected a duplicate source value and a patched input assembly.
- The UI hierarchy identifies all 149 legacy Text objects as engine diagnostic prefabs. The TMP review classifies 118 serialized label components and the time-format dropdown as translation candidates. Covered bindings overlap with the main source index and the compiled templates. Multiline credits, newly loaded minigame labels and several dynamically generated fields still need a verified reinsertion route.
- The media index identifies 949 Texture2D objects, 921 sprites, 43 VideoClips, 59 AudioClips and one RenderTexture. Its SHA-256 is `8503b3d21320cc6afc07089627cd12a100e052da386b802ea338ac8ea466f0c7`. There are also five TextAssets in the extraction receipt. No separate subtitle or media files were found outside the Unity assets. Two texture leads were checked using separate quality-80 WebP copies. `sharedassets0.assets:123` (`foldednote`) shows blank paper. The inventory item's description is stored at `resources.assets:2626:dialogueText`. The papers shown in `resources.assets:17` (`docdrop1`) had no readable wording in the prepared image. The checked copies and their matching extracted PNGs are in `export/translation-index/media-evidence/`. This is a two-texture check.
- Media proof hashes, PNG source followed by whole-image review WebP: `docdrop1` `2b5a00027de4899b59b54df61c193bda353afc270064bd3cc023f8bf7a22ae5c` and `4ce6b47a13a13b9c2bd2f4d5e90d8dcf39b3080096bad452e9a4811b5d32952b`. `foldednote` `df7b44b3dbb48a14421c123a0688ab82842efb6196325dbaf5baaa5c5ad37039` and `df8a09f36870cdf7fc701bb8c1c35dfa521df03e28aeca1ba79bfe1e8d80f1a2`.
- The OCR screen accounted for 949 textures and sampled 674 frames across all 43 clips. It reused 12 exact pixel-input matches and separately verified nine empty or one-pixel textures from their original metadata. All scanned clips have video streams only. The 25 strongest texture leads meet the stated threshold of OCR confidence at least 0.6 and at least four alphabetic characters. They are bound to five groups in [media-cases.json](english-0.8.3/media-cases.json). Findings include the surfing instruction graphic, treadmill control, map pointer and calendar variants. OCR of periodic samples leaves unreadable or brief media text and its actual display context unverified.
- The expanded text index passed source-bound draft verification for the Russian text milestone. The media findings are retained for later scope.

## Static feasibility matrix

| Game surface | Pinned inputs | Static evidence | Runtime / visual | Next check |
| --- | --- | --- | --- | --- |
| Dialogue body and speaker label | `level0:2280`, `level0:2266`, `sharedassets0.assets:5927` | Glory-Regular SDF has 0/66 Russian letters and no own fallback. TMP Settings points to LiberationSans SDF with a dynamic Liberation Sans fallback whose embedded face has 66/66. | Unverified | Load a native text sample on Windows, check Ё/ё and mixed text, wrapping, player-name substitution, long pages, skip and next-node advancement. |
| Choices, conversation log, menus and minigames | `level0:2382`, TMP fonts in `sharedassets0.assets` and `sharedassets1.assets` | The log uses ButtonText. Its local fallback chain provides 66/66 in the source font. All 11 TMP font assets have a potential route through their own or the TMP Settings default chain. | Unverified | Verify a narrow choice, timed expiry, a multi-digit counter, log text, saves and switch back to English on Windows. |
| Legacy Unity UI Text | `resources.assets:564` | All 149 extracted components use PerfectDOSVGA437 and are under diagnostic prefab roots. Its embedded font has 0/66 and no serialized fallback. | Unverified | Keep diagnostic placeholders out of player-facing translation counts. |

Reproduce the font evidence from the original ZIP. The command reads assets and their font tables and prints asset IDs, coverage and bindings.

```sh
uv run --no-project --python 3.12 --with UnityPy==1.25.4 \
  --with TypeTreeGeneratorAPI==0.0.10 --with fonttools==4.63.0 \
  python -B english-0.8.3/inspect_fonts.py \
  ~/Downloads/Project_T.H.R.U.S.T._Private_0.8.3.zip
```

## Input and process bindings

- Original Windows ZIP SHA-256 `ab1765ff7468e8e2079cd7d466de8d58f6cb82ab891809ddbe36a8ca1bbe36e1`.
- [Extraction recipe](english-0.8.3/README.md). The current source directory is `english-0.8.3/export/source-current`, with `coverage.json` SHA-256 `2c9c64f850faa2dc020daa77b88ee539bb8f91d1ef64c771f5834b42cd33f2bf`. Original dialogue object and graph JSONL hashes are unchanged at `191ce7bc6f1cb84eed41c3b91b11878ae5b88dcf090d502dbf9d44e2bafda783` and `3ab067f0df0801ff8f2689710a9cb2a7b92863ad70076425be3fcc89edd48645`.
- Static unit index SHA-256 `4b0f4c9140d076f0f4356992c9c2d278a16eeb78e4f77bab2dbf0c3d534f2ed5`, protected projection `703c9b951847de0753f322fb3f5cc9a767201c5cba332e07fd2d1d2fb8fc2aa0` and special-case bindings `f9f9f753da652d1b22db8a9984f4aeef0f12d9230fc03bb861c0441fbac9f47f`.
- Original IL SHA-256 `d7db647e93a07f288866a16d0983144be717a20448683515786452b4d9708872`, classified IL `9e822a5b798dd255abbefe81b381bdcd56472d4f85e20eef4101728b90638d94`, UI hierarchy and roles `00fd53b9e51b62ce558ee0aca7bc61564852a0dbac3ea504f669bba59602880b` and UI template `6b2aab88d0e8b8c025ea52118c2a21247f4edbeeb1d953fbcf9954b8481bba22`. Media observations SHA-256 `7e43f1ec75bb9cf6df77b2611de98762651c7612b0bc672382ca19e01453ea21` and technical exclusions `901d8fcce283b169be422a83481a77ea5270e1fd635ac977b2a9ab934572a630`.
- The existing [Russian glossary review](../SiteForMods/data/games/project-thrust/glossary-review/ru.md) records the confirmed terminology and author reviews. English canonical glossary SHA-256 `3f902d9b63d647fc24904bfbc6d1ca8ee584bb17581d15d9600126e41a7a30a1`. Russian layer SHA-256 `818524485f745e45a936235b457580e6414a388fa934f04156191780e0dbfdff` over UTF-8 JSON with sorted keys and compact separators. The game's [special-case registry](../SiteForMods/data/games/project-thrust/glossary-review/special-cases.json) is a source-glossary input. The [Russian draft notes](ru-0.8.3/README.md) record wording decisions and the exact coverage.
- Installed localization prompt SHA-256 `d32a7f54b3a0634fb31b1c510249eb219e101076cd41cef140636b435e3bae4e` and audit workflow SHA-256 `3fa62673e36744beab611c70ae3720ccbfc15ce39e7443db7cd97dbfeaa9a129`. SiteForMods shared `ROUTING.md`, `EARLY-PROBE.md` and `CHECKPOINT.md` SHA-256 values are `75fac761503c8cfdeee6281629fa158ce6661f8acaf02e225cee4a66861aa093`, `834ea4fe965447f00c59680d149fc1445fe08b8f042f30c99a0504354c9bc237` and `fdb88111908321723457532f3e282ac71af8748723db955d6fd21cc3c6ea4712`. The active coordinator identifier `gpt-6.2-sol` with high reasoning was verified from the active turn metadata.

| Stage | Project binding |
| --- | --- |
| scope, probe | This handoff, the static Unity font inspection command above, and the shared Windows feasibility requirements. |
| source | `english-0.8.3/extract.py`, `english-0.8.3/inventory.py` and the read-only `strings` command. Reconcile the remaining text surfaces with their consumers and extend the source inventory before authoring. |
| glossary | `./vnrevival glossary work project-thrust ru` in SiteForMods verifies source IDs and structural coverage. See the accepted glossary review for editorial status. |
| translate-edit, editorial | Use asset and field IDs with the universal workflow. Regression contexts include the court quiz, the hidden voices, controls and timed choices from the source registers, counters and the contexts in the feasibility matrix. |
| resources, package | Complete required font and image work. Use the native LangPack and the version-guarded extension. Existing tools are documented in the extraction and extension recipes. |
| runtime, screenshot-upload, screenshot-review, delivery | Verify the exact delivered payload when authorized. The current evidence is static. |
