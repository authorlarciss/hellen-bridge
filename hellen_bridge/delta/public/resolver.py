"""Публичный резолвер bridge: провайдер летописи для модели."""

from __future__ import annotations

from hellen_axis.psi.contracts.delta import IProvider
from hellen_ledger.psi.contracts.delta import ILedgerStore


class BridgeResolver:
    """Фабрика адаптеров «летопись → модель»."""

    def make_provider(self, store: ILedgerStore, description: str) -> IProvider:
        """Создать read-only провайдер поверх хранилища летописи."""
        from hellen_bridge.delta._internal.provider import LedgerProvider

        return LedgerProvider(store, description)


__all__ = ["BridgeResolver"]
