# Shared Project T.H.R.U.S.T. localization workflow

Use one source inventory, native LangPack format and ExtraText extension for every locale of **Windows Private 0.8.3**. Each locale supplies its own approved glossary, authored translations and review evidence. The Russian [handoff](HANDOFF.md) records work already carried out on this build.

## Source identity and reuse

| Input | Verified identity |
| --- | --- |
| Original Windows archive | `Project_T.H.R.U.S.T._Private_0.8.3.zip`, SHA-256 `ab1765ff7468e8e2079cd7d466de8d58f6cb82ab891809ddbe36a8ca1bbe36e1` |
| Original `Managed/Assembly-CSharp.dll` | SHA-256 `0fbf556067e9a731fd9cfed59e8bcabeaaab16d96646d297e18e7684a687fa8a` |
| Unity and bundle version | Unity `6000.0.58f2`, bundle version `Private 0.8.3` |
| Active source coverage receipt | `english-0.8.3/export/source-current/coverage.json`, SHA-256 `2c9c64f850faa2dc020daa77b88ee539bb8f91d1ef64c771f5834b42cd33f2bf` |
| Shared source unit index | `english-0.8.3/export/source-current/translation-index/units.jsonl`, SHA-256 `4b0f4c9140d076f0f4356992c9c2d278a16eeb78e4f77bab2dbf0c3d534f2ed5` |
| Exact protected-field projection | `preserve-exactly.jsonl` beside the unit index, SHA-256 `703c9b951847de0753f322fb3f5cc9a767201c5cba332e07fd2d1d2fb8fc2aa0` |

Reuse these generated inputs when their hashes match. [The extraction recipe](english-0.8.3/README.md) regenerates them from the original archive and the SiteForMods special-case registry. On a clean checkout, create the ignored `english-0.8.3/export/` parent before extracting into a new destination. The older `export/source/` supports the original glossary review. New locale work uses `export/source-current/`, which includes 428 gallery hint occurrences and the serialized gene minigame prompt. The source index records 11,359 fields with a known binding and separately records candidates and unbound text.

The authoring ID is `asset:path_id:field`. The original Unity file and numeric object ID together identify the object. The field path identifies its text within that object. Native and extension keys are display bindings. Keep serialized IDs, raw lookup strings, filenames, conditions, branch order, choice indices, timers and control commands exact. For example, game logic compares the raw location name against `black`, and contact progress stores the raw hint.

The version guard is in [GamePatch.cs](extra-text/Patcher/GamePatch.cs). A different original DLL or source archive, including Private 0.8.3d, needs fresh extraction, consumer tracing and binding verification before reusing this adapter.

## Display paths

| Surface | Reuse the existing path |
| --- | --- |
| Dialogue | A native ZIP has `manifest.txt` and graph TXT files. `LocalizationManager.GetLine` uses `nodeName.pageIndex`. Preserve explicit `<page>` boundaries, player-name tokens such as `(you)`, and exact tags, including the fused source form `<vslow<i>`. The native loader recognizes a localized state when the dialogue dictionary contains at least one page. |
| Native UI and tooltips | The loader reads `Menus.txt`, `Hints.txt`, `Inventory.txt`, `Locations.txt`, `CustomReplacements.txt` and `UIReplacements.txt`. Use the existing `GetUI` path for compatible replacements. It trims lookup strings and normalizes CRLF, CR and LF to spaces. Inventory labels, map button tooltips and locked gallery hints already use this path. Check normalized key collisions across all six files. |
| Choices | The native key is `nodeName.destinationName`. It cannot distinguish different options with the same destination. ExtraText binds the original node ID and name, zero-based index in the **unfiltered** choice list, and exact original choice text. Reuse `choice-template.py` for all 1,067 labelled occurrences. |
| Direct UI strings | ExtraText handles the 27 sites declared in [GamePatch.cs](extra-text/Patcher/GamePatch.cs), including save notices, contact measurements, the version warning, clocks, gallery text and minigame counters. Match the site key and exact original text. The current template has 28 source rows because `gene.bypassed` can receive either `Bypassed` or the serialized `Success?`. Preserve format arguments and required joining whitespace. |
| Conversation history | With a valid extension loaded, finished replies reuse the corresponding pages from the active native pack. The entire original reply is used if any page is unavailable. The current reply uses the pages already displayed by the game. Speaker names in history still require a display binding. |

