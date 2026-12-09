# RFC: Tactile evidence across a context-bound handoff

Status: implemented as an experimental version 2 conformance extension. 2026-12-08.

See [the implementation and conformance guide](handoff.md).

## Motivation

A signed contact/pattern report acquired for one interaction must not satisfy a different agent action. A tactile report is evidence of the reported observation within its sensor assumptions, not proof of identity, physical consent, proximity to a visual marker or authority.

## Proposed change

Add a versioned conformance profile aligned with the [umbrella RFC](https://github.com/ketanbj/open-modality-trust/blob/research/context-bound-handoff-20261208/docs/rfc-context-bound-handoff.md). Use a verifier-issued tactile challenge with its own unpredictable nonce, exact action digest, shared interaction ID and composition profile digest. Bind the full expected challenge and trace to the signed report. Appraise the trace/pattern using the existing tactile validation rules; no new guarantee is inferred from sharing an interaction ID with a visual proof.

Keep the single-modality profile intact; introduce explicit versioning if the current signed envelope cannot represent the extra binding. Separate owner authorization from the observation. The shared verifier determines whether both modality legs and the grant permit one atomic local receipt.

## Tests and evaluation

- A fresh, correctly signed tactile report satisfies its own leg of a valid conjunction.
- Reject wrong pattern, altered trace, stale challenge, issuer substitution, changed action/purpose and a report spliced from another interaction.
- Reject reuse after a successful paired receipt, cross-slot substitution, missing sight evidence and downgrade to a tactile-only grant decision.
- Simulate revocation and concurrency at the shared commit boundary; failed attempts must not consume a valid tactile challenge by themselves.
- Preserve existing tactile regressions and prior measured artifacts. Record trace size, appraisal time and added acquisition cost separately.

Coordinate after the shared profile is agreed. The experimental predicate tests logical evidence composition only, not physical correspondence or external effects.
