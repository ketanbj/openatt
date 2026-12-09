# Context-bound tactile conformance

`openatt.handoff.respond` signs version 2 tactile evidence for the experimental
sight AND tactile predicate in `modality_trust.composition`. The verifier selects
the composition profile for the exact action, business audience, policy version,
required modalities and permitted assumptions. Its stored challenge set gives each
leg a distinct unpredictable nonce under one interaction ID and profile digest.
The response signs the full tactile challenge and bounded force/time samples.

```python
from modality_trust.composition import CompositionGateway, grant
from openatt import simulate
from openatt.handoff import respond

# Configure the gateway with distinct display/controller keys and an owner key.
challenge_set = gateway.challenge_set(action)
tactile_challenge = challenge_set["challenges"]["tactile"]
# Generated samples are for local demonstrations only.
samples = simulate(tactile_challenge)
tactile_evidence = respond(controller, tactile_challenge, action, samples, now=now)
permission = grant(owner, gateway.profile(action), now=now)
gateway.register_grant(permission)
receipt = gateway.commit_composition(
    {"sight": sight_evidence, "tactile": tactile_evidence},
    permission, action, challenge_set["interaction_id"],
)
```

Obtain `sight_evidence` from `openast.handoff.respond` for the sight challenge in
that exact set. Install compatible OpenModalityTrust core and OpenAST sources;
see each repository's context-bound handoff implementation. The original
`openatt.respond` remains the single-modality version 1 entry point. Version 2
uses its own signature domain and cannot supply or consume a version 1 grant.
Unknown challenge/envelope versions fail closed.

The trusted controller must capture samples after receiving the challenge. The
existing integer units, bounds, gap/debounce checks and public eight-bit pattern
are unchanged. The gateway repeats tactile appraisal, independently appraises
sight evidence and keeps guarantees indexed by modality. Neither sharing an
interaction nor matching the public pattern establishes physical correspondence,
truthful sensing, toucher identity, proximity or human consent. Permission comes
from the separate owner's profile-bound grant.

The shared SQLite transaction rechecks the exact stored challenge set, action,
profile, policy version, expiry, current revocations and one-use state. A valid
pair produces one local receipt and consumes both challenges plus the grant.
Failure consumes none; concurrent attempts can produce at most one receipt.
Remote effects and actuators are outside this transaction guarantee.

## Conformance and separate measurements

`tests/test_tactile_handoff.py` exercises the following preregistered adapter cases:

| Case | Expected result |
|---|---|
| Fresh pair and owner permission | One receipt with modality-indexed guarantees |
| Wrong pattern, malformed/altered trace, substituted issuer/resource | Denied; valid pair remains usable |
| Wrong nonce, interaction or profile, unsupported version | Denied; valid pair remains usable |
| Changed action, principal, purpose or arguments | Refused before signing |
| Expired or version 1 challenge at version 2 signer | Refused before signing |
| Spliced interaction, missing sight, cross-slot tokens | Denied; valid pair remains usable |
| Single-modality evidence/grant at paired commit | Denied; conjunction cannot be weakened |
| Conjunction grant at tactile-only commit | Denied; conjunction remains usable |
| Controller revocation | No receipt or partial challenge/grant consumption |
| Receipt storage failure | All consumption rolls back; retry succeeds |
| Eight concurrent submissions | Exactly one receipt |

The shared core suite additionally covers transaction rollback, policy changes,
expiry/revocation between appraisal and lock acquisition, restart and strict typed
reference decisions. OpenAST tests its own visual acquisition boundary. The
adapter's sight fixture is an explicitly synthetic signed statement.

Run checks from the repository root with a compatible shared core and OpenAST
installed:

```sh
make test
make lint
make check-docs
make verify-evidence
python scripts/benchmark_handoff.py --trials 20 --output output/handoff/run-1.json
```

The new benchmark requires a fresh path in ignored `output/`; it never replaces
the recorded v1 report or publication artifacts. It records trace/sample size,
evidence size, generation time, signing plus appraisal time, independent appraisal
time, signature verification time and generated trace duration separately for
v1/v2. Acquisition accounting records the policy-required modality counts and extra
tactile acquisition over a sight-only baseline; the tactile benchmark does not
perform a sight acquisition. The report records platform, cryptography version and
shared-core source hashes alongside the adapter hashes. Generated trace duration is simulated sample time, not a
hardware acquisition latency measurement. No keys, grants or full evidence tokens
are written to the report. Processing costs describe only the new local run.
