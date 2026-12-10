# CommandX

Учебный REST API для регистрации серверов пользователя и просмотра их учебных показателей CPU, памяти и диска. Пользователь входит по email и паролю, получает JWT и управляет только своими серверами. Администратор может просматривать все серверы и список пользователей.

## Стек и устройство

Python 3.12, Django REST Framework, PostgreSQL 16, Docker Compose. Пароли пользователей хранятся в виде Argon2-хэша; доступ защищён JWT. Подробная структура таблиц описана в [ARCHITECTURE.md](ARCHITECTURE.md), API — в [openapi.yaml](openapi.yaml).

| Часть | Назначение |
| --- | --- |
| `app/controller.py` | HTTP-маршруты |
| `app/serializers.py` | Проверка запросов и формирование ответов |
| `app/service.py`, `app/auth_service.py` | Простые правила приложения |
| `app/repository/` | Чтение и запись через Django ORM |
| `app/middleware.py` | ID запроса и структурированный access log |
| PostgreSQL | Пользователи, серверы и метрики |

## Запуск

Нужны Docker и Docker Compose. Создайте локальный файл настроек:

```sh
cp -n .env.example .env
```

В `.env` задайте разные случайные значения для `DJANGO_SECRET_KEY` и `JWT_SECRET`. Сгенерировать значение можно командой:

```sh
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

Запустите приложение:

```sh
docker compose up --build -d
```

Compose поднимет PostgreSQL, применит миграции и запустит API. Проверить готовность и логи:

```sh
curl -i http://localhost:8000/api/v1/health
docker compose ps
docker compose logs --tail=20 app
```

Health-check вернёт HTTP 200 и `status: UP`, если доступно приложение и база данных. При недоступной базе он вернёт HTTP 503 и `status: DOWN`. Для полностью чистого старта можно удалить локальные данные командой `docker compose down -v`, затем снова выполнить `docker compose up --build -d`.

## Переменные окружения

| Переменная | Назначение | Пример |
| --- | --- | --- |
| `APP_NAME`, `APP_VERSION`, `APP_ENV` | Имя, версия и среда | `CommandX`, `1.0.0`, `development` |
| `HTTP_HOST`, `HTTP_PORT` | Адрес и порт локального запуска | `127.0.0.1`, `8000` |
| `DJANGO_SECRET_KEY` | Секрет Django | случайная строка |
| `JWT_SECRET` | Отдельный ключ подписи токенов | случайная строка |
| `JWT_TTL` | Срок жизни access-токена в секундах | `3600` |
| `DB_HOST`, `DB_PORT` | Адрес PostgreSQL | В Compose: `db`, `5432` |
| `DB_HOST_PORT` | Порт PostgreSQL на компьютере | `5433` |
| `DB_USER`, `DB_PASSWORD`, `DB_NAME` | Доступ к PostgreSQL | значения из `.env` |
| `DB_MAX_CONNS` | Максимум соединений пула | `10` |

`.env` не добавляется в Git. Шаблон настроек находится в `.env.example`.

## Безопасность (ЛР9)

Без токена доступны только health-check, регистрация и вход. Остальные маршруты требуют Bearer JWT. Пользователь видит только свои серверы; учётная запись администратора (`is_staff`) может просматривать серверы и пользователей.

## Проверка API

Регистрация и вход:

```sh
curl -X POST http://localhost:8000/api/v1/auth/register \
  -H 'Content-Type: application/json' \
  -d '{"email":"student@example.test","password":"StrongPass123"}'

curl -X POST http://localhost:8000/api/v1/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"email":"student@example.test","password":"StrongPass123"}'
```

Скопируйте `accessToken` из ответа входа и передайте его в защищённый запрос:

```sh
curl http://localhost:8000/api/v1/servers/ \
  -H 'Authorization: Bearer <accessToken>'
```

Создать администратора можно командой `docker compose run --rm app python main.py createsuperuser`.

## Тесты

После запуска Compose выполните все тесты одной командой:

```sh
docker compose run --rm app python main.py test
```

Тесты покрывают API-валидацию, авторизацию, владение ресурсами, сервисные правила и сквозной сценарий работы с сервером.
