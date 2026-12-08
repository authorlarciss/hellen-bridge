"""tau/delta: провайдер летописи — живой read-only источник модели."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from hellen_alphabet.psi.contracts.alpha import Capability
from hellen_axis.psi.contracts.alpha import (
    EntityId,
    Filter,
    Operator,
    Query,
    StorageCapability,
)
from hellen_ledger.psi.contracts.alpha import (
    DYN,
    PIN,
    TURN_USER,
    ContextMode,
    DynAuthor,
    DynId,
    DynTurn,
    Pin,
    PinAuthor,
    PinId,
    Session,
    SessionId,
    Turn,
    TurnAuthor,
    TurnId,
)
from hellen_ledger.psi.contracts.delta import (
    LedgerResolver,
    dyn_payload,
    pin_payload,
    turn_payload,
)

from hellen_bridge.psi.bootstrap import build_provider

NOW = datetime(2026, 1, 1, tzinfo=UTC)
SESSION = SessionId("s-1")


def session() -> Session:
    return Session(
        id=SESSION,
        role="dev",
        cwd="/work",
        context_mode=ContextMode.DYNAMIC,
        created_at=NOW,
    )


async def seeded_store(root: Path) -> None:
    store = LedgerResolver().open_store(root)
    await store.setup(now=NOW)
    await store.create_session(session())

    turn = Turn(
        id=TurnId("t-1"),
        session_id=SESSION,
        author=TurnAuthor.USER,
        text="hello",
        created_at=NOW,
    )
    dyn = DynTurn(
        id=DynId("d-1"),
        session_id=SESSION,
        static_turn_id=turn.id,
        covers_from=1,
        covers_to=1,
        text="hello",
        author=DynAuthor.FALLBACK,
        created_at=NOW,
    )
    pin = Pin(
        id=PinId("p-1"),
        session_id=SESSION,
        text="remember",
        author=PinAuthor.USER,
        created_at=NOW,
    )
    await store.append(SESSION, TURN_USER, turn_payload(turn), at=NOW)
    await store.append(SESSION, DYN, dyn_payload(dyn), at=NOW)
    await store.append(SESSION, PIN, pin_payload(pin), at=NOW)


async def test_provider_reads_live_projection(tmp_path: Path) -> None:
    await seeded_store(tmp_path)
    provider = build_provider(tmp_path)

    assert provider.describe().startswith("ledger:")
    schema = await provider.get_schema()
    assert schema.axis("kind") is not None
    assert schema.axis("text") is not None

    session_entity = await provider.get(EntityId("s-1"))
    assert session_entity is not None and session_entity.kind == "session"
    assert Capability.READONLY in session_entity.capabilities
    assert await provider.get(EntityId("missing")) is None

    turn = await provider.get(EntityId("t-1"))
    assert turn is not None and turn.kind == "turn"
    assert turn.facets["text"][0].value == "hello"  # type: ignore[union-attr]

    fetched = await provider.fetch_many((EntityId("t-1"), EntityId("missing"), EntityId("p-1")))
    assert [entity.id for entity in fetched] == ["t-1", "p-1"]


async def test_provider_query(tmp_path: Path) -> None:
    await seeded_store(tmp_path)
    provider = build_provider(tmp_path)

    all_result = await provider.query(Query())
    assert all_result.total == 4  # session, turn, dyn, pin

    turns = await provider.query(
        Query(all=(Filter(axis="kind", op=Operator.CONTAINS, values=("turn",)),))
    )
    assert [str(entity_id) for entity_id in turns.ids] == ["t-1"]

    by_session = await provider.query(
        Query(all=(Filter(axis="session", op=Operator.CONTAINS, values=("s-1",)),))
    )
    assert {str(entity_id) for entity_id in by_session.ids} == {"t-1", "d-1", "p-1"}

    by_author = await provider.query(
        Query(all=(Filter(axis="author", op=Operator.CONTAINS, values=("user",)),))
    )
    assert {str(entity_id) for entity_id in by_author.ids} == {"t-1", "p-1"}


def test_provider_capabilities_are_readonly(tmp_path: Path) -> None:
    from hellen_bridge.delta.public import BridgeResolver

    store = LedgerResolver().open_store(tmp_path)
    provider = BridgeResolver().make_provider(store, "empty")
    capabilities = provider.capabilities()
    assert StorageCapability.QUERY_CATEGORICAL in capabilities
    assert StorageCapability.QUERY_REFERENCE in capabilities
    assert StorageCapability.WRITE_BULK not in capabilities
    assert StorageCapability.ARTIFACTS not in capabilities
