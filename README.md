# AI Assistant TZ

Локальный ИИ-ассистент для подготовки технических заданий по **ГОСТ 34.602-89**.
Пользователь загружает технологические документы, отвечает на уточняющие вопросы,
проверяет модели процесса **AS-IS / TO-BE** и получает готовый DOCX.

Проект работает полностью на локальной инфраструктуре: документы и ответы не
передаются в облачные сервисы. Вместо n8n используется обычная оркестрация на Python.

## Возможности

- Загрузка документов **DOCX, PDF, TXT, MD** с определением кодировки и предупреждениями
  о сканах и таблицах.
- Извлечение фактов о процессе локальной LLM через **Ollama** (`qwen2.5:3b` по умолчанию).
- Диалоговый сбор недостающих сведений: 10 обязательных полей, подсказки, пропуск
  вопросов словом «Не знаю», прогресс и сводка.
- Структурирование **AS-IS** (шаги, участники, оборудование, ручные операции,
  проблемы, источники) и **TO-BE** (цель, изменения, автоматизируемые функции, эффект).
- Генерация ТЗ по структуре ГОСТ 34.602-89 в **DOCX** с титульным листом, таблицами,
  приложениями и трассируемостью к источникам.
- Версионирование ТЗ: каждый документ сохраняется отдельной версией.
- Детерминированный **mock-провайдер** для тестов и демонстраций без Ollama.
- Три готовых демо-кейса: сборка электронного блока, хлебопечение, гальваническая линия.

## Архитектура

```
┌────────────────────────────┐        ┌─────────────────────────────────────┐
│ React + Mantine + Vite     │  HTTP  │ FastAPI                             │
│ загрузка · диалог · ТЗ     │ ─────► │  /api/v1/projects, /sessions, /tz   │
└────────────────────────────┘        └───────────────┬─────────────────────┘
                                                      │
                              ┌───────────────────────┼───────────────────────┐
                              ▼                       ▼                       ▼
                     ┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
                     │ Парсеры         │     │ Сервисы         │     │ SQLite + файлы  │
                     │ DOCX/PDF/TXT    │     │ диалог, AS-IS,  │     │ проекты, версии │
                     │ pypdf/docx      │     │ ГОСТ-генератор  │     │ ТЗ, документы   │
                     └─────────────────┘     └────────┬────────┘     └─────────────────┘
                                                      │
                                              ┌───────▼────────┐
                                              │ Ollama (локально)│
                                              │ qwen2.5:3b      │
                                              └────────────────┘
```

Четыре смысловых модуля сохранены из методического руководства заказчика:

1. **Загрузка документов** — `src/api/projects.py`, `src/services/documents.py`,
   `src/parsers/`.
2. **Диалоговый фасилитатор** — `src/services/dialogue.py`.
3. **Структурирование AS-IS / TO-BE** — `src/services/structuring.py`,
   `src/services/prompts.py`.
4. **Генератор ТЗ** — `src/services/generator.py`.

## Стек

| Слой | Технологии |
| --- | --- |
| Frontend | React 19, TypeScript, Vite, Mantine 9, TanStack Query |
| Backend | Python 3.11, FastAPI, SQLAlchemy 2, Pydantic 2 |
| БД | SQLite (по умолчанию), PostgreSQL через `DATABASE_URL` и extra `postgres` |
| LLM | Ollama + `qwen2.5:3b`; mock-провайдер для тестов |
| Документы | `python-docx`, `pypdf`, `charset-normalizer` |
| Качество | pytest, ruff, mypy, ESLint, GitHub Actions |

Внешние облачные LLM (YandexGPT, GigaChat) и n8n не используются.

## Быстрый старт (Windows)

