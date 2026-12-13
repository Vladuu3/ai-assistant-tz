# Как работать с репозиторием

## Ветки
- `main` — стабильная версия
- `develop` — интеграция
- `feature/xxx` — задачи
- `chore/xxx` — рутина
- `docs/xxx` — документация
- `ci/xxx` — CI
- `hotfix/xxx` — срочные правки

## Процесс
1. Обновить develop: `git checkout develop && git pull`
2. Создать ветку: `git checkout -b feature/my-task`
3. Писать код, коммитить
4. Push: `git push origin feature/my-task`
5. Открыть PR → base: `develop`
6. После аппрува — merge

## Правила
- Не пушить в `main` и `develop` напрямую
- CI должен пройти
- Если ветка устарела — Update branch

## Коммиты
Формат: `type: message`
- `feat:` новая фича
- `fix:` багфикс
- `docs:` документация
- `ci:` CI
- `chore:` рутина
- `test:` тесты

## Как запустить проект

1. Активировать виртуальное окружение:
    `.venv\Scripts\Activate.ps1`
2. Установить зависимости:
    `pip install -r requirements-dev.txt`
3. Скопировать `.env.example` в `.env` и при необходимости указать `LLM_PROVIDER=mock`
4. Запустить backend:
    `uvicorn src.main:app --reload --port 8000`
5. Создать второй терминал, перейти в `frontend` и запустить React:
    `npm run dev`
6. Открыть сайт: <http://localhost:5173/>
7. Прервать процессы: `Ctrl + C` в каждом терминале

## Проверки перед PR

```bash
ruff check src tests scripts
mypy src
pytest -q
cd frontend && npm run lint && npm run build
```