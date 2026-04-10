# QA Kanban Board API

Учебный проект для QA-интенсива. FastAPI + SQLite, JWT-авторизация, канбан-доска.

## Запуск

```bash
docker compose up --build
```

Приложение будет доступно на `http://localhost:8000`.

| URL | Описание |
|-----|----------|
| `/` | Канбан-доска |
| `/static/api-docs.html` | Документация API |
| `/docs` | Swagger UI |

## Без Docker

```bash
pip install -r requirements.txt
uvicorn main:app --reload
```

## Переменные окружения

| Переменная | По умолчанию | Описание |
|------------|--------------|----------|
| `DATABASE_URL` | `sqlite:///./kanban.db` | Путь к базе данных |
| `SECRET_KEY` | `qa-course-secret-key-do-not-use-in-prod` | JWT-секрет |
