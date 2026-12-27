"""Offline, synthetic review-bundle gate. No network or external action."""
from dataclasses import dataclass
import hashlib
import hmac
import json
from typing import Mapping

STAGES = ("research", "script", "visual", "technical_qa")
SCOPE = ("synthetic-brand", "synthetic-owner", "private-review")
REQUIRED_ASSETS = frozenset({"script", "visual", "captions"})


def digest(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def canonical(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")


def sign(key: bytes, message: dict) -> str:
    return hmac.new(key, canonical(message), hashlib.sha256).hexdigest()


def signed(key: bytes, message: dict) -> dict:
    return {"message": message, "hmac_sha256": sign(key, message)}


def verify(key: bytes, receipt: dict, expected: dict) -> bool:
    if not isinstance(receipt, dict) or set(receipt) != {"message", "hmac_sha256"}:
        return False
    token = receipt["hmac_sha256"]
    return (isinstance(token, str) and len(token) == 64
            and all(c in '0123456789abcdef' for c in token)
            and receipt["message"] == expected
            and hmac.compare_digest(token, sign(key, expected)))


def manifest(bundle: Mapping[str, bytes], run: str = "demo-run") -> dict:
    return {"run": run, "scope": list(SCOPE), "stages": list(STAGES),
            "assets": {name: digest(content) for name, content in bundle.items()}}


@dataclass(frozen=True)
class Decision:
    allowed: bool
    reason: str


def evaluate(bundle: Mapping[str, bytes], run: str, expected_scope: tuple[str, str, str],
             sealed_manifest: dict, technical_review: dict, approval: dict | None,
             *, producer_key: bytes, reviewer_key: bytes, approver_key: bytes) -> Decision:
    """Evaluate only simulated private review eligibility, never publish."""
    if (not isinstance(run, str) or not run.strip() or expected_scope != SCOPE
            or not all(isinstance(k, bytes) and len(k) == 32
                       for k in (producer_key, reviewer_key, approver_key))
            or len({producer_key, reviewer_key, approver_key}) != 3):
        return Decision(False, "invalid trusted scope or roles")
    if not isinstance(bundle, Mapping) or set(bundle) != REQUIRED_ASSETS or not all(
            isinstance(data, bytes) and data for data in bundle.values()):
        return Decision(False, "missing, extra or invalid asset")
    expected = manifest(bundle, run)
    if not verify(producer_key, sealed_manifest, expected):
        return Decision(False, "asset, scope, stage or manifest integrity mismatch")
    bundle_id = digest(canonical(expected))
    review = {"run": run, "scope": list(SCOPE), "manifest_sha256": bundle_id,
              "verdict": "PASS", "role": "technical-review"}
    if not verify(reviewer_key, technical_review, review):
        return Decision(False, "missing or failed bound technical QA")
    grant = {"run": run, "scope": list(SCOPE), "manifest_sha256": bundle_id,
             "action": "private-review-handoff", "role": "owner-approval"}
    if not verify(approver_key, approval, grant):
        return Decision(False, "missing or stale exact-scope approval")
    return Decision(True, "synthetic private review eligibility only; no action performed")


def example() -> tuple:
    bundle = {"script": b"Example fictional product", "visual": b"[synthetic placeholder]",
              "captions": b"Example fictional product"}
    # Public demonstration keys. Never use these as credentials or operational keys.
    keys = {role + "_key": hashlib.sha256(("odin-demo/" + role).encode("ascii")).digest()
            for role in ("producer", "reviewer", "approver")}
    run = "demo-run"
    m = manifest(bundle, run)
    m_id = digest(canonical(m))
    review = {"run": run, "scope": list(SCOPE), "manifest_sha256": m_id,
              "verdict": "PASS", "role": "technical-review"}
    grant = {"run": run, "scope": list(SCOPE), "manifest_sha256": m_id,
             "role": "owner-approval", "action": "private-review-handoff"}
    return bundle, run, SCOPE, signed(keys["producer_key"], m), signed(
        keys["reviewer_key"], review), signed(keys["approver_key"], grant), keys


def main() -> None:
    bundle, run, scope, m, review, approval, keys = example()
    print(evaluate(bundle, run, scope, m, review, None, **keys))
    print(evaluate(bundle, run, scope, m, review, approval, **keys))
    print(evaluate({**bundle, "script": b"altered"}, run, scope, m, review, approval, **keys))


if __name__ == "__main__":
    main()
