"""Tactile conformance to the shared context-bound conjunction.

The sight observation below is a signed synthetic claim, not an image/hardware
measurement. OpenAST's own conformance suite covers its acquisition boundary.
"""

import copy
from concurrent.futures import ThreadPoolExecutor

import pytest
from modality_trust import Action, Contract, Denied, Signer, canonical, digest, unpack
from modality_trust import grant as grant_v1
from modality_trust.composition import CompositionGateway, grant, sign, verify

from openatt import respond as respond_v1
from openatt import simulate
from openatt.handoff import respond
from openatt.trace import pattern


@pytest.fixture
def handoff(tmp_path):
    pytest.importorskip("openast.protocol", reason="paired tests also require the sight adapter")
    controller, display, owner = (Signer.generate(role) for role in ("controller", "display", "owner"))
    statement = {"kind": "release-surface", "resource": "fixture/1"}
    action = Action("agent", "record", "fixture/1", "handoff-test", {"statement_digest": digest(statement)})
    now = [1000]
    gateway = CompositionGateway(
        str(tmp_path / "state.sqlite3"),
        audience="backend",
        attesters={
            "sight": {"display": display.public_key},
            "tactile": {"controller": controller.public_key},
        },
        delegators={"owner": owner.public_key},
        clock=lambda: now[0],
    )
    challenge_set = gateway.challenge_set(action)
    permission = grant(owner, gateway.profile(action), now=now[0])
    gateway.register_grant(permission)
    return {
        "gateway": gateway,
        "controller": controller,
        "display": display,
        "owner": owner,
        "action": action,
        "challenge_set": challenge_set,
        "permission": permission,
        "now": now,
    }


def pair(fixture, challenge_set=None):
    challenges = (challenge_set or fixture["challenge_set"])["challenges"]
    action = fixture["action"]
    observation = {
        "profile": "signed-qr-v1",
        "resource": action.document["resource"],
        "statement_digest": action.document["arguments"]["statement_digest"],
    }
    return {
        "sight": sign(
            fixture["display"],
            "sight-evidence",
            {"challenge": challenges["sight"], "observation": observation},
        ),
        "tactile": respond(
            fixture["controller"], challenges["tactile"], action, simulate(challenges["tactile"]), now=1000
        ),
    }


def commit(fixture, evidence):
    return fixture["gateway"].commit_composition(
        evidence, fixture["permission"], fixture["action"], fixture["challenge_set"]["interaction_id"]
    )


def test_fresh_pair_one_receipt_and_replay_denial(handoff):
    evidence = pair(handoff)
    protected = verify(
        evidence["tactile"], {"controller": handoff["controller"].public_key}, "tactile-evidence"
    )
    assert protected["v"] == 2
    assert protected["body"]["challenge"] == handoff["challenge_set"]["challenges"]["tactile"]
    receipt = commit(handoff, evidence)
    assert "reported-contact" in receipt["guarantees"]["tactile"]
    assert "reported-pattern-match" in receipt["guarantees"]["tactile"]
    assert "signed-statement" in receipt["guarantees"]["sight"]
    assert not {"human-consent", "co-location", "toucher-identity"} & set(receipt["guarantees"]["tactile"])
    with pytest.raises(Denied):
        commit(handoff, evidence)
    assert len(handoff["gateway"].effects()) == 1


@pytest.mark.parametrize(
    "mutation", ["pattern", "trace", "issuer", "interaction", "nonce", "profile", "resource", "version"]
)
def test_signed_tactile_substitutions_fail_without_consumption(handoff, mutation):
    evidence = pair(handoff)
    body = copy.deepcopy(unpack(evidence["tactile"])["protected"]["body"])
    signer = handoff["controller"]
    challenge = body["challenge"]
    if mutation == "pattern":
        other = {**challenge, "nonce": "different"}
        while pattern(other) == pattern(challenge):
            other["nonce"] += "x"
        body["observation"]["samples"] = simulate(other)
    elif mutation == "trace":
        del body["observation"]["samples"][5:10]
    elif mutation == "issuer":
        signer = Signer.generate("substitute-controller")
    elif mutation == "interaction":
        challenge["interaction_id"] = "another-interaction"
    elif mutation == "nonce":
        challenge["nonce"] = "another-nonce"
        body["observation"]["samples"] = simulate(challenge)
    elif mutation == "profile":
        challenge["profile_digest"] = "0" * 64
        body["observation"]["samples"] = simulate(challenge)
    elif mutation == "resource":
        body["observation"]["resource"] = "fixture/2"
    else:
        challenge["v"] = 99
    corrupted = {**evidence, "tactile": sign(signer, "tactile-evidence", body)}
    with pytest.raises(Denied):
        commit(handoff, corrupted)
    assert not handoff["gateway"].effects()
    commit(handoff, evidence)
    assert len(handoff["gateway"].effects()) == 1


def test_unsigned_trace_tamper_is_rejected(handoff):
    evidence = pair(handoff)
    token = unpack(evidence["tactile"])
    token["protected"]["body"]["observation"]["samples"][5][1] += 1
    with pytest.raises(Denied):
        commit(handoff, {**evidence, "tactile": canonical(token)})
    commit(handoff, evidence)


