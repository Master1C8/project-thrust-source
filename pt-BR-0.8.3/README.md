# Project T.H.R.U.S.T. Private 0.8.3 · Brazilian Portuguese

The text draft is complete against the pinned Windows English extraction. [inputs.json](inputs.json) records the source, protected projection, approved 212-entry glossary, workflow references and verified OpenAI `gpt-6.2-sol` high selection. The continuation recovered 8,469 source-bound records, then authored the remaining 2,889. No eligible packet remains.

| Check | Result |
| --- | --- |
| Eligible fields | 11,359 of 11,359, including 11,358 unique source-bound JSONL records and one ExtraText binding |
| Pending-binding fields | 276 of 276, recorded separately |
| ExtraText | All 28 exact source rows, including both `gene.bypassed` source pairs |
| Choice bindings and native UI keys | 1,067 choice bindings and 359 consistent native UI keys |
| Protected and retained fields | 3,268 exact indexed values and 11,200 serialized objects in the matching protected projection |
| Review | Author pass complete. Independent editorial review pending. |
| Runtime and visual verification | Not run |
| Git integration | Pending cooperative shared-index ownership |

## Reproduce the static checks

From the project root, run:

```sh
uv run --no-project --offline --python 3.12 python -B pt-BR-0.8.3/verify.py --require-complete --receipt
```

The checker applies the authored JSONL in memory, compares the complete protected projection, checks exact sets and consistent display keys, and runs the shared `inventory.py --verify-draft` against the active export. It also checks the exact ExtraText template, page padding and separators, and the source IDs and hashes of the 276 pending-binding fields. The [static receipt](static-check.json) binds the latest successful run to each draft file and the ExtraText table. The pending tables use the active inventory's full dropdown paths. The two format options are equivalent to the shorter Russian baseline IDs by component, option index and exact source hash.

The [ExtraText table](extra-ui.tsv) retains both `gene.bypassed` inputs. The `Success?` row supplies the translation for `level1:120:autoWinText`. All 28 rows were checked against the saved source-revision template. Height notation and AM/PM preserve the original conventions.

## Author review

- The 20 registered cases account for 342 distinct indexed fields. The authored portion has 278 eligible and 10 pending-binding fields. Forty-six control or player-name fields and eight anonymous labels retain the source.
- Both TheraSci waiver occurrences share the same wording. Studies 001–003 retain the specified names and keep loss of lucidity attached to the correct participant. The three Carter options are separately authored despite their shared destination.
- The NPCF and MalO calls keep the unidentified speaker label. The MalO text retains the source's ordered combining marks, and the brief escape label is “Soltar-se.” The hooded figure, the anonymous police caller, and the MalO voice remain distinct.
- “Cam, o Carneiro” uses the approved alliteration. “Sr. E” preserves the link to Melony E. “Lontra” and “urso” keep the animal and body-type readings where relevant. The prologue's hormone joke makes the moan explicit, and “sair da casca” carries the squirrel follow-up. In Emma’s invitation, “percevejo eletrônico” preserves the insect-versus-listening-device misunderstanding.
- The box cutter, hand marks and disputed timing retain their witnesses and locations. The defense's plea offer and the jury's verdict remain separate.
- All 428 gallery hints use 78 consistent display-key translations. All indexed inventory, map labels, tooltips and contact profile or hint fields with known bindings are drafted. Dialogue and choice text also have complete indexed coverage.
- The 3,268 retained fields include 3,043 protected player-name or auto-advance controls, 21 anonymous speaker labels, 149 engine diagnostics, 34 populated-at-runtime defaults, 18 names or symbols, and 3 runtime-supplied language options. The 233 source-identical authored values were reviewed by distinct string. They include proper names, short reactions, Spanish dialogue, and labels that already read correctly in pt-BR such as “Hospital”, “Sauna” and “Continue...”.
- Carla's spoken request to continue at `CarlaSex_Node_25` and the connected narration at `CarlaSex_Node_27` conflict in English. The translation follows her direct request and renders the later narration as “implorando pra você não parar”.
- In Dana's hospital scene, “o bebê” and “a criança” retain the source's unspecified sex. Mercedes keeps her Spanish interjections. Bridgette's callback to the driving scene uses the established “babaca”.
- Author review was performed in scene packets and included a final comparison of padding, separators and source-identical text. Independent editorial review remains pending.

## Integration

The verified locale files are in the canonical checkout on `main`. At delivery the branch pointed to `f1b7309b09fe33fb82aca6c997ab6e23812f13ce`, one commit after the requested baseline. The pinned inputs matched. The ten workers share this checkout. Integration is pending cooperative exclusive ownership of the Git index across staging, staged-diff inspection, commit and verification.
