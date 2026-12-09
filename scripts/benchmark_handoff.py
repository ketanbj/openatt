#!/usr/bin/env python3
"""Separate v1/v2 tactile costs using generated traces and ephemeral keys only."""

import argparse
import hashlib
import importlib.metadata
import json
import platform
import tempfile
import time
from pathlib import Path

import modality_trust.composition
from modality_trust import Action, Signer, canonical
from modality_trust import verify as verify_v1
from modality_trust.composition import CompositionGateway, verify

from openatt import respond as respond_v1
from openatt import simulate
from openatt.handoff import respond
from openatt.protocol import appraise

ROOT = Path(__file__).resolve().parents[1]


def measure(trials: int) -> dict:
    controller = Signer.generate("synthetic-controller")
    action = Action("agent", "record", "fixture/1", "handoff-measurement", {})
    rows = []
    with tempfile.TemporaryDirectory() as directory:
        gateway = CompositionGateway(
            str(Path(directory) / "state.sqlite3"),
            audience="backend",
            attesters={"tactile": {controller.issuer: controller.public_key}},
            delegators={},
            clock=lambda: 1000,
        )
        for trial in range(trials):
            challenges = {
                "single-modality-v1": gateway.challenge(action, "tactile"),
                "context-bound-v2": gateway.challenge_set(action)["challenges"]["tactile"],
            }
            for profile, challenge in challenges.items():
                started = time.perf_counter_ns()
                samples = simulate(challenge, seed=trial)
                generation_ms = (time.perf_counter_ns() - started) / 1e6
                responder = respond_v1 if profile == "single-modality-v1" else respond
                started = time.perf_counter_ns()
                evidence = responder(controller, challenge, action, samples, now=1000)
                signing_appraisal_ms = (time.perf_counter_ns() - started) / 1e6
                observation = {"profile": "contact-pattern-v1", "resource": "fixture/1", "samples": samples}
                started = time.perf_counter_ns()
                appraise(observation, challenge, action.document)
                appraisal_ms = (time.perf_counter_ns() - started) / 1e6
                verifier = verify_v1 if profile == "single-modality-v1" else verify
                started = time.perf_counter_ns()
                verifier(evidence, {controller.issuer: controller.public_key}, "tactile-evidence")
                verify_ms = (time.perf_counter_ns() - started) / 1e6
                rows.append(
                    {
                        "trial": trial,
                        "profile": profile,
                        "accepted": True,
                        "trace_samples": len(samples),
                        "trace_bytes": len(canonical(samples)),
                        "evidence_bytes": len(evidence),
                        "generated_trace_duration_ms": samples[-1][0],
                        "generation_ms": generation_ms,
                        "signing_appraisal_ms": signing_appraisal_ms,
                        "independent_appraisal_ms": appraisal_ms,
                        "signature_verification_ms": verify_ms,
                        "tactile_acquisitions": 1,
                    }
                )
    return {
        "profile": "openatt-context-bound-handoff-v2",
        "scope": "generated traces; no sensor hardware, physical association or human consent evaluation",
        "clock": "synthetic verifier seconds; perf_counter_ns for processing costs",
        "environment": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "cryptography": importlib.metadata.version("cryptography"),
        },
        "trials": trials,
        "observations": len(rows),
        "acquisition_accounting": {
            "basis": "required modality count from policy; this tactile-only benchmark does not acquire sight",
            "single_modality_baseline": 1,
            "sight_and_tactile_conjunction": 2,
            "added_tactile_acquisitions_over_sight_only": 1,
            "physical_acquisition_latency_ms": None,
            "note": "Trace duration describes simulated sample time, not measured hardware latency.",
        },
        "source_sha256": {
            relative: hashlib.sha256((ROOT / relative).read_bytes()).hexdigest()
            for relative in ("src/openatt/handoff.py", "src/openatt/trace.py", "scripts/benchmark_handoff.py")
        },
        "shared_source_sha256": {
            name: hashlib.sha256(
                (Path(modality_trust.composition.__file__).parent / name).read_bytes()
            ).hexdigest()
            for name in ("composition.py", "crypto.py", "gateway.py")
        },
        "rows": rows,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trials", type=int, default=20)
    parser.add_argument("--output", type=Path, required=True, help="fresh path inside ignored output/")
    args = parser.parse_args()
    if not 1 <= args.trials <= 1000:
        parser.error("trials must be 1..1000")
    destination = args.output.resolve()
    if not destination.is_relative_to((ROOT / "output").resolve()):
        parser.error("output must be inside this repository's ignored output/ directory")
    if destination.exists():
        parser.error("output already exists; choose a fresh report path")
    report = measure(args.trials)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("x") as stream:
        stream.write(json.dumps(report, indent=2) + "\n")
    print(f"Wrote {report['observations']} generated trace observations to {destination}")


if __name__ == "__main__":
    main()
