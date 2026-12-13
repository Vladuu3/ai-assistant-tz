# Frontend AI Assistant TZ

React + TypeScript + Vite + Mantine. Интерфейс для загрузки документов, диалога с
локальной LLM, проверки AS-IS/TO-BE и скачивания ТЗ.

## Запуск

```bash
npm ci
npm run dev
```

Dev-сервер на <http://localhost:5173>, запросы `/api` проксируются на
`http://localhost:8000` (см. `vite.config.ts`).

## Сборка и проверки

```bash
npm run lint
npm run build
npm run preview
```

Production-сборка попадает в `dist/` и раздаётся nginx в Docker-образе.
Backend также умеет раздавать `frontend/dist`, если каталог существует.

## Страницы

- `/` — описание, три демо-кейса, последние проекты.
- `/create` — создание проекта.
- `/archive` — поиск и управление проектами.
- `/projects/:id` — документы, диалог, структура и версии ТЗ.
