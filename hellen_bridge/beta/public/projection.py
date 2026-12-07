"""Проекция летописи в объекты модели: один адаптер, без циклов.

Летопись не знает модель (ADR-0002), поэтому проекция живёт здесь.
Правило: каждый объект летописи становится `readonly`-объектом модели с
провенансом; турны и выжимки ссылаются на сессию, выжимка — на турн.
"""

from __future__ import annotations

from datetime import datetime

from hellen_alphabet.psi.contracts.alpha import Actor, Address, Capability, Kind, Provenance
from hellen_axis.psi.contracts.alpha import (
    AxisDefinition,
    AxisKind,
    CategoricalValue,
    Entity,
    EntityId,
    MeasurableValue,
    ReferenceValue,
    ScalarDefinition,
    StorageSchema,
)
from hellen_ledger.psi.contracts.alpha import (
    DynAuthor,
    DynTurn,
    Effect,
    LogRecord,
    Pin,
    Session,
    Turn,
    TurnAuthor,
)
from hellen_ledger.psi.contracts.beta import dyns_from, effects_from, pins_from, turns_from

KIND_SESSION = Kind("session")
KIND_TURN = Kind("turn")
KIND_PIN = Kind("pin")
KIND_TURN_SUMMARY = Kind("turn_summary")
KIND_EFFECT = Kind("effect")

#: Схема модели, в терминах которой bridge отдаёт объекты.
LEDGER_SCHEMA = StorageSchema(
    axes=(
        AxisDefinition(
            name="author",
            kind=AxisKind.CATEGORICAL,
            strict=True,
            values=("user", "agent", "fallback"),
        ),
        AxisDefinition(name="session", kind=AxisKind.REFERENCE, target=KIND_SESSION),
        AxisDefinition(name="parent", kind=AxisKind.REFERENCE, target=KIND_TURN),
        AxisDefinition(name="turn", kind=AxisKind.REFERENCE, target=KIND_TURN),
        AxisDefinition(name="branch", kind=AxisKind.MEASURABLE),
    ),
    scalars=(
        ScalarDefinition(name="text"),
        ScalarDefinition(name="role"),
        ScalarDefinition(name="cwd"),
        ScalarDefinition(name="project"),
        ScalarDefinition(name="context_mode"),
        ScalarDefinition(name="created_at"),
        ScalarDefinition(name="frame_id"),
        ScalarDefinition(name="path"),
        ScalarDefinition(name="hash"),
        ScalarDefinition(name="undo_ref"),
        ScalarDefinition(name="irreversible"),
        ScalarDefinition(name="effect_kind"),
        ScalarDefinition(name="covers_from"),
        ScalarDefinition(name="covers_to"),
    ),
)

_READONLY = frozenset({Capability.READONLY})


def _address(kind: str, object_id: str) -> Address:
    return Address(authority="ledger", type=kind, id=object_id)


def _provenance(actor: Actor, kind: str, object_id: str, at: datetime) -> Provenance:
    return Provenance(actor=actor, source=str(_address(kind, object_id)), at=at)


def session_entity(session: Session) -> Entity:
    """Сессия → `readonly`-объект `kind=session`."""
    scalars = {
        "role": session.role,
        "cwd": session.cwd,
        "context_mode": str(session.context_mode),
        "created_at": session.created_at.isoformat(),
    }
    if session.project is not None:
        scalars["project"] = session.project
    return Entity(
        id=EntityId(str(session.id)),
        kind=KIND_SESSION,
        provenance=_provenance(Actor.USER, "session", str(session.id), session.created_at),
        capabilities=_READONLY,
        scalars=scalars,
    )


def turn_entity(turn: Turn) -> Entity:
    """Турн → объект `kind=turn` с автором, сессией, родителем и веткой."""
    facets: dict[str, tuple[CategoricalValue | MeasurableValue | ReferenceValue, ...]] = {
        "author": (CategoricalValue(value=str(turn.author)),),
        "session": (ReferenceValue(target=EntityId(str(turn.session_id))),),
        "branch": (MeasurableValue(value=float(turn.branch)),),
    }
    if turn.parent_id is not None:
        facets["parent"] = (ReferenceValue(target=EntityId(str(turn.parent_id))),)
    scalars = {"text": turn.text, "created_at": turn.created_at.isoformat()}
    if turn.frame_id is not None:
        scalars["frame_id"] = turn.frame_id
    actor = Actor.USER if turn.author is TurnAuthor.USER else Actor.AGENT
    return Entity(
        id=EntityId(str(turn.id)),
        kind=KIND_TURN,
        provenance=_provenance(actor, "turn", str(turn.id), turn.created_at),
        capabilities=_READONLY,
        scalars=scalars,
        facets=facets,
    )


