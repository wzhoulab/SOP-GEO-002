# Candidate correction review

**Scope:** final adjudication review before Owner acceptance. The source method, population, axes, decision thresholds, and projection rules remained frozen. The correction ledger binds each changed exact `(GSE,GSM,SRX)` unit and axis evidence record.

| Identity | SHA-256 |
|---|---|
| Prior internal candidate unit table | `aa06512a859ae265883ca481a4971ddd8a457013fe1dc8bb291baffd4c16a370` |
| Prior internal candidate evidence clauses | `46bc5d362e2186ca77c2f7b35ed326ea36446ce6c9552007f13b1c6fae131617` |
| Final unit table | `b72fa0a553ce0e982cacd28a28d1478220d13337302c99020383357db4b6d965` |
| Final evidence clauses, uncompressed builder payload | `4cc9e68c7791772a8bcdc33f01deda017348ce27627eab095cb033fe2058cac1` |
| Packaged evidence file `evidence_clauses.tsv.gz` | `feaad24eadda2eb7e6fd782109bd7995b61c179589b6e3f4f5d7077c1adcddd5` |
| Final Reference manifest | `82d06410f5cb46a9132600962d22a6d0d3abb53a024196767e554126d8b17158` |
| Row-level correction ledger | `0304e75d7bb2cb2e1462c08b86b83a993d2e89abb0ec05674633cfff5a6d6f2d` |

The first correction class affected 1,627 units. The earlier builder treated a bare GEO `Sample_description = mRNA` as proof of poly(A)/mRNA preparation. Under the frozen rubric, that exact molecule cue is admissible only in `Sample_molecule_ch1`, or when the source explicitly describes library preparation. An RNA-Seq strategy and archive task label confirm the RNA-sequencing task but do not prove a conventional broad library. These units therefore move from transcriptome `TARGET` to `UNRESOLVED`; their source records and the scoped absence decision remain cited in the final evidence table.

Three units received explicit scoped exclusions on the transcriptome axis: one Me-RIP/RIP-Seq affinity-capture branch becomes `NON_TARGET`, and two ChIP-seq branches become `NON_TARGET`. The exact GSM/SRX, source fields, source hashes, former/current axis states, unit states, and evidence clause IDs are recorded in [correction_log.tsv](correction_log.tsv).

Across the combined unit state, 51 units move `TARGET→UNRESOLVED` and 3 move `UNRESOLVED→NON_TARGET`. Final cohort membership and all 39,560 GSM roster rows are unchanged. The resulting final counts are 39/98/863 GSE, 1,698/19,961/17,901 GSM memberships, and 1,698/19,961/17,917 adjudication units for `TARGET/NON_TARGET/UNRESOLVED`.

An independent verifier review against raw GEO and ENA evidence found zero sampled axis disagreements after these corrections. The final reference was regenerated from the frozen source inputs, and a separate second build reproduced its 11 generated reference files byte-for-byte. These checks do not replace formal Owner acceptance.
