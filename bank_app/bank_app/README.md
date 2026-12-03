# Веб-приложение для оптимизации работы банка

Курсовая работа: SPA «Личный кабинет клиента + панель администратора банка».

**Стек:** Python 3.10+ · FastAPI · SQLAlchemy 2.0 · SQLite (или PostgreSQL) · JWT · чистый JS + Bootstrap 5.

## Возможности
| Роль | Что умеет |
|---|---|
| Гость | регистрация, вход |
| Клиент | открывать/переименовывать/закрывать счета (CRUD), пополнять и снимать, переводить по номеру счёта, смотреть историю с пагинацией, подавать и отзывать заявки на кредит |
| Администратор | статистика банка, поиск пользователей, блокировка/разблокировка, одобрение и отклонение кредитов (при одобрении деньги зачисляются на счёт) |

## Быстрый старт
```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python -m app.seed                 # (по желанию) демо-данные
uvicorn app.main:app --reload
```
* Приложение: http://127.0.0.1:8000
* Swagger UI (документация API): http://127.0.0.1:8000/docs
* Тестовые учётки (после `python -m app.seed`): `admin@bank.local / Admin12345`, `client@bank.local / Client12345`
  (администратор создаётся автоматически и при первом запуске сервера).

## Тесты
```bash
pytest -v
```

## Экспорт OpenAPI для отчёта
```bash
python scripts/export_openapi.py   # -> docs/openapi.json
```

## Переменные окружения
| Переменная | По умолчанию | Назначение |
|---|---|---|
| `SECRET_KEY` | dev-значение | ключ подписи JWT (**в продакшене обязательно заменить**) |
| `DATABASE_URL` | `sqlite:///./bank.db` | например `postgresql+psycopg2://user:pass@host/db` (нужен `pip install psycopg2-binary`) |
| `TOKEN_EXPIRE_MINUTES` | 60 | время жизни токена |
| `ADMIN_EMAIL`, `ADMIN_PASSWORD` | admin@bank.local / Admin12345 | первый администратор |
| `LOAN_RATE` | 0.15 | годовая ставка по кредитам |

## Структура
```
app/            backend: main.py, models.py, schemas.py, security.py, deps.py, services.py, routers/
frontend/       SPA: index.html, app.js
tests/          pytest: юнит- и интеграционные тесты
docs/           schema.sql, seed.sql, er_diagram.png, architecture.png
scripts/        export_openapi.py
```

## Безопасность
* пароли — PBKDF2-HMAC-SHA256 с солью (200 000 итераций);
* аутентификация — JWT (Bearer), роли проверяются на сервере;
* SQL-инъекции исключены: только параметризованные запросы SQLAlchemy;
* XSS: весь пользовательский текст на фронтенде экранируется функцией `esc()`;
* целостность: валидация Pydantic, CHECK/UNIQUE/FK в БД, деньги в копейках (int), перевод — одна транзакция БД с блокировкой строк.
