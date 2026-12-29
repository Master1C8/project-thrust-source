# Spanish (Spain) text draft

Project T.H.R.U.S.T. for Windows Private 0.8.3. Canonical checkout `/Users/antonkrutov/Desktop/thrust`, branch `main`. Requested baseline `68722c38f288e18a0d9520da9c0cfbcde15d7074`. Start revision `f1b7309b09fe33fb82aca6c997ab6e23812f13ce` adds the locale task records. The thread records `gpt-6.2-sol` with `high` effort and the OpenAI provider. The continuation turn was verified before resuming translation.

## Input fingerprints

| Input | SHA-256 |
| --- | --- |
| `source-current/translation-index/units.jsonl` | `4b0f4c9140d076f0f4356992c9c2d278a16eeb78e4f77bab2dbf0c3d534f2ed5` |
| `source-current/coverage.json` | `2c9c64f850faa2dc020daa77b88ee539bb8f91d1ef64c771f5834b42cd33f2bf` |
| `source-current/translation-index/preserve-exactly.jsonl` | `703c9b951847de0753f322fb3f5cc9a767201c5cba332e07fd2d1d2fb8fc2aa0` |
| `source-current/translation-index/case-units.json` | `f9f9f753da652d1b22db8a9984f4aeef0f12d5470fc03bb861c0441fbac9f47f` |
| `source-revision/translation-index/ui-template.tsv` | `6b2aab88d0e8b8c025ea52118c2a21247f4edbeeb1d953fbcf9954b8481bba22` |
| `translation-index/ui-roles.jsonl` | `00fd53b9e51b62ce558ee0aca7bc61564852a0dbac3ea504f669bba59602880b` |
| SiteForMods `special-cases.json` | `203f9bf38617b10138bb02db11577dbc4d3e8eadf0db1399bd4411aa10f3d06b` |
| Canonical English glossary (CLI fingerprint) | `3f902d9b63d647fc24904bfbc6d1ca8ee584bb17581d15d9600126e41a7a30a1` |
| Spanish glossary layer (sorted compact UTF-8 JSON) | `c0b7a8f96b2f5b79884a4d886ce5b6e46a41cdd08dc3013e9ec970cc19ff160d` |
| SiteForMods `glossary-review/es.md` | `6b3ef7cf12bfba3f06ce4dd93fb16ba4f43e0dc12f3bb440c3823f33b9e9662a` |

Export paths are relative to `english-0.8.3/export/`. Glossary paths are under `SiteForMods/data/games/project-thrust/` at revision `ff6272358927ba75815558827e257f9ddfc2168e`. `./vnrevival glossary work project-thrust es` reported 212 matching ordered IDs and zero empty entries. `./vnrevival glossary check` confirmed the English fingerprint. The approved Spanish glossary review records two author passes.

## Process binding

| Reference | SHA-256 |
| --- | --- |
| `~/.codex/instructions/game-localization-prompt.md` | `d32a7f54b3a0634fb31b1c510249eb219e101076cd41cef140636b435e3bae4e` |
| `~/.codex/instructions/game-localization-audit-workflow.md` | `3fa62673e36744beab611c70ae3720ccbfc15ce39e7443db7cd97dbfeaa9a129` |
| Shared `ROUTING.md` | `75fac761503c8cfdeee6281629fa158ce6661f8acaf02e225cee4a66861aa093` |
| Shared `CHECKPOINT.md` | `fdb88111908321723457532f3e282ac71af8748723db955d6fd21cc3c6ea4712` |
| Shared `EXECUTION.md` | `12f02f44cd1b1ca9c04735fa4e3b0cb16a0983bc8accb61021ff89d637899c11` |
| `LOCALIZATION.md` | `dd03a1037f20f291f5996d57909744f933f972b8cba745711b0d1fe4e771a346` |
| `english-0.8.3/inventory.py` | `cbc6d2cd7c8ee62434ada9c804f4e3d180f9b6d58f70975c6148f379a7f3d997` |
| `english-0.8.3/extract.py` | `0fb231b15052610c3734b9aa2f9c2b9936b5b7a6cda491d41e9fe36fb81d834f` |

Shared references are under `SiteForMods/tools/codex-skills/shared/`. `LOCALIZATION.md` binds the fixed stages to the shared inventory and draft verifier. The owner selected the text-only workflow. The renderer probe was not run. Fonts, textures, pack and installer builds, runtime and visual verification, screenshot upload and review, and publication were not run.

## Text completion

The Spanish (Spain) text draft covers all 11,359 bound occurrences in the pinned English export. The source IDs, original field hashes, and Spanish values are in the locale tables.

| Coverage | Result |
| --- | --- |
| Bound JSONL in `special-scenes/` | 11,358 unique records |
| Bound through ExtraText | `level1:120:autoWinText` via `gene.bypassed` and the exact source value `Success?` |
| ExtraText in `extra-ui.tsv` | All 28 ordered source pairs, including both originals for `gene.bypassed` |
| Wording in `pending-bindings/` | 276 source-bound records. The shared bindings remain pending for 118 TextMeshPro fields, 90 dialogue fields, 66 character fields and 2 time dropdown fields. |
| Excluded from authoring | 3,268 retained values. See the reasons in the verification receipt. |
| Registered special cases | 342 distinct IDs accounted for across 20 cases |
| Choices and gallery | 1,067 labelled choice occurrences at their original indices and all 78 gallery display keys |

The existing inventory CLI passed against the active export and a temporary, source-ordered concatenation of the bound JSONL in the locale directory. The locale completion check passed with zero missing or unexpected IDs, all bound and pending source hashes and exact page padding, the ordered ExtraText table, and a byte-for-byte match of the protected projection across 11,200 objects. Reproduce the [completion receipt](static-verification.txt) with `python3.12 -B es-0.8.3/verify.py` from the canonical checkout.

[Author review](author-review.md) records the in-context review and the decisions that affect voice, branching, and reveal order. Independent editorial review is pending. Runtime and visual verification were not run. No LangPack or installer was built.

Git integration is pending. Ten locale workers share the canonical checkout, and cooperative exclusive ownership of the shared index has not been established. The verified files are in the canonical checkout. The shared index was left untouched.
