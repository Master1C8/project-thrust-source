# Thai text localization handoff

Project T.H.R.U.S.T. Windows Private 0.8.3, locale `th`. Text authoring and static validation are complete in the canonical checkout. The Thai paths are unstaged for coordinator integration.

| Surface | Verified coverage |
| --- | ---: |
| Eligible indexed text | 11,359 of 11,359 |
| Source-bound JSONL | 11,358 records in 343 packets |
| ExtraText | 28 exact source rows, including the sole indexed ExtraText binding |
| Draft text awaiting a display binding | 276 records in 33 separate packets |
| Protected source fields | 3,043 |
| Other intentionally unchanged source fields | 225 |
| Total accounted for in the active source index | 14,903 |

The JSONL contains 9,508 dialogue fields, 1,067 choices, 126 contact fields, 428 gallery hints, five inventory names, 149 map labels, 52 location names and 23 tooltips. The remaining indexed field is `level1:120:autoWinText`. It uses the exact `gene.bypassed` and `Success?` pair in [extra-ui.tsv](extra-ui.tsv). The same table keeps the separate `Bypassed` row. All 276 pending records bind to the current source IDs and hashes, including the two clock formats whose earlier template used a shorter field path.

The preservation check compared the pinned projection against 11,200 serialized objects after an in-memory text overlay. The 3,043 protected fields include 2,982 player-name tokens and 61 control-only auto-advance entries. The other 225 unchanged fields comprise 21 anonymous speaker labels, 149 engine diagnostic labels, 34 separately populated UI defaults, 18 product or credit names and control symbols, and three language dropdown defaults. These counts and their ordered ID/source fingerprints are in the [validation receipt](text-validation.json).

The existing `inventory.py --verify-draft` passed on the concatenated indexed JSONL. Static reconciliation checked exact IDs and source hashes, controls, markup, per-page formatting and padding, placeholders, and the unfiltered choice indices. It found no conflicts across 13,859 native page keys, 1,040 native choice keys, and 359 normalized UI keys. All 1,067 extension choice selectors are unique. The three `CarlaStudy_Node_17` choices retain their separate selectors and translations with a shared destination. All 428 gallery hints agree where the English source is identical. ExtraText source columns and row order match the checked-in source declarations and retained template.

[The checkpoint](CHECKPOINT.md) records the contextual English-to-Thai fidelity and native-language author readings by packet. [Special-scene decisions](special-scene-decisions.md) cover 20 registered cases and 366 memberships. The concluding checks included the Martin address and Jeremy/boating speaker distinctions, the bus-stop and Oro Rosso name reveals, the glossary place names, matching UI labels, exact credits syntax and the two gene completion messages. The author reads cover the text stage. Independent review is pending. Windows feasibility, runtime and visual verification are unrun.

The 212-entry Thai glossary matches the integrated SiteForMods revision `00551bb41aab69cfe8eb8d43c59785d23f071b70` byte for byte at the glossary and registry file paths. Deterministic `./vnrevival glossary check` and `./vnrevival glossary work project-thrust th` passed. [The glossary review receipt](glossary-v3-coverage.json) binds both author review layers. The active thread journal confirmed OpenAI `gpt-6.2-sol` at `high` before this turn’s authoring.

| Fingerprint | SHA-256 |
| --- | --- |
| English source unit index | `4b0f4c9140d076f0f4356992c9c2d278a16eeb78e4f77bab2dbf0c3d534f2ed5` |
| English CLI glossary | `356319f68b7430f8d0201d0295d83af7c3e26fc30b7dad6700d006d12e19ada4` |
| Thai glossary, sorted compact UTF-8 | `7d1086d26e13d3f7602bce3fc097a66c27fe78b1563838a5f7e9d0d6981b4090` |
| Special-case registry | `1d2c0412f3a5be5511af624b6d8064a67a80637125f468cf0896a8a23567c724` |
| Concatenated indexed JSONL in filename order | `df6206d5b27fb5925c15345bd3b16ed1f6bd442ae2a67ccba709011e443854c0` |
| Concatenated pending JSONL in filename order | `ed8846a3fd287c89bc62b7b0cc7ed234cb4cfa925c21ba06e66f6a074a7fdab1` |
| ExtraText TSV | `5de024868d6e1dc2b8e377601457e9bd455899b12a87f80d2ce290c991b8563a` |
| Validation receipt | `96cb08e666b50fe0cf8b051402fc6105ff07d6bede55c87e575af3f73d943e61` |
