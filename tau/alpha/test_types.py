"""tau/alpha: типы."""

from __future__ import annotations

from hellen_bridge.psi.contracts.alpha import Identity


def test_identity() -> None:
    identity = Identity(domain="bridge", kind="note")
    assert identity.kind == "note"
