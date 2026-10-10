# Stage B method amendment 06: explicit bulk organ transcriptome wording

**Status:** Frozen before reference revision 02 final rebuild and audit.

**Boundary:** This is a narrow phrase interpretation for the already accepted bulk-observation axis. It does not expand the accepted biological unit, convert cell-resolved data into bulk data, or change any TARGET/NON_TARGET/UNRESOLVED semantics.

## Rule

The explicit construction `bulk <named organ/tissue> transcriptomics` is a bulk declaration when that clause is assigned under amendment 04 to the exact complete current roster. The applicable names in this revision are liver, kidney, lung, heart, brain, spleen, muscle, placenta, intestine, tissue, and organ.

The phrase supplies only the bulk declaration. The exact member still needs direct material and preparation evidence, and any same-unit single-cell, nucleus, spatial, or contradictory method evidence retains the frozen conflict behavior. The complete `GSM→SRX` edges and exact SRA/ENA facts remain required by the common-Series scope rule.

## Case

This wording is applied to the exact current `GSE225266` title “Bulk liver transcriptomics from control and TPN-fed neonatal pigs.” All ten current GSMs directly declare `Liver`, RNA-Seq, and RNA extraction/preparation; each has one exact GEO SRX relation, and the matching exact SRA/ENA records are concordant. The title is assigned only to those ten reviewed units in `common_series_scope.tsv`.
