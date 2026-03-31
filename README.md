# Work Manga Bot

Проект для сбора и нормализации данных с manga/comics источников для личного использования.

Сейчас в репозитории уже поднят MVP-scaffold для async Python SDK с несколькими provider-ами. `MangaLib` сохранен как совместимый источник, но его live chapter/download path в этом окружении сейчас требует отдельной проверки с реальной авторизацией; при этом публичный search/title path уже живой.

## Goal

- Упростить чтение манги с популярных русскоязычных источников.
- Построить Python SDK для поиска тайтлов, получения информации о произведении, списков глав и содержимого глав.
- Поддерживать несколько provider-ов без переписывания общего SDK-контракта.

## Local Startup

Основной рабочий код сейчас находится в `python-scrapping-sdk/`:

1. Установить `uv`.
2. Перейти в `python-scrapping-sdk/`.
3. Выполнить `uv sync --extra dev`.
4. Для линтинга использовать `uv run ruff check .`.
5. Для тестов использовать `uv run pytest`.
6. Для smoke CLI использовать `uv run manga-sdk-smoke`.

Без `uv sync --extra dev` зависимости SDK не установлены, поэтому import, lint и test команды не будут работать в чистой среде.

## Current Repository Layout

- `AGENTS.md` - локальные правила разработки и ожидания по тестам.
- `HANDOFF.md` - краткий контекст последней выполненной задачи.
- `python-scrapping-sdk/` - отдельный Python SDK пакет с provider-адаптером, cache/export слоями и тестами.

## Module Overview

Текущий MVP SDK уже разбит на такие части:

- `python-scrapping-sdk/src/manga_sdk/sdk.py` - публичный async SDK facade.
- `python-scrapping-sdk/src/manga_sdk/core/` - общие модели, ошибки, cache, export и observability primitives.
- `python-scrapping-sdk/src/manga_sdk/providers/mangalib/` - MangaLib adapter, session/client logic, mirrors и payload normalizers.
- `python-scrapping-sdk/src/manga_sdk/providers/mangadex/` - MangaDex adapter, at-home page loading и payload normalizers.
- `python-scrapping-sdk/tests/unit/` - unit тесты на normalizers, cache и exporter.
- `python-scrapping-sdk/tests/integration/` - integration тесты на SDK + provider через mocked HTTP.
- `python-scrapping-sdk/tests/e2e/` - live e2e happy-path через реальный CLI и production provider endpoints без моков.

## Development Notes

- Любая новая функциональность должна сопровождаться тестами.
- `e2e` тесты должны выполняться без моков.
- Проверка должна подтверждать реальную работоспособность загрузки данных.
- Текущее локальное состояние уже проверено командами `uv run pytest` и `uv run ruff check .` внутри `python-scrapping-sdk/`.
- CLI поддерживает выбор provider-а через `MANGA_SDK_PROVIDER`; для MangaLib также поддерживаются `MANGALIB_AUTH_TOKEN`, `MANGALIB_SESSION_COOKIE`, `MANGALIB_XSRF_TOKEN` и `MANGALIB_BOOTSTRAP_URL`.
- Если в репозитории лежит `.env.coockie-mangalib` или `.env.cookie-mangalib`, CLI теперь автоматически загружает эти токены без ручного `source`.
- `tests/e2e/test_mangadex_live.py` проходит по реальной сети в этом окружении.
- `tests/e2e/test_mangalib_live.py` теперь можно гонять напрямую из `python-scrapping-sdk/`, если рабочие MangaLib токены лежат в `.env.coockie-mangalib` в корне репозитория.
- Базовый вектор развития и дальнейший rollout по providers остаются описаны в `python-scrapping-sdk/PLAN.md`.
