# T.H.R.U.S.T. Private 0.8.3 Czech text

The [Czech JSONL](special-scenes/czech.jsonl) contains 11,358 source-bound records. [ExtraText](extra-ui.tsv) contains all 28 rows for 27 sites. The exact gene.bypassed and Success? pair covers the remaining indexed field, level1:120:autoWinText. The Bypassed row has its own Czech value.

[Pending-binding drafts](pending-bindings/) cover 276 additional player-facing fields. Their [author review](pending-bindings-author-review.json) lists the binding status and 81 intentionally source-identical values. These drafts are separate from the active Czech JSONL.

| Indexed coverage | Occurrences |
| --- | ---: |
| Text with a confirmed source binding | 11,359 |
| Authored text pending binding verification | 276 |
| Protected indexed fields | 3,043 |
| Original anonymous ??? labels | 21 |
| Engine diagnostic labels | 149 |
| Initialized interface defaults | 34 |
| Product names, credits and control symbols | 18 |
| Initial language-list options | 3 |
| Total | 14,903 |

The [completion receipt](text-completion-receipt.json) identifies the source and glossary fingerprints, author evidence and verification results. The [static coverage receipt](static-coverage.json) gives exact IDs for the reconciled fields. The 593 contextual draft packets and their author reviews remain in [draft-packets](draft-packets/). The active JSONL includes their 99 verified author corrections in source index order. [Special-scene decisions](special-scene-decisions.md) record Czech treatments for the 20 registered groups.

The official inventory verifier passed for the 11,358 records and for the 11,359-field union with Success?. The protected projection matched byte for byte across 11,200 serialized objects in a text-only in-memory comparison. Static binding checks covered 1,067 choice occurrences, 13,859 native dialogue pages, 1,040 native choice keys, 359 native UI keys and 428 gallery hints across 78 keys.

Author review is recorded. Independent review and verification of the 276 pending bindings remain pending. Windows feasibility, runtime and visual checks were unrun. The Czech files are in the canonical checkout for the coordinator's scoped integration.
