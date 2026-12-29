# Polish text localization for Private 0.8.3

## Completion status

The canonical `pl` layer is pinned at SiteForMods revision `75a1a8ce072b86e45add8e580ef134a3c7bf9d0a`, SHA-256 `daad4a7142a84e9f74f3968856f0a19fecb176501e6b85f80914f6c7a392d791` over sorted compact UTF-8 JSON. `./vnrevival glossary work project-thrust pl` reported all 212 IDs in source order. The English CLI fingerprint and game source pins below still apply. The [follow-up review](../../SiteForMods/data/games/project-thrust/glossary-review/pl.md#standard-localization-follow-up) has SHA-256 `3cc02f3136872a002e163dbb3ce5f90d2ce66f3ea0aaaf0cae0e42edb4ec4d0c` and records two complete passes in both dimensions, 25 corrected entries and 120 entries rechecked in each layer. The [editorial receipt](../../SiteForMods/data/games/project-thrust/glossary-review/pl-0.8.3-editorial-receipt.json) has SHA-256 `fd8bb699d6b9aad3ea17d075d5e9f75c1d0c4695361f1a62419c27e00827f1c3`.

The working glossary was loaded after verifying SHA-256 `7771affb1e4c71da6e2aa82505d804b40df4c067f88699768387de6aa9f76c61` at `/Users/antonkrutov/.codex/tmp/thrust-pl-glossary-fftk0hto/working-glossary.txt`. Active session metadata confirmed OpenAI `gpt-6.2-sol` at high reasoning.

Polish text covers all 11,359 eligible occurrences. [The JSONL draft](special-scenes/) contains 11,358 records, including 9,508 dialogue fields, 1,067 indexed choices and 428 gallery hints. [ExtraText](extra-ui.tsv) contains all 28 source rows. The exact `gene.bypassed` and `Success?` pair supplies `Sukces?` for `level1:120:autoWinText`. The separate `Bypassed` row supplies `Pominięto`. [Pending bindings](pending-bindings/) contains all 276 required fields, including 90 dialogue fields, 66 contact fields, 118 interface labels and two time-format options.

Both `english-0.8.3/inventory.py --verify-draft` against the active export and `uv run --no-project --python 3.12 python -B pl-0.8.3/check_text.py check --complete` passed. The stock verifier received the locale's 341 draft files concatenated in filename order. The locale check established exact ID coverage and source hash matches, preserved tags, controls, page boundaries, placeholders, line breaks and padding, and reconciled UI lookup keys and ExtraText source pairs. Applying the eligible JSONL in memory reproduced the pinned protected projection across 11,200 serialized objects. [The completion record](checkpoint.json) stores the verified counts and final content hashes.

The 14,903 source IDs reconcile as 11,359 eligible occurrences, 276 fields with pending bindings, 3,043 protected values and 225 intentionally unchanged values. The 21 anonymous `???` labels remain in that unchanged set. Within the authored files, 152 eligible JSONL values, 81 pending-binding values and four ExtraText values equal their source text. These are names, established terms and UI labels, Spanish cues, vocal sounds, punctuation or measurement and clock formats. The 20 registered cases account for 342 distinct IDs, including 288 authored fields, 46 protected fields and eight unchanged anonymous labels.

## Author review

The author reviewed Polish wording alongside the English scene packets, including choice responses and local speaker reveals. The final pass reconciled identical source and Polish text and checked selected high-risk cases. It confirmed the separate Morse and laboratory investigations, the competing accounts of the knife's location, the Folger adoption reveal, the anonymous MalO and NPCF speakers, Mercedes's Spanish switches, and the same-destination Carla quiz choices. `Pan E` and `Cam... <i>Baran</i>?` follow the approved glossary. Four embedded line breaks in pending dialogue were restored during the final check. The English source and binding metadata remain the authority for those unbound lines.

Independent review is pending. Runtime and visual verification were not run. No game or package was built. Canonical `main` integration is pending because cooperative exclusive ownership of the shared Git index was unavailable. All completed files are in the canonical checkout.

## Initial preflight status, superseded at the glossary gate

Source preflight passed. The glossary layer matches the owner-pinned revision and is structurally complete. The documented standard-localization editorial readiness gate is pending. Polish game text authored so far is 0 of 11,359 eligible occurrences and 0 of 276 fields with pending bindings.

The [Polish review](../../SiteForMods/data/games/project-thrust/glossary-review/pl.md#polish-glossary-review) records one source-fidelity read and one Polish-language read across 212 entries. The [standard review contract](../../SiteForMods/tools/codex-skills/shared/GLOSSARY-REVIEW.md#required-coverage-and-honest-acceptance) requires both dimensions and concept-use coverage in each of two complete layers. The pinned revision provides no additional Polish coverage receipt that closes the gap. The active task’s approval identifies the glossary to use. Editorial evidence for both layers is still required by the task’s documented readiness check.

## Pinned inputs

Windows Private 0.8.3, English to Polish (`pl`). Active session metadata recorded `gpt-6.2-sol` with `high` effort before source inspection. The canonical checkout was on `main` at `f1b7309b09fe33fb82aca6c997ab6e23812f13ce` during preflight. Its only commit beyond the supplied baseline `68722c38f288e18a0d9520da9c0cfbcde15d7074` added shared task records.

| Input | SHA-256 |
| --- | --- |
| `english-0.8.3/export/source-current/translation-index/units.jsonl` | `4b0f4c9140d076f0f4356992c9c2d278a16eeb78e4f77bab2dbf0c3d534f2ed5` |
| `english-0.8.3/export/source-current/coverage.json` | `2c9c64f850faa2dc020daa77b88ee539bb8f91d1ef64c771f5834b42cd33f2bf` |
| `english-0.8.3/export/source-current/translation-index/preserve-exactly.jsonl` | `703c9b951847de0753f322fb3f5cc9a767201c5cba332e07fd2d1d2fb8fc2aa0` |
| `english-0.8.3/export/source-current/translation-index/case-units.json` | `f9f9f753da652d1b22db8a9984f4aeef0f12d9230fc03bb861c0441fbac9f47f` |
| `english-0.8.3/export/source-revision/translation-index/ui-template.tsv` | `6b2aab88d0e8b8c025ea52118c2a21247f4edbeeb1d953fbcf9954b8481bba22` |
| Canonical English glossary, CLI fingerprint | `3f902d9b63d647fc24904bfbc6d1ca8ee584bb17581d15d9600126e41a7a30a1` |
| Canonical `pl` glossary layer, sorted compact UTF-8 JSON | `2453062c0bb8dfd3c4141a02574304db910c344a6869cff91e40ba2421b52288` |
| `glossary-review/pl.md`, file bytes | `0a2ef86532d76613c57488fc47aba9a7a653731321cbcd4e86be6f12d2404b99` |
| `glossary-review/special-cases.json`, file bytes | `203f9bf38617b10138bb02db11577dbc4d3e8eadf0db1399bd4411aa10f3d06b` |

SiteForMods files match `ff6272358927ba75815558827e257f9ddfc2168e`. `./vnrevival glossary guide`, `./vnrevival glossary work project-thrust pl`, and `./vnrevival glossary check` completed. The work command reported 212 entries in identical order, with zero missing, extra, or empty entries.

## Static preflight

- Recomputed the English index and protected projection with `inventory.create_inventory` from the existing export. Both matched the pinned files byte for byte. The index contains 14,903 unique IDs and the projection covers 11,200 serialized objects.
- The source index marks 11,359 fields editable. The expected Polish draft has 11,358 JSONL records. The remaining field, `level1:120:autoWinText`, maps to `gene.bypassed` and exact text `Success?`. The complete saved ExtraText source template contains 28 unique pairs and matches the source columns of the Russian format reference. It includes both `Bypassed` and `Success?` at that site.
- Checked the 276 pending source IDs and hashes against the Russian format reference without using its translated text. The source partitions were 90 dialogue fields, 66 contact fields, 118 TMP labels and two time-format options. The two time-format IDs matched after reconciling the redundant `m_Options` container segment.
- The remaining index fields are 3,043 protected values and 225 intentionally unchanged values. The unchanged set includes 21 anonymous `???` labels, 149 diagnostic `Text` fields, three initial language options and 52 other retained UI values.

`translate-edit` is blocked on glossary editorial evidence. `inventory.py --verify-draft`, author text review and independent review are pending. Packaging, runtime and visual verification were not run. No Git staging or commit took place.
