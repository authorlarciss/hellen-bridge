"""Сборка bridge: провайдер летописи для модели и каркасное приложение."""

from __future__ import annotations

from pathlib import Path

from hellen_axis.psi.contracts.delta import IProvider
from hellen_ledger.psi.contracts.delta import LedgerResolver

from hellen_bridge.psi.application import Application
from hellen_bridge.psi.context import Context
from hellen_bridge.psi.contracts.delta import BridgeResolver
from hellen_bridge.psi.contracts.sigma import LoggingConfig, setup_logging


def build_provider(root: Path | str) -> IProvider:
    """Собрать read-only провайдер поверх летописи в `root`."""
    store = LedgerResolver().open_store(root)
    return BridgeResolver().make_provider(store, f"ledger:{root}")


def build_application(level: str = "INFO") -> Application:
    """Собрать каркасное приложение: контекст и журналирование."""
    context = Context()
    setup_logging(LoggingConfig(level=level))
    return Application(context)


__all__ = ["build_application", "build_provider"]
