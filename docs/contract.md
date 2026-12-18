# Inspection score contract and evaluation

CSV input is one prediction observation per inspection ID. Reinspection uses a new ID. Header names are case-sensitive.

| Field | Required semantics |
| --- | --- |
| inspection_id | Nonempty unique observation identifier |
| part_id | Physical part identity |
| station | Inspection station identifier |
| variant | Product or finish variant |
| model_version | One model version per selected split |
| split | Split identifier, default test |
| score | Finite number 0–1, larger means anomalous |
| label | good, defective, unknown or blank |
| latency_ms | Measured duration in milliseconds |
| evidence_ref | Optional image or evidence identifier |
| policy_version | Optional input context, output policy is authoritative |

JSON policy specifies version, review_at, reject_at, review_capacity, deadline_ms. Capacity applies to the entire evaluated window. Review threshold is inclusive and reject threshold takes precedence. Missing score, invalid timing and missed deadline route to error, which consumes review capacity. Duplicate IDs, invalid labels, mixed model versions and empty selected data fail the run.

The evaluation reports defective passes divided by all verified defective observations and good rejects divided by all verified good observations. An error or an unresolved review is an exception, and the counts are not final quality decisions. Unknown labels are counted separately. Wilson 95% intervals are nominal for independent Bernoulli observations; repeated captures or clustered parts require a grouped uncertainty analysis. Small test samples cannot establish very low production escape rates. Sample prevalence must not be assumed to equal production prevalence.

P50 and p95 use nearest rank of reported valid durations. A missing duration is excluded from the percentile and included as an error. The image scorer measures only its scoring computation, after loading and resizing the image. Camera acquisition, transport and operator handling require separate measurement.

For external models, freeze model, preprocessing and thresholds on training and calibration data, then evaluate an independent test slice. Retain source data provenance with input file hashes, actual device and runtime version.
