"""tau/beta: логика модуля."""

from __future__ import annotations

from hellen_bridge.beta.public.service import describe
from hellen_bridge.psi.contracts.alpha import Identity


def test_describe() -> None:
    assert describe(Identity(domain="probe", kind="note")) == "probe:note"
