# Архитектура hellen-bridge

## Назначение

Bridge — единственный стык «летопись → модель». Он импортирует оба
продукта, но ни один из них не импортирует его. Результат: `to_entities()`
v1 и read-only `IProvider` для шлюза/UI.

## Модули

| Модуль | Роль |
|---|---|
| `alpha` | каркас (типов bridge пока нет) |
| `beta` | проекция: `LEDGER_SCHEMA`, `to_entities`, entity-функции |
| `gamma` | внешнее представление (каркас) |
| `delta` | `LedgerProvider` и `BridgeResolver` |
| `epsilon` | независимые сервисы (каркас) |
| `iota` | утилиты (каркас) |
| `mu` | `__version__`, `CONTRACT_VERSION = 1` |
| `sigma` | журналирование |
| `zeta` | эксперименты (каркас) |
| `psi` | контракты, `build_provider`, каркасное приложение |

## Проекция

`to_entities(session, records)`:

1. сессия → `kind=session` (текстовые фасеты манифеста);
2. турны → `kind=turn` (текст, автор, сессия, родитель, ветка);
3. выжимки турнов → `kind=turn_summary` (ссылка на турн и сессию);
4. пины → `kind=pin`;
5. эффекты → `kind=effect`.

Неизвестные виды записей игнорируются: они остаются в сыром логе, но не
имеют проекции. Ошибка известного вида с плохим payload не скрывается.

`LEDGER_SCHEMA` — обычная `StorageSchema` модели: оси `author`, `session`,
`parent`, `turn`, `branch`, `text`, `role`, `role_rev`, `cwd`, `project`,
`context_mode`, `created_at`, `frame_id`, `path`, `hash`, `undo_ref`,
`irreversible`, `effect_kind`, `covers_from`, `covers_to`. Текст, время и
пути — `TEXT`-фасеты, а не скаляры. Встроенная ось `kind` даёт запрос «все
турны» без перебора.

## Провенанс и возможности

- `actor`: `USER`/`AGENT` из автора турна/пина, `PLUGIN` для fallback-
  выжимки и эффекта.
- `role` — text-фасет с адресом/ID роли, `role_rev` — measurable; bridge не
  разрешает адрес в объект роли (это делает клиент/шлюз с провайдером
  модели).
- `source`: `hellen://ledger/session|turn|pin|turn_summary|effect/<id>`.
- `at`: время записи.
- `capabilities`: всегда `{READONLY}`. Модель не должна предлагать правку
  объекта, пришедшего из летописи.

## Провайдер

`LedgerProvider(IProvider)`:

- `describe`, `capabilities`, `get_schema`;
- `get`, `fetch_many` — проекция по требованию;
- `query` — проекция + `MemoryStorage` модели как временный вычислитель
  семантики `Query` (не durable-копия).

Возможности — только чтение; `WRITE_BULK`, `ARTIFACTS`, `REFERENCE_CHECK`
не объявляются. Текстовый поиск идёт через `QUERY_CATEGORICAL`, отдельной
`SCALAR_SEARCH` больше нет.

## Границы и долги

- Bridge не пишет в летопись и не меняет модель.
- Нет инкрементального индекса: каждый запрос читает логи. Это осознанно
  для v1; индекс появится вместе с профилированием.
- Нет привязок и выжимок диапазона: DTO `Summary` есть, проекции нет.
- `readonly` в HTTP/UI — следующий слой (Агора), не bridge.

## Проверка

`hellen check .`: ruff, mypy strict, import-linter, pytest. Проекция и
провайдер покрыты `tau/beta/test_projection.py` и
`tau/delta/test_provider.py`.
