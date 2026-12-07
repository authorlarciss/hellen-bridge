"""Провайдер летописи: живой read-only источник объектов модели.

Провайдер не пишет и не держит durable-копию: на каждый запрос он читает
сессии и логи из `ILedgerStore`, проецирует их и отдаёт модели. Для
исполнения `Query` используется эталонный `MemoryStorage` как вычислитель
над проекцией; это не хранилище-копия, а временный слой запроса.
"""

from __future__ import annotations

from collections.abc import Sequence

from hellen_axis.psi.contracts.alpha import (
    Entity,
    EntityId,
    Query,
    QueryResult,
    StorageCapability,
    StorageSchema,
)
from hellen_axis.psi.contracts.delta import DeltaResolver, IProvider
from hellen_ledger.psi.contracts.delta import ILedgerStore

from hellen_bridge.psi.contracts.beta import LEDGER_SCHEMA, project_sessions


class LedgerProvider(IProvider):
    """Read-only провайдер поверх файловой летописи."""

    def __init__(self, store: ILedgerStore, description: str) -> None:
        if not description.strip():
            raise ValueError("provider description must be non-empty")
        self._store = store
        self._description = description

    def describe(self) -> str:
        return self._description

    def capabilities(self) -> frozenset[StorageCapability]:
        return frozenset(
            {
                StorageCapability.QUERY_CATEGORICAL,
                StorageCapability.QUERY_MEASURABLE,
                StorageCapability.QUERY_REFERENCE,
                StorageCapability.SCALAR_SEARCH,
            }
        )

    async def get_schema(self) -> StorageSchema:
        return LEDGER_SCHEMA

    async def _entities(self) -> tuple[Entity, ...]:
        sessions = await self._store.sessions()
        records = {str(session.id): await self._store.read(session.id) for session in sessions}
        return project_sessions(sessions, records)

    async def get(self, entity_id: EntityId) -> Entity | None:
        for entity in await self._entities():
            if entity.id == entity_id:
                return entity
        return None

    async def fetch_many(self, ids: Sequence[EntityId]) -> tuple[Entity, ...]:
        by_id = {entity.id: entity for entity in await self._entities()}
        return tuple(by_id[entity_id] for entity_id in ids if entity_id in by_id)

    async def query(self, query: Query) -> QueryResult:
        entities = await self._entities()
        storage = DeltaResolver().make_memory_storage(LEDGER_SCHEMA)
        errors = await storage.bulk_upsert(entities)
        if errors:
            raise ValueError(f"projection is not valid against schema: {errors}")
        return await storage.query(query)


__all__ = ["LedgerProvider"]
