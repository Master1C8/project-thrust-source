# Japanese text draft for Project T.H.R.U.S.T. Private 0.8.3

This checkpoint covers direct translation from the Windows Private 0.8.3 English export in the canonical checkout. The selected locale is `ja`. Authoring used `gpt-6.2-sol` at high reasoning through OpenAI, confirmed in the active session metadata.

| Stage | Current evidence |
| --- | --- |
| `scope` | Japanese text authoring and deterministic validation only. The pinned `68722c38f288e18a0d9520da9c0cfbcde15d7074` baseline is an ancestor of canonical `main`. |
| `probe` | Runtime feasibility and rendering unverified under the text-only scope. |
| `source` | The active index, extraction receipt, exact protected projection, 20 registered scene groups and 28-row ExtraText template are pinned in [source-pins.json](source-pins.json). The index and protected projection were also recomputed from the extracted English assets. |
| `glossary` | VN Revival's `glossary work project-thrust ja` found 212 matching IDs in source order with no missing, extra, or empty entries. `glossary check` confirmed the canonical English fingerprint. The Japanese layer and its author review matched the specified glossary revision. |
| `translate-edit` | Complete. 11,359 of 11,359 eligible occurrences have source-bound wording, including 11,358 JSONL records and the `Success?` ExtraText binding. All 276 pending-binding fields have draft wording separately. |
| `editorial` | Partial author review. Full semantic audit and independent review are pending. |
| `resources`, `package`, `runtime`, `screenshot-upload`, `screenshot-review` | Not run. Work was authorized for text and static checks only. |
| `delivery` | Integration pending. There is no Japanese commit. Cooperative exclusive ownership of the shared index was not established. The draft remains unstaged. |

## Verified checkpoint

[static-verification.json](static-verification.json) records the validated draft hashes and missing counts by graph. The full eligible-coverage gate passed. Full coverage includes dialogue, choices, interface, inventory, contacts, gallery hints and all registered cases. The 20 registered groups account for 278 eligible fields, four pending dialogue fields and six pending speaker fields. Their other referenced fields remain protected or anonymous.

The static verifier checks source hashes, stable IDs, binding eligibility, placeholders, markup and page boundaries through `inventory.py --verify-draft`. The locale verifier also checks exact whitespace at the start and end of each page in the bound and pending-binding JSONL. It reconciles the ExtraText TSV against the 28 ordered source rows and compares its format arguments and joining whitespace. `level1:120:autoWinText` is covered through the exact `gene.bypassed` and `Success?` pair. `Bypassed` is a separate original at the same binding.

The pending-binding set is checked against the source IDs and hashes of the established coverage example, including the two time-format labels with canonical option paths. The exact protected projection matches across all 11,200 serialized objects after applying the written bound JSONL in memory. The indexed unchanged fields comprise 3,043 protected values, 21 anonymous labels, 149 diagnostic strings, 34 runtime-populated defaults, 18 names or symbols and three initial language-menu options.

```sh
uv run --no-project --python 3.12 python -B ja-0.8.3/verify.py
```

The full eligible-coverage gate was run without `--checkpoint`. The exact missing eligible ID set is empty. Its LF-delimited fingerprint is in the receipt.

## Author review and delivery

[Author review](author-review.md) records the packet decisions and [correction evidence](author-corrections.jsonl) records source-bound wording repairs. All remaining dialogue and choice packets are complete, including Zhara’s booth and detention paths and Roxy’s filming paths. The source-bound draft is saved in the canonical Japanese directory. Independent editorial review and integration remain pending. Runtime and visual verification were not run.