def pin_entity(pin: Pin) -> Entity:
    """Пин → объект `kind=pin`."""
    return Entity(
        id=EntityId(str(pin.id)),
        kind=KIND_PIN,
        provenance=_provenance(Actor.USER, "pin", str(pin.id), pin.created_at),
        capabilities=_READONLY,
        scalars={"text": pin.text, "created_at": pin.created_at.isoformat()},
        facets={
            "author": (CategoricalValue(value=str(pin.author)),),
            "session": (ReferenceValue(target=EntityId(str(pin.session_id))),),
        },
    )


def dyn_entity(dyn: DynTurn) -> Entity:
    """Выжимка турна → объект `kind=turn_summary`."""
    actor = Actor.AGENT if dyn.author is DynAuthor.AGENT else Actor.PLUGIN
    return Entity(
        id=EntityId(str(dyn.id)),
        kind=KIND_TURN_SUMMARY,
        provenance=_provenance(actor, "turn_summary", str(dyn.id), dyn.created_at),
        capabilities=_READONLY,
        scalars={
            "text": dyn.text,
            "created_at": dyn.created_at.isoformat(),
            "covers_from": str(dyn.covers_from),
            "covers_to": str(dyn.covers_to),
        },
        facets={
            "author": (CategoricalValue(value=str(dyn.author)),),
            "session": (ReferenceValue(target=EntityId(str(dyn.session_id))),),
            "turn": (ReferenceValue(target=EntityId(str(dyn.static_turn_id))),),
        },
    )


def effect_entity(effect: Effect) -> Entity:
    """Эффект → объект `kind=effect`."""
    scalars = {
        "path": effect.path,
        "created_at": effect.created_at.isoformat(),
        "effect_kind": str(effect.kind),
        "irreversible": "true" if effect.irreversible else "false",
    }
    if effect.hash is not None:
        scalars["hash"] = effect.hash
    if effect.undo_ref is not None:
        scalars["undo_ref"] = effect.undo_ref
    return Entity(
        id=EntityId(str(effect.id)),
        kind=KIND_EFFECT,
        provenance=_provenance(Actor.PLUGIN, "effect", str(effect.id), effect.created_at),
        capabilities=_READONLY,
        scalars=scalars,
        facets={
            "session": (ReferenceValue(target=EntityId(str(effect.session_id))),),
        },
    )


def to_entities(session: Session, records: tuple[LogRecord, ...]) -> tuple[Entity, ...]:
    """Спроецировать сессию и её известные записи в объекты модели."""
    entities: list[Entity] = [session_entity(session)]
    entities.extend(turn_entity(turn) for turn in turns_from(records, session.id))
    entities.extend(dyn_entity(dyn) for dyn in dyns_from(records, session.id))
    entities.extend(pin_entity(pin) for pin in pins_from(records, session.id))
    entities.extend(effect_entity(effect) for effect in effects_from(records, session.id))
    return tuple(entities)


def project_sessions(
    sessions: tuple[Session, ...],
    records_by_session: dict[str, tuple[LogRecord, ...]],
) -> tuple[Entity, ...]:
    """Спроецировать несколько сессий (для провайдера)."""
    entities: list[Entity] = []
    for session in sessions:
        entities.extend(to_entities(session, records_by_session.get(str(session.id), ())))
    return tuple(entities)


__all__ = [
    "KIND_EFFECT",
    "KIND_PIN",
    "KIND_SESSION",
    "KIND_TURN",
    "KIND_TURN_SUMMARY",
    "LEDGER_SCHEMA",
    "dyn_entity",
    "effect_entity",
    "pin_entity",
    "project_sessions",
    "session_entity",
    "to_entities",
    "turn_entity",
]