@pytest.mark.parametrize(
    "case", ["spliced", "missing-sight", "cross-slot", "single-grant", "single-evidence"]
)
def test_missing_spliced_or_downgraded_pair_fails(handoff, case):
    evidence = pair(handoff)
    original_permission = handoff["permission"]
    if case == "spliced":
        other = handoff["gateway"].challenge_set(handoff["action"])
        corrupted = {**evidence, "tactile": pair(handoff, other)["tactile"]}
    elif case == "missing-sight":
        corrupted = {"tactile": evidence["tactile"]}
    elif case == "cross-slot":
        corrupted = {"sight": evidence["tactile"], "tactile": evidence["sight"]}
    elif case == "single-grant":
        handoff["permission"] = grant_v1(handoff["owner"], handoff["action"], "backend", now=1000)
        handoff["gateway"].register_grant(handoff["permission"])
        corrupted = evidence
    else:
        challenge = handoff["gateway"].challenge(handoff["action"], "tactile")
        token = respond_v1(handoff["controller"], challenge, handoff["action"], simulate(challenge), now=1000)
        corrupted = {**evidence, "tactile": token}
    with pytest.raises(Denied):
        commit(handoff, corrupted)
    assert not handoff["gateway"].effects()
    handoff["permission"] = original_permission
    commit(handoff, evidence)


@pytest.mark.parametrize("field", ["action", "purpose", "arguments", "principal"])
def test_exact_action_change_rejected_before_signing(handoff, field):
    document = handoff["action"].document
    document[field] = {"changed": True} if field == "arguments" else "changed"
    action = Action(**document)
    challenge = handoff["challenge_set"]["challenges"]["tactile"]
    with pytest.raises(ValueError, match="another action"):
        respond(handoff["controller"], challenge, action, simulate(challenge), now=1000)
    commit(handoff, pair(handoff))


def test_v1_and_stale_challenges_rejected_before_signing(handoff):
    challenge = handoff["challenge_set"]["challenges"]["tactile"]
    with pytest.raises(ValueError):
        respond(handoff["controller"], challenge, handoff["action"], simulate(challenge), now=1030)
    legacy = handoff["gateway"].challenge(handoff["action"], "tactile")
    with pytest.raises(ValueError):
        respond(handoff["controller"], legacy, handoff["action"], simulate(legacy), now=1000)
    with pytest.raises(ValueError):
        respond_v1(handoff["controller"], challenge, handoff["action"], simulate(challenge), now=1000)
    commit(handoff, pair(handoff))


def test_conjunction_grant_cannot_authorize_tactile_only(handoff):
    challenge = handoff["gateway"].challenge(handoff["action"], "tactile")
    token = respond_v1(handoff["controller"], challenge, handoff["action"], simulate(challenge), now=1000)
    with pytest.raises(Denied):
        handoff["gateway"].commit(token, handoff["permission"], handoff["action"], Contract("tactile"))
    commit(handoff, pair(handoff))


def test_controller_revocation_denies_pair_without_consuming_sight_or_grant(handoff):
    evidence = pair(handoff)
    handoff["gateway"].revoke_issuer("controller")
    with pytest.raises(Denied):
        commit(handoff, evidence)
    assert not handoff["gateway"].effects()
    with handoff["gateway"]._connect() as connection:
        assert all(row[0] == 0 for row in connection.execute("SELECT consumed FROM challenges"))
        assert all(row[0] == 0 for row in connection.execute("SELECT consumed FROM grants"))


def test_concurrent_pair_commits_once(handoff):
    evidence = pair(handoff)

    def attempt(_):
        try:
            commit(handoff, evidence)
            return True
        except Denied:
            return False

    with ThreadPoolExecutor(max_workers=8) as pool:
        assert sum(pool.map(attempt, range(8))) == 1
    assert len(handoff["gateway"].effects()) == 1


def test_receipt_failure_rolls_back_all_consumption(handoff):
    import sqlite3

    evidence = pair(handoff)
    with handoff["gateway"]._connect() as connection:
        connection.execute(
            "CREATE TRIGGER abort_receipt BEFORE INSERT ON effects "
            "BEGIN SELECT RAISE(ABORT, 'synthetic storage failure'); END"
        )
    with pytest.raises(sqlite3.IntegrityError, match="synthetic storage failure"):
        commit(handoff, evidence)
    assert not handoff["gateway"].effects()
    with handoff["gateway"]._connect() as connection:
        assert all(row[0] == 0 for row in connection.execute("SELECT consumed FROM challenges"))
        assert all(row[0] == 0 for row in connection.execute("SELECT consumed FROM grants"))
        connection.execute("DROP TRIGGER abort_receipt")
    commit(handoff, evidence)
    assert len(handoff["gateway"].effects()) == 1


def test_expired_signed_pair_does_not_consume_challenges_or_grant(handoff):
    evidence = pair(handoff)
    handoff["now"][0] = 1030
    with pytest.raises(Denied):
        commit(handoff, evidence)
    assert not handoff["gateway"].effects()
    with handoff["gateway"]._connect() as connection:
        assert all(row[0] == 0 for row in connection.execute("SELECT consumed FROM challenges"))
        assert all(row[0] == 0 for row in connection.execute("SELECT consumed FROM grants"))
