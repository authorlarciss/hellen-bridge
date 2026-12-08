# hellen-bridge

Один адаптер между летописью и моделью: `to_entities()` v1 и `IProvider`
поверх `hellen-ledger`. Летопись не знает модель, модель не знает
летопись — знает только bridge.

## Что проецируется

| Летопись | `kind` объекта | Что в объекте |
|---|---|---|
| `Session` | `session` | `role` (адрес/ID), `role_rev`, `cwd`, `project`, `context_mode`, `created_at` |
| `Turn` | `turn` | `text`, автор, сессия, родитель, ветка, `frame_id` |
| `DynTurn` | `turn_summary` | `text`, сессия, турн, автор (`agent`/`fallback`) |
| `Pin` | `pin` | `text`, сессия, автор |
| `Effect` | `effect` | `path`, `kind`, `hash`, `undo_ref`, необратимость |

Все объекты — `readonly`: летопись для модели источник чтения, а не записи.
Провенанс: `actor` из автора, `source` — адрес `hellen://ledger/...`,
`at` — время записи.

## Схема

`LEDGER_SCHEMA` объявляет оси `author`, `session`, `parent`, `turn`,
`branch`, `text`, `role`, `role_rev`, `cwd`, `project`, `context_mode`, `created_at`,
`frame_id`, `path`, `hash`, `undo_ref`, `irreversible`, `effect_kind`,
`covers_from`, `covers_to`. Текст и пути — `TEXT`-фасеты, а не скаляры.
`kind` — встроенная ось модели.

## Провайдер

`LedgerProvider` (`IProvider` из `hellen-axis`):

- читает сессии и логи при каждом запросе — живой источник, без durable-копии;
- `get`/`fetch_many` проецируют объекты;
- `query` собирает проекцию и исполняет `Query` через эталонный
  `MemoryStorage` модели как временный вычислитель (не хранилище-копию);
- возможности — только чтение: `query_categorical`, `query_measurable`,
  `query_reference`.

```python
from pathlib import Path

from hellen_bridge.psi.bootstrap import build_provider
from hellen_axis.psi.contracts.alpha import EntityId

provider = build_provider(Path("/tmp/ledger"))
entity = await provider.get(EntityId("s_..."))
```

## Границы

- Зависимости: `hellen-alphabet`, `hellen-axis`, `hellen-ledger`.
  Направление — только bridge → оба продукта.
- `to_entities()` не кладётся в летопись: это создало бы второй стык и
  циклическое знание (ADR-0001, ADR-0002 летописи).
- Неизвестные виды записей не проецируются: сырой лог остаётся в летописи.

## Чего пока нет

- Привязок (`attachment`) и выжимок диапазона (`Summary`): DTO есть, в
  проекцию не входят.
- Инкрементального индекса: `get`/`fetch_many`/`query` сканируют логи.
- `readonly` в HTTP-слое: это следующий продукт (Агора).

## Проверка

```bash
uv sync --extra dev
make check          # или: hellen check .
```
