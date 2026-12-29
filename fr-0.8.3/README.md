# French localization of Project T.H.R.U.S.T. Private 0.8.3

French text draft for the extracted Windows Private 0.8.3 English source.
The OpenAI thread recorded `gpt-6.2-sol` at high reasoning. [Input fingerprints](inputs.json)
pin the source and template, English and French glossary fingerprints, canonical
glossary revision and reference material. The French glossary readiness check
confirmed all 212 entries in source ID order.

| Deliverable | Verified coverage |
| --- | --- |
| Eligible English text occurrences | 11,359 of 11,359 |
| Source-bound JSONL records | 11,358 of 11,358, in canonical index order |
| Pending-binding text | French wording for all 276 fields, with display bindings pending |
| ExtraText | All 28 source rows, including the exact `gene.bypassed` / `Success?` pair |
| Protected text fields | 3,043 reproduced byte for byte before and after in-memory application |
| Intentionally unchanged fields | All 225 reconciled, including 21 concealed speaker labels |

[Draft](draft.jsonl) contains the combined source-bound records. Its source files
are [the authored packets](special-scenes/). [Pending-binding wording](pending-bindings/)
and the [ExtraText table](extra-ui.tsv) are separate. The `Success?` row accounts for
`level1:120:autoWinText`. The `Bypassed` original has its own row. The pending clock
options use the canonical IDs with the repeated `m_Options` segment.

From the canonical project root, run the text-only verifier:

```sh
~/.local/bin/python3.12 -B -u fr-0.8.3/verify_text.py --complete
```

The verifier passed against the active export using the project's
`inventory.py --verify-draft`. [Verification evidence](verification.txt)
records exact coverage, line breaks, padding, the protected projection and
the glossary checks. [Coverage and file hashes](coverage.json) record the
completed checkpoint. [Remaining IDs](remaining-ids.txt) is empty.
The [shutdown recovery receipt](verification-recovery.txt) records the earlier
recovery check of the 3,066 saved records.

## Review and integration

[Author review](author-review.md) records packet-level editorial decisions and
scoped corrections. The separate full-corpus semantic audit and independent
review remain pending. The working context crossed the project continuation
threshold during authoring. Further semantic review needs a fresh working
context in this thread.

Integration is pending. The draft is saved in the canonical checkout on
`main`, and no exclusive ownership of the shared Git index was established.
No locale files were staged or committed in this turn.

Runtime and visual verification were not run. No package was assembled.
