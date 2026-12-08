"""Проекция летописи в объекты модели: один адаптер, без циклов.

Летопись не знает модель (ADR-0002), поэтому проекция живёт здесь.
Правило: каждый объект летописи становится `readonly`-объектом модели с
провенансом; текстовые поля — text-фасеты, а не скаляры.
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
    StorageSchema,
    TextValue,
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
        AxisDefinition(name="text", kind=AxisKind.TEXT, sortable=True, searchable=True),
        AxisDefinition(name="role", kind=AxisKind.TEXT, sortable=True),
        AxisDefinition(name="role_rev", kind=AxisKind.MEASURABLE),
        AxisDefinition(name="cwd", kind=AxisKind.TEXT, sortable=True),
        AxisDefinition(name="project", kind=AxisKind.TEXT, sortable=True),
        AxisDefinition(
            name="context_mode",
            kind=AxisKind.CATEGORICAL,
            strict=True,
            values=("dynamic", "static"),
        ),
        AxisDefinition(name="created_at", kind=AxisKind.TEXT, sortable=True),
        AxisDefinition(name="frame_id", kind=AxisKind.TEXT),
        AxisDefinition(name="path", kind=AxisKind.TEXT, sortable=True),
        AxisDefinition(name="hash", kind=AxisKind.TEXT),
        AxisDefinition(name="undo_ref", kind=AxisKind.TEXT),
        AxisDefinition(
            name="irreversible",
            kind=AxisKind.CATEGORICAL,
            strict=True,
            values=("true", "false"),
        ),
        AxisDefinition(
            name="effect_kind",
            kind=AxisKind.CATEGORICAL,
            strict=True,
            values=("write", "delete", "exec"),
        ),
        AxisDefinition(name="covers_from", kind=AxisKind.MEASURABLE),
        AxisDefinition(name="covers_to", kind=AxisKind.MEASURABLE),
    ),
)

_READONLY = frozenset({Capability.READONLY})
Facet = CategoricalValue | MeasurableValue | ReferenceValue | TextValue


def _address(kind: str, object_id: str) -> Address:
    return Address(authority="ledger", type=kind, id=object_id)


def _provenance(actor: Actor, kind: str, object_id: str, at: datetime) -> Provenance:
    return Provenance(actor=actor, source=str(_address(kind, object_id)), at=at)


def session_entity(session: Session) -> Entity:
    """Сессия → `readonly`-объект `kind=session`."""
    facets: dict[str, tuple[Facet, ...]] = {
        "role": (TextValue(value=session.role),),
        "cwd": (TextValue(value=session.cwd),),
        "context_mode": (CategoricalValue(value=str(session.context_mode)),),
        "created_at": (TextValue(value=session.created_at.isoformat()),),
    }
    if session.project is not None:
        facets["project"] = (TextValue(value=session.project),)
    if session.role_rev is not None:
        facets["role_rev"] = (MeasurableValue(value=float(session.role_rev)),)
    return Entity(
        id=EntityId(str(session.id)),
        kind=KIND_SESSION,
        provenance=_provenance(Actor.USER, "session", str(session.id), session.created_at),
        capabilities=_READONLY,
        facets=facets,
    )


def turn_entity(turn: Turn) -> Entity:
    """Турн → объект `kind=turn` с автором, сессией, родителем и веткой."""
    facets: dict[str, tuple[Facet, ...]] = {
        "author": (CategoricalValue(value=str(turn.author)),),
        "session": (ReferenceValue(target=EntityId(str(turn.session_id))),),
        "branch": (MeasurableValue(value=float(turn.branch)),),
        "text": (TextValue(value=turn.text),),
        "created_at": (TextValue(value=turn.created_at.isoformat()),),
    }
    if turn.parent_id is not None:
        facets["parent"] = (ReferenceValue(target=EntityId(str(turn.parent_id))),)
    if turn.frame_id is not None:
        facets["frame_id"] = (TextValue(value=turn.frame_id),)
    actor = Actor.USER if turn.author is TurnAuthor.USER else Actor.AGENT
    return Entity(
        id=EntityId(str(turn.id)),
        kind=KIND_TURN,
        provenance=_provenance(actor, "turn", str(turn.id), turn.created_at),
        capabilities=_READONLY,
        facets=facets,
    )


def pin_entity(pin: Pin) -> Entity:
    """Пин → объект `kind=pin`."""
    return Entity(
        id=EntityId(str(pin.id)),
        kind=KIND_PIN,
        provenance=_provenance(Actor.USER, "pin", str(pin.id), pin.created_at),
        capabilities=_READONLY,
        facets={
            "author": (CategoricalValue(value=str(pin.author)),),
            "session": (ReferenceValue(target=EntityId(str(pin.session_id))),),
            "text": (TextValue(value=pin.text),),
            "created_at": (TextValue(value=pin.created_at.isoformat()),),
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
        facets={
            "author": (CategoricalValue(value=str(dyn.author)),),
            "session": (ReferenceValue(target=EntityId(str(dyn.session_id))),),
            "turn": (ReferenceValue(target=EntityId(str(dyn.static_turn_id))),),
            "text": (TextValue(value=dyn.text),),
            "created_at": (TextValue(value=dyn.created_at.isoformat()),),
            "covers_from": (MeasurableValue(value=float(dyn.covers_from)),),
            "covers_to": (MeasurableValue(value=float(dyn.covers_to)),),
        },
    )


def effect_entity(effect: Effect) -> Entity:
    """Эффект → объект `kind=effect`."""
    facets: dict[str, tuple[Facet, ...]] = {
        "session": (ReferenceValue(target=EntityId(str(effect.session_id))),),
        "path": (TextValue(value=effect.path),),
        "created_at": (TextValue(value=effect.created_at.isoformat()),),
        "effect_kind": (CategoricalValue(value=str(effect.kind)),),
        "irreversible": (CategoricalValue(value="true" if effect.irreversible else "false"),),
    }
    if effect.hash is not None:
        facets["hash"] = (TextValue(value=effect.hash),)
    if effect.undo_ref is not None:
        facets["undo_ref"] = (TextValue(value=effect.undo_ref),)
    return Entity(
        id=EntityId(str(effect.id)),
        kind=KIND_EFFECT,
        provenance=_provenance(Actor.PLUGIN, "effect", str(effect.id), effect.created_at),
        capabilities=_READONLY,
        facets=facets,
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
