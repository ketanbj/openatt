"""Version 2 tactile evidence for a verifier-selected conjunction.

The signed context prevents report splicing. It does not establish sensor truth,
physical association with sight evidence, toucher identity or human consent.
"""

from modality_trust import Action, Signer
from modality_trust.composition import sign, validate_challenge

from .protocol import appraise
from .trace import PROFILE


def respond(signer: Signer, challenge: dict, action: Action, samples: list[list[int]], *, now: int) -> bytes:
    """Appraise bounded samples and sign the complete version 2 tactile challenge.

    The caller must use the exact challenge returned by ``challenge_set``. A
    trusted capture path must acquire the samples after receiving that challenge.
    The gateway independently appraises this observation and atomically checks
    the other leg and separate owner authorization.
    """
    validate_challenge(challenge, now=now, modality="tactile")
    if challenge["request_digest"] != action.digest:
        raise ValueError("challenge is for another action")
    observation = {"profile": PROFILE, "resource": action.document["resource"], "samples": samples}
    appraise(observation, challenge, action.document)
    return sign(signer, "tactile-evidence", {"challenge": challenge, "observation": observation})