Требования: Python 3.11+, Node.js 20+, при необходимости — установленный
[Ollama](https://ollama.com/) и модель `qwen2.5:3b` (~2 ГБ).

```powershell
py -3.11 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt

copy .env.example .env
# Для демонстрации без Ollama установите в .env:
# LLM_PROVIDER=mock

ollama pull qwen2.5:3b   # только для реальной LLM
ollama serve             # если сервис ещё не запущен

uvicorn src.main:app --reload --port 8000
```

Во втором терминале:

```powershell
cd frontend
npm ci
npm run dev
```

Откройте <http://localhost:5173>. Документация API: <http://localhost:8000/docs>.

### Linux / macOS

```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env
uvicorn src.main:app --reload --port 8000
```

## Docker Compose

```bash
docker compose up --build
```

- Приложение: <http://localhost:8080>
- API: <http://localhost:8000/api/v1/health>
- Ollama: только на `127.0.0.1:11434`
- Модель из `OLLAMA_MODEL` скачивается автоматически сервисом `ollama-init`.

Порты опубликованы только на loopback. Данные хранятся в volume `app_data`,
модели — в `ollama_data`. Для другой модели:

```bash
OLLAMA_MODEL=qwen2.5:7b docker compose up --build
```

## Аппаратные требования

Минимальная конфигурация для `qwen2.5:3b` (проверочная):

- CPU: 6 ядер (например, Intel i5-12400F);
- RAM: 16 ГБ;
- GPU: 4 ГБ VRAM (GTX 1050 Ti) или CPU-инференс;
- Диск: 10–20 ГБ с учётом модели и Docker-образов.

`qwen2.5:7b` возможна с частичной выгрузкой на CPU, но будет заметно медленнее.
Модель, контекст и таймауты настраиваются в `.env`.

## Демо-кейсы

| Ключ | Процесс |
| --- | --- |
| `assembly` | Сборка электронного блока БП-24 |
| `bakery` | Приготовление формового хлеба |
| `galvanic` | Гальваническое цинкование деталей |

Кейсы доступны на главной странице и через API:

```bash
curl -X POST "http://localhost:8000/api/v1/projects/demo?case=assembly"
```

Сквозная проверка всех трёх сценариев без Ollama:

```bash
python scripts/simulate_cases.py
```

Скрипт создаёт проекты, диалоги, структуры и DOCX; готовые файлы копируются в
`data/demo/*.docx`.

## Основные эндпоинты

| Метод | Путь | Назначение |
| --- | --- | --- |
| GET | `/api/v1/health` | Статус и активный LLM-провайдер |
| GET/POST | `/api/v1/projects` | Список и создание проектов |
| GET | `/api/v1/demo-cases` | Описания демо-кейсов |
| POST | `/api/v1/projects/demo?case=...` | Создать демо-проект с документом |
| GET/PATCH/DELETE | `/api/v1/projects/{id}` | Карточка проекта |
| POST | `/api/v1/projects/{id}/documents` | Загрузка файлов (multipart) |
| DELETE | `/api/v1/documents/{id}` | Удаление документа |
| POST | `/api/v1/projects/{id}/sessions` | Начать диалог |
| GET | `/api/v1/sessions/{id}` | Диалог, прогресс, структура, версии ТЗ |
| DELETE | `/api/v1/sessions/{id}` | Удалить диалог и его ТЗ |
| POST | `/api/v1/sessions/{id}/messages` | Ответ пользователя |
| POST | `/api/v1/sessions/{id}/structure` | Построить AS-IS/TO-BE |
| PATCH | `/api/v1/sessions/{id}/structure` | Сохранить исправленную структуру |
| POST | `/api/v1/sessions/{id}/generate` | Сгенерировать DOCX |
| GET | `/api/v1/tz/{id}/download` | Скачать ТЗ |

## Структура ТЗ

Генератор выпускает документ со следующими разделами:

1. Общие сведения
2. Назначение и цели создания системы
3. Характеристика объекта автоматизации
4. Требования к системе (в целом, функциям, видам обеспечения)
5. Состав и содержание работ
6. Порядок контроля и приёмки
7. Требования к подготовке объекта автоматизации
8. Требования к документированию
9. Источники разработки
- Приложение А. AS-IS
- Приложение Б. TO-BE и ручные операции
- Приложение В. Рекомендуемые специалисты
- Приложение Г. Трассируемость исходных данных

## Конфигурация

| Переменная | По умолчанию | Описание |
| --- | --- | --- |
| `DATABASE_URL` | `sqlite:///./data/app.db` | Подключение к БД; для PostgreSQL: `pip install -e ".[postgres]"` |
| `STORAGE_DIR` | `./data/storage` | Файлы документов и ТЗ |
| `LLM_PROVIDER` | `ollama` | `ollama` или `mock` |
| `OLLAMA_URL` | `http://localhost:11434` | Адрес Ollama |
| `OLLAMA_MODEL` | `qwen2.5:3b` | Имя модели |
| `LLM_NUM_CTX` | `8192` | Контекст модели |
| `LLM_TIMEOUT` | `180` | Таймаут запроса, сек |
| `LLM_CONTEXT_CHARS` | `18000` | Лимит символов документов в промпте |
| `MAX_UPLOAD_MB` | `20` | Максимальный размер файла |
| `CORS_ORIGINS` | `http://localhost:5173,...` | Разрешённые origin'ы |

## Тесты и качество

```bash
pytest -q
ruff check src tests scripts
mypy src
python scripts/simulate_cases.py

cd frontend
npm run lint
npm run build
```

Тесты не требуют Ollama: `tests/conftest.py` включает mock-провайдера и временную БД.
Покрыты парсеры, диалог, полный API-сценарий, генерация DOCX и версионирование.

## Структура репозитория

```
src/
  main.py            FastAPI-приложение
  config.py          настройки из .env
  db.py, models.py   SQLAlchemy и таблицы
  schemas.py         Pydantic-схемы API и структуры
  api/               роутеры projects, documents, sessions, tz
  services/
    documents.py     сохранение и контекст документов
    dialogue.py      вопросы, прогресс, обработка ответов
    structuring.py   AS-IS/TO-BE и fallback
    generator.py     DOCX по ГОСТ 34.602-89
    llm.py           Ollama/mock, JSON-разбор и ретраи
    prompts.py       промпты извлечения и структурирования
    samples.py       три демо-кейса
  parsers/           DOCX, PDF, TXT, универсальный разбор
frontend/src/        React-приложение
scripts/             simulate_cases.py
tests/               pytest
```

## Ограничения MVP

- Один пользователь, без аутентификации и ролей.
- Нет OCR: сканированные PDF требуют предварительного распознавания.
- LLM может ошибаться; сгенерированное ТЗ обязательно проверяет эксперт.
- Нет интеграций с Jira/YouTrack/1С — вне рамок MVP.
- Анонимизация и тонкая настройка моделей не входят в текущую версию.

## Лицензия

MIT — см. [LICENSE](LICENSE). Зависимости выбраны с совместимыми лицензиями
(pypdf — BSD, python-docx — MIT, FastAPI — MIT). Ollama и загружаемые модели
распространяются по своим лицензиям.