The game discovers packs in `Application.persistentDataPath/Languages` through the normal language menu. Set the target pack's `language`, `code` and `display_name` independently in its manifest. Keep the native format and the single shared runtime. ExtraText adds the root ZIP entry `ThrustExtra-0.8.3.tsv`, limited to 4 MiB. A populated row with an exact match takes precedence. An absent, rejected or nonmatching entry leaves the native or built-in result. Loading a different pack or reverting to the built-in language clears the previous extension state.

## New locale checklist

1. Confirm the build and active source hashes. Reuse the [source recipe](english-0.8.3/README.md), the existing [special-case source registry](../SiteForMods/data/games/project-thrust/glossary-review/special-cases.json) and the approved glossary for the target language. Bind all relevant scenes to the shared inventory before making target-language decisions.
2. Keep authored wording in locale-owned files. For draft JSONL, use `id`, `source_sha256` over the original UTF-8 field value, and `translation`. Run the existing draft verifier from the project root.

   ```sh
   uv run --no-project --python 3.12 python -B english-0.8.3/inventory.py \
     english-0.8.3/export/source-current --verify-draft path/to/draft.jsonl
   ```

   Use `--verify` with an edited copy of the serialized JSONL when working with that interchange format. This compares protected values across the full object set. The pack builder also compares the protected projection after applying the draft.

   Count exact source IDs across the draft and the existing display routes. In Private 0.8.3, account for `level1:120:autoWinText` through the exact `gene.bypassed` and `Success?` pair in ExtraText. The same site also takes `Bypassed` from another source. Count serialized options once when their authoring and index paths differ by a redundant container segment. For instance, the authoring ID `level0:2738:m_Options[i].m_Text` matches the index ID `level0:2738:m_Options.m_Options[i].m_Text`. Check the same asset, component, option index, source value and hash before reconciling them.

   Record wording for unbound fields with the original ID and hash. Record preserved fields with the reason from the source index or the UI hierarchy classification. The [Russian coverage receipt](ru-0.8.3/README.md#покрытие-исходного-индекса) shows the original partition for this version.

3. Use [pack.py](english-0.8.3/pack.py) with the locale's authored JSONL, `extra-ui.tsv`, current export, original assembly and matching ExtraText packer. Supply the manifest language, code and display name explicitly. The builder checks exact source IDs and hashes, uses the native exporter for graph TXT, validates the UI table against `Patcher.dll ui-template`, and adds a choice row for each original labelled choice. It compares the assembled ZIP's lookup dictionaries with the authored bindings and leaves unbound drafts out of the archive. See the [Russian build command](ru-0.8.3/README.md#сборка-langpack) and the [ExtraText recipe](extra-text/README.md).
4. Use `Patcher.dll check-bindings` on the original assembly to check the shared IL hooks in memory. Use `strings`, [the literal classifier](english-0.8.3/classify_literals.py), and [the UI hierarchy inspector](english-0.8.3/inspect_ui.py) when tracing additional consumers. Fix missing bindings in the shared adapter and validate any affected locale results against the changed source or tooling.
5. Run the locale's authorized acceptance checks on the actual Windows payload. Verify menu selection, fallback to English, the three `CarlaStudy_Node_17` choices with one destination, choice expiry, multiline dialogue, player-name insertion, history, minigame counters and save captions. For each script and font role, verify glyphs, wrapping, clipping and advancement at game sizes. Use [the font inspector](english-0.8.3/inspect_fonts.py) for static evidence.

## Known limits and regression references

- The native preview leaves 61 control-only dialogue nodes to the engine and omits another 18 nodes with multiline, colon-handling or duplicate-name issues. Keep them in coverage accounting. Use the original IDs from the coverage receipt when developing the missing shared bindings.
- The three differently labelled choices in `CarlaStudy_Node_17` witness the destination-key collision. An unfiltered choice index and an exact source value identify each correctly. The two `gene.bypassed` originals witness a different condition. One UI site can legitimately consume multiple originals.
- Use the captured fused tag occurrences to check parser changes. The draft verifier rejects removal of `<vslow` from `<vslow<i>`, moved player-name tokens across pages, and newlines that cannot round-trip through native graph syntax.
- The Windows run, historical speaker labels, some multiline credits, and static labels in newly loaded minigame scenes still have pending verification or bindings. The code inventory and UI hierarchy identify their consumers. Static metadata and synthetic packs establish parser and binding behavior only.
- The [shared media case registry](english-0.8.3/media-cases.json) records OCR leads and source object IDs for future image localization. It covers findings such as the map pointer, surf instructions and calendar variants. Media review and authoring scope are recorded per locale. OCR of sampled frames is discovery evidence.
