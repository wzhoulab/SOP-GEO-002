# Stage B method amendment 05: exact same-model platform context

**Status:** Frozen before reference revision 02 final rebuild and audit.

**Boundary:** This amendment clarifies only how the frozen short-read technology axis reconciles an otherwise identical model name. It does not change the accepted scientific contract, technology definition, source authority, task identity, or the exact GEO `GSM→SRX` relationship requirement.

## Rule

An exact official SRA EXPERIMENT record may state its instrument model under the `PLATFORM/ILLUMINA` XML parent. An exact ENA `read_run` row may state the same experiment's `instrument_model` together with `instrument_platform=ILLUMINA`. Those official parent fields establish the platform family for that exact experiment.

If a current GEO Sample record on the same qualified `GSE→GSM→SRX` decision unit gives the identical instrument model, its otherwise unqualified model text may be reconciled to that exact experiment's platform context for classification. Model equality is literal after trimming, case-folding, collapsing whitespace, and removing only a leading `Illumina` prefix. The GEO source value remains unchanged and is not presented as independently platform-qualified.

This reconciliation applies only when the current GEO `Sample_relation` supplies the exact unit edge and the SRA/ENA model source is attached to that same SRX. A sibling SRX, another GSM, a Series-level model, a similar model name, or an unlinked archive fact cannot supply context. A different, ambiguous, long-read, or non-sequencing model remains in the existing conflict logic.

## Verification

The builder and independent verifier implement separate model matching. Review fixtures cover an exact GEO/SRA/ENA model match, a different unqualified GEO model, a multi-SRX GSM with an unscoped model, a long-read conflict, and no exact SRA/ENA platform context. The raw source strings and exact SRX relation remain in the candidate evidence.
