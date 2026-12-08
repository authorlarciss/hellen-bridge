"""tau/beta: проекция летописи в объекты модели."""

from __future__ import annotations

from datetime import UTC, datetime

from hellen_alphabet.psi.contracts.alpha import Capability, Kind
from hellen_axis.psi.contracts.alpha import (
    CategoricalValue,
    MeasurableValue,
    ReferenceValue,
    TextValue,
)
from hellen_ledger.psi.contracts.alpha import (
    DYN,
    EFFECT,
    PIN,
    TURN_USER,
    ContextMode,
    DynAuthor,
    DynId,
    DynTurn,
    Effect,
    EffectId,
    EffectKind,
    LogRecord,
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
    dyn_payload,
    effect_payload,
    pin_payload,
    turn_payload,
)

from hellen_bridge.psi.contracts.beta import LEDGER_SCHEMA, to_entities

NOW = datetime(2026, 1, 1, tzinfo=UTC)
SESSION = SessionId("s-1")


def session() -> Session:
    return Session(
        id=SESSION,
        role="dev",
        cwd="/work",
        project="proj",
        context_mode=ContextMode.DYNAMIC,
        role_rev=3,
        created_at=NOW,
    )


def records() -> tuple[LogRecord, ...]:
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
    effect = Effect(
        id=EffectId("e-1"),
        session_id=SESSION,
        kind=EffectKind.WRITE,
        path="/work/file",
        undo_ref="commit:abc",
        created_at=NOW,
    )
    return (
        LogRecord(seq=1, at=NOW, kind=TURN_USER, payload=turn_payload(turn)),
        LogRecord(seq=2, at=NOW, kind=DYN, payload=dyn_payload(dyn)),
        LogRecord(seq=3, at=NOW, kind=PIN, payload=pin_payload(pin)),
        LogRecord(seq=4, at=NOW, kind=EFFECT, payload=effect_payload(effect)),
        LogRecord(seq=5, at=NOW, kind=Kind("future_kind"), payload={"x": 1}),
    )


def test_projection_kinds_and_capabilities() -> None:
    entities = to_entities(session(), records())
    assert [entity.kind for entity in entities] == [
        "session",
        "turn",
        "turn_summary",
        "pin",
        "effect",
    ]
    assert all(entity.capabilities == frozenset({Capability.READONLY}) for entity in entities)
    assert all(str(entity.provenance.source).startswith("hellen://ledger/") for entity in entities)


def test_session_and_turn_projection() -> None:
    entities = to_entities(session(), records())
    by_kind = {str(entity.kind): entity for entity in entities}
    session_entity = by_kind["session"]
    role = session_entity.facets["role"][0]
    assert isinstance(role, TextValue) and role.value == "dev"
    project = session_entity.facets["project"][0]
    assert isinstance(project, TextValue) and project.value == "proj"
    role_rev = session_entity.facets["role_rev"][0]
    assert isinstance(role_rev, MeasurableValue) and role_rev.value == 3.0

    turn = by_kind["turn"]
    text = turn.facets["text"][0]
    assert isinstance(text, TextValue) and text.value == "hello"
    author = turn.facets["author"][0]
    assert isinstance(author, CategoricalValue) and author.value == "user"
    session_ref = turn.facets["session"][0]
    assert isinstance(session_ref, ReferenceValue) and str(session_ref.target) == "s-1"


def test_summary_pin_effect_projection() -> None:
    entities = to_entities(session(), records())
    by_kind = {str(entity.kind): entity for entity in entities}
    summary = by_kind["turn_summary"]
    turn_ref = summary.facets["turn"][0]
    assert isinstance(turn_ref, ReferenceValue) and str(turn_ref.target) == "t-1"
    covers = summary.facets["covers_from"][0]
    assert isinstance(covers, MeasurableValue) and covers.value == 1.0

    pin = by_kind["pin"]
    pin_text = pin.facets["text"][0]
    assert isinstance(pin_text, TextValue) and pin_text.value == "remember"

    effect = by_kind["effect"]
    undo = effect.facets["undo_ref"][0]
    assert isinstance(undo, TextValue) and undo.value == "commit:abc"
    effect_kind = effect.facets["effect_kind"][0]
    assert isinstance(effect_kind, CategoricalValue) and effect_kind.value == "write"


def test_schema_covers_projected_fields() -> None:
    assert LEDGER_SCHEMA.axis("author") is not None
    assert LEDGER_SCHEMA.axis("session") is not None
    assert LEDGER_SCHEMA.axis("text") is not None
    assert LEDGER_SCHEMA.axis("created_at") is not None
